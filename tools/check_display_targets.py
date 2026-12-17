"""Exercise the display target dispatchers and their linked SDK callees."""

import struct

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

TARGET, STACK, STOP = 0x023E0000, 0x023F0000, 0x023F8000


def check_display_targets(root, addresses):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())

    def call(name, layer, value=0):
        cpu.reg_write(UC_ARM_REG_R0, layer & 0xFFFFFFFF)
        cpu.reg_write(UC_ARM_REG_R1, value)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        cpu.emu_start(addresses[name] | 1, STOP, count=256)
        check(name, cpu.reg_read(UC_ARM_REG_PC), STOP)
        return cpu.reg_read(UC_ARM_REG_R0)

    cpu.mem_write(TARGET - 4, b"\xA5" * 48)
    check("load target result", call("Display_InitLoadTarget", TARGET), 0)
    defaults = {-4: 0xA5A5A5A5, 0x1C: 0x2020, 0x28: 0xA5A5A5A5}
    for offset in range(-4, 44, 4):
        actual = int.from_bytes(cpu.mem_read(TARGET + offset, 4), "little")
        check(f"load target {offset:+}", actual, defaults.get(offset, 0))

    shifts = addresses["sObjMappingShift"]
    check("initial OBJ shifts", int.from_bytes(cpu.mem_read(shifts, 8), "little"), 0)
    cpu.mem_write(shifts - 4, b"\x5A" * 16)
    call("Display_SetTargetValue", 4, 1)
    call("Display_SetTargetValue", 9, 3)
    for layer in range(-1, 11):
        if layer not in (4, 9):
            call("Display_SetTargetValue", layer, 2)
        check(f"OBJ shift {layer}", call("Display_GetTargetValue", layer), {4: 1, 9: 3}.get(layer, 0))
    if cpu.mem_read(shifts - 4, 16) != struct.pack("<4I", 0x5A5A5A5A, 1, 3, 0x5A5A5A5A):
        raise SystemExit("wrong OBJ shift slots or adjacent writes")

    def bases(layer, screen, chars):
        check(f"screen base {layer}", call("Display_GetScreenBase", layer), screen)
        check(f"character base {layer}", call("Display_GetCharBase", layer), chars)

    # Give every BG a distinct screen and character block. Only the main
    # engine adds the two 64 KiB offsets from DISPCNT in tiled modes.
    for mode in range(6):
        for bit7 in (0, 0x80):
            for engine in range(2):
                control = 0x1A000000 | mode
                blocks = [((bg + 1) << 8) | bit7 | ((bg + 4) << 2) for bg in range(4)]
                cpu.mem_write(0x04000000 + engine * 0x1000, struct.pack("<II4H", control, 0, *blocks))
            for layer in range(10):
                engine, bg = divmod(layer, 5)
                base = 0x06200000 if engine else 0x06000000
                if bg == 4:
                    bases(layer, 0, base + 0x400000)
                elif bit7 and ((bg == 2 and mode == 5) or (bg == 3 and mode >= 3)):
                    bases(layer, base + (bg + 1) * 0x4000, 0)
                else:
                    screen = base + (0 if engine else 0x30000) + (bg + 1) * 0x800
                    chars = base + (0 if engine else 0x20000) + (bg + 4) * 0x4000
                    bases(layer, screen, chars)
    # Main BG2 in large bitmap mode ignores both screen offsets.
    cpu.mem_write(0x04000000, struct.pack("<I", 0x1A000006))
    bases(2, 0x06000000, 0)
    bases(3, 0, 0)
    for layer in (-1, 10, 0x100):
        bases(layer, 0, 0)
