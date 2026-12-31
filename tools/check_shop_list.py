"""Run the linked shop row builder, collection counters and cart in ARM mode."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_index import expected_deck
from check_display_cells import ARGS, SCRATCH, expect
from check_shop_packs import PACKS, Shop
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R7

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

    def structure_decks(self):
        """Run the deck name lookup, formatter and loader against the linked ROM."""
        files = pac.nitrofs_files((self.link / "yugioh2011_eur.nds").read_bytes())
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

    def build_rows(self, total, fifth, price, deck_price, age=0):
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
            cost = {6: price, 61: deck_price, 63: 2000}.get(pack, 150)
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

    def cart(self, packs, price, deck_price):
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
        total(price + deck_price)
        self.checkout(price + deck_price - 1, False)
        self.checkout(price + deck_price, True)
        self.call("func_ov010_0214da10", WORK, thumb=False)
        expect("deck stock cleared", self.read(self.profile + 0x3326, 1), 0)
        expect("deck status", self.cpu.mem_read(self.profile + 0x2354, 4), bytes([1, 0, 0, 0]))

    def collection(self, packs):
        self.cpu.mem_write(self.profile + 0x116F, b"\x01" * 0x10D2)
        self.call("ShopList_UpdateCompletion", WORK, thumb=False, limit=12000000)
        for i, pack in enumerate(packs[:-1]):
            expect(f"full row {i}", self.read(ROWS + STRIDE * i + 4), 100)
            expect(f"saved percent {pack}", self.read(self.profile + PACKS + 4 * (pack - 1) + 2, 1), 100)
        expect("locked pack 5", self.read(self.profile + PACKS + 4 * 4 + 2, 1), 0)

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
    parser.add_argument("--price", type=int, choices=(150, 100), default=150)
    parser.add_argument("--deck-price", type=int, choices=(2000, 1000), default=2000)
    args = parser.parse_args()
    for link in args.links:
        shop = ShopList(link)
        shop.build_rows(49, False, args.price, args.deck_price)
        shop.build_rows(50, False, args.price, args.deck_price, age=10)
        for fifth in (False, True):
            packs = shop.build_rows(50, fifth, args.price, args.deck_price, age=9)
            shop.cart(packs, args.price, args.deck_price)
            if not fifth:
                shop.collection(packs)
        shop.random()
        shop.structure_decks()
        print(f"{link} OK: 21 deck loads, pack 6 at {args.price} DP, Dragon's Roar at {args.deck_price} DP, "
              "rotation, collection, mixed cart, checkout and RNG")


if __name__ == "__main__":
    main()
