#!/usr/bin/env python3
"""Compare the linked overlay 3 EvalPlayer reader with the editable table."""

import argparse
import re
from pathlib import Path

import evalplayer
import pac
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_HOOK_MEM_READ, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

TABLE = 0x023A0000
RETURN = 0x023F8000


def verify(root, rom):
    archive = pac.nitrofs_files(rom)[evalplayer.ARCHIVE]
    raw = dict(pac.parse_pac(archive))[evalplayer.MEMBER]
    rows = evalplayer.decode(raw)
    symbols = (root / "arm9.o.xMAP").read_text()
    addresses = {
        name: int(addr, 16)
        for addr, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss)\s+(\w+)\s", symbols, re.M
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(overlays(rom)["ov003"][1], (root / "build/arm9_ov003.bin").read_bytes())
    cpu.mem_write(TABLE, raw)
    profile = addresses["gSaveProfile"] + 0x22
    reads = []

    def record(uc, access, address, size, value, user_data):
        reads.append((address - TABLE, size))

    cpu.hook_add(UC_HOOK_MEM_READ, record, begin=TABLE, end=TABLE + len(raw) - 1)

    def run(start, end):
        cpu.emu_start(start, end, count=500)
        check("EvalPlayer stop", cpu.reg_read(UC_ARM_REG_PC), end)

    def probe(selector, values):
        reads.clear()
        cpu.mem_write(profile - 1, b"\xa5" + bytes(values) + b"\x5a")
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        cpu.reg_write(UC_ARM_REG_R0, selector)
        run(addresses["Duel_ApplyPlayerEvaluation"], addresses["File_Load"])
        path = b"/bin/EvalPlayer.bin\0"
        if cpu.mem_read(cpu.reg_read(UC_ARM_REG_R0), len(path)) != path:
            raise SystemExit("unexpected EvalPlayer path")
        check("EvalPlayer alignment", cpu.reg_read(UC_ARM_REG_R1), 4)
        check("EvalPlayer group", cpu.reg_read(UC_ARM_REG_R2), 0)
        cpu.reg_write(UC_ARM_REG_R0, TABLE)
        run(cpu.reg_read(UC_ARM_REG_LR), addresses["Heap_Free"])
        check("released EvalPlayer pointer", cpu.reg_read(UC_ARM_REG_R0), TABLE)
        run(cpu.reg_read(UC_ARM_REG_LR), RETURN)
        index = evalplayer.row_index(selector)
        if reads != [(7 * index + j, 1) for j in range(5)]:
            raise SystemExit(f"selector {selector}: unexpected reads {reads}")
        expected = evalplayer.apply(values, rows[index])
        actual = bytes(cpu.mem_read(profile - 1, 7))
        if actual != b"\xa5" + bytes(expected) + b"\x5a":
            raise SystemExit(f"selector {selector} on {values}: got {tuple(actual)}, expected {expected} with guards")
        return tuple(actual[1:-1])

    # The caller supplies an unsigned halfword. Exercise all in-range aliases.
    selectors = [*range(1, 193), 200]
    initial = (20,) * 5
    results = [probe(selector, initial) for selector in selectors]
    check("rows reached", len({evalplayer.row_index(s) for s in selectors}), len(rows))
    probes = 0
    for i, row in enumerate(rows):
        selector = 40 * (i // 32) + i % 32 + 1
        for column, delta in enumerate(row):
            if delta:
                limit = 5 if delta < 0 else 40
                for extra in (0, -1 if delta < 0 else 1):
                    values = list(initial)
                    values[column] = limit - delta + extra
                    probe(selector, values)
                    probes += 1
    print(f"{root} OK: {len(selectors)} selectors, {len(rows)} rows, {probes} boundary probes, first {results[0]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="link directory, e.g. build/eur")
    parser.add_argument("--rom", type=Path, help="read bin.pac from this ROM")
    args = parser.parse_args()
    rom = args.rom or args.root / "yugioh2011_eur.nds"
    verify(args.root, rom.read_bytes())


if __name__ == "__main__":
    main()
