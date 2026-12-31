"""Check saved DP, normal loads and retries with a 64 KiB in-memory cartridge.

Run tools/check_story_save.py build/eur build/eur/shift-handoff.
The script never opens a save file.
"""

import argparse
import struct
import zlib
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_rpg_paths import RETURN, STACK, Replay
from check_shift import check
from check_story_dp import DUEL_POINTS, MAX_DP, PROFILE_SIZE
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

ARGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
DIRECTORIES = (0x80, 0x680)
PROFILES = (0x8500, 0xB838)
STORIES = (0xF680, 0xFB2C)
DIR_SIZE = 0x600
STORY_SIZE = 0x4AC
LOCK = 7
ARGUMENT = 0x02320000
BUFFERS = (0x02330000, 0x02331000)


class StorySave:
    """Run the linked save code with synchronous reads, writes and two directory buffers."""

    def __init__(self, replay, hooks, *, cartridge_only=False, allow_empty_reads=False, linked_heap=False):
        self.replay = replay
        self.cpu, self.addr = replay.cpu, replay.addr
        self.profile = self.addr["gSaveProfile"]
        self.story = self.addr["gStorySave"]
        self.backup = bytearray([0xFF]) * 65536
        self.transfers = []
        self.allow_empty_reads = allow_empty_reads
        self.allocated = set()
        self.locked = False
        cartridge = (
            "func_0207fce8", "func_0207f3f4", "OS_GetTick", "CARD_LockBackup", "CARD_UnlockBackup",
        )
        story = (
            "Card_ArePropsLoaded", "Card_AreInternalIdsLoaded",
            "Save_UpdateMilestones", "Save_RefreshDeckBits", "Save_CheckLimitLists",
        )
        if not linked_heap:
            story += ("Heap_Alloc", "Heap_Free")
        for name in cartridge if cartridge_only else cartridge + story:
            pc = self.addr[name]
            hook = self.cpu.hook_add(UC_HOOK_CODE, self.intercept, name, begin=pc, end=pc)
            hooks.callback(self.cpu.hook_del, hook)

    def transfer(self, source, dest, length, flags):
        cpu = self.cpu
        tail = struct.unpack("<5I", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 20))
        empty_read = self.allow_empty_reads and length == 0 and tail == (0, 0, 6, 1, 0)
        if not self.locked or flags or not (0 < length <= PROFILE_SIZE or empty_read):
            raise SystemExit("invalid or unlocked cartridge transfer")
        if tail == (0, 0, 8, 10, 2) and dest + length <= len(self.backup):
            self.transfers.append(("write", dest, length))
            self.backup[dest:dest + length] = cpu.mem_read(source, length)
        elif tail == (0, 0, 6, 1, 0) and source + length <= len(self.backup):
            self.transfers.append(("read", source, length))
            if length:
                cpu.mem_write(dest, bytes(self.backup[source:source + length]))
        else:
            raise SystemExit(f"unexpected backup request {source:#x} -> {dest:#x}, {length}, {tail}")

    def intercept(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        value = 0
        if name == "func_0207fce8":
            self.transfer(a, b, c, d)
            value = 1
        elif name == "OS_GetTick":
            cpu.reg_write(UC_ARM_REG_R1, 0)
        elif name == "Heap_Alloc":
            expect("directory allocation", (a, b, c), (DIR_SIZE, 4, 0))
            value = next((p for p in BUFFERS if p not in self.allocated), None)
            if value is None:
                raise SystemExit("extra directory buffer")
            self.allocated.add(value)
        elif name == "Heap_Free":
            self.allocated.remove(a)
        elif name in ("CARD_LockBackup", "CARD_UnlockBackup"):
            check("backup lock ID", a, LOCK)
            expect("previous lock state", self.locked, name == "CARD_UnlockBackup")
            self.locked = not self.locked
        elif name in ("func_0207f3f4", "Card_ArePropsLoaded", "Card_AreInternalIdsLoaded"):
            value = 1
        # The three unrelated milestone, deck and limit updates return immediately.
        cpu.reg_write(UC_ARM_REG_R0, value)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def store(self, site, value):
        self.cpu.mem_write(site, struct.pack("<I", value))

    def word(self, site):
        return struct.unpack("<I", self.cpu.mem_read(site, 4))[0]

    def call(self, name, *args, thumb=True):
        self.transfers.clear()
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        for reg, arg in zip(ARGS, args):
            self.cpu.reg_write(reg, arg)
        self.replay.run(self.addr[name] | int(thumb), RETURN, limit=2000000)
        self.check_io(name)
        return self.cpu.reg_read(UC_ARM_REG_R0)

    def check_io(self, name):
        check(name + " I/O error", self.word(self.addr["gSaveIoError"]), 0)
        if self.allocated or self.locked:
            raise SystemExit(f"{name} left a buffer or lock in use")

    def mark(self, step):
        # Distinguish adjacent profile halfwords and the story in each generation.
        self.store(self.story + 0x24, 100 + step)
        self.store(self.profile + 0xD4, (200 + step) | ((800 + step) << 16))

    def commit(self, step, delta, amount):
        self.mark(step)
        self.cpu.mem_write(ARGUMENT, struct.pack("<i", delta))
        self.call("func_ov031_02165678", 0x601, ARGUMENT, thumb=False)
        check("before commit", self.word(self.profile + DUEL_POINTS), amount)
        before = self.backup.copy()
        check("story commit error", self.call("Save_CommitStory"), 0)
        self.check_commit(step, amount, before)

    def check_commit(self, step, amount, before, *, saved_story=None):
        index = (step + 1) & 1
        blocks = (
            (PROFILES[index], self.profile, PROFILE_SIZE, b"SYS_"),
            (STORIES[index], self.story, STORY_SIZE, b"RPG_"),
            (DIRECTORIES[index], self.addr["gSaveDirectory"], DIR_SIZE, b"FAT_"),
        )
        expect("commit", self.transfers, [("read", 0, 4)] + [("write", p, n) for p, _, n, _ in blocks])
        for offset, site, length, tag in blocks:
            image = saved_story if site == self.story and saved_story is not None else self.cpu.mem_read(site, length)
            expect("section tag", bytes(image[:4]), tag)
            if length != DIR_SIZE:
                check("section CRC", struct.unpack_from("<I", image, length - 4)[0], zlib.crc32(image[:-4]))
            before[offset:offset + length] = image
        if self.backup != before:
            raise SystemExit(f"unexpected cartridge contents after commit {step}")
        check("stored DP", struct.unpack_from("<I", self.backup, PROFILES[index] + DUEL_POINTS)[0], amount)

    def load_copy(self, index, amount, retry, *, language=0, story_index=None):
        """Check the selected cartridge copy without requiring synthetic story markers."""
        self.store(self.addr["gSaveMode"], int(retry))
        self.store(self.addr["gSaveLoadState"], 0)
        self.cpu.mem_write(self.profile, bytes(PROFILE_SIZE))
        # Save_Load preserves the current language across the profile read.
        self.store(self.profile + 0x2438, language << 8)
        self.store(self.profile + DUEL_POINTS, 789)
        self.store(self.profile + 0xD4, 2222 | (3333 << 16))
        self.store(self.story + 0x24, 456)
        frozen = bytes(self.backup)
        check("load result", self.call("Save_Reload" if retry else "Save_Load"), 1)
        reads = [("read", offset, DIR_SIZE) for offset in DIRECTORIES]
        reads.append(("read", PROFILES[index], PROFILE_SIZE))
        if not retry:
            # A profile-only commit can leave the other story copy active.
            reads.append(("read", STORIES[index if story_index is None else story_index], STORY_SIZE))
        expect("load", self.transfers, reads)
        check("load state", self.word(self.addr["gSaveLoadState"]), 1)
        check("retry cleared", self.word(self.addr["gSaveRetry"]), 0)
        check("loaded DP", self.word(self.profile + DUEL_POINTS), 789 if retry else amount)
        if self.backup != frozen:
            raise SystemExit("load modified cartridge contents")

    def load(self, step, amount, retry, *, variable1=0):
        self.load_copy((step + 1) & 1, amount, retry)
        check("adjacent halfword", self.word(self.profile + 0xD4) & 0xFFFF, 200 + step)
        check("preserved halfword", self.word(self.profile + 0xD6) & 0xFFFF, 3333 if retry else 800 + step)
        check("story marker", self.word(self.story + 0x24), 456 if retry else (100 + step) | (variable1 << 16))

    def verify_initial(self, amount):
        """Load a blank cartridge, then publish the reset profile without awarding DP."""
        calls = []

        def skip(cpu, pc, size, name):
            calls.append(name)
            cpu.reg_write(UC_ARM_REG_R0, 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        self.store(self.addr["gSaveLockId"], LOCK)
        self.call("Save_ResetDirectory")
        self.store(self.profile + DUEL_POINTS, 0xDEADBEEF)
        self.store(self.profile + 0x2438, 1 << 8)
        # Keep Save_Load, Save_Reset and Save_InitProfile. Skip external card
        # and list setup and the extra call between profile and list resets.
        skipped = ("Save_InitStarterDecks", "LimitList_Select", "func_02010134")
        with ExitStack() as hooks:
            for name in skipped:
                pc = self.addr[name]
                hooks.callback(self.cpu.hook_del, self.cpu.hook_add(UC_HOOK_CODE, skip, name, begin=pc, end=pc))
            check("blank load", self.call("Save_Load"), 1)
        expect("reset calls", calls, list(skipped))
        expect("blank reads", self.transfers, [("read", offset, DIR_SIZE) for offset in DIRECTORIES])
        check("no saved profile", self.word(self.addr["gSaveLoadState"]), 0xFFFFFFFF)
        check("initial DP", self.word(self.profile + DUEL_POINTS), amount)
        self.mark(0)
        before = self.backup.copy()
        check("first story commit", self.call("Save_CommitStory"), 0)
        self.check_commit(0, amount, before)
        self.load(0, amount, False)

    def verify(self):
        self.store(self.addr["gSaveLockId"], LOCK)
        self.call("Save_ResetDirectory")
        # An existing balance independent of the profile default.
        self.store(self.profile + DUEL_POINTS, 1500)
        cases = ((10, 1510), (-100, 1410), (MAX_DP, MAX_DP), (-MAX_DP, 0))
        for step, (delta, amount) in enumerate(cases):
            directory = DIRECTORIES[(step + 1) & 1]
            old = self.backup[directory:directory + DIR_SIZE]
            self.commit(step, delta, amount)
            if step:
                # Replay a snapshot after the profile and story writes, just
                # before the directory transfer publishes the new generation.
                new = self.backup[directory:directory + DIR_SIZE]
                self.backup[directory:directory + DIR_SIZE] = old
                self.load(step - 1, cases[step - 1][1], False)
                self.backup[directory:directory + DIR_SIZE] = new
            self.load(step, amount, True)
            self.load(step, amount, False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--initial-dp", type=int, default=1500, help="expected DP after a blank cartridge reset")
    args = parser.parse_args()
    if not 0 <= args.initial_dp <= MAX_DP:
        parser.error(f"--initial-dp must be between 0 and {MAX_DP}")
    for link in args.links:
        with ExitStack() as hooks:
            StorySave(Replay(link), hooks).verify_initial(args.initial_dp)
        print(f"{link} blank cartridge OK: {args.initial_dp} DP after reset, commit and reload")
        with ExitStack() as hooks:
            StorySave(Replay(link), hooks).verify()
        print(f"{link} DP saves OK: 4 story commits, 4 retries, 4 normal loads and 3 interrupted commits")
