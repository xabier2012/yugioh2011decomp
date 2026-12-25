"""Check BYYP text drawing passes and compare LCFont pixels with a tiled reference."""

import argparse
import struct
from itertools import product
from pathlib import Path

import lcfont
import lz
import pac
from check_display_cells import ARGS, Machine, expect
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

SRC = 0x02200020
DST = 0x02202000
PAGE = 0x02210000
SHEET = 0x02220000
# Blitter, reader and bits per destination pixel. The middle entry widens each source dot.
PLAIN = ("Font_BlitLC4bpp", "Font_DrawLC4bpp", 4)
WIDE = ("Font_BlitLCWideMask", "Font_DrawLCWideMask", 4)
BYTE = ("Font_BlitLC8bpp", "Font_DrawLC8bpp", 8)
MODES = PLAIN, WIDE, BYTE
WIDTH = 6
FILL = bytes((83 * i + 19) & 255 for i in range(64 * (WIDTH * 5 + 2)))
STYLES = (0, 0, 15, 2), (1, 0, 7, 2), (0, 2, 4, 9), (3, 1, 13, 11), (0, 0, 0, 11)


def pixels(image, rows, x, y, height, stride, mode, color):
    """Paint individual dots in tile order without using the game's mask tables."""
    bits = mode[2]
    # The wider draw uses a third tile even at exactly 16, but clips each
    # expanded source row to 16 dots before applying the destination offset.
    columns = 3 if mode == BYTE or (x % 8) + height >= (16 if mode == WIDE else 17) else 2
    for j in range(height):
        for i in range(8 * stride):
            if not (rows[j * stride + i // 8] & (0x80 >> (i % 8))):
                continue
            for extra in range(3 if mode == WIDE else 1):
                u, v = x + i + extra, y + j
                if i + extra >= 16 or u // 8 >= x // 8 + columns or not color:
                    continue
                # In the 8 bpp path both shifts for the first tile give zero
                # at offsets 5..7. The first visible dot is in the next tile.
                if mode == BYTE and x % 8 > 4 and u // 8 == x // 8:
                    continue
                tile = 1 + (v // 8) * WIDTH + u // 8
                index = tile * 64 + (v % 8) * 8 + u % 8
                offset, shift = divmod(index * bits, 8)
                image[offset] = (image[offset] & ~(((1 << bits) - 1) << shift)) | (color << shift)


def check_image(cpu, image, label):
    result = cpu.mem_read(DST, len(image))
    if result != image:
        i = next(i for i, (v, w) in enumerate(zip(result, image)) if v != w)
        raise SystemExit(f"{label} byte {i:#x}: got {result[i]:#04x}, expected {image[i]:#04x}")


def check_row_accesses(m):
    """Check the memory touched even when every input dot is transparent."""
    cpu = m.cpu
    reads, writes = [], []

    def observe(uc, access, address, size, value, data):
        (reads if access == UC_MEM_READ else writes).append((address, size))

    # Capture both the aligned source reads and destination read/modify/write pairs.
    handle = cpu.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, observe, begin=SRC - 4, end=DST + len(FILL) - 1)
    count = 0
    try:
        cpu.mem_write(DST, FILL)
        cpu.mem_write(SRC - 4, bytes(48))
        for mode, offset, height, stride in product(MODES, range(8), (-1, 0, 8, 10, 12, 16), (1, 2)):
            src = SRC + (offset & 3)
            bits = mode[2]
            if mode == BYTE:
                words = 6 if offset > 4 else 5
            else:
                words = 3 if height + offset >= (16 if mode == WIDE else 17) else 2
            expected_reads, expected_writes = [], []
            for row in range(height):
                base = (src + row * stride) & ~3
                expected_reads.extend([(base, 4), (base + 4, 4)])
                y = 7 + row
                tile = 1 + (y // 8) * WIDTH
                for word in range(words):
                    column, part = divmod(word, bits // 4)
                    address = DST + (tile + column) * 8 * bits + (y % 8) * bits + 4 * part
                    expected_reads.append((address, 4))
                    expected_writes.append((address, 4))
            reads.clear()
            writes.clear()
            m.call(mode[0], src, offset, 7, height, WIDTH, DST + 8 * bits, stride)
            case = f"{mode[0]} x={offset} height={height} stride={stride}"
            expect(case + " reads", reads, expected_reads)
            expect(case + " writes", writes, expected_writes)
            check_image(cpu, FILL, case)
            count += 1
        return count
    finally:
        cpu.hook_del(handle)


def synthetic(m):
    cpu, state = m.cpu, m.addr["gTextState"]
    count = 0
    rows = bytes([0xFF, 0, 0x81, 3]) + bytes((i * 13 + 19) & 255 for i in range(28))
    data = bytes([0xA6]) * 4 + rows + bytes([0xB9]) * 8
    for mode, x0, align, height, style in product(MODES, range(8), range(4), (-1, 0, 8, 10, 12, 16), STYLES):
        x, y = 8 + x0, 7 + align
        stride = 2 if height > 8 else 1
        half, shadow, main, alt = style
        if mode == BYTE:
            main *= 17
            alt *= 17
        color = alt if shadow else (1 if half and mode == PLAIN else main)
        cpu.mem_write(state, struct.pack("<II", half, shadow))
        cpu.mem_write(state + 24, struct.pack("<I", main))
        cpu.mem_write(state + 40, struct.pack("<I", alt))
        src = SRC + align
        cpu.mem_write(src - 4, data)
        cpu.mem_write(DST, FILL)
        m.call(mode[0], src, x, y, height, WIDTH, DST + 8 * mode[2], stride)
        expected = bytearray(FILL)
        pixels(expected, rows, x, y, height, stride, mode, color)
        check_image(cpu, expected, (mode[0], x, y, height, style))
        if cpu.mem_read(src - 4, len(data)) != data:
            raise SystemExit("source row or guard changed")
        count += 1
    return count


def read_sheets(files):
    members = dict(pac.parse_pac(files[lcfont.ARCHIVE]))
    for slot, height in enumerate((8, 10, 12, 16), 5):
        for wide, name, codes in (
            (0, f"lc_latin{height:02}.lzbin", (0x20, 0x41, 0x5F, 0x6E)),
            (1, f"lc{height:02}.lzbin", (0x8140, 0x82A0, 0x889F, 0xE040)),
        ):
            yield name, lz.decompress(members[name]), slot, wide, 0, codes
    for slot, height in ((9, 10), (10, 12)):
        name = f"lc_kor{height}.bin"
        yield name, members[name], slot, 1, 6, (0xA1A4, 0xA3B0, 0xB0A1, 0xC8FE)


def real(m, sheets):
    cpu, state = m.cpu, m.addr["gTextState"]
    page, sheet = PAGE, SHEET
    cpu.mem_write(page, struct.pack("<I", WIDTH))
    count = 0
    for name, raw, slot, wide, language, codes in sheets:
        font = lcfont.layout(name, raw)
        height, stride = font.height, font.row_bytes
        size = height * stride
        cpu.mem_write(state, bytes(44))
        cpu.mem_write(state + 24, struct.pack("<I", 13))
        cpu.mem_write(state + 36, struct.pack("<I", language))
        cpu.mem_write(sheet, raw)
        ptr = m.addr["gFontSheets"] + slot * 8 + wide * 4
        cpu.mem_write(ptr, struct.pack("<I", sheet))
        for code, mode, offset in product(codes, MODES, range(8)):
            x, y = 8 + offset, 7
            index = lcfont.locate(name, code)[0]
            rows = raw[index * size:(index + 1) * size]
            if language == 6 and code == 0xA1A4:
                shift = 3 if height == 10 else 4
                rows = b"".join(((row << shift) & 0xFFFF).to_bytes(2, "big")
                                for row, in struct.iter_unpack(">H", rows))
            cpu.mem_write(DST, FILL)
            m.call(mode[1], page, code, DST + 8 * mode[2], x, y, height)
            expected = bytearray(FILL)
            pixels(expected, rows, x, y, height, stride, mode, 13)
            check_image(cpu, expected, (name, code, mode[1], x))
            count += 1
        cpu.mem_write(ptr, bytes(4))
    return count


def check_shifts(m):
    """FW passes the same buffer twice. LC supplies separate storage."""
    cpu = m.cpu
    rows = bytes((0xE3 + i * 41) & 255 for i in range(32))
    guard = b"\xA5" * 4
    src = guard + rows + guard
    blank = b"\x69" * len(src)
    count = 0
    for height, code, in_place in product((8, 10, 12, 14, 16), (0x41, 0xA1A4, 0x1002E), (False, True)):
        shift = 0
        if code == 0xA1A4:
            shift = {10: 3, 12: 4, 14: 4}.get(height, 0)
        elif code == 0x1002E:
            shift = {10: 4, 12: 5, 14: 3}.get(height, 0)
        dest = SRC if in_place else DST
        cpu.mem_write(SRC - 4, src)
        cpu.mem_write(DST - 4, blank)
        expected = bytearray(src if in_place else blank)
        if shift:
            for i in range(0, 2 * height, 2):
                value = int.from_bytes(rows[i:i + 2], "big") << shift
                expected[i + 4:i + 6] = (value & 0xFFFF).to_bytes(2, "big")
        label = (height, code, in_place)
        result = m.call("Font_ShiftKoreanGlyph", code, height, SRC, dest)
        expect(label, result, dest if shift else SRC)
        expect(label, cpu.mem_read(SRC - 4, len(src)), expected if in_place else src)
        expect(label, cpu.mem_read(DST - 4, len(src)), blank if in_place else expected)
        count += 1
    return count


def check_readers(m):
    """Keep the other sheets resident when removing the expected pointer."""
    cpu, state = m.cpu, m.addr["gTextState"]
    calls = []

    def observe(cpu, pc, size, name):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        stack = struct.unpack("<III", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 12))
        calls.append((name, *args, *stack))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name, _, _ in MODES:
        pc = m.addr[name]
        cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
    cpu.mem_write(PAGE, struct.pack("<I", WIDTH))
    cpu.mem_write(state, bytes(44))
    count = 0
    # Language, single-byte flag, input code, expected side and slot.
    cases = ((0, 0, 0x7F, 0, 127), (1, 1, 0x80, 0, 128),
             (0, 0, 0x82A0, 1, 283), (6, 0, 0x41, 0, 65),
             (6, 0, 0x80, 1, 224), (6, 0, 0xB0A1, 1, 959))
    for mode, height, case in product(MODES, (0, 8, 9, 10, 12, 14, 16, 17), cases):
        language, single, code, side, index = case
        cpu.mem_write(state + 8, struct.pack("<I", single))
        cpu.mem_write(state + 36, struct.pack("<I", language))
        sheet = {8: 5, 10: 6, 12: 7, 16: 8}.get(height)
        if language == 6 and height in (10, 12):
            sheet += 3
        pointers = [SHEET + i * 0x10000 for i in range(24)]
        for present in ((True, False) if sheet is not None else (True,)):
            expected = []
            if sheet is not None:
                entry = 2 * sheet + side
                if present:
                    stride = 2 if side and height != 8 else 1
                    glyph = pointers[entry] + index * height * stride
                    expected.append((mode[0], glyph, 7, 11, height, WIDTH, DST, stride))
                else:
                    pointers[entry] = 0
            cpu.mem_write(m.addr["gFontSheets"], struct.pack("<24I", *pointers))
            calls.clear()
            m.call(mode[1], PAGE, code, DST, 7, 11, height)
            expect((mode[1], height, case, present), calls, expected)
            count += 1
    return count


def single_dots(m):
    """Probe both sides of the 8 bpp boundary without a font table."""
    cpu = m.cpu
    state = m.addr["gTextState"]
    cpu.mem_write(state, bytes(44))
    cpu.mem_write(state + 24, struct.pack("<I", 0x97))
    for x, bit in product(range(8), range(16)):
        cpu.mem_write(SRC, (0x8000 >> bit).to_bytes(2, "big") + bytes(32))
        cpu.mem_write(DST, bytes(len(FILL)))
        m.call(BYTE[0], SRC, x, 0, 16, WIDTH, DST + 64, 2)
        expected = bytearray(len(FILL))
        if x <= 4 or x + bit >= 8:
            tile, lane = divmod(x + bit, 8)
            expected[(1 + tile) * 64 + lane] = 0x97
        check_image(cpu, expected, ("single dot", x, bit))
    return 8 * 16


def pages(m, sheets):
    """Use the linked renderer all the way from a string to a page of tiles."""
    cpu, state = m.cpu, m.addr["gTextState"]
    draws = (
        ("TextPage_DrawSinglePass", PLAIN, (), 0),
        ("TextPage_DrawLCShadowed", PLAIN, ((1, 1, PLAIN),), 1),
        ("TextPage_DrawLCOutlined", PLAIN, [(-1, dy, WIDE) for dy in (-1, 0, 1)], 2),
        ("TextPage_DrawLC8bpp", BYTE, (), 0),
    )
    count = 0
    for name, raw, slot, wide, language, codes in sheets:
        if language == 6:
            continue
        font = lcfont.layout(name, raw)
        height, stride = font.height, font.row_bytes
        size = height * stride
        code = codes[1]
        index = lcfont.locate(name, code)[0]
        rows = raw[index * size:(index + 1) * size]
        ptr = m.addr["gFontSheets"] + slot * 8 + wide * 4
        cpu.mem_write(SHEET, raw)
        cpu.mem_write(ptr, struct.pack("<I", SHEET))
        cpu.mem_write(SRC, code.to_bytes(1 + wide, "big") + bytes(5))
        for (func, mode, passes, margin), x in product(draws, (9, 13)):
            y = 9
            cpu.mem_write(state, bytes(44))
            m.call("TextPage_Init", PAGE, WIDTH, 5)
            m.call("TextPage_SetPageColors", PAGE, 12, 5)
            m.call("Font_SetLanguage", 0 if wide else 1)
            cpu.mem_write(DST, FILL)
            m.call(func, PAGE, SRC, DST + 8 * mode[2], x, y, height)
            expected = bytearray(FILL)
            for dx, dy, which in passes:
                pixels(expected, rows, x + dx, y + dy, height, stride, which, 5)
            pixels(expected, rows, x, y, height, stride, mode, 12)
            check_image(cpu, expected, (name, func, x))
            pen = struct.unpack("<II", cpu.mem_read(PAGE + 12, 8))
            margins = struct.unpack("<3H", cpu.mem_read(PAGE + 58, 6))
            if pen != (x + (height if wide else height // 2), y) or margins != (margin, margin, 1):
                raise SystemExit(f"{name} {func} x={x}: unexpected pen {pen} or margins/advance {margins}")
            count += 1
        cpu.mem_write(ptr, bytes(4))
    return count


def advances(m):
    """Check the priority of page overrides, Korean spacing and fixed Latin widths."""
    cpu, state = m.cpu, m.addr["gTextState"]
    count = 0
    cpu.mem_write(PAGE, bytes(88))
    for override, language, single, fixed, size in product((0, 7), (0, 6), (0, 1), (0, 1), (8, 13, 14, 16)):
        cpu.mem_write(PAGE + 24, struct.pack("<I", override))
        cpu.mem_write(PAGE + 62, struct.pack("<H", fixed))
        cpu.mem_write(state + 8, struct.pack("<I", single))
        cpu.mem_write(state + 36, struct.pack("<I", language))
        width = size // 2 if fixed else 0
        default = 15 if language == 6 and size == 14 else (width if single else size)
        expect((override, language, single, fixed, size), m.call("TextPage_GetGlyphAdvance", PAGE, size),
               override or default)
        count += 1
    return count


def check_passes(m):
    """Intercept the common renderer to see each wrapper's arguments and state."""
    cpu, state = m.cpu, m.addr["gTextState"]
    calls = []

    def observe(cpu, pc, size, data):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        stack = struct.unpack("<III", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 12))
        page = struct.unpack("<3H", cpu.mem_read(PAGE + 58, 6))
        colors = tuple(struct.unpack("<I", cpu.mem_read(state + off, 4))[0] for off in (4, 24, 40))
        calls.append((args, stack, page, colors))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def run(name, passes):
        calls.clear()
        cpu.mem_write(state, bytes(44))
        cpu.mem_write(PAGE, bytes(88))
        cpu.mem_write(PAGE + 64, struct.pack("<HH", 12, 5))
        measure = name == "Measure"
        args = (PAGE, SRC) if measure else (PAGE, SRC, DST)
        m.call("TextPage_" + name, *args, 8, 7, 10)
        expected = []
        for callback, dx, dy, right, bottom, colors in passes:
            args = (PAGE, SRC, 0 if measure else DST, 8 + dx)
            stack = (7 + dy, 10, m.addr["Font_" + callback] | 1)
            expected.append((args, stack, (right, bottom, int("LC" in callback)), colors))
        expect(name, calls, expected)
        return len(calls)

    blank, face, shadow, both = (0, 0, 0), (0, 12, 0), (1, 0, 5), (0, 12, 5)
    pc = m.addr["TextPage_Render"]
    handle = cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)
    try:
        count = 0
        for name, callback, colors in (
            ("Draw", "DrawFW4bpp", blank), ("Measure", "SkipGlyph", blank),
            ("DrawFW8bpp", "DrawFW8bpp", face), ("DrawLinear", "DrawFWLinear", blank),
            ("DrawSinglePass", "DrawLC4bpp", face), ("DrawLC8bpp", "DrawLC8bpp", face),
        ):
            count += run(name, [(callback, 0, 0, 0, 0, colors)])
        count += run("DrawShadowed", [
            ("DrawFWMask", 1, 1, 0, 0, blank), ("DrawFW4bpp", 0, 0, 1, 1, blank),
        ])
        count += run("DrawLCShadowed", [
            ("DrawLC4bpp", 1, 1, 0, 0, shadow), ("DrawLC4bpp", 0, 0, 1, 1, both),
        ])
        count += run("DrawLCOutlined", [
            ("DrawLCWideMask", -1, -1, 1, 2, shadow),
            ("DrawLCWideMask", -1, 0, 1, 1, shadow),
            ("DrawLCWideMask", -1, 1, 2, 1, shadow),
            ("DrawLC4bpp", 0, 0, 2, 2, both),
        ])
        wide = [(-1, dy) for dy in (-1, 0, 1)]
        neighbors = [(1, 1), (-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1)]
        for name, mask, callback, offsets in (
            ("DrawOutlined", "DrawFWWideMask", "DrawFW4bpp", wide),
            ("DrawFWOutlined", "DrawFWWideMask", "DrawFW4bpp", wide),
            ("DrawFW8bppOutlined", "DrawFW8bppWideMask", "DrawFW8bpp", wide),
            ("DrawLinearOutlined", "DrawFWLinearMask", "DrawFWLinear", neighbors),
        ):
            passes = [(mask, x, y, 1 - x, 1 - y, both) for x, y in offsets]
            count += run(name, passes + [(callback, 0, 0, 1, 1, both)])
        return count
    finally:
        cpu.hook_del(handle)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path)
    args = parser.parse_args()
    image = args.rom or args.links[0] / "yugioh2011_eur.nds"
    sheets = list(read_sheets(pac.nitrofs_files(image.read_bytes())))
    for root in args.links:
        # Keep the renderer hook out of the machine that runs the full page.
        passes = check_passes(Machine(root, duel=False, hooks=[]))
        readers = check_readers(Machine(root, duel=False, hooks=[]))
        m = Machine(root, duel=False, hooks=[])
        accesses = check_row_accesses(m)
        shifts = check_shifts(m)
        probes = synthetic(m)
        draws = real(m, sheets)
        dots = single_dots(m)
        rendered = pages(m, sheets)
        widths = advances(m)
        print(f"{root} OK: {probes} controlled draws, {draws} draws from {len(sheets)} LCFont sheets, "
              f"{dots} single dots, {rendered} pages, {widths} advances, {passes} drawing passes, "
              f"{shifts} glyph shifts, {readers} reader calls, {accesses} row access checks")


if __name__ == "__main__":
    main()
