"""Check missing card order and filtering in the RISE OF DESTINY list."""

import argparse
import struct
import zlib
from pathlib import Path

from card_prop import cids_by_index
from check_card_list import cartridge, members
from check_card_order import CONTEXT, play, prepare_menu, tables
from check_display_cells import expect
from check_exchange_menu import COLLECTION
from check_melonds_menu_save import LIST_FLAGS
from check_story_save import PROFILE_SIZE, PROFILES

RISE = 6
HARPIE = 6175
WOODBORG = 6172


def collection(link, data):
    ids = cids_by_index(data["card_intid.bin"])
    pack = members(data["card_pack.bin"], RISE)
    acquired = [i for i in pack if ids[i] not in (WOODBORG, 6202)][:42]
    save = bytearray(cartridge(link, acquired))
    # Open only this booster without changing its card table or unlock threshold.
    profile = PROFILES[1]
    save[profile + LIST_FLAGS] |= 1 << (RISE - 1)
    end = profile + PROFILE_SIZE - 4
    struct.pack_into("<I", save, end, zlib.crc32(save[profile:end]))
    return bytes(save), {ids[i] for i in acquired}, next(i for i in acquired if ids[i] == HARPIE)


def sorted_rows(link, save, ranks, pack, *, spent=None, normals=False):
    menu = prepare_menu(link, save, ranks)
    cpu = menu.cpu
    if spent is not None:
        # Keep the acquired flag but remove the last copy in this ARM run only.
        address = menu.profile + COLLECTION + spent // 2
        value = cpu.mem_read(address, 1)[0] & ~(15 << (4 * (spent % 2)))
        cpu.mem_write(address, bytes([value]))
        expect("still acquired", menu.call("Card_WasAcquired", HARPIE), 1)
    before = cpu.mem_read(menu.profile, PROFILE_SIZE)
    expect("open list", menu.call("CardList_InitView", CONTEXT, pack, thumb=False, limit=8000000), 1)

    if normals:
        menu.call("CardList_SetFilter", CONTEXT, 0, 1, 0, thumb=False)
        expect("filter normals", menu.call("CardList_SortVisibleRows", CONTEXT, 0, thumb=False), 1)

    def rows():
        if pack == RISE:
            expect("source count", int.from_bytes(cpu.mem_read(CONTEXT + 0x12948, 2), "little"), 53)
            expect("filtered count", int.from_bytes(cpu.mem_read(CONTEXT + 0x1D460, 2), "little"), 2 if normals else 53)
        count, = struct.unpack("<H", cpu.mem_read(CONTEXT + 0x1D46A, 2))
        return list(struct.iter_unpack("<HBx", cpu.mem_read(CONTEXT + 0x16D18, count * 4)))

    frame = rows()
    menu.call("CardList_SetSortMode", CONTEXT, 0, 0, thumb=False)
    expect("sort by name", menu.call("CardList_SortVisibleRows", CONTEXT, 0, thumb=False), 1)
    abc = rows()
    expect("unchanged profile", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)
    return frame, abc


def check_buffers(link, save, ranks):
    """Cover both copy sources and every list slot with distinct rows and padding."""
    menu = prepare_menu(link, save, ranks)
    cpu = menu.cpu
    menu.call("func_ov008_0214c840", 0, thumb=False)
    slots = (
        (0xDA00, 0x129D0, 0x16D18, 4306),
        (0x11D48, 0x1B060, 0x1B460, 256),
        (0x12148, 0x1BC60, 0x1BE60, 128),
        (0x12348, 0x1C260, 0x1C460, 128),
        (0x12548, 0x1C860, 0x1CC60, 256),
    )
    cpu.mem_write(CONTEXT + 0xD9FC, struct.pack("<I", 1))
    for slot, (source, filtered, visible, capacity) in enumerate(slots):
        cpu.mem_write(menu.addr["gCardListFilters"] + slot * 14, b"\xff" * 14)
        cpu.mem_write(CONTEXT + 0x12948 + 2 * slot, struct.pack("<H", 2))
        rows = struct.pack("<HBBHBB", HARPIE, 1, 0xAA, WOODBORG, 0, 0xBB)
        source_rows = rows + b"\x11" * (4 * capacity - len(rows))
        cpu.mem_write(CONTEXT + source, source_rows)
        cpu.mem_write(CONTEXT + filtered, b"\x55" * (4 * capacity))
        expect("filter rows", menu.call("CardList_FilterRows", CONTEXT, slot, thumb=False), 1)
        result = cpu.mem_read(CONTEXT + filtered, 4 * capacity)
        expect("filtered columns", result[:8], struct.pack("<HBBHBB", HARPIE, 1, 0x55, WOODBORG, 0, 0x55))
        for use_filter, want in ((0, source_rows), (1, result)):
            expect("copy rows", menu.call("CardList_CopyVisibleRows", CONTEXT, slot, use_filter, thumb=False), 1)
            compact = use_filter and slot == 0
            count = int.from_bytes(cpu.mem_read(CONTEXT + 0x1D46A + 2 * slot, 2), "little")
            expect("visible count", count, 1 if compact else 2)
            expected = want[4:8] + want[4:] if compact else want
            expect("copy capacity", cpu.mem_read(CONTEXT + visible, 4 * capacity) == expected, True)


def check_missing(link, mod, data, save, acquired, harpie, original, abc):
    ranks = data["card_sort_e.bin"]
    expected = tuple([row for row in rows if row[0] not in acquired] for rows in (original, abc))
    expect("missing count", len(expected[0]), 11)
    expect("first two missing", expected[0][:2], [(WOODBORG, 0), (6202, 0)])
    expect("missing frames and ABC", sorted_rows(mod, save, ranks, RISE), expected)
    expect("spent card stays hidden", sorted_rows(mod, save, ranks, RISE, spent=harpie), expected)
    expect("All Cards", sorted_rows(mod, save, ranks, 0), sorted_rows(link, save, ranks, 0))

    full = cartridge(link, members(data["card_pack.bin"], RISE))
    baseline = sorted_rows(link, full, ranks, RISE)
    expect("complete booster", len(baseline[0]), 53)
    expect("keep all when complete", sorted_rows(mod, full, ranks, RISE), baseline)
    normals = [(HARPIE, 1), (WOODBORG, 1)]
    expect("retain active filter", sorted_rows(mod, full, ranks, RISE, normals=True), (normals, normals))
    expect("one missing Normal Monster", sorted_rows(mod, save, ranks, RISE, normals=True),
           ([(WOODBORG, 0)], [(WOODBORG, 0)]))
    check_buffers(mod, save, ranks)
    print("Booster ARM OK: 11 missing cards, spent copy, complete pack, frame filter, ABC and all five slots")


def check(link, mod, *, missing_only=False):
    data = tables(link / "yugioh2011_eur.nds")
    expect("unchanged card tables", tables(mod / "yugioh2011_eur.nds") == data, True)
    ranks = data["card_sort_e.bin"]
    save, acquired, harpie = collection(link, data)
    original, abc = sorted_rows(link, save, ranks, RISE)
    expect("pack size", len(original), 53)
    expect("first two", original[:2], [(HARPIE, 1), (WOODBORG, 0)])
    expect("acquired cards", {cid for cid, copies in original if copies}, acquired)
    if missing_only:
        check_missing(link, mod, data, save, acquired, harpie, original, abc)
        return save
    menu = prepare_menu(link, save, ranks)
    frames = {cid: menu.call("Card_GetFrame", cid) for cid, _ in original}
    # Keep the original frame sequence and preserve the original order in each subgroup.
    expected = []
    for frame in dict.fromkeys(frames.values()):
        group = [row for row in original if frames[row[0]] == frame]
        expected.extend(sorted(group, key=lambda row: row[0] in acquired))
    expect("missing first", expected[:2], [(WOODBORG, 0), (HARPIE, 1)])
    edited, names = sorted_rows(mod, save, ranks, RISE)
    expect("all booster rows", edited, expected)
    expect("unchanged ABC", names, abc)
    spent, _ = sorted_rows(mod, save, ranks, RISE, spent=harpie)
    expect("acquired without a copy", spent, [(cid, 0 if cid == HARPIE else n) for cid, n in expected])
    expect("All Cards", sorted_rows(mod, save, ranks, 0), sorted_rows(link, save, ranks, 0))
    print("Booster ARM OK: 53 rows, missing first per frame, spent copy, ABC and All Cards")
    return save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("mod", type=Path)
    parser.add_argument("--melonds", type=Path, help="also open RISE OF DESTINY in Windows melonDS 1.1")
    parser.add_argument("--missing-only", action="store_true", help="show only cards never acquired")
    args = parser.parse_args()
    save = check(args.link, args.mod, missing_only=args.missing_only)
    if args.melonds:
        from check_melonds_exchange import field_session

        rom = args.mod / "yugioh2011_eur.nds"
        with field_session(args.melonds, args.link, save, trade=True, resume=True, rom=rom) as (_, root, _):
            play(root, booster="missing-only" if args.missing_only else "missing-first")
        print("Booster melonDS OK: first two titles and ABC order")


if __name__ == "__main__":
    main()
