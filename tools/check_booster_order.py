"""Check missing cards first within each frame in the RISE OF DESTINY list."""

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


def sorted_rows(link, save, ranks, pack, *, spent=None):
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

    def rows():
        count, = struct.unpack("<H", cpu.mem_read(CONTEXT + 0x1D46A, 2))
        return list(struct.iter_unpack("<HBx", cpu.mem_read(CONTEXT + 0x16D18, count * 4)))

    frame = rows()
    menu.call("CardList_SetSortMode", CONTEXT, 0, 0, thumb=False)
    expect("sort by name", menu.call("CardList_SortVisibleRows", CONTEXT, 0, thumb=False), 1)
    abc = rows()
    expect("unchanged profile", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)
    return frame, abc


def check(link, mod):
    data = tables(link / "yugioh2011_eur.nds")
    expect("unchanged card tables", tables(mod / "yugioh2011_eur.nds") == data, True)
    ranks = data["card_sort_e.bin"]
    save, acquired, harpie = collection(link, data)
    original, abc = sorted_rows(link, save, ranks, RISE)
    expect("pack size", len(original), 53)
    expect("first two", original[:2], [(HARPIE, 1), (WOODBORG, 0)])
    expect("acquired cards", {cid for cid, copies in original if copies}, acquired)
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
    args = parser.parse_args()
    save = check(args.link, args.mod)
    if args.melonds:
        from check_melonds_exchange import field_session

        rom = args.mod / "yugioh2011_eur.nds"
        with field_session(args.melonds, args.link, save, trade=True, resume=True, rom=rom) as (_, root, _):
            play(root, missing_first=True)
        print("Booster melonDS OK: Woodborg Inpachi, Harpie Girl and ABC order")


if __name__ == "__main__":
    main()
