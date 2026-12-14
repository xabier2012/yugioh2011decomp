#!/usr/bin/env python3
"""Check the BYYP shift fixture against the matching link. Usage: ninja shift."""

import re
import struct
import sys
from pathlib import Path

from fix_header_crc import HEADER_CRC, SECURE_AREA_CRC, crc16, secure_crc

# These are original addresses, independent of the output map. The fixture
# grows .text, .rodata and .bss in main and .text in overlay 1.
INSERTIONS = {
    "main": [(0x02018230, 64), (0x0209C56C, 32), (0x02111154, 32)],
    "ov001": [(0x02141728, 64)],
}
OVERLAY = struct.Struct("<8I")
OVERLAY_COUNT = 50


def word(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def check(label: str, actual: int, expected: int) -> None:
    if actual != expected:
        sys.exit(f"{label}: got {actual:#010x}, expected {expected:#010x}")


def overlays(rom: bytes) -> dict[str, tuple[int, ...]]:
    offset, size = struct.unpack_from("<II", rom, 0x50)
    check("ARM9 overlay table size", size, OVERLAY_COUNT * OVERLAY.size)
    entries = {f"ov{row[0]:03}": row for row in OVERLAY.iter_unpack(rom[offset:offset + size])}
    check("unique overlay IDs", len(entries), OVERLAY_COUNT)
    return entries


def displacement(module: str, address: int, bases: dict[str, int]) -> int:
    return bases.get(module, 0) + sum(size for start, size in INSERTIONS.get(module, ()) if address >= start)


def destination(kind: str, address: int, value: int) -> int:
    """Decode ARMv5 B/BL/BLX and Thumb-1 BL/BLX, including the aligned BLX PC."""
    if kind == "load" or kind.startswith("link_time_const"):
        return value
    if kind in ("thumb_call", "thumb_call_arm"):
        offset = ((value & 0x7FF) << 12) | (((value >> 16) & 0x7FF) << 1)
        pc = address + 4
        if kind == "thumb_call_arm":
            pc &= ~3
        return pc + (offset ^ 0x400000) - 0x400000
    if kind in ("arm_call", "arm_call_thumb", "arm_branch"):
        offset = (value & 0xFFFFFF) << 2
        if kind == "arm_call_thumb":
            offset |= (value >> 23) & 2
        return address + 8 + (offset ^ 0x2000000) - 0x2000000
    raise ValueError(f"Unknown relocation kind {kind}")


def check_callbacks(module: str, start: int, original: bytes, shifted: bytes, bases: dict[str, int]) -> None:
    """Also check known pointers independently of relocs.txt, so omissions fail."""
    # Each tuple is (literal address, target overlay), including the New Game
    # callback and an indirect call in the country selection screen.
    sites = {
        "ov002": [(0x021522C8, "ov031")],
        "ov018": [(0x0214E090, "ov006"), (0x0214E0BC, "ov043"), (0x0214EAB4, "ov001")],
        "ov031": [(0x0216D988, "ov028"), (0x0217D1B0, "ov018")],
    }
    for address, owner in sites.get(module, []):
        target = word(original, address - start)
        check(f"{module} callback/data {address:#010x}", word(shifted, address - start),
              target + displacement(owner, target, bases))

    # These .rodata ranges contain word-aligned Thumb entry points with bit 0 set.
    tables = {"ov003": (0x0226C210, 0x0228F884), "ov005": (0x023914B8, 0x0239A114)}
    if module in tables:
        for address in range(*tables[module], 4):
            target = word(original, address - start)
            if target % 4 != 1:
                continue
            if 0x02141700 <= target < 0x0226C210:
                owner = "ov003"
            elif 0x022C5900 <= target < 0x023914B8:
                owner = "ov005"
            else:
                continue
            check(f"{module} table {address:#010x}", word(shifted, address - start), target + bases[owner])


def check_module(folder: Path, build: Path, bases: dict[str, int], arena: int) -> int:
    module = "main" if folder.name == "arm9" else folder.name
    stem = "arm9" if module == "main" else module
    if module.startswith("ov"):
        stem = f"arm9_{module}"
    path = Path("build") / f"{stem}.bin"
    original = (build / path).read_bytes()
    shifted = (build / "shift" / path).read_bytes()
    sections = (folder / "delinks.txt").read_text()
    start = int(re.search(r"start:(\w+)", sections)[1], 0)
    base = start + bases.get(module, 0)
    check_callbacks(module, start, original, shifted, bases)
    count = 0
    for line in (folder / "relocs.txt").read_text().splitlines():
        if not line.startswith("from:"):
            continue
        fields = dict(item.split(":", 1) for item in line.split())
        address = int(fields["from"], 0)
        kind = fields["kind"]
        moved = address + displacement(module, address, bases)
        before = word(original, address - start)
        after = word(shifted, moved - base)
        label = f"{module} {address:#010x} {kind}"
        if kind.startswith("thumb_call"):
            check(label + " instruction", after & 0xF800F800, before & 0xF800F800)
        elif kind.startswith("arm_"):
            mask = 0xFE000000 if kind == "arm_call_thumb" else 0xFF000000
            check(label + " instruction", after & mask, before & mask)
        target = destination(kind, address, before)
        if kind == "link_time_const(__CODE_HI)":
            expected = arena
        else:
            owner = fields.get("module", "main")
            symbol = int(fields["to"], 0) if "to" in fields else target
            if owner == "none":
                sys.exit(f"{label}: unresolved target")
            owners = [owner]
            if owner.startswith("overlay"):
                owners = [f"ov{int(number):03}" for number in re.findall(r"\d+", owner)]
            deltas = {displacement(name, symbol, bases) for name in owners}
            if len(deltas) != 1:
                sys.exit(f"{label}: {owner} targets move by different amounts")
            expected = target + deltas.pop()
        check(label, destination(kind, moved, after), expected)
        count += 1
    return count


def main(version: str) -> None:
    build = Path("build") / version
    name = f"yugioh2011_{version}.nds"
    original = (build / name).read_bytes()
    shifted = (build / "shift" / name).read_bytes()
    check("header CRC", struct.unpack_from("<H", shifted, HEADER_CRC)[0], crc16(shifted[:HEADER_CRC]))
    check("secure CRC", struct.unpack_from("<H", shifted, SECURE_AREA_CRC)[0], secure_crc(original, shifted))

    old = overlays(original)
    new = overlays(shifted)
    bases = {}
    for module, row in old.items():
        # Only the two groups downstream of ov001 move by an extra 64 bytes.
        delta = 192 if row[1] in (0x0214C840, 0x0215CA40) else 128
        growth = 64 if module == "ov001" else 0
        bases[module] = delta
        for index, field in enumerate(("base", "size", "bss", "ctor start", "ctor end", "file ID"), 1):
            change = (delta, growth, 0, delta + growth, delta + growth, 0)[index - 1]
            check(f"{module} {field}", new[module][index], row[index] + change)
    arena = max(row[1] + row[2] + row[3] for row in new.values())
    info = word(shifted, 0x20) + 0xB88
    check("BSS start", word(shifted, info + 12), 0x020AF180)
    check("BSS end", word(shifted, info + 16), new["ov001"][1])
    arm9 = (build / "shift/build/arm9.bin").read_bytes()
    check("main arena low", word(arm9, 0x51ED8 + 64), arena)
    files = sorted((Path("config") / version / "arm9").rglob("relocs.txt"))
    check("ARM9 modules", len(files), OVERLAY_COUNT + 3)
    count = sum(check_module(path.parent, build, bases, arena) for path in files)
    print(f"Shift OK: {len(files)} modules, {count} relocations, main arena at {arena:#010x}")


if __name__ == "__main__":
    main(sys.argv[1])
