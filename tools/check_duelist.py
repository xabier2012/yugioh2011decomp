"""Verify the linked duelist builders inside the deck filename replay."""

import struct

import opponents
from check_shift import check, overlays
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

OUTPUT = 0x02320000
NAME = 0x02321000
STATUS = 0x02322000
STOP = 0x023F8000
GUARD = b"\xA5" * 8
PLAYER_CALLS = (
    ("func_ov006_02158458", 0x24), ("func_ov006_02158500", 0x28),
    ("func_ov006_0215868c", 0x50), ("func_ov006_0215b744", 0x68),
    ("func_ov006_0215cdf4", 0x24), ("func_ov006_0215cfe0", 0x3C),
)


def check_duelists(root, cpu, addr, files, stems, tables, events, expected_deck):
    """Supply controlled arguments at the ARM calls and compare the entire Thumb output."""
    profile, generation = addr["gSaveProfile"], addr["sSaveGeneration"]
    with (root / "yugioh2011_eur.nds").open("rb") as rom:
        table = overlays(rom.read(0x200000))

    def load(module):
        cpu.mem_write(table[module][1], (root / f"build/arm9_{module}.bin").read_bytes())
        cpu.ctl_flush_tb()

    def run(start, expected, first=OUTPUT, second=0, *, direct=False):
        # Enter at BLX with arguments already prepared, or call the Thumb builder directly.
        stop = STOP if direct else start + 4
        cpu.mem_write(OUTPUT - len(GUARD), GUARD + b"\xCC" * len(expected) + GUARD)
        cpu.reg_write(UC_ARM_REG_R0, first)
        cpu.reg_write(UC_ARM_REG_R1, second)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        before = cpu.mem_read(profile, 0x3338)
        cpu.emu_start(start, stop, count=50000)
        check("duelist return", cpu.reg_read(UC_ARM_REG_PC), stop)
        if cpu.mem_read(profile, len(before)) != before:
            raise SystemExit(f"duelist call at {start:#x} changed the save profile")
        record = GUARD + expected + GUARD
        actual = cpu.mem_read(OUTPUT - len(GUARD), len(record))
        if actual != record:
            i = next(i for i, byte in enumerate(record) if byte != actual[i])
            raise SystemExit(f"duelist call at {start:#x}, byte {i - len(GUARD):#x}: "
                             f"got {actual[i]:#x}, expected {record[i]:#x}")

    # A 29th selector would be overwritten by the first option before return.
    # Observe the copy length as well as the completed record.
    copies = []

    def observe_copy(uc, pc, size, data):
        copies.append(tuple(uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)))

    load("ov006")
    copy = addr["memcpy"]
    handle = cpu.hook_add(UC_HOOK_CODE, observe_copy, begin=copy, end=copy)
    saved = bytes(cpu.mem_read(profile, 0x3338))
    counter = bytes(cpu.mem_read(generation, 4))
    for i, (caller, offset) in enumerate(PLAYER_CALLS):
        data = bytearray((j * 17 + i) & 255 for j in range(0x3338))
        name = (b"", b"Player", b"01234567890123456789")[i % 3] + b"\0"
        data[13:13 + len(name)] = name
        data[0x22:0x27] = bytes((0, 4, 5, 20, 255))
        kind = i % 4
        struct.pack_into("<I", data, 0x94, kind << 11)
        value = (0, 49, 50, 17499, 17500, 0xFFFFFFFF)[i]
        successes = (0, 1, 2, 499, 500, 65535)[i]
        struct.pack_into("<I", data, 0xC4, value)
        struct.pack_into("<H", data, 0x2A6, successes)
        cpu.mem_write(profile, bytes(data))
        cpu.mem_write(generation, struct.pack("<I", 0xFFFFFFFE))
        record = bytearray(100)
        record[:12] = b"\0\x18\0\0" + data[0xA0:0xA4] + bytes(4) if kind == 1 else data[0x88:0x94]
        record[12:16] = b"\xff" * 4
        record[16] = data[12] & 7
        record[17:17 + len(name)] = name
        record[0x26] = data[0xEC]
        record[0x28:0x2A] = data[0xC4:0xC6]
        factor = 150 + min(350, value // 50) + min(250, successes // 2)
        record[0x2A:0x2F] = bytes(max(5, w) * factor // 200 & 255 for w in data[0x22:0x27])
        record[0x2F:0x33] = data[0xDD:0xE1]
        record[0x34:0x58] = data[0x54:0x78]
        record[0x58:0x5C] = data[0x2E:0x2F] + data[0x35:0x38]
        record[0x5C] = 1
        record[0x62] = data[0x3318]
        copies.clear()
        run(addr[caller] + offset, record)
        record[12:16] = bytes(4)
        run(addr["Duelist_BuildPlayerWithDeck"] | 1, record + data[0xEC:0x1C8], direct=True)
        if copies != [(OUTPUT + 0x3C, profile + 0x5C, 28)] * 2:
            raise SystemExit(f"unexpected player selector copies: {copies}")
        check("generation wrap", int.from_bytes(cpu.mem_read(generation, 4), "little"), 0)

    cpu.hook_del(handle)
    load("ov007")
    rows = opponents.decode(opponents.STATUS, tables[opponents.STATUS])
    trace = []

    def hook(uc, pc, size, name):
        x, y, z, w = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3))
        trace.append(name)
        result = 0
        if name == "Heap_Alloc":
            check("status allocation", x, 12)
            result = STATUS
        elif name == "RomFile_ReadRange":
            if uc.mem_read(x, 21) != b"/Bin/EnemyStatus.bin\0" or (y, z, w) != (row * 12, 12, STATUS):
                raise SystemExit(f"wrong status read for row {row}")
            uc.mem_write(w, opponents.RECORD.pack(*rows[row]))
            result = 12
        elif name == "Heap_Free":
            check("status release", x, STATUS)
        elif name == "DeckList_GetName":
            check("deck name row", x, row)
            result = NAME
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("Heap_Alloc", "RomFile_ReadRange", "Heap_Free", "DeckList_GetName"):
        pc = addr[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, hook, name, begin=pc, end=pc))
    # Test the original ID for the filename versus the mapped row for status and name.
    for i, (identifier, row, length) in enumerate(((0, 0, 0), (7, 2, 19), (8, 3, 20), (22, 280, 21))):
        cpu.mem_write(profile + 0x2438, struct.pack("<I", 0xFFFFF8FF | (i + 4) << 8))
        name = b"ABCDEFGHIJKLMNOPQRSTU"[:length]
        cpu.mem_write(NAME, name + b"\0")
        record = bytearray(320)
        struct.pack_into("<I", record, 8, identifier)
        struct.pack_into("<I", record, 0x34, identifier | 0x80000000)
        record[0x5C] = 1
        if row:
            status = opponents.RECORD.pack(*rows[row])
            record[0x28:0x2A] = status[2:4]
            record[0x2A:0x2F] = status[5:10]
            record[0x3C:0x58] = bytes([status[4] - 1]) * 28
            record[0x7A:0x7C] = status[10:12]
        record[0x64] = i + 4
        label = name if length <= 20 else name[:18] + b".."
        record[0x65:0x65 + len(label)] = label
        path = f"deck/{stems[identifier]}.ydc".lower()
        record[0x80:] = expected_deck(files[path])
        for offset in (0xF8, 0x154):
            events.clear()
            trace.clear()
            run(addr["func_ov007_0215ad70"] + offset, record, identifier, OUTPUT)
            reads = ["Heap_Alloc", "RomFile_ReadRange", "Heap_Free"] if row else []
            if trace != [*reads, "DeckList_GetName"] or events[-2:] != [path, "free"]:
                raise SystemExit(f"opponent {identifier}, row {row}: {trace}, {events}")
    for handle in hooks:
        cpu.hook_del(handle)
    cpu.mem_write(profile, saved)
    cpu.mem_write(generation, counter)
    cpu.ctl_flush_tb()
