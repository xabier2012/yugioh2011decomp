#!/usr/bin/env python3
"""Replay BYYP texture animation loading, playback and sampling with Unicorn.

python tools/check_yita.py build/eur
python tools/check_yita.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import struct
from pathlib import Path

import lz
import narc
import pac
import yita
from check_animation import FILE, MODEL, STACK, setup
from check_shift import check
from unicorn.arm_const import (
    UC_ARM_REG_PC, UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_SP,
)


def run(root: Path, data: bytes) -> tuple[int, int]:
    tracks = yita.decode(data)
    count = len(tracks)
    allocations = [8, count * 4, *([12, 20, 16, 16, 16, 16, 16] * count), 24 * count]
    cpu, addresses, call, sizes = setup(root, data, allocations)

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    animation = call("func_01ffad58", FILE)
    check("texture track count", word(animation), count)
    states = call("func_01ffb454", count)
    check("remaining allocations", len(list(sizes)), 0)
    cpu.mem_write(MODEL + 0x88, struct.pack("<II", animation, states))
    # One synthetic model in the pool referenced by the linked update routine.
    pool = word(addresses["func_01ffd780"] + 0xE54)
    cpu.mem_write(pool + 0x18, struct.pack("<II", MODEL, 1))
    for op in (0, 1):
        check("animation control", call("func_01ffed94", MODEL, op, 0, 1), 1)

    for track in tracks:
        entry = word(word(animation + 4) + track.index * 4)
        src = yita.HEADER.size + track.index * yita.ENTRY.size
        if cpu.mem_read(entry, 8) != data[src:src + 8]:
            raise SystemExit(f"track {track.index}: texture header mismatch")
        base = yita.ENTRY.unpack_from(data, src)[3]
        for channel in range(yita.CHANNELS):
            ptr = word(word(entry + 8) + channel * 4)
            n, _, values, times = yita.CHANNEL.unpack_from(data, base + channel * yita.CHANNEL.size)
            check("key count", word(ptr), n)
            check("values pointer", word(ptr + 8), FILE + values)
            check("durations pointer", word(ptr + 12), FILE + times)

    # Enter the draw routine after the register writes. Stop before matrix setup.
    draw = addresses["func_01ffc69c"]
    samples = 0
    active = [track for track in tracks if track.frames]
    for frame in range(max((t.frames for t in active), default=0) + 1):
        for track in active:
            if frame > track.frames:
                continue
            label = f"track {track.index} frame {frame}"
            state = states + track.index * 24
            floats = []
            for channel, keys in enumerate(track.channels):
                elapsed = frame % track.frames if len(keys) > 1 else 0
                for key, (value, duration) in enumerate(keys):
                    if elapsed < duration:
                        break
                    elapsed -= duration
                check(f"{label} channel {channel}", word(state + 4 + 4 * channel),
                      elapsed | (key << 16))
                floats.append(value)
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            cpu.reg_write(UC_ARM_REG_R8, 0)
            cpu.reg_write(UC_ARM_REG_R9, track.index)
            cpu.reg_write(UC_ARM_REG_R10, MODEL)
            cpu.emu_start(draw + 0x7B4, draw + 0x86C, count=5000)
            check(label + " draw", cpu.reg_read(UC_ARM_REG_PC), draw + 0x86C)
            if cpu.mem_read(STACK + 0xA4, 20) != struct.pack("<5f", *floats):
                raise SystemExit(f"{label}: texture samples differ")
            samples += len(floats)
        call("func_01ffd780")
    return sum(len(keys) for t in active for keys in t.channels), samples


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--rom", type=Path, help="override the ROM supplying the animations")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.rom or args.root / "yugioh2011_eur.nds").read_bytes())
    total = keys = samples = 0
    for stem in ("monmodel", "effect"):
        for member, packed in pac.parse_pac(files[f"Data_arc_pac/{stem}.pac"]):
            if not member.endswith(".narc.lz"):
                continue
            for name, blob in narc.parse(lz.decompress(packed)):
                if name.endswith(yita.SUFFIX):
                    try:
                        count, checked = run(args.root, blob)
                    except (ValueError, SystemExit) as exc:
                        raise SystemExit(f"{member}/{name}: {exc}") from exc
                    keys += count
                    samples += checked
                    total += 1
    check("BYYP texture animations", total, 36)
    print(f"{args.root}: {total} texture animations, {keys} keys, {samples} samples")


if __name__ == "__main__":
    main()
