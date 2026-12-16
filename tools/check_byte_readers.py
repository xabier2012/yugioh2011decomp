"""Replay both byte readers and their overlay 31 callers via tools/check_transition.py."""

import struct

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP

STOP = 0x023F8000
COMMAND = 0x02360000
BASE = 0x02361000


def check_byte_readers(root, addresses, table):
    """Use a private RAM image so partial duel setup cannot affect the title tests."""
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(table["ov031"][1], (root / "build/arm9_ov031.bin").read_bytes())

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def call(entry, first, second=0):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        cpu.reg_write(UC_ARM_REG_R0, first)
        cpu.reg_write(UC_ARM_REG_R1, second)
        cpu.emu_start(entry, STOP, count=20000)
        check("reader stop", cpu.reg_read(UC_ARM_REG_PC), STOP)
        return cpu.reg_read(UC_ARM_REG_R0)

    dispatcher = addresses["func_ov031_02165678"]
    state = addresses["data_020b910c"]
    story = addresses["gStorySave"]
    setup = addresses["gDuelSetup"]
    reads = []

    def trace(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        if name.startswith("Bytes_"):
            reads.append((name, arg))
            return
        if name == "func_0201b36c" and arg == 0x29D0:
            uc.reg_write(UC_ARM_REG_PC, STOP)
            return
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("Bytes_ReadLE16", "Bytes_ReadLE32", "func_02051aac", "Card_InitFiles",
                 "Card_LoadAll", "GameText_Load", "func_0201b36c"):
        pc = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, trace, name, begin=pc, end=pc)

    for offset in range(4):
        for value in (0, 0xFFFFFFFF, 0x80FF7F01, 0x1234ABCD):
            store(BASE + offset, value)
            for name, mask in (("Bytes_ReadLE16", 0xFFFF), ("Bytes_ReadLE32", 0xFFFFFFFF)):
                check(f"{name} +{offset}", call(addresses[name] | 1, BASE + offset), value & mask)
            check("unchanged input", word(BASE + offset), value)

    store(addresses["data_ov031_02198304"] + 0x28, BASE)
    cpu.mem_write(BASE + 0x100, b"Test\0")
    buffer = addresses["data_020b6d90"]
    for index, name_offset in ((0, 0), (6, 0x100)):
        store(COMMAND, 4)
        store(COMMAND + 4, name_offset)
        cpu.mem_write(story + 4, b"Keep\0")
        cpu.mem_write(BASE + 4, struct.pack("<4I", index, 0xFEDCBA98, 0x87654321, 0xFEDCBA))
        reads.clear()
        call(dispatcher, 0xA82, COMMAND)
        if reads != [("Bytes_ReadLE32", BASE + n) for n in (8, 16, 12)]:
            raise SystemExit(f"0xA82 word reads {reads}")
        if cpu.mem_read(story + 4, 5) != (b"Test\0" if name_offset else b"Keep\0"):
            raise SystemExit("0xA82 optional name mismatch")
        check("command flags", word(state + 0x2C), 0x10001)
        check("table index", word(buffer), index + 1)
        check("first word", word(buffer + 4), 0xFEDCBA98)
        check("second word", word(buffer + 0x78), 0x87654321)
        scaled = ((0xFEDCBA * 1000 + 9) & 0xFFFFFFFF) * 0x82EA // 0xFA00
        check("scaled third word", word(buffer + 0x18), scaled)
        check("table entry", word(buffer + 0x2AC), word(addresses["data_ov031_02180ad8"] + 4 * (index + 1)))

    # Stop at the first flag query after the four participants. The deck path comes later.
    record = BASE + 1
    store(COMMAND, 1)
    store(COMMAND + 4, 0x100)
    for mode, kind, slots in ((1, 7, ()), (3, 0, (2,)), (1, 2, (2, 3)), (3, 6, (2, 3))):
        fields = [0x8100 + i for i in range(30)]
        fields[12], fields[19] = mode, 0xF000 | kind
        cpu.mem_write(record, struct.pack("<30H", *fields))
        cpu.mem_write(story + 4, b"Keep\0")
        store(story + 0x36, 0xABCD)
        store(story + 0x54, 0x1234)
        store(addresses["data_020b8f24"], 0xA5A5A5A5)
        reads.clear()
        check("first flag after participants", call(dispatcher, 0xA81, COMMAND), 0x29D0)
        if cpu.mem_read(story + 4, 5) != b"Test\0":
            raise SystemExit("0xA81 story name mismatch")
        check("command flags", word(state + 0x2C), 0x10000)
        check("mode", word(setup + 0x80), mode)
        check("kind", cpu.mem_read(setup + 0x458, 1)[0], kind)
        check("option bits", word(addresses["data_020b8f24"]), (0xA5A5A5A5 & ~0x1E00) | 0xA00)
        for i, dest in ((9, 0x488), (10, 0xB4), (11, 0x460), (13, 0x7C), (14, 0x88),
                        (20, 0x45C), (21, 0xBC), (22, 0xCC)):
            check(f"duel field {i}", word(setup + dest), fields[i])
        for i, src in enumerate((0, *range(23, 30))):
            check(f"command field {src}", word(state + 0x40 + i * 4), fields[src])
        expected = [record + 2 * i for i in (9, 10, 11, 12, *range(14, 23), 13, 0, *range(23, 30))]
        for i in range(4):
            addr = record + 2 + 2 * i
            if i in slots:
                addr = story + (0x54 if mode == 3 else 0x36)
            expected.extend((addr, record + 10 + 2 * i))
            check(f"participant {i}", word(setup + 0xE8 + 4 * i), word(addr) & 0xFFFF)
            check(f"participant field {i}", word(setup + 0x468 + 4 * i), fields[5 + i])
        if reads != [("Bytes_ReadLE16", addr) for addr in expected]:
            raise SystemExit(f"0xA81 halfword reads {reads}")
