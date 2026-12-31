"""Check overlay 31 script dispatch and the field actor save area in linked BYYP images."""

import argparse
import struct
from pathlib import Path

from check_display_cells import expect
from check_rpg_paths import RETURN, SCRIPT_DATA, STACK, Replay
from code_progress import read_symbols
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R4,
    UC_ARM_REG_SP,
)

# Commands in original handler address order. Endpoints are inclusive.
# 0x340, 0x559 and 0x889 have handlers earlier than their numbers suggest.
GROUPS = (
    (2, 6), (0x80, 0x85), (0x100, 0x100), (0x102, 0x10B), (0x180, 0x188),
    (0x200, 0x203), (0x280, 0x283), (0x302, 0x304), (0x306, 0x308), (0x340, 0x340),
    (0x309, 0x336), (0x338, 0x33F), (0x380, 0x380), (0x400, 0x400), (0x480, 0x480),
    (0x500, 0x502), (0x550, 0x552), (0x559, 0x559), (0x553, 0x558),
    (0x600, 0x603), (0x680, 0x682), (0x700, 0x702), (0x780, 0x780), (0x800, 0x801),
    (0x880, 0x883), (0x889, 0x889), (0x884, 0x888), (0x900, 0x902),
    (0x980, 0x98B), (0xA00, 0xA07), (0xA80, 0xA8D), (0xB00, 0xB00),
)
# Formatting, map request, save positions and restore positions.
HELPERS = (0x02163168, 0x021634A8, 0x02164ED0, 0x02164F40)


def handlers():
    symbols = read_symbols(Path("config/eur/arm9"))
    block = sorted((s.address, name, s.size) for (module, name), s in symbols.items()
                   if module == "ov031" and 0x02162C08 <= s.address < 0x02165678)
    expect("handler block", len(block), 181)
    start = 0x02162C08
    names = []
    for address, name, size in block:
        expect("contiguous function", address, start)
        if address not in HELPERS:
            names.append(name)
        start += size
    expect("end of handlers", start, 0x02165678)
    codes = [cmd for lo, hi in GROUPS for cmd in range(lo, hi + 1)]
    mapping = dict(zip(codes, names, strict=True))
    expect("distinct commands", len(mapping), 177)
    return mapping


def dispatch(replay, mapping):
    cpu, addr = replay.cpu, replay.addr
    targets = {cmd: addr[name] for cmd, name in mapping.items()}
    expect("distinct handler addresses", len(set(targets.values())), len(mapping))
    start = addr["func_ov031_02165678"]
    state = addr["gStoryVmStatus"]
    # The caller at 0x02162B90 keeps the address of the data pointer in r4.
    saved = addr["data_ov031_02198304"] + 0x24
    cpu.mem_write(saved, struct.pack("<I", SCRIPT_DATA))
    calls = []

    def intercept(uc, pc, size, data):
        calls.append((pc, uc.reg_read(UC_ARM_REG_R0)))
        uc.reg_write(UC_ARM_REG_R0, 1)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hook = cpu.hook_add(UC_HOOK_CODE, intercept, begin=min(targets.values()), end=max(targets.values()))
    try:
        for cmd in range(0x10000):
            calls.clear()
            cpu.mem_write(state, struct.pack("<I", 1))
            cpu.reg_write(UC_ARM_REG_R0, cmd)
            cpu.reg_write(UC_ARM_REG_R1, SCRIPT_DATA + 4)
            cpu.reg_write(UC_ARM_REG_R4, saved)
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            cpu.reg_write(UC_ARM_REG_LR, RETURN)
            replay.run(start, RETURN, limit=128)
            label = f"command {cmd:#x}"
            expect(label + " calls", calls, [(targets[cmd], SCRIPT_DATA + 4)] if cmd in targets else [])
            expect(label + " state", cpu.mem_read(state, 4), struct.pack("<I", int(cmd != 1)))
            expect(label + " result", cpu.reg_read(UC_ARM_REG_R0), saved if cmd in targets or cmd == 1 else 0)
            expect(label + " r4", cpu.reg_read(UC_ARM_REG_R4), saved)
            expect(label + " stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
    finally:
        cpu.hook_del(hook)


def positions(replay):
    cpu, addr = replay.cpu, replay.addr
    actors, save = addr["data_ov031_021bd348"], addr["gStorySave"]

    def call(name, *args):
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1), args):
            cpu.reg_write(reg, value)
        replay.run(addr[name] | int(name == "Save_GetVariable"), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    original = bytearray(b"\xA5" * (20 * 0x3F4))
    blank = b"\x5A" * len(original)
    expected = bytearray(blank)
    for i in range(20):
        data = struct.pack("<iiiH", -i - 1, i + 71, (i - 8) << 12, 0x8001 + i)
        for target in (original, expected):
            target[i * 0x3F4:i * 0x3F4 + 14] = data
    cpu.mem_write(actors, bytes(original))
    call("Story_SaveActorPositions", 37)
    expect("saved variable", call("Save_GetVariable", 1), 37)
    for i in range(20):
        offset = i * 0x3F4
        expect("saved position", cpu.mem_read(save + 0x390 + i * 12, 12), original[offset:offset + 12])
        expect("saved angle", cpu.mem_read(save + 0x480 + i * 2, 2), original[offset + 12:offset + 14])
    cpu.mem_write(actors, blank)
    call("Story_LoadActorPositions")
    expect("cleared variable", call("Save_GetVariable", 1), 0)
    expect("restored position and angle only", cpu.mem_read(actors, len(expected)) == expected, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    mapping = handlers()
    for root in args.links:
        replay = Replay(root)
        dispatch(replay, mapping)
        positions(replay)
        print(f"{root} OK: 65536 command values, 177 handlers, one stop, 20 actor positions and angles")


if __name__ == "__main__":
    main()
