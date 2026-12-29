"""Exercise the linked Duel Runner steering calculation and input loop on the first road."""

import argparse
import struct
from functools import partial
from pathlib import Path

import pac
import race_road
from check_display_cells import expect
from check_race import check_archive
from check_story_race import runner_parts
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

# Beta Frame I at full steering and under the loaner's ten-unit overload.
FULL = (745654, 372827, 22368256)
NORMAL = (596523, 298261, 17894604)

# Frame, side, stock step, slow step, return, limit and life with slots 1 and 2 set to 1.
# Use the game's integer values after applying equipment and load penalties.
CASES = (
    (1, 0, 745654, 745654, 559241, 22368256, 50),
    (4, 0, 596523, 74565, 298261, 17894604, 70),
    (4, 1, 298261, 37282, 149130, 8947302, 70),
    (4, 4, 149130, 18641, 74565, 4473651, 100),
    (4, 6, 149130, 18641, 74565, 4473651, 120),
    (5, 0, 932068, 932068, 559241, 29822976, 95),
)


def check_steering(cpu, addr, loaded, slow, raised):
    state = addr["gRaceState"]
    options = addr["data_ov029_02180180"]
    source = addr["data_020b6d90"]
    context, driver, stop = 0x02200000, 0x02210000, 0x023F8000

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def word(address):
        return struct.unpack("<i", cpu.mem_read(address, 4))[0]

    def call(name):
        cpu.reg_write(UC_ARM_REG_R0, driver)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, stop)
        cpu.emu_start(addr[name], stop, count=200000)
        expect(name, cpu.reg_read(UC_ARM_REG_PC), stop)

    def use_profile(uc, pc, size, data):
        expect("loaner flag", uc.reg_read(UC_ARM_REG_R0), 0x2737)
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    entry = addr["Save_GetVariable"] & ~1
    hook = cpu.hook_add(UC_HOOK_CODE, use_profile, begin=entry, end=entry)
    store(addr["data_020b910c"] + 0x2C, 0x10001)
    store(state + 12, context)
    store(context, options)
    store(context + 0x178, driver)
    store(context + 0x4C, 1)

    def tick(keys):
        cpu.mem_write(driver + 0x51C, struct.pack("<H", keys))
        call("func_ov029_0217049c")
        return word(driver + 0x1C8)

    def prepare(frame, side):
        cpu.mem_write(source, bytes(0x2B4))
        store(source, 1)
        cpu.mem_write(addr["gSaveProfile"] + 0x2E, bytes([frame]) + runner_parts(side)[1:])
        call("func_ov029_0216a43c")
        call("Race_InitDrivers")
        call("func_ov029_02166278")
        expect("course multiplier index", word(addr["data_ov029_0217ded4"]), 1)
        expect("first road", word(driver + 4), addr["data_ov029_0217deec"])
        expect("tuning copy", cpu.mem_read(driver + 0x1D0, 0x54) == cpu.mem_read(options + 0x20, 0x54), True)
        return tuple(word(driver + i) for i in (0x208, 0x20C, 0x210, 0x540))

    def check_load():
        # Keep the first 60 in the common part header separate from the actual capacity.
        frame = addr["gDuelRunnerFrames"] + 4 * 0x50
        capacity = 100 if raised else 60
        expect("frame load field", word(frame + 0x20), 60)
        expect("frame capacity", word(frame + 0x3C), capacity)
        expect("base steering", struct.unpack("<ffi", cpu.mem_read(frame + 0x30, 12)), (1.0, 0.5, 30))
        expect("slot 1 load", word(addr["data_ov028_02158874"] + 0x30 + 0x20), 60)
        expect("slot 2 load", word(addr["data_ov028_02158c4c"] + 0x4C + 0x20), 10)

        def measure(side, load, life, steering, acceleration, unused):
            label = f"capacity {word(frame + 0x3C)}, side {side}"
            expect(f"{label} load", word(addr["gDuelRunnerSideParts"] + side * 0x40 + 0x20), load)
            expect(label, prepare(4, side), (*steering, life))
            expect(f"{label} acceleration", tuple(word(driver + 0x1D4 + 8 * i) for i in range(5)), acceleration)
            expect(f"{label} unused maxSpeed", word(driver + 0x21C), unused)
            tick(1)
            expect(f"{label} first A", word(driver + 0x1C0), acceleration[0])
            expect(f"{label} life", word(driver + 0x540), life)

        floor = (149130, 74565, 4473651)
        fast = (61, 33, 20, 8, 8)
        stock = (42, 23, 14, 5, 5)
        minimum = (18, 9, 6, 2, 2)
        if raised:
            measure(0, 0, 70, FULL, fast, 40960)
            measure(2, 25, 70, FULL, (68, 36, 22, 8, 8), 43417)
            measure(3, 30, 70, FULL, (70, 37, 23, 9, 9), 44236)
            measure(4, 30, 100, FULL, fast, 40960)
            measure(5, 35, 110, (671088, 335544, 20131430), (51, 28, 17, 6, 6), 38912)
            measure(6, 40, 120, NORMAL, stock, 36864)
        else:
            measure(0, 0, 70, NORMAL, stock, 36864)
            measure(3, 30, 70, floor, (21, 11, 6, 2, 2), 26541)
            measure(4, 30, 100, floor, minimum, 24576)
            measure(6, 40, 120, floor, minimum, 20480)

        # Inject speeds around each active threshold without waiting for a full lap.
        prepare(4, 0)
        first, second, third, _, last = fast if raised else stock
        for speed, result in ((0, first), (12287, 12288), (12288, 12288 + second),
                              (24576, 24576 + third), (36864, 36864 + last), (40959, 40960), (40960, 40960)):
            store(driver + 0x1C0, speed)
            tick(1)
            expect(f"A at {speed}", word(driver + 0x1C0), result)

        # Isolate the two common load fields and probe breakpoints in emulated RAM only.
        armor_load = addr["gDuelRunnerSideParts"] + 4 * 0x40 + 0x20
        try:
            store(frame + 0x3C, 100)
            store(frame + 0x20, 1)
            measure(4, 30, 100, FULL, fast, 40960)
            store(frame + 0x20, 60)
            store(armor_load, 40)
            measure(4, 40, 100, NORMAL, stock, 36864)
            store(armor_load, 30)
            for cap, steering, accel, unused in (
                (71, FULL, fast, 40960),
                (70, FULL, fast, 40960),
                (69, (730740, 365370, 21474836), (59, 32, 19, 7, 7), 40550),
                (68, (715827, 357913, 21473525), (57, 31, 18, 7, 7), 40140),
                (47, (402653, 201326, 12078858), (18, 10, 6, 2, 2), 31539),
                (46, (387740, 193870, 11631493), minimum, 31129),
                (31, (164043, 82021, 4921016), minimum, 24985),
                (30, floor, minimum, 24576),
                (1, floor, minimum, 12697),
                (0, floor, minimum, 12288),
            ):
                store(frame + 0x3C, cap)
                measure(0, 0, 70, steering, accel, unused)
            measure(4, 30, 100, floor, minimum, 12288)
        finally:
            store(armor_load, 30)
            store(frame + 0x20, 60)
            store(frame + 0x3C, capacity)
        print(f"Beta Frame I: capacity {capacity}, first A {first}, unboosted speed limit 40960")

    if not slow:
        check_load()

    for frame, side, stock, edited, recovery, limit, life in CASES:
        step = edited if slow else stock
        if raised and frame == 4:
            step, recovery, limit = NORMAL if side == 6 else FULL
        label = f"frame {frame}, side {side}"
        expect(label, prepare(frame, side), (step, recovery, limit, life))
        expect("centered", word(driver + 0x1C8), 0)
        to_limit = (limit + step - 1) // step
        to_center = (limit + recovery - 1) // recovery
        for keys, sign in ((0x20, 1), (0x10, -1)):
            for n in range(1, to_limit + 2):
                expect(f"{label} turn {n}", tick(keys), sign * min(n * step, limit))
            for n in range(1, to_center + 2):
                expect(f"{label} release {n}", tick(0), sign * max(limit - n * recovery, 0))
        expect("left takes priority", tick(0x30), step)
        expect("reverse to center", tick(0x10), 0)
        expect("stationary", word(driver + 0x1C0), 0)
        expect("life after steering", word(driver + 0x540), life)
        if (frame, side) == (4, 0):
            print(f"Beta Frame I: step {step}, limit in {to_limit} updates, centered in {to_center}")
    cpu.hook_del(hook)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    edits = parser.add_mutually_exclusive_group()
    edits.add_argument("--raised-capacity", action="store_true", help="expect Beta Frame I load capacity 100")
    edits.add_argument("--slow", action="store_true", help="expect Beta Frame I steering step 0.125")
    args = parser.parse_args()
    for root in args.links:
        files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
        check = partial(check_steering, slow=args.slow, raised=args.raised_capacity)
        check_archive(root, files[race_road.ARCHIVE], first_course=check)
        print(f"{root} OK: both directions, saturation, release and life for {len(CASES)} part combinations")


if __name__ == "__main__":
    main()
