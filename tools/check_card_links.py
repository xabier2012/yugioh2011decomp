"""Replay the Deck Construction link lookup, deduplication and visible sort."""

import argparse
import struct
import time
import zlib
from pathlib import Path

from check_card_order import (
    BREEDING,
    CONTEXT,
    DRAGON,
    INCUBATOR,
    INDICES,
    SCATTER,
    cartridge,
    prepare_menu,
    row_names,
    tables,
)
from check_display_cells import SCRATCH, expect
from check_exchange_menu import COLLECTION, FLAGS
from check_story_save import PROFILE_SIZE
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

ROM = "yugioh2011_eur.nds"
LINKS = 0x023C4000
RELATED = 4


def blue_eyes_tables(base, edited, original):
    """The PAC ROM must differ only in record 945, leaving the ARM link intact."""
    expected = bytearray((base / ROM).read_bytes())
    table = original["card_link.bin"]
    offset = expected.find(table)
    if offset < 0 or expected.find(table, offset + 1) >= 0:
        raise SystemExit("expected one uncompressed link table in the base ROM")
    expect("single-member group", struct.unpack_from("<HH", table, 945 * 4), (7184, 128))
    expect("group size", sum(t == 128 for _, t in struct.iter_unpack("<HH", table)), 1)
    struct.pack_into("<HH", expected, offset + 945 * 4, 7315, 4007)
    expect("only the Incubator link changed", edited.read_bytes() == expected, True)
    return tables(edited)


def check(link, data, save, owned_first, *, blue_eyes=False):
    menu = prepare_menu(link, save, data["card_sort_e.bin"])
    cpu, addr = menu.cpu, menu.addr
    before = cpu.mem_read(menu.profile, PROFILE_SIZE)

    def call(name, *args):
        return menu.call("CardList_" + name, CONTEXT, *args, thumb=False, limit=4000000)

    def word(offset):
        return int.from_bytes(cpu.mem_read(CONTEXT + offset, 4), "little")

    def load(cpu, pc, size, data):
        cpu.reg_write(UC_ARM_REG_R0, LINKS)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    menu.call("func_ov008_0214c840", 0, thumb=False)
    expect("related list", int.from_bytes(cpu.mem_read(addr["data_ov008_0217c9a8"], 4), "little"), RELATED)
    cpu.mem_write(addr["gCardListFilters"], b"\xff" * 70)
    cpu.mem_write(LINKS, data["card_link.bin"])
    entry = addr["File_Load"] & ~1
    hook = cpu.hook_add(UC_HOOK_CODE, load, begin=entry, end=entry)
    for _ in range(2):
        expect("load", call("LoadLinks"), 1)
        expect("link table", int.from_bytes(cpu.mem_read(SCRATCH + 0x40, 4), "little"), LINKS)
        expect("buffer reused", word(0x1D938), 0x02360000)
    cpu.hook_del(hook)
    expect("spent card acquired", menu.call("Card_WasAcquired", 7128), 1)
    expect("no copies left", menu.call("Card_GetOwnedCount", 7128), 0)
    expect("one CID buffer", menu.events, [("alloc", 4306 * 2, 16, 0)])
    buffer = word(0x1D938)
    raw = menu.call("Card_FindLinkedCards", 6994, buffer, limit=4000000)
    expect("raw count", raw, 4)
    expect("overlapping links", struct.unpack("<4H", cpu.mem_read(buffer, 8)), (6800, 6800, 7128, 7315))
    for cid, present in ((6994, 1), (4007, int(blue_eyes))):
        expect("probe", call("FindLinks", cid, 1, 0), 1)
        expect("available", call("GetLinkCount"), present)
        expect("probe preserves buffer", struct.unpack("<4H", cpu.mem_read(buffer, 8)), (6800, 6800, 7128, 7315))

    def rows(offset, count):
        return list(struct.iter_unpack("<HBx", cpu.mem_read(CONTEXT + offset, 4 * count))) if count else []

    def display(cid, source, visible):
        count = len(source)
        expect("display", call("FindLinks", cid, 0, 1), 1)
        expect("unique count", call("GetLinkCount"), count)
        expect("CID lookup", [call("GetLinkCid", i) for i in range(count + 1)], [*source, 0])
        for offset in (0x12948, 0x12952, 0x1D460, 0x1D46A):
            value, = struct.unpack("<H", cpu.mem_read(CONTEXT + offset + 2 * RELATED, 2))
            expect(f"count at {offset:#x}", value, count)
        expect("CID rows", rows(0x12548, count), [(cid, 1) for cid in source])
        expect("visible rows", rows(0x1CC60, count), [(cid, 1) for cid in visible])

    # The profile still has the acquisition flag for 7128, but no copies.
    call("SetSortMode", RELATED, 1)
    display(6994, [6800, 7128, 7315], [6800, 7315, 7128] if owned_first else [6800, 7128, 7315])
    extra = [4007] if blue_eyes else []
    source = extra + [6800, 6994, 7128]
    frame = [6800, 6994, 7128] if owned_first else [6800, 7128, 6994]
    display(7315, source, extra + frame)
    call("SetSortMode", RELATED, 0)
    display(7315, source, [7128, 6994, 6800] + extra)
    inverse = [7315] if blue_eyes else []
    display(4007, inverse, inverse)
    display(0x0ED8, inverse, inverse)  # Alternate Blue-Eyes artwork
    expect("profile after sorting", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)

    # Enable the old group's sole member and both of its direct peers.
    # Clearing just the discovery bit for Blue-Eyes should hide the new link.
    flags = menu.profile + COLLECTION + FLAGS
    for index in (2374, 2389, 2392):
        cpu.mem_write(flags + index, b"\x19")
    cpu.mem_write(flags + 245, b"\x18")
    display(7184, [7169, 7189], [7169, 7189])
    display(7315, [6800, 6994, 7128], [7128, 6994, 6800])
    for index in (2374, 2389, 2392, 245):
        pos = COLLECTION + FLAGS + index
        cpu.mem_write(flags + index, bytes(before[pos:pos + 1]))
    for _ in range(2):
        expect("release", call("FreeLinks"), 1)
        expect("cleared pointer", word(0x1D938), 0)
    expect("one release", menu.events.count(("free", buffer)), 1)
    expect("unchanged profile", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)
    print(f"{link} OK: linked rows, duplicate, frame and ABC order, owned first = {owned_first}, "
          f"Blue-Eyes link = {blue_eyes}")


def play(root, owned_first, *, blue_eyes=False):
    """Select Incubator in Deck Construction and open its related cards."""
    from check_melonds_exchange import STEPS, STORY, press
    from check_melonds_purchase import HELP, TITLE
    from check_melonds_shop import tap_screen
    from check_melonds_title import HEIGHT, WIDTH, run_window

    grey = 0xCFDB756F
    collection = (BREEDING, INCUBATOR, SCATTER, grey)
    related = (INCUBATOR, grey, SCATTER, BREEDING) if owned_first else (INCUBATOR, grey, BREEDING, SCATTER)
    if blue_eyes:
        related = (INCUBATOR, DRAGON, grey, BREEDING)
    steps = [
        ("Continue", STEPS[0][1], STEPS[0][2], "A"),
        ("structure deck", STEPS[2][1], STEPS[2][2], "A"),
        ("Story", STORY, STEPS[4][2], "Down"),
        ("Duelist Menu", (55, 197, 196, 211), 0x738047C9, "A"),
        ("Deck Construction", HELP, 0x3B6241BA, "A"),
        ("empty deck", TITLE, 0xD1A3FDAF, (47, 179)),
        ("collection", TITLE, 0x82F87AB9, (112, 81)),
        ("Incubator", TITLE, 0x148F3702, "A"),
        ("actions", TITLE, 0x148F3702, (55, 61)),
        ("first link", TITLE, 0x5CCDB588 if blue_eyes else 0x60156CFF, "Down"),
        ("second link", TITLE, 0x60156CFF if blue_eyes else 0xD7159934 if owned_first else 0x82F87AB9, None),
    ]
    moved = 0

    def inspect(user, hwnd, image):
        nonlocal moved
        if time.monotonic() - moved < 0.9:
            return
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")
        name, box, signature, action = steps[0]
        actual = zlib.crc32(screen.crop(box).tobytes())
        if actual != signature:
            return
        if name in ("Continue", "Story", "Duelist Menu", "empty deck"):
            time.sleep(1.3)
        if name in ("collection", "Incubator"):
            expect(name, row_names(screen), collection)
        if name == "actions" and row_names(screen)[0] != 0xD55779C9:
            return
        if name in ("first link", "second link"):
            expect(name, row_names(screen), related)
        if action is None:
            return True
        if isinstance(action, tuple):
            tap_screen(user, hwnd, *action)
        else:
            press(user, hwnd, action, 0.12)
        moved = time.monotonic()
        steps.pop(0)

    if not run_window(root, 125, inspect):
        raise SystemExit(f"timeout waiting for {steps[0][0]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    edit = parser.add_mutually_exclusive_group()
    edit.add_argument("--owned-first", type=Path, help="link with CARD_LINKS_OWNED_FIRST enabled")
    edit.add_argument("--blue-eyes", type=Path, metavar="ROM", help="PAC ROM linking Incubator to Blue-Eyes")
    parser.add_argument("--melonds", type=Path, help="check the selected link in English Deck Construction on Windows")
    args = parser.parse_args()
    save = cartridge(args.base, (*INDICES, 2110), spent=(2334,))
    data = tables(args.base / ROM)
    check(args.base, data, save, False)
    if args.owned_first:
        expect("unchanged card tables", tables(args.owned_first / ROM) == data, True)
        check(args.owned_first, data, save, True)
    if args.blue_eyes:
        edited = blue_eyes_tables(args.base, args.blue_eyes, data)
        check(args.base, edited, save, False, blue_eyes=True)
    if args.melonds:
        from check_melonds_exchange import field_session

        link = args.owned_first or args.base
        rom = args.blue_eyes or link / ROM
        with field_session(args.melonds, args.base, save, trade=True, resume=True, rom=rom) as (_, root, _):
            play(root, args.owned_first is not None, blue_eyes=bool(args.blue_eyes))
        print(f"{rom} melonDS OK: Incubator, related rows and first two titles")


if __name__ == "__main__":
    main()
