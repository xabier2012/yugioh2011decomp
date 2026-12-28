"""Run the linked Memory Mini Game level, tile rules and drawing with random and sprite calls intercepted."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, SCRATCH, Machine, expect
from check_shift import overlays
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP


class Board(Machine):
    def __init__(self, root):
        super().__init__(root, duel=False, hooks=["rand", "MemoryGame_DrawCell", "func_0203ed70"])
        start, size, bss = overlays((root / "yugioh2011_eur.nds").read_bytes())["ov042"][1:4]
        image = (root / "build/arm9_ov042.bin").read_bytes()
        expect("overlay size", len(image), size)
        self.cpu.mem_write(start, image + bytes(bss))
        self.draws = []

    def hook(self, cpu, pc, size, name):
        if name == "MemoryGame_DrawCell":
            stack = cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 28)
            self.events.append((*[cpu.reg_read(reg) for reg in ARGS], *struct.unpack("<7I", stack)))
        elif name == "func_0203ed70":
            self.events.append(("flip", cpu.reg_read(UC_ARM_REG_R0)))
        else:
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


def rendering(board, ticks, steady):
    """Check all arguments to the cell renderer, including the first back after a hint."""
    tile = SCRATCH + 0x470
    animations = [SCRATCH + 0x2000 + i * 0x58 for i in range(19)]
    for i, pointer in enumerate(animations):
        board.cpu.mem_write(SCRATCH + 0x2FC + i * 20, struct.pack("<I", pointer))

    def cell(animation, frame, base, palette, index=6):
        return (SCRATCH, 2, animation, frame, 146, 246, 1, 1, base << 7, palette << 9, index)

    def prepare(kind, state, timer):
        data = bytearray(0xA4)
        struct.pack_into("<7I", data, 0, kind, state, 0, 146, 246, 0, timer)
        struct.pack_into("<II", data, 0x40, SCRATCH, 6)
        board.cpu.mem_write(tile, bytes(data))
        return data

    def draw(label, events, data):
        board.events.clear()
        board.call("MemoryTile_Draw", tile, thumb=False)
        expect(label, board.events, events)
        expect(f"{label} tile", board.cpu.mem_read(tile, len(data)), data)

    keep = 0xFFFFFFFF
    back = [cell(animations[0], 0, 0, 2)]
    flip = [cell(tile + 0x4C, keep, 0, 2), ("flip", tile + 0x4C)]
    draw("removed", [], prepare(14, 0, 0))
    draw("unknown state", back, prepare(14, 5, 0))
    for state in (2, 3):
        data = prepare(14, state, 0)
        data[4] = 4
        draw(f"flip {state}", flip, data)

    # The DP tile has no card art layer. Each prize has a distinct base and palette.
    for kind, base, palette in ((13, 224, 2), (14, 240, 3), (15, 256, 4), (16, 272, 5)):
        face = [cell(animations[kind], keep, base, palette)]
        if kind >= 14:
            art = (0x20, 0x120, 0x140)[kind - 14]
            face.insert(0, cell(animations[2], keep, art, palette, kind - 5))
        draw(f"face {kind}", face, prepare(kind, 4, ticks))
        # For very long edits, exercise both parities at each end of the countdown.
        spans = [(ticks, 0)] if ticks <= 1024 else [(ticks, ticks - 2), (2, 0)]
        for start, stop in spans:
            data = prepare(kind, 1, start)
            for left in range(start, stop, -1):
                struct.pack_into("<I", data, 0x18, left - 1)
                draw(f"hint {kind} at {left}", face if steady or left & 1 else [], data)
        draw(f"back {kind}", back, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--bonus", action="store_true", help="expect one extra level before the cap")
    parser.add_argument("--ticks", type=int, default=180, help="expected positive reveal duration")
    parser.add_argument("--steady-hint", action="store_true", help="expect faces on every positive tick")
    args = parser.parse_args()
    if not 0 < args.ticks <= 0x7FFFFFFF:
        parser.error("--ticks must be a positive signed word")
    board = Board(args.link)
    levels(board, args.bonus)
    tiles(board, args.ticks)
    if args.ticks > 1024:
        print("Long hint: sampling the first and last two drawing ticks")
    rendering(board, args.ticks, args.steady_hint)
    print(f"Memory drawing OK: flip, DP, three prizes, {'steady' if args.steady_hint else 'blinking'} hints and backs")
    print(f"{args.link} OK: 256 results, cache, ordered pair, three tile counts, "
          f"hint retries and cap (level bonus {int(args.bonus)}, {args.ticks} ticks)")


if __name__ == "__main__":
    main()
