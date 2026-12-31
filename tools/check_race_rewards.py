"""Exercise race card draws, the direct return and black01 grants in linked ARM code."""

import argparse
import struct
from pathlib import Path

import pac
from card_prop import CID_FIRST, INDEX_MASK
from check_display_cells import SCRATCH, expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_race_pattern import ROM, StoryReplay, race_machine
from check_story_rewards import card_tables, presentation
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

LISTS = ((3542, 3429, 3444), (3530, 3531, 3561), (3528, 3456, 3539), (3527, 3559, 3543), (3435, 3570, 3514))


def boundaries(link, edited):
    """Supply rolls on both sides of each cutoff, including the last common index."""
    game = race_machine(link, "ov034")
    cpu = game.cpu

    def supply(uc, pc, size, user):
        uc.reg_write(UC_ARM_REG_R0, next(rolls))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    rand = game.addr["rand"]
    cpu.hook_add(UC_HOOK_CODE, supply, begin=rand, end=rand)
    count = 0
    for course, prizes in enumerate(LISTS):
        exclusive, first, second = (3542, 3531, 3561) if edited and course == 3 else prizes
        for pattern, limits in enumerate(((1, 8), (5, 15), (12, 30))):
            for bonus in (0, 30):
                low, high = (100, 100) if edited and not pattern else limits
                low += bonus
                high += bonus
                tag = course | (0x4000 if bonus else 0)
                for roll in sorted({0, 99, low - 1, low, high - 1, high} & set(range(100))):
                    rolls = iter((roll, 149, roll, 0, roll, 149, roll, 0))
                    label = f"tag {tag:#x}, pattern {pattern}, roll {roll}"
                    cpu.mem_write(SCRATCH, b"\x55" * 24)
                    game.call("Race_DrawRewardCards", tag, pattern, 2, 2, SCRATCH, thumb=False)
                    expect(label + " unused rolls", list(rolls), [])
                    both = (second, first) if roll < high else (3597, 3401)
                    ones = (exclusive, exclusive) if roll < low else both
                    actual = struct.unpack("<6i", cpu.mem_read(SCRATCH, 24))
                    expect(label, actual, ones + both + (-1, 0x55555555))
                    count += 1
    print(f"{count} draw cases across five lists, three patterns and both tag states")


def direct_return(link, edited):
    """Run the caller with the linked PRNG. Seed 0 gives rolls 0, 88, 98, 45 and 22."""
    game = race_machine(link, "ov034")
    cpu, addr = game.cpu, game.addr
    report = addr["data_020b6d90"]
    for offset, value in ((0, 5), (4, 5), (0x30, 3), (0x34, 0), (0x38, 10), (0x40, 1), (0x44, 1)):
        cpu.mem_write(report + offset, struct.pack("<I", value))
    effects = addr["data_020b910c"]
    cpu.mem_write(effects + 0x2C, struct.pack("<I", 0x10001))
    cpu.mem_write(effects + 0x34, bytes(4))
    cpu.mem_write(addr["gOverlayState"], bytes(0x28))
    cpu.mem_write(addr["gOverlayContext"], struct.pack("<I", 0x02240000))
    for key in range(16, 22):
        game.call("Save_SetVariable", key, 77)
    game.call("srand", 0)
    game.call("func_ov034_0215d220", thumb=False)
    variables = {key: game.call("Save_GetVariable", key) for key in (8, 16, 17, 18, 19, 20, 21)}
    cards = (3542, 3561) if edited else (3527, 3425)
    expect("direct return", tuple(variables.values()), (1, *cards, 0, 0, 0, 10))
    # Fill all five slots, including duplicate grants on the edited link.
    cpu.mem_write(report + 0x40, struct.pack("<II", 2, 3))
    cpu.mem_write(addr["gOverlayState"], bytes(0x28))
    game.call("srand", 0)
    game.call("func_ov034_0215d220", thumb=False)
    cards = (3542, 3542, 3561, 3561, 3531) if edited else (3527, 3425, 3508, 3565, 3507)
    for key in variables:
        variables[key] = game.call("Save_GetVariable", key)
    expect("full report", tuple(variables.values()), (1, *cards, 10))
    return variables


class Grants(StoryReplay):
    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        collection = self.addr["gSaveProfile"] + COLLECTION
        expected = bytearray(COLLECTION_SIZE)
        self.cpu.mem_write(collection, bytes(expected))
        mapping = self.archives.members["bin2"]["card_intid.bin"]
        with self.maps.isolated(), b.case("black01 pickup cards", self.variables):
            self.cpu.mem_write(b.settings, struct.pack("<I", 1 << 8))
            b.expect(0x422B, 0x901, 8, start=0x4225)
            b.finish(1)
            for i in range(5):
                offset = 0x71 * i
                cid = self.variables[16 + i]
                b.read(0x423B + offset, 16 + i, cid)
                if not cid:
                    continue
                # Check the scene arguments but skip the picture and caption handlers.
                presentation(b, (0x980, 99), (0x550, 0x266E + 0x10 * i), (0x556, 0, cid),
                             (0x552, 0, 0), (0x554, 0, 2), (0xA01, 20))
                b.expect(0x4275 + offset, 0x557, cid, 1)
                index = struct.unpack_from("<H", mapping, (cid - CID_FIRST) * 2)[0] & INDEX_MASK
                with card_tables(self, "e", cid, index, grant=True):
                    b.finish()
                expected[index // 2] += 1 << (4 * (index % 2))
                expected[FLAGS + index] = 9
                expect(f"collection after {cid}", self.cpu.mem_read(collection, COLLECTION_SIZE) == expected, True)
                presentation(b, (0x980, 426), (0xA01, 60), (0x889, cid),
                             (0x882, 0xFFFF812C, 503), (0x554, 0, 3), (0xA01, 20), (0x551, 0), (0x888, 0))
                b.expect(0x42A4 + offset, 0x900, 16 + i, 0)
                b.finish()
            b.read(0x4470, 21, 10)
            self.remaining = [self.call("Save_GetVariable", key, thumb=True) for key in range(16, 21)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--edited", action="store_true", help="expect the course 5 and pattern 0 example")
    args = parser.parse_args()
    boundaries(args.link, args.edited)
    variables = direct_return(args.link, args.edited)
    story = Grants(args.link, pac.nitrofs_files((args.link / ROM).read_bytes()))
    story.variables = variables
    story.story_requests("black01", False)
    expect("consumed slots", story.remaining, [0] * 5)
    print(f"{args.link} OK: black01 granted {[variables[i] for i in range(16, 21)]}, 10 DP pending")


if __name__ == "__main__":
    main()
