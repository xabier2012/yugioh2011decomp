#!/usr/bin/env python3
"""Exercise the linked overlay 31 minimap lookup and marker projection."""

import argparse
import re
import struct
from pathlib import Path

import pac
import rader_map
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)

TABLE = 0x02200000
NAME = TABLE + 0x1000
POSITION = NAME + 0x100
RETURN = 0x023F8000


def project(center, coordinate, origin, divisor):
    delta = coordinate - (origin << 12)
    quotient = abs(delta) // divisor
    return (center << 12) + 96 * (-quotient if delta < 0 else quotient)


def verify(root, rom=None):
    # A PAC override may come from the base ROM even when code has moved.
    linked = (root / "yugioh2011_eur.nds").read_bytes()
    start = overlays(linked)["ov031"][1]
    files = pac.nitrofs_files(linked if rom is None else rom)
    raw = dict(pac.parse_pac(files[rader_map.ARCHIVE]))[rader_map.MEMBER]
    rows = rader_map.decode(raw)
    graphics = dict(pac.parse_pac(files["Data_arc_pac/RPG2D_RA.pac"]))
    symbols = (root / "arm9.o.xMAP").read_text()
    addresses = {
        name: int(addr, 16)
        for addr, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss|data)\s+(\w+)\s", symbols, re.MULTILINE
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(start, (root / "build/arm9_ov031.bin").read_bytes())
    cpu.mem_write(TABLE, raw)
    state = addresses["data_ov031_021bca08"]
    marker = addresses["data_ov031_02186878"]
    cpu.mem_write(addresses["data_ov031_021bcb24"] + 0x14, struct.pack("<I", POSITION))
    world_x, world_z = 0x12345, -0x11345
    cpu.mem_write(POSITION + 0x24, struct.pack("<iii", world_x, 0, world_z))

    def run(start, stop):
        cpu.emu_start(start, stop, count=20000)
        check("stop address", cpu.reg_read(UC_ARM_REG_PC), stop)

    def verify_key(key, divisor, x, z):
        cpu.mem_write(NAME, key.encode("ascii") + b"ader\0")
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_R10, NAME)
        cpu.reg_write(UC_ARM_REG_R4, 1)
        # Enter just after sprite setup. Supply the PAC member at File_Load.
        run(addresses["func_ov031_02169ec4"] + 0x54, addresses["File_Load"])
        expected_path = b"/bin/rader_map.bin\0"
        path = bytes(cpu.mem_read(cpu.reg_read(UC_ARM_REG_R0), len(expected_path)))
        if path != expected_path:
            raise ValueError(f"unexpected path {path!r}")
        cpu.reg_write(UC_ARM_REG_R0, TABLE)
        run(cpu.reg_read(UC_ARM_REG_LR), addresses["File_Free"])
        check("released table", cpu.reg_read(UC_ARM_REG_R0), TABLE)
        for i, expected in enumerate((divisor, divisor, x << 12, z << 12)):
            value, = struct.unpack("<i", cpu.mem_read(state + 0x9C + 4 * i, 4))
            check(f"{key} field {i}", value, expected)

        # A null sprite handle returns after writing both coordinates.
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        run(addresses["func_ov031_0216a2f8"], RETURN)
        u, v = struct.unpack("<ii", cpu.mem_read(marker + 0x74, 8))
        check(f"{key} horizontal", u, project(200, world_x, x, divisor))
        check(f"{key} vertical", v, project(56, world_z, z, divisor))
        return u, v

    for key, divisor, x, z in rows:
        if key + "ader.lzncgr" not in graphics:
            raise ValueError(f"missing RPG2D_RA graphics for {key}")
        position = verify_key(key, divisor, x, z)
        if key == "bad01_r":
            print(f"{key} marker (Q12): {position}")
    verify_key("???00_r", 100, 0, 0)
    print(f"{root} OK: {len(rows)} minimap lookups and projections plus fallback")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="link directory, e.g. build/eur")
    parser.add_argument("--rom", type=Path, help="read PACs from this ROM")
    args = parser.parse_args()
    verify(args.root, args.rom.read_bytes() if args.rom else None)


if __name__ == "__main__":
    main()
