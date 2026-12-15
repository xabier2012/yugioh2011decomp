#!/usr/bin/env python3
"""Check FW glyph pointers and cached advances with the linked ARM9 readers."""

import argparse
import re
import struct
from pathlib import Path

import fw_font
import pac
from check_shift import check
from unicorn import UC_ARCH_ARM, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

BASE = 0x02200000
RETURN = 0x023F8000


def verify(root, members):
    symbols = (root / "arm9.o.xMAP").read_text()
    addresses = {
        name: int(addr, 16)
        for addr, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss)\s+(\w+)\s", symbols, re.M
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())

    def word(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def call(name, code, size):
        cpu.reg_write(UC_ARM_REG_R0, code)
        cpu.reg_write(UC_ARM_REG_R1, size)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name] | 1, RETURN, count=500)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    state = addresses["gTextState"]
    word(state + 0x24, 0)
    pointers = widths = 0
    for name in fw_font.FONTS:
        raw = members[name]
        font = fw_font.layout(name, raw)
        cpu.mem_write(BASE, raw)
        word(state + 8, int(font.latin))
        table = addresses["data_020b258c" if font.latin else "data_020b2590"]
        word(table + (font.size // 2 - 4) * 8, BASE)
        if font.latin:
            word(state + 0x20, font.size)
            cpu.mem_write(addresses["data_020b266c"], raw[:font.prefix])
            advances = fw_font.unpack(raw[:font.prefix])
        codes = range(256) if font.latin else list(fw_font.WIDE_CODES)[:font.count]
        check(name, len(codes), font.count)
        for slot, code in enumerate(codes):
            label = f"{name} {code:#x}"
            check(label, fw_font.locate(font, code)[0], slot)
            pointer = call("func_02002478", code, font.size)
            check(label, pointer, BASE + font.offset(slot))
            pointers += 1
            if font.latin:
                check(label, call("func_02002328", code, font.size), advances[slot])
                widths += 1
    print(f"{root} OK: {pointers} FW glyph pointers, {widths} Latin advances")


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
