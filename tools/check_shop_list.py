"""Run the linked shop row builder, collection counters and cart in ARM mode."""

import argparse
import struct
from pathlib import Path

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

    def build_rows(self, total, fifth, price):
        self.reset(total)
        self.cpu.mem_write(self.profile + PACKS + 60 * 4, bytes(21 * 4))
        self.cpu.mem_write(self.profile + 0x3324, b"\x01")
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
        packs.extend([32, 33, 34, 61])
        expect("visible count", self.read(WORK + 0x10A4, 2), len(packs))
        expect("visible icons", self.icons, [(i, i) for i in range(7)])
        expect("card list buffer", self.events[-2:], [("alloc", 0x4348, 4, 0), ("free", self.allocation)])
        for i, pack in enumerate(packs):
            row = ROWS + i * STRIDE
            expect(f"row {i}", self.read(row, 2), pack)
            expect(f"price {pack}", self.read(row + 8, 2), 2000 if pack == 61 else price if pack == 6 else 150)
            expect(f"coverage {pack}", self.read(row + 4), 0xFFFFFFFF if pack == 61 else 0)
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

    def cart(self, packs, price):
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
        total(2 * price + 2000)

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
    args = parser.parse_args()
    for link in args.links:
        shop = ShopList(link)
        shop.build_rows(49, False, args.price)
        for fifth in (False, True):
            packs = shop.build_rows(50, fifth, args.price)
            shop.cart(packs, args.price)
            if not fifth:
                shop.collection(packs)
        shop.random()
        print(f"{link} OK: pack 6 at {args.price} DP, rows, collection, selection, total, checkout and RNG")


if __name__ == "__main__":
    main()
