"""Check Harpie Lady 1 in two boxes with the same seed before and after a slot rarity edit."""

import argparse
import struct
from collections import Counter
from pathlib import Path

import pac
from check_display_cells import SCRATCH, expect
from check_melonds_exchange import field_session
from check_melonds_purchase import BUTTONS, check_purchase, play, structure_cards
from check_melonds_shop import start
from check_shop_draw import DRAW, OUT, Draw

HARPIE = 6186
RISE = (6220, 6195, 6199, HARPIE, 6227)
WORMS = (HARPIE, 7702, 4889, 7811, 7831)
PROMOTED = (4889, 7817, 7829, 7830, HARPIE)


def draw_pair(link, packs, promoted):
    """Feed the selected ROM's pack records to the linked draw and rarity functions."""
    shop = Draw(link)
    shop.cpu.mem_write(shop.word(SCRATCH + 0x10), packs)
    shop.reset(50)
    expect("Harpie Lady 1 rarities", [shop.call("Card_GetSlotRarity", HARPIE, i) for i in (0, 1)],
           [0, 3 if promoted else 0])
    shop.cpu.mem_write(shop.work, bytes(0x10E0))
    shop.store(DRAW + 0xCC10, "h", 2)
    shop.store(shop.work + 0x10BC, "I", 49)
    deck = shop.rows + 8 * 0x34
    shop.store(deck, "H", 61)
    shop.store(deck + 0x10, "I", 1)
    rows = (shop.rows + 4 * 0x34, shop.rows + 6 * 0x34)
    for row, pack, tier in zip(rows, (6, 33), (1, 2)):
        shop.store(row, "H", pack)
        shop.store(row + 0x10, "I", 1)
        shop.store(row + 0x18, "I", tier)
    received = Counter()
    for slot, (pack, size, cards, seed) in enumerate((
        (6, 53, RISE, 0x58DD71F4),
        (33, 50, PROMOTED if promoted else WORMS, 0x5ECD31DB),
    )):
        expect("visible row", shop.draw("GetRowIndex", slot), 4 + 2 * slot)
        expect("first booster", shop.draw("GetRowOffset", slot), 0)
        expect("pack size", shop.call("Card_ListPackCards", pack, DRAW + 0x88BC, 4306, limit=3000000), size)
        shop.draw("FillBooster", OUT, slot)
        actual = struct.unpack("<5H", shop.cpu.mem_read(OUT, 10))
        expect(f"pack {pack}", actual, cards)
        expect("next seed", shop.word(shop.work + 0x10BC), seed)
        expect("tier", shop.draw("GetTier", slot, 1), slot + 1)
        expect("consumed slot", shop.word(rows[slot] + 0x18), 0)
        expect("misses", shop.word(rows[slot] + 0x28), 0)
        expect("deck still selected", shop.word(deck + 0x10), 1)
        if slot == 0:
            expect("pack 33 slot intact", shop.word(rows[1] + 0x18), 2)
        rarities = [shop.call("Card_GetSlotRarity", cid, slot) for cid in actual]
        expect("rarities", rarities, [0, 0, 0, 0, 4 - slot])
        received.update(shop.call("Card_GetPropIndex", cid) for cid in actual)
        print(f"Pack {pack}: {actual}, rarities {rarities}, seed {seed:#x}")
    expect("Harpie Lady 1 copies", received[1644], 2)
    return received


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path, help="read the edited PAC from this ROM")
    parser.add_argument("--promoted", action="store_true", help="expect rarity 3 for Harpie Lady 1 in pack 33")
    parser.add_argument("--melonds", type=Path, help="buy both boosters and Dragon's Roar in the controlled build")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.rom or args.link / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    packs = cards["card_pack.bin"]
    received = draw_pair(args.link, packs, args.promoted)
    if args.melonds:
        order = structure_cards(files, cards, False)
        deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
        save = start(args.link, deck, salida=True, pack_total=50, balance=3000, structure_deck=1)
        with field_session(args.melonds, args.link, save, trade=True, resume=True, keys=BUTTONS,
                           rom=args.rom) as (cart, root, path):
            play(root, 150, 2000, 2, split=True, overlap=True)
            check_purchase(cart, path.read_bytes(), packs, 150, deck=order, deck_price=2000,
                           boosters=2, overlap=received)
        print("melonDS OK: 700 DP, both Harpie Lady 1 copies and Dragon's Roar reloaded")


if __name__ == "__main__":
    main()
