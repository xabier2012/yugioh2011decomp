#!/usr/bin/env python3
"""Compare packed joint rotations in a BYYP ROM with its matching ARM9 reader."""

import argparse
import struct
from collections import Counter
from pathlib import Path

import jnt0
import nsb
import pac
from unicorn import UC_ARCH_ARM, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

ENTRY = 0x0204CC2C
PAYLOAD = 0x02160000
OUTPUT = 0x02300000
RETURN = 0x02381000


def compare(cpu: Uc, name: str, data: bytes, counts: Counter) -> None:
    if len(data) > OUTPUT - PAYLOAD:
        raise ValueError(f"{name} exceeds test memory")
    items = jnt0.tracks(data)
    pivot, matrix = struct.unpack_from("<II", data, 12)
    cpu.mem_write(PAYLOAD, data)
    for bank, index, pos in jnt0.rotation_slots(data, items):
        ref = index | (0x8000 if bank == "pivot" else 0)
        cpu.reg_write_batch(
            (
                (UC_ARM_REG_R0, OUTPUT),
                (UC_ARM_REG_R1, PAYLOAD + pivot),
                (UC_ARM_REG_R2, PAYLOAD + matrix),
                (UC_ARM_REG_R3, ref),
                (UC_ARM_REG_LR, RETURN),
            )
        )
        # The matrix branch must leave the last three components untouched.
        cpu.mem_write(OUTPUT, b"\xa5" * 36)
        cpu.emu_start(ENTRY, RETURN, count=100)
        if cpu.reg_read(UC_ARM_REG_PC) != RETURN:
            raise SystemExit(f"{name} {bank}/{index} did not return")
        _, values = jnt0.decode_rotation(data, bank, pos)
        expected = struct.pack(f"<{len(values)}i", *values).ljust(36, b"\xa5")
        if (
            cpu.reg_read(UC_ARM_REG_R0) != int(bank == "matrix")
            or cpu.mem_read(OUTPUT, 36) != expected
        ):
            raise SystemExit(f"{name} {bank}/{index} differs from ARM9")
        counts[bank] += 1


def run(rom: Path, arm9: Path) -> None:
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, arm9.read_bytes())
    cpu.reg_write(UC_ARM_REG_SP, 0x02380000)
    counts = Counter()
    files = 0
    for archive, blob in pac.nitrofs_files(rom.read_bytes()).items():
        if not archive.endswith(".pac"):
            continue
        for name, member in pac.parse_pac(blob):
            if name.endswith(".lznsbca"):
                compare(cpu, f"{archive}/{name}", nsb.parse(member).payload, counts)
                files += 1
    if not counts:
        raise SystemExit("no joint rotations found")
    print(
        f"{rom} OK: {files} animations, {counts['matrix']} matrices, {counts['pivot']} pivots"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path, help="BYYP ROM containing the animations")
    parser.add_argument(
        "--arm9",
        type=Path,
        default=Path("build/eur/build/arm9.bin"),
        help="uncompressed ARM9 from the matching, unshifted BYYP build",
    )
    args = parser.parse_args()
    run(args.rom, args.arm9)
