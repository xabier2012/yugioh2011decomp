"""Check line starts, text measurements and timed page draws in the linked ARM9."""

import argparse
import struct
from pathlib import Path

import lcfont
import pac
from check_display_cells import ARGS, RETURN, Machine, expect
from check_lcfont_draw import (
    DST,
    FILL,
    PAGE,
    PLAIN,
    SHEET,
    SRC,
    WIDTH,
    check_image,
    pixels,
    read_sheets,
)
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

# Japanese punctuation and small kana. The renderer compares raw pairs in every language.
PROHIBITED = frozenset(
    char.encode("shift_jis") for char in "、。・？！ー‐／〜…）」』】ぁぃぅぇぉっゃゅょァィゥェォッャュョヵヶ"
)
KOREAN = b"!),-./?~"


def line_starts(m, all_pairs):
    samples = {int.from_bytes(pair, "big") + delta for pair in PROHIBITED for delta in (-1, 0, 1)}
    samples.update(first << 8 | last for first in range(256) for last in (0, 255))
    count = 0
    for language in range(7):
        m.call("Font_SetLanguage", language)
        pairs = range(65536) if all_pairs and language in (0, 6) else sorted(samples)
        for code in pairs:
            raw = code.to_bytes(2, "big")
            m.cpu.mem_write(SRC, raw)
            expected = raw in PROHIBITED or (language == 6 and raw[0] in KOREAN)
            expect(f"language {language}, pair {code:#06x}", m.call("Text_CannotStartLine", SRC), int(expected))
            count += 1
    return count


def measure(m):
    cpu, state = m.cpu, m.addr["gTextState"]
    wide = "あ".encode("shift_jis")
    comma = "、".encode("shift_jis")
    # Text, width and height in tiles, start x and y, maximum x, final x and y.
    cases = (
        (b"", 2, 12, 0, 0, 0, 0, 0),
        (wide * 2, 2, 12, 0, 0, 16, 16, 0),
        (wide * 3, 2, 12, 0, 0, 16, 8, 12),
        (wide * 2 + comma, 2, 12, 0, 0, 16, 16, 12),
        (wide * 2 + comma + wide, 2, 12, 0, 0, 16, 8, 24),
        (wide * 3, 3, 12, 3, 2, 19, 11, 14),
        (wide * 4, 2, 1, 0, 0, 0, 0, 0),
        (wide * 33, 128, 12, 0, 0, 264, 264, 0),
        (b"\n", 2, 12, 0, 0, 0, 0, 12),
        (wide * 2 + b"\n" + wide, 2, 12, 0, 0, 16, 8, 12),
    )
    m.call("Font_SetLanguage", 0)
    for data, width, height, x, y, maximum, last, bottom in cases:
        args = (SRC, width, height, 8, 12, x, y, 8)
        cpu.mem_write(SRC, data + bytes(6))
        cpu.mem_write(state + 28, struct.pack("<I", 999))
        label = f"{data!r} in {width}x{height}"
        expect(label + " bounds", m.call("Text_MeasureBounds", *args), maximum << 16 | bottom)
        expect(label + " maximum", cpu.mem_read(state + 28, 4), struct.pack("<I", maximum))
        # The byte above the maximum x is added to it. A carry survives at 256 pixels.
        packed = (((last << 8) + maximum) & 0xFFFF) << 16 | bottom
        expect(label + " packed", m.call("Text_MeasurePackedPen", *args), packed)
        expect(label + " line", m.call("Text_MeasureLineIndex", *args), bottom // 12)

    expect("null text", m.call("Text_MeasureWidth", 0, 8), 0)
    expect("null text with advance", m.call("Text_MeasureWidthWithAdvance", 0, 5, 8), 0)
    cpu.mem_write(SRC, wide * 129 + bytes(6))
    expect("129th glyph on second row", m.call("Text_MeasureWidth", SRC, 8), 8)
    # Seed the FW cache with three pixels for B and five for A.
    m.call("Font_SetLanguage", 1)
    cpu.mem_write(m.addr["sFontLatinAdvances"], b"\x53" * 128)
    cpu.mem_write(state + 32, struct.pack("<I", 8))
    widths = (
        (b"ABCD", 16, 20, 16),
        (b"A B", 12, 15, 11),
        (b" ", 0, 0, 0),
        (b"A\nB", 3, 5, 3),
        (b"AB\nA", 5, 5, 5),
    )
    for data, default, fixed, spaced in widths:
        cpu.mem_write(SRC, data + bytes(6))
        expect(f"{data!r} width", m.call("Text_MeasureWidth", SRC, 8), default)
        expect(f"{data!r} advance", m.call("Text_MeasureWidthWithAdvance", SRC, 5, 8), fixed)
        expect(f"{data!r} fixed", m.call("Text_MeasureFixedWidth", SRC, 8, 5), fixed)
        expect(f"{data!r} spaces", m.call("Text_MeasureWidthWithSpace", SRC, 8, 3), spaced)
    return 3 * len(cases) + 3 + 4 * len(widths)


def resume(m, sheet):
    """Run the actual single-pass callback and compare every tick, including the idle tick."""
    cpu, state = m.cpu, m.addr["gTextState"]
    name, raw, slot, _, _, _ = sheet
    cpu.mem_write(SHEET, raw)
    cpu.mem_write(m.addr["gFontSheets"] + slot * 8, struct.pack("<I", SHEET))
    cpu.mem_write(SRC, b"An" + bytes(6))
    cpu.mem_write(DST, FILL)
    cpu.mem_write(state, bytes(44))
    m.call("Font_SetLanguage", 6)
    m.call("TextPage_Init", PAGE, WIDTH, 5)
    m.call("TextPage_SetPageColors", PAGE, 12, 5)
    # Resume in English with an initial wait of one tick, then two ticks between glyphs.
    cpu.mem_write(PAGE + 16, struct.pack("<II", 4, 1))
    cpu.mem_write(PAGE + 40, struct.pack("<2B4H", 2, 1, 3, 0, 0xDEAD, 8))
    draw = m.addr["TextPage_DrawSinglePass"] | 1
    cpu.mem_write(PAGE + 68, struct.pack("<3I", SRC, DST + 32, draw))
    expected = bytearray(FILL)
    # Remaining delay, glyphs visible, next byte and result.
    ticks = (
        (0, 0, SRC, 0),
        (2, 1, SRC + 1, 0),
        (1, 1, SRC + 1, 0),
        (0, 1, SRC + 1, 0),
        (2, 2, 0, 0),
        (2, 2, 0, 1),
    )
    for tick, (delay, visible, ptr, idle) in enumerate(ticks):
        label = f"tick {tick}"
        expect(label + " idle", m.call("TextPage_Resume", PAGE), idle)
        expect(label + " next", m.call("TextPage_GetNext", PAGE), ptr)
        pen = struct.unpack("<II", cpu.mem_read(PAGE + 12, 8))
        expect(label + " pen", pen, (3 + 4 * visible if visible else 0, 4))
        fields = struct.unpack("<2B4H", cpu.mem_read(PAGE + 40, 10))
        expect(label + " timing and offset", fields, (2, delay, 3, 4 * visible, 0xDEAD, 8))
        expect(label + " encoding", cpu.mem_read(state + 8, 4), bytes(4))
        expect(label + " language", cpu.mem_read(state + 36, 4), struct.pack("<I", 6))
        if tick in (1, 4):
            index = lcfont.locate(name, b"An"[visible - 1])[0]
            rows = raw[index * 8:(index + 1) * 8]
            pixels(expected, rows, 3 + 4 * (visible - 1), 4, 8, 1, PLAIN, 12)
        check_image(cpu, expected, label)

    # A missing callback still reloads the delay, without consuming the string.
    cpu.mem_write(PAGE + 41, bytes(1))
    cpu.mem_write(PAGE + 68, struct.pack("<3I", SRC, DST + 32, 0))
    before = cpu.mem_read(PAGE, 0x58)
    before[41] = 2
    expect("no callback", m.call("TextPage_Resume", PAGE), 0)
    expect("timer only", cpu.mem_read(PAGE, 0x58), before)
    check_image(cpu, expected, "no callback")
    return len(ticks) + 1


def controls(m):
    """Stop only at the glyph and marker callbacks. Keep the original layout loop."""
    cpu, state = m.cpu, m.addr["gTextState"]
    events = []
    marker = RETURN + 0x100

    def observe(uc, pc, size, name):
        page, code, _, x = (uc.reg_read(reg) for reg in ARGS)
        if pc == marker:
            events.append((None, page, code))  # This callback takes only x and y.
        else:
            expect("glyph page", page, PAGE)
            y = int.from_bytes(uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 4), "little")
            events.append((code, x, y))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for pc in (marker, m.addr["Font_DrawFW4bpp"], m.addr["Font_DrawFW8bpp"], m.addr["Font_DrawLC4bpp"]):
        cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)

    count = 0

    def probe(data, expected, pen, *, language=1, profile=0, size=8, draw="TextPage_Draw", color=15, half=0):
        nonlocal count
        events.clear()
        cpu.mem_write(state, bytes(44))
        cpu.mem_write(m.addr["gSaveProfile"] + 0x54, struct.pack("<I", profile << 20))
        cpu.mem_write(SRC, data + bytes(6))
        m.call("Font_SetLanguage", language)
        m.call("TextPage_Init", PAGE, 4, 6)
        m.call("TextPage_SetAdvances", PAGE, 8, 12)
        cpu.mem_write(PAGE + 0x50, struct.pack("<IB", marker | 1, ord("#")))
        m.call(draw, PAGE, SRC, DST, 2, 3, size)
        label = f"{draw} {data!r}"
        expect(label + " calls", events, expected)
        x, y = struct.unpack("<II", cpu.mem_read(PAGE + 12, 8))
        page_x = int.from_bytes(cpu.mem_read(PAGE + 0x24, 4), "little")
        flags = struct.unpack("<11I", cpu.mem_read(state, 44))
        expect(label + " pen, page and global x", (x, y, page_x, flags[7]), pen)
        expect(label + " language restored", (flags[2], flags[9]), (int(language not in (0, 6)), language))
        expect(label + " color", (cpu.mem_read(PAGE + 0x40, 2), flags[0]), (struct.pack("<H", color), half))
        expect(label + " consumed", m.call("TextPage_GetNext", PAGE), SRC + len(data))
        count += 1

    a, b = (65, 2, 3), (66, 10, 3)
    for draw in ("TextPage_Draw", "TextPage_DrawFW8bpp", "TextPage_DrawSinglePass"):
        markers = [] if draw == "TextPage_DrawSinglePass" else [(None, 2, 3)] * 2
        probe(b"##A", [*markers, a], (10, 3, 10, 10), draw=draw)
    probe(b"AB #C", [a, b, (None, 2, 15), (67, 2, 15)], (10, 15, 26, 18))
    probe(b"A#B", [a, (35, 10, 3), (66, 18, 3)], (26, 3, 26, 26))
    probe(b"A #", [a], (18, 3, 10, 10))
    probe(b"AB  ", [a, b], (2, 15, 34, 18))
    probe(b"A\tB\nC\r\nD", [a, b, (67, 10, 15), (68, 2, 27)], (10, 27, 18, 18))
    probe(b"@MA@FBC@O", [a], (10, 3, 10, 10))
    probe(b"@MA@FBC@O", [(66, 2, 3), (67, 10, 3)], (18, 3, 18, 18), profile=1)
    probe(b"@3@T1AB", [a, b], (18, 3, 18, 18), color=12, half=1)
    probe(b"@J\x82\xa0@K\xb0\xa1@OB", [(0x82A0, 2, 3), (0xB0A1, 10, 3), (66, 18, 3)], (26, 3, 26, 26))
    probe(b"\xb0\xa1\n#\xb0\xa1", [(0xB0A1, 2, 3), (None, 2, 16), (0xB0A1, 2, 16)],
          (10, 16, 10, 10), language=6, size=12)
    return count


def wrapping(m):
    """Observe glyph requests without writing past the tile area in the long-word case."""
    cpu, state = m.cpu, m.addr["gTextState"]
    events = []
    count = 0

    def observe(uc, pc, length, user):
        page, code, dst, x = (uc.reg_read(reg) for reg in ARGS)
        y, size = struct.unpack("<II", uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 8))
        expect("draw arguments", (page, dst), (PAGE, DST))
        events.append((code, x, y, size))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    pc = m.addr["Font_DrawFW4bpp"]
    cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)

    def probe(data, width, glyphs, pen, *, language=1, size=8, height=12,
              margins=(0, 0), single=False, used=None, full=False):
        nonlocal count
        events.clear()
        cpu.mem_write(state, bytes(44))
        cpu.mem_write(SRC, data + bytes(8))
        m.call("Font_SetLanguage", language)
        m.call("TextPage_Init", PAGE, 10, height)
        m.call("TextPage_SetWrapWidth", PAGE, width)
        m.call("TextPage_SetAdvances", PAGE, 8, 12)
        m.call("TextPage_SetMargins", PAGE, *margins)
        cpu.mem_write(PAGE + 0x34, struct.pack("<H", single))
        m.call("TextPage_Draw", PAGE, SRC, DST, 0, 0, size)
        label = f"{data!r} in {width}x{height * 8}, margins {margins}, single={single}"
        expect(label + " glyphs", events, [(*g, size) for g in glyphs])
        x, y = struct.unpack("<II", cpu.mem_read(PAGE + 12, 8))
        line_x = int.from_bytes(cpu.mem_read(PAGE + 0x24, 4), "little")
        maximum = int.from_bytes(cpu.mem_read(state + 28, 4), "little")
        expect(label + " pen and maxima", (x, y, line_x, maximum), pen)
        expect(label + " next", m.call("TextPage_GetNext", PAGE) - SRC, len(data) if used is None else used)
        expect(label + " full", int.from_bytes(cpu.mem_read(PAGE + 0x32, 2), "little"), int(full))
        count += 1

    def row(data, y, start=0):
        return [(code, start + 8 * i, y) for i, code in enumerate(data)]

    a = row(b"A", 0)
    for word in (b"Wi-Fi", b"x.com", b"x.nin", b"B...)"):
        probe(b"A " + word, 40, a + row(word, 12), (40, 12, 40, 40))
    probe(b"A Wi-Fo", 40, a + row(b"Wi-", 0, 16) + row(b"Fo", 12), (16, 12, 40, 40))
    probe(b"A x.org", 40, a + row(b"x.", 0, 16) + row(b"org", 12), (24, 12, 32, 32))
    probe(b"A B(a)", 40, a + row(b"B(a)", 12), (32, 12, 32, 32))
    probe(b"A B(ab)", 40, a + row(b"B", 0, 16) + row(b"(ab)", 12), (32, 12, 32, 32))
    for punct in b"!:;?":
        word = b"B " + bytes([punct])
        probe(b"A " + word, 32, a + row(word, 12), (24, 12, 24, 24))
    # Signed first byte, unsigned lookahead.
    probe(b"A \x85BC", 24, a + row(b"\x85BC", 12), (24, 12, 24, 24))
    probe(b"A B\x85C", 32, a + row(b"B\x85", 0, 16) + row(b"C", 12), (8, 12, 32, 32))
    probe(b"A B@3C@2D", 32, a + row(b"BCD", 12), (24, 12, 24, 24))

    kana, paren, quote, comma = 0x82A0, 0x8169, 0x8175, 0x8141
    first = row([kana], 0)
    for text, tail in (
        ("（あ", [paren, kana]),
        ("「あ", [quote, kana]),
        ("あ@4、", [kana, comma]),
        ("（あ、", [paren, kana, comma]),
        ("あ、、", [kana, comma, comma]),
        ("「あ、、", [quote, kana, comma, comma]),
    ):
        width = 8 * len(tail)
        probe(("あ" + text).encode("shift_jis"), width, first + row(tail, 12), (width, 12, 8, width), language=0)
    probe("あ@x（あ".encode("shift_jis"), 16, row([kana, paren], 0) + row([kana], 12),
          (8, 12, 16, 16), language=0)
    probe("あ（あ、あ".encode("shift_jis"), 32, row([kana, paren, kana, comma], 0) + row([kana], 12),
          (8, 12, 32, 32), language=0)
    probe("あ（".encode("shift_jis"), 24, row([kana, paren], 0), (16, 0, 0, 16), language=0)

    hangul = 0xB0A1
    k = row([hangul], 0)
    for text, width, tail in (
        ("가가", 24, [hangul, hangul]),
        ("가@3가", 24, [hangul, hangul]),
        ("[가]", 32, [0x1005B, hangul, 0x1005D]),
        ("가가가가가", 48, [hangul] * 5),
    ):
        x = len(tail) * 8
        probe(("가 " + text).encode("euc_kr"), width, k + row(tail, 13), (x, 13, 16, x), language=6, size=12)
    probe("가 가1.".encode("euc_kr"), 32, k + [(hangul, 0, 13), (0x10031, 8, 13), (0x1002E, 20, 13)],
          (23, 13, 16, 23), language=6, size=12)
    probe("가 가-가".encode("euc_kr"), 32, k + row([hangul, 0x1002D], 0, 16) + row([hangul], 13),
          (8, 13, 32, 32), language=6, size=12)

    # Check the unread byte as well as the full flag. Single-line stops are separate.
    ab = row(b"AB", 0)
    probe(b"AB CD", 32, ab, (0, 12, 24, 16), single=True, used=3)
    probe(b"AB CD", 32, ab, (0, 12, 24, 16), height=3, margins=(0, 1), used=3, full=True)
    probe(b"AB C", 32, ab + row(b"C", 12), (8, 12, 24, 16), margins=(1, 0))
    probe(b"B    ", 32, row(b"B", 0), (0, 12, 40, 8), single=True, used=4)
    probe(b"A\nB", 32, a, (0, 12, 8, 8), single=True, used=2)
    probe(b"ABCDE", 16, [], (0, 0, 0, 0), height=2, used=0, full=True)
    probe(b"ABCDE", 16, ab, (0, 12, 16, 0), height=3, single=True, used=2)
    # Once the two-line test succeeds the inner loop never checks height again.
    probe(b"ABCDE", 16, ab + row(b"CD", 12) + row(b"E", 24), (8, 24, 16, 8), height=3)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path)
    parser.add_argument("--all-pairs", action="store_true", help="try all byte pairs in Japanese and Korean")
    args = parser.parse_args()
    image = args.rom or args.links[0] / "yugioh2011_eur.nds"
    sheet = next(s for s in read_sheets(pac.nitrofs_files(image.read_bytes())) if s[0] == "lc_latin08.lzbin")
    for root in args.links:
        m = Machine(root, duel=False, hooks=[])
        starts = line_starts(m, args.all_pairs)
        measurements = measure(m)
        ticks = resume(m, sheet)
        layouts = controls(Machine(root, duel=False, hooks=[]))
        wraps = wrapping(Machine(root, duel=False, hooks=[]))
        print(f"{root} OK: {starts} line starts, {measurements} measurements, "
              f"{ticks} resume ticks, {layouts} control strings, {wraps} wrap cases")


if __name__ == "__main__":
    main()
