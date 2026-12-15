#!/usr/bin/env python3
"""Run the BYYP road loader in Unicorn against a linked build and a test ROM."""

import argparse
import math
import re
import struct
from pathlib import Path

import lz
import pac
import race_road
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_MODE_ARM, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP


def successors(tables, index):
    """Match X and Z on each edge. Overlay 29 takes the first A match."""
    end = tables[index][-72:]

    def matches(offset):
        return [
            j
            for j, data in enumerate(tables)
            if j != index
            and data[offset : offset + 4] == end[offset : offset + 4]
            and data[offset + 8 : offset + 12] == end[offset + 8 : offset + 12]
        ]

    first = matches(0x24)[:1]
    second = [j for j in matches(0x30) if j not in first]
    if len(second) > 1:
        raise SystemExit(f"ambiguous successors for road {index}")
    if first and second:
        a, b = tables[first[0]], tables[second[0]]
        if a[0x24:0x28] == b[0x24:0x28] and a[0x2C:0x30] == b[0x2C:0x30]:
            return first
    return first + second


def run(root: Path, image: Path) -> int:
    # The optional image supplies only the data. Code and addresses must
    # both come from the selected link, even when overlays have moved.
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    archive = pac.nitrofs_files(image.read_bytes())[race_road.ARCHIVE]
    roads = {
        "/race/" + name: blob
        for name, blob in pac.parse_pac(archive)
        if race_road.MEMBER.fullmatch(name)
    }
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
    cpu.mem_map(0x04000000, 0x1000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    for module in ("ov028", "ov029"):
        code = (root / f"build/arm9_{module}.bin").read_bytes()
        check(module + " size", len(code), table[module][2])
        cpu.mem_write(table[module][1], code)

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def square_root(uc, access, address, size, value, user_data):
        operand = int.from_bytes(uc.mem_read(0x040002B8, 8), "little")
        uc.mem_write(address, struct.pack("<I", math.isqrt(operand)))

    cpu.hook_add(UC_HOOK_MEM_READ, square_root, begin=0x040002B4, end=0x040002B4)

    def hook(uc, pc, size, user_data):
        nonlocal cursor
        ptr = uc.reg_read(UC_ARM_REG_R0)
        path = bytes(uc.mem_read(ptr, 80)).split(b"\0", 1)[0].decode("ascii").lower()
        if path not in roads:
            raise SystemExit(f"unexpected road request: {path}")
        blob = roads[path]
        if pc == addresses["File_Load"]:
            raw = lz.decompress(blob)
            result = cursor
            cursor += len(raw)
            if cursor > 0x023E0000:
                raise SystemExit("road data exceeds test memory")
            uc.mem_write(result, raw)
            loaded.append((path, result, raw))
        elif pc == addresses["func_02016c00"]:
            result = len(blob)
        else:
            result = int.from_bytes(blob[1:4], "little")
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("File_Load", "func_02016c00", "func_02016c30"):
        address = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, hook, begin=address, end=address)
    state = addresses["data_ov029_0217ded4"]
    entries = addresses["data_ov029_0217deec"]
    total = 0
    links = 0
    visited = set()
    for course in range(1, 7):
        cursor = 0x02300000
        loaded = []
        cpu.reg_write(UC_ARM_REG_R0, course)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, 0x023F8001)
        cpu.emu_start(addresses["func_ov029_0215cc44"], 0x023F8000, count=2000000)
        check("road loader return", cpu.reg_read(UC_ARM_REG_PC), 0x023F8000)
        check("course", word(state), course)
        check("road table count", word(state + 12), len(loaded))
        tables = [raw for _, _, raw in loaded]
        for index, (path, ptr, raw) in enumerate(loaded):
            expected = f"/race/raceroaddatatbl{course:02}_{index:02}.lzbin"
            if path != expected:
                raise SystemExit(f"loaded {path}, expected {expected}")
            visited.add(path)
            count = race_road.row_count(raw)
            total += count
            entry = entries + 0x6C * index
            check("first record", word(entry), ptr)
            check("last record", word(entry + 4), ptr + (count - 1) * 72)
            check("road record count", word(entry + 12), count)
            targets = successors(tables, index)
            links += len(targets)
            for slot in (0, 1):
                target = entries + targets[slot] * 0x6C if slot < len(targets) else 0
                check(f"{path} successor {slot}", word(entry + 0x10 + 4 * slot), target)
    if visited != roads.keys():
        raise SystemExit(f"unexpected road set: {visited ^ roads.keys()}")
    print(
        f"{root} with {image} OK: 6 courses, {len(visited)} road tables, "
        f"{total} records, {links} links"
    )
    return links


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="linked build directory")
    parser.add_argument("--rom", type=Path, help="use PAC data from an edited ROM")
    args = parser.parse_args()
    run(args.root, args.rom or args.root / "yugioh2011_eur.nds")


if __name__ == "__main__":
    main()
