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
                     "PackText_LoadNames", "PackText_Free", "StoryPack_AddAvailable", "Card_ListPackCards"):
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
        elif name == "StoryPack_AddAvailable":
            if arg == SOURCE:  # Direct mask checks use the linked routine in both modes.
                return
            expect("mask mode", cpu.reg_read(ARGS[1]), 0)
            expect("initial mask", cpu.mem_read(arg, 12), bytes(12))
            if self.mask is None:
                return
            cpu.mem_write(arg, self.mask.to_bytes(12, "little"))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def draw(self, mask, seed, pack, cid, following):
        self.mask = mask
        self.listed = []
        self.releases.clear()
        self.store(self.addr["gGameState"] + 0x38, seed)
        self.store(SOURCE + 0x104, 0xFFFFFFFF)
        self.call("func_ov031_02165678", 0xB00, SOURCE + 4, limit=4000000)
        expect("selected pack", self.listed, [pack] if pack else [])
        expect("story CID", self.word(SOURCE + 0x104), cid)
        expect("next random number", self.call("rand", thumb=True), following)
        expect("distinct frees", len(set(self.releases)), 3)

    def availability(self, minimum):
        profile = self.addr["gSaveProfile"]
        self.cpu.mem_write(profile, bytes(0x3338))
        self.call("Save_SetVariable", 0x27E0, 1, thumb=True)
        self.call("Save_SetVariable", 15, 7, thumb=True)

        def bits(*packs):
            return sum(1 << (pack - 1) for pack in packs)

        def check_mask(expected):
            self.cpu.mem_write(SOURCE, bytes(12))
            self.call("StoryPack_AddAvailable", SOURCE, 1, limit=100000)
            actual = int.from_bytes(self.cpu.mem_read(SOURCE, 12), "little")
            expect("pack mask", hex(actual), hex(expected))

        base = bits(1, 2, 3, 4, 32, 33, 34)
        for total, deductions in ((48, 0), (49, 0), (50, 1), (50, 0), (99, 0), (100, 0), (199, 0), (200, 0)):
            self.cpu.mem_write(profile + 0x2A4, struct.pack("<H6xH", total, deductions))
            value = total - deductions
            expect("stat 1", self.call("Save_GetStat", 1, thumb=True), value)
            expected = base
            for pack, threshold in ((6, minimum), (10, 100), (14, 200)):
                if value >= threshold:
                    expected |= bits(pack)
            check_mask(expected)
            if value <= 50:
                # The first draw is 908. Its remainder changes from 5 to 4 when pack 6 joins.
                pack, cid = (6, 0x183A) if value >= minimum else (33, 0x1E1F)
                self.draw(None, 2, pack, cid, 10239)

        self.store(profile + 0x2A4, 0)
        singles = profile + 0x2EC
        pairs = profile + 0x75C
        # The six extra records for pack 46 start just beyond the 113 checked by pack 39.
        self.cpu.mem_write(singles + 113 * 4, b"\x03\0\0\0" * 6)
        check_mask(base | bits(46))
        self.cpu.mem_write(singles + 118 * 4, b"\x02")
        check_mask(base)
        self.cpu.mem_write(singles, b"\0\x01\0\0" * 113)
        self.cpu.mem_write(pairs + 30 * 4, b"\0\0\x01\0" * 19)
        check_mask(base | bits(39))
        self.cpu.mem_write(pairs + 48 * 4, bytes(4))
        check_mask(base)
        self.cpu.mem_write(singles, b"\x03\0\0\0" * 119)
        self.cpu.mem_write(pairs, b"\x03\0\0\0" * 49)
        check_mask(base | bits(8, 12, 16, 18, 20, 25, 28, 30, 31, 35, 36, 37, 38, 39, 40, 42, 46))

        # Set every switch condition. The last bit is for collection completion only.
        for key in range(0x4E40, 0x4E56):
            self.call("Save_SetVariable", key, 1, thumb=True)
        self.store(profile + 0x2A4, 200)
        self.cpu.mem_write(profile + 0x2818, b"\xff" * 0x44)
        all_packs = (1 << 59) - 1
        check_mask(all_packs)
        self.cpu.mem_write(profile + 0x2264, b"\x01\0\0\0" * 59)
        self.cpu.mem_write(profile + 0x116F, b"\x01" * 4306)
        check_mask(all_packs)
        # Reinstall the card pointers outside the handler's temporary stack frame.
        self.call("Card_InitFiles", SOURCE + 0x400, thumb=True)
        for field, base_address, _ in self.tables:
            self.store(SOURCE + 0x400 + field, base_address)
        for last in (1, 0):
            self.cpu.mem_write(profile + 0x2264 + 58 * 4, bytes([last]))
            self.cpu.mem_write(SOURCE, bytes(12))
            self.call("StoryPack_AddAvailable", SOURCE, 0, limit=4000000)
            actual = int.from_bytes(self.cpu.mem_read(SOURCE, 12), "little")
            expect("collection bit", hex(actual), hex(all_packs | last << 59))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--skip-adhesion", action="store_true", help="expect CID 5624 appended to the story exclusions")
    parser.add_argument("--pack6", type=int, choices=(49, 50), help="test real pack rules with this stat 1 threshold")
    args = parser.parse_args()
    if args.pack6 and args.skip_adhesion:
        parser.error("test the pack rules and the extra exclusion separately")
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    for root in args.links:
        story = Draw(root, files, cards)
        if args.pack6:
            story.availability(args.pack6)
            print(f"{root} OK: 0xB00 with real mask, pack 6 at {args.pack6}, packs 10/14, single and pair checks")
            continue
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
