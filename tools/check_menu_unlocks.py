"""Run the linked main menu profile checks and the Card List notice branch in ARM.

Example: python tools/check_menu_unlocks.py build/eur build/eur/shift-menu
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import STACK, expect
from check_shop_packs import PACKS, Shop, bits
from check_story_milestones import EMPTY
from unicorn.arm_const import (
    UC_ARM_REG_PC,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_R8,
    UC_ARM_REG_SP,
)


class Menu(Shop):
    def __init__(self, link):
        super().__init__(link)
        self.cpu.mem_write(self.table["ov018"][1], (link / "build/arm9_ov018.bin").read_bytes())
        self.context = self.addr["data_ov018_022370ec"]

    def menu_call(self, name):
        return self.call(name, self.context, thumb=False, limit=5000000)

    def branch(self, start, end):
        entry = self.addr["func_ov018_0214cf98"]
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.emu_start(entry + start, entry + end, count=2000000)
        expect("menu stop", self.cpu.reg_read(UC_ARM_REG_PC), entry + end)

    def card_lists(self, minimum):
        # Exercise the actual caller, then resume at its queue loop without
        # running unrelated reward checks. Profile bit 14 can force notice 16.
        cpu = self.cpu
        pending = self.profile + 0x2444
        queue = self.addr["data_ov018_0215e68c"] + 0x24
        dirty = self.addr["gGameState"] + 0x34
        for rows, forced, expected in (
            ({6: minimum - 1}, False, ()),
            ({6: minimum}, False, (6,)),
            ({6: min(100, minimum + 1)}, False, (6,)),
            ({60: 100, 61: 100, 81: 100}, False, ()),
            ({1: minimum, 32: 100, 33: 100, 59: 100, 60: 100}, False, (1, 32, 33, 59)),
            ({6: 0}, True, ()),
            ({6: 100}, True, (6,)),
        ):
            self.reset(0)
            for pack, percent in rows.items():
                cpu.mem_write(self.profile + PACKS + 4 * (pack - 1), bytes([1, 16, percent, 0]))
            original = cpu.mem_read(self.profile + PACKS, 81 * 4)
            cpu.mem_write(pending, struct.pack("<I", 0x4002 if forced else 2))
            for repeat in (False, True):
                self.events.clear()
                cpu.mem_write(queue, bytes(54))
                cpu.mem_write(dirty, bytes(4))
                cpu.reg_write(UC_ARM_REG_R6, self.context)
                cpu.reg_write(UC_ARM_REG_R7, 0)
                cpu.reg_write(UC_ARM_REG_R8, pending)
                self.branch(0x6F8, 0x724)
                notice = (forced or bool(expected)) and not repeat
                expect("notice mask", cpu.reg_read(UC_ARM_REG_R7), int(notice) << 16)
                expect("consumed request", cpu.mem_read(pending, 4), struct.pack("<I", 2))
                expect("event requests", self.events, [] if repeat else [206 + p for p in expected])
                expect("list flags", int.from_bytes(cpu.mem_read(self.profile + 0x23A8, 8), "little"), bits(expected))
                for pack in rows:
                    stamp = self.profile + 0x2ACC + (206 + pack) * 3
                    expect("event stamp", cpu.mem_read(stamp, 3) != EMPTY[:3], pack in expected)
                self.branch(0x7E0, 0x84C)
                expected_queue = struct.pack("<2H50x", 16, 26) if notice else bytes(54)
                expect("Card List and save", cpu.mem_read(queue, 54) == expected_queue, True)
                expect("pending save", cpu.mem_read(dirty, 4), struct.pack("<I", notice))
                expect("pack rows intact", cpu.mem_read(self.profile + PACKS, 81 * 4) == original, True)

    def unlocks(self):
        cpu = self.cpu
        self.reset(50)
        cpu.mem_write(self.profile + PACKS + 60 * 4, bytes(21 * 4))
        for pack in (32, 33, 34):
            cpu.mem_write(self.profile + PACKS + 4 * (pack - 1), b"\x01")
        expect("booster and structure deck", self.menu_call("MainMenu_RegisterPacks"), 3)
        expect("already registered", self.menu_call("MainMenu_RegisterPacks"), 0)

        for variable, mask in enumerate((1, 0x42, 4, 0x20, 0x380), 0x4E7F):
            self.reset(0)
            self.call("Save_SetVariable", variable, 1)
            field = self.profile + 0x28AC
            cpu.mem_write(field, struct.pack("<H", 0x8000 | (mask & (mask - 1))))
            expect("story unlock", self.menu_call("MainMenu_ApplyStoryUnlocks"), 1)
            expect("story bits", cpu.mem_read(field, 2), struct.pack("<H", 0x8000 | mask))
            expect("already applied", self.menu_call("MainMenu_ApplyStoryUnlocks"), 0)

        for result in (False, True):
            self.reset(0)
            name = "MainMenu_HasDuelResults" if result else "MainMenu_HasDuelFlags"
            entries = []
            for pair, indices in ((False, range(113, 173)), (False, range(213, 233)), (True, range(30))):
                for i in indices:
                    if result:
                        address = (0x75C if pair else 0x2EC) + 4 * i
                        mask = 1
                    else:
                        address = (0x2848 if pair else 0x2818) + i // 8
                        mask = 1 << (i % 8)
                    address += self.profile
                    entries.append((address, mask))
                    cpu.mem_write(address, bytes([cpu.mem_read(address, 1)[0] | mask]))
            expect(name, self.menu_call(name), 1)
            for address, mask in entries:
                value = bytes(cpu.mem_read(address, 1))
                cpu.mem_write(address, bytes([value[0] ^ mask]))
                expect("missing entry", self.menu_call(name), 0)
                cpu.mem_write(address, value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--card-list", type=int, choices=range(1, 101), default=80, metavar="PERCENT")
    args = parser.parse_args()
    for link in args.links:
        menu = Menu(link)
        menu.card_lists(args.card_list)
        menu.unlocks()
        print(f"{link} menu OK: Card List at {args.card_list}%, save queue, story flags and duel records")


if __name__ == "__main__":
    main()
