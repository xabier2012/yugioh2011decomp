#!/usr/bin/env python3
"""Exercise ARM9 card IDs, order, password costs and search keys from a built ROM."""

import argparse
import re
import struct
from bisect import bisect_right
from pathlib import Path

import card_ids
import card_kana
import card_sort
import pac
from card_prop import CID_END, CID_FIRST, INDEX_MASK, cids_by_index
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_SP,
)

ARCHIVE = "Data_arc_pac/bin2.pac"
# Simulate a nonzero file base so the PAC index must relocate member offsets.
BASE = 0x1000000
FILES, IDS, PROPS, RANKS = 0x02300000, 0x02310000, 0x02320000, 0x02330000
KEY_BUFFERS = (0x02350000, 0x02360000)
RETURN = 0x023F8000


def check_ids(root, call, members, exhaustive):
    """Check raw and masked CIDs, then compare flags with the property records."""
    data = members["card_intid.bin"]
    props = members["card_prop.bin"]
    differences = card_ids.flag_differences(data, props)
    words = card_ids.TABLE.unpack(data)
    samples = range(CID_FIRST, CID_END) if exhaustive else (CID_FIRST, 0xD83, 0x131D, 0x1585, CID_END - 1)
    for cid in (CID_FIRST - 1, *samples, CID_END):
        word = words[cid - CID_FIRST] if CID_FIRST <= cid < CID_END else 0
        index = word & INDEX_MASK
        check(f"raw ID {cid:#x}", call("Card_GetInternalId", cid), word)
        check("raw tagged CID", call("Card_GetInternalId", cid | 0xC000), 0)
        check("masked property index", call("Card_GetPropIndex", cid | 0xC000), index)
        check("field spell flag", call("Card_GetInternalIdBit14", cid | 0xC000), word >> 14 & 1)
        check("monster flag", call("Card_GetInternalIdBit15", cid | 0xC000), word >> 15)
        check("reverse CID", call("Card_GetCid", index), cid if index else 0)

    # These two list entries have opposite monster flags in the original game.
    results = []
    for cid in (0x131D, 0x1585):
        check("Gravekeeper list", call("Archetype_IsGravekeepers", cid), 1)
        actual = call("Archetype_IsGravekeepersWithIdBit15", cid)
        check("Gravekeeper monster", actual, words[cid - CID_FIRST] >> 15)
        results.append(actual)
    print(f"{root} OK: {len(samples)} CIDs plus bounds, Gravekeeper monsters {results}, "
          f"{len(differences)} flag differences from properties: {differences[:5]}")


def check_search_keys(root, cpu, addresses, members, cids, allocations, exhaustive):
    """Run the two file loads and both CID-to-group readers in overlay 3."""
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    cpu.mem_write(table["ov003"][1], (root / "build/arm9_ov003.bin").read_bytes())
    readers = ("func_ov003_021745bc", "func_ov003_02174638")
    profile = addresses["gSaveProfile"] + 0x2438
    # Compare against a direct lookup instead of the ARM9 binary search.
    pointers = addresses["data_ov003_02292338"]
    keys, _, groups = struct.unpack("<III", cpu.mem_read(pointers, 12))
    double = dict(zip(struct.unpack(">178H", cpu.mem_read(keys, 356)), cpu.mem_read(groups, 178)))
    single = cpu.mem_read(addresses["data_ov003_0226c7b0"], 256)
    grid = cpu.mem_read(addresses["data_ov003_02292344"], 50)
    limits = struct.unpack(">16H", cpu.mem_read(addresses["data_ov003_0226c6ac"], 32))

    def group(value, suffix):
        if suffix == "k":
            return bisect_right(limits, value) - 1
        index = single[value] if value < 256 else double[value] - 1
        return grid[index] if suffix == "j" else index

    samples = range(1, len(cids)) if exhaustive else (1, 245, 246, 342, len(cids) - 1)
    spanish = []
    for language, suffix in enumerate(card_kana.LANGUAGES):
        cpu.mem_write(profile, struct.pack("<I", language << 8))
        allocations.extend(KEY_BUFFERS)
        cpu.reg_write(UC_ARM_REG_R0, 0x02370000)
        cpu.reg_write(UC_ARM_REG_R1, 0x51)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        stop = addresses["Card_ReloadProps"]
        cpu.emu_start(addresses["func_ov003_021751cc"], stop, count=100000)
        check("search table loader", cpu.reg_read(UC_ARM_REG_PC), stop)
        check("search allocations left", len(allocations), 0)
        for reader, name, address, reg in zip(
            readers, card_kana.filenames(suffix), KEY_BUFFERS, (UC_ARM_REG_R5, UC_ARM_REG_R6)
        ):
            check(name, cpu.reg_read(reg), address)
            if cpu.mem_read(address, card_kana.TABLE.size) != members[name]:
                raise SystemExit(f"unexpected contents for {name}")
            values = card_kana.TABLE.unpack(members[name])
            for i in samples:
                cpu.reg_write(UC_ARM_REG_R0, address)
                cpu.reg_write(UC_ARM_REG_R1, cids[i])
                cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
                cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
                cpu.emu_start(addresses[reader], RETURN, count=5000)
                check(reader, cpu.reg_read(UC_ARM_REG_PC), RETURN)
                actual = cpu.reg_read(UC_ARM_REG_R0)
                check(f"{name} group for ID {i}", actual, group(values[i], suffix) & 0xFFFFFFFF)
                if i == 245 and suffix == "s":
                    spanish.append(actual)
    print(f"{root} OK: {len(samples) * 16} search keys, Spanish ID 245 groups {spanish}")


def run(root: Path, archive: bytes, exhaustive: bool = False) -> None:
    members = dict(pac.parse_pac(archive))
    cids = cids_by_index(members["card_intid.bin"])
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss|data|rodata)\s+(\w+)\s",
            symbols, re.MULTILINE,
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cursor = reads = 0
    cost_buffer = 0x02340000
    allocations = []
    cost_reads = frees = 0

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def hook(uc, pc, size, name):
        nonlocal cursor, reads, cost_reads, frees
        file, dest, length = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 1
        if name == "FS_OpenFile":
            path = bytes(uc.mem_read(dest, 80)).split(b"\0", 1)[0].decode("ascii")
            if path.lower().lstrip("/") != ARCHIVE.lower():
                raise SystemExit(f"unexpected archive path: {path}")
            cursor = 0
            store(file + 0x24, BASE)
        elif name == "FS_ReadFile":
            check("PAC index block size", length, pac.CHUNK)
            if cursor + length > len(archive):
                raise SystemExit("short PAC index block")
            uc.mem_write(dest, archive[cursor:cursor + length])
            cursor += length
            result = length
        elif name == "Heap_Alloc":
            check("table allocation", file, card_sort.TABLE.size)
            result = allocations.pop(0) if allocations else cost_buffer
        elif name == "Heap_Free":
            check("cost release", file, cost_buffer)
            frees += 1
        elif name == "RomFile_Read":
            offset, total, position = struct.unpack("<III", uc.mem_read(file, 12))
            check("card table size", total, card_sort.TABLE.size)
            if dest == cost_buffer or dest in KEY_BUFFERS:
                check("full table read", length, total)
                cost_reads += int(dest == cost_buffer)
            else:
                check("sort read size", length, 2)
                reads += 1
            start = offset - BASE + position
            if position % 2 or position + length > total or not 0 <= start <= len(archive) - length:
                raise SystemExit(f"invalid card table read at {offset:#x} + {position}")
            uc.mem_write(dest, archive[start:start + length])
            result = length
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("FS_InitFile", "FS_OpenFile", "FS_ReadFile", "FS_CloseFile",
                 "RomFile_Read", "DC_FlushRange", "Heap_Alloc", "Heap_Free"):
        cpu.hook_add(UC_HOOK_CODE, hook, name, begin=addresses[name], end=addresses[name])

    def call(name, arg=0):
        cpu.reg_write(UC_ARM_REG_R0, arg)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name] | 1, RETURN, count=50000)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    call("Pac_Init")
    call("Card_InitFiles", FILES)
    check("property table size", len(members["card_prop.bin"]), len(cids) * 8)
    cpu.mem_write(IDS, members["card_intid.bin"])
    cpu.mem_write(PROPS, members["card_prop.bin"])
    store(FILES + 0x38, PROPS)
    store(FILES + 0x3C, IDS)
    check_ids(root, call, members, exhaustive)
    first = {}
    for language, suffix in enumerate(card_sort.LANGUAGES):
        ranks, inverse = (members[name] for name in card_sort.filenames(suffix))
        order = (0, *card_sort.unpack(ranks, inverse))
        positions = range(len(order)) if exhaustive else (0, 1, 2, len(order) // 2, len(order) - 1)
        store(addresses["gSaveProfile"] + 0x2438, language << 8)
        store(FILES + 0x0C, 0)
        before = reads
        for pos in positions:
            cid = cids[order[pos]]
            actual = call("Card_GetSortedCid", pos)
            check(f"{suffix} CID at {pos}", actual, cid)
            if pos == 1:
                first[suffix] = actual
            check(f"{suffix} rank of {cid}", call("Card_GetSortIndex", cid), pos)
        check("uncached reads", reads - before, 2 * len(positions))
        cpu.mem_write(RANKS, ranks)
        store(FILES + 0x0C, RANKS)
        for pos in positions:
            cid = cids[order[pos]]
            check(f"{suffix} cached rank of {cid}", call("Card_GetSortIndex", cid), pos)
        check("no extra reads with cached ranks", reads - before, 2 * len(positions))
    costs = card_sort.TABLE.unpack(members["card_pwcost.bin"])
    samples = range(len(cids)) if exhaustive else (0, 1, 245, 246, len(cids) - 1)
    for index in samples:
        actual = call("Card_GetPasswordCost", cids[index])
        check(f"cost of {cids[index]}", actual, costs[index])
    check("password cost loads", cost_reads, len(samples))
    check("password cost releases", frees, len(samples))
    print(f"{root} OK: {reads} sort reads, first CIDs {first}, {cost_reads} costs, ID 245: {costs[245]}")
    check_search_keys(root, cpu, addresses, members, cids, allocations, exhaustive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="use this ROM's bin2.pac for every link")
    parser.add_argument("--all", action="store_true", help="check every CID and every position in all eight languages")
    args = parser.parse_args()
    for root in args.roots:
        rom = args.rom or root / "yugioh2011_eur.nds"
        run(root, pac.nitrofs_files(rom.read_bytes())[ARCHIVE], args.all)


if __name__ == "__main__":
    main()
