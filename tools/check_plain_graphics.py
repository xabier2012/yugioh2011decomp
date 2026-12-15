#!/usr/bin/env python3
"""Feed the uncompressed BYYP backgrounds and palettes to the ARM9 graphics loader."""

import argparse
import re
import struct
from collections import Counter
from pathlib import Path

import bgmap
import ntbg
import pac
from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

TARGET = 0x02200000
MEMBER = 0x02210000
SCRATCH = 0x02220000
SCREEN = 0x02230000
RETURN = 0x023F8000


def run(root: Path, image: Path) -> None:
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.text\s+(\w+)\s", symbols, re.MULTILINE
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
        elif name != "func_02051b18":  # Cache maintenance.
            check("transfer offset", second, 0)
            transfers.append((name, first - MEMBER, third))
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in (
        "Heap_Alloc",
        "Heap_Free",
        "func_02051b18",
        "func_02083250",
        "func_02083668",
    ):
        cpu.hook_add(
            UC_HOOK_CODE, hook, name, begin=addresses[name], end=addresses[name]
        )

    def call(name):
        cpu.reg_write(UC_ARM_REG_R0, TARGET)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name] | 1, RETURN, count=100000)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)

    counts = Counter()
    for path, archive in pac.nitrofs_files(image.read_bytes()).items():
        if not path.endswith(".pac"):
            continue
        for name, data in pac.parse_pac(archive):
            suffix = Path(name).suffix
            if suffix not in pac.PLAIN_GRAPHICS:
                continue
            label = f"{path}/{name}"
            if (
                not data.startswith(pac.PLAIN_GRAPHICS[suffix])
                or len(data) > SCRATCH - MEMBER
            ):
                raise SystemExit(f"{label}: invalid plain graphics member")
            counts[suffix] += 1
            transfers.clear()
            heap.clear()
            cpu.mem_write(MEMBER, data)
            call("Display_InitLoadTarget")
            cpu.mem_write(TARGET, struct.pack("<I", MEMBER))
            # An absolute target selects the RAM copy path for map rows.
            cpu.mem_write(TARGET + 8, struct.pack("<I", SCREEN))
            screen = bytearray(b"\xa5" * 2048)
            cpu.mem_write(SCREEN, bytes(screen))
            expected = [("func_02083250", 28, len(ntbg.color_offsets(data)) * 2)]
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
    print(f"{root} OK: 9 background maps and tile transfers, 16 palette transfers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+", help="BYYP build directories")
    parser.add_argument("--rom", type=Path, help="read graphics from this ROM")
    args = parser.parse_args()
    for link in args.links:
        run(link, args.rom or link / "yugioh2011_eur.nds")
