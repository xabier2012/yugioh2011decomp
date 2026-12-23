#!/usr/bin/env python3
"""Exercise the ARM9 graphics loader and optionally check block access across all PACs."""

import argparse
import re
import struct
from collections import Counter
from pathlib import Path

import bgmap
import bgtiles
import ntbg
import nttx
import pac
from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

TARGET = 0x02200000
MEMBER = 0x02210000
SCRATCH = 0x02220000
SCREEN = 0x02230000
STACK = 0x023F0000
RETURN = 0x023F8000


def check_lookup(cpu, call):
    """Vary the starting offset, search bound, byte order and table alignment."""
    header = ntbg.HEADER.pack(b"NTBG", 0xFEFF, 0x100, 0x40, 0x18, 2)
    # A decoy before the first block and a duplicate after the last block.
    palette = struct.pack("<4sIIHH", b"PALT", 16, 1, 0x1234, 0)
    cpu.mem_write(MEMBER, header + b"PALT\x08\0\0\0" + b"TEST\x08\0\0\0" + palette * 2)
    key = int.from_bytes(b"PALT", "big")
    check("second block", call("Ntbg_FindBlock", MEMBER, key), MEMBER + 0x20)
    check("reversed tag", call("Ntbg_FindBlock", MEMBER, int.from_bytes(b"PALT", "little")), 0)
    check("palette excludes padding", call("Ntbg_GetPaletteSize", MEMBER), 2)
    for count in (3, 1, 0):
        cpu.mem_write(MEMBER + 14, struct.pack("<H", count))
        check("bounded lookup", call("Ntbg_FindBlock", MEMBER, key), MEMBER + 0x20 if count == 3 else 0)
        check("bounded palette", call("Ntbg_GetPaletteSize", MEMBER), 2 if count == 3 else 0)
    check("empty file", call("Ntbg_FindBlock", MEMBER, int.from_bytes(b"TEST", "big")), 0)

    for tag, size, name in ((b"BGDT", 28, "Ntbg_GetBackgroundTiles"), (b"OBJD", 32, "Ntbg_GetObjectTiles")):
        for length in range(9):
            start = size + 4 * ((length + 3) // 4)
            block = struct.pack("<4sI4xI", tag, start + 32, length)
            header = ntbg.HEADER.pack(b"NTBG", 0xFEFF, 0x100, 16 + start + 32, 16, 1)
            cpu.mem_write(MEMBER, header + block.ljust(start + 32, b"\0"))
            check(f"{name} after {length} bytes", call(name, MEMBER), MEMBER + 16 + start)


def check_member(data, label, call):
    parts = ntbg.blocks(data)
    for tag, (offset, _) in parts.items():
        found = call("Ntbg_FindBlock", MEMBER, int.from_bytes(tag, "big"))
        check(f"{label} {tag!r}", found, MEMBER + offset - ntbg.BLOCK.size)
    check(f"{label} colors", call("Ntbg_GetPalette", MEMBER), MEMBER + parts[b"PALT"][0] + 4)
    check(f"{label} palette size", call("Ntbg_GetPaletteSize", MEMBER), 2 * len(ntbg.color_offsets(data)))
    # Check the forward walk over the map or object table against the tile size at the end of the header.
    for tag, size, name in ((b"BGDT", 20, "Ntbg_GetBackgroundTiles"), (b"OBJD", 24, "Ntbg_GetObjectTiles")):
        if tag in parts:
            offset, length = parts[tag]
            tile_bytes = struct.unpack_from("<I", data, offset + size - 4)[0]
            check(f"{label} tiles", call(name, MEMBER), MEMBER + offset + length - tile_bytes)
            if tag == b"BGDT":
                check(f"{label} map", call("Ntbg_GetMap", MEMBER), MEMBER + offset + size)
    return parts


def check_object(cpu, call, transfers, data, part, label):
    """Run the default block walk with only the main OBJ tile destination enabled."""
    sheet, start = bgtiles.object_layout(data, *part)
    offset, _ = part
    width, height = struct.unpack_from("<HH", data, offset + 8)
    call("Display_InitLoadTarget")
    cpu.mem_write(TARGET, struct.pack("<I", MEMBER))
    cpu.mem_write(TARGET + 16, struct.pack("<h2xH", -1, 4))
    transfers.clear()
    check(label, call("Display_LoadGraphics"), 0)
    if transfers != [("GX_LoadOBJ", start, sheet.byte_count)]:
        raise SystemExit(f"{label} unexpected object transfers {transfers}")
    table, count, flags, coords = struct.unpack("<I10xHH2xI", cpu.mem_read(TARGET + 4, 24))
    check(f"{label} table", table, MEMBER + offset + bgtiles.OBJECT_HEADER.size)
    check(f"{label} entries", count, width * height)
    check(f"{label} shape", flags >> 12, data[offset + 1] & 15)
    check(f"{label} mode", flags >> 5 & 3, int(sheet.depth == 8))
    check(f"{label} columns", coords >> 17 & 127, (sheet.columns // sheet.object_width) & 127)


def check_dispatch(cpu, addresses, call):
    """Trace block selection separately from the copies, including skipped palettes."""
    palette = "Display_LoadPalette"
    background = "Display_LoadBackground"
    obj = "Display_LoadObject"
    alternate = "Display_LoadExpandedGraphics"
    store = "DC_StoreAll"
    trace = []

    def record(uc, pc, size, name):
        if name != store:
            check(name, uc.reg_read(UC_ARM_REG_R0), TARGET)
        if name not in (alternate, store):
            trace.append((name, uc.reg_read(UC_ARM_REG_R1) - MEMBER))
        else:
            trace.append(name)
        uc.reg_write(UC_ARM_REG_R0, 7)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    handles = [
        cpu.hook_add(UC_HOOK_CODE, record, name, begin=addresses[name], end=addresses[name])
        for name in (palette, background, obj, alternate, store)
    ]
    blocks = b"".join(struct.pack("<4sI", tag, size) + bytes(size - 8) for tag, size in (
        (b"PALT", 8), (b"TEST", 12), (b"OBJD", 16), (b"BGDT", 8), (b"PALT", 12), (b"BGDT", 8),
    ))
    for count, offset, flags, expected in (
        (0, 0, 0, [store]),
        (4, -1, 0, [(obj, 36), (background, 52), store]),
        (4, -2, 2, [(obj, 36), (background, 52), (palette, 60), store]),
        (4, 0, 1, [alternate]),
    ):
        trace.clear()
        cpu.mem_write(MEMBER, ntbg.HEADER.pack(b"NTBG", 0xFEFF, 0x100, 16 + len(blocks), 24, count) + blocks)
        cpu.mem_write(TARGET, struct.pack("<I12xh12xH8x", MEMBER, offset, flags))
        check("graphics result", call("Display_LoadGraphics"), 7 if flags == 1 else 0)
        if trace != expected:
            raise SystemExit(f"graphics dispatch {trace}, expected {expected}")
    for handle in handles:
        cpu.hook_del(handle)


def check_transfers(cpu, addresses, call):
    """Run the GX CPU copies with separate palette banks and screen bases."""
    for start, size in (
        (0x000FF000, 0x2000), (0x04000000, 0x2000), (0x05000000, 0x1000),
        (0x06000000, 0x101000), (0x06200000, 0x20000), (0x06400000, 0x20000),
        (0x06600000, 0x1000), (0x06800000, 0xA4000),
    ):
        cpu.mem_map(start, size)
    masks = addresses["data_0213e264"]
    last = addresses["gLastPaletteSize"]
    last_tile = addresses["gLastTileSize"]
    cpu.mem_write(addresses["gGxDmaChannel"], b"\xFF" * 4)
    payload = bytes(range(1, 33))
    guard = b"\xA5" * 4
    flushes = []
    writes = []

    def flush(uc, pc, size, data):
        if uc.reg_read(UC_ARM_REG_R0) == MEMBER + 12:
            check("size before flush", int.from_bytes(uc.mem_read(last, 4), "little"), uc.reg_read(UC_ARM_REG_R1))
        elif uc.reg_read(UC_ARM_REG_R0) > MEMBER:
            check("tiles before flush", int.from_bytes(uc.mem_read(last_tile, 4), "little"), uc.reg_read(UC_ARM_REG_R1))
        flushes.append((uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def observe(uc, access, address, size, value, data):
        writes.extend(range(address, address + size))

    video = cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=0x05000000, end=0x068A3FFF)
    pc = addresses["DC_FlushRange"]
    handle = cpu.hook_add(UC_HOOK_CODE, flush, begin=pc, end=pc)

    def verify(dest, size, expected):
        if flushes != expected:
            raise SystemExit(f"graphics flushes {flushes}, expected {expected}")
        flushes.clear()
        video_bytes = list(range(dest, dest + size)) if dest and dest >= 0x05000000 else []
        if sorted(writes) != video_bytes:
            raise SystemExit(f"unexpected graphics writes {writes[:8]} for {dest}")
        writes.clear()
        if dest is not None:
            data = guard + payload[:size].ljust(32, b"\xA5") + guard
            if cpu.mem_read(dest - 4, len(data)) != data:
                raise SystemExit(f"graphics copy or guard mismatch at {dest:#x}")

    def palette(layer, extended, slot, offset, count, override):
        call("Display_InitLoadTarget")
        cpu.mem_write(TARGET + 16, struct.pack("<h2xH", offset, layer | extended << 4))
        cpu.mem_write(TARGET + 24, struct.pack("<I", (slot & 7) << 14))
        cpu.mem_write(TARGET + 32, struct.pack("<I", override))
        cpu.mem_write(MEMBER, struct.pack("<4sII", b"PALT", 44, count) + payload)
        cpu.mem_write(last, guard)
        sub = layer >= 5
        obj = layer in (4, 9)
        banks = [0] * 13
        dest = None
        if layer < 10 and offset >= 0 and slot >= 0:
            if extended:
                # Assign E or F on main, H or I on sub.
                index = (11 if sub else 7) + obj
                banks[index] = (128 if sub else 16) << obj
                base = (0x06898000 if sub else 0x06880000) + (0x8000 if sub else 0x10000) * obj
                dest = base + slot * 0x2000 + offset
            else:
                dest = 0x05000000 + sub * 0x400 + obj * 0x200 + offset
            cpu.mem_write(dest - 4, guard * 10)
        state = struct.pack("<13H", *banks)
        cpu.mem_write(masks, state)
        size = (override or count * 2) if offset >= 0 and slot >= 0 else 0
        check("palette result", call("Display_LoadPalette", TARGET, MEMBER), 0)
        expected = struct.pack("<I", size) if size else guard
        if cpu.mem_read(last, 4) != expected or cpu.mem_read(masks, len(state)) != state:
            raise SystemExit(f"last palette size or bank state on layer {layer}")
        verify(dest, size, [(MEMBER + 12, size)] if size else [])

    for layer in range(10):
        palette(layer, False, 2, 8, 16, 0)
        palette(layer, True, 0 if layer in (4, 9) else layer % 5, 12, 16, 8)
    for extended in (False, True):
        for slot, offset in ((-4, 0), (-1, 0), (0, -1), (0, -2)):
            palette(0, extended, slot, offset, 16, 0)
    palette(1, False, 0, 4, 0, 0)
    palette(1, False, 0, 4, 0, 12)
    palette(15, False, 0, 4, 16, 0)

    cpu.mem_write(MEMBER, payload)
    for layer in range(10):
        sub, bg = divmod(layer, 5)
        dest = None
        if bg < 4:
            # Give each BG a different screen block so a swapped call cannot pass.
            cpu.mem_write(0x04000008 + sub * 0x1000 + bg * 2, struct.pack("<H", (bg + 1) << 8))
            dest = 0x06000000 + sub * 0x200000 + (bg + 1) * 0x800 + 12
            cpu.mem_write(dest - 4, guard * 10)
        call("Display_CopyScreen", MEMBER, layer, 12, 16)
        verify(dest, 16, [(MEMBER, 16)])
    # Check the address cutoff on both sides, with BG0's screen block still at +0x800.
    dest = 0x06000800 + 0xFFFF0
    cpu.mem_write(dest - 4, guard * 10)
    call("Display_CopyScreen", MEMBER, 0, 0xFFFF0, 16)
    verify(dest, 16, [(MEMBER, 16)])
    for dest in (0x00100000, SCREEN):
        cpu.mem_write(dest - 4, guard * 10)
        call("Display_CopyScreen", MEMBER, 9, dest, 10)
        verify(dest, 10, [])
    # Give each BG a different character base as well as a different screen base.
    for sub in range(2):
        for bg in range(4):
            control = (bg + 1) << 8 | (bg + 1) << 2
            cpu.mem_write(0x04000008 + sub * 0x1000 + bg * 2, struct.pack("<H", control))

    def tiles(layer, mode, *, obj=False, skip=False, offset=12, size=32, table=5):
        target = bytearray(b"\xA5" * 40)
        struct.pack_into("<ii", target, 8, -1, offset)
        # Set both mode bits first so a partial clear cannot pass.
        struct.pack_into("<HH", target, 20, 0xCC70 | layer, 0x4000 | skip << 15)
        cpu.mem_write(TARGET, bytes(target))
        if obj:
            name = "Display_LoadObject"
            # +0x0B must not affect the byte stride. A partial entry rounds down.
            header = struct.pack("<4sIBBBBI6HI", b"OBJD", 32 + ((table + 3) & ~3) + size,
                                 mode, 0x89, 2, 0xFF, table, 1, 2, 0, 0, 0x183, 1, size)
            if table:
                struct.pack_into("<I", target, 4, MEMBER + 32)
                struct.pack_into("<HH", target, 18, table // 2, 0x9C10 | layer | (mode & 3) << 5)
                target[26] = (target[26] & 1) | 3 << 1
        else:
            name = "Display_LoadBackground"
            header = struct.pack("<4sIBBBBI4HI", b"BGDT", 28 + ((table + 3) & ~3) + size,
                                 mode, 0xFE, 1, 0, table, 0x183, 0x285, 1, 1, size)
            flags = 0xCD10 | layer | (mode & 3) << 5 | bool(mode) << 9
            struct.pack_into("<HH", target, 20, flags, 0x4000 | skip << 15 | 5 << 7 | 3)
        source = header + bytes(table) + b"\xEE" * (-table % 4)
        cpu.mem_write(MEMBER, source + payload)
        cpu.mem_write(last_tile, guard)
        sub, bg = divmod(layer, 5)
        dest = None
        enabled = size and offset != -1 and (obj or not skip)
        if enabled and layer < 10:
            if not obj and mode >= 10:
                if bg in (2, 3):
                    dest = 0x06000000 + sub * 0x200000 + (bg + 1) * 0x800 + offset
            elif bg == 4:
                dest = 0x06400000 + sub * 0x200000 + offset
            elif not obj or not sub:
                dest = 0x06000000 + sub * 0x200000 + (bg + 1) * 0x4000 + offset
        if dest is not None:
            cpu.mem_write(dest - 4, guard * 10)
        check(name, call(name, TARGET, MEMBER), 0)
        if cpu.mem_read(TARGET, 40) != target:
            raise SystemExit(f"{name} metadata on layer {layer}, mode {mode}")
        if cpu.mem_read(last_tile, 4) != (struct.pack("<I", size) if enabled else guard):
            raise SystemExit(f"{name} last tile size on layer {layer}")
        verify(dest, size, [(MEMBER + len(source), size)] if enabled else [])

    for layer in (*range(10), 15):
        tiles(layer, 9)
        tiles(layer, 10)
        tiles(layer, 0x21, obj=True, skip=True)
    for obj in (False, True):
        tiles(4, 0, obj=obj, offset=-1)
        tiles(4, 1, obj=obj, size=0)
        tiles(4, 1, obj=obj, table=0, size=16)
    tiles(0, 1, skip=True)
    cpu.hook_del(handle)
    cpu.hook_del(video)


def check_textures(cpu, addresses, call, textures):
    """Run both queues through the linked loader and GX CPU copies into banks A-E."""
    masks = addresses["data_0213e264"]
    banks = struct.pack("<8xHH14x", 15, 16)  # A-D for textures, E for palettes.
    lcdc = 0x06800000
    guard = b"\xA5" * 0x90000
    events = []

    def record(uc, pc, size, name):
        src = uc.reg_read(UC_ARM_REG_R0)
        if name == "DC_FlushRange":
            events.append((src - MEMBER, uc.reg_read(UC_ARM_REG_R1)))
        else:
            events.append(("free", src))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def verify(label, data, expected, trace):
        if events != trace:
            raise SystemExit(f"{label} flushes and releases {events}, expected {trace}")
        events.clear()
        if cpu.mem_read(masks, len(banks)) != banks or cpu.mem_read(MEMBER, len(data)) != data:
            raise SystemExit(f"{label} changed bank masks or source")
        actual = cpu.mem_read(lcdc, len(guard))
        if actual != expected:
            pos = next(i for i, (a, b) in enumerate(zip(actual, expected)) if a != b)
            raise SystemExit(f"{label} LCDC +{pos:#x}: got {actual[pos]}, expected {expected[pos]}")

    handles = [
        cpu.hook_add(UC_HOOK_CODE, record, name, begin=addresses[name], end=addresses[name])
        for name in ("DC_FlushRange", "File_Free")
    ]
    cpu.mem_write(masks, banks)
    # A longer header, an unknown block, and IMGE before PALT. Vary the walk bound.
    pixels = bytes(range(32))
    colors = bytes(range(64, 80))
    for count, tex, pal, size in (
        (0, 0, 0, 32), (2, 0, 0, 32), (3, -2, 0, 32), (3, 0, -2, 32),
        (3, -1, -1, 32), (3, 0, 0, 0), (3, 0, 0, 32),
    ):
        data = (ntbg.HEADER.pack(b"NTTX", 0xFEFF, 0x100, 112, 24, count) + bytes(8)
                + b"TEST\x08\0\0\0" + struct.pack("<4sI4BHHI", b"IMGE", 52, 3, 0, 0, 0, 8, 8, size)
                + pixels + struct.pack("<4sII", b"PALT", 28, size // 4) + colors)
        cpu.mem_write(MEMBER, data)
        cpu.mem_write(lcdc, guard)
        check("texture result", call("Display_LoadTexture", MEMBER, tex, pal), 0)
        expected = bytearray(guard)
        trace = []
        if count >= 2 and tex >= 0 and size:
            trace.append((52, 32))
            expected[:32] = pixels
        if count == 3 and pal >= 0 and size:
            trace.append((96, 16))
            expected[0x80000:0x80010] = colors
        verify(f"{count=} {tex=} {pal=} {size=}", data, expected, trace)

    # All compressed members are square. Use an 8x16 control at the two slot edges.
    data = (ntbg.HEADER.pack(b"NTTX", 0xFEFF, 0x100, 84, 16, 1)
            + struct.pack("<4sI4BHHI", b"IMGE", 68, 5, 0, 1, 0, 8, 16, 48) + pixels + colors)
    cpu.mem_write(MEMBER, data)
    for tex, index in ((0x1FFE0, 0x2FFF0), (0x40000, 0x30000)):
        cpu.mem_write(lcdc, guard)
        check("4x4 result", call("Display_LoadTexture", MEMBER, tex, -1), 0)
        expected = bytearray(guard)
        expected[tex:tex + 32] = pixels
        expected[index:index + 16] = colors
        verify(f"4x4 at {tex:#x}", data, expected, [(36, 48)])

    script = addresses["sScriptState"]
    request = script + 0x12B4
    slot = addresses["gDisplayTransfers"] + 3 * 0x24
    for label, data in textures:
        texture = nttx.layout(data)
        palette = ntbg.blocks(data)[b"PALT"][0] + 4
        colors = data[palette:palette + texture.colors * 2]
        pixels = data[texture.start:]
        cpu.mem_write(MEMBER, data)
        # Compare both descriptor destinations with the encoded 4x4 planes.
        for tex, pal, index in ((0x80, 0x20, 0x20040), (0x40100, 0x40, 0x30080)):
            cpu.mem_write(lcdc, guard)
            if tex == 0x80:
                cpu.mem_write(request, bytes(0x3C))
                cpu.mem_write(request + 0x24, struct.pack("<II12xI", tex, pal, MEMBER))
                cpu.mem_write(script + 0x3474, struct.pack("<HH", 1, 0))
                check("apply texture", call("ScriptLoad_RunNext", 2), 1)
                if cpu.mem_read(script + 0x3474, 4) != struct.pack("<HH", 1, 1):
                    raise SystemExit(f"{label} script queue did not advance")
                handle = request + 0x38
            else:
                cpu.mem_write(slot, struct.pack("<9I", 0, MEMBER, 0, tex, pal, 0, 0, 0, 0))
                cpu.mem_write(TARGET, struct.pack("<II", 3, 7))
                check("transfer texture", call("Display_RunNextTransfer", TARGET, TARGET + 4), 1)
                if cpu.mem_read(TARGET, 8) != struct.pack("<II", 4, 7):
                    raise SystemExit(f"{label} wrong transfer cursor or texture count")
                handle = slot + 4
            if cpu.mem_read(handle, 4) != bytes(4):
                raise SystemExit(f"{label} retained texture handle")
            expected = bytearray(guard)
            expected[0x80000 + pal:0x80000 + pal + len(colors)] = colors
            split = len(pixels)
            if texture.mode == nttx.BLOCK4X4:
                split = len(pixels) * 2 // 3
                expected[index:index + len(pixels) - split] = pixels[split:]
            expected[tex:tex + split] = pixels[:split]
            verify(f"{label} at {tex:#x}", data, expected,
                   [(palette, len(colors)), (texture.start, len(pixels)), ("free", MEMBER)])
    for handle in handles:
        cpu.hook_del(handle)


def check_tile_clear(cpu, call):
    """Check pixels independently of the loader's two-pixel step and edge masks."""
    initial = b"\xFF" * (4096 + 8)
    # The first two calls reproduce the rectangles used by overlay 8.
    for x, y, width, height, cleared in (
        (232, 6, 24, 10, 24), (232, 18, 24, 12, 24),
        (6, 7, 3, 2, 4), (7, 7, 5, 2, 4), (7, 7, 2, 2, 1),
        (7, 7, 1, 1, 1), (6, 7, 0, 2, 0), (6, 7, 4, 0, 0),
    ):
        cpu.mem_write(MEMBER - 4, initial)
        cpu.mem_write(STACK, struct.pack("<I", height))
        call("Display_Clear4bppRect", MEMBER, x, y, width)
        expected = bytearray(initial)
        for row in range(y, y + height):
            for col in range(x, x + cleared):
                tile = (row // 8) * 32 + col // 8
                pixel = (row % 8) * 8 + col % 8
                expected[4 + tile * 32 + pixel // 2] &= 0x0F if pixel % 2 else 0xF0
        if cpu.mem_read(MEMBER - 4, len(initial)) != expected:
            raise SystemExit(f"4bpp clear at {x},{y} with size {width}x{height}")


def check_expansion(cpu, call, transfers):
    """Run the alternate block walk through both tile writers and the regular fallback."""
    screen = 0x06000800
    cpu.mem_write(0x04000000, bytes(4))
    cpu.mem_write(0x04000008, struct.pack("<H", (1 << 8) | (1 << 2)))
    # All palettes, both flips, tile 0 with flags, the maximum index and a repeated tile.
    entries = [(i << 12) | ((i % 4) << 10) | (i + 1) for i in range(16)] + [0xBC00, 0xF7FF, 0x3401, 0]
    width, height = 10, 2
    grid = struct.pack("<20H", *entries)
    pixels = bytes(range(256)) * 128
    block = (struct.pack("<4sIBBHI4HI", b"BGDT", 28 + len(grid) + len(pixels), 0, 0, 2,
                         len(grid), width, height, 32, 32, len(pixels)) + grid + pixels)
    data = ntbg.HEADER.pack(b"NTBG", 0xFEFF, 0x100, 16 + len(block), 16, 1) + block
    offset = 128

    for layer, x, y, base in ((0, 3, 5, 0x06004000), (4, 0, 0, 0x06400000)):
        for skip in (0, 1):
            label = f"expand layer {layer}, skip {skip}"
            call("Display_InitLoadTarget")
            cpu.mem_write(MEMBER, data)
            cpu.mem_write(TARGET, struct.pack("<I4xiIh2xH", MEMBER, -1 if layer else 0, offset, 1537, layer))
            cpu.mem_write(TARGET + 24, struct.pack("<I2xH", x | y << 7, 1 | skip << 1))
            dest = base + offset
            expected = bytearray(b"\xA5" * (65536 + 8))
            rows = bytearray(b"\x5A" * 2048)
            cpu.mem_write(dest - 4, bytes(expected))
            cpu.mem_write(screen, bytes(rows))
            transfers.clear()
            check(label, call("Display_LoadGraphics"), 0)
            if transfers or cpu.mem_read(MEMBER, len(data)) != data[:24] + b"\x01" + data[25:]:
                raise SystemExit(f"{label} unexpected transfer or BGDT mutation")
            check(label + " skipTiles", cpu.mem_read(TARGET + 23, 1)[0] >> 7, 1)
            for i, entry in enumerate(entries):
                tile = entry & 1023
                if layer == 0:
                    row, col = divmod(i, width)
                    value = (entry + offset // 64 + 0x3000) & 0xFFFF
                    if tile or not skip:
                        value = (value & 0xFFF) | 0x3000
                    struct.pack_into("<H", rows, 2 * ((y + row) * 32 + x + col), value)
                if skip and tile == 0:
                    continue
                start = 4 + 64 * tile
                for j in range(64):
                    byte = pixels[tile * 32 + j // 2]
                    color = byte >> (4 * (j % 2)) & 15
                    expected[start + j] = 16 * (entry >> 12) + color if color else 0
            for name, addr, buf in (("tiles", dest - 4, expected), ("map", screen, rows)):
                actual = cpu.mem_read(addr, len(buf))
                if actual != buf:
                    pos = next(i for i, (a, b) in enumerate(zip(actual, buf)) if a != b)
                    raise SystemExit(f"{label} {name} +{pos:#x}: got {actual[pos]}, expected {buf[pos]}")

    # A larger byte count per tile keeps the original mode and invokes the ordinary GX copy.
    for size in (33, 64):
        block = struct.pack("<4sIBBHI4HI", b"BGDT", 28 + size, 1, 0, 2, 0, 1, 1, 1, 1, size)
        data = ntbg.HEADER.pack(b"NTBG", 0xFEFF, 0x100, 16 + 28 + size, 16, 1) + block + pixels[:size]
        call("Display_InitLoadTarget")
        cpu.mem_write(MEMBER, data)
        cpu.mem_write(TARGET, struct.pack("<I4xi", MEMBER, -1))
        cpu.mem_write(TARGET + 30, b"\x01")
        transfers.clear()
        check("expanded fallback", call("Display_LoadGraphics"), 0)
        if transfers != [("GX_LoadBG0Char", 44, size)] or cpu.mem_read(MEMBER, len(data)) != data:
            raise SystemExit(f"alternate BGDT fallback {size}: {transfers}")
        check("fallback skipTiles", cpu.mem_read(TARGET + 23, 1)[0] >> 7, 0)


def check_background_maps(cpu, addresses, call, heap):
    """Trace each BGDT copy and verify the resulting map, including overwritten rows."""
    screen = 0x06000800
    cpu.mem_write(0x04000008, struct.pack("<H", 1 << 8))
    # Exercise signed coordinates on both sides of the screen boundary.
    for width, height in ((32, 32), (64, 32), (32, 64), (64, 64),
                          (31, 31), (33, 32), (32, 33), (33, 33)):
        cpu.mem_write(TARGET + 0x1C, bytes((width, height, 0, 0)))
        for x in (-1, 0, 31, 32, 63):
            for y in (-1, 0, 31, 32, 63):
                block = int(width > 32 and x >= 32)
                if height > 32 and y >= 32:
                    block += 2 if width > 32 else 1
                check("screen block", call("Display_GetScreenBlockOffset", TARGET, x, y), block * 0x800)

    copies = []

    def observe(uc, pc, size, data):
        copies.append(tuple(uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_R3)))

    def draw(width, height, x, y, *, crop=None, mode=0, stride=2, tiles=0, palette=0,
             packed=False, ram=False, empty=False):
        count = width * height
        # The odd byte-map case supplies a padding halfword for the last pair.
        entries = [(0x3FC + i * 7) & 0xFFFF for i in range(count + (count % 2 if packed else 0))]
        if stride == 4:
            entries = [v | ((i % 4) << 26) for i, v in enumerate(entries)]
        payload = b"".join(v.to_bytes(stride, "little") for v in entries)
        block = struct.pack("<4sIBBHI4HI", b"BGDT", 28 + len(payload), mode, 0xFF, stride,
                            0 if empty else count * stride, width, height, 1, 1, 0) + payload
        cpu.mem_write(MEMBER, block)
        target = bytearray(40)
        struct.pack_into("<IIh", target, 8, SCREEN if ram else 0, tiles, palette)
        struct.pack_into("<HII", target, 22, int(crop is not None) << 14,
                         x | y << 7 | int(packed) << 26, 0x4040)
        if crop:
            target[36:] = bytes(crop)
        cpu.mem_write(TARGET, bytes(target))
        dest = SCREEN if ram else screen
        expected = bytearray(b"\xA5" * (0x2000 + 8))
        cpu.mem_write(dest - 4, bytes(expected))
        cpu.mem_write(SCRATCH - 4, bytes(expected))
        heap.clear()
        copies.clear()
        call("Display_LoadBackground", TARGET, MEMBER)
        left, top, right, bottom = crop or (0, 0, width, height)
        base = tiles // (64 if mode else 32)
        bank = palette // (512 if mode else 32)
        unit = 1 if packed else 2
        src = SCRATCH if packed or stride == 4 or base or palette else MEMBER + 28
        expected_copies = []
        regions = 0

        def region(first, last, start, end, offset):
            nonlocal regions
            regions += 1
            for row in range(start, end):
                pos = offset + (row - start) * (64 if packed else 32 * unit)
                expected_copies.append((src + (row * width + first) * unit,
                                        (SCREEN if ram else 0) + pos, (last - first) * unit))
                for col in range(first, last):
                    value = entries[row * width + col]
                    if packed:
                        expected[4 + pos] = (base + value) & 255
                    else:
                        index = ((base + value) & 1023) | (value >> 16) if stride == 4 else base + value
                        struct.pack_into("<H", expected, 4 + pos, (index + bank * 4096) & 0xFFFF)
                    pos += unit

        if not empty:
            if x >= 32 or y >= 32:
                block_id = 2 * (y // 32) + x // 32
                region(left, right, top, bottom, block_id * 2048 + (y % 32) * 64 + (x % 32) * 2)
            else:
                split_x, split_y = (left + 32 - x, top + 32 - y) if crop else (width + 1, height + 1)
                region(left, min(right, split_x), top, min(bottom, split_y), y * 64 + x * unit)
                if right >= split_x:
                    region(split_x, right, top, min(bottom, split_y), 2048 + y * 64)
                if bottom >= split_y:
                    # The lower-left slice at 0x0201BC0E clears X and keeps the original Y.
                    region(left, min(right, split_x), split_y, bottom, 4096 + y * 64)
                    if right >= split_x:
                        region(split_x, right, split_y, bottom, 6144)
            if not crop and width == 32:
                expected_copies = [(src, SCREEN if ram else 0, width * height * 2)]
        if copies != expected_copies or heap != ["alloc", "free"] * regions:
            raise SystemExit(f"BGDT {x},{y} copies {copies}, expected {expected_copies}, heap {heap}")
        actual = cpu.mem_read(dest - 4, len(expected))
        if actual != expected:
            pos = next(i for i, (a, b) in enumerate(zip(actual, expected)) if a != b)
            raise SystemExit(f"BGDT {width}x{height} at {x},{y}, crop {crop}, byte {pos - 4}: "
                             f"got {actual[pos]}, expected {expected[pos]}, copies {copies[:6]}")
        for pos in (SCRATCH - 4, SCRATCH + 0x2000):
            if cpu.mem_read(pos, 4) != b"\xA5" * 4:
                raise SystemExit("BGDT scratch buffer overrun")
        if cpu.mem_read(MEMBER, len(block)) != block or cpu.mem_read(TARGET + 36, 4) != target[36:]:
            raise SystemExit("BGDT modified source or caller crop")

    pc = addresses["Display_CopyScreen"]
    handle = cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)
    try:
        for ram in (False, True):
            draw(32, 3, 0, 0, ram=ram)
            draw(5, 2, 1, 2, ram=ram, palette=32)
            draw(5, 2, 1, 2, ram=ram, tiles=32)
            draw(7, 4, 2, 1, ram=ram, tiles=95, palette=63)
            draw(7, 4, 2, 1, ram=ram, mode=1, tiles=191, palette=1023)
            draw(7, 4, 2, 1, ram=ram, stride=4, tiles=160, palette=64)
            draw(7, 3, 2, 1, ram=ram, packed=True, crop=(2, 0, 6, 3), tiles=160)
            draw(6, 3, 0, 0, ram=ram, empty=True)
        for x, y in ((1, 2), (27, 2), (2, 28), (27, 28), (31, 2), (2, 31),
                     (31, 29), (31, 30), (31, 31), (32, 32), (44, 49)):
            draw(8, 6, x, y, crop=(1, 1, 6, 5))
    finally:
        cpu.hook_del(handle)


def run(root: Path, image: Path, *, all_blocks=False) -> None:
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|data|bss)\s+(\w+)\s", symbols, re.MULTILINE
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    transfers = []
    heap = []

    def hook(uc, pc, size, name):
        first, second, third = (
            uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)
        )
        result = 0
        if name == "Heap_Alloc":
            check("map scratch size", first, 0x2000)
            check("map scratch alignment", second, 4)
            check("map scratch group", third, 0)
            heap.append("alloc")
            result = SCRATCH
        elif name == "Heap_Free":
            check("map scratch release", first, SCRATCH)
            heap.append("free")
        elif name != "DC_FlushRange":  # Cache maintenance.
            check("transfer offset", second, 0)
            transfers.append((name, first - MEMBER, third))
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def call(name, arg=TARGET, key=0, dest=0, size=0):
        cpu.reg_write(UC_ARM_REG_R0, arg)
        cpu.reg_write(UC_ARM_REG_R1, key)
        cpu.reg_write(UC_ARM_REG_R2, dest)
        cpu.reg_write(UC_ARM_REG_R3, size)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name] | 1, RETURN, count=100000)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    check_dispatch(cpu, addresses, call)
    check_transfers(cpu, addresses, call)
    check_tile_clear(cpu, call)
    handles = []
    for name in (
        "Heap_Alloc",
        "Heap_Free",
        "DC_FlushRange",
        "GX_LoadBGPltt",
        "GX_LoadOBJ",
        "GX_LoadBG0Char",
    ):
        handles.append(cpu.hook_add(UC_HOOK_CODE, hook, name, begin=addresses[name], end=addresses[name]))

    check_background_maps(cpu, addresses, call, heap)
    check_expansion(cpu, call, transfers)
    check_lookup(cpu, call)
    counts = Counter()
    objects = 0
    textures = []
    for path, archive in pac.nitrofs_files(image.read_bytes()).items():
        if not path.endswith(".pac"):
            continue
        for name, data in pac.parse_pac(archive):
            suffix = Path(name).suffix
            plain = suffix in pac.PLAIN_GRAPHICS
            if not plain and not (all_blocks and suffix in (".lz5bg", ".lz5tx")):
                continue
            label = f"{path}/{name}"
            if plain:
                if not data.startswith(pac.PLAIN_GRAPHICS[suffix]) or len(data) > SCRATCH - MEMBER:
                    raise SystemExit(f"{label}: invalid plain graphics member")
            else:
                data = ntbg.decode(data)
            if len(data) > STACK - MEMBER:
                raise SystemExit(f"{label}: graphics member exceeds test workspace")
            cpu.mem_write(MEMBER, data)
            parts = check_member(data, label, call)
            if suffix == ".lz5tx":
                textures.append((label, data))
            if b"OBJD" in parts:
                check_object(cpu, call, transfers, data, parts[b"OBJD"], label)
                objects += 1
            counts[suffix] += 1
            if not plain:
                continue
            transfers.clear()
            heap.clear()
            call("Display_InitLoadTarget")
            cpu.mem_write(TARGET, struct.pack("<I", MEMBER))
            # An absolute target selects the RAM copy path for map rows.
            cpu.mem_write(TARGET + 8, struct.pack("<I", SCREEN))
            screen = bytearray(b"\xa5" * 2048)
            cpu.mem_write(SCREEN, bytes(screen))
            expected = [("GX_LoadBGPltt", 28, len(ntbg.color_offsets(data)) * 2)]
            if suffix == ".5bg":
                grid = bgmap.layout(data)
                if grid is None or grid.width > 32 or grid.height > 32:
                    raise SystemExit(f"{label}: expected a single screen map")
                expected.append(
                    ("GX_LoadBG0Char", grid.tile_start, grid.tiles * grid.depth * 8)
                )
                for y in range(grid.height):
                    size = grid.width * 2
                    start = grid.start + size * y
                    screen[64 * y : 64 * y + size] = data[start : start + size]
            call("Display_LoadGraphics")
            if transfers != expected or heap != (
                ["alloc", "free"] if suffix == ".5bg" else []
            ):
                raise SystemExit(
                    f"{label}: {transfers}, expected {expected}, heap {heap}"
                )
            if cpu.mem_read(SCREEN, len(screen)) != screen:
                raise SystemExit(f"{label}: map bytes or row padding differ")
    for handle in handles:
        cpu.hook_del(handle)
    check_textures(cpu, addresses, call, textures)
    check("plain backgrounds", counts[".5bg"], 9)
    check("standalone palettes", counts[".5pl"], 7)
    if all_blocks:
        check("object loads", objects, 555)
        check("compressed backgrounds and objects", counts[".lz5bg"], 4444)
        check("compressed textures", counts[".lz5tx"], 49)
    print(f"{root} OK: 4 dispatch, 31 palette, 13 screen and 40 tile cases, 8 clears, "
          f"200 block offsets, 27 map cases, 6 alternate loads, {objects} object loads, "
          f"9 texture controls, {len(textures)} textures through both queues, {sum(counts.values())} block layouts, "
          "9 background maps and tile transfers, 16 palette transfers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+", help="BYYP build directories")
    parser.add_argument("--rom", type=Path, help="read graphics from this ROM")
    parser.add_argument("--all-blocks", action="store_true", help="also check compressed NTBG and NTTX members")
    args = parser.parse_args()
    for link in args.links:
        run(link, args.rom or link / "yugioh2011_eur.nds", all_blocks=args.all_blocks)
