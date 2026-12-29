"""Replay race object damage on course 1 with a stock point and an extra type 2 contact."""

import argparse
import struct
from functools import partial
from pathlib import Path

import lz
import pac
import race_gimmick
import race_road
from check_display_cells import expect
from check_race import check_archive
from check_race_edge import CENTER_Z, OBJECTS
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

CONTEXT = 0x02200000
OBJECT = CONTEXT + 0x7428
MODEL = 0x02220000
RIDER = 0x02230000
ROAD = 0x02250000
FRAME = MODEL + 0x800
STRIDE = 0x3E0
STOP = 0x023F8000


def fixture(archive):
    """Provide slot 3 in memory at the first patch position. Keep the six slot 1 points."""
    members = pac.parse_pac(archive)
    by_name = dict(members)
    for course in range(7):
        slots = race_gimmick.decode(lz.decompress(by_name[f"racegimmickdata{course}.lzbin"]))
        expect("unused slots", ("3" in slots, "4" in slots), (False, False))
    source = by_name[OBJECTS]
    slots = race_gimmick.decode(lz.decompress(source))
    expect("type 0 count", len(slots["1"]), 6)
    slots["3"] = [slots["5"][0]]
    changed = lz.compress(race_gimmick.encode(slots), source[0])
    return pac.pack_pac([(name, changed if name == OBJECTS else data) for name, data in members])


def load_objects(cpu, addresses):
    """Keep the original constructors and road lookups. Supply model and animation handles."""
    loader = addresses["func_ov029_021751c8"]
    resume = loader + 0x3D0
    last = OBJECT + 9 * STRIDE

    def intercept(uc, pc, size, name):
        if pc == resume:
            if struct.unpack("<I", uc.mem_read(last + 0x78, 4))[0]:
                uc.emu_stop()
            return
        result = {"resource": MODEL, "model": MODEL + 0x400, "animation": 0}[name]
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    try:
        for pc, name in ((addresses["func_ov028_02150184"], "resource"),
                         (addresses["func_ov028_02150124"], "model"),
                         (addresses["func_ov029_02174068"], "animation"), (resume, "return")):
            hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc))
        cpu.mem_write(CONTEXT, struct.pack("<I", CONTEXT + 0x10000))
        cpu.reg_write(UC_ARM_REG_R0, CONTEXT)
        cpu.reg_write(UC_ARM_REG_R1, 0)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        cpu.emu_start(loader, STOP, count=4000000)
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
    expect("last constructor", cpu.reg_read(UC_ARM_REG_PC), resume)
    first = OBJECT + 3 * STRIDE
    for obj, kind, segments in ((first, 0, 2), (last, 2, 1)):
        expect("type", struct.unpack("<I", cpu.mem_read(obj, 4))[0], kind)
        expect("segments", struct.unpack("<I", cpu.mem_read(obj + 0x78, 4))[0], segments)
    expect("type 2 row", struct.unpack("<I", cpu.mem_read(last + 8, 4))[0], 35)
    return bytes(cpu.mem_read(first, STRIDE)), bytes(cpu.mem_read(last, STRIDE))


def replay(cpu, addresses, loaded, *, common, type2):
    def store(addr, value):
        cpu.mem_write(addr, struct.pack("<I", value))

    def word(offset):
        return struct.unpack("<I", cpu.mem_read(RIDER + offset, 4))[0]

    def call(name, *args):
        for reg, arg in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2), args):
            cpu.reg_write(reg, arg)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        cpu.emu_start(addresses[name], STOP, count=200000)
        expect("return from " + name, cpu.reg_read(UC_ARM_REG_PC), STOP)
        return cpu.reg_read(UC_ARM_REG_R0)

    ordinary, gate = load_objects(cpu, addresses)
    store(CONTEXT + 0x178, RIDER)
    store(CONTEXT + 0x1BC, MODEL + 0x1000)
    store(CONTEXT + 0x7424, 1)
    store(MODEL + 0x460, FRAME)

    def setup(obj, *, life=42, timer=12, effect=0):
        cpu.mem_write(OBJECT, obj)
        descriptor, row = struct.unpack_from("<II", obj, 4)
        # One object and one rider on the same row. Supply a zero distance table.
        cpu.mem_write(ROAD, bytes(cpu.mem_read(descriptor, 0x6C)))
        store(ROAD + 0x5C, 0x02260000)
        store(OBJECT + 4, ROAD)
        cpu.mem_write(RIDER, bytes(0x800))
        cpu.mem_write(RIDER, struct.pack("<II", row, ROAD))
        cpu.mem_write(RIDER + 0x534, struct.pack("<4I", timer, effect, 0, life))
        store(RIDER + 0x1C0, 0x5000)
        store(RIDER + 0x104, 4096)
        for offset in (0xC8, 0xF8):
            cpu.mem_write(RIDER + offset, obj[12:24])

    def dispatch():
        call("func_ov029_021772dc", CONTEXT, 0)
        return word(0x540), word(0x534), word(0x1C0), word(0x70C), word(0x764)

    setup(ordinary)
    expect("stock point", dispatch(), (42 - common, 12 - (common + 2) // 3, 0x37FF, 150, 0x10))

    def cross(frame, hit=True, **kwargs):
        setup(gate, **kwargs)
        store(FRAME, frame)
        x, y = struct.unpack_from("<2i", gate, 12)
        for offset, delta in ((0xF8, 0x3000), (0xC8, -0x3000 if hit else 0x4000)):
            cpu.mem_write(RIDER + offset, struct.pack("<3i", x + delta, y, CENTER_Z))
        return dispatch()

    unchanged = (42, 12, 0x5000, 0, 0)
    remaining = 12 - (type2 + 2) // 3
    normal = (42 - type2, remaining, 0x3002, 150, 0x410)
    for frame in (0, 39 * 4096, 90 * 4096):
        expect("inactive frame", cross(frame), unchanged)
    for frame in (39 * 4096 + 1, 48 * 4096, 90 * 4096 - 1):
        expect("active frame", cross(frame), normal)
    expect("no crossing", cross(48 * 4096, False), unchanged)
    for effect in (1, 3):
        expect("half damage", cross(48 * 4096, effect=effect), (42 - type2 // 2, remaining, 0x3002, 150, 0x410))
    expect("fatal crossing", cross(48 * 4096, life=type2), (0, 12, 0, 150, 0x440))
    expect("crash flag", word(0x56C), 4)
    expect("first hit", cross(48 * 4096), normal)
    expect("cooldown still scales speed", dispatch(), (42 - type2, remaining, 0x1CCF, 150, 0x410))

    # Type 3 has no slot in the original tables either. Supply the outer radius directly.
    setup(gate)
    store(OBJECT, 3)
    store(OBJECT + 0x78, 0)
    store(OBJECT + 0x48, 0x30000)
    cpu.mem_write(OBJECT + 12, bytes(12))
    for offset in (0xC8, 0xF8):
        cpu.mem_write(RIDER + offset, struct.pack("<3i", 0x22000, 0, 0))
    store(FRAME, 0x1DFFF)
    expect("early type 3", dispatch(), unchanged)
    store(FRAME, 0x1E000)
    expect("type 3", dispatch(), (34, 9, 0x4402, 150, 0x210))

    setup(ordinary, effect=1)
    expect("driver damage", call("Race_ApplyDriverImpact", RIDER, 5), 2)
    expect("driver event", (word(0x540), word(0x534), word(0x764)), (40, 10, 0x80))
    expect("driver cooldown", call("Race_ApplyDriverImpact", RIDER, 5), 0)
    setup(ordinary, timer=1)
    expect("other rider", call("Race_HitOtherDriver", RIDER + 0x800, RIDER), 3)
    expect("expired timer", (word(0x540), word(0x534), word(0x764)), (39, 0, 0x10))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--common", type=int, choices=(5, 9), default=5)
    parser.add_argument("--type2", type=int, choices=(10, 7), default=10)
    args = parser.parse_args()
    for root in args.links:
        files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
        run = partial(replay, common=args.common, type2=args.type2)
        check_archive(root, fixture(files[race_road.ARCHIVE]), first_course=run)
        print(f"{root} OK: object damage {args.common}, type 2 damage {args.type2}, cooldown, crash and driver checks")


if __name__ == "__main__":
    main()
