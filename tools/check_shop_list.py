"""Run the linked shop row builder, collection counters and cart in ARM mode."""

import argparse
import struct
from collections import Counter
from pathlib import Path

import pac
from check_deck_index import expected_deck
from check_display_cells import ARGS, SCRATCH, STACK, expect
from check_shift import destination
from check_shop_packs import PACKS, Shop, bits
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_R8,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)

WORK = SCRATCH + 0x1000
ROWS = WORK + 0x30
STRIDE = 0x34


class ShopList(Shop):
    def __init__(self, link):
        super().__init__(link)
        self.cpu.mem_write(self.table["ov010"][1], (link / "build/arm9_ov010.bin").read_bytes())
        self.cpu.ctl_flush_tb()
        self.allocation = 0x02380000
        for name in ("Heap_Alloc", "Heap_Free"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.hook, name, begin=pc, end=pc)
        pc = self.addr["func_ov010_02150f24"]
        self.cpu.hook_add(UC_HOOK_CODE, self.icon, begin=pc, end=pc)

    def icon(self, cpu, pc, size, data):
        self.icons.append((cpu.reg_read(ARGS[1]), cpu.reg_read(ARGS[2])))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def read(self, address, length=4):
        return int.from_bytes(self.cpu.mem_read(address, length), "little")

    def structure_decks(self, rom=None):
        """Run the deck name lookup, formatter and loader against the linked ROM."""
        files = pac.nitrofs_files((rom or self.link / "yugioh2011_eur.nds").read_bytes())
        decks = dict(pac.parse_pac(files["Data_arc_pac/deck.pac"]))
        buffer = 0x02350000
        draw = 0x02360000
        dest = draw + 0xCC1C
        events = []

        def file_io(cpu, pc, size, name):
            ptr = cpu.reg_read(ARGS[0])
            if name == "File_Load":
                path = bytes(cpu.mem_read(ptr, 32)).split(b"\0", 1)[0].decode("ascii")
                expect("alignment", cpu.reg_read(ARGS[1]), 4)
                events.append(path)
                cpu.mem_write(buffer, decks[path.removeprefix("/deck/").lower()])
                cpu.reg_write(ARGS[0], buffer)
            else:
                expect("deck buffer", ptr, buffer)
                events.append("free")
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        for name in ("File_Load", "File_Free"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, file_io, name, begin=pc, end=pc)
        for i in range(21):
            events.clear()
            prefix = f"sd{i + 1:02}_" if i < 20 else "sd_starter10."
            filename, = [name for name in decks if name.startswith(prefix) and name.endswith(".ydc")]
            self.cpu.mem_write(dest - 1, b"\xBD" * 0xC2)
            self.call("ShopDraw_LoadStructureDeck", draw, i, thumb=False)
            expect("deck path", events, [f"/deck/{Path(filename).stem.upper()}.ydc", "free"])
            expected = b"\xBD" + expected_deck(decks[filename]) + b"\xBD"
            expect(f"deck {i + 61} and guards", self.cpu.mem_read(dest - 1, 0xC2), expected)
            if i in (0, 20):
                for selected in ([81, 61] if i == 20 else [61]):
                    events.clear()
                    self.deliver(draw, i + 61, selected, expected[1:-1])
                    expect("purchase file", events, [f"/deck/{Path(filename).stem.upper()}.ydc", "free"])

    def deliver(self, draw, pack, selected, deck):
        """Enter the purchase loop after counting one selected deck and stop before presentation."""
        self.reset(50)
        cpu = self.cpu
        shop = self.addr["gShopList"]
        cpu.mem_write(draw, bytes(0xCE00))
        cpu.mem_write(shop + 0x30, struct.pack("<H", pack))
        cpu.mem_write(shop + 0x10DC, struct.pack("<I", selected))
        cpu.reg_write(UC_ARM_REG_R4, shop)
        cpu.reg_write(UC_ARM_REG_R7, 1)
        cpu.reg_write(UC_ARM_REG_R10, draw)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        entry = self.addr["func_ov010_02155188"]
        cpu.emu_start(entry + 0x368, entry + 0x4F0, count=500000)
        expect("purchase exit", cpu.reg_read(UC_ARM_REG_PC), entry + 0x4F0)
        expect("loaded purchase", cpu.mem_read(draw + 0xCC1C, len(deck)), deck)
        main, _, extra = struct.unpack_from("<3I", deck)
        copies = Counter(struct.unpack_from(f"<{main}H", deck, 12))
        extras = struct.unpack_from(f"<{extra}H", deck, 0xA2)
        if selected == 81:
            copies.update(extras)
        for cid in set(copies).union(extras):
            expect(f"deck {pack}, selection {selected}, copies of {cid}", self.call("Card_GetOwnedCount", cid),
                   copies[cid])
            expect(f"acquisition flag {cid}", self.call("Card_TestFlag4", cid), int(copies[cid] > 0))
        print(f"Deck {pack}, selection {selected}: {main} main, {extra} extra, {copies.total()} delivered")

    def build_rows(self, total, fifth, price, deck_price, age=0, price32=150):
        self.reset(total)
        self.cpu.mem_write(self.profile + PACKS + 60 * 4, bytes(21 * 4))
        self.cpu.mem_write(self.profile + 0x3324, bytes([1, age]))
        self.cpu.mem_write(WORK, bytes(0x10E0))
        if fifth:
            self.call("Save_SetVariable", 0x4E40, 1)
        self.icons = []
        self.call("func_ov010_0214de78", WORK, thumb=False, limit=12000000)
        packs = [1, 2, 3, 4]
        if fifth:
            packs.append(5)
        if total >= 50:
            packs.append(6)
        deck = 63 if age == 10 else 61
        packs.extend([32, 33, 34, deck])
        expect("rotation and stock", self.cpu.mem_read(self.profile + 0x3324, 3),
               bytes([deck - 60, 0 if age == 10 else age, 1]))
        expect("visible count", self.read(WORK + 0x10A4, 2), len(packs))
        expect("visible icons", self.icons, [(i, i) for i in range(7)])
        expect("card list buffer", self.events[-2:], [("alloc", 0x4348, 4, 0), ("free", self.allocation)])
        for i, pack in enumerate(packs):
            row = ROWS + i * STRIDE
            expect(f"row {i}", self.read(row, 2), pack)
            cost = {6: price, 32: price32, 61: deck_price, 63: 2000}.get(pack, 150)
            expect(f"price {pack}", self.read(row + 8, 2), cost)
            expect(f"coverage {pack}", self.read(row + 4), 0xFFFFFFFF if pack == deck else 0)
        return packs

    def checkout(self, balance, accepted):
        # Enter the button handler at its X test and stop at either branch
        # destination, before confirmation or the error sound.
        base = self.addr["func_ov010_0214f8f0"]
        self.cpu.mem_write(self.profile + 0x28, struct.pack("<I", balance))
        self.cpu.reg_write(UC_ARM_REG_R7, WORK)
        self.cpu.reg_write(ARGS[2], 0x400)
        stop = base + (0x434 if accepted else 0x458)
        self.cpu.emu_start(base + 0x40C, stop, count=10)
        expect(f"checkout with {balance} DP", self.cpu.reg_read(UC_ARM_REG_PC), stop)

    def dp_sprites(self, price_offset=0, total_offset=0, deck=None):
        """Check the lower-screen sprite queue before the OAM transfer."""
        self.call("Display_AllocBuffers", 2)
        buffer = self.call("Display_GetBuffer", 2)
        expect("lower screen buffer", buffer, self.allocation)

        def sprites(x, y, amount, palette, hide_unit=False):
            tiles = []
            if not hide_unit:
                tiles.append((x, 0x2DB))
                x -= 14
            for digit in reversed(str(min(amount, 9999999))):
                tiles.append((x, 0x2D1 + int(digit)))
                x -= 11
            return [(y, 0x4000 | left, tile | 0x400 | palette << 12) for left, tile in tiles]

        def check(name, expected):
            expect(f"{name} sprite count", self.read(buffer + 0xA00, 2), len(expected))
            for i, sprite in enumerate(expected):
                # The fourth halfword is outside the three sprite attributes.
                attrs = struct.unpack("<3H", self.cpu.mem_read(buffer + 0x400 + 12 * i, 6))
                expect(f"{name} sprite {i}", attrs, sprite)

        def draw(name, x, y, amount, palette, hide_unit, offset=0):
            self.call("Display_ClearSprites", 2)
            self.call("ShopList_DrawDP", WORK, x, y, amount, palette, hide_unit, thumb=False)
            check(name, sprites(x + offset, y, amount, palette, hide_unit))

        draw("price", 88, 5, 150, 3, False, price_offset)
        draw("five-digit price", 88, 5, 10000, 3, False, price_offset)
        draw("balance", 220, 5, 500, 1, True)
        draw("display cap", 220, 5, 10000000, 1, True)
        draw("empty cart", 100, 172, 0, 3, False)
        draw("cart", 100, 172, 150, 3, False)
        draw("three digits", 100, 172, 999, 3, False)
        draw("four digits", 100, 172, 1000, 3, False, total_offset)
        draw("capped cart", 100, 172, 10000000, 3, False, total_offset)

        if deck is None:
            return

        # Run the three calls together, from the balance setup to the first button.
        base = self.addr["func_ov010_0214f5ac"]
        self.call("Display_ClearSprites", 2)
        self.cpu.mem_write(self.profile + 0x28, struct.pack("<I", 3000))
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_R5, 0)
        self.cpu.reg_write(UC_ARM_REG_R6, WORK)
        self.cpu.reg_write(UC_ARM_REG_R8, deck)
        self.cpu.emu_start(base + 0x188, base + 0x200, count=200000)
        expect("after total", self.cpu.reg_read(UC_ARM_REG_PC), base + 0x200)
        check("mixed order", sprites(220, 5, 3000, 1, True) + sprites(88 + price_offset, 5, 2000, 3)
              + sprites(100 + total_offset, 172, 2300, 3))
        expect("balance after drawing", self.read(self.profile + 0x28), 3000)
        expect("total after drawing", self.read(WORK + 0x10A8), 2300)

    def mixed_sprites(self, total_offset):
        packs = self.build_rows(50, False, 150, 2000)
        deck = ROWS + STRIDE * packs.index(61)
        self.cpu.mem_write(ROWS + STRIDE * packs.index(6) + 0x10, b"\x03")
        self.cpu.mem_write(deck + 0x10, b"\x01")
        self.call("ShopList_UpdateTotal", WORK, thumb=False)
        expect("two boosters and a deck", self.read(WORK + 0x10A8), 2300)
        self.checkout(2299, False)
        self.checkout(2300, True)
        self.dp_sprites(total_offset=total_offset, deck=deck)

    def single_booster(self, price):
        """Check pack 6 in isolation, with pack 32 still at the original price."""
        packs = self.build_rows(50, False, price, 2000)
        self.cpu.mem_write(ROWS + STRIDE * packs.index(6) + 0x10, b"\x01")
        self.call("ShopList_UpdateTotal", WORK, thumb=False)
        expect("one booster", self.read(WORK + 0x10A8), price)
        self.checkout(price - 1, False)
        self.checkout(price, True)

    def cart(self, packs, price, deck_price, price32=150):
        def total(value):
            self.call("ShopList_UpdateTotal", WORK, thumb=False)
            expect("cart", self.read(WORK + 0x10A8), value)

        total(0)
        self.checkout(500, False)
        index = packs.index(6)
        self.cpu.mem_write(ROWS + STRIDE * index + 0x10, struct.pack("<II", 1, 1 << 17))
        expect("first and last booster", self.call("ShopList_CountSelected", WORK, index, thumb=False), 2)
        total(2 * price)
        self.checkout(2 * price - 1, False)
        self.checkout(2 * price, True)
        self.cpu.mem_write(ROWS + STRIDE * packs.index(61) + 0x10, b"\x01")
        total(2 * price + deck_price)
        self.checkout(2 * price + deck_price - 1, False)
        self.checkout(2 * price + deck_price, True)
        self.cpu.mem_write(ROWS + STRIDE * index + 0x14, bytes(4))
        second = ROWS + STRIDE * packs.index(32) + 0x10
        self.cpu.mem_write(second, b"\x01")
        total(price + price32 + deck_price)
        self.checkout(price + price32 + deck_price - 1, False)
        self.checkout(price + price32 + deck_price, True)
        self.cpu.mem_write(second, b"\x00")
        total(price + deck_price)
        self.checkout(price + deck_price - 1, False)
        self.checkout(price + deck_price, True)
        self.call("ShopList_SavePurchases", WORK, thumb=False)
        expect("deck stock cleared", self.read(self.profile + 0x3326, 1), 0)
        expect("deck status", self.cpu.mem_read(self.profile + 0x2354, 4), bytes([1, 0, 0, 0]))

    def collection(self, packs):
        self.cpu.mem_write(self.profile + 0x116F, b"\x01" * 0x10D2)
        self.call("ShopList_UpdateCompletion", WORK, thumb=False, limit=12000000)
        for i, pack in enumerate(packs[:-1]):
            expect(f"full row {i}", self.read(ROWS + STRIDE * i + 4), 100)
            expect(f"saved percent {pack}", self.read(self.profile + PACKS + 4 * (pack - 1) + 2, 1), 100)
        expect("locked pack 5", self.read(self.profile + PACKS + 4 * 4 + 2, 1), 0)

    def counter_writes(self, packs, by_pack):
        """Keep pack IDs fixed while the fifth unlock moves both purchased rows."""
        site = self.addr["func_ov010_02155188"] + 0x5E8
        expect("purchase writeback", destination("arm_call", site, self.read(site)), self.addr["ShopList_SavePurchases"])
        expect("available pack mask", self.read(WORK + 0x10AC, 12), bits(packs))
        # Make masked writes to empty rows observable, even if the shop initialized them to zero.
        self.cpu.mem_write(self.profile + PACKS - 3, b"\xA5")
        for i, pack in enumerate(packs):
            row = ROWS + STRIDE * i
            self.cpu.mem_write(row + 0x28, struct.pack("<I", 0x100 + pack))
            self.cpu.mem_write(self.profile + PACKS + (pack - 1) * 4 + 1, b"\xA5")
            if pack in (6, 32, 61):
                self.cpu.mem_write(row + 0x10, b"\x01")
        expected = self.cpu.mem_read(self.profile, 0x3338)
        if by_pack:
            saved = set(packs) - {61}
        else:
            # With 5 locked, mask bit 5 covers row 5 (pack 32). Unlocking 5 moves 6 there.
            saved = {1, 2, 3, 4, 5, 6} if 5 in packs else {1, 2, 3, 4, 32}
            expected[PACKS - 3] = 0
        for pack in saved:
            expected[PACKS + (pack - 1) * 4 + 1] = pack
        for pack in (6, 32, 61):
            record = PACKS + (pack - 1) * 4
            expected[record] = 1
            expected[record + 3] = 0
        expected[0x2815] = expected[0x3326] = 0
        self.call("ShopList_SavePurchases", WORK, thumb=False)
        actual = self.cpu.mem_read(self.profile, len(expected))
        for pack in (6, 32, 61, 0):
            offset = PACKS + (pack - 1) * 4 + 1
            expect(f"counter slot {pack}, pack 5 available: {5 in packs}", actual[offset], expected[offset])
        expect("no other profile writes", actual == expected, True)

        # Rebuild from this profile without resetting the flags or injecting new counters.
        self.cpu.mem_write(WORK, bytes(0x10E0))
        self.icons = []
        self.call("func_ov010_0214de78", WORK, thumb=False, limit=12000000)
        for i, pack in enumerate(packs):
            row = ROWS + STRIDE * i
            expect("reopened pack ID", self.read(row, 2), pack)
            if pack == 61:
                expect("deck sold out", self.read(row + 0xC, 2), 0)
            else:
                expect("fresh box", self.read(row + 0xC, 2), 50)
                expect(f"reopened counters {pack}", self.read(row + 0x28), expected[PACKS + (pack - 1) * 4 + 1])

    def coverage_price(self, prices, minimums, deck_price):
        """Cross each threshold separately with one booster from each box selected."""
        initial = [150 if m else p for p, m in zip(prices, minimums)]
        packs = self.build_rows(50, False, initial[0], deck_price, price32=initial[1])
        boxes = (6, 32)
        pools = []
        for pack, count in zip(boxes, (53, 50)):
            row = ROWS + STRIDE * packs.index(pack)
            self.cpu.mem_write(row + 0x10, b"\x01")
            size = self.call("Card_ListPackCards", pack, self.allocation, 4306, limit=3000000)
            expect(f"pack {pack} pool", size, count)
            cards = struct.unpack(f"<{count}I", self.cpu.mem_read(self.allocation, count * 4))
            pools.append([self.call("Card_GetPropIndex", cid) for cid in cards])
        expect("independent pools", set(pools[0]).isdisjoint(pools[1]), True)
        a, b = [(len(pool) * m + 99) // 100 if m else 5 for pool, m in zip(pools, minimums)]
        for owned in ((a - 1, b - 1), (a, b - 1), (a, b), (a - 1, b), (a + 1, b + 1), (a - 1, b - 1)):
            flags = bytearray(4306)
            for pool, count in zip(pools, owned):
                for index in pool[:count]:
                    flags[index] = 1
            self.cpu.mem_write(self.profile + 0x116F, bytes(flags))
            self.call("ShopList_UpdateCompletion", WORK, thumb=False, limit=12000000)
            total = 0
            for pack, pool, count, price, minimum in zip(boxes, pools, owned, prices, minimums):
                percent = min(count, len(pool)) * 100 // len(pool)
                unit = price if percent >= minimum else 150
                row = ROWS + STRIDE * packs.index(pack)
                expect(f"pack {pack} coverage", self.read(row + 4), percent)
                expect("saved coverage", self.read(self.profile + PACKS + 4 * (pack - 1) + 2, 1), percent)
                expect(f"pack {pack} at {percent}%", self.read(row + 8, 2), unit)
                total += unit
            self.call("ShopList_UpdateTotal", WORK, thumb=False)
            expect("repeat cart", self.read(WORK + 0x10A8), total)
            self.checkout(total - 1, False)
            self.checkout(total, True)

    def random(self):
        seed = 0xFFFFFFFF
        self.cpu.mem_write(WORK + 0x10BC, struct.pack("<I", seed))
        for _ in range(3):
            seed = (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
            expect("random", self.call("ShopList_NextRandom", WORK, thumb=False), (seed >> 16) & 0x7FFF)
            expect("next seed", self.read(WORK + 0x10BC), seed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="read deck.pac from this rebuilt ROM")
    parser.add_argument("--price-offset", type=int, choices=(0, -4),
                        help="also check DP sprites with --single-price, in pixels")
    route = parser.add_mutually_exclusive_group()
    route.add_argument("--total-offset", type=int, choices=(0, -4),
                       help="check large cart totals with two boosters and a deck, in pixels")
    route.add_argument("--single-price", type=int, choices=(100, 150, 9999, 10000),
                       help="only check one pack 6 booster at this price, with other prices unchanged")
    parser.add_argument("--price", type=int, choices=(150, 100), default=150)
    parser.add_argument("--deck-price", type=int, choices=(2000, 1000), default=2000)
    parser.add_argument("--by-pack", action="store_true", help="expect counters indexed by available pack ID")
    parser.add_argument("--min-percent", type=int, default=0, help="minimum pack 6 coverage for --price")
    parser.add_argument("--price32", type=int, choices=(150, 100), default=150)
    parser.add_argument("--min-percent32", type=int, default=0, help="minimum pack 32 coverage for --price32")
    args = parser.parse_args()
    if args.price_offset is not None and args.single_price is None:
        parser.error("--price-offset requires --single-price")
    if args.single_price is not None or args.total_offset is not None:
        if (args.price != 150 or args.price32 != 150 or args.deck_price != 2000 or args.min_percent
                or args.min_percent32 or args.by_pack or args.rom):
            parser.error("--single-price and --total-offset are standalone checks")
        for link in args.links:
            shop = ShopList(link)
            if args.total_offset is not None:
                shop.mixed_sprites(args.total_offset)
                print(f"{link} OK: 999/1000 boundary, 2300 DP offset {args.total_offset}, "
                      "fixed unit price and balance, checkout")
                continue
            shop.single_booster(args.single_price)
            if args.price_offset is not None:
                shop.dp_sprites(args.price_offset)
                print(f"{link} OK: unit price offset {args.price_offset}, fixed balance and total, display cap")
            print(f"{link} OK: pack 6 at {args.single_price} DP, pack 32 at 150 DP, single checkout")
        return
    minimums = (args.min_percent, args.min_percent32)
    if not all(0 <= m <= 100 for m in minimums):
        parser.error("minimum percentages must be between 0 and 100")
    initial = 150 if args.min_percent else args.price
    initial32 = 150 if args.min_percent32 else args.price32
    for link in args.links:
        shop = ShopList(link)
        shop.build_rows(49, False, initial, args.deck_price, price32=initial32)
        shop.build_rows(50, False, initial, args.deck_price, age=10, price32=initial32)
        for fifth in (False, True):
            packs = shop.build_rows(50, fifth, initial, args.deck_price, age=9, price32=initial32)
            shop.counter_writes(packs, args.by_pack)
            shop.build_rows(50, fifth, initial, args.deck_price, age=9, price32=initial32)
            shop.cart(packs, initial, args.deck_price, initial32)
            if not fifth:
                shop.collection(packs)
        shop.coverage_price((args.price, args.price32), minimums, args.deck_price)
        shop.random()
        shop.structure_decks(args.rom)
        print(f"{link} OK: 21 deck loads, pack 6 at {args.price} DP from {args.min_percent}%, "
              f"pack 32 at {args.price32} DP from {args.min_percent32}%, "
              f"Dragon's Roar at {args.deck_price} DP, "
              f"counters by {'pack' if args.by_pack else 'row'}, rotation, collection, mixed cart, checkout and RNG")


if __name__ == "__main__":
    main()
