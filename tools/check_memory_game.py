"""Run memory game rules, movement and drawing with prepared slots and intercepted output calls."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, SCRATCH, Machine, expect
from check_shift import overlays
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP


class Board(Machine):
    def __init__(self, root, *, check_indicators=False, check_layers=False):
        self.setup_hooks = ("MemoryGame_DealTiles", "func_ov042_02161204", "Card_GetFrame",
                            "MemoryTile_LoadCard", "func_ov042_02160e48")
        self.cell_hooks = ("Display_SetCellFrame", "Display_DrawCell", "Display_SetCellAnimationActive",
                           "NNS_G2dTickCellAnimation") if check_indicators or check_layers else ()
        draw = "Display_DrawCellAnimation" if check_layers else "MemoryGame_DrawCell"
        super().__init__(root, duel=False, hooks=["rand", draw, "func_0203ed70",
                                                "func_02034b80", "NNS_G2dInitCellAnimation", *self.setup_hooks,
                                                *self.cell_hooks])
        start, size, bss = overlays((root / "yugioh2011_eur.nds").read_bytes())["ov042"][1:4]
        image = (root / "build/arm9_ov042.bin").read_bytes()
        expect("overlay size", len(image), size)
        self.cpu.mem_write(start, image + bytes(bss))
        self.draws = []

    def hook(self, cpu, pc, size, name):
        if name in self.setup_hooks:
            cpu.reg_write(UC_ARM_REG_R0, 0)
        elif name == "NNS_G2dInitCellAnimation":
            dest, seq, bank = (cpu.reg_read(reg) for reg in ARGS[:3])
            self.events.append((dest, seq, bank, bytes(cpu.mem_read(dest, 0x58))))
        elif name == "func_02034b80":
            self.events.append(("cue", *(cpu.reg_read(reg) for reg in ARGS)))
        elif name in ("Display_DrawCell", "Display_DrawCellAnimation"):
            display, cell, position, affine = (cpu.reg_read(reg) for reg in ARGS)
            stack = cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 32)
            self.events.append((name, display, cell, *struct.unpack("<2i", cpu.mem_read(position, 8)),
                                affine, *struct.unpack("<8I", stack)))
        elif name in self.cell_hooks:
            self.events.append((name, *(cpu.reg_read(reg) for reg in ARGS[:2])))
        elif name == "MemoryGame_DrawCell":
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


def indicators(board, badge_x):
    cpu = board.cpu
    badge = SCRATCH + 0x1000
    page = SCRATCH + 0x1100
    for offset, animation in ((0xA3C, badge), (0xA50, page)):
        cpu.mem_write(SCRATCH + offset, struct.pack("<I", animation))
        cpu.mem_write(animation + 0x30, struct.pack("<I", animation + 0x80))

    def draw(animation, x, y, tile, palette):
        return ("Display_DrawCell", 2, animation + 0x80, x << 12, y << 12, 0,
                0, 0, 1, 0, tile, palette, 0, 0)

    def animated(animation, x, y, tile, palette):
        return [draw(animation, x, y, tile, palette),
                ("Display_SetCellAnimationActive", animation, 1),
                ("NNS_G2dTickCellAnimation", animation, 4096)]

    def check(rule, expected, *args):
        board.events.clear()
        board.run(rule, *args)
        expect(f"{rule} at phase {phase}, reward flag {flag}", board.events, expected)

    for flag in (0, 1):
        cpu.mem_write(SCRATCH + 0x2C, struct.pack("<I", flag))
        for phase in range(26):
            cpu.mem_write(SCRATCH + 0xA60, struct.pack("<I", phase))
            visible = flag and (phase == 12 or 14 <= phase <= 19 or 21 <= phase <= 24)
            check("DrawRewardBadge", animated(badge, badge_x, 144, 0xD400, 0x120) if visible else [])
            check("DrawPageIndicator", animated(page, 212, 160, 0xB000, 0x160) if phase == 10 else [])

    check("DrawAnimatedCell", [("Display_SetCellFrame", badge, 3), draw(badge, 56, 144, 0xD400, 0x120)],
          2, badge, 3, 56, 144, 1, 0, 0xD400, 0x120)


def prize_layers(board, offset):
    cpu = board.cpu
    matrix = board.addr["gMemoryCellMatrix"]
    tile = SCRATCH + 0x470
    animations = [SCRATCH + 0x2000 + i * 0x58 for i in range(19)]
    for i, pointer in enumerate(animations):
        cpu.mem_write(SCRATCH + 0x2FC + i * 20, struct.pack("<I", pointer))
    cpu.mem_write(tile + 0x40, struct.pack("<II", SCRATCH, 6))

    def layer(slot, base, palette, index, shift=0, frame=None):
        animation = animations[slot]
        draw = ("Display_DrawCellAnimation", 2, animation, (146 + shift) << 12, 54 << 12,
                index & 0xFFFF, 0, matrix if index != -1 else 0, 1, 1, base << 7, palette << 9, 0, 0)
        if frame is not None:
            return [("Display_SetCellFrame", animation, frame), draw]
        return [draw, ("Display_SetCellAnimationActive", animation, 1),
                ("NNS_G2dTickCellAnimation", animation, 4096)]

    def check(label, expected, function, *args):
        cpu.mem_write(matrix, bytes([0xFF]) * 16)
        board.events.clear()
        board.call(function, *args, thumb=False)
        expect(label, board.events, expected)
        expect("identity matrix", struct.unpack("<4i", cpu.mem_read(matrix, 16)), (4096, 0, 0, 4096))

    for kind, art in ((13, None), (14, 0x20), (15, 0x120), (16, 0x140)):
        cpu.mem_write(tile, struct.pack("<5I", kind, 4, 0, 146, 54))
        palette = kind - 11
        layers = layer(2, art, palette, kind - 5, offset) if art else []
        layers += layer(kind, 224 + (kind - 13) * 16, palette, 6)
        check(f"face {kind}", layers, "MemoryTile_Draw", tile)
        cpu.mem_write(tile + 4, struct.pack("<I", 1))
        check(f"back {kind}", layer(0, 0, 2, 6, frame=0), "MemoryTile_Draw", tile)

    check("no affine slot", layer(0, 0, 2, -1, frame=3), "MemoryGame_DrawCell",
          SCRATCH, 2, animations[0], 3, 146, 54, 1, 1, 0, 0x400, 0xFFFFFFFF)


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


def movement(board, order):
    """Start with prepared slots. Run the linked position table, motion and draw dispatcher."""
    cpu = board.cpu
    start = SCRATCH + 0x470
    back = SCRATCH + 0x2000
    for missing in ((), (1, 6)):
        cpu.mem_write(SCRATCH, bytes(0x1000))
        cpu.mem_write(SCRATCH + 0x2FC, struct.pack("<I", back))
        slots = [i for i in range(9) if i not in missing]
        for i in slots:
            cpu.mem_write(start + i * 0xA4 + 4, struct.pack("<I", 1))
        expect("start board", board.run("StartBoard"), 1)
        arrivals = slots if order == "forward" else slots[::-1]
        for i in range(9):
            tile = start + i * 0xA4
            expect("owner and affine index", struct.unpack("<2I", cpu.mem_read(tile + 0x40, 8)), (SCRATCH, i))
            move = struct.unpack("<8i", cpu.mem_read(tile + 0x20, 32))
            if i in missing:
                expect("no motion in the gap", move, (0,) * 8)
                continue
            x, y = 146 + i % 3 * 40, 56 + i // 3 * 51
            delay = 10 * arrivals.index(i)
            expect(f"deal slot {i}", move, (1, delay, 128, -64, x, y, 15, 0))

        # State 10 skips the entire update. State 11 advances each tile before drawing it.
        board.events.clear()
        cpu.mem_write(SCRATCH + 0xA60, struct.pack("<I", 10))
        board.call("func_ov042_02160294", SCRATCH, thumb=False)
        expect("before entry", board.events, [])
        cpu.mem_write(SCRATCH + 0xA60, struct.pack("<I", 11))
        for tick in range(1, 10 * (len(slots) - 1) + 18):
            board.events.clear()
            board.call("func_ov042_02160294", SCRATCH, thumb=False)
            events = []
            for i in slots:
                tile = start + i * 0xA4
                elapsed = tick - 10 * arrivals.index(i)
                if elapsed == 1:
                    events.append(("cue", 98, 0xFFFFFFFF, 0, 1))
                step = min(15, max(0, elapsed))
                x = 128 + (18 + i % 3 * 40) * step // 15 if step else 0
                y = -64 + (120 + i // 3 * 51) * step // 15 if step else 0
                events.append((SCRATCH, 2, back, 0, x, y & 0xFFFFFFFF, 1, 1, 0, 2 << 9, i))
                moving, wait = struct.unpack("<2i", cpu.mem_read(tile + 0x20, 8))
                expect("delay and completion", (moving, wait), (int(elapsed <= 15), max(0, -elapsed)))
            expect(f"entry tick {tick}", board.events, events)

    # Move a settled tile again. X alone selects both current coordinates.
    board.call("MemoryTile_Move", start, 10000, 0, 129, 25, 5, 0, thumb=False)
    for tick in range(1, 7):
        board.events.clear()
        board.call("MemoryTile_Update", start, thumb=False)
        expect("one new cue", board.events, [("cue", 98, 0xFFFFFFFF, 0, 1)] if tick == 1 else [])
        step = min(5, tick)
        expect("negative displacement truncates toward zero", struct.unpack("<2i", cpu.mem_read(start + 12, 8)),
               (146 - 17 * step // 5, 56 - 31 * step // 5))


def load_face(board):
    """Inspect the copied animation at the SDK boundary, before its controller is reset."""
    cpu = board.cpu
    tile = SCRATCH + 0x470
    bank, sequences, cells, face = (SCRATCH + 0x2000 + i * 0x100 for i in range(4))
    data = bytes(range(0x58))
    cpu.mem_write(face, data)
    cpu.mem_write(bank, struct.pack("<HHI", 2, 0, sequences))
    cpu.mem_write(SCRATCH + 0x2F4 + 14 * 20, struct.pack("<3I", bank, cells, face))
    cpu.mem_write(tile, struct.pack("<I", 14))
    board.call("MemoryTile_SetOwner", tile, SCRATCH, 3, thumb=False)
    before = cpu.mem_read(tile, 0x4C)
    board.events.clear()
    board.call("MemoryTile_LoadFace", tile, thumb=False)
    board.call("MemoryTile_InitAnimation", tile, 1, thumb=False)
    expect("face and alternate sequence", board.events,
           [(tile + 0x4C, sequences + i * 16, cells, data) for i in range(2)])
    expect("unchanged tile state", cpu.mem_read(tile, 0x4C), before)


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
    parser.add_argument("--deal-order", choices=("forward", "reverse"), default="forward")
    focused = parser.add_mutually_exclusive_group()
    focused.add_argument("--art-offset", type=int, choices=(0, 4), help="only check the prize layers and matrix")
    focused.add_argument("--badge-x", type=int, choices=(56, 64), help="only check the badge and page indicators")
    args = parser.parse_args()
    if not 0 < args.ticks <= 0x7FFFFFFF:
        parser.error("--ticks must be a positive signed word")
    if args.badge_x is not None or args.art_offset is not None:
        if args.bonus or args.ticks != 180 or args.steady_hint or args.deal_order != "forward":
            parser.error("focused drawing checks cannot test deal, hint or level edits")
        if args.art_offset is not None:
            prize_layers(Board(args.link, check_layers=True), args.art_offset)
            print(f"Memory layers OK: prize art x offset {args.art_offset}, DP, backs and affine slots")
            return
        indicators(Board(args.link, check_indicators=True), args.badge_x)
        print(f"Memory indicators OK: badge x={args.badge_x}, page x=212, both flags, phases 0-25 and fixed frame")
        return
    board = Board(args.link)
    levels(board, args.bonus)
    tiles(board, args.ticks)
    if args.ticks > 1024:
        print("Long hint: sampling the first and last two drawing ticks")
    load_face(board)
    movement(board, args.deal_order)
    print(f"Memory movement OK: {args.deal_order} deal, gaps, signed offsets and one cue per move")
    rendering(board, args.ticks, args.steady_hint)
    print(f"Memory drawing OK: flip, DP, three prizes, {'steady' if args.steady_hint else 'blinking'} hints and backs")
    print(f"{args.link} OK: 256 results, cache, ordered pair, three tile counts, "
          f"hint retries and cap (level bonus {int(args.bonus)}, {args.ticks} ticks)")


if __name__ == "__main__":
    main()
