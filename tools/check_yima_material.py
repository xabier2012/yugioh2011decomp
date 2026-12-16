#!/usr/bin/env python3
"""Replay BYYP material tracks and check the three graphics register writes.

python tools/check_yima_material.py build/eur
python tools/check_yima_material.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import struct
from pathlib import Path

import yima_material as material
from check_animation import FILE, MODEL, STACK, replay, setup
from check_shift import check
from unicorn.arm_const import (
    UC_ARM_REG_PC, UC_ARM_REG_R7, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_SP,
)

DIF_AMB = 0x040004C0
SPE_EMI = 0x040004C4
POLYGON_ATTR = 0x040004A4


def run(root: Path, data: bytes) -> tuple[int, int]:
    tracks = material.decode(data)
    count = len(tracks)
    allocations = [8, count * 4, *([16, 52, *([8] * 13)] * count), 56 * count]
    cpu, addresses, call, sizes = setup(root, data, allocations)
    cpu.mem_map(0x04000000, 0x1000)

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address, *values):
        cpu.mem_write(address, struct.pack(f"<{len(values)}I", *values))

    animation = call("func_01ffaf54", FILE)
    check("material track count", word(animation), count)
    states = call("func_01ffb418", count)
    check("remaining allocations", len(list(sizes)), 0)
    store(MODEL + 0x90, animation, states)
    pool = word(addresses["func_01ffd780"] + 0xE54)
    store(pool + 0x18, MODEL, 1)
    # Keep zero-alpha draws, without global color overrides or alpha scaling.
    store(MODEL + 0x60, 1 << 5)
    for index, track in enumerate(tracks):
        entry = word(word(animation + 4) + index * 4)
        src = material.HEADER.size + index * material.ENTRY.size
        check("material active", word(entry), int(bool(track.frames)))
        if not track.frames:
            continue
        if cpu.mem_read(entry, 12) != data[src:src + 12]:
            raise SystemExit(f"track {index}: material header mismatch")
        block = word(FILE + src + 12)
        for channel, values in enumerate(track.channels):
            ptr = word(word(entry + 12) + channel * 4)
            check("sample count and stride", word(ptr), len(values) | (1 << 16))
            offset = word(FILE + block + channel * material.CHANNEL.size + 4)
            check("material samples", word(ptr + 4), FILE + offset)

    for op in (0, 1):
        check("material control", call("func_01ffeee8", MODEL, op, 0, 1), 1)
    draw = addresses["func_01ffc69c"]
    samples = 0
    for frame in range(max(t.frames for t in tracks) + 1):
        for index, track in enumerate(tracks):
            if not track.frames or frame > track.frames:
                continue
            label = f"track {index} frame {frame}"
            ticks = struct.unpack("<13I", cpu.mem_read(states + 56 * index + 4, 52))
            for i, values in enumerate(track.channels):
                check(f"{label} {material.CHANNELS[i]} time", (ticks[i] >> 10) & 1023,
                      frame % len(values))
            # Enter at material selection and stop just after POLYGON_ATTR.
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            cpu.reg_write(UC_ARM_REG_R7, MODEL + 0x500)
            cpu.reg_write(UC_ARM_REG_R9, index)
            cpu.reg_write(UC_ARM_REG_R10, MODEL)
            cpu.mem_write(STACK, bytes(0xC8))
            store(DIF_AMB, 0xFFFFFFFF, 0xFFFFFFFF)
            store(POLYGON_ATTR, 0xFFFFFFFF)
            cpu.emu_start(draw + 0x1E0, draw + 0x7A4, count=5000)
            check(label + " draw", cpu.reg_read(UC_ARM_REG_PC), draw + 0x7A4)
            values = [v[frame % len(v)] for v in track.channels]
            colors = [r | (g << 5) | (b << 10) for r, g, b in
                      zip(values[0:12:3], values[1:12:3], values[2:12:3])]
            check(label + " DIF_AMB", word(DIF_AMB), colors[0] | 0x8000 | (colors[1] << 16))
            check(label + " SPE_EMI", word(SPE_EMI), colors[2] | (colors[3] << 16))
            check(label + " POLYGON_ATTR", word(POLYGON_ATTR), values[12] << 16)
            samples += len(values)
        call("func_01ffd780")
    return sum(len(v) for t in tracks for v in t.channels), samples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--rom", type=Path, help="override the ROM supplying the animations")
    args = parser.parse_args()
    replay(args.root, args.rom, material.SUFFIX, 90, "material animations", run)
