"""Run the linked booster draw on both card pack slots with a fixed seed."""

import argparse
import struct
from pathlib import Path

from check_display_cells import expect
from check_shop_packs import Shop

DRAW = 0x02360000
OUT = 0x02380000
# Seed 1, empty collection, the four common CIDs, fifth CID by tier and final RNG state.
DRAWS = {
    6: ((6196, 6218, 5803, 6186), (6223, 4823, 6176), 0x2CD60A1E),
    32: ((6057, 7534, 4862, 5811), (7556, 7547, 7549), 0xCAE1DF84),
}


class Draw(Shop):
    def __init__(self, link):
        super().__init__(link)
        self.cpu.mem_write(self.table["ov010"][1], (link / "build/arm9_ov010.bin").read_bytes())
        self.cpu.ctl_flush_tb()
        self.work = self.addr["gShopList"]
        self.rows = self.addr["gShopRows"]
        expect("row base", self.rows, self.work + 0x30)

    def store(self, address, fmt, *values):
        self.cpu.mem_write(address, struct.pack("<" + fmt, *values))

    def word(self, address):
        return int.from_bytes(self.cpu.mem_read(address, 4), "little")

    def draw(self, name, *args):
        return self.call("ShopDraw_" + name, DRAW, *args, thumb=False, limit=2000000)

    def orders(self, override, tier32):
        self.cpu.mem_write(self.work, bytes(0x10E0))
        self.store(DRAW + 0xCC10, "h", 3)
        self.store(self.rows, "H", 6)
        self.store(self.rows + 0x10, "II", 1, 1 << 17)
        self.store(self.rows + 0x18, "4I", 2, 0, 0, 1 << 2)
        second = self.rows + 3 * 0x34
        self.store(second, "H", 32)
        self.store(second + 0x10, "I", 1)
        self.store(second + 0x18, "I", 2)
        for order, (row, offset, tier) in enumerate(((0, 0, override or 2), (0, 1, override or 1), (3, 0, tier32 or 2))):
            expect("row", self.draw("GetRowIndex", order), row)
            expect("offset", self.draw("GetRowOffset", order), offset)
            expect("tier", self.draw("GetTier", order, 0), tier)
        expect("consume last slot", self.draw("GetTier", 1, 1), override or 1)
        expect("cleared slot 50", self.word(self.rows + 0x24), 0)
        expect("slot 1 intact", self.word(self.rows + 0x18), 2)
        expect("other row intact", self.word(second + 0x18), 2)

    def mixed(self, override, booster_only):
        """Draw from two known slots in a cart that also contains Dragon's Roar."""
        groups = self.candidates(6)
        self.cpu.mem_write(self.profile + 0x116F, bytes(4306))
        self.cpu.mem_write(self.work, bytes(0x10E0))
        row = self.rows + 4 * 0x34
        deck = self.rows + 8 * 0x34
        self.store(row, "H", 6)
        self.store(row + 0x10, "II", 1, 1 << 17)
        self.store(row + 0x18, "4I", 2, 0, 0, 1 << 2)
        self.store(deck, "H", 61)
        self.store(deck + 0x10, "I", 1)
        self.store(DRAW + 0xCC10, "h", 2)
        self.store(self.work + 0x10BC, "I", 1)
        offsets = (0, 1) if booster_only else (1, 0)
        for order, offset in enumerate(offsets):
            expect("mixed row", self.draw("GetRowIndex", order), 4)
            expect(f"mixed offset {order}", self.draw("GetRowOffset", order), offset)
            tier = override or (2, 1)[offset]
            expect("mixed tier", self.draw("GetTier", order, 0), tier)
            self.draw("FillBooster", OUT + order * 10, order)
            cards = struct.unpack("<5H", self.cpu.mem_read(OUT + order * 10, 10))
            expect("mixed commons", len(set(cards[:4])), 4)
            expect("mixed rarities", [groups[cid] for cid in cards], [0, 0, 0, 0, 5 - tier])
            if order == 0:
                expect("initial draw", cards, (*DRAWS[6][0], DRAWS[6][1][tier - 1]))
        remaining = [2, 0, 0, 4]
        for order, offset in enumerate(offsets):
            expect("consume tier", self.draw("GetTier", order, 1), override or (2, 1)[offset])
            remaining[3 * offset] = 0
            expect("box after opening", self.cpu.mem_read(row + 0x18, 16), struct.pack("<4I", *remaining))
        expect("deck selection intact", self.word(deck + 0x10), 1)
        self.store(row + 0x14, "I", 0)
        self.store(DRAW + 0xCC10, "h", 1)
        expect("one booster and a deck", self.draw("GetRowOffset", 0), 0)

    def split(self, tier6, tier32):
        """One slot in each box, with Dragon's Roar still selected."""
        self.reset(50)
        self.cpu.mem_write(self.work, bytes(0x10E0))
        first = self.rows + 4 * 0x34
        second = first + 0x34
        deck = self.rows + 8 * 0x34
        self.store(first, "H", 6)
        self.store(first + 0x10, "I", 1)
        self.store(first + 0x18, "I", 1)
        self.store(second, "H", 32)
        self.store(second + 0x14, "I", 1 << 17)
        self.store(second + 0x24, "I", 2 << 2)
        self.store(deck, "H", 61)
        self.store(deck + 0x10, "I", 1)
        self.store(DRAW + 0xCC10, "h", 2)
        self.store(self.work + 0x10BC, "I", 1)
        # Pack 32 continues from pack 6's final seed, without a reset.
        draws = (DRAWS[6], ((7535, 7541, 7530, 4964), (6653, 7547, 7549), 0x6DF109FD))
        for order, (pack, tier) in enumerate(((6, tier6 or 1), (32, tier32 or 2))):
            expect("split row", self.draw("GetRowIndex", order), 4 + order)
            expect("split offset", self.draw("GetRowOffset", order), 0)
            self.call("Card_ListPackCards", pack, DRAW + 0x88BC, 4306, limit=3000000)
            self.draw("FillBooster", OUT, order)
            common, last, seed = draws[order]
            expect(f"pack {pack} draw", struct.unpack("<5H", self.cpu.mem_read(OUT, 10)), (*common, last[tier - 1]))
            expect(f"seed after {pack}", self.word(self.work + 0x10BC), seed)
            expect("consume tier", self.draw("GetTier", order, 1), tier)
            expect("first box", self.word(first + 0x18), 0)
            expect("second box", self.word(second + 0x24), 0 if order else 2 << 2)
            expect("deck selection intact", self.word(deck + 0x10), 1)

    def cursors(self):
        base = self.addr["gShopDrawCursors"]
        for count, centers in ((1, (93,)), (2, (58, 126)), (3, (47, 93, 139)), (4, (47, 93, 139))):
            for row, y in enumerate(centers):
                for column in range(6):
                    self.store(DRAW + 0xCC10, "h3H", count, 0, column, row)
                    expected = bytearray([0xA5] * 0x48)
                    self.cpu.mem_write(base, bytes(expected))
                    if column:
                        struct.pack_into("<I", expected, 0x2C, 0)
                        struct.pack_into("<5I", expected, 0x10, 1, 0, 69 + (column - 1) * 26, y - 15, 1)
                    else:
                        struct.pack_into("<I", expected, 0x10, 0)
                        struct.pack_into("<5I", expected, 0x2C, 1, 0, 36, y - 22, 1)
                    self.draw("UpdateCursor", row)
                    expect(f"cursor {count}/{row}/{column}", self.cpu.mem_read(base, 0x48), expected)

    def candidates(self, pack):
        self.reset(50)
        self.cpu.mem_write(self.work, bytes(0x10E0))
        self.store(self.rows, "H", pack)
        self.store(self.rows + 0x10, "I", 1)
        self.store(DRAW + 0xCC10, "h", 1)
        source = DRAW + 0x88BC
        size = self.call("Card_ListPackCards", pack, source, 4306, limit=3000000)
        expect("source length", size, 53 if pack == 6 else 50)
        cards = struct.unpack(f"<{size}I", self.cpu.mem_read(source, 4 * size))
        groups = {cid: self.call("Card_GetSlotRarity", cid, int(pack == 32)) for cid in cards}
        for cid in cards[:2]:
            self.flag(cid, 1)
        for mask in (0, 1, 2, 4, 8, 15, 17, 18, 20, 24, 31):
            expected = [cid for cid, rarity in groups.items()
                        if mask & {0: 1, 1: 8, 2: 8, 3: 4, 4: 2}[rarity]
                        and not (mask & 16 and cid in cards[:2])]
            self.cpu.mem_write(OUT, b"\xFF" * (4 * (size + 2)))
            count = self.draw("FilterCards", 0, OUT, mask)
            expect(f"mask {mask}", count, len(expected))
            result = struct.unpack(f"<{count + 2}I", self.cpu.mem_read(OUT, 4 * (count + 2)))
            expect("ordered list, sentinel and guard", result, (*expected, 0, 0xFFFFFFFF))
        return groups

    def flag(self, cid, value):
        index = self.call("Card_GetPropIndex", cid)
        self.cpu.mem_write(self.profile + 0x116F + index, bytes([value]))

    def fill(self, tier, counter):
        self.store(self.work + 0x10BC, "I", 1)
        self.store(self.rows + 0x18, "I", tier)
        self.store(self.rows + 0x28, "I", counter)
        self.store(OUT, "6H", 0, 0, 0, 0, 0, 0xABCD)
        self.draw("FillBooster", OUT, 0)
        expect("distribution preserved", self.word(self.rows + 0x18), tier)
        result = struct.unpack("<6H", self.cpu.mem_read(OUT, 12))
        expect("output guard", result[5], 0xABCD)
        return result[:5]

    def boosters(self, pack, override):
        groups = self.candidates(pack)
        first, last, seed = DRAWS[pack]
        for raw in range(4):
            tier = override or raw or 1
            shift = tier * 2
            expected = (*first, last[tier - 1])
            self.cpu.mem_write(self.profile + 0x116F, bytes(4306))
            expect(f"pack {pack} tier {raw}", self.fill(raw, 0), expected)
            expect("next seed", self.word(self.work + 0x10BC), seed)
            expect("fifth rarity", groups[expected[-1]], 5 - tier)
            self.cpu.mem_write(self.profile + 0x116F, b"\x01" * 4306)
            expect("all acquired", self.fill(raw, 2 << shift), expected)
            expect("third miss", self.word(self.rows + 0x28), 3 << shift)
            missing = next(c for c, rarity in groups.items() if rarity == 5 - tier and c != expected[-1])
            self.flag(missing, 0)
            expect("missing fifth", self.fill(raw, 2 << shift), (*first, missing))
            expect("tier counter reset", self.word(self.rows + 0x28), 0)
            common = next(c for c, rarity in groups.items() if rarity == 0 and c not in first)
            self.flag(common, 0)
            expect("missing fourth", self.fill(raw, 2 << shift)[:4], (*first[:3], common))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--tier", type=int, choices=(1, 2, 3), help="expect this pack 6 tier override")
    parser.add_argument("--tier32", type=int, choices=(1, 2, 3), help="expect this pack 32 tier override")
    parser.add_argument("--booster-only", action="store_true", help="ignore structure decks in box offsets")
    args = parser.parse_args()
    for link in args.links:
        shop = Draw(link)
        shop.cursors()
        shop.orders(args.tier, args.tier32)
        shop.split(args.tier, args.tier32)
        shop.mixed(args.tier, args.booster_only)
        shop.boosters(6, args.tier)
        shop.boosters(32, args.tier32)
        print(f"{link} OK: slots 1 and 50, mixed offsets {('0,1' if args.booster_only else '1,0')}, "
              f"54 cursors, filters, pack 6 tier {args.tier or 'stock'}, pack 32 tier {args.tier32 or 'stock'}, "
              "split cart, counters and RNG")


if __name__ == "__main__":
    main()
