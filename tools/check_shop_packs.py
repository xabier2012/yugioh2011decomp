"""Check shop pack availability, event stamps and the menu notification in linked ARM code."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import ARGS, SCRATCH, STACK, Machine, expect
from check_shift import overlays
from check_story_milestones import EMPTY, fixed_date
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_SP

PACKS = 0x2264
STAMP = 0x2ACC + 3 * 132
ALWAYS = (1, 2, 3, 4, 32, 33, 34)


def bits(packs):
    return sum(1 << (pack - 1) for pack in packs)


class Shop(Machine):
    def __init__(self, link):
        super().__init__(link, duel=False, hooks=[])
        rom = (link / "yugioh2011_eur.nds").read_bytes()
        table = overlays(rom)
        self.table = table
        self.link = link
        self.cpu.mem_write(table["ov001"][1], (link / "build/arm9_ov001.bin").read_bytes())
        cards = dict(pac.parse_pac(pac.nitrofs_files(rom)["Data_arc_pac/bin2.pac"]))
        self.call("Card_InitFiles", SCRATCH)
        for field, base, name in (
            (0x10, 0x02340000, "card_pack.bin"),
            (0x38, 0x02320000, "card_prop.bin"),
            (0x3C, 0x02330000, "card_intid.bin"),
        ):
            self.cpu.mem_write(SCRATCH + field, struct.pack("<I", base))
            self.cpu.mem_write(base, cards[name])
        self.profile = self.addr["gSaveProfile"]
        self.mask = SCRATCH + 0x100
        for name, hook in (("RTC_GetDate", fixed_date), ("SaveEvent_TryAppend", self.observe)):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, hook, begin=pc, end=pc)

    def observe(self, cpu, pc, size, data):
        self.events.append(cpu.reg_read(ARGS[0]))

    def reset(self, total, deduction=0):
        self.events.clear()
        self.cpu.mem_write(self.profile, bytes(0x3338))
        self.cpu.mem_write(self.profile + 0x2ACC, EMPTY)
        self.cpu.mem_write(self.profile + 0x2A4, struct.pack("<H6xH", total, deduction))
        self.cpu.mem_write(self.profile + PACKS + 60 * 4, b"\x01\0\0\0" * 21)
        self.cpu.mem_write(self.addr["gGameState"] + 0x38, struct.pack("<I", 1))

    def build(self, expected, events):
        self.events.clear()
        self.cpu.mem_write(self.mask, bytes(12))
        self.call("ShopPack_AddAvailable", self.mask, 1, thumb=False, limit=2000000)
        expect("available packs", int.from_bytes(self.cpu.mem_read(self.mask, 12), "little"), bits(expected))
        expect("event requests", self.events, events)
        expect("ready byte", self.cpu.mem_read(self.profile + 0x2814, 1), b"\x01")

    def thresholds(self, minimum):
        for total, deduction in ((48, 0), (49, 0), (50, 1), (50, 0), (99, 0), (100, 0), (199, 0), (200, 0)):
            self.reset(total, deduction)
            extra = [p for p, limit in ((6, minimum), (10, 100), (14, 200)) if total - deduction >= limit]
            self.build((*ALWAYS, *extra), [126 + p for p in extra])
            enabled = 6 in extra
            stamp = self.cpu.mem_read(self.profile + STAMP, 3)
            expect("pack 6 event", stamp != EMPTY[:3], enabled)
            expect("first registration", self.call("ShopPack_RegisterNew", 6, 1, self.mask, thumb=False), int(enabled))
            expect("repeat", self.call("ShopPack_RegisterNew", 6, 1, self.mask, thumb=False), 0)
            expect("pack 6 row", self.cpu.mem_read(self.profile + PACKS + 20, 4),
                   b"\x04\0\0\x01" if enabled else bytes(4))
            self.build((*ALWAYS, *extra), [126 + p for p in extra])
            expect("original stamp retained", self.cpu.mem_read(self.profile + STAMP, 3), stamp)

    def rotation(self):
        self.reset(0)
        self.cpu.mem_write(self.profile + PACKS + 60 * 4, bytes(21 * 4))
        for previous, age, chosen, remaining in ((0, 0, 3, 0), (2, 9, 2, 9), (2, 10, 3, 0)):
            self.cpu.mem_write(self.profile + 0x3324, bytes([previous, age]))
            self.build((*ALWAYS, 60 + chosen), [185 + chosen])
            expect("selection", self.cpu.mem_read(self.profile + 0x2815, 1), bytes([chosen]))
            expect("retained slot and age", self.cpu.mem_read(self.profile + 0x3324, 2), bytes([chosen, remaining]))
        for pack in (4, 6, 28, 29, 30, 31):
            row = self.profile + PACKS + 4 * (pack - 1)
            for state in (4, 3, 2, 2):
                self.call("ShopPack_AdvanceState", pack, thumb=False)
                expect("pack state", self.cpu.mem_read(row, 4), bytes([state, 0, 0, int(pack in (6, 31))]))

    def callers(self, minimum):
        for module in (10, 18):
            # The shop and the menu occupy the same overlay slot.
            name = f"ov{module:03d}"
            self.cpu.mem_write(self.table[name][1], (self.link / f"build/arm9_{name}.bin").read_bytes())
            self.cpu.ctl_flush_tb()
            self.reset(49)
            for pack in ALWAYS:
                self.cpu.mem_write(self.profile + PACKS + 4 * (pack - 1), b"\x01")
            if module == 18:
                result = self.call("MainMenu_RegisterPacks", thumb=False, limit=5000000)
                expect("menu pack notice", result, int(minimum == 49))
            else:
                # Stop after the shop has built its second mask, before filling the rows.
                start = self.addr["func_ov010_0214de78"]
                work = SCRATCH + 0x1000
                self.cpu.reg_write(UC_ARM_REG_SP, STACK)
                self.cpu.reg_write(ARGS[0], work)
                self.cpu.emu_start(start, start + 0x70, count=10000000)
                expect("shop stop", self.cpu.reg_read(UC_ARM_REG_PC), start + 0x70)
                actual = int.from_bytes(self.cpu.mem_read(work + 0x10AC, 12), "little")
                expect("shop work mask", actual, bits(ALWAYS) | (32 if minimum == 49 else 0))
            expect("profile row", self.cpu.mem_read(self.profile + PACKS + 20, 4),
                   b"\x04\0\0\x01" if minimum == 49 else bytes(4))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--pack6", type=int, choices=(49, 50), default=50)
    args = parser.parse_args()
    for link in args.links:
        shop = Shop(link)
        shop.thresholds(args.pack6)
        shop.rotation()
        shop.callers(args.pack6)
        print(f"{link} OK: pack 6 at {args.pack6}, events, rotation, shop mask and menu notice")


if __name__ == "__main__":
    main()
