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
from check_yica import IDENTITY, MATRIX, UNIT, node_matrix
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1


def prepare_draws(cpu, call, model, records, order):
    """Convert the paired indices to runtime bytes and predict visible material calls."""
    length, start, _, end = struct.unpack_from("<4I", model, 0x40)
    if length % 2 or length > 0x1000 or start + length * 4 != end or end > len(model):
        raise ValueError("invalid YIMD draw list")
    values = struct.unpack_from(f"<{length}I", model, start)
    material_count, _, list_count = struct.unpack_from("<3I", model, 0x20)
    if (list_count != length // 2 or any(v >= 128 for v in values)
            or any(v >= material_count for v in values[::2])
            or sorted(values[1::2]) != list(range(list_count))):
        raise ValueError("unexpected material or display list indices")
    source, target = MODEL + 0xB000, MODEL + 0xF000
    cpu.mem_write(source, model[start:end])
    check("draw list copy", call("func_01ffaa80", target, source, length), 1)
    if cpu.mem_read(target, length) != bytes(values):
        raise SystemExit("linked draw list differs from model")
    cpu.mem_write(MODEL + 0x14, struct.pack("<I", target))
    expected = []
    used = []
    for index in order:
        visible, count, offset = struct.unpack_from("<bhh", records, index * yimd.STRIDE + 0x43)
        if visible not in (0, 1) or count < 0 or offset < 0 or offset % 2 or offset + 2 * count > length:
            raise ValueError(f"node {index}: invalid draw range")
        used.extend(range(offset, offset + 2 * count))
        if visible:
            expected.extend((index, value) for value in values[offset:offset + 2 * count:2])
    if sorted(used) != list(range(length)):
        raise ValueError("draw ranges do not cover the paired indices exactly once")
    return expected


def run(root: Path, model: bytes, animation: bytes | None):
    nodes = yimd.decode(model)
    order = yimd.traversal(nodes)
    count, start = yimd.table(model)
    cpu, addresses, call, sizes = setup(root, animation or b"", [24] if animation else [])
    records, source = MODEL + 0x1000, MODEL + 0x8000
    data = model[start:start + count * yimd.STRIDE]
    cpu.mem_write(source, data)
    check("node copy", call("func_01ffa950", records, source, count), 1)
    if cpu.mem_read(records, len(data)) != data:
        raise SystemExit("linked node copy differs from model")
    cpu.mem_write(MODEL + 8, struct.pack("<I", records))
    dispatcher = "func_01ffe5e8"

    def pointer(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    # One active view with identity matrices and one visible model in slot zero.
    cpu.mem_map(0x04000000, 0x1000)
    view = pointer(addresses["func_02001d98"] + 0x14)
    state = pointer(addresses[dispatcher] + 0x354)
    cpu.mem_write(view, MATRIX.pack(*IDENTITY, 0, 0, 0) * 2)
    cpu.mem_write(view + 0xA8, struct.pack("<I", 1))
    cpu.mem_write(state + 0x18, struct.pack("<II", MODEL, 1))
    check("model initializer", call("func_01ffe9b4", MODEL), MODEL)
    callback = addresses["func_01ffd3cc"]
    check("model draw callback", pointer(MODEL + 0x54), callback)
    check("model flags", pointer(MODEL + 0x60), 5)
    for axis in range(3):
        check("model scale", pointer(MODEL + 0x48 + axis * 4), UNIT)
    expected_materials = prepare_draws(cpu, call, model, data, order)
    materials = []
    draws = []
    visited = []

    def draw(uc, pc, size, unused):
        draws.append((uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1), len(visited)))

    def material(uc, pc, size, unused):
        check("material owner", uc.reg_read(UC_ARM_REG_R0), MODEL)
        materials.append((draws[-1][1], uc.reg_read(UC_ARM_REG_R1)))
        # Skip geometry submission while retaining the linked traversal.
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    cpu.hook_add(UC_HOOK_CODE, draw, begin=callback, end=callback)
    setup_material = addresses["func_01ffc69c"]
    cpu.hook_add(UC_HOOK_CODE, material, begin=setup_material, end=setup_material)

    def visit(uc, pc, size, routine):
        visited.append((routine, uc.reg_read(UC_ARM_REG_R1)))

    static, animated = "func_01ffbfc4", "func_01ffc288"
    for routine in (static, animated):
        entry = addresses[routine]
        cpu.hook_add(UC_HOOK_CODE, visit, routine, begin=entry, end=entry)

    def dispatch(label, routine):
        visited.clear()
        draws.clear()
        materials.clear()
        call(dispatcher, limit=2000000)
        expected = [(routine, index) for index in order] if routine else []
        if visited != expected:
            raise SystemExit(f"{label}: node visits {visited}, expected {expected}")
        if draws != [(MODEL, index, len(expected)) for index in order]:
            raise SystemExit(f"{label}: draw calls {draws}")
        if materials != expected_materials:
            raise SystemExit(f"{label}: material calls {materials}, expected {expected_materials}")

    def compare(routine, literal, label, transforms):
        matrices = pointer(addresses[routine] + literal)
        cpu.mem_write(matrices, b"\xcc" * (count * MATRIX.size))
        dispatch(label, routine)
        expected = {-1: IDENTITY + (0, 0, 0)}
        for index in order:
            expected[index] = node_matrix(transforms[index], expected[nodes[index].parent])
            matrix = MATRIX.unpack(cpu.mem_read(matrices + MATRIX.size * index, MATRIX.size))
            if matrix != expected[index]:
                raise SystemExit(f"node {index} {label}: matrix {matrix}, expected {expected[index]}")

    compare(static, 0x2AC, "static", yimd.transforms(model))
    if animation is None:
        return count, 0

    frames, channels = yica.decode(animation)
    check("animation nodes", len(channels), count)
    if frames > 32767:
        raise ValueError("animation exceeds signed frame range")
    handle = call("func_01ffacdc", FILE)
    check("remaining allocations", len(list(sizes)), 0)
    cpu.mem_write(MODEL + 0x80, struct.pack("<I", handle))
    # An attached animation with bit zero clear skips matrix updates but still draws.
    matrices = pointer(addresses[animated] + 0x2D0)
    before = cpu.mem_read(matrices, count * MATRIX.size)
    cpu.mem_write(MODEL + 0x84, struct.pack("<I", frames << 6))
    dispatch("inactive frame", None)
    if cpu.mem_read(matrices, len(before)) != before:
        raise SystemExit("inactive frame changed node matrices")
    selected = sorted({0, frames // 2, frames - 1, frames})
    for frame in selected:
        cpu.mem_write(MODEL + 0x84, struct.pack("<I", (frame << 6) | 1))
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
