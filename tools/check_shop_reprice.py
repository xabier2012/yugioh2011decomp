"""Reprice RISE OF DESTINY after moving an acquired card to a different pack."""

import argparse
import struct
import zlib
from pathlib import Path

from check_card_list import HARPIE, check_table, tables
from check_display_cells import SCRATCH, expect
from check_exchange_menu import COLLECTION, FLAGS
from check_melonds_exchange import field_session
from check_melonds_purchase import BUTTONS, check_purchase, play
from check_melonds_shop import start
from check_shop_list import ROWS, STRIDE, WORK, ShopList
from check_shop_packs import PACKS
from check_story_save import PROFILE_SIZE, PROFILES

RISE = PACKS + 5 * 4


def cartridge(link):
    """Stage an opened RISE box with one previous five-card order and its saved percentage."""
    deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
    data = bytearray(start(link, deck, salida=True, pack_total=50, balance=500, structure_deck=1))
    base = PROFILES[1]
    data[base + RISE:base + RISE + 4] = bytes([1, 0, 9, 0])
    for index in (634, 1635, HARPIE, 1638, 1641):
        data[base + COLLECTION + index // 2] |= 1 << (4 * (index % 2))
        data[base + COLLECTION + FLAGS + index] = 0x19
    end = base + PROFILE_SIZE - 4
    struct.pack_into("<I", data, end, zlib.crc32(data[base:end]))
    return bytes(data)


def check_rows(link, save, table, moved):
    """Build the shop from the saved profile, intercepting allocation and icon drawing."""
    shop = ShopList(link)
    shop.reset(50)
    shop.cpu.mem_write(shop.profile, save[PROFILES[1]:PROFILES[1] + PROFILE_SIZE])
    shop.cpu.mem_write(shop.read(SCRATCH + 0x10), table)
    shop.icons = []
    shop.cpu.mem_write(WORK, bytes(0x10E0))
    shop.call("func_ov010_0214de78", WORK, thumb=False, limit=12000000)
    percent, price = (7, 150) if moved else (9, 100)
    for position, pack, coverage, cost in ((4, 6, percent, price), (5, 32, 0, 150)):
        row = ROWS + position * STRIDE
        expect("visible pack", shop.read(row, 2), pack)
        expect(f"pack {pack} coverage", shop.read(row + 4), coverage)
        expect(f"pack {pack} price", shop.read(row + 8, 2), cost)
        expect(f"pack {pack} profile", shop.read(shop.profile + PACKS + 4 * (pack - 1) + 2, 1), coverage)
    print(f"RISE shop rows OK: saved 9%, now {percent}%, {price} DP. Synchro unchanged.")
    return percent, price


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path, help="mod link with a 100 DP price at 9%%")
    parser.add_argument("moved_rom", type=Path, help="matching PAC ROM with Harpie Girl in pack 5")
    parser.add_argument("--melonds", type=Path, help="buy one booster from each version with identical starting saves")
    args = parser.parse_args()
    base = args.link / "yugioh2011_eur.nds"
    original, _ = tables(base)
    edited, _ = tables(args.moved_rom)
    check_table(original, edited, True)
    source = base.read_bytes()
    expect("only card_pack.bin changed", source.replace(original, edited) == args.moved_rom.read_bytes(), True)
    save = cartridge(args.link)
    for rom, table, moved in ((base, original, False), (args.moved_rom, edited, True)):
        percent, price = check_rows(args.link, save, table, moved)
        if args.melonds:
            with field_session(args.melonds, args.link, save, trade=True, resume=True, keys=BUTTONS,
                               rom=rom) as (cart, root, path):
                play(root, price, rise_percent=percent)
                output = path.read_bytes()
                check_purchase(cart, output, table, price, existing_rise=True)
                final = output[PROFILES[1] + RISE + 2]
                print(f"{rom} melonDS OK: {percent}%, 500 - {price} = {500 - price} DP, reloaded {final}%")


if __name__ == "__main__":
    main()
