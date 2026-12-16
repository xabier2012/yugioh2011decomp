"""Exercise the portrait orientation decision and both overlay 21 call sites."""

import struct

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R6,
    UC_ARM_REG_SP,
)

NPC = 1 << 31
FEMALE = 1 << 20
MIRRORED = {1, 2, 30, 54, 55, 56, 58, 59, 68, 106, 123, 124, 125, 300, 407, 416, 423}
STOP = 0x023F8000
PIXELS = 0x02360000


def check_portrait(root, addresses, table):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(table["ov021"][1], (root / "build/arm9_ov021.bin").read_bytes())
    entry = addresses["Portrait_KeepOrientation"]
    cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)

    def decision(value, mirror):
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        cpu.reg_write(UC_ARM_REG_R0, value)
        cpu.emu_start(entry | 1, STOP, count=500)
        check("portrait return", cpu.reg_read(UC_ARM_REG_PC), STOP)
        check(f"portrait orientation {value:#010x}", cpu.reg_read(UC_ARM_REG_R0), int(not mirror))

    # Exercise every remainder twice, including the sparse Thumb jump table.
    for variant in (0, 1000):
        for npc in range(1000):
            decision(NPC | (variant + npc), npc in MIRRORED)
    for female, other in ((0, 11), (FEMALE, 10)):
        for style in range(32):
            for face in range(32):
                mirror = 1 <= style <= 15 and face in (7, other)
                value = female | (style << 5) | face
                decision(value, mirror)
                decision(value | 0x7FEFFC00, mirror)

    # Enter just after 0x0201A404 and stop before the texture upload.
    caller = addresses["func_ov021_0215bd74"]
    start = caller + (0x0215C1FC - 0x0215BD74)
    end = caller + (0x0215C330 - 0x0215BD74)
    rows = [bytes((row * 17 + x) & 255 for x in range(64)) for row in range(64)]
    original = b"".join(rows)
    flipped = b"".join(row[::-1] for row in rows)
    guard = b"\xA5" * 16
    calls = []

    def observe(uc, pc, size, data):
        calls.append(uc.reg_read(UC_ARM_REG_R0))

    # The direct calls above have already translated the Thumb entry.
    cpu.ctl_remove_cache(entry, entry + 2)
    cpu.hook_add(UC_HOOK_CODE, observe, begin=entry, end=entry)
    for result, profile, second, argument, mirror in (
        (0, 39, 38, 39, True),
        (1, 38, 39, 38, False),
        (1, NPC | 1055, 38, NPC | 1055, True),
        (2, 38, FEMALE | 42, FEMALE | 42, True),
        (2, 39, FEMALE | 43, FEMALE | 43, False),
        (2, 39, NPC | 55, None, False),
        (NPC | 68, 38, 38, None, True),
        (NPC | 106, 38, 38, None, True),
        (NPC | 125, 38, 38, None, True),
        (NPC | 55, 39, 39, None, False),
    ):
        calls.clear()
        cpu.mem_write(PIXELS - len(guard), guard + original + guard)
        cpu.mem_write(addresses["gSaveProfile"] + 0x54, struct.pack("<I", profile))
        cpu.mem_write(addresses["data_020b8fd8"] + 0x34, struct.pack("<I", second))
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_R6, PIXELS)
        cpu.emu_start(start, end, count=30000)
        check("overlay 21 portrait exit", cpu.reg_read(UC_ARM_REG_PC), end)
        if calls != ([] if argument is None else [argument]):
            raise SystemExit(f"overlay 21 result {result:#x}: unexpected portrait calls {calls}")
        expected = guard + (flipped if mirror else original) + guard
        if cpu.mem_read(PIXELS - len(guard), len(expected)) != expected:
            raise SystemExit(f"overlay 21 result {result:#x}: wrong portrait rows or bounds")
