"""Check which pack lists appear and which cards they contain after a pack edit."""

import argparse
import struct
import time
import zlib
from pathlib import Path

import pac
from card_prop import cids_by_index
from check_display_cells import SCRATCH, expect
from check_exchange_menu import COLLECTION, FLAGS
from check_melonds_exchange import NOTICE, STEPS, STORY, field_session, press
from check_melonds_menu_save import (
    LIST_NOTICE,
    check_card_list,
    check_save,
    stage_card_list,
)
from check_melonds_purchase import HELP, TITLE
from check_melonds_shop import start
from check_melonds_title import HEIGHT, WIDTH, run_window
from check_menu_unlocks import Menu
from check_story_save import PROFILE_SIZE, PROFILES
from unicorn import UC_HOOK_CODE

HARPIE = 1636
WOODBORG = 1635


def tables(rom):
    files = pac.nitrofs_files(rom.read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    return cards["card_pack.bin"], cids_by_index(cards["card_intid.bin"])


def members(table, pack):
    slot = int(32 <= pack <= 42)
    return [i for i, value in enumerate(table[3 + slot::8]) if value == pack]


def cartridge(link, indices, *, language=1, spent=()):
    """Sign a temporary collection with the requested three-bit profile language."""
    if not 0 <= language <= 7:
        raise ValueError("invalid profile language")
    deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
    data = bytearray(stage_card_list(start(link, deck, salida=True, pack_total=50)))
    profile = PROFILES[1]
    data[profile + 0x2439] = (data[profile + 0x2439] & 0xF8) | language
    for index in indices:
        # A spent card keeps its acquisition flags but has no copies left.
        if index not in spent:
            data[profile + COLLECTION + index // 2] |= 1 << (4 * (index % 2))
        data[profile + COLLECTION + FLAGS + index] = 0x19
    end = profile + PROFILE_SIZE - 4
    struct.pack_into("<I", data, end, zlib.crc32(data[profile:end]))
    return bytes(data)


def check_table(original, edited, moved):
    expected = bytearray(original)
    expect("Harpie Girl pack", expected[8 * HARPIE + 3], 6)
    if moved:
        expected[8 * HARPIE + 3] = 5
    expect("pack table matches the single-card edit", edited == expected, True)


def check_lists(link, save, table, cids, acquired, minimum, moved):
    """Run the menu unlock, the list selector and the card record builder in order."""
    menu = Menu(link)
    menu.reset(50)
    cpu = menu.cpu
    profile = menu.profile
    cpu.mem_write(profile, save[PROFILES[1]:PROFILES[1] + PROFILE_SIZE])
    cpu.mem_write(int.from_bytes(cpu.mem_read(SCRATCH + 0x10, 4), "little"), table)
    expect("new RISE list", menu.menu_call("MainMenu_UnlockCardLists"), int(minimum == 79))
    expect("already checked", menu.menu_call("MainMenu_UnlockCardLists"), 0)
    expect("RISE flag", menu.call("Save_TestEventFlag", 5), 32 if minimum == 79 else 0)

    cpu.mem_write(menu.table["ov008"][1], (link / "build/arm9_ov008.bin").read_bytes())
    cpu.ctl_flush_tb()
    for name in ("Heap_Alloc", "Heap_Free"):
        pc = menu.addr[name]
        cpu.hook_add(UC_HOOK_CODE, menu.hook, name, begin=pc, end=pc)
    menu.allocation = 0x02360000
    context = 0x02370000
    rise = (6, 807, 42, 52) if moved else (6, 792, 42, 53)
    expected = [(0, 9, 42, 4233)]
    if minimum == 79:
        expected.append(rise)

    def selector():
        menu.events.clear()
        expect("selector", menu.call("func_ov008_0216ad10", context, thumb=False, limit=8000000), 1)
        expect("temporary list", menu.events, [("alloc", 0x4348, 4, 0), ("free", menu.allocation)])
        count, = struct.unpack("<I", cpu.mem_read(context + 0x470, 4))
        expect("visible row count", count, len(expected))
        rows = list(struct.iter_unpack("<4I", cpu.mem_read(context + 0x9C, count * 16)))
        expect("list rows", rows, expected)

    selector()
    # Enable an unrelated secondary-slot pack even with zero coverage.
    menu.call("Save_SetEventFlag", 31, 1)
    expected.append((32, 0, 0, 50))
    selector()
    before = cpu.mem_read(profile, PROFILE_SIZE)
    # Call the builder directly even for a locked pack. It does not check the flag.
    for pack in (0, 5, 6, 32):
        indices = members(table, pack) if pack else sorted(acquired)
        records = [(cids[i], int(i in acquired)) for i in indices]
        cpu.mem_write(context, bytes(0x14000))
        expect("card list", menu.call("CardList_BuildPackRows", context, pack, thumb=False, limit=8000000), 1)
        counts = struct.unpack("<H8xH", cpu.mem_read(context + 0x12948, 12))
        expect(f"pack {pack} counts", counts, (len(indices), len(indices)))
        actual = list(struct.iter_unpack("<HBx", cpu.mem_read(context + 0xDA00, 4 * len(indices))))
        expect(f"pack {pack} card IDs and copies before sorting", actual, records)
    expect("unchanged profile", cpu.mem_read(profile, PROFILE_SIZE) == before, True)
    print(f"ARM OK: minimum {minimum}%, RISE unlocked={minimum == 79}, RISE contents {rise[2]}/{rise[3]}")


def play(root, minimum, moved):
    steps = [("Continue", *STEPS[0][1:3], "A")]
    if minimum == 79:
        steps.append(("list notice", NOTICE, LIST_NOTICE, "A"))
    steps.extend([
        ("structure deck", NOTICE, STEPS[2][2], "A"),
        ("Story", STORY, STEPS[4][2], "Down"),
        ("Duelist Menu", (55, 197, 196, 211), 0x738047C9, "A"),
        ("deck", HELP, 0x3B6241BA, "Down"),
        ("turbo deck", HELP, 0xB6134BEB, "Down"),
        ("Get Cards", HELP, 0x5763B792, "Down"),
        ("Card List", HELP, 0xE03CB2ED, "A"),
        ("All Cards", TITLE, 0xDF67C575, "Down" if minimum == 79 else None),
    ])
    if minimum == 79:
        steps.extend([
            ("RISE", TITLE, 0xD40262D9, "A"),
            ("cards", (82, 199, 245, 214), 0x77FDF3A1, None),
        ])
    step = 0
    last = 0.0

    def inspect(user, hwnd, image):
        nonlocal step, last
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        name, box, expected, key = steps[step]
        if crc(box) != expected:
            if step and time.monotonic() - last > 3:
                _, previous, value, button = steps[step - 1]
                if crc(previous) == value:
                    press(user, hwnd, button, 0.11)
                    last = time.monotonic()
            return
        if name == "Story" and crc((55, 197, 196, 211)) != 0x515D3645:
            return
        if name == "All Cards" and crc((96, 196, 157, 209)) != 0x5D4D23CD:
            return
        if name == "All Cards":
            expect("42 acquired cards", crc((196, 176, 251, 191)), 0x8BF2DC01)
            row = crc((18, 244, 131, 256))
            expect("RISE row", row, 0x8DA4AEB7 if minimum == 79 else 0xCB826105)
            if minimum == 79:
                expect("list percentage", crc((191, 244, 217, 256)), 0x27E16ADE if moved else 0xABB70237)
        elif name == "RISE":
            expect("preview percentage", crc((166, 176, 251, 191)), 0xD01B526F if moved else 0x1A4DA631)
        elif name == "cards":
            # The first unowned card still shows its name in the list and the detail panel.
            expect("first row", crc((27, 232, 185, 246)), 0x5656F341 if moved else 0xF728398A)
            expect("selected card", crc(TITLE), 0x6F1FBD98 if moved else 0x0EAA8FD5)
        if key is None:
            return True
        time.sleep(1.6 if name in ("Continue", "Story", "Duelist Menu", "All Cards", "RISE") else 0.85)
        press(user, hwnd, key, 0.11)
        last = time.monotonic()
        step += 1

    if not run_window(root, 110, inspect):
        raise SystemExit(f"timeout waiting for {steps[step][0]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--minimum", type=int, choices=(79, 80), default=80)
    parser.add_argument("--moved-rom", type=Path, help="PAC build with Harpie Girl moved to pack 5")
    parser.add_argument("--melonds", type=Path, help="also open Card List in Windows melonDS 1.1")
    args = parser.parse_args()
    moved = args.moved_rom is not None
    original, cids = tables(args.link / "yugioh2011_eur.nds")
    table = original
    if moved:
        table, other_cids = tables(args.moved_rom)
        expect("unchanged internal IDs", other_cids == cids, True)
    check_table(original, table, moved)
    indices = [i for i in members(original, 6) if i not in (HARPIE, WOODBORG)][:42]
    save = cartridge(args.link, indices)
    check_lists(args.link, save, table, cids, set(indices), args.minimum, moved)
    if args.melonds:
        session = field_session(args.melonds, args.link, save, trade=True, resume=True, rom=args.moved_rom)
        with session as (_, root, path):
            play(root, args.minimum, moved)
            after = path.read_bytes()
            check_save(save, after)
            check_card_list(save, after, args.minimum)
        print("melonDS OK: Card List and saved profile checked")


if __name__ == "__main__":
    main()
