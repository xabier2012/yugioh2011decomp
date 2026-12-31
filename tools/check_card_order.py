"""Check an English row swap or the initial ABC setting in the All Cards list."""

import argparse
import struct
import time
import zlib
from pathlib import Path

import card_sort
import pac
from check_card_list import cartridge
from check_display_cells import SCRATCH, expect
from check_shop_packs import Shop
from check_story_save import PROFILE_SIZE, PROFILES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

INDICES = (2334, 2503, 2242, 245)
CIDS = (7128, 7315, 6994, 4007)
CONTEXT = 0x02370000
RANKS = 0x02350000


def tables(rom):
    files = pac.nitrofs_files(rom.read_bytes())
    return dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))


def prepare_menu(link, save, ranks):
    menu = Shop(link)
    menu.reset(50)
    cpu = menu.cpu
    cpu.mem_write(menu.profile, save[PROFILES[1]:PROFILES[1] + PROFILE_SIZE])
    cpu.mem_write(menu.table["ov008"][1], (link / "build/arm9_ov008.bin").read_bytes())
    cpu.ctl_flush_tb()
    for name in ("Heap_Alloc", "Heap_Free"):
        pc = menu.addr[name]
        cpu.hook_add(UC_HOOK_CODE, menu.hook, name, begin=pc, end=pc)
    menu.allocation = 0x02360000
    cpu.mem_write(RANKS, ranks)
    cpu.mem_write(SCRATCH + 0x0C, struct.pack("<I", RANKS))

    # Stop row formatting from reading the names and icons after the sort.
    def skip_formatting(cpu, pc, size, data):
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    pc = menu.addr["func_ov008_0215524c"]
    cpu.hook_add(UC_HOOK_CODE, skip_formatting, begin=pc, end=pc)
    return menu


def check_order(link, save, ranks, expected):
    menu = prepare_menu(link, save, ranks)
    cpu = menu.cpu
    before = cpu.mem_read(menu.profile, PROFILE_SIZE)
    expect("build All Cards", menu.call("func_ov008_02154570", CONTEXT, 0, thumb=False, limit=8000000), 1)
    records = CONTEXT + 0xDA00
    count, = struct.unpack("<H", cpu.mem_read(CONTEXT + 0x12948, 2))
    expect("row count", count, len(CIDS))

    def rows(records):
        return list(struct.iter_unpack("<HBx", cpu.mem_read(records, count * 4)))

    expect("before sorting", rows(records), [(cid, 1) for cid in sorted(CIDS)])

    # Disable the list filters so every acquired card stays visible.
    cpu.mem_write(menu.addr["data_ov008_021fd1a8"], b"\xff" * 14)
    visible = CONTEXT + 0x16D18
    # Exercise both pure name order and the frame-first comparison used at entry.
    for mode, mask, order in ((0, 1, expected), (1, 0x8002, (4007, *expected[:3]))):
        cpu.mem_write(menu.addr["data_ov008_021fd190"], struct.pack("<H", mode))
        expect("sort All Cards", menu.call("func_ov008_021541f0", CONTEXT, 0, thumb=False), 1)
        expect("sort mask", int.from_bytes(cpu.mem_read(menu.addr["data_ov008_021fd18c"], 2), "little"), mask)
        expect("visible count", int.from_bytes(cpu.mem_read(CONTEXT + 0x1D46A, 2), "little"), count)
        expect(f"mode {mode}", rows(visible), [(cid, 1) for cid in order])
    menu.call("func_020948e8", visible, count, 4, menu.addr["func_ov008_02155ee8"])
    expect("CID order", rows(visible), [(cid, 1) for cid in sorted(CIDS)])
    expect("unchanged profile", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)


def initial_rows(link, save, ranks, pack, mode):
    menu = prepare_menu(link, save, ranks)
    cpu = menu.cpu
    modes = menu.addr["data_ov008_021fd190"]
    filters = menu.addr["data_ov008_021fd1a8"]
    cpu.mem_write(modes, struct.pack("<5h", *([2] * 5)))
    cpu.mem_write(filters, b"\x22" * 70)
    before = cpu.mem_read(menu.profile, PROFILE_SIZE)
    expect("open list", menu.call("CardList_InitView", CONTEXT, pack, thumb=False, limit=8000000), 1)
    expect("sort slots", struct.unpack("<5h", cpu.mem_read(modes, 10)), (mode, 2, 2, 2, 2))
    expect("filter slots", cpu.mem_read(filters, 70), b"\xff" * 14 + b"\x22" * 56)
    expect("pack", int.from_bytes(cpu.mem_read(CONTEXT + 0xD8E0, 4), "little"), pack)
    expect("grouping", int.from_bytes(cpu.mem_read(CONTEXT + 0xD9FC, 4), "little"), int(pack != 0))
    expect("unchanged profile", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)
    count = int.from_bytes(cpu.mem_read(CONTEXT + 0x1D46A, 2), "little")
    expect("visible count", count, 50 if pack else len(CIDS))
    return list(struct.iter_unpack("<HBx", cpu.mem_read(CONTEXT + 0x16D18, count * 4)))


def check_initial(link, mod, save):
    original = tables(link / "yugioh2011_eur.nds")
    expect("unchanged card tables", tables(mod / "yugioh2011_eur.nds") == original, True)
    ranks = original["card_sort_e.bin"]
    frame = (CIDS[-1], *CIDS[:-1])
    expect("initial frame order", initial_rows(link, save, ranks, 0, 1), [(cid, 1) for cid in frame])
    expect("initial ABC order", initial_rows(mod, save, ranks, 0, 0), [(cid, 1) for cid in CIDS])
    original_pack = initial_rows(link, save, ranks, 32, 1)
    expect("pack 32", initial_rows(mod, save, ranks, 32, 1), original_pack)
    print("All Cards ARM OK: initial ABC order, seven cleared filters and all 50 pack 32 rows unchanged")


def check(link, edited, save):
    original = tables(link / "yugioh2011_eur.nds")
    changed = tables(edited)
    ranks, inverse = card_sort.filenames("e")
    expect("only English sort tables changed",
           {name for name in original.keys() | changed.keys() if original.get(name) != changed.get(name)},
           {ranks, inverse})
    order = card_sort.unpack(original[ranks], original[inverse])
    expect("original first three rows", order[:3], INDICES[:3])
    moved = card_sort.unpack(changed[ranks], changed[inverse])
    expect("only first two rows exchanged", moved == (order[1], order[0], *order[2:]), True)
    check_order(link, save, original[ranks], CIDS)
    check_order(link, save, changed[ranks], (CIDS[1], CIDS[0], *CIDS[2:]))
    print("All Cards ARM OK: English ranks, inverse order, name and frame modes, CID control")


# Match the white lettering independently of the color behind each row.
BREEDING = 0x9DD047FC
INCUBATOR = 0x457296B5
SCATTER = 0xE9B71686
DRAGON = 0xEC542AEB


def row_names(screen):
    def name(y):
        red = screen.crop((27, y, 185, y + 14)).getchannel("R")
        return zlib.crc32(red.point(lambda value: int(value > 200)).tobytes())

    return tuple(name(y) for y in range(232, 329, 32))


def play(root, *, initial_abc=False):
    from check_melonds_exchange import STEPS, STORY, press
    from check_melonds_purchase import HELP, TITLE
    from check_melonds_shop import tap_screen
    from check_melonds_title import HEIGHT, WIDTH, run_window

    steps = [
        STEPS[0], STEPS[2],
        ("Story", STORY, STEPS[4][2], "Down"),
        ("Duelist Menu", (55, 197, 196, 211), 0x738047C9, "A"),
        ("deck", HELP, 0x3B6241BA, "Down"),
        ("turbo deck", HELP, 0xB6134BEB, "Down"),
        ("Get Cards", HELP, 0x5763B792, "Down"),
        ("Card List", HELP, 0xE03CB2ED, "A"),
        ("All Cards", TITLE, 0xDF67C575, "A"),
    ]
    if initial_abc:
        abc = (BREEDING, INCUBATOR, SCATTER, DRAGON)
        steps.extend([
            ("ABC order", TITLE, 0x82F87AB9, (112, 81)),
            ("second card", TITLE, 0x148F3702, None),
        ])
    else:
        abc = (INCUBATOR, BREEDING, SCATTER, DRAGON)
        steps.extend([
            ("frame order", TITLE, 0x5CCDB588, (40, 14)),
            ("sort menu", (32, 223, 52, 241), 0xA3192279, (42, 39)),
            ("ABC order", TITLE, 0x148F3702, (112, 81)),
            ("second card", TITLE, 0x82F87AB9, None),
        ])
    moved = 0

    def inspect(user, hwnd, image):
        nonlocal moved
        if time.monotonic() - moved < 0.7:
            return
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        name, box, expected, button = steps[0]
        if crc(box) != expected:
            return
        if name == "All Cards" and crc((96, 196, 157, 209)) != 0x5D4D23CD:
            return
        if name in ("frame order", "ABC order") and crc((82, 199, 245, 214)) != 0xF190D7B5:
            return
        if name in ("Continue", "Story", "Duelist Menu", "All Cards"):
            time.sleep(1.3)
        if name == "frame order":
            expect(name, row_names(screen), (DRAGON, INCUBATOR, BREEDING, SCATTER))
        if name in ("ABC order", "second card"):
            expect(name, row_names(screen), abc)
        if button is None:
            return True
        if isinstance(button, tuple):
            tap_screen(user, hwnd, *button)
        else:
            press(user, hwnd, button, 0.12)
        moved = time.monotonic()
        steps.pop(0)

    if not run_window(root, 125, inspect):
        raise SystemExit(f"timeout waiting for {steps[0][0]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path, help="original link with main and overlay 8")
    case = parser.add_mutually_exclusive_group(required=True)
    case.add_argument("edited", type=Path, nargs="?", help="PAC ROM with the first two English rows swapped")
    case.add_argument("--initial-abc", type=Path, metavar="LINK", help="mod link with All Cards opening in ABC order")
    parser.add_argument("--melonds", type=Path, help="also open All Cards in Windows melonDS 1.1")
    args = parser.parse_args()
    save = cartridge(args.link, INDICES)
    if args.initial_abc:
        check_initial(args.link, args.initial_abc, save)
        rom = args.initial_abc / "yugioh2011_eur.nds"
    else:
        check(args.link, args.edited, save)
        rom = args.edited
    if args.melonds:
        from check_melonds_exchange import field_session

        with field_session(args.melonds, args.link, save, trade=True, resume=True, rom=rom) as (_, root, _):
            play(root, initial_abc=bool(args.initial_abc))
        print("All Cards melonDS OK: row order and both card titles")


if __name__ == "__main__":
    main()
