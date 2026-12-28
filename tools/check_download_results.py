"""Run both result dialogs, then load both downloads on a fresh ARM CPU."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_rpg_paths import STACK, Replay
from check_shift import overlays
from check_story_save import ARGUMENT, DIR_SIZE, DIRECTORIES, LOCK, StorySave

DOWNLOAD = 2
SIZE = 0x154
DATA = 0x0C
TAG = 0x14C
COUNTS = DATA + 0x5E


def record(slot, code, identity, counts):
    """Make distinct metadata, duelist and deck bytes even for duplicate keys."""
    image = bytearray(SIZE)
    image[0] = slot
    struct.pack_into("<II", image, 4, (1 + slot) | (18 << 4), 35 + slot)
    image[DATA:TAG] = bytes([0x21 + slot]) * (TAG - DATA)
    struct.pack_into("<III", image, DATA, 3 << 11, identity, 100 + slot)
    image[DATA + 0x33] = code
    image[COUNTS:COUNTS + 3] = bytes(counts)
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
    for slot, image in enumerate(records):
        # The normal download writer merges matching keys. Seed both IDs directly.
        save.cpu.mem_write(ARGUMENT, image + bytes(3 * 128 - SIZE))
        save.cpu.mem_write(STACK, struct.pack("<II", 1, 1))  # CRC32, standalone
        expect("seed record", save.call("Save_WriteFile", ARGUMENT, DOWNLOAD, slot, SIZE), 0)
    expect("seed count", save.call("Save_CountDownloadEntries"), 2)


def resolve(save, outcome, overlay):
    setup = save.addr["gDuelSetup"]
    dialog = save.addr["sDuelMenuDialog" if overlay == 7 else "gMainMenuDialog"]
    update = "DuelDialog_Update" if overlay == 7 else "MainMenuDialog_Update"
    save.cpu.mem_write(dialog, bytes(0x34))
    save.store(dialog, 1)
    save.store(dialog + 4, 1)
    save.store(dialog + 0x18, 8)
    save.store(dialog + 0x20, 3 << 16)
    save.store(setup + 0x7E0, 2)  # Request slot 1.
    save.store(setup + 0x790, outcome)
    expect("active dialog", save.call(update, dialog, thumb=False), 0)
    expect("consumed request", save.word(setup + 0x7E0), 0)
    expect("closing dialog", save.word(dialog), 2)


def reload_records(root, image, records, generation):
    with ExitStack() as hooks:
        reader = cartridge(root, hooks)
        reader.backup[:] = image
        expect("normal load", reader.call("Save_Load"), 1)
        expect("valid profile", reader.word(reader.addr["gSaveLoadState"]), 1)
        actual_generation = reader.word(reader.addr["gSaveDirectoryGeneration"]) & 0xFFFF
        expect("loaded generation", actual_generation, generation)
        expect("no repair writes", all(kind == "read" for kind, _, _ in reader.transfers), True)
        expect("loaded count", reader.call("Save_CountDownloadEntries"), 2)
        for slot, expected in enumerate(records):
            reader.cpu.mem_write(ARGUMENT, b"\xA5" * (SIZE + 1))
            expect("read duelist", reader.call("Save_ReadDownload", slot, ARGUMENT, 1), 1)
            actual = reader.cpu.mem_read(ARGUMENT, TAG - DATA + 1)
            expect(f"slot {slot} counters", tuple(actual[0x5E:0x61]), tuple(expected[COUNTS:COUNTS + 3]))
            expect(f"slot {slot} payload and guard", actual == expected[DATA:TAG] + b"\xA5", True)
            expect("read full record", reader.call("Save_ReadFile", DOWNLOAD, slot, ARGUMENT, 1), 0)
            expect(f"slot {slot} metadata and data", reader.cpu.mem_read(ARGUMENT, SIZE) == expected, True)
        expect("unchanged cartridge on load", reader.backup == image, True)


def scenario(root, table, limit, codes, identities, outcomes, target, *, interrupt=False, overlay=7):
    """The dialog reads ID 1. The writer looks up the destination independently."""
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
            record(1, codes[1], identities[1], (98, 99, 254)),
        ]
        seed(save, records)
        for step, outcome in enumerate(outcomes):
            before = save.backup.copy()
            resolve(save, outcome, overlay)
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


def verify(root, limit, menu_limit, menu_only):
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    # Same type 3 key, distinct codes. The 99 cap must leave 254 intact.
    keys = (10, 20), (123, 123)
    outcomes = (1, 2, 3, 1, 3)
    scenario(root, table, menu_limit, *keys, outcomes, 1, interrupt=True, overlay=18)
    if menu_only:
        return
    scenario(root, table, limit, *keys, outcomes, 1, interrupt=True)
    # For incoming code zero, these type 3 identities compare only the second word.
    scenario(root, table, limit, (0, 0), (123, 456), (1,), 1)
    scenario(root, table, limit, (0, 0), (123, 123), (1,), 0)
    # A zero incoming code can even match a coded record by identity.
    scenario(root, table, limit, (10, 0), (123, 123), (1,), 0)
    # A duplicate nonzero code selects the lowest ID even for different identities.
    scenario(root, table, limit, (20, 20), (123, 456), (1,), 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--limit", type=int, default=255, choices=(99, 255), help="expected overlay 7 limit")
    group.add_argument("--menu-only", action="store_true", help="only run the overlay 18 save and reload")
    parser.add_argument("--menu-limit", type=int, default=255, choices=(99, 255), help="expected overlay 18 limit")
    args = parser.parse_args()
    for link in args.links:
        verify(link, args.limit, args.menu_limit, args.menu_only)
        extra = "" if args.menu_only else f", overlay 7 cap {args.limit} and duplicate keys"
        print(f"{link} OK: download results, overlay 18 cap {args.menu_limit}, interrupted write{extra}")
