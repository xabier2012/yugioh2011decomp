#!/usr/bin/env python3
"""Run the BYYP road and gimmick loaders in Unicorn against a link and test ROM."""

import argparse
import math
import re
import struct
from pathlib import Path

import lz
import pac
import race_gimmick
import race_road
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)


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


def check_gimmicks(cpu, addresses, word, state, loaded, tables):
    """Run the slot traversal and the slot 0 geometry builder in overlay 29."""
    context = 0x02200000
    objects = context + 0x7428
    stride = 0x3E0
    random_value = 99
    results = {
        "func_ov029_02175160": 0,  # resource setup
        "func_ov029_02174194": 0,  # ordinary object constructor
        "func_ov029_0215d414": 1,  # road lookup
        "func_ov029_0216d3f0": 1,  # intersection
        "func_ov029_02173ae0": 0,
        "func_ov029_02174c60": 0,
        "func_ov029_02174d04": 0,
        "func_ov028_0214c940": 0,  # release
        "rand": random_value,
    }

    def intercept(uc, pc, size, name):
        if name == "func_ov029_02174194":
            source = uc.reg_read(UC_ARM_REG_R2)
            dest = uc.reg_read(UC_ARM_REG_R3)
            calls.append((dest, word(dest), bytes(uc.mem_read(source, 12))))
        elif name == "func_ov028_0214c940":
            releases.append(uc.reg_read(UC_ARM_REG_R0))
        uc.reg_write(UC_ARM_REG_R0, results[name])
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in results:
        addr = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=addr, end=addr)

    def store(addr, value):
        cpu.mem_write(addr, struct.pack("<I", value))

    total = 0
    for course in range(7):
        path = f"/race/racegimmickdata{course}.lzbin"
        slots = race_gimmick.decode(lz.decompress(tables[path]))
        loaded.clear()
        calls, releases = [], []
        cpu.mem_write(context, bytes(0x10000))
        store(context, context + 0x10000)
        store(context + 0x73D4, 0x40000)  # shared resource already loaded
        store(state, course)
        store(addresses["data_ov029_0217dee0"], 1)
        cpu.reg_write(UC_ARM_REG_R0, context)
        cpu.reg_write(UC_ARM_REG_R1, 0)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, 0x023F8001)
        cpu.emu_start(addresses["func_ov029_021751c8"], 0x023F8000, count=200000)
        check("gimmick loader return", cpu.reg_read(UC_ARM_REG_PC), 0x023F8000)
        if len(loaded) != 1 or loaded[0][0] != path or releases != [loaded[0][1]]:
            raise SystemExit(f"{path}: unexpected load or release")

        groups = slots.get("0", [])
        for i, group in enumerate(groups):
            dest = objects + i * stride
            check("polygon type", word(dest), 0xFFFFFFFF)
            check("vertex count", word(dest + 0x16C), len(group) - 2)
            check("wall bytes", word(dest + 0x1EC), (len(group) - 2) * 48)
            vertices = b"".join(struct.pack("<3i", *p) for p in group[:-2])
            if cpu.mem_read(dest + 0x170, len(vertices)) != vertices or cpu.mem_read(
                dest + 12, 12
            ) != struct.pack("<3i", *group[-1]):
                raise SystemExit(f"{path}: unexpected polygon {i}")
            corners = group[:-2]
            for j, (x, y, z) in enumerate(corners):
                nx, ny, nz = corners[(j + 1) % len(corners)]
                face = (
                    x,
                    y - 0xA000,
                    z,
                    x,
                    y + 0x1E000,
                    z,
                    nx,
                    ny + 0x1E000,
                    nz,
                    nx,
                    ny - 0xA000,
                    nz,
                )
                expected_face = struct.pack("<12I", *(v & 0xFFFFFFFF for v in face))
                if cpu.mem_read(dest + 0x1F0 + j * 48, 48) != expected_face:
                    raise SystemExit(f"{path}: unexpected face {j} of polygon {i}")
        expected = []
        for slot in range(1, 19):
            points = list(slots.get(str(slot), []))
            if points and slot in (12, 13):
                candidates = points
                points = []
                for _ in range(2 if slot == 12 else 1):
                    points.append(candidates.pop(random_value % len(candidates)))
            for point in points:
                dest = objects + (len(groups) + len(expected)) * stride
                expected.append((dest, slot - 1, struct.pack("<3i", *point)))
        if calls != expected:
            raise SystemExit(
                f"{path}: unexpected constructor calls {calls}, expected {expected}"
            )
        count = len(expected) + len(groups)
        check("gimmick count", word(context + 0x7424), count)
        total += count
    return total


def run(root: Path, image: Path) -> int:
    # The optional image supplies only the data. Code and addresses must
    # both come from the selected link, even when overlays have moved.
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    archive = pac.nitrofs_files(image.read_bytes())[race_road.ARCHIVE]
    tables_by_path = {
        "/race/" + name: blob
        for name, blob in pac.parse_pac(archive)
        if race_road.MEMBER.fullmatch(name) or race_gimmick.MEMBER.fullmatch(name)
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
        if path not in tables_by_path:
            raise SystemExit(f"unexpected race request: {path}")
        blob = tables_by_path[path]
        if pc == addresses["File_Load"]:
            raw = lz.decompress(blob)
            result = cursor
            cursor += len(raw)
            if cursor > 0x023E0000:
                raise SystemExit("race data exceeds test memory")
            uc.mem_write(result, raw)
            loaded.append((path, result, raw))
        elif pc == addresses["File_GetStoredSize"]:
            result = len(blob)
        else:
            result = int.from_bytes(blob[1:4], "little")
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("File_Load", "File_GetStoredSize", "File_GetExpandedSize"):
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
    expected = visited | {f"/race/racegimmickdata{i}.lzbin" for i in range(7)}
    if expected != tables_by_path.keys():
        raise SystemExit(f"unexpected race tables: {expected ^ tables_by_path.keys()}")
    cursor = 0x02300000
    objects = check_gimmicks(cpu, addresses, word, state, loaded, tables_by_path)
    print(f"{root} OK: 7 gimmick tables, {objects} objects with fixed random input")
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
