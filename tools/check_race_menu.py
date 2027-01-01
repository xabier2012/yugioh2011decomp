"""Replay the simulator menu countdown and deferred exits in linked ARM code."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, STACK, Machine, expect
from check_overlay18 import MENU_ROUTES
from check_shift import overlays
from check_story_dp import DUEL_POINTS, PROFILE_SIZE
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)

START = "RaceMenu_RequestStart"
EQUIPMENT = "RaceMenu_RequestEquipment"
RECORDS = "RaceMenu_RequestRecords"


def shortcuts(game, swapped):
    """Feed the physical buttons through Buttons_Update and replay both touch boundaries."""
    cpu, addr = game.cpu, game.addr
    menu = addr["data_ov032_021622b4"]
    requests = addr["gRaceMenuRequests"]
    touch = addr["gTouch"]
    cpu.mem_map(0x02FFF000, 0x1000)
    equipment, records = (0x200, 0x400) if swapped else (0x400, 0x200)

    def pressed(mask):
        cpu.mem_write(0x04000130, struct.pack("<H", ~mask & 0x3FF))
        cpu.mem_write(0x02FFFFA8, struct.pack("<H", ~mask & 0x2C00))
        game.call("Buttons_Update")

    def reset(page):
        cpu.mem_write(menu, bytes(0xB0))
        cpu.mem_write(menu + 0x4C, struct.pack("<I", 1))
        cpu.mem_write(menu + 0x78, struct.pack("<I", page))
        cpu.mem_write(requests, bytes(0x20))
        cpu.mem_write(touch, bytes(0x3C))

    def check_request(name, field):
        expected = bytearray(0x20)
        if field:
            expected[field] = 1
        expect(name, cpu.mem_read(requests, 0x20), expected)

    for page in range(5):
        for mask, field in ((equipment, 8), (records, 20), (equipment | records, 20)):
            reset(page)
            pressed(0)
            pressed(mask)
            game.call("func_ov032_0215d248", menu, thumb=False)
            check_request(f"page {page}, mask {mask:#x}", field if page < 4 else 0)
            expect("records close", cpu.mem_read(menu + 0x4C, 1)[0], 2 if page < 4 and field == 20 else 1)

    for mask in (equipment, records):
        reset(3)
        pressed(0)
        pressed(mask)
        cpu.mem_write(touch + 0x24, struct.pack("<I", 1))
        game.call("RaceMenu_HandleInput", menu, thumb=False)
        check_request("touch blocks shortcuts", 0)

    # Confirming a race takes precedence over either shortcut.
    reset(4)
    pressed(0)
    pressed(1 | equipment | records)
    game.call("RaceMenu_HandleInput", menu, thumb=False)
    check_request("A confirms the first row", 4)

    for page, previous, key, row, expected in (
        (1, 0, 0x40, 0, 4), (1, 0, 0x80, 4, 0), (2, 4, 0x80, 0, 0), (2, 3, 0x80, 0, 1),
    ):
        reset(page)
        cpu.mem_write(menu + 0x88, struct.pack("<I", previous))
        cpu.mem_write(menu + 0x6C, struct.pack("<I", row))
        pressed(0)
        pressed(key)
        game.call("RaceMenu_HandleInput", menu, thumb=False)
        expect("row selection", cpu.mem_read(menu + 0x6C, 4), struct.pack("<I", expected))
        check_request("move without leaving", 0)

    # The touch handlers share the two request setters, but not the key bindings.
    # Run each hit test and its call through the end of the confirmation sound.
    for name, first, second, reg1, reg2 in (
        ("func_ov032_0215d9cc", 0x1C4, 0x2B8, UC_ARM_REG_R5, UC_ARM_REG_R5),
        ("func_ov032_0215df30", 0x1C8, 0x2BC, UC_ARM_REG_R4, UC_ARM_REG_R4),
        ("func_ov032_0215e4ac", 0x1B4, 0x2A8, UC_ARM_REG_R6, UC_ARM_REG_R4),
    ):
        for offset, reg, rect, field in ((first, reg1, "data_ov032_02161b48", 8),
                                         (second, reg2, "data_ov032_02161b54", 20)):
            for x in (168, 169):
                reset(1)
                cpu.mem_write(touch + 0x18, struct.pack("<II", x, 164))
                cpu.mem_write(touch + 0x30, struct.pack("<I", 1))
                cpu.reg_write(UC_ARM_REG_R10, menu)
                cpu.reg_write(reg, addr[rect])
                cpu.reg_write(UC_ARM_REG_SP, STACK)
                start = addr[name] + offset
                cpu.emu_start(start, start + 0x3C, count=1000)
                expect("after tap", cpu.reg_read(UC_ARM_REG_PC), start + 0x3C)
                check_request(f"{name}, x={x}", field if (x == 168) == (field == 8) else 0)
    reset(0)
    pressed(0)


def replay(link, frames, swapped):
    game = Machine(link, duel=False, hooks=[])
    addr, cpu = game.addr, game.cpu
    modules = overlays((link / "yugioh2011_eur.nds").read_bytes())
    state = addr["gRaceMenuState"]
    requests = addr["gRaceMenuRequests"]
    effects = addr["data_020b910c"]
    timer = addr["gSoundTimer"]
    overlay = addr["gOverlayState"]
    profile = addr["gSaveProfile"]

    def load(module):
        _, start, size, bss, *_ = modules[module]
        cpu.mem_write(start, (link / f"build/arm9_{module}.bin").read_bytes())
        cpu.mem_write(start + size, bytes(bss))
        cpu.ctl_remove_cache(start, start + size)

    def store(address, *values):
        cpu.mem_write(address, struct.pack(f"<{len(values)}I", *values))

    def words(address, count=1):
        return struct.unpack(f"<{count}I", cpu.mem_read(address, count * 4))

    def skip(cpu, pc, size, value):
        cpu.reg_write(ARGS[0], value)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def intercept(name, result=0):
        entry = addr[name] & ~1
        return cpu.hook_add(UC_HOOK_CODE, skip, result, begin=entry, end=entry)

    def queued(first, second, callback):
        expect("requested indices", words(overlay, 2), (first, second))
        expect("pending callback", words(overlay + 0x20, 2), (1, addr[callback]))

    # A status 3 report routes back to the simulator without paying the story rewards.
    load("ov034")
    store(overlay, 7, 34)
    store(addr["data_020b6d90"] + 0xC, 3)
    store(addr["data_ov034_02163958"], 3)
    store(effects + 0x34, 0x41)
    store(profile + DUEL_POINTS, 110)
    saved = bytes(cpu.mem_read(profile, PROFILE_SIZE))
    prizes = (3527, 3425, 0, 0, 0, 10)
    for key, value in enumerate(prizes, 16):
        game.call("Save_SetVariable", key, value)

    def unchanged():
        expect("reward variables", tuple(game.call("Save_GetVariable", k) for k in range(16, 22)), prizes)
        expect("unchanged profile", bytes(cpu.mem_read(profile, PROFILE_SIZE)) == saved, True)

    audio = intercept("func_02034df4")
    expect("results callback", game.call("func_ov034_0215d220", thumb=False), 0)
    cpu.hook_del(audio)
    queued(*MENU_ROUTES[6])
    expect("cleared screen bit", words(effects + 0x34), (0x40,))
    unchanged()
    load("ov032")
    expect("menu entry", words(overlay + 0x24), (addr["RaceMenu_Update"],))
    store(overlay + 0x20, 0, 0)
    for name in ("func_02032894", "func_0203641c", "func_02033b5c"):
        intercept(name)
    intercept("func_020358b8", 17)

    sound = intercept("func_02034b80")
    shortcuts(game, swapped)
    cpu.hook_del(sound)
    unchanged()

    # Supply the input stage outcome, retaining the game's timer and cleanup gate.
    for request, ready in ((START, 0), (EQUIPMENT, 1), (RECORDS, 1), (START, 1)):
        store(state, 1, 7)
        cpu.mem_write(requests, bytes(0x20))
        game.call(request, thumb=False)
        game.call("Sound_ResetTimer")
        input_hook = intercept("func_ov032_02161140", ready)
        expect("stage return", game.call("RaceMenu_Update", thumb=False), 0)
        cpu.hook_del(input_hook)
        expect("stage and step", words(state, 2), (2, 0) if ready else (1, 7))
        active = ready and request == START
        expect("timer", words(timer, 2), (17, frames) if active else (0xFFFFFFFF, 0xFFFFFFFF))
        expect("no early exit", words(overlay + 0x20), (0,))

    for left in range(frames, 0, -1):
        expect("countdown", words(timer + 4), (left,))
        expect("waiting", game.call("RaceMenu_Update", thumb=False), 0)
        expect("cleanup blocked", words(state, 2), (2, 0))
        game.call("Sound_Update")
    # Stop at the first display register setup after the wait, before resource teardown.
    cleanup = addr["func_ov032_02161210"]
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    cpu.emu_start(addr["RaceMenu_Update"], cleanup + 0x20, count=1000)
    expect("cleanup reached", cpu.reg_read(UC_ARM_REG_PC), cleanup + 0x20)
    expect("cue cleared", words(timer, 2), (0xFFFFFFFF, 0))
    unchanged()

    for flags, alternate in (
        ((START,), 0), ((EQUIPMENT,), 0), ((RECORDS,), 0), ((START, EQUIPMENT, RECORDS), 1),
        ((EQUIPMENT, RECORDS), 1), ((), 0), ((), 1),
    ):
        store(state, 3, 0)
        cpu.mem_write(requests, bytes(0x20))
        store(effects + 0x2C, 1 | (alternate << 16), 0xA5000000, 0x40)
        store(overlay, 32, 0xFFFFFFFF)
        store(overlay + 0x20, 0, 0)
        game.call("Save_SetVariable", 1, 77)
        game.call("Save_SetVariable", 8, 77)
        for setter in flags:
            game.call(setter, thumb=False)
        expect("exit return", game.call("RaceMenu_Update", thumb=False), int(not flags))
        if START in flags:
            queued(29, 28, "func_ov029_0216a170")
        elif EQUIPMENT in flags:
            queued(7, 30, "func_ov030_0215d730")
        elif RECORDS in flags:
            queued(33, 7, "func_ov033_02152320")
        elif alternate:
            queued(31, 28, "func_ov031_0215f568")
        else:
            expect("no transition", words(overlay + 0x20, 2), (0, 0))
        equipment = EQUIPMENT in flags and START not in flags
        expect("return marker", words(effects + 0x30), (0xA5000000 | int(equipment),))
        expect("screen bit", words(effects + 0x34), (0x41 if flags and not equipment else 0x40,))
        expect("restore mode", game.call("Save_GetVariable", 1), 3 if START in flags else 77)
        expect("story outcome", game.call("Save_GetVariable", 8), 1 if alternate and not flags else 77)
        unchanged()
    def skip_cleanup(cpu, pc, size, data):
        value, resume = data
        cpu.reg_write(UC_ARM_REG_R4, value)
        cpu.reg_write(UC_ARM_REG_PC, resume)

    # Each destination consumes its own marker only once. Skip teardown and
    # equipment application, keeping the real epilogue and transition request.
    for module, name, offset, initial, setter in (
        ("ov030", "func_ov030_0215d5f0", 0xA0, 0, EQUIPMENT),
        ("ov033", "func_ov033_0215228c", 0x50, 1, RECORDS),
    ):
        load("ov032")
        store(state, 3, 0)
        store(effects + 0x2C, 1, 0xA5000000, 0x40)
        store(overlay, 32, 0xFFFFFFFF)
        store(overlay + 0x20, 0, 0)
        game.call(setter, thumb=False)
        game.call("RaceMenu_Update", thumb=False)
        load(module)
        entry = addr[name]

        handle = cpu.hook_add(UC_HOOK_CODE, skip_cleanup, (initial, entry + offset),
                              begin=entry + 4, end=entry + 4)
        for attempt in range(2):
            store(overlay + 0x20, 0, 0)
            expect(f"{module} return", game.call(name, thumb=False), attempt)
            if attempt == 0:
                queued(*MENU_ROUTES[6])
            else:
                expect("no second request", words(overlay + 0x20, 2), (0, 0))
            expect("consumed marker", words(effects + 0x30, 2), (0xA5000000, 0x40))
            unchanged()
        cpu.hook_del(handle)
    print(f"{link} OK: equipment on {'L' if swapped else 'X'}, fixed touch targets, both returns, "
          f"{frames} sound updates, seven exits, profile and prizes intact")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--frames", type=int, default=30, help="expected wait before starting a race")
    parser.add_argument("--swapped", action="store_true", help="expect L for equipment and X for records")
    args = parser.parse_args()
    if args.frames < 1:
        parser.error("--frames must be positive")
    replay(args.link, args.frames, args.swapped)
