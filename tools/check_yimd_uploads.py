"""Replay the linked BYYP texture queue with the duel's bank configuration."""

import struct
from typing import NamedTuple

import yimd_texture
from check_animation import FILE, MODEL, STACK
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
)

BLOCK = 0x4000


class Upload(NamedTuple):
    record: int
    palette: bool
    flags: int
    offset: int
    length: int
    destination: int


def plan(cpu, pointer, model):
    """Predict first-fit placement in a fresh pool, before the initializer runs."""
    textures, palettes = yimd_texture.decode(model)
    check("texture count", pointer(MODEL + 0x24), len(textures))
    check("palette count", pointer(MODEL + 0x28), len(palettes))
    queue = []
    params = []
    colors = []
    compressed, ordinary, palette = 0x7000, 0x18000, 0x4000
    for i, tex in enumerate(textures):
        pos = pointer(MODEL + 0x18) + i * 32
        converted = struct.pack("<IHH6I", tex.format, tex.width, tex.height, FILE + tex.offset,
                                tex.length, FILE + tex.auxiliary, tex.auxiliary_length, 0xFFFFFFFF, tex.flag)
        if cpu.mem_read(pos, 32) != converted:
            raise SystemExit(f"texture {i}: incorrect loader conversion")
        if tex.format == 5:
            address = compressed
            compressed += tex.length
            queue.append(Upload(pos, False, 0, tex.offset, tex.length, address))
            queue.append(Upload(pos, False, 0xE0000000, tex.auxiliary, tex.auxiliary_length,
                                0x20000 + address // 2))
        else:
            address = ordinary
            ordinary += tex.length
            queue.append(Upload(pos, False, 0xA0000000, tex.offset, tex.length, address))
        param = (1 << 30 | (tex.flag == 0) << 29 | tex.format << 26 | (tex.height.bit_length() - 4) << 23
                 | (tex.width.bit_length() - 4) << 20 | address >> 3)
        params.append((tex.format, param))
    for i, (offset, length) in enumerate(palettes):
        pos = pointer(MODEL + 0x1C) + i * 12
        if cpu.mem_read(pos, 12) != struct.pack("<III", FILE + offset, length, 0xFFFFFFFF):
            raise SystemExit(f"palette {i}: incorrect loader conversion")
        colors.append(palette)
        for delta in range(0, length, BLOCK):
            size = min(BLOCK, length - delta)
            flags = delta << 1
            if delta + size == length:
                flags |= 0xA0000000
            queue.append(Upload(pos, True, flags, offset + delta, size, palette + delta))
        palette = (palette + length + 15) & ~15
    return queue, params, colors


def initialize(cpu, addresses, pointer, call, model):
    """Run the initializer and drain one request at a time up to the SDK boundary."""
    queue, textures, palettes = plan(cpu, pointer, model)
    events = []

    def observe(uc, pc, size, name):
        a, b, c = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        if name == "DC_FlushRange":
            events.append((name, a, b))
        elif name.startswith("func_"):
            events.append((name, a))
        elif name in ("GX_LoadTex", "GX_LoadTexPltt"):
            offset = a - FILE
            if offset < 0 or offset + c > len(model) or uc.mem_read(a, c) != model[offset:offset + c]:
                raise SystemExit(f"{name}: upload bytes differ from model at {offset:#x}")
            events.append((name, a, b, c))
        else:
            events.append((name,))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("func_02084064", "func_02084160", "DC_FlushRange",
                 "GX_BeginLoadTex", "GX_LoadTex", "GX_EndLoadTex",
                 "GX_BeginLoadTexPltt", "GX_LoadTexPltt", "GX_EndLoadTexPltt"):
        entry = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=entry, end=entry))

    # Overlay 3 passes the fifth argument on the stack at 0x02194C78.
    cpu.mem_write(STACK, struct.pack("<I", 0x4000))
    check("duel VRAM setup", call("func_02000cf0", 3, 0x10, 0x18000, 0x7000, thumb=True), 1)
    check("model initializer", call("func_01ffe9b4", MODEL), MODEL)
    if events != [("func_02084064", 3), ("func_02084160", 0x10)]:
        raise SystemExit(f"unexpected VRAM setup calls {events}")
    base = pointer(addresses["func_02000cf0"] + 0x15C)
    for i in range(len(queue) + 1):
        pending = len(queue) - i
        flags = 5 | (2 if pending else 0) | pending << 25
        check("model pending uploads", pointer(MODEL + 0x60), flags)
        indices = struct.unpack("<3H", cpu.mem_read(base + 0x3140, 6))
        if indices != (i, len(queue), pending):
            raise SystemExit(f"VRAM queue indices {indices} before request {i}")
        events.clear()
        if not pending:
            check("empty VRAM queue", call("func_020019ec", thumb=True), 0)
            if events:
                raise SystemExit(f"empty queue produced {events}")
            break
        item = queue[i]
        source = FILE + item.offset
        record = struct.pack("<6I", item.record, item.palette, MODEL, item.flags, source, item.length)
        if cpu.mem_read(base + 0x1940 + i * 24, 24) != record:
            raise SystemExit(f"incorrect VRAM queue record {i}, expected {item}")
        check("process VRAM request", call("func_020019ec", thumb=True), 1)
        suffix = "TexPltt" if item.palette else "Tex"
        expected = [("DC_FlushRange", source, item.length), ("GX_BeginLoad" + suffix,),
                    ("GX_Load" + suffix, source, item.destination, item.length), ("GX_EndLoad" + suffix,)]
        if events != expected:
            raise SystemExit(f"VRAM request {i}: got {events}, expected {expected}")
        if not item.flags & 0x40000000:
            address = pointer(item.record + (8 if item.palette else 24))
            check("allocated VRAM address", address, item.destination - ((item.flags & 0x7FFFFF) >> 1))
    for hook in hooks:
        cpu.hook_del(hook)
    return textures, palettes, len(queue)
