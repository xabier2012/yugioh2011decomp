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
import yimd_material
from check_animation import FILE, MODEL, setup
from check_shift import check, overlays
from check_yica import IDENTITY, MATRIX, UNIT, node_matrix, signed32
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
)


def allocations(model):
    """Allocation order in the linked YIMD loader at 0x01FFAAA8."""
    if len(model) < 0x60:
        raise ValueError("truncated YIMD resource header")
    header = struct.unpack_from("<24I", model)
    slots = header[14]
    sizes = [52, slots * 4]
    if slots > 31:
        sizes.append(slots * 96)
    sizes.extend((header[8] * yimd_material.STRIDE, header[12] * yimd.STRIDE))
    if header[18]:
        sizes.append(header[18] * 32)
    if header[20]:
        sizes.append(header[20] * 12)
    return sizes + [header[10] * 8, header[16]]


def transfers(start, size):
    """The ITCM sender breaks a range into at most 118 words per FIFO request."""
    yield "send", start, size
    for offset in range(0, size, 472):
        yield "fifo", start + offset, min(472, size - offset)


def geometry(model, address, size, matrices, slots):
    if not matrices:
        yield from transfers(FILE + address, size)
        return
    # In the large model path 0x14 becomes two matrix loads. Other commands
    # stay together until the next 0x14. These are unpacked 32-bit opcodes.
    end = address + size
    start = address
    for address, op in yimd.commands(model, address, size):
        if op == 0x14:
            if address > start:
                yield from transfers(FILE + start, address - start)
            slot = struct.unpack_from("<I", model, address + 4)[0]
            if slot >= slots:
                raise ValueError(f"matrix slot {slot} outside model")
            base = matrices + 96 * slot
            yield "matrix", base + 48, 2
            yield "matrix", base, 1
            start = address + 8
    if end > start:
        yield from transfers(FILE + start, end - start)


def prepare_draws(cpu, pointer, model, records, order, lists):
    """Check the linked loader's converted pairs and predict visible requests."""
    length, start, _, end = struct.unpack_from("<4I", model, 0x40)
    if length % 2 or length > 0x1000 or start + length * 4 != end or end > len(model):
        raise ValueError("invalid YIMD draw list")
    values = struct.unpack_from(f"<{length}I", model, start)
    material_count, _, list_count = struct.unpack_from("<3I", model, 0x20)
    if (list_count != length // 2 or any(v >= 128 for v in values)
            or any(v >= material_count for v in values[::2])
            or sorted(values[1::2]) != list(range(list_count))):
        raise ValueError("unexpected material or display list indices")
    if cpu.mem_read(pointer(MODEL + 0x14), length) != bytes(values):
        raise SystemExit("linked draw list differs from model")
    table = pointer(MODEL + 4)
    for index, (address, size) in enumerate(lists):
        check("display list pointer", pointer(table + index * 8), FILE + address)
        check("display list size", pointer(table + index * 8 + 4), size)
    expected = []
    used = []
    for index in order:
        visible, count, offset = struct.unpack_from("<bhh", records, index * yimd.STRIDE + 0x43)
        if visible not in (0, 1) or count < 0 or offset < 0 or offset % 2 or offset + 2 * count > length:
            raise ValueError(f"node {index}: invalid draw range")
        used.extend(range(offset, offset + 2 * count))
        if visible:
            expected.extend((index, values[i], values[i + 1]) for i in range(offset, offset + count * 2, 2))
    if sorted(used) != list(range(length)):
        raise ValueError("draw ranges do not cover the paired indices exactly once")
    return expected


def check_materials(cpu, pointer, call, model, resource):
    """Attach converted resources after initialization, bypassing VRAM uploads."""
    records = yimd_material.decode(model)
    if records and cpu.mem_read(pointer(MODEL), len(records) * yimd_material.STRIDE) != b"".join(records):
        raise SystemExit("linked material copy differs from model")
    cpu.mem_write(MODEL + 0x18, bytes(cpu.mem_read(resource + 0x18, 8)))
    tex_count, tex_start, pal_count, pal_start = struct.unpack_from("<4I", model, 0x48)
    check("texture count", pointer(MODEL + 0x24), tex_count)
    check("palette count", pointer(MODEL + 0x28), pal_count)
    textures = []
    palettes = []
    for i in range(tex_count):
        pos = pointer(MODEL + 0x18) + i * 32
        fmt, w, h, offset, length, aux, size, flag, _ = struct.unpack_from("<IHH6I", model, tex_start + i * 32)
        converted = struct.pack("<IHH6I", fmt, w, h, FILE + offset, length, FILE + aux, size, 0xFFFFFFFF, flag)
        if cpu.mem_read(pos, 32) != converted:
            raise SystemExit(f"texture {i}: incorrect loader conversion")
        # Distinct simulated addresses check index selection and address units.
        address = 0x800 + i * 0x80
        cpu.mem_write(pos + 24, struct.pack("<I", address))
        param = (1 << 30 | (flag == 0) << 29 | fmt << 26 | (h.bit_length() - 4) << 23
                 | (w.bit_length() - 4) << 20 | address >> 3)
        textures.append((fmt, param))
    for i in range(pal_count):
        pos = pointer(MODEL + 0x1C) + i * 12
        offset, size = struct.unpack_from("<II", model, pal_start + i * 8)
        if cpu.mem_read(pos, 12) != struct.pack("<III", FILE + offset, size, 0xFFFFFFFF):
            raise SystemExit(f"palette {i}: incorrect loader conversion")
        address = 0x200 + i * 0x40
        cpu.mem_write(pos + 8, struct.pack("<I", address))
        palettes.append(address)

    # Disable automatic polygon IDs to isolate the material fields.
    cpu.mem_write(MODEL + 0x7C, bytes(4))
    registers = (0x040004A4, 0x040004A8, 0x040004AC, 0x040004C0, 0x040004C4)
    for i, record in enumerate(records):
        lights = sum(record[0x40 + j] << j for j in range(4))
        faces, alpha = record[0x44:0x46]
        diffuse, ambient, specular, emission = (
            r | g << 5 | b << 10 for r, g, b in struct.iter_unpack("BBB", record[0x4B:0x57])
        )
        palette, texture, s, t = struct.unpack_from("<bbBB", record, 0x47)
        tex = pal = 0
        if texture >= 0:
            fmt, tex = textures[texture]
            tex |= (s != 0) << 16 | (t != 0) << 17 | (s == 2) << 18 | (t == 2) << 19
            pal = palettes[palette] >> (3 if fmt == 2 else 4)
            if not lights:
                emission = 0x7FFF
        for flags in (5, 5 | 32):
            cpu.mem_write(MODEL + 0x60, struct.pack("<I", flags))
            for reg in registers:
                cpu.mem_write(reg, struct.pack("<I", 0xDEADBEEF))
            accepted = bool(alpha or flags & 32)
            check(f"material {i}", call("func_01ffc69c", MODEL, i), accepted)
            polygon = lights | faces << 6 | (0 if flags & 32 else alpha << 16)
            expected = (polygon, tex, pal, diffuse | 0x8000 | ambient << 16, specular | emission << 16)
            for reg, value in zip(registers, expected):
                check(f"material {i} flags {flags} register {reg:#x}", pointer(reg), value if accepted else 0xDEADBEEF)
    cpu.mem_write(MODEL + 0x60, struct.pack("<I", 5))
    return records


def run(root, model, animation, overlay):
    nodes = yimd.decode(model)
    order = yimd.traversal(nodes)
    count, start = yimd.table(model)
    lists = yimd.display_lists(model)
    sizes = allocations(model)
    if animation:
        sizes.insert(0, 24)
    cpu, addresses, call, remaining = setup(root, model, sizes)
    cpu.mem_write(*overlay)
    if animation:
        # Keep the YICA file live alongside the model and its file-relative display lists.
        if len(animation) > 0x40000 or sum(sizes) > 0x30000:
            raise ValueError("model replay exceeds scratch space")
        cpu.mem_write(0x02380000, animation)
        handle = call("func_01ffacdc", 0x02380000)
    resource = call("func_01ffaaa8", FILE)
    check("remaining allocations", len(list(remaining)), 0)
    # Copy the loaded resource pointers without attaching textures to the test view.
    cpu.mem_write(MODEL, bytes(cpu.mem_read(resource, 0x18)))
    cpu.mem_write(MODEL + 0x20, bytes(cpu.mem_read(resource + 0x20, 0x14)))
    dispatcher = "func_01ffe5e8"

    def pointer(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    data = model[start:start + count * yimd.STRIDE]
    if cpu.mem_read(pointer(MODEL + 8), len(data)) != data:
        raise SystemExit("linked node copy differs from model")
    slots = struct.unpack_from("<I", model, 0x38)[0]
    slot_start = struct.unpack_from("<I", model, 0x3C)[0]
    if slots > count or slot_start + slots * 4 > len(model):
        raise ValueError("invalid YIMD matrix slot table")
    indices = struct.unpack_from(f"<{slots}I", model, slot_start)
    shift = struct.unpack_from("<I", model, 0x5C)[0]
    if len(set(indices)) != slots or any(i >= count for i in indices) or shift > 31:
        raise ValueError("invalid YIMD matrix slot or shift")
    if cpu.mem_read(pointer(MODEL + 0x0C), slots * 4) != model[slot_start:slot_start + slots * 4]:
        raise SystemExit("linked matrix slot table differs from model")
    check("matrix slot count", pointer(MODEL + 0x20), slots)
    check("matrix shift", pointer(MODEL + 0x30), shift)
    matrices = pointer(MODEL + 0x10)
    check("matrix storage", int(bool(matrices)), int(slots > 31))
    requests = prepare_draws(cpu, pointer, model, data, order, lists)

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
    materials = check_materials(cpu, pointer, call, model, resource)
    normal = []
    all_lists = []
    rejected = []
    accepted = 0
    for index, value, display in requests:
        request = ("material", index, value)
        rejected.append(request)
        normal.append(request)
        all_lists.append(request)
        commands = list(geometry(model, *lists[display], matrices, slots))
        all_lists.extend(commands)
        if materials[value][0x45]:
            normal.extend(commands)
            accepted += 1
    events = []
    draws = []
    visited = []

    def draw(uc, pc, size, unused):
        draws.append((uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1), len(visited)))

    def trace(uc, pc, size, kind):
        if not draws:
            return
        a = uc.reg_read(UC_ARM_REG_R0)
        if kind == "material":
            check("material owner", a, MODEL)
            events.append((kind, draws[-1][1], uc.reg_read(UC_ARM_REG_R1)))
            return
        elif kind == "matrix":
            events.append((kind, a, pointer(0x04000440)))
        else:
            check("geometry DMA channel", a, 3)
            source = uc.reg_read(UC_ARM_REG_R1)
            if kind == "send":
                events.append((kind, source, uc.reg_read(UC_ARM_REG_R2)))
                return
            check("geometry FIFO", uc.reg_read(UC_ARM_REG_R2), 0x04000400)
            control = uc.reg_read(UC_ARM_REG_R3)
            check("geometry DMA flags", control & 0xFFFF0000, 0x84400000)
            events.append((kind, source, 4 * (control & 0xFFFF)))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    cpu.hook_add(UC_HOOK_CODE, draw, begin=callback, end=callback)
    for name, kind in (("func_01ffc69c", "material"), ("func_01ff9bec", "send"),
                       ("func_01ff9b54", "fifo"), ("G3_LoadMtx43", "matrix")):
        entry = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, trace, kind, begin=entry, end=entry)

    def visit(uc, pc, size, routine):
        visited.append((routine, uc.reg_read(UC_ARM_REG_R1)))

    static, animated = "func_01ffbfc4", "func_01ffc288"
    for routine in (static, animated):
        entry = addresses[routine]
        cpu.hook_add(UC_HOOK_CODE, visit, routine, begin=entry, end=entry)

    def dispatch(label, routine, target):
        visited.clear()
        draws.clear()
        events.clear()
        call(dispatcher, limit=2000000)
        visits = [(routine, index) for index in order] if routine else []
        if visited != visits:
            raise SystemExit(f"{label}: node visits {visited}, expected {visits}")
        if draws != [(MODEL, index, len(visits)) for index in order]:
            raise SystemExit(f"{label}: draw calls {draws}")
        if events != target:
            i = next((i for i, pair in enumerate(zip(events, target)) if pair[0] != pair[1]),
                     min(len(events), len(target)))
            raise SystemExit(f"{label}: draw event {i} got {events[i:i+1]}, expected {target[i:i+1]}")
        if routine == static and cpu.mem_read(FILE, len(model)) != model:
            raise SystemExit("linked draw changed model bytes")

    def compare(routine, literal, label, transforms):
        matrices = pointer(addresses[routine] + literal)
        cpu.mem_write(matrices, b"\xcc" * (count * MATRIX.size))
        dispatch(label, routine, normal if routine == static else rejected)
        expected = {-1: IDENTITY + (0, 0, 0)}
        for index in order:
            expected[index] = node_matrix(transforms[index], expected[nodes[index].parent])
            matrix = MATRIX.unpack(cpu.mem_read(matrices + MATRIX.size * index, MATRIX.size))
            # Slot scaling happens after visiting children. They inherit the unshifted matrix.
            result = expected[index]
            if index in indices:
                result = tuple(signed32(v << shift) for v in result[:9]) + result[9:]
            if matrix != result:
                raise SystemExit(f"node {index} {label}: matrix {matrix}, expected {result}")

    compare(static, 0x2AC, "static", yimd.transforms(model))
    sent = sum(event[0] == "fifo" for event in events)
    cpu.mem_write(MODEL + 0x60, struct.pack("<I", 5 | 32))
    dispatch("forced zero alpha", static, all_lists)
    totals = len(materials), accepted, sent, len(requests), sum(event[0] == "fifo" for event in events)
    if animation is None:
        return count, 0, *totals

    # Mask all materials during animation to exercise the rejection path.
    cpu.mem_write(MODEL + 0x60, struct.pack("<I", 5))
    cpu.mem_write(MODEL + 0x70, bytes(4))
    frames, channels = yica.decode(animation)
    check("animation nodes", len(channels), count)
    if frames > 32767:
        raise ValueError("animation exceeds signed frame range")
    cpu.mem_write(MODEL + 0x80, struct.pack("<I", handle))
    # An attached animation with bit zero clear skips matrix updates but still draws.
    matrices = pointer(addresses[animated] + 0x2D0)
    before = cpu.mem_read(matrices, count * MATRIX.size)
    cpu.mem_write(MODEL + 0x84, struct.pack("<I", frames << 6))
    dispatch("inactive frame", None, rejected)
    if cpu.mem_read(matrices, len(before)) != before:
        raise SystemExit("inactive frame changed node matrices")
    selected = sorted({0, frames // 2, frames - 1, frames})
    for frame in selected:
        cpu.mem_write(MODEL + 0x84, struct.pack("<I", (frame << 6) | 1))
        compare(animated, 0x2D0, f"frame {frame}", [
            tuple(c.values[frame % len(c.values)] for c in node) for node in channels
        ])
    return count, count * len(selected), *totals


def replay(root: Path, rom: Path | None):
    image = (root / "yugioh2011_eur.nds").read_bytes()
    overlay = overlays(image)["ov049"][1], (root / "build/arm9_ov049.bin").read_bytes()
    archives = pac.nitrofs_files(rom.read_bytes() if rom else image)
    models = animated = nodes = matrices = lists = chunks = 0
    materials = accepted = submitted = 0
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
                    count, checked, records, draws, requests, visible, sent = run(root, model, animation, overlay)
                except (ValueError, SystemExit) as exc:
                    raise SystemExit(f"{member}/{name}: {exc}") from exc
                models += 1
                animated += int(animation is not None)
                nodes += count
                matrices += checked
                materials += records
                accepted += draws
                submitted += requests
                lists += visible
                chunks += sent
    check("BYYP models", models, 211)
    check("BYYP animated models", animated, 197)
    print(f"{root}: {models} models, {nodes} static matrices, {animated} animations, {matrices} animated matrices, "
          f"{materials} materials, {accepted} accepted lists, {submitted} FIFO requests, "
          f"forced zero alpha: {lists} visible lists, {chunks} FIFO requests")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--rom", type=Path, help="override the ROM supplying the archives")
    args = parser.parse_args()
    replay(args.root, args.rom)
