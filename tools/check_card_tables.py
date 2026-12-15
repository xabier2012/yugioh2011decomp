#!/usr/bin/env python3
"""Exercise ARM9 card sort and password cost lookups against the bin2 PAC in a built ROM."""

import argparse
import re
import struct
from pathlib import Path

import card_sort
import pac
from card_prop import cids_by_index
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

ARCHIVE = "Data_arc_pac/bin2.pac"
# Simulate a nonzero file base so the PAC index must relocate member offsets.
BASE = 0x1000000
FILES, IDS, PROPS, RANKS = 0x02200000, 0x02210000, 0x02220000, 0x02230000
RETURN = 0x023F8000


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
    cost_buffer = 0x02240000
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
            check("cost allocation", file, len(members["card_pwcost.bin"]))
            result = cost_buffer
        elif name == "Heap_Free":
            check("cost release", file, cost_buffer)
            frees += 1
        elif name == "RomFile_Read":
            offset, total, position = struct.unpack("<III", uc.mem_read(file, 12))
            check("card table size", total, card_sort.TABLE.size)
            if dest == cost_buffer:
                check("cost read size", length, total)
                cost_reads += 1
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
                 "RomFile_Read", "func_02051b18", "Heap_Alloc", "Heap_Free"):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="use this ROM's bin2.pac for every link")
    parser.add_argument("--all", action="store_true", help="check every position in all eight languages")
    args = parser.parse_args()
    for root in args.roots:
        rom = args.rom or root / "yugioh2011_eur.nds"
        run(root, pac.nitrofs_files(rom.read_bytes())[ARCHIVE], args.all)


if __name__ == "__main__":
    main()
