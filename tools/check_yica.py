#!/usr/bin/env python3
"""Check model animation samples and isolated node matrices in linked ARM code.

python tools/check_yica.py build/eur --full
python tools/check_yica.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import math
import struct
from functools import partial
from pathlib import Path

import yica
from check_animation import FILE, MODEL, replay, setup
from check_shift import check

UNIT = 4096
IDENTITY = (UNIT, 0, 0, 0, UNIT, 0, 0, 0, UNIT)
MATRIX = struct.Struct("<12i")
TRANSFORM = struct.Struct("<3i3H2x3i")


def signed32(value):
    """Matrix entries are written back to ARM words after each operation."""
    return (value + 0x80000000) % 0x100000000 - 0x80000000


def node_matrix(values, parent=None):
    """Translate in parent space, then apply Z, Y, X and scale with fixed-point products."""
    result, position = IDENTITY, values[6:]
    if parent is not None:
        result = parent[:9]
        position = tuple(
            signed32(parent[9 + col] + sum((values[6 + row] * result[3 * row + col]) >> 12
                                           for row in range(3)))
            for col in range(3)
        )
    for axis in (2, 1, 0):
        angle = math.tau * (values[3 + axis] >> 4) / UNIT
        sine, cosine = round(UNIT * math.sin(angle)), round(UNIT * math.cos(angle))
        a, b = (axis + 1) % 3, (axis + 2) % 3
        rotated = list(result)
        for col in range(3):
            x, y = result[a * 3 + col], result[b * 3 + col]
            rotated[a * 3 + col] = signed32((cosine * x >> 12) + (sine * y >> 12))
            rotated[b * 3 + col] = signed32((-sine * x >> 12) + (cosine * y >> 12))
        result = rotated
    return tuple(signed32((v * values[i // 3]) >> 12) for i, v in enumerate(result)) + position


def run(root: Path, data: bytes, *, full=False) -> tuple[int, int]:
    frames, nodes = yica.decode(data)
    if len(nodes) > 128 or frames > 32767:
        raise ValueError("animation exceeds matrix slots or signed frame range")
    cpu, addresses, call, sizes = setup(root, data, [24])

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    animation = call("func_01ffacdc", FILE)
    check("remaining allocations", len(list(sizes)), 0)
    check("duration", word(animation), frames)
    check("nodes", word(animation + 16), len(nodes))
    for src, dst in ((32, 4), (40, 8), (48, 12), (56, 20)):
        check("array pointer", word(animation + dst), FILE + word(FILE + src))

    # Isolate each node with an identity parent, no child or sibling, and no draw list.
    identity, records = MODEL + 0x800, MODEL + 0x1000
    cpu.mem_write(identity, MATRIX.pack(*IDENTITY, 0, 0, 0))
    cpu.mem_write(MODEL + 8, struct.pack("<I", records))
    cpu.mem_write(MODEL + 0x80, struct.pack("<I", animation))
    routine = addresses["func_01ffc288"]
    matrices = word(routine + 0x2D0)
    scratch = word(routine + 0x2E0)
    samples = 0
    selected = range(frames + 1) if full else sorted({0, frames // 2, frames - 1, frames})
    for index, channels in enumerate(nodes):
        cpu.mem_write(records + 104 * index + 0x41, b"\xff\xff")
        for frame in selected:
            cpu.mem_write(MODEL + 0x84, struct.pack("<I", frame << 6))
            call("func_01ffc288", MODEL, index, identity, identity)
            values = tuple(c.values[frame % len(c.values)] for c in channels)
            actual = TRANSFORM.unpack(cpu.mem_read(scratch + 0x48, TRANSFORM.size))
            if actual != values:
                raise SystemExit(f"node {index} frame {frame}: channels {actual}, expected {values}")
            matrix = MATRIX.unpack(cpu.mem_read(matrices + MATRIX.size * index, MATRIX.size))
            expected = node_matrix(values)
            if matrix != expected:
                raise SystemExit(f"node {index} frame {frame}: matrix {matrix}, expected {expected}")
            samples += len(values)
    keys = sum(struct.unpack_from("<I", data, offset)[0] for offset in (28, 36, 44))
    return keys, samples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--rom", type=Path, help="override the ROM supplying the animations")
    parser.add_argument("--full", action="store_true", help="check every frame and wraparound")
    args = parser.parse_args()
    replay(args.root, args.rom, yica.SUFFIX, 197, "model animations", partial(run, full=args.full))
