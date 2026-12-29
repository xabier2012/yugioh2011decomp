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


def check_steering(cpu, addr, loaded, slow):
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

    for frame, side, stock, edited, recovery, limit, life in CASES:
        step = edited if slow else stock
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
    parser.add_argument("--slow", action="store_true", help="expect Beta Frame I steering step 0.125")
    args = parser.parse_args()
    for root in args.links:
        files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
        check_archive(root, files[race_road.ARCHIVE], first_course=partial(check_steering, slow=args.slow))
        print(f"{root} OK: both directions, saturation, release and life for {len(CASES)} part combinations")


if __name__ == "__main__":
    main()
