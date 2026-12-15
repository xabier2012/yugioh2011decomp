#!/usr/bin/env python3
"""Exercise the two linked BYYP deck diagnosis readers up to card classification."""

import argparse
import re
import struct
from pathlib import Path

import card_prop
import deck_diagnosis as diagnosis
import pac
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP,
)

STATE = 0x023A0000
STACK = 0x023F0000
PATH = b"/bin/deckdiagnosis.bin\0"


def check_reader(root, base, addresses, module, raw, rows):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(base, (root / f"build/arm9_{module}.bin").read_bytes())

    def data(addr):
        return addresses[f"data_{module}_{addr:08x}"]

    if module == "ov044":
        entry = addresses["func_ov044_0214ee3c"]
        accumulate, done, skip = entry + 0x248, entry + 0x2C0, entry + 0x42C
        first = [data(0x0222F1DC)]
        second = data(0x0222F6B0)
        total = data(0x0222F0A0) + 0x30
    else:
        entry = addresses["func_ov045_0214ee14"]
        accumulate, done, skip = entry + 0x22C, entry + 0x2A8, entry + 0x3CC
        first = [data(0x0222E9A0), data(0x0222EB24)]
        second = data(0x0222ECA8)
        total = data(0x0222E858) + 0x30

    def word(addr):
        return struct.unpack("<I", cpu.mem_read(addr, 4))[0]

    reads = 0
    opened = False
    buffer = None

    def hook(uc, pc, size, name):
        nonlocal reads, opened, buffer
        arg = uc.reg_read(UC_ARM_REG_R0)
        dest = uc.reg_read(UC_ARM_REG_R1)
        if name == "RomFile_Lookup":
            if opened or uc.mem_read(arg, len(PATH)) != PATH:
                raise SystemExit(f"{module}: unexpected diagnosis path or duplicate open")
            opened = True
            uc.mem_write(dest, struct.pack("<III", 0, len(raw), 0))
        elif name == "DC_FlushRange":
            check("flush length", dest, 12)
            buffer = arg
        elif name == "RomFile_Read":
            offset = word(arg + 8)
            check("row offset", offset, 11 * reads)
            check("row length", uc.reg_read(UC_ARM_REG_R2), 11)
            if not opened or buffer != dest or offset + 11 > len(raw):
                raise SystemExit(f"{module}: invalid read at {offset}")
            uc.mem_write(dest, raw[offset:offset + 11])
            reads += 1
            buffer = None
        uc.reg_write(UC_ARM_REG_R0, 1)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("RomFile_Lookup", "DC_FlushRange", "RomFile_Read"):
        target = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, hook, name, begin=target, end=target)

    # Stop on either branch even if a changed comparison takes the wrong one.
    # The card classification code beyond these points needs a full card database.
    def stop_search(uc, pc, size, user_data):
        uc.emu_stop()

    for target in (done, skip):
        cpu.hook_add(UC_HOOK_CODE, stop_search, begin=target, end=target)

    def verify_totals(sample):
        for start, targets, count in ((1, first, 97), (5, [second], 115)):
            scores = [0] * count
            for row in sample:
                for slot, weight in enumerate((100, 75, 50, 25), start):
                    if row[slot] != 255:
                        scores[row[slot]] += weight
            for target in targets:
                if cpu.mem_read(target, count * 4) != struct.pack(f"<{count}I", *scores):
                    raise SystemExit(f"{module}: incorrect weighted counts at {target:#x}")
        check("diagnosis score", word(total), sum(row[-1] for row in sample))

    # Run real open, seek and scan. The comparison with the requested CID precedes
    # the stop check, so the stop card itself contributes but later cards do not.
    stop = next(i for i, row in enumerate(rows) if row[0] == diagnosis.STOP_CID)
    sample_score = None
    for index in (stop, len(rows) - 1, 1, 0):
        opened = False
        reads = 0
        cpu.mem_write(addresses["gSaveProfile"] + 0xEC + 0x28, struct.pack("<H", rows[index][0]))
        cpu.reg_write(UC_ARM_REG_R0, STATE)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        end = skip if index > stop else done
        cpu.emu_start(entry, 0, count=500000)
        check("diagnosis reader endpoint", cpu.reg_read(UC_ARM_REG_PC), end)
        check("diagnosis search length", reads, min(stop, index) + 1)
        verify_totals([] if index > stop else [rows[index]])
        if index == 1:
            sample_score = word(total)

    # Reuse the initialized frame after row zero. Isolate the accumulation
    # block so even the rows beyond the search stop get arithmetic coverage.
    row_ptr = cpu.reg_read(UC_ARM_REG_SP) + 0xC4
    for i in range(1, len(rows)):
        cpu.mem_write(row_ptr, raw[11 * i:11 * (i + 1)])
        cpu.emu_start(accumulate, done, count=200)
        check("accumulation endpoint", cpu.reg_read(UC_ARM_REG_PC), done)
    verify_totals(rows)
    print(f"{root} {module} OK: {len(rows)} rows, search stops at row {stop} (zero-based), "
          f"CID {rows[1][0]} contributes {sample_score}, all-row test sum {word(total)}")


def verify(root, image):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    layout = overlays(rom)
    archives = pac.nitrofs_files(image.read_bytes() if image else rom)
    raw = dict(pac.parse_pac(archives[diagnosis.ARCHIVE]))[diagnosis.MEMBER]
    ids = dict(pac.parse_pac(archives["Data_arc_pac/bin2.pac"]))["card_intid.bin"]
    rows = diagnosis.decode(raw, sorted(card_prop.cids_by_index(ids)[1:]))
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(addr, 16)
        for addr, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss|data)\s+(\w+)\s", symbols, re.M
        )
    }
    for module in ("ov044", "ov045"):
        check_reader(root, layout[module][1], addresses, module, raw, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--rom", type=Path, help="read the two card tables from a rebuilt ROM")
    args = parser.parse_args()
    for link in args.links:
        verify(link, args.rom)
