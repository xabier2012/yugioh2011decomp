"""Run story command 0xB00 with controlled pack availability and the linked card database code."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import ARGS, expect
from check_reward_exit import exchange
from check_rpg_paths import SOURCE, StoryReplay
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

PACKS = 0x02250000


class Draw(StoryReplay):
    def __init__(self, root, files, cards):
        super().__init__(root, files)
        self.store(self.addr["data_ov031_02198304"] + 0x24, SOURCE)
        self.tables = ((0x38, 0x02230000, "card_prop.bin"), (0x3C, 0x02240000, "card_intid.bin"),
                       (0x10, PACKS, "card_pack.bin"))
        for _, base, name in self.tables:
            self.cpu.mem_write(base, cards[name])
        for name in ("Card_LoadAll", "Card_FreeAll", "GameText_Load", "GameText_Free", "PackText_Load",
                     "PackText_LoadNames", "PackText_Free", "func_ov031_0217fd94", "Card_ListPackCards"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.supply, name, begin=pc, end=pc)

    def store(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value))

    def supply(self, cpu, pc, size, name):
        arg = cpu.reg_read(ARGS[0])
        if name == "Card_ListPackCards":
            self.listed.append(arg)
            return
        if name == "Card_LoadAll":
            files = self.word(self.addr["sCardDb"] + 0x10)
            for field, base, _ in self.tables:
                self.store(files + field, base)
        elif name == "func_ov031_0217fd94":
            expect("mask mode", cpu.reg_read(ARGS[1]), 0)
            expect("initial mask", cpu.mem_read(arg, 12), bytes(12))
            cpu.mem_write(arg, self.mask.to_bytes(12, "little"))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def draw(self, mask, seed, pack, cid, following):
        self.mask = mask
        self.listed = []
        self.releases.clear()
        self.store(self.addr["gGameState"] + 0x38, seed)
        self.store(SOURCE + 0x104, 0xFFFFFFFF)
        self.call("func_ov031_02165678", 0xB00, SOURCE + 4, limit=2000000)
        expect("selected pack", self.listed, [pack] if pack else [])
        expect("story CID", self.word(SOURCE + 0x104), cid)
        expect("next random number", self.call("rand", thumb=True), following)
        expect("distinct frees", len(set(self.releases)), 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--skip-adhesion", action="store_true", help="expect CID 5624 appended to the story exclusions")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    for root in args.links:
        story = Draw(root, files, cards)
        expected = 0x1E85 if args.skip_adhesion else 0x15F8
        story.draw(0, 1, None, 0, 16838)
        story.draw(1 << 32, 1, 33, expected, 10113)
        story.draw(1 << 2, 244, 3, 0x1685 if args.skip_adhesion else 0x15F8, 7900)
        # 16838 % 3 selects the last pack. Bits above pack 59 must not count.
        story.draw((1 << 96) - (1 << 58) | (1 << 31) | 1, 1, 59, 0xD70, 10113)
        # Stock packs omit both endpoints of the original exclusion list.
        for index in (1, 244):
            story.cpu.mem_write(PACKS + 8 * index + 4, bytes([33]))
        story.draw(1 << 32, 1, 33, expected, 10113)
        exchange(root, cards)
        print(f"{root} OK: 0xB00, pack 33 -> {expected:#06x}, pack 3, mask bounds, exclusions, unchanged trade")


if __name__ == "__main__":
    main()
