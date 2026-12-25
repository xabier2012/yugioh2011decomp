#!/usr/bin/env python3
"""Compare Korean LCFont slots and rows with the linked ARM9 text reader."""

import argparse
import re
import struct
from pathlib import Path

import lcfont
import pac
from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

SHEET = 0x02200000
STACK = 0x023F0000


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


def verify(root: Path, image: Path) -> None:
    archive = pac.nitrofs_files(image.read_bytes())[lcfont.ARCHIVE]
    members = dict(pac.parse_pac(archive))
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss)\s+(\w+)\s", symbols, re.MULTILINE
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())

    def word(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    state = addresses["gTextState"]
    word(state + 8, 0)
    word(state + 0x24, 6)
    lookup = addresses["func_02003fc0"]
    adjust = addresses["func_02003f70"]
    draw = addresses["func_02003568"]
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
    print(f"{root} OK: {checked} Korean LCFont lookups, {fallbacks} fallbacks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="link directory, e.g. build/eur")
    parser.add_argument("--rom", type=Path, help="read LCFont.pac from this ROM")
    args = parser.parse_args()
    verify(args.root, args.rom or args.root / "yugioh2011_eur.nds")


if __name__ == "__main__":
    main()
