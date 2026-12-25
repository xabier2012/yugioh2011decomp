#!/usr/bin/env python3
"""Compare Korean LCFont slots and rows with the linked ARM9 text reader."""

import argparse
import struct
from pathlib import Path

import lcfont
import pac
from check_display_cells import STACK, Machine, expect
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

SHEET = 0x02200000


def korean_codes():
    # Enumerate assigned codes independently of the editor's slot table.
    for lead in (0x81, 0x82, 0x83, 0x84, 0x87):
        for trail in range(0x40, 0xFD):
            try:
                bytes((lead, trail)).decode("cp932")
            except UnicodeDecodeError:
                continue
            yield lead * 256 + trail
    for lead in (*range(0xA1, 0xA6), *range(0xB0, 0xC9)):
        for trail in range(0xA1, 0xFF):
            yield lead * 256 + trail


def check_metrics(machine):
    """Compare the low 16 bits of each code and both width calls in the text renderer."""
    cpu = machine.cpu
    language = machine.addr["gTextState"] + 0x24
    text = machine.addr["TextPage_Render"]
    # Pairs of left shift and advance for 10, 12 and 14 pixels.
    metrics = {
        0x22: ((3, 5), (4, 5), (4, 7)),
        0x2C: ((3, 4), (4, 4), (3, 4)),
        0x2E: ((4, 3), (5, 3), (3, 4)),
        0xA1A4: ((3, 5), (4, 5), (4, 7)),
    }
    sizes = (10, 12, 14)
    cases = 0
    for height in (0, 8, 10, 11, 12, 14, 16):
        for code in (*range(128), 0xA1A3, 0xA1A4, 0xA1A5, 0xB0A1):
            shift = width = 0
            if code in metrics and height in sizes:
                shift, width = metrics[code][sizes.index(height)]
            elif 0x30 <= code <= 0x39 or code == 0x7E:
                width = height
            for value in (code, code | 0xCAFE0000):
                label = f"Korean {value:#x} at height {height}"
                check(label + " bitmap shift", machine.call("Font_GetKoreanShift", value, height), shift)
                check(label + " advance", machine.call("Font_GetKoreanAdvance", value, height), width)
                cases += 1

    # Start at the lookahead reset (0x020068F6), stopping after the current width at 0x02006A4A.
    # R6 supplies a distinct default to catch a fallback even for full-width digits.
    runs = 0
    for lang in (6, 1):
        cpu.mem_write(language, struct.pack("<I", lang))
        for height in sizes:
            for token in metrics:
                first = token.to_bytes(1 if token < 128 else 2, "big")
                width = metrics[token][sizes.index(height)][1]
                for data, widths in ((first + b"9A~", (width, height, 9, height)),
                                     (b"A9~" + first, (9, height, height, width))):
                    cpu.mem_write(SHEET, data + b"\0")
                    cpu.mem_write(STACK, b"\xA5" * 0xA0)
                    cpu.mem_write(STACK + 0x9C, struct.pack("<I", height))
                    cpu.reg_write(UC_ARM_REG_R6, 9)
                    cpu.reg_write(UC_ARM_REG_R7, SHEET)
                    cpu.reg_write(UC_ARM_REG_SP, STACK)
                    cpu.emu_start((text + 0x682) | 1, text + 0x7D6, count=1000)
                    check("advance stop", cpu.reg_read(UC_ARM_REG_PC), text + 0x7D6)
                    check("advance stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
                    label = f"language {lang} height {height} text {data!r}"
                    expect(label + " lookahead", struct.unpack("<4I", cpu.mem_read(STACK + 0x74, 16)),
                           widths if lang == 6 else (height,) * 4)
                    check(label + " remaining width", int.from_bytes(cpu.mem_read(STACK + 0x40, 4), "little"),
                          sum(widths[1:]) if lang == 6 else 0)
                    check(label + " current width", int.from_bytes(cpu.mem_read(STACK + 0x1C, 4), "little"),
                          widths[0] if lang == 6 else 9)
                    runs += 1
    return cases, runs


def verify(root: Path, image: Path) -> None:
    archive = pac.nitrofs_files(image.read_bytes())[lcfont.ARCHIVE]
    members = dict(pac.parse_pac(archive))
    machine = Machine(root, duel=False, hooks=[])
    cpu, addresses = machine.cpu, machine.addr

    def word(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    state = addresses["gTextState"]
    word(state + 8, 0)
    word(state + 0x24, 6)
    lookup = addresses["Font_DrawLC4bpp"]
    adjust = addresses["Font_ShiftKoreanGlyph"]
    draw = addresses["Font_BlitLC4bpp"]
    sources = []

    def capture(uc, pc, size, data):
        sources.append(uc.reg_read(UC_ARM_REG_R2))

    cpu.hook_add(UC_HOOK_CODE, capture, begin=adjust, end=adjust)
    checked = fallbacks = 0
    for height, entry in ((10, 9), (12, 10)):
        name = f"lc_kor{height}.bin"
        raw = members[name]
        font = lcfont.layout(name, raw)
        stride = font.row_bytes * height
        cpu.mem_write(SHEET, raw)
        word(addresses["gFontSheets"] + entry * 8 + 4, SHEET)
        word(STACK + 4, height)
        for alternate in (False, True):
            word(state + 0x0C, int(alternate))
            for code in korean_codes():
                label = f"{name} {code:#06x} alternate={alternate}"
                try:
                    slot, _, _ = lcfont.locate(name, code, alternate=alternate)
                except ValueError:
                    # Unmapped symbols take the common fallback at 0x0200487A.
                    slot = 360
                    fallbacks += 1
                else:
                    checked += 1
                sources.clear()
                cpu.reg_write(UC_ARM_REG_R0, STACK + 0x100)
                cpu.reg_write(UC_ARM_REG_R1, code)
                cpu.reg_write(UC_ARM_REG_SP, STACK)
                cpu.reg_write(UC_ARM_REG_LR, 0x023F8001)
                cpu.emu_start(lookup | 1, draw, count=1000)
                check(label, cpu.reg_read(UC_ARM_REG_PC), draw)
                check(label, len(sources), 1)
                offset = slot * stride
                check(label, sources[0], SHEET + offset)
                rows = raw[offset:offset + stride]
                # 0x02002F80 shifts the middle dot left before drawing.
                if code == 0xA1A4:
                    shift = 3 if height == 10 else 4
                    rows = b"".join(
                        ((row << shift) & 0xFFFF).to_bytes(2, "big")
                        for row, in struct.iter_unpack(">H", rows)
                    )
                if cpu.mem_read(cpu.reg_read(UC_ARM_REG_R0), stride) != rows:
                    raise SystemExit(f"{label}: wrong glyph rows at draw entry")
    check("Korean LCFont lookups", checked, 12268)
    check("Korean LCFont fallbacks", fallbacks, 1440)
    metrics, runs = check_metrics(machine)
    print(f"{root} OK: {checked} Korean LCFont lookups, {fallbacks} fallbacks, "
          f"{metrics} metric pairs, {runs} width scans")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="link directory, e.g. build/eur")
    parser.add_argument("--rom", type=Path, help="read LCFont.pac from this ROM")
    args = parser.parse_args()
    verify(args.root, args.rom or args.root / "yugioh2011_eur.nds")


if __name__ == "__main__":
    main()
