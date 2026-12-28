"""Run the linked Memory Mini Game level and tile rules. Only rand is intercepted."""

import argparse
import struct
from pathlib import Path

from check_display_cells import SCRATCH, Machine, expect
from check_shift import overlays
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0


class Board(Machine):
    def __init__(self, root):
        super().__init__(root, duel=False, hooks=["rand"])
        start, size, bss = overlays((root / "yugioh2011_eur.nds").read_bytes())["ov042"][1:4]
        image = (root / "build/arm9_ov042.bin").read_bytes()
        expect("overlay size", len(image), size)
        self.cpu.mem_write(start, image + bytes(bss))
        self.draws = []

    def hook(self, cpu, pc, size, name):
        if not self.draws:
            raise SystemExit("unexpected random draw")
        cpu.reg_write(UC_ARM_REG_R0, self.draws.pop(0))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def run(self, rule, *args):
        return self.call("MemoryGame_" + rule, SCRATCH, *args, thumb=False)


def levels(board, bonus):
    cpu = board.cpu
    setup = board.addr["gDuelSetup"]
    profile = board.addr["gSaveProfile"]
    cache = SCRATCH + 0x2CC

    def fresh(result):
        cpu.mem_write(cache, b"\xff" * 4)
        expected = min(4, result // 5 + bonus)
        expect(f"level at {result}", board.run("GetLevel"), expected)
        expect("cached level", cpu.mem_read(cache, 4), struct.pack("<I", expected))

    cpu.mem_write(setup + 0xBC, bytes(4))
    cpu.mem_write(setup + 0xEC, struct.pack("<I", 23))
    record = profile + 0x2EC + 4 * 23
    for result in range(256):
        cpu.mem_write(record, bytes([result]))
        fresh(result)
    cpu.mem_write(record, bytes(1))
    expect("same board retains maximum", board.run("GetLevel"), 4)
    fresh(0)

    cpu.mem_write(setup + 0xBC, struct.pack("<I", 1))
    cpu.mem_write(profile + 0x75C, b"\x0f")
    for first, second, result in ((173, 174, 15), (174, 173, 0)):
        cpu.mem_write(setup + 0xEC, struct.pack("<I", first))
        cpu.mem_write(setup + 0xF4, struct.pack("<I", second))
        fresh(result)


def tiles(board, ticks):
    # Kind, state, mark and remaining hint time. Only slots 0 and 8 are eligible.
    cases = [(14, 1, 0, 0), (15, 1, 1, 7), (16, 4, 0, 0), (17, 1, 0, 4),
             (13, 4, 0, 0), (14, 0, 1, 0), (15, 2, 0, 0), (16, 1, 0, 3), (13, 1, 0, 0)]
    start = SCRATCH + 0x470
    image = bytearray(9 * 0xA4)
    for i, fields in enumerate(cases):
        struct.pack_into("<3I12xI", image, i * 0xA4, *fields)
    board.cpu.mem_write(start, bytes(image))
    expect("hidden", board.run("CountHidden", 1), 5)
    expect("eligible", board.run("CountHidden", 0), 2)
    expect("hidden prizes", board.run("CountHiddenPrizes"), 3)
    expect("unmarked prizes", board.run("CountUnmarkedPrizes"), 4)

    def reveal(count, draws, slots):
        board.draws = list(draws)
        board.run("RevealRandom", count)
        expect("remaining draws", board.draws, [])
        for slot in slots:
            struct.pack_into("<I", image, slot * 0xA4 + 0x18, ticks)
        expect("only selected timers change", board.cpu.mem_read(start, len(image)) == image, True)

    reveal(0, [], [])
    reveal(1, [1, 2, 9], [0])
    reveal(3, [0, 17], [8])
    reveal(1, [], [])
    expect("no eligible tiles", board.run("CountHidden", 0), 0)
    expect("hints do not flip tiles", board.run("CountHidden", 1), 5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--bonus", action="store_true", help="expect one extra level before the cap")
    parser.add_argument("--ticks", type=int, default=180, help="expected positive reveal duration")
    args = parser.parse_args()
    if not 0 < args.ticks <= 0x7FFFFFFF:
        parser.error("--ticks must be a positive signed word")
    board = Board(args.link)
    levels(board, args.bonus)
    tiles(board, args.ticks)
    print(f"{args.link} OK: 256 results, cache, ordered pair, three tile counts, "
          f"hint retries and cap (level bonus {int(args.bonus)}, {args.ticks} ticks)")


if __name__ == "__main__":
    main()
