"""Check shared cards in two boxes with the same seed before and after a slot rarity edit."""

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


BLUE_EYES = 4007
NUZZLER = 4327
BEGINNING = (NUZZLER, 4078, 4917, 5221, BLUE_EYES)
SYNCHRO = (NUZZLER, 7555, 4988, 7542, 7556)


def check_shared(shop, packs, promoted):
    """Check both slots of every shared card, including cards outside the draw."""
    shared = {
        BLUE_EYES: (2, 4 if promoted else 3), 4041: (2, 4), 4088: (3, 4), NUZZLER: (0, 0),
        4964: (0, 0), 4983: (3, 0), 4988: (4, 0), 5102: (0, 0),
    }
    indices = {i for i in range(len(packs) // 8) if packs[8 * i + 3:8 * i + 5] == bytes([1, 32])}
    expect("shared cards", indices, {shop.call("Card_GetPropIndex", cid) for cid in shared})
    for cid, expected in shared.items():
        rarities = tuple(shop.call("Card_GetSlotRarity", cid, slot) for slot in (0, 1))
        expect(f"card {cid} rarities", rarities, expected)


def draw_pair(link, packs, promoted, multiple=False):
    """Feed the selected ROM's pack records to the linked draw and rarity functions."""
    shop = Draw(link)
    shop.cpu.mem_write(shop.word(SCRATCH + 0x10), packs)
    shop.reset(50)
    if multiple:
        check_shared(shop, packs, promoted)
        initial = 12630
        second = (*SYNCHRO[:4], BLUE_EYES) if promoted else SYNCHRO
        # Visible row, pack, tier, pool size, ordered cards and next seed.
        draws = ((0, 1, 3, 238, BEGINNING, 0x71CA2FD5), (5, 32, 1, 50, second, 0x9EE50948))
    else:
        expect("Harpie Lady 1 rarities", [shop.call("Card_GetSlotRarity", HARPIE, i) for i in (0, 1)],
               [0, 3 if promoted else 0])
        initial = 49
        draws = ((4, 6, 1, 53, RISE, 0x58DD71F4), (6, 33, 2, 50, PROMOTED if promoted else WORMS, 0x5ECD31DB))
    shop.cpu.mem_write(shop.work, bytes(0x10E0))
    shop.store(DRAW + 0xCC10, "h", 2)
    shop.store(shop.work + 0x10BC, "I", initial)
    deck = shop.rows + 8 * 0x34
    shop.store(deck, "H", 61)
    shop.store(deck + 0x10, "I", 1)
    rows = [shop.rows + draw[0] * 0x34 for draw in draws]
    for row, (_, pack, tier, *_) in zip(rows, draws):
        shop.store(row, "H", pack)
        shop.store(row + 0x10, "I", 1)
        shop.store(row + 0x18, "I", tier)
    received = Counter()
    for slot, (index, pack, tier, size, cards, seed) in enumerate(draws):
        expect("visible row", shop.draw("GetRowIndex", slot), index)
        expect("first booster", shop.draw("GetRowOffset", slot), 0)
        expect("pack size", shop.call("Card_ListPackCards", pack, DRAW + 0x88BC, 4306, limit=3000000), size)
        shop.draw("FillBooster", OUT, slot)
        actual = struct.unpack("<5H", shop.cpu.mem_read(OUT, 10))
        expect(f"pack {pack}", actual, cards)
        expect("next seed", shop.word(shop.work + 0x10BC), seed)
        expect("tier", shop.draw("GetTier", slot, 1), tier)
        expect("consumed slot", shop.word(rows[slot] + 0x18), 0)
        expect("misses", shop.word(rows[slot] + 0x28), 0)
        expect("deck still selected", shop.word(deck + 0x10), 1)
        if slot == 0:
            expect("second slot intact", shop.word(rows[1] + 0x18), draws[1][2])
        rarities = [shop.call("Card_GetSlotRarity", cid, slot) for cid in actual]
        expect("rarities", rarities, [0, 0, 0, 0, 5 - tier])
        received.update(shop.call("Card_GetPropIndex", cid) for cid in actual)
        print(f"Pack {pack}: {actual}, rarities {rarities}, seed {seed:#x}")
    if multiple:
        expect("Blue-Eyes White Dragon copies", received[245], 2 if promoted else 1)
        expect("Malevolent Nuzzler copies", received[398], 2)
    else:
        expect("Harpie Lady 1 copies", received[1644], 2)
    return received


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path, help="read the edited PAC from this ROM")
    parser.add_argument("--multiple", action="store_true", help="use packs 1 and 32 with eight shared cards")
    parser.add_argument("--promoted", action="store_true", help="expect the edited second-slot rarity")
    parser.add_argument("--melonds", type=Path, help="buy both boosters and Dragon's Roar in the controlled build")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.rom or args.link / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    packs = cards["card_pack.bin"]
    received = draw_pair(args.link, packs, args.promoted, args.multiple)
    if args.melonds:
        order = structure_cards(files, cards, False)
        deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
        save = start(args.link, deck, salida=True, pack_total=50, balance=3000, structure_deck=1)
        with field_session(args.melonds, args.link, save, trade=True, resume=True, keys=BUTTONS,
                           rom=args.rom) as (cart, root, path):
            boxes = (1, 32) if args.multiple else (6, 33)
            play(root, 150, 2000, 2, split=True, boxes=boxes)
            check_purchase(cart, path.read_bytes(), packs, 150, deck=order, deck_price=2000,
                           boosters=2, overlap=received, boxes=boxes)
        print("melonDS OK: 700 DP, both boosters and Dragon's Roar reloaded")


if __name__ == "__main__":
    main()
