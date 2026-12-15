#!/usr/bin/env python3
"""Check overlay 31's RPG font loader in Unicorn with original or edited PAC data."""

import argparse
import re
import struct
from pathlib import Path

import lz
import pac
import rpg_font
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

RETURN = 0x023F8000
WORK = 0x02200000
DECODED = 0x02210000
PACKED = 0x02220000


def run(root: Path, image: Path) -> None:
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    archive = pac.nitrofs_files(image.read_bytes())[rpg_font.ARCHIVE]
    packed = dict(pac.parse_pac(archive))[rpg_font.MEMBER]
    raw = lz.decompress(packed)
    rpg_font.validate(raw)
    if packed[0] != lz.LZ11 or len(packed) > 0x20000:
        raise SystemExit("expected an LZ11 font fitting the test heap")
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss|data)\s+(\w+)\s",
            symbols,
            re.MULTILINE,
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_map(0x05000000, 0x1000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    for module in ("ov028", "ov031"):
        code = (root / f"build/arm9_{module}.bin").read_bytes()
        check(module + " size", len(code), table[module][2])
        cpu.mem_write(table[module][1], code)

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    reads = []
    allocations = []
    releases = []

    def hook(uc, pc, size, name):
        arg, second, third = (
            uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)
        )
        result = 0
        if name == "RomFile_Lookup":
            path = bytes(uc.mem_read(arg, 64)).split(b"\0", 1)[0].lower()
            if path != b"/rpg/font12.lzchar":
                raise SystemExit(f"unexpected RPG font path {path!r}")
            uc.mem_write(second, struct.pack("<III", 0, len(packed), 0))
            result = 1
        elif name == "RomFile_Read":
            offset = word(arg + 8)
            reads.append((offset, third))
            uc.mem_write(second, packed[offset : offset + third])
            result = third
        elif name == "func_ov028_0214c8e4":
            check("font scratch size", arg, 128)
            result = WORK
        elif name == "func_0207c488":
            result = available
        elif name == "Heap_Alloc":
            result = PACKED if allocations else DECODED
            allocations.append(arg)
        elif name == "Heap_Free":
            releases.append(arg)
        elif name == "NNS_FndFreeToExpHeap":
            releases.append(second)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in (
        "RomFile_Lookup",
        "RomFile_Read",
        "func_ov028_0214c8e4",
        "func_0207c488",
        "Heap_Alloc",
        "Heap_Free",
        "NNS_FndFreeToExpHeap",
        "DC_StoreRange",
        "DC_FlushRange",
    ):
        addr = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, hook, name, begin=addr, end=addr)

    dest = addresses["data_ov031_02188560"]
    codes = addresses["data_ov031_02182ef8"]
    descriptor = addresses["data_ov031_02188460"]

    def load(references, payload, size):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses["func_ov031_02169afc"], RETURN, count=3000000)
        check("font loader return", cpu.reg_read(UC_ARM_REG_PC), RETURN)
        check("RPG font", word(addresses["data_ov031_021bcb24"] + 0x6E0), descriptor)
        for i, expected in enumerate(
            (dest, 7, references, codes, rpg_font.COUNT - 1, 12, 12, WORK)
        ):
            check(f"descriptor word {i}", word(descriptor + 4 * i), expected)
        if reads != [(0, 4), *payload, (0, 4)]:
            raise SystemExit(f"unexpected RPG font reads: {reads}")
        if allocations != [len(raw), size] or releases != [PACKED, DECODED]:
            raise SystemExit(
                f"unexpected RPG font heap calls: {allocations}, {releases}"
            )
        if cpu.mem_read(dest, len(raw) + 4) != raw + b"\xa5" * 4:
            raise SystemExit("RPG font copy differs from decoded member")

    # File_Load switches to incremental decoding when the packed data
    # will not fit. The streamed path reuses the initial four-byte header.
    for available in (0x20000, 4096):
        reads.clear()
        allocations.clear()
        releases.clear()
        cpu.mem_write(descriptor, bytes(32))
        cpu.mem_write(dest, b"\xa5" * (len(raw) + 4))
        if available >= len(packed):
            payload = [(0, len(packed))]
        else:
            payload = [
                (pos, min(available, len(packed) - pos))
                for pos in range(4, len(packed), available)
            ]
        for references in (1, 2):
            load(references, payload, payload[0][1])
    for slot, code in enumerate(rpg_font.codes()):
        check(f"RPG font code {slot}", word(codes + 4 * slot), code)
    print(
        f"{root} OK: {len(raw)} bytes, {rpg_font.COUNT} RPG codes, two heap sizes, one load per pair"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+", help="BYYP build directories")
    parser.add_argument("--rom", type=Path, help="take the RPG archive from this ROM")
    args = parser.parse_args()
    for link in args.links:
        run(link, args.rom or link / "yugioh2011_eur.nds")
