#!/usr/bin/env python3
"""Check BYYP texture pattern loading, playback and graphics register selection.

python tools/check_yima_pattern.py build/eur
python tools/check_yima_pattern.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import struct
from bisect import bisect_right
from pathlib import Path

import yima_pattern as pattern
from check_animation import FILE, MODEL, STACK, replay, setup
from check_shift import check
from unicorn.arm_const import (
    UC_ARM_REG_PC, UC_ARM_REG_R1, UC_ARM_REG_R6, UC_ARM_REG_R7,
    UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_SP,
)


def run(root: Path, data: bytes) -> tuple[int, int]:
    tracks = pattern.decode(data)
    count = len(tracks)
    cpu, addresses, call, sizes = setup(root, data, [8, count * 4, *([20] * count), 8 * count])
    cpu.mem_map(0x04000000, 0x1000)

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address, *values):
        cpu.mem_write(address, struct.pack(f"<{len(values)}I", *values))

    animation = call("func_01ffb164", FILE)
    check("pattern track count", word(animation), count)
    states = call("func_01ffb490", count)
    check("remaining allocations", len(list(sizes)), 0)
    store(MODEL + 0x98, animation, 1, states)
    pool = word(addresses["func_01ffd780"] + 0xE54)
    store(pool + 0x18, MODEL, 1)

    # Synthetic resources with distinct VRAM offsets for every possible index.
    textures, palettes = MODEL + 0x1000, MODEL + 0x3000
    store(MODEL + 0x18, textures, palettes)
    for i in range(256):
        store(textures + i * 32 + 24, (0x100 + i) << 3)
        store(palettes + i * 12 + 8, (0x200 + i) << 4)
    for index, track in enumerate(tracks):
        entry = word(word(animation + 4) + index * 4)
        src = pattern.HEADER.size + index * pattern.ENTRY.size
        check("pattern active", word(entry), int(bool(track.keys)))
        if not track.keys:
            continue
        check("pattern key count and length", word(entry + 4), len(track.keys) | (track.frames << 16))
        for offset in (8, 12, 16):
            check("pattern array", word(entry + offset), FILE + word(FILE + src + offset))

    starts = [[k[0] for k in track.keys] for track in tracks]
    # Seek backwards across all boundaries before testing normal forward playback.
    for frame in sorted({tick for times in starts for tick in times}, reverse=True):
        check("pattern seek", call("func_01fff0c0", MODEL, 6, frame, 1), 1)
        for index, times in enumerate(starts):
            if times and frame < tracks[index].frames:
                state = word(states + index * 8 + 4)
                check(f"track {index} seek to {frame}", state & 0x3FF, bisect_right(times, frame) - 1)
                check("seek time", (state >> 20) & 0x3FF, frame)
    for op in (0, 1):
        check("pattern control", call("func_01fff0c0", MODEL, op, 0, 1), 1)
    draw = addresses["func_01ffc69c"]
    samples = 0
    for frame in range(max(t.frames for t in tracks) + 1):
        for index, track in enumerate(tracks):
            if not track.keys or frame > track.frames:
                continue
            label = f"track {index} frame {frame}"
            tick = frame % track.frames
            key = bisect_right(starts[index], tick) - 1
            _, texture, palette = track.keys[key]
            state = word(states + index * 8 + 4)
            check(label + " key", state & 0x3FF, key)
            check(label + " time", (state >> 20) & 0x3FF, tick)

            # Use local model tables and a controlled material. Stop before the epilogue.
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            cpu.reg_write(UC_ARM_REG_R1, textures)
            cpu.reg_write(UC_ARM_REG_R6, 0)
            cpu.reg_write(UC_ARM_REG_R7, MODEL + 0x500)
            cpu.reg_write(UC_ARM_REG_R9, index)
            cpu.reg_write(UC_ARM_REG_R10, MODEL)
            store(STACK + 0x10, 0)
            store(0x040004A8, 0, 0)
            cpu.emu_start(draw + 0xC00, draw + 0xCEC, count=1000)
            check(label + " draw", cpu.reg_read(UC_ARM_REG_PC), draw + 0xCEC)
            check(label + " texture", word(0x040004A8) & 0xFFFF, 0x100 + texture)
            check(label + " palette", word(0x040004AC), 0x200 + palette)
            samples += 1
        call("func_01ffd780")
    return sum(len(t.keys) for t in tracks), samples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--rom", type=Path, help="override the ROM supplying the animations")
    args = parser.parse_args()
    replay(args.root, args.rom, pattern.SUFFIX, 25, "texture patterns", run)
