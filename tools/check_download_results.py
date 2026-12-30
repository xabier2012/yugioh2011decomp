"""Run both result dialogs, then load both downloads on a fresh ARM CPU."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_rpg_paths import STACK, Replay
from check_shift import overlays
from check_story_save import ARGUMENT, DIR_SIZE, DIRECTORIES, LOCK, StorySave
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R8,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)

DOWNLOAD = 2
SIZE = 0x154
DATA = 0x0C
TAG = 0x14C
COUNTS = DATA + 0x5E


def record(slot, code, identity, counts, *, identifier=None):
    """Make distinct metadata, duelist and deck bytes even for duplicate keys."""
    image = bytearray(SIZE)
    image[0] = slot if identifier is None else identifier
    struct.pack_into("<II", image, 4, (1 + slot) | (18 << 4), 35 + slot)
    image[DATA:TAG] = bytes([0x21 + slot]) * (TAG - DATA)
    struct.pack_into("<III", image, DATA, 3 << 11, identity, 100 + slot)
    image[DATA + 0x33] = code
    image[COUNTS:COUNTS + 3] = bytes(counts)
    image[DATA + 0x7C] = 1 - slot  # NamedDeck.unk_18 selects the list.
    image[TAG] = 7 + slot
    return bytes(image)


def cartridge(root, hooks):
    save = StorySave(Replay(root), hooks, linked_heap=True)
    save.store(save.addr["gSaveLockId"], LOCK)
    heap = 0x02374000
    expect("save heap", save.call("NNS_FndCreateExpHeapEx", heap, 0x10000, 0), heap)
    save.store(save.addr["gOverlayState"] + 0x2C, heap)
    return save


def seed(save, records):
    save.call("Save_ResetDirectory")
    expect("commit profile and story", save.call("Save_CommitStory"), 0)
    for image in records:
        # The normal download writer merges matching keys. Seed the IDs directly.
        save.cpu.mem_write(ARGUMENT, image + bytes(3 * 128 - SIZE))
        save.cpu.mem_write(STACK, struct.pack("<II", 1, 1))  # CRC32, standalone
        expect("seed record", save.call("Save_WriteFile", ARGUMENT, DOWNLOAD, image[0], SIZE), 0)
    expect("seed count", save.call("Save_CountDownloadEntries"), len(records))


def filter_downloads(save, mode, rows):
    """Verify all visible (position, record) pairs after the overlay 7 list filter."""
    cpu, addr = save.cpu, save.addr
    control = addr["data_ov007_02160a68"]
    view = addr["data_ov007_021610a0"]
    positions = addr["data_ov007_02160e98"]
    save.store(addr["data_020b8f3c"], mode)
    save.store(control + 0x14, 0)
    save.transfers.clear()
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    cpu.reg_write(UC_ARM_REG_R0, view)
    build = addr["func_ov007_02158b90"]
    save.replay.run(build, build + 0x2CC, limit=2000000)
    save.check_io("filter downloads")
    expect("visible count", save.word(view + 0x54) & 0xFFFF, len(rows))
    for index, (position, record_bytes) in enumerate(rows):
        expect("visible ID", cpu.mem_read(view + 0x5C + index, 1)[0], record_bytes[0])
        expect("original position", save.word(positions + 2 * index) & 0xFFFF, position)
        expected = bytearray(record_bytes[DATA:TAG])
        expected[0x25] = 0  # Terminate the name in the list copy only.
        entry = view + 0x11C + index * len(expected)
        expect("visible duelist", cpu.mem_read(entry, len(expected)) == expected, True)


def request_download(save, mode, rows):
    filter_downloads(save, mode, rows)
    if not rows:
        return
    # Supply the first selection when testing the save path alone.
    view = save.addr["data_ov007_021610a0"]
    save.cpu.mem_write(view + 0xEE9E, b"\x01\x00")
    save.cpu.mem_write(view + 0xEFB8, bytes(2))
    save.store(view + 0xEFC0, 0)
    save.cpu.mem_write(save.addr["data_ov007_02160a68"] + 0xC, b"\x01\x00")
    confirm_download(save, rows[0][1][0])


def confirm_download(save, slot):
    """Map the current selection through the position table to a one-based request."""
    cpu, addr = save.cpu, save.addr
    control = addr["data_ov007_02160a68"]
    view = addr["data_ov007_021610a0"]
    pending = addr["gDuelSetup"] + 0x7E0
    save.store(pending, 0)
    save.store(control + 0x18, 1)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    cpu.reg_write(UC_ARM_REG_R4, addr["gGameState"])
    cpu.reg_write(UC_ARM_REG_R5, 1)
    cpu.reg_write(UC_ARM_REG_R6, control)
    cpu.reg_write(UC_ARM_REG_R8, 0)
    cpu.reg_write(UC_ARM_REG_R10, view)
    confirm = addr["func_ov007_02156b88"]
    save.replay.run(confirm + 0xB8, confirm + 0x308, limit=2000000)
    save.check_io("request download")
    expect("pending ID plus one", save.word(pending), slot + 1)
    expect("selection read only", all(kind == "read" for kind, _, _ in save.transfers), True)


def check_cursor(save):
    view = save.addr["data_ov007_021610a0"]
    save.cpu.mem_write(view + 0xEFA2, struct.pack("<H", 3))
    save.cpu.mem_write(view + 0xEFB8, struct.pack("<H", 2))
    save.store(view + 0xEFC0, 7)
    for mode, index in ((0, 17), (1, 9), (2, 17)):
        save.cpu.mem_write(view + 0xEE9E, struct.pack("<H", mode))
        expect("visible index", save.call("DuelistList_GetSelectedIndex", view, thumb=False), index)


def resolve(save, outcome, overlay, second_id):
    setup = save.addr["gDuelSetup"]
    dialog = save.addr["sDuelMenuDialog" if overlay == 7 else "gMainMenuDialog"]
    update = "DuelDialog_Update" if overlay == 7 else "MainMenuDialog_Update"
    save.cpu.mem_write(dialog, bytes(0x34))
    save.store(dialog, 1)
    save.store(dialog + 4, 1)
    save.store(dialog + 0x18, 8)
    save.store(dialog + 0x20, 3 << 16)
    if overlay == 18:
        save.store(setup + 0x7E0, second_id + 1)  # Supply the menu request directly.
    save.store(setup + 0x790, outcome)
    expect("active dialog", save.call(update, dialog, thumb=False), 0)
    expect("consumed request", save.word(setup + 0x7E0), 0)
    expect("closing dialog", save.word(dialog), 2)


def reload_records(root, image, records, generation, *, profile_deck=None, available=None):
    with ExitStack() as hooks:
        reader = cartridge(root, hooks)
        reader.backup[:] = image
        expect("normal load", reader.call("Save_Load"), 1)
        expect("valid profile", reader.word(reader.addr["gSaveLoadState"]), 1)
        if profile_deck is not None:
            loaded = reader.cpu.mem_read(reader.profile + 0xEC, len(profile_deck))
            expect("saved player deck", loaded == profile_deck, True)
        actual_generation = reader.word(reader.addr["gSaveDirectoryGeneration"]) & 0xFFFF
        expect("loaded generation", actual_generation, generation)
        expect("no repair writes", all(kind == "read" for kind, _, _ in reader.transfers), True)
        if available is not None:
            expect("loaded capacity", reader.call("Save_CountAvailableBlocks"), available)
        expect("loaded count", reader.call("Save_CountDownloadEntries"), len(records))
        for expected in records:
            slot = expected[0]
            reader.cpu.mem_write(ARGUMENT, b"\xA5" * (SIZE + 1))
            expect("read duelist", reader.call("Save_ReadDownload", slot, ARGUMENT, 1), 1)
            actual = reader.cpu.mem_read(ARGUMENT, TAG - DATA + 1)
            expect(f"slot {slot} counters", tuple(actual[0x5E:0x61]), tuple(expected[COUNTS:COUNTS + 3]))
            expect(f"slot {slot} payload and guard", actual == expected[DATA:TAG] + b"\xA5", True)
            expect("read full record", reader.call("Save_ReadFile", DOWNLOAD, slot, ARGUMENT, 1), 0)
            expect(f"slot {slot} metadata and data", reader.cpu.mem_read(ARGUMENT, SIZE) == expected, True)
        expect("unchanged cartridge on load", reader.backup == image, True)


def scenario(root, table, limit, codes, identities, outcomes, target, *, interrupt=False, overlay=7, second_id=1):
    """Read the second entry. The writer looks up the destination independently."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        module = f"ov{overlay:03d}"
        # Growth probes insert padding before the first function in overlay 18.
        save.cpu.mem_write(table[module][1], (root / f"build/arm9_{module}.bin").read_bytes())
        if overlay == 18:
            # This dialog installs a VBlank callback during the profile commit.
            save.cpu.mem_map(0x04000000, 0x1000)
        records = [
            record(0, codes[0], identities[0], (8, 9, 10)),
            record(1, codes[1], identities[1], (98, 99, 254), identifier=second_id),
        ]
        seed(save, records)
        if overlay == 7 and interrupt:
            check_cursor(save)
            request_download(save, 0x2002, [(0, records[0])])
        for step, outcome in enumerate(outcomes):
            before = save.backup.copy()
            if overlay == 7:
                request_download(save, 0x2001, [(1, records[1])])
            resolve(save, outcome, overlay, second_id)
            generation = save.word(save.addr["gSaveDirectoryGeneration"]) & 0xFFFF
            expect("profile then download", generation, 5 + 2 * step)
            if interrupt and step == 0:
                # The profile is already published. Withhold the download directory only.
                base = DIRECTORIES[generation & 1]
                interrupted = save.backup.copy()
                interrupted[base:base + DIR_SIZE] = before[base:base + DIR_SIZE]
                reload_records(root, interrupted, records, generation - 1)
            changed = bytearray(records[target])
            changed[DATA:TAG] = records[1][DATA:TAG]
            index = COUNTS + outcome - 1
            if changed[index] < limit:
                changed[index] += 1
            records[target] = bytes(changed)
            reload_records(root, save.backup, records, generation)


def fixed_clock(cpu, pc, size, user):
    # Wednesday, February 28, 2024. The linked RTC conversion must reach leap day.
    cpu.mem_write(cpu.reg_read(UC_ARM_REG_R0), struct.pack("<4I", 24, 2, 28, 3))
    cpu.mem_write(cpu.reg_read(UC_ARM_REG_R1), struct.pack("<3I", 12, 34, 56))
    cpu.reg_write(UC_ARM_REG_R0, 0)
    cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))


def check_import(root, mode, tag, preserve):
    """The same identity still replaces the coded record outside result mode."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        records = [record(0, 10, 123, (8, 9, 10)), record(1, 0, 123, (98, 99, 254))]
        seed(save, records)
        save.cpu.mem_write(ARGUMENT, records[1][DATA:TAG])
        dest, label = ARGUMENT + 0x200, ARGUMENT + 0x400
        expect("identity lookup", save.call("Save_FindDownloadByIdentity", dest, label, ARGUMENT), 1)
        expect("first identity", save.cpu.mem_read(dest, TAG - DATA) == records[0][DATA:TAG], True)
        expect("first tag", save.cpu.mem_read(label, 1)[0], records[0][TAG])
        rtc = save.addr["RTC_GetDateTime"]
        hook = save.cpu.hook_add(UC_HOOK_CODE, fixed_clock, begin=rtc, end=rtc)
        hooks.callback(save.cpu.hook_del, hook)
        expect(f"mode {mode} import", save.call("Save_WriteDownload", ARGUMENT, tag, mode, int(preserve)), 1)
        expected = bytearray(records[0])
        expected[DATA:TAG] = records[1][DATA:TAG]
        if preserve:
            expected[COUNTS:COUNTS + 3] = records[0][COUNTS:COUNTS + 3]
        if tag:
            expected[TAG] = tag
        if mode == 3:
            expiry = 12 | (31 << 4) | (23 << 9) | (59 << 14) | (59 << 20), 99
        else:
            expiry = 2 | (29 << 4) | (12 << 9) | (34 << 14) | (56 << 20), 24
        struct.pack_into("<II", expected, 4, *expiry)
        reload_records(root, save.backup, [bytes(expected), records[1]], 4)


def check_keys(root, table, limit, menu_limit, menu_only, separate):
    # Only the mixed-code collision changes destination under the edit.
    target = 1 if separate else 0
    scenario(root, table, menu_limit, (10, 0), (123, 123), (1,), target, interrupt=True, overlay=18)
    if menu_only:
        return
    scenario(root, table, limit, (10, 0), (123, 123), (1,), target, interrupt=True)
    # Visible row 0 maps to position 1, ID 189 and request 190.
    scenario(root, table, limit, (10, 0), (123, 456), (1,), 1, second_id=189)
    # Two uncoded entries still compare by the second word of a type 3 identity.
    scenario(root, table, limit, (0, 0), (123, 456), (1,), 1)
    scenario(root, table, limit, (0, 0), (123, 123), (1,), 0)
    # A nonzero incoming code still selects the first matching code.
    scenario(root, table, limit, (10, 20), (123, 123), (1,), 1)
    scenario(root, table, limit, (20, 20), (123, 456), (1,), 0)
    for mode, tag, preserve in ((0, 0, False), (1, 0, True), (3, 0, False), (3, 11, True)):
        check_import(root, mode, tag, preserve)


def verify(root, limit, menu_limit, menu_only, separate=False, keys_only=False):
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    check_keys(root, table, limit, menu_limit, menu_only, separate)
    if keys_only:
        return
    # The 99 cap must leave 254 intact.
    keys = (10, 20), (123, 123)
    outcomes = (1, 2, 3, 1, 3)
    scenario(root, table, menu_limit, *keys, outcomes, 1, interrupt=True, overlay=18)
    if not menu_only:
        scenario(root, table, limit, *keys, outcomes, 1, interrupt=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--limit", type=int, default=255, choices=(99, 255), help="expected overlay 7 limit")
    group.add_argument("--menu-only", action="store_true", help="only run the overlay 18 save and reload")
    parser.add_argument("--menu-limit", type=int, default=255, choices=(99, 255), help="expected overlay 18 limit")
    parser.add_argument("--keys-only", action="store_true", help="skip repeated counter saturation checks")
    parser.add_argument("--separate-coded", action="store_true", help="expect result mode to keep coded downloads separate")
    args = parser.parse_args()
    for link in args.links:
        verify(link, args.limit, args.menu_limit, args.menu_only, args.separate_coded, args.keys_only)
        checks = ["overlay 18", "interrupted write", f"mixed keys to ID {int(args.separate_coded)}"]
        if not args.menu_only:
            checks.extend(["overlay 7", "duplicate keys", "imports in modes 0, 1 and 3"])
        if not args.keys_only:
            checks.append(f"menu cap {args.menu_limit}")
            if not args.menu_only:
                checks.append(f"duel cap {args.limit}")
        print(f"{link} OK: {', '.join(checks)}")
