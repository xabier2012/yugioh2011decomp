"""Check the save variable ABI against isolated ARM9 memory."""

import struct

from check_shift import check
from unicorn import (
    UC_ARCH_ARM,
    UC_HOOK_MEM_READ,
    UC_HOOK_MEM_WRITE,
    UC_MEM_READ,
    UC_MEM_WRITE,
    UC_MODE_ARM,
    Uc,
)
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

STACK, STOP = 0x023F0000, 0x023F8000


def check_save_variables(root, addresses):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    story, profile = addresses["gStorySave"], addresses["gSaveProfile"]
    cpu.mem_write(story, b"\xA5" * 0x4AC)
    cpu.mem_write(profile, b"\x5A" * 0x3338)
    accesses = []

    def observe(uc, access, addr, size, value, data):
        accesses.append((access, addr, size))

    # Include the bytes on both sides of each section and the gap between them.
    cpu.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, observe, begin=story - 4, end=profile + 0x333B)

    def call(name, key, value=0, expected=()):
        accesses.clear()
        cpu.reg_write(UC_ARM_REG_R0, key & 0xFFFFFFFF)
        cpu.reg_write(UC_ARM_REG_R1, value & 0xFFFFFFFF)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        cpu.emu_start(addresses[name] | 1, STOP, count=128)
        check(name + " exit", cpu.reg_read(UC_ARM_REG_PC), STOP)
        check(name + " stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        if tuple(accesses) != expected:
            raise SystemExit(f"{name}({key}, {value}): save accesses {accesses}, expected {expected}")
        return cpu.reg_read(UC_ARM_REG_R0)

    call("Save_InitVariables", 0)
    for key in (-0x80000000, -1, 80, 9999, 11280, 19999, 20250, 0x7FFFFFFF):
        call("Save_SetVariable", key, 1)
        check(f"unknown variable {key}", call("Save_GetVariable", key), 0)

    for key in range(80):
        addr = story + 0x24 + 2 * key
        read = ((UC_MEM_READ, addr, 2),)
        write = ((UC_MEM_WRITE, addr, 2),)
        # A stored -32768 is readable even though the writer rejects it.
        cpu.mem_write(addr, b"\x00\x80")
        check(f"raw variable {key}", call("Save_GetVariable", key, expected=read), 0xFFFF8000)
        stored = -32768
        for value in (-32767, 0, 32767, -32768, 32768, 65536):
            valid = -32767 <= value <= 32767
            call("Save_SetVariable", key, value, write if valid else ())
            if valid:
                stored = value
            check(f"variable {key} bytes", struct.unpack("<h", cpu.mem_read(addr, 2))[0], stored)
            check(f"variable {key}", call("Save_GetVariable", key, expected=read), stored & 0xFFFFFFFF)

    for base, count, start in ((10000, 1280, story + 0xC4), (20000, 250, profile + 0x288C)):
        for bit in range(count):
            key, addr, mask = base + bit, start + bit // 8, 1 << (bit % 8)
            read = ((UC_MEM_READ, addr, 1),)
            write = read + ((UC_MEM_WRITE, addr, 1),)
            stored = cpu.mem_read(addr, 1)[0]
            for value in (1, 2, 0, -1, 65537):
                valid = value in (0, 1)
                call("Save_SetVariable", key, value, write if valid else ())
                if valid:
                    stored = stored | mask if value else stored & ~mask
                check(f"flag {key} byte", cpu.mem_read(addr, 1)[0], stored)
                check(f"flag {key}", call("Save_GetVariable", key, expected=read), int(bool(stored & mask)))
