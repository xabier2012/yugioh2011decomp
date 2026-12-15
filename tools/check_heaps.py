"""Exercise heap routing and transition cleanup with linked expanded heaps."""

import struct

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_CPSR,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)


def check_heaps(root, addresses):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    state = addresses["gOverlayState"]
    primary = 0x02300000
    secondary = 0x02310000
    size = 0x4000
    stop = 0x023F8000

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def call(name, *args):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, stop)
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2), args):
            cpu.reg_write(reg, value)
        mask = cpu.reg_read(UC_ARM_REG_CPSR) & 0x80
        cpu.emu_start(addresses[name] | 1, stop, count=50000)
        check(name + " return", cpu.reg_read(UC_ARM_REG_PC), stop)
        check(name + " IRQ mask", cpu.reg_read(UC_ARM_REG_CPSR) & 0x80, mask)
        return cpu.reg_read(UC_ARM_REG_R0)

    for base in (primary, secondary):
        check("heap handle", call("func_0207c3fc", base, size, 0), base)
        check("heap end", word(base + 0x1C), base + size)
    store(state + 0x2C, primary)
    store(state + 0x50, secondary)
    store(state + 0x38, 1)

    def allocate(group, base, expected, alignment=4):
        count = word(state + 0x28)
        ptr = call("Heap_Alloc", 37, alignment, group)
        if not base < ptr < base + size or ptr % abs(alignment):
            raise SystemExit(f"heap group {group}: unexpected address {ptr:#x}")
        check("allocation count", word(state + 0x28), count + 1)
        check("block group", call("NNS_FndGetGroupIDForMBlockExpHeap", ptr), expected)
        return ptr

    def live(base):
        # Follow the same used-block list as the linked heap visitor.
        block = word(base + 0x2C)
        blocks = set()
        while block:
            if not base <= block < base + size or block + 16 in blocks:
                raise SystemExit(f"invalid block list at {block:#x}")
            blocks.add(block + 16)
            block = word(block + 12)
        return blocks

    for mask in (0, 0x80):
        cpu.reg_write(UC_ARM_REG_CPSR, (cpu.reg_read(UC_ARM_REG_CPSR) & ~0x80) | mask)
        call("Heap_SetCurrent", 1)
        store(state + 0x38, 0)
        first = allocate(1, primary, 1)
        store(state + 0x38, 1)
        second = allocate(2, secondary, 2, -16)
        special = allocate(5, secondary, 0)
        check("group 5 clears selector", call("Heap_GetCurrent"), 0)
        store(state + 0x50, 0)
        fallback = allocate(5, primary, 0)
        store(state + 0x50, secondary)
        third = allocate(2, primary, 2)
        kept = allocate(3, primary, 3)
        call("Heap_Free", 0)
        check("null free", word(state + 0x28), 6)
        call("Heap_FreeGroup", 1)
        if live(primary) != {fallback, third, kept} or live(secondary) != {
            second,
            special,
        }:
            raise SystemExit(f"group cleanup failed for {first:#x}")
        call("Heap_FreeTransitionGroups")
        check("remaining blocks", word(state + 0x28), 3)
        if live(primary) != {kept} or live(secondary) != {second, special}:
            raise SystemExit("transition freed the wrong blocks")
        call("Heap_Free", second)
        call("Heap_Free", special)
        call("Heap_SetCurrent", 1)
        call("Heap_Free", kept)
        check("final allocation count", word(state + 0x28), 0)
        if live(primary) or live(secondary):
            raise SystemExit("heap blocks remain after cleanup")

    # A failed allocation still increments the game's counter.
    check("oversized allocation", call("Heap_Alloc", size * 2, 4, 5), 0)
    check("failed allocation count", word(state + 0x28), 1)
    check("failed allocation selector", call("Heap_GetCurrent"), 0)
