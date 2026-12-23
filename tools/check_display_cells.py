"""Exercise BYYP's linked tile copier, cell player and sprite lists under Unicorn."""

import argparse
import re
import struct
from pathlib import Path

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

SOURCE = 0x02300000
DEST = 0x02301000
SCRATCH = 0x02302000
BUFFER = 0x02303000
CELL = 0x02305000
ATTRS = 0x02306000
STACK = 0x023F0000
RETURN = 0x023F8000
VRAM = 0x06400000
ARGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)


def expect(label, actual, expected):
    if actual != expected:
        raise SystemExit(f"{label}: got {actual!r}, expected {expected!r}")


class Machine:
    def __init__(self, root):
        symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
        self.addr = {
            name: int(address, 16)
            for address, name in re.findall(
                r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|data|bss)\s+(\w+)\s", symbols, re.MULTILINE
            )
        }
        cpu = self.cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        cpu.mem_map(0x02000000, 0x400000)
        cpu.mem_map(VRAM, 0x10000)
        cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
        cpu.mem_write(self.addr["func_ov003_02141700"], (root / "build/arm9_ov003.bin").read_bytes())
        self.events = []
        self.flags = 0
        self.allocation = SCRATCH
        for name in ("Heap_Alloc", "Heap_Free", "MI_CpuFill8", "func_ov003_0224bc40", "Display_CopyTileRect"):
            pc = self.addr[name]
            cpu.hook_add(UC_HOOK_CODE, self.hook, name, begin=pc, end=pc)

    def hook(self, cpu, pc, size, name):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        if name == "Display_CopyTileRect":
            stack = cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 36)
            self.events.append(("copy", *args, *struct.unpack("<9I", stack)))
            return
        if name == "MI_CpuFill8":
            self.events.append(("clear", *args[:3]))
            return
        if name == "Heap_Alloc":
            self.events.append(("alloc", *args[:3]))
            result = self.allocation
        elif name == "Heap_Free":
            self.events.append(("free", args[0]))
            result = 0
        else:
            self.events.append(("query", *args[:3]))
            result = self.flags
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def call(self, name, *args, thumb=True):
        cpu = self.cpu
        for reg, value in zip(ARGS, args):
            cpu.reg_write(reg, value)
        if len(args) > 4:
            cpu.mem_write(STACK, struct.pack(f"<{len(args) - 4}I", *args[4:]))
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(self.addr[name] | int(thumb), RETURN, count=200000)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        check(f"{name} stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        return cpu.reg_read(UC_ARM_REG_R0)


def paint(dst, src, bits, columns, x, y, width, height, replace=0, color=0):
    """Model the result by absolute pixel coordinates, including BYYP's partial left edge."""
    writes = []
    per_word = 16 // bits
    mask = (1 << bits) - 1
    for row in range(height):
        pixels = int.from_bytes(src[row * bits:(row + 1) * bits], "little")
        for word in range(x // per_word, (x + width - 1) // per_word + 1):
            left = word * per_word
            if left >= columns * 8:
                break
            tile = (y + row) // 8 * columns + left // 8
            offset = (tile * 8 + (y + row) % 8) * bits + left % 8 * bits // 8
            value, = struct.unpack_from("<H", dst, offset)
            for slot in range(per_word):
                px = left + slot
                if px >= x + width:
                    continue
                if px < x:
                    # In 4bpp the mask uses the tile-relative nibble in a 16-bit read.
                    if bits == 8 or (x % 8 in (1, 3) and px == x - 1):
                        continue
                    index = 0
                else:
                    index = pixels >> ((px - x) * bits) & mask
                    if bits == 4 and replace and index == replace:
                        index = color
                shift = slot * bits
                value = (value & ~(mask << shift)) | index << shift
            struct.pack_into("<H", dst, offset, value)
            writes.append((offset, 2, value))
    return writes


def rectangles(m):
    cpu = m.cpu
    shifts = cpu.mem_read(m.addr["sPixelShifts"], 16)
    expect("pixel shifts", struct.unpack("<4I", shifts), (0, 4, 8, 12))
    src = bytes((0x03 + i * 29) & 255 for i in range(64))
    cpu.mem_write(SOURCE, src)
    initial = bytes((0xAB + i * 7) & 255 for i in range(512))
    writes = []

    def store(cpu, access, addr, size, value, user):
        writes.append((addr - DEST, size, value))

    handle = cpu.hook_add(UC_HOOK_MEM_WRITE, store, begin=DEST - 4, end=DEST + len(initial) + 3)
    cases = 0
    for mode in (0, 1):
        for x in (*range(8), *range(16, 24)):
            for width in range(1, 9):
                height = 2
                replace = 3 if x % 2 else 0
                args = (mode, SOURCE, 1, 1, DEST, 3, 2, x, 7, width, height, replace, 11)
                expected = bytearray(initial)
                stores = paint(expected, src, 8 if mode else 4, 3, x, 7, width, height, replace, 11)
                size = 2 * ((width + 2) // 2 if mode else (width + 6) // 4)
                cpu.mem_write(DEST, initial)
                cpu.mem_write(SCRATCH - 4, b"\xBD" * (size + 8))
                writes.clear()
                m.events.clear()
                m.call("Display_CopyTileRect", *args)
                label = f"{mode=} {x=} {width=}"
                expect(label, m.events, [
                    ("copy", *args), ("alloc", size, 4, 0),
                    *[("clear", SCRATCH, 0, size)] * height, ("free", SCRATCH),
                ])
                expect(label, writes, stores)
                expect(label, cpu.mem_read(DEST, len(initial)), expected)
                for guard in (SCRATCH - 4, SCRATCH + size):
                    expect(label, cpu.mem_read(guard, 4), b"\xBD" * 4)
                cases += 1
        writes.clear()
        m.events.clear()
        m.call("Display_CopyTileRect", mode, SOURCE, 1, 1, DEST, 3, 2, 0, 0, 8, 0, 0, 0)
        expect("empty height", writes, [])
        expect("empty height heap", m.events[1:], [("alloc", 10 if mode else 6, 4, 0), ("free", SCRATCH)])
        cases += 1
    cpu.hook_del(handle)
    return cases


def indicators(m):
    """Run the ARM caller through both optional copies using a single OBJD block."""
    cpu = m.cpu
    target = VRAM + 0x400
    tiles = bytes((i * 13 + i // 32) & 255 for i in range(18 * 32))
    header = struct.pack("<4sHHIHH", b"NTBG", 0xFEFF, 0x100, 0x30 + len(tiles), 16, 1)
    cpu.mem_write(SOURCE - 0x30, header)
    cpu.mem_write(SOURCE - 0x20, struct.pack("<4sI", b"OBJD", 32 + len(tiles)) + bytes(24) + tiles)
    cpu.mem_write(m.addr["data_ov003_022943f8"] + 0x1B4, struct.pack("<I", SOURCE - 0x30))
    cpu.mem_write(m.addr["data_ov003_02299114"] + 4, struct.pack("<I", 1))
    for flags in (0, 4, 8, 12, None):
        m.events.clear()
        m.flags = flags
        cpu.mem_write(CELL + 10, struct.pack("<H", int(flags is not None)))
        cpu.mem_write(DEST, struct.pack("<I", target - VRAM))
        cpu.mem_write(target - 4, b"\x99" * 136)
        m.call("func_ov003_021509d4", CELL, DEST, thumb=False)
        if flags is None:
            expect("other side", m.events, [])
            expect("reset offset", cpu.mem_read(DEST, 4), bytes(4))
            expect("unchanged VRAM", cpu.mem_read(target - 4, 136), b"\x99" * 136)
            continue
        expected = bytearray(128)
        calls = [("query", 1, 14, 0)]
        for bit, tile, x in ((8, 15, 4), (4, 17, 12)):
            if flags & bit:
                calls.append(("copy", 0, SOURCE + tile * 32, 1, 1, target, 4, 4, x, 0, 8, 8, 0, 0))
                paint(expected, tiles[tile * 32:], 4, 4, x, 0, 8, 8)
        expect("overlay arguments", [e for e in m.events if e[0] in ("query", "copy")], calls)
        expect("indicator tiles", cpu.mem_read(target - 4, 136), b"\x99" * 4 + expected + b"\x99" * 4)


def animation(m):
    cpu = m.cpu
    bank, seq, frames, indices, cells = (SOURCE + i * 0x40 for i in range(5))
    cpu.mem_write(bank, struct.pack("<HHI", 1, 2, seq))
    cpu.mem_write(seq, struct.pack("<HHIII", 2, 0, 0x10000, 1, frames))
    cpu.mem_write(frames, struct.pack("<IHHIHH", indices, 2, 0, indices + 2, 2, 0))
    cpu.mem_write(indices, struct.pack("<HH", 0, 1))
    cpu.mem_write(cells, struct.pack("<HHI", 2, 0, CELL))
    cpu.mem_write(CELL, struct.pack("<HHIHHI", 1, 0, ATTRS, 1, 0, ATTRS + 6))
    cpu.mem_write(SCRATCH, b"\xBC" * 0x5C)
    m.events.clear()
    check("sequence past end", m.call("NNS_G2dGetAnimSequenceByIdx", bank, 1, thumb=False), 0)
    m.call("Display_AllocCellAnimations", bank, cells, DEST)
    expect("animation allocation", m.events, [("alloc", 0x58, 4, 0)])
    expect("animation address", cpu.mem_read(DEST, 4), struct.pack("<I", SCRATCH))

    expect("animation guard", cpu.mem_read(SCRATCH + 0x58, 4), b"\xBC" * 4)

    def state(frame, active, time):
        check("active", m.call("Display_IsCellAnimationActive", SCRATCH), active)
        check("frame count", m.call("Display_GetCellFrameCount", SCRATCH), 2)
        words = struct.unpack("<15I", cpu.mem_read(SCRATCH, 0x3C))
        expect("frame pointers", words[:2], (frames + frame * 8,) * 2)
        check("frame time", words[4], time)
        check("sequence", words[7], seq)
        expect("cell and bank", words[12:], (CELL + frame * 8, cells, 0xFFFFFFFF))

    state(0, 1, 0)
    m.call("Display_SetCellFrameTime", SCRATCH, 0x400)
    m.call("Display_SetCellFrame", SCRATCH, 2)
    state(0, 1, 0x400)
    m.call("Display_SetCellFrame", SCRATCH, 1)
    state(1, 1, 0)
    for active in (0, 1):
        m.call("Display_SetCellAnimationActive", SCRATCH, active)
        m.call("NNS_G2dTickCellAnimation", SCRATCH, 0x1000, thumb=False)
        state(1, active, active * 0x1000)


def sprites(m):
    cpu = m.cpu
    check("unknown display", m.call("Display_GetObjectLayer", 3), 0)
    for display, layer, mapping in ((1, 4, 0), (2, 9, 2)):
        check("OBJ layer", m.call("Display_GetObjectLayer", display), layer)
        m.call("Display_SetTargetValue", layer, mapping)
    for display, mapping in ((1, 0), (2, 2)):
        m.events.clear()
        m.allocation = BUFFER + (display - 1) * 0x1000
        buffer = m.allocation
        m.call("Display_AllocBuffers", display)
        expect("display allocation", m.events, [("alloc", 0xA4C, 4, 1)])
        for count, palette, mode, mosaic in ((3, 511, 2, 1), (128, 512, 0, 0), (129, 1536, 1, 1)):
            m.call("Display_ClearSprites", display)
            staging = m.addr["gCellObjects"]
            cpu.mem_write(staging, b"\xCD" * 1024)
            cpu.mem_write(buffer + 0x400, b"\xAB" * 1536)
            cpu.mem_write(CELL, struct.pack("<HHI", count, 0, ATTRS))
            objects = [(0x1C00 | i, 0x4000 | i, 0xFFFF - i) for i in range(count)]
            cpu.mem_write(ATTRS, b"".join(struct.pack("<HHH", *obj) for obj in objects))
            bucket, priority, offset = 13, 2, 0x1E0
            result = m.call("Display_DrawCell", display, CELL, 0, 0, 0, 0, bucket, priority,
                            offset, palette, mode, mosaic)
            used = min(count, 128)
            check("returned head", result, buffer + 0x400 + 12 * (used - 1))
            heads = struct.unpack("<H32h", cpu.mem_read(buffer + 0xA00, 66))
            expected = [-1] * 32
            expected[bucket] = used - 1
            expect("sprite count and heads", heads, (used, *expected))
            bank = palette // (32 if palette < 512 else 512)
            for i, (a, b, c) in enumerate(objects[:used]):
                expect("staged object", struct.unpack("<4H", cpu.mem_read(staging + i * 8, 8)),
                       (a, b, c, 0xCDCD))
                attr0 = (a & ~0x1C00) | mode << 10 | mosaic << 12
                tile = (c + (offset >> (5 + mapping))) & 1023
                attr2 = tile | priority << 10 | (((c >> 12) + bank) & 15) << 12
                sprite = struct.unpack("<4HhH", cpu.mem_read(result - i * 12, 12))
                expect("linked object", sprite, (attr0, b, attr2, 0xABAB, used - i - 2, 0xABAB))
        m.call("Display_FreeBuffer", display)
        expect("release buffer", m.events[-1], ("free", buffer))


def run(root):
    m = Machine(root)
    cases = rectangles(m)
    indicators(m)
    animation(m)
    sprites(m)
    print(f"{root}: {cases} rectangles, 5 overlay paths, cell animation and 6 sprite lists OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    for link in parser.parse_args().links:
        run(link)
