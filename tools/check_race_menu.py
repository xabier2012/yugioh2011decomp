"""Replay the simulator menu countdown and deferred exits in linked ARM code."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, STACK, Machine, expect
from check_overlay18 import MENU_ROUTES
from check_shift import overlays
from check_story_dp import DUEL_POINTS, PROFILE_SIZE
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

START = "func_ov032_02160a70"
EQUIPMENT = "func_ov032_02160a84"
OTHER = "func_ov032_02160a98"


def replay(link, frames):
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

    # Supply the input stage outcome, retaining the game's timer and cleanup gate.
    for request, ready in ((START, 0), (EQUIPMENT, 1), (OTHER, 1), (START, 1)):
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
        ((START,), 0), ((EQUIPMENT,), 0), ((OTHER,), 0), ((START, EQUIPMENT, OTHER), 1),
        ((EQUIPMENT, OTHER), 1), ((), 0), ((), 1),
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
        elif OTHER in flags:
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
    print(f"{link} OK: status 3, {frames} sound updates, seven exits, profile and prizes intact")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--frames", type=int, default=30, help="expected wait before starting a race")
    args = parser.parse_args()
    if args.frames < 1:
        parser.error("--frames must be positive")
    replay(args.link, args.frames)
