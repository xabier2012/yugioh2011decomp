"""Follow dialogue confirmation through the game's ARM cue lookup, without playing audio."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import ARGS, expect
from check_rpg_paths import RETURN, SOURCE, STACK, Replay
from check_story_text import PAGE_BYTES, SUB_BG, TEXT_START
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

# Stop before the library dispatches a request or changes a channel.
BOUNDARIES = {
    "func_02034500": 4,
    "func_02035fc0": 3,
    "func_020360f0": 4,
    "func_020362e4": 2,
    "func_02035d38_unk": 3,
    "Sound_Update": 0,
    "OS_WaitVBlankIntr": 0,
}


def expected_cue(cue, enabled=True):
    calls = [("func_02034b80", cue, 0xFFFFFFFF, 0, 1)]
    if enabled:
        calls.append(("func_02034500", 0x09300000 | cue, 0xFFFFFFFF, 0, 0x1401))
    return calls + [
        ("func_02035fc0", cue, 64, 0),
        ("func_020360f0", cue, 0, 60, 0xFFFF),
        ("func_020362e4", cue, 0),
        ("func_02035d38_unk", cue, 127, 0),
    ]


def check(root, header, cue):
    replay = Replay(root)
    cpu, addr = replay.cpu, replay.addr
    cpu.mem_map(SUB_BG, 0x10000)
    state = addr["data_ov031_021bcb24"]
    box = state + 0x3DC
    touch = addr["data_ov031_02198118"]
    sound = addr["data_021273e8"]
    cursor = SOURCE + 0x1000

    # Supply the two tables normally installed by the sound loader. The ARM
    # lookup reads both the three-byte index and the selected ten-byte record.
    first, count, offset, size = struct.unpack_from("<HHII", header, 8)
    index = 0x1C + offset + size + 4
    records = index + (first + count) * 3
    expect("sound header layout", (len(header), first, count, index, records), (3640, 73, 367, 0x38C, 0x8B4))
    cpu.mem_write(SOURCE, header)
    cpu.mem_write(sound + 4, struct.pack("<H", first))
    cpu.mem_write(sound + 10, struct.pack("<H", first + count))
    cpu.mem_write(sound + 0x28, struct.pack("<I", SOURCE + index))
    cpu.mem_write(sound + 0x6C, struct.pack("<I", SOURCE + records))

    calls = []

    def boundary(uc, pc, length, name):
        args = ARGS[:BOUNDARIES.get(name, 4)]
        calls.append((name, *(uc.reg_read(reg) for reg in args)))
        if name in BOUNDARIES:
            uc.reg_write(ARGS[0], 0)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("func_02034b80", *BOUNDARIES):
        pc = addr[name]
        cpu.hook_add(UC_HOOK_CODE, boundary, name, begin=pc, end=pc)

    def call(name, arg, expected):
        calls.clear()
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        cpu.reg_write(ARGS[0], arg)
        replay.run(addr[name], RETURN, limit=100000)
        expect("stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        expect(name, calls, expected)

    dirty = b"\xA5" * (PAGE_BYTES + 4)
    wait = [("Sound_Update",), ("OS_WaitVBlankIntr",)]
    for name, start, end in (("StoryCaption_ClearPanel", 14 * 0x400, TEXT_START),
                             ("StoryCaption_ClearPage", 0, PAGE_BYTES)):
        cpu.mem_write(SUB_BG, dirty)
        call(name, 0, wait)
        expected = dirty[:start] + bytes(end - start) + dirty[end:]
        expect(name + " tiles and guard", cpu.mem_read(SUB_BG, len(dirty)) == expected, True)

    for enabled in (False, True):
        cpu.mem_write(sound + 8, struct.pack("<H", 0x4000 if enabled else 0))
        call("StoryCaption_PlayTick", 0, expected_cue(0x104, enabled))
        call("Story_PlayCue", 0x49, expected_cue(0x49, enabled))
        for keys, flags, blocked, accept in (
            (0, 0, 0, False), (4, 0, 0, False), (0, 2, 1, False),
            (0, 2, 0, True), (1, 0, 0, True), (2, 0, 0, True),
        ):
            for mode, more in ((14, False), (14, True), (1, False)):
                cpu.mem_write(addr["data_ov028_0215b928"], struct.pack("<H", keys))
                cpu.mem_write(touch + 0x1C, bytes([flags]))
                cpu.mem_write(touch + 6, struct.pack("<H", blocked))
                cpu.mem_write(state + 0xC8, struct.pack("<I", mode))
                cpu.mem_write(box, struct.pack("<I", 2))
                cpu.mem_write(box + 0x14, struct.pack("<III", cursor, 0, 3))
                cpu.mem_write(cursor, bytes([int(more)]))
                cpu.mem_write(SUB_BG, dirty)
                active = accept and mode == 14
                events = expected_cue(cue, enabled) + wait if active else []
                call("StoryCaption_Confirm", box, events)
                expect("field mode", struct.unpack("<I", cpu.mem_read(state + 0xC8, 4))[0],
                       1 if active and not more else mode)
                expect("caption mode", struct.unpack("<I", cpu.mem_read(box, 4))[0],
                       3 if active and more else 6 if accept else 2)
                expect("line", struct.unpack("<I", cpu.mem_read(box + 0x1C, 4))[0], 0 if active and more else 3)
                begin = TEXT_START if more else 0
                expected = dirty[:begin] + bytes(PAGE_BYTES - begin) + dirty[-4:] if active else dirty
                expect("cleared tiles and guard", cpu.mem_read(SUB_BG, len(dirty)) == expected, True)
    print(f"{root} OK: caption {cue:#x}, A/B and touch, two page exits, sound gate and adjacent cues")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--menu-cue", action="store_true", help="expect cue 0x4A for dialogue confirmation")
    args = parser.parse_args()
    for root in args.links:
        files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
        check(root, files["sound/ds_data_hed.sdat"], 0x4A if args.menu_cue else 0x105)


if __name__ == "__main__":
    main()
