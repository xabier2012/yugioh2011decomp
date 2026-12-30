"""Follow dialogue confirmation through the game's ARM cue lookup, without playing audio."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import ARGS, expect
from check_rpg_paths import RETURN, SOURCE, STACK, Replay
from check_story_home import Home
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


def check_buttons(replay, run):
    cpu, addr = replay.cpu, replay.addr
    buttons = addr["gStoryButtons"]
    cpu.mem_write(buttons, bytes(56))

    def apply(keys):
        run("StoryButtons_ApplySample", keys, buttons)
        return struct.unpack("<4H", cpu.mem_read(buttons, 8))

    # Each key has an independent timer. The first repeat is 24 frames
    # after the press, then 16, 15, ... down to four frames.
    pulses = []
    for frame in range(1, 161):
        held, pressed, released, repeat = apply(1)
        expect("A edges", (held, pressed, released), (1, int(frame == 1), 0))
        if repeat:
            expect("A repeat", repeat, 1)
            pulses.append(frame)
    expect("button repeat frames", pulses, [1, 25, 41, 56, 70, 83, 95, 106, 116, 125, 133, 140, 146, 151, 155, 159])
    expect("add B while holding A", apply(3), (3, 2, 0, 2))
    expect("release A", apply(2), (2, 0, 1, 0))
    expect("release B", apply(0), (0, 0, 2, 0))
    for mask in (0x30, 0xC0, 0xF0):
        expect("opposite directions", apply(mask | 1), (0, 0, 0, 0))
    expect("last button timer", apply(0x800), (0x800, 0x800, 0, 0x800))
    expect("last button release", apply(0), (0, 0, 0x800, 0))

    # With touch disabled the ITCM caller reads the active-low key registers
    # without requesting a sample. Left and Up win before the button filter.
    cpu.mem_map(0x04000000, 0x1000)
    cpu.mem_map(0x02FFF000, 0x1000)
    cpu.mem_write(0x04000130, struct.pack("<H", 0x3FF ^ 0xF1))
    cpu.mem_write(0x02FFFFA8, struct.pack("<H", 0x2C00))
    cpu.mem_write(addr["gStoryTouch"], bytes(32))
    expect("field input update", run("StoryInput_Update"), 1)
    expect("filtered buttons", struct.unpack("<4H", cpu.mem_read(buttons, 8)), (0x61, 0x61, 0, 0x61))


def touch_cases(replay, hold):
    """Feed calibrated points to the ITCM filter and save its records for confirmation."""
    cpu, addr = replay.cpu, replay.addr
    touch = addr["gStoryTouch"]
    point = SOURCE + 0x1100

    def run(name, *args):
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        for reg, value in zip(ARGS, args):
            cpu.reg_write(reg, value)
        replay.run(addr[name], RETURN)
        expect(name + " stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        return cpu.reg_read(ARGS[0])

    def reset():
        cpu.mem_write(touch, bytes(32))
        run("StoryTouch_ResetBounds")
        run("StoryTouch_Enable")
        expect("bounds and enabled", bytes(cpu.mem_read(touch + 24, 5)), bytes([4, 4, 251, 187, 1]))

    def sample(x, y, contact, validity, pressed):
        raw = struct.pack("<4H", x, y, contact, validity)
        cpu.mem_write(point, raw)
        run("StoryTouch_ApplySample", point, touch)
        expect("current sample", bytes(cpu.mem_read(touch, 8)), raw)
        for index in (-1, 0, 3):
            expect("press", run("StoryTouch_WasPressed", index), pressed)
        for name, value in zip(("X", "Y", "Contact", "Validity"), (x, y, contact, validity)):
            expect(name, run("StoryTouch_Get" + name, -1, 0), value)
            expect(name + " unknown selector", run("StoryTouch_Get" + name, -1, 3), 0)
        return bytes(cpu.mem_read(touch, 32)), pressed and not hold

    check_buttons(replay, run)
    expect("shared touch", run("StoryTouch_UsesSlots"), 0)
    cpu.mem_write(addr["gStoryTouchSlots"], b"\xFF" * 128)
    for x, y, validity, pressed in (
        (4, 4, 0, True), (251, 187, 0, True), (3, 4, 0, False),
        (4, 3, 0, False), (252, 187, 0, False), (251, 188, 0, False),
        (128, 96, 1, False), (128, 96, 2, False), (128, 96, 3, False),
    ):
        reset()
        yield sample(x, y, 1, validity, pressed)

    reset()
    yield sample(128, 96, 1, 0, True)
    yield sample(130, 98, 1, 0, False)
    yield sample(132, 100, 1, 0, False)
    for selector, x, y in ((1, 128, 96), (2, 130, 98)):
        expect("history X", run("StoryTouch_GetX", -1, selector), x)
        expect("history Y", run("StoryTouch_GetY", -1, selector), y)
        for name in ("Contact", "Validity"):
            expect("history " + name, run("StoryTouch_Get" + name, -1, selector), 0)
    yield sample(132, 100, 0, 0, False)
    yield sample(132, 100, 1, 0, True)
    # Movement compares against the saved history coordinates, which
    # still point to the first sample on the third update.
    reset()
    sample(4, 4, 1, 0, True)
    record, _ = sample(132, 100, 1, 0, False)
    expect("inclusive jump", record[30:], b"\x02\x00")
    record, _ = sample(133, 100, 1, 0, False)
    expect("rejected jump", record[28:], b"\x05\x00\x00\x00")
    reset()
    sample(4, 4, 1, 0, True)
    record, _ = sample(4, 101, 1, 0, False)
    expect("rejected Y jump", record[28:], b"\x05\x00\x00\x00")
    reset()
    sample(128, 96, 1, 1, False)
    record, _ = sample(128, 96, 1, 0, False)
    expect("valid after invalid contact", record[28], 0x19)

    reset()
    pulses = (1, 42, 75) if hold else (1, 26, 43, 60, 77)
    for frame in range(1, 79):
        record, pressed = sample(128, 96, 1, 0, frame == 1)
        expect(f"touch repeat at {frame}", bool(record[28] & 8), frame in pulses)
        expect("contact frames", int.from_bytes(record[30:], "little"), frame)
        if frame in pulses or frame + 1 in pulses or frame - 1 in pulses:
            yield record, (frame in pulses and frame > 1) if hold else pressed
    cpu.mem_write(touch + 30, b"\xFF\xFF")
    record, _ = sample(128, 96, 1, 0, False)
    expect("saturated contact frames", record[30:], b"\xFF\xFF")
    record, _ = sample(128, 96, 0, 0, False)
    expect("release clears timers", record[28:], b"\x05\x00\x00\x00")
    record, _ = sample(128, 96, 1, 0, True)
    expect("press retains release bit", record[28], 0x1F)
    yield record, not hold
    expect("unused slots", bytes(cpu.mem_read(addr["gStoryTouchSlots"], 128)), b"\xFF" * 128)


def check_skip(cpu, addr, box, call, interval):
    # A pending script wait consumes the update even when the interval is capped.
    cpu.mem_write(addr["data_ov028_0215b928"], bytes(2))
    cpu.mem_write(addr["gStoryTouch"], bytes(32))
    cpu.mem_write(box, struct.pack("<I", 3))
    cpu.mem_write(box + 0x24, struct.pack("<5I", 3, 3, 0, 2, 0))
    for remaining in (1, 0):
        call("StoryCaption_Update", box, [])
        expect("pending wait", struct.unpack("<5I", cpu.mem_read(box + 0x24, 20)),
               (3, interval, 0, remaining, 0))
    for line in (0, 1, 2):
        cpu.mem_write(box, struct.pack("<I", 3))
        cpu.mem_write(box + 0x18, struct.pack("<II", 20, line))
        call("StoryCaption_NewLine", box, [])
        expect("line and column", struct.unpack("<II", cpu.mem_read(box + 0x18, 8)), (0, line + 1))
        expect("page boundary", struct.unpack("<I", cpu.mem_read(box, 4))[0], 2 if line == 2 else 3)
    call("StoryCaption_Close", box, [])
    expect("closed", struct.unpack("<I", cpu.mem_read(box, 4))[0], 6)
    for keys, pressed, invalid, skip in (
        (0, 0, 0, False), (4, 0, 0, False), (1, 0, 0, True), (2, 0, 0, True),
        (0, 1, 0, True), (0, 1, 1, False),
    ):
        cpu.mem_write(addr["data_ov028_0215b928"], struct.pack("<H", keys))
        record = bytearray(32)
        record[6], record[28] = invalid, 1 | (pressed << 1)
        cpu.mem_write(addr["gStoryTouch"], bytes(record))
        for mode, locked, delay in ((3, 0, 3), (3, 1, 3), (5, 0, 3), (3, 0, 0)):
            cpu.mem_write(box, struct.pack("<I", mode))
            cpu.mem_write(box + 0x24, struct.pack("<5I", 3, delay, 1, 7, locked))
            call("StoryCaption_CheckSkip", box, [])
            expected = interval if mode == 3 and delay and not locked else delay
            if skip and not locked:
                expected = 0
            expect("skip, counter and wait", struct.unpack("<5I", cpu.mem_read(box + 0x24, 20)),
                   (3, expected, 1, 7, locked))


def check(root, header, cue, *, buttons_only, hold, interval=None, b_advances=True):
    replay = Replay(root)
    cpu, addr = replay.cpu, replay.addr
    cpu.mem_map(SUB_BG, 0x10000)
    cpu.mem_map(0x01FF8000, 0x8000)
    cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
    inputs = []
    for record, pressed in touch_cases(replay, hold):
        touch = pressed and not buttons_only
        inputs.extend(((0, record, touch), (2, record, b_advances or touch)))
    # An invalid point with a press flag cannot come from the filter.
    # Inject it to isolate the validity test and the button overrides.
    invalid = bytearray(32)
    invalid[6] = 1
    invalid[0x1C] = 0x0A
    invalid[0x1E] = 42
    for keys in (0, 4, 1, 2, 3):
        for record in (bytes(32), bytes(invalid)):
            inputs.append((keys, record, keys in (1, 3) or (keys == 2 and b_advances)))
    state = addr["data_ov031_021bcb24"]
    box = state + 0x3DC
    touch = addr["gStoryTouch"]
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

    # A locked insertion must still wait on the second update at interval three.
    cpu.mem_write(box, struct.pack("<I", 5))
    cpu.mem_write(box + 0x28, struct.pack("<4I", 3, 1, 0, 1))
    cpu.mem_write(box + 0x48, struct.pack("<I", cursor))
    cpu.mem_write(cursor, bytes(1))
    call("StoryCaption_PrintInsertion", box, [])
    expect("locked insertion counter", struct.unpack("<I", cpu.mem_read(box + 0x2C, 4))[0], 2)
    expect("locked insertion cursor", struct.unpack("<I", cpu.mem_read(box + 0x48, 4))[0], cursor)
    if interval is not None:
        check_skip(cpu, addr, box, call, interval)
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
        for keys, record, confirm in inputs:
            for mode, more in ((14, False), (14, True), (1, False), (2, False)):
                # The caption update leaves input to the choice menu in field mode 2.
                accept = confirm and mode != 2
                cpu.mem_write(addr["data_ov028_0215b928"], struct.pack("<H", keys))
                cpu.mem_write(touch, record)
                cpu.mem_write(state + 0xC8, struct.pack("<I", mode))
                cpu.mem_write(box, struct.pack("<I", 2))
                cpu.mem_write(box + 0x14, struct.pack("<III", cursor, 0, 3))
                cpu.mem_write(cursor, bytes([int(more)]))
                cpu.mem_write(SUB_BG, dirty)
                active = accept and mode == 14
                events = expected_cue(cue, enabled) + wait if active else []
                call("StoryCaption_Update", box, events)
                expect("field mode", struct.unpack("<I", cpu.mem_read(state + 0xC8, 4))[0],
                       1 if active and not more else mode)
                expect("caption mode", struct.unpack("<I", cpu.mem_read(box, 4))[0],
                       3 if active and more else 6 if accept else 2)
                expect("line", struct.unpack("<I", cpu.mem_read(box + 0x1C, 4))[0], 0 if active and more else 3)
                begin = TEXT_START if more else 0
                expected = dirty[:begin] + bytes(PAGE_BYTES - begin) + dirty[-4:] if active else dirty
                expect("cleared tiles and guard", cpu.mem_read(SUB_BG, len(dirty)) == expected, True)
    buttons = "A/B" if b_advances else "A"
    control = buttons + (" only" if buttons_only else " and hold" if hold else " and touch")
    print(f"{root} OK: caption {cue:#x}, {control}, two page exits, sound gate and adjacent cues")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--menu-cue", action="store_true", help="expect cue 0x4A for dialogue confirmation")
    parser.add_argument("--b-skip-only", action="store_true", help="expect B alone to leave a completed page open")
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument("--hold", action="store_true", help="expect hold confirmation and delays of 40 and 32")
    controls.add_argument("--buttons-only", action="store_true", help="expect touch to leave the caption waiting")
    timing = parser.add_mutually_exclusive_group()
    timing.add_argument("--interval", type=int, choices=(1, 3), help="also check Klaus's printing interval")
    timing.add_argument("--insert-cap", type=int, choices=(0, 1), help="check the inserted name and surrounding text")
    args = parser.parse_args()
    for root in args.links:
        files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
        check(root, files["sound/ds_data_hed.sdat"], 0x4A if args.menu_cue else 0x105,
              buttons_only=args.buttons_only, hold=args.hold, interval=args.interval, b_advances=not args.b_skip_only)
        if args.insert_cap is not None or args.interval is not None:
            Home(root, files, original_language="e", interval=args.interval or 3, insert_cap=args.insert_cap,
                 b_advances=not args.b_skip_only).story_requests("hom01", False)


if __name__ == "__main__":
    main()
