#!/usr/bin/env python3
"""Compare main's two status readers and overlay 3's offset lookups with bin.pac."""

import argparse
import re
import struct
from pathlib import Path

import opponents
import pac
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R11,
    UC_ARM_REG_SP,
)

TABLE = 0x023A0000
BUFFER = 0x023A1000
OUTPUT = 0x023A2000
STACK = 0x023F0000
RETURN = 0x023F8000
STATUS_PATH = b"/Bin/EnemyStatus.bin\0"
ROM_BASE = 0x100000
LOCK = 0x27
OPEN = ("RomFile_ReadRange", "RomFile_Lookup", "DC_FlushRange", "OS_GetLockID")
TRANSFER = ("CARD_LockRom", "CARDi_ReadRom", "CARD_UnlockRom", "OS_ReleaseLockID")
READ = (*OPEN, *TRANSFER, "RomFile_Close")


def verify(root, image, scan_ids=False):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    data = image.read_bytes() if image else rom
    files = dict(pac.parse_pac(pac.nitrofs_files(data)[opponents.ARCHIVE]))
    offsets = files[opponents.CHARACTER]
    status = files[opponents.STATUS]
    opponents.decode(opponents.CHARACTER, offsets)
    rows = opponents.decode(opponents.STATUS, status)
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(addr, 16)
        for addr, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss)\s+(\w+)\s", symbols, re.MULTILINE
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(overlays(rom)["ov003"][1], (root / "build/arm9_ov003.bin").read_bytes())
    cpu.mem_write(TABLE, offsets)
    reads = []
    calls = []
    buffers = []
    row_reads = []
    lock_failure = False

    def read(uc, access, addr, size, value, user_data):
        reads.append((addr - TABLE, size))

    def stub(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        calls.append(name)
        result = 0
        if name == "Heap_Alloc":
            check("allocation size", arg, 12)
            check("allocation alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            check("allocation group", uc.reg_read(UC_ARM_REG_R2), 0)
            result = BUFFER + 16 * len(buffers)
            buffers.append(result)
        elif name == "RomFile_ReadRange":
            check("read size", uc.reg_read(UC_ARM_REG_R2), 12)
            check("read buffer", uc.reg_read(UC_ARM_REG_R3), buffers[-1])
            return
        elif name == "RomFile_Lookup":
            if uc.mem_read(arg, len(STATUS_PATH)) != STATUS_PATH:
                raise SystemExit("unexpected status path")
            file = uc.reg_read(UC_ARM_REG_R1)
            if any(uc.mem_read(file, 12)):
                raise SystemExit("status file was not initialized")
            uc.mem_write(file, struct.pack("<III", ROM_BASE, len(status), 0))
            result = 1
        elif name == "DC_FlushRange":
            check("flush target", arg, buffers[-1])
            check("flush size", uc.reg_read(UC_ARM_REG_R1), 12)
        elif name == "OS_GetLockID":
            result = -3 if lock_failure else LOCK
        elif name == "CARDi_ReadRom":
            check("DMA channel", arg, 2)
            offset = uc.reg_read(UC_ARM_REG_R1) - ROM_BASE
            if not 0 <= offset <= len(status) - 12:
                raise SystemExit(f"invalid status offset {offset}")
            check("file offset", offset % 12, 0)
            row_reads.append(offset // 12)
            check("card buffer", uc.reg_read(UC_ARM_REG_R2), buffers[-1])
            check("card length", uc.reg_read(UC_ARM_REG_R3), 12)
            if any(uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 12)):
                raise SystemExit("expected synchronous status read without callback")
            uc.mem_write(buffers[-1], status[offset:offset + 12])
        elif name in ("CARD_LockRom", "CARD_UnlockRom", "OS_ReleaseLockID"):
            check("status lock", arg, LOCK)
        elif name == "RomFile_Close":
            return
        elif name == "Save_GetVariable":
            check("story flag", arg, 0x279A)
            return
        elif name == "Heap_Free":
            check("released status", arg, buffers.pop())
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    cpu.hook_add(UC_HOOK_MEM_READ, read, begin=TABLE, end=TABLE + len(offsets) - 1)
    for name in ("Heap_Alloc", *READ, "Save_GetVariable", "Heap_Free"):
        address = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address)

    def run(start, end, *args):
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            cpu.reg_write(reg, value)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(start, end, count=2000)
        check("reader stop", cpu.reg_read(UC_ARM_REG_PC), end)
        return cpu.reg_read(UC_ARM_REG_R0)

    # The two status readers ignore the return value. Check it directly as well.
    cpu.mem_write(OUTPUT, STATUS_PATH)
    buffers.append(BUFFER)
    for lock_failure in (True, False):
        calls.clear()
        cpu.mem_write(BUFFER, b"\xA5" * 12)
        result = run(addresses["RomFile_ReadRange"] | 1, RETURN, OUTPUT, len(status) - 12, 12, BUFFER)
        check("range read result", result, 0xFFFFFFFF if lock_failure else 12)
        expected = (*OPEN, "RomFile_Close") if lock_failure else READ
        payload = b"\xA5" * 12 if lock_failure else status[-12:]
        if tuple(calls) != expected or cpu.mem_read(BUFFER, 12) != payload:
            raise SystemExit(f"status range read with lock_failure={lock_failure}: {calls}")
    buffers.pop()

    entry = addresses["func_ov003_02189da8"]
    ptr = run(entry, addresses["File_Load"], OUTPUT)
    path = b"Bin/character.bin\0"
    if cpu.mem_read(ptr, len(path)) != path:
        raise SystemExit("unexpected character path")
    check("character alignment", cpu.reg_read(UC_ARM_REG_R1), 4)
    check("character group", cpu.reg_read(UC_ARM_REG_R2), 0)

    def character(identifier, mapped, side, marked=True):
        # Enter at the two participant lookups with the loaded table in its stack slot.
        reads.clear()
        cpu.mem_write(STACK + 8, struct.pack("<I", TABLE))
        cpu.mem_write(OUTPUT + 0x14, b"\xA5" * 8)
        cpu.reg_write(UC_ARM_REG_R11, OUTPUT)
        cpu.reg_write(UC_ARM_REG_R4 if side == 0 else UC_ARM_REG_R5, side)
        participant = identifier | (int(marked) << 31)
        cpu.mem_write(addresses["gDuelSetup"] + 0x38C + 4 * side, struct.pack("<I", participant))
        start = entry + (0x7A0 if side == 0 else 0xA18)
        use_table = marked and identifier != 0
        end = "func_ov003_0214d594" if use_table else "func_ov003_0214cc74"
        run(start, addresses[end])
        if reads != ([(mapped, 1)] if use_table else []):
            raise SystemExit(f"character {identifier}, side {side}: unexpected reads {reads}")
        offset = -16 * offsets[mapped] if use_table else -16
        expected = bytearray(b"\xA5" * 8)
        struct.pack_into("<i", expected, side * 4, offset)
        if cpu.mem_read(OUTPUT + 0x14, 8) != expected:
            raise SystemExit(f"wrong character offset for row {mapped}, side {side}")
        check("display side", cpu.reg_read(UC_ARM_REG_R2), side)
        check("display offset", cpu.reg_read(UC_ARM_REG_R3), offset & 0xFFFFFFFF)

    def probe(identifier, mapped, explicit=None, story=0, secondary=False):
        selected = mapped if explicit is None else explicit
        # 0x279A is bit 2 of byte 17 in the story flag bank at +0xC4.
        cpu.mem_write(addresses["gStorySave"] + 0xD5, bytes([0xFB | (story << 2)]))
        calls.clear()
        row_reads.clear()
        mode = addresses["gDuelSetup"] + 0x7AA
        cpu.mem_write(mode, struct.pack("<H", secondary))
        cpu.mem_write(OUTPUT - 1, b"\xA5" * 14)
        if explicit is None:
            run(addresses["DuelProfile_ReadOpponentStatus"] | 1, RETURN, identifier, OUTPUT)
        else:
            run(addresses["DuelProfile_ReadOpponentStatusByRow"] | 1, RETURN, identifier, explicit, OUTPUT)
        expected = bytearray(12)
        sequence = []
        expected_reads = []
        if selected > 1:
            expected_reads.append(selected)
            expected[:] = opponents.RECORD.pack(*rows[selected])
            sequence = ["Heap_Alloc", *READ]
            if explicit is not None:
                expected[4] = {282: 69, 283: 89, 284: 24, 285: 82}.get(mapped, 0)
            else:
                expected[4] = (expected[4] - 1) & 0xFF
                if mapped == 78:
                    sequence.append("Save_GetVariable")
                    if story:
                        expected[4] = 131
            if secondary and mapped >= 113:
                # The nested lookup temporarily clears the mode and substitutes only +2.
                sequence.extend(["Heap_Alloc", *READ, "Heap_Free"])
                expected_reads.append(mapped)
                struct.pack_into("<H", expected, 2, rows[mapped][1])
            sequence.append("Heap_Free")
        check("restored mode", int.from_bytes(cpu.mem_read(mode, 2), "little"), int(secondary))
        if row_reads != expected_reads or buffers:
            raise SystemExit(f"expected rows {expected_reads}, got {row_reads}, outstanding buffers {buffers}")
        if calls != sequence or cpu.mem_read(OUTPUT - 1, 14) != b"\xA5" + expected + b"\xA5":
            raise SystemExit(f"status mismatch for row {selected}, mapped {mapped}: {calls}")

    mapper = addresses["DeckList_MapIndexToParticipant"] | 1
    portrait = addresses["DeckList_ResolvePortrait"] | 1
    npc = 1 << 31
    for index in (opponents.COUNT, npc - 1, npc, 0xFFFFFFFF):
        check("unmapped deck index", run(mapper, RETURN, index), 0)
        check("unmapped NPC portrait", run(portrait, RETURN, index | npc), npc)
    for identifier in (65536, npc - 1, npc, 0xFFFFFFFF):
        check("unmapped participant", run(addresses["DeckList_GetParticipantRow"] | 1, RETURN, identifier), 0)

    identifiers = {}
    for i in range(opponents.COUNT):
        identifier = run(mapper, RETURN, i)
        check("unmarked portrait", run(portrait, RETURN, i), i)
        check("NPC portrait", run(portrait, RETURN, i | npc), npc | (identifier % 1000))
        mapped = run(addresses["DeckList_GetParticipantRow"] | 1, RETURN, identifier)
        check("mapped row", mapped, 0 if i in (1, 277) else 93 if i >= 286 else i)
        identifiers[identifier] = mapped
        probe(identifier, mapped)
        probe(identifier, mapped, i)
        if i == 78:
            probe(identifier, mapped, story=1)
        if i in (112, 113, 282, 283, 284, 285):
            probe(identifier, mapped, explicit=3, secondary=True)
            probe(identifier, mapped, secondary=0x5A01)
        for side in range(2):
            character(identifier, mapped, side)
            character(identifier, mapped, side, marked=False)
    if scan_ids:
        for identifier in range(65536):
            mapped = run(addresses["DeckList_GetParticipantRow"] | 1, RETURN, identifier)
            check(f"participant {identifier}", mapped, identifiers.get(identifier, 0))
    print(f"{root} OK: {len(set(identifiers.values()))} mapped rows, 301 explicit rows, both sides, "
          f"row 3 offset {-16 * offsets[3]}, value {rows[3][1]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="override bin.pac data with this ROM")
    parser.add_argument("--scan-ids", action="store_true", help="probe every unsigned 16-bit participant ID")
    args = parser.parse_args()
    for root in args.links:
        verify(root, args.rom, args.scan_ids)


if __name__ == "__main__":
    main()
