#!/usr/bin/env python3
"""Exercise the ARM9 graphics loader and optionally check block access across all PACs."""

import argparse
import re
import struct
from collections import Counter
from pathlib import Path

import bgmap
import ntbg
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


def check_transfers(cpu, addresses, call):
    """Run the GX CPU copies with separate palette banks and screen bases."""
    for start, size in (
        (0x000FF000, 0x2000), (0x04000000, 0x2000), (0x05000000, 0x1000),
        (0x06000000, 0x101000), (0x06200000, 0x20000), (0x06800000, 0xA4000),
    ):
        cpu.mem_map(start, size)
    masks = addresses["data_0213e264"]
    last = addresses["gLastPaletteSize"]
    cpu.mem_write(addresses["gGxDmaChannel"], b"\xFF" * 4)
    payload = bytes(range(1, 33))
    guard = b"\xA5" * 4
    flushes = []
    writes = []

    def flush(uc, pc, size, data):
        if uc.reg_read(UC_ARM_REG_R0) == MEMBER + 12:
            check("size before flush", int.from_bytes(uc.mem_read(last, 4), "little"), uc.reg_read(UC_ARM_REG_R1))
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
    cpu.hook_del(handle)
    cpu.hook_del(video)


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
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name] | 1, RETURN, count=100000)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    check_transfers(cpu, addresses, call)
    for name in (
        "Heap_Alloc",
        "Heap_Free",
        "DC_FlushRange",
        "GX_LoadBGPltt",
        "func_02083668",
    ):
        cpu.hook_add(
            UC_HOOK_CODE, hook, name, begin=addresses[name], end=addresses[name]
        )

    check_lookup(cpu, call)
    counts = Counter()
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
            if len(data) > 0x023F0000 - MEMBER:
                raise SystemExit(f"{label}: graphics member exceeds test workspace")
            cpu.mem_write(MEMBER, data)
            check_member(data, label, call)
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
                    ("func_02083668", grid.tile_start, grid.tiles * grid.depth * 8)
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
    check("plain backgrounds", counts[".5bg"], 9)
    check("standalone palettes", counts[".5pl"], 7)
    if all_blocks:
        check("compressed backgrounds and objects", counts[".lz5bg"], 4444)
        check("compressed textures", counts[".lz5tx"], 49)
    print(f"{root} OK: 31 palette and 13 screen cases, {sum(counts.values())} block layouts, "
          "9 background maps and tile transfers, 16 palette transfers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+", help="BYYP build directories")
    parser.add_argument("--rom", type=Path, help="read graphics from this ROM")
    parser.add_argument("--all-blocks", action="store_true", help="also check compressed NTBG and NTTX members")
    args = parser.parse_args()
    for link in args.links:
        run(link, args.rom or link / "yugioh2011_eur.nds", all_blocks=args.all_blocks)
