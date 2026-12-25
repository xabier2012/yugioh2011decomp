#!/usr/bin/env python3
"""Check the linked ARM9 font readers and ITCM glyph drawing routines."""

import argparse
import struct
from pathlib import Path

import fw_font
import pac
from check_display_cells import Machine
from check_shift import check

BASE = 0x02200000


def check_glyph_draws(machine):
    """Call the seven ITCM glyph routines with a four-bit ramp and a blank background."""
    src, dest = BASE, BASE + 0x1000
    cpu = machine.cpu
    columns = 8
    buf_size = columns * 8 * 32
    draws = 0
    for name, linear, bank, threshold, span in (
        ("func_01ff8000", False, None, False, 1),
        ("func_01ff8244", False, None, True, 1),
        ("func_01ff8520", False, None, True, 3),
        ("func_01ff884c", False, 7, False, 1),
        ("func_01ff8dac", False, 7, True, 3),
        ("func_01ff93bc", True, None, False, 1),
        ("func_01ff95ec", True, None, True, 1),
    ):
        for size in (8, 10, 12, 14):
            ramp = bytes((x + 3 * y) % 16 for y in range(size) for x in range(size))
            cpu.mem_write(src, fw_font.pack(ramp) + bytes(8))
            for x in range(8):
                y = 7
                expected = bytearray(buf_size * 2)
                for i, nibble in enumerate(ramp):
                    value = int(nibble >= 4) if threshold else nibble
                    if not value:
                        continue
                    py = y + i // size
                    for dx in range(span):
                        px = x + i % size + dx
                        if linear:
                            index = py * columns * 8 + px
                        else:
                            index = (py // 8 * columns + px // 8) * 64 + py % 8 * 8 + px % 8
                        expected[index] = value if bank is None else bank * 16 + value
                image = fw_font.pack(expected) if bank is None else bytes(expected[:buf_size])
                cpu.mem_write(dest - 4, b"ZZZZ" + bytes(buf_size) + b"ZZZZ")
                args = (columns, dest, size // 2)
                if bank is not None:
                    args = (bank, *args)
                machine.call(name, src, x, y, size, *args, limit=20000)
                actual = cpu.mem_read(dest - 4, buf_size + 8)
                check(f"{name} size {size} x={x}", actual == b"ZZZZ" + image + b"ZZZZ", True)
                draws += 1
    return draws


def check_glyph_copy(machine, raw, font, codes):
    """Distinguish a fixed-size copy from a copy of the visible glyph alone."""
    cpu = machine.cpu
    buffer = machine.addr["sFontFWGlyph"]
    state = machine.addr["gTextState"]
    check("initial FW mode", bytes(cpu.mem_read(state, 4)), bytes(4))
    # Supply a known tail for reads beyond the final glyph in a sheet.
    padded = raw + bytes(range(128))
    cpu.mem_write(BASE + len(raw), padded[len(raw):])
    saved = bytes(cpu.mem_read(buffer - 4, 136))
    copies = 0
    try:
        for slot in (0, font.count // 2, font.count - 1):
            start = font.offset(slot)
            source = padded[start:start + 128]
            for mode in (0, 1, 2):
                cpu.mem_write(state, struct.pack("<I", mode))
                cpu.mem_write(buffer, b"\xA5" * 128)
                result = machine.call("Font_CopyFWGlyph", codes[slot], font.size)
                label = f"FW {font.size} Latin={font.latin} slot {slot} mode {mode}"
                check(label + " copy address", result, buffer)
                expected = bytes((value >> 1) & 0x77 for value in source) if mode else source
                check(label + " copy and guards", cpu.mem_read(buffer - 4, 136) == saved[:4] + expected + saved[-4:], True)
                check(label + " source unchanged", cpu.mem_read(BASE + start, 128) == source, True)
                copies += 1
    finally:
        cpu.mem_write(state, bytes(4))
        cpu.mem_write(buffer - 4, saved)
    return copies


def verify(root, members):
    machine = Machine(root, duel=False, hooks=[])
    addresses = machine.addr
    cpu = machine.cpu
    cpu.mem_map(0x01FF8000, 0x8000)
    cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())

    def word(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    state = addresses["gTextState"]
    word(state + 0x24, 0)
    pointers = widths = copies = 0
    for name in fw_font.FONTS:
        raw = members[name]
        font = fw_font.layout(name, raw)
        cpu.mem_write(BASE, raw)
        word(state + 8, int(font.latin))
        table = addresses["gFontSheets"] + (0 if font.latin else 4)
        word(table + (font.size // 2 - 4) * 8, BASE)
        if font.latin:
            word(state + 0x20, font.size)
            cpu.mem_write(addresses["data_020b266c"], raw[:font.prefix])
            advances = fw_font.unpack(raw[:font.prefix])
        codes = range(256) if font.latin else list(fw_font.WIDE_CODES)[:font.count]
        check(name, len(codes), font.count)
        copies += check_glyph_copy(machine, raw, font, codes)
        for slot, code in enumerate(codes):
            label = f"{name} {code:#x}"
            check(label, fw_font.locate(font, code)[0], slot)
            pointer = machine.call("Font_GetFWGlyph", code, font.size, limit=500)
            check(label, pointer, BASE + font.offset(slot))
            pointers += 1
            if font.latin:
                check(label, machine.call("func_02002328", code, font.size, limit=500), advances[slot])
                widths += 1
    draws = check_glyph_draws(machine)
    print(f"{root} OK: {pointers} FW glyph pointers, {widths} Latin advances, {draws} ITCM glyph draws, "
          f"{copies} FW copies")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="link directory, e.g. build/eur")
    parser.add_argument("--rom", type=Path, help="read font.pac from this ROM")
    args = parser.parse_args()
    rom = args.rom or args.root / "yugioh2011_eur.nds"
    archive = pac.nitrofs_files(rom.read_bytes())[fw_font.ARCHIVE]
    verify(args.root, dict(pac.parse_pac(archive)))


if __name__ == "__main__":
    main()
