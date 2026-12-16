#!/usr/bin/env python3
"""Replay BYYP model trees with linked ITCM code and the matching YICA tracks.

python tools/check_yimd.py build/eur
python tools/check_yimd.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import struct
from pathlib import Path

import lz
import narc
import pac
import yica
import yimd
from check_animation import FILE, MODEL, setup
from check_shift import check
from check_yica import IDENTITY, MATRIX, TRANSFORM, node_matrix
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R1


def run(root: Path, model: bytes, animation: bytes | None):
    nodes = yimd.decode(model)
    order = yimd.traversal(nodes)
    count, start = yimd.table(model)
    cpu, addresses, call, sizes = setup(root, animation or b"", [24] if animation else [])
    identity, records, source = MODEL + 0x800, MODEL + 0x1000, MODEL + 0x8000
    data = model[start:start + count * yimd.STRIDE]
    cpu.mem_write(source, data)
    check("node copy", call("func_01ffa950", records, source, count), 1)
    if cpu.mem_read(records, len(data)) != data:
        raise SystemExit("linked node copy differs from model")
    cpu.mem_write(identity, MATRIX.pack(*IDENTITY, 0, 0, 0))
    cpu.mem_write(MODEL + 8, struct.pack("<I", records))
    visited = []

    def visit(uc, pc, size, unused):
        visited.append(uc.reg_read(UC_ARM_REG_R1))

    static, animated = "func_01ffbfc4", "func_01ffc288"
    for routine in (static, animated):
        entry = addresses[routine]
        cpu.hook_add(UC_HOOK_CODE, visit, begin=entry, end=entry)

    def compare(routine, literal, label, transforms):
        matrices = struct.unpack("<I", cpu.mem_read(addresses[routine] + literal, 4))[0]
        visited.clear()
        cpu.mem_write(matrices, b"\xcc" * (count * MATRIX.size))
        call(routine, MODEL, 0, identity, identity, limit=2000000)
        if visited != order:
            raise SystemExit(f"{label}: node order {visited}, expected {order}")
        expected = {-1: IDENTITY + (0, 0, 0)}
        for index in order:
            expected[index] = node_matrix(transforms[index], expected[nodes[index].parent])
            matrix = MATRIX.unpack(cpu.mem_read(matrices + MATRIX.size * index, MATRIX.size))
            if matrix != expected[index]:
                raise SystemExit(f"node {index} {label}: matrix {matrix}, expected {expected[index]}")

    compare(static, 0x2AC, "static", [
        TRANSFORM.unpack_from(data, i * yimd.STRIDE + 0x48) for i in range(count)
    ])
    if animation is None:
        return count, 0

    frames, channels = yica.decode(animation)
    check("animation nodes", len(channels), count)
    if frames > 32767:
        raise ValueError("animation exceeds signed frame range")
    handle = call("func_01ffacdc", FILE)
    check("remaining allocations", len(list(sizes)), 0)
    cpu.mem_write(MODEL + 0x80, struct.pack("<I", handle))
    selected = sorted({0, frames // 2, frames - 1, frames})
    for frame in selected:
        cpu.mem_write(MODEL + 0x84, struct.pack("<I", frame << 6))
        compare(animated, 0x2D0, f"frame {frame}", [
            tuple(c.values[frame % len(c.values)] for c in node) for node in channels
        ])
    return count, count * len(selected)


def replay(root: Path, rom: Path | None):
    archives = pac.nitrofs_files((rom or root / "yugioh2011_eur.nds").read_bytes())
    models = animated = nodes = matrices = 0
    for stem in ("monmodel", "effect"):
        for member, packed in pac.parse_pac(archives[f"Data_arc_pac/{stem}.pac"]):
            if not member.endswith(".narc.lz"):
                continue
            files = dict(narc.parse(lz.decompress(packed)))
            for name, model in files.items():
                if not name.endswith(yimd.SUFFIX):
                    continue
                animation = files.get(name.removesuffix(yimd.SUFFIX) + yica.SUFFIX)
                try:
                    count, checked = run(root, model, animation)
                except (ValueError, SystemExit) as exc:
                    raise SystemExit(f"{member}/{name}: {exc}") from exc
                models += 1
                animated += int(animation is not None)
                nodes += count
                matrices += checked
    check("BYYP models", models, 211)
    check("BYYP animated models", animated, 197)
    print(f"{root}: {models} models, {nodes} static matrices, {animated} animations, {matrices} animated matrices")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--rom", type=Path, help="override the ROM supplying the archives")
    args = parser.parse_args()
    replay(args.root, args.rom)
