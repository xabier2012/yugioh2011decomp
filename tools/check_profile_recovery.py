"""Check BYYP startup recovery on disposable 64 KiB cartridges.

Run tools/check_profile_recovery.py build/eur or pass build/eur/mod
--recovery-dp 5000 after changing SAVE_RECOVERY_DP in save.c.
"""

import argparse
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_rpg_paths import Replay
from check_story_save import (
    ARGS,
    BUFFERS,
    DIR_SIZE,
    DIRECTORIES,
    DUEL_POINTS,
    LOCK,
    MAX_DP,
    PROFILE_SIZE,
    PROFILES,
    STORIES,
    STORY_SIZE,
    StorySave,
)
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC


class Recovery(StorySave):
    """Reuse the directory buffers after the profile probe releases both of them."""

    def intercept(self, cpu, pc, size, name):
        if name == "Heap_Alloc" and cpu.reg_read(ARGS[0]) == PROFILE_SIZE:
            expect("profile scratch space", self.allocated, set())
            expect("profile alignment", cpu.reg_read(ARGS[1]), 4)
            self.allocated.add(BUFFERS[0])
            cpu.reg_write(ARGS[0], BUFFERS[0])
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        else:
            super().intercept(cpu, pc, size, name)


def fixture(link):
    """Publish generation 1 in slot 1 and generation 2 in slot 0."""
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        cart.call("Save_ResetDirectory")
        cart.store(cart.profile + DUEL_POINTS, 1500)
        cart.commit(0, 10, 1510)
        cart.commit(1, -100, 1410)
        return bytes(cart.backup)


def damage(data, count):
    """Keep both directories and flip one checksum bit per damaged profile."""
    result = bytearray(data)
    for offset in PROFILES[:count]:
        result[offset + PROFILE_SIZE - 1] ^= 1
    return bytes(result)


def verify(link, data, count, initial, recovery):
    with ExitStack() as hooks:
        cart = Recovery(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.backup[:] = data
        skipped = []

        def skip(cpu, pc, size, name):
            skipped.append(name)
            cpu.reg_write(ARGS[0], 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        setup = ["Save_InitStarterDecks", "LimitList_Select", "func_02010134"]
        for name in ["func_0207fd30", *setup]:
            pc = cart.addr[name]
            hooks.callback(cart.cpu.hook_del, cart.cpu.hook_add(UC_HOOK_CODE, skip, name, begin=pc, end=pc))

        expect("backup init", cart.call("Save_InitBackup"), 0)
        expect("startup state", cart.word(cart.addr["gSaveLoadState"]), 0)
        expect("signature error", cart.call("Save_HasSignatureError"), 0)
        expect("profile probe", cart.call("Save_IsProfileCorrupt"), int(count == 2))
        dirs = [("read", offset, DIR_SIZE) for offset in DIRECTORIES]
        profiles = [("read", offset, PROFILE_SIZE) for offset in PROFILES[:count + 1]]
        expect("probe reads", cart.transfers, dirs + profiles)
        expect("probe left cartridge intact", cart.backup == data, True)
        expect("backup setup", skipped, ["func_0207fd30"])
        skipped.clear()

        if count < 2:
            expect("valid load", cart.call("Save_Load"), 1)
            expect("selected story", cart.transfers, dirs + profiles + [("read", STORIES[count], STORY_SIZE)])
            expect("profile available", cart.call("Save_HasProfile"), 1)
            expect("saved DP", cart.word(cart.profile + DUEL_POINTS), (1410, 1510)[count])
            expect("story marker", cart.word(cart.story + 0x24), 101 - count)
            expect("no reset", skipped, [])
            expect("load left cartridge intact", cart.backup == data, True)
            return

        # Run the two writes made by SaveNotice_RecoverCorruptData without its UI.
        expect("replace signature", cart.call("Save_WriteSignature"), 0)
        cart.call("Save_InvalidateBackup")
        for offset in (*DIRECTORIES, *PROFILES, *STORIES):
            expect("invalid tag", cart.backup[offset:offset + 4], bytes(4))
        expect("load after notice", cart.call("Save_Load"), 1)
        expect("invalidated directories", cart.transfers, dirs)
        expect("reset path", skipped, setup)
        expect("no usable profile", cart.call("Save_HasProfile"), 0)
        expect("recovery DP", cart.word(cart.profile + DUEL_POINTS), recovery)
        # New Game can initialize the same profile again before publishing it.
        expect("repeat reset", cart.call("Save_Reset"), 1)
        expect("DP until first save", cart.word(cart.profile + DUEL_POINTS), recovery)
        cart.mark(0)
        before = cart.backup.copy()
        expect("replacement save", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, recovery, before)
        cart.load(0, recovery, False)
        cart.load(0, recovery, True)
        expect("later reset", cart.call("Save_Reset"), 1)
        expect("ordinary DP after saving", cart.word(cart.profile + DUEL_POINTS), initial)


def run(link, initial, recovery, emulator):
    original = fixture(link)
    with ExitStack() as hooks:
        blank = Recovery(Replay(link), hooks)
        blank.store(blank.addr["gSaveLockId"], LOCK)
        blank.backup[:16] = original[:16]
        expect("empty directories", blank.call("Save_IsProfileCorrupt"), 0)
        blank.verify_initial(initial)
    for count in range(3):
        verify(link, damage(original, count), count, initial, recovery)
    print(f"{link} ARM OK: blank {initial} DP, valid 1410, fallback 1510, replacement {recovery}, later reset {initial}", flush=True)
    if emulator:
        from check_melonds_exchange import field_session
        from check_melonds_new_game import BUTTONS, check_profile, play

        with field_session(emulator, link, damage(original, 2), trade=False, keys=BUTTONS, resume=True) as (_, root, path):
            play(root, recovery, False, recovery=True)
            check_profile(path.read_bytes(), recovery)
        print(f"{link} melonDS OK: deletion notice, New Game, {recovery} DP in menu and profile")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--initial-dp", type=int, default=1500)
    parser.add_argument("--recovery-dp", type=int)
    parser.add_argument("--melonds", type=Path, help="Windows melonDS 1.1 with the 1500 or 5000 DP example")
    args = parser.parse_args()
    amount = args.initial_dp if args.recovery_dp is None else args.recovery_dp
    if not (0 <= args.initial_dp <= MAX_DP and 0 <= amount <= MAX_DP):
        parser.error(f"DP must be between 0 and {MAX_DP}")
    if args.melonds and amount not in (1500, 5000):
        parser.error("the menu check supports 1500 or 5000 DP")
    run(args.link, args.initial_dp, amount, args.melonds)
