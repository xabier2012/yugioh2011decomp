"""Exercise the linked Duel Runner steering calculation and input loop on the first road."""

import argparse
import struct
from functools import partial
from pathlib import Path

import pac
import race_road
from check_display_cells import expect
from check_race import check_archive
from check_story_race import check_defaults, runner_parts
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_R8,
    UC_ARM_REG_R9,
    UC_ARM_REG_R10,
    UC_ARM_REG_R11,
    UC_ARM_REG_SP,
)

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


def controller_table(query, bonus_controllers):
    """Build the expected eight race records from the separate parts menu copy."""
    expected = bytearray(query)
    for controller in range(8):
        offset = controller * 0x4C + 0x28
        original, = struct.unpack_from("<I", query, offset)
        expect(f"controller {controller} query variant", original, max(0, controller - 1))
        variant = 6 if controller in bonus_controllers else (0 if controller == 7 else original)
        struct.pack_into("<I", expected, offset, variant)
    return expected


def check_part_tables(cpu, addr, call, quick, bonus_controllers):
    # Race settings and the part queries in overlay 30 use independent records.
    for slot, race, copy, stride in (
        (1, "gDuelRunnerEngines", "data_ov028_0215a24c", 0x30),
        (2, "gDuelRunnerControllers", "data_ov028_0215a3cc", 0x4C),
    ):
        expected = cpu.mem_read(addr[copy], 8 * stride)
        if slot == 2:
            expected = controller_table(expected, bonus_controllers)
            expect("KPC-200 query copy", expected[stride + 0x30:stride + 0x34], struct.pack("<f", 0.015))
            if quick:
                struct.pack_into("<f", expected, stride + 0x30, 0.03)
        expect(f"slot {slot} race table", cpu.mem_read(addr[race], 8 * stride) == expected, True)

        # ID 3 in each table has a value of 600 at +0x18. Vary only the query copy.
        price = addr[copy] + 3 * stride + 0x18
        expect("part query", call("func_ov028_02154828", slot, 3), 600)
        try:
            cpu.mem_write(price, struct.pack("<I", 777))
            expect("edited query", call("func_ov028_02154828", slot, 3), 777)
            expect("race record unchanged", cpu.mem_read(addr[race], 8 * stride) == expected, True)
        finally:
            cpu.mem_write(price, struct.pack("<I", 600))


def check_boosts(prepare, tick, read, write, strong):
    # Frame 10 has spare capacity even with the heaviest booster.
    uses = (0, 3, 4, 5, 2, 3, 4, 0, 0, 0, 1, 1, 1)
    factors = (0, 6 if strong else 3, 3, 3, 6, 6, 6, 0, 0, 0, 9, 9, 9)
    durations = (0, 300, 300, 300, 300, 300, 300, 0, 0, 0, 360, 540, 720)
    for part, count in enumerate(uses):
        label = f"booster {part}"
        expect(label, prepare(10, 0, booster=part), (1304895, 1304895, 33554432, 80))
        reduced = part in (4, 5, 6, 10, 11, 12)
        expect(f"{label} uses", read(0x520), count)
        expect(f"{label} ready", read(0x56C) & 1, int(count > 0))
        expect(f"{label} steering flag", read(0x52C), int(reduced))
        expect(f"{label} multiplier", read(0x214), factors[part] * 4096)
        expect(f"{label} cap", read(0x218), 102400 if count else 0)
        expect(f"{label} jet type", (read(0x560) >> 2) & 7, part - 6 if 7 <= part <= 9 else 0)
        tick(1)
        expect(f"{label} ordinary A", read(0x1C0), 61)
        write(0x1C0, 0)
        expect(f"{label} A+R+Left", tick(0x121), 913363 if reduced else 1304895)
        expect(f"{label} speed", read(0x1C0), 61 * (factors[part] or 1))
        expect(f"{label} consumed", read(0x524), int(count > 0))
        expect(f"{label} duration", read(0x528), durations[part])
        expect(f"{label} unavailable", read(0x56C) & 1, 0)
        if count:
            # Inject overspeed to check the clamp independently of the acceleration curve.
            write(0x1C0, 102401)
            expect(f"{label} center", tick(0x101), 0)
            expect(f"{label} clamped", read(0x1C0), 102400)
            expect(f"{label} held R", read(0x528), durations[part] - 1)
            write(0x1C0, 0)
            for _ in range(durations[part] - 2):
                tick(0)
            expect(f"{label} last update", read(0x528), 1)
            tick(1)
            expect(f"{label} expired", read(0x528), 0)
            expect(f"{label} rearmed", read(0x56C) & 1, int(count > 1))
            expect(f"{label} over boost flag", (read(0x56C) >> 12) & 1, int(part >= 10))
            expect(f"{label} speed after expiry", read(0x1C0), 58 if part >= 10 else 61)
        expect(f"{label} life", read(0x540), 80)

    # Same profile as the melonDS check. The weight penalty reduces 61 to 18.
    expect("Beta Frame I", prepare(4, 0, booster=1), (149130, 74565, 4473651, 70))
    tick(1)
    expect("unboosted launch", read(0x1C0), 18)
    for used, buttons in enumerate((0x101, 0x201, 0x301), 1):
        write(0x1C0, 0)
        tick(buttons)
        expect("used once", read(0x524), used)
        expect("boosted launch", read(0x1C0), 18 * factors[1])
        for _ in range(300):
            tick(0)
        expect("ready for next use", read(0x56C) & 1, int(used < 3))
    write(0x1C0, 0)
    tick(0x101)
    expect("no fourth use", (read(0x524), read(0x528), read(0x1C0)), (3, 0, 18))
    expect("life after boost", read(0x540), 70)
    print(f"Booster I: first A 18, A+R {18 * factors[1]}, three uses of 300 updates")


DRIVER_CUES = (319, 345, 346, 347)


def check_impact_cues(cpu, addr, driver, call, events, low, damage):
    """Feed real impact events into the player's linked sound loop."""
    effects = addr["Race_UpdateDriverEffects"]
    for speed, life, rival, bit, cue in (
        (0xF000, 70, False, 4, low),
        (0xF001, 70, False, 5, damage),
        (0xF001, 5, False, 6, 328),
        (0xF001, 70, True, 7, 329),
    ):
        cpu.mem_write(driver, bytes(0x78C))
        cpu.mem_write(driver + 0x540, struct.pack("<I", life))
        cpu.mem_write(driver + 0x1C0, struct.pack("<I", speed))
        cpu.reg_write(UC_ARM_REG_R2, int(rival))
        expect("requested damage", call("Race_ResolveImpact", driver, 5), 5)
        expect("remaining life", cpu.mem_read(driver + 0x540, 4), struct.pack("<I", life - 5))
        expect("impact event", cpu.mem_read(driver + 0x764, 4), struct.pack("<I", 1 << bit))
        # Enter the 30-bit loop after the spatial updates. Replay once with the bit cleared.
        for enabled in (True, False):
            if not enabled:
                cpu.mem_write(driver + 0x764, struct.pack("<II", 0, 1 << bit))
            events.clear()
            cpu.reg_write(UC_ARM_REG_R5, 0)
            cpu.reg_write(UC_ARM_REG_R6, driver)
            cpu.reg_write(UC_ARM_REG_R7, 1)
            cpu.emu_start(effects + 0x2D0, effects + 0x390, count=5000)
            expect("end of event loop", cpu.reg_read(UC_ARM_REG_PC), effects + 0x390)
            expected = [("query", cue), ("start", cue, 0xFFFFFFFF, 0, 1)] if enabled else [("stop", cue, 0)]
            expect(f"impact bit {bit}", events, expected)
    print(f"Impact cues: low speed {low}, damage {damage}, crash 328, rival 329")


def check_driver_cues(cpu, addr, context, driver, call, cues, impacts, *, fade_crash, fade_alt):
    """Run the linked start and stop routines with sound library calls intercepted."""
    state = addr["gRaceState"]
    events = []
    hooks = []

    def ids(name, count):
        return struct.unpack(f"<{count}I", cpu.mem_read(addr[name], 4 * count))

    expect("driver cue order", ids("gRaceDriverCues", 4), cues)
    player = ids("gRaceEventCues", 30)
    common = ids("gRaceCommonCues", 8)
    other = ids("gRaceSpatialCues", 7)
    active = {player[0], player[-1], common[0], common[-1], other[-1]}

    def sound(uc, pc, size, name):
        cue = uc.reg_read(UC_ARM_REG_R0)
        if name == "func_02034b80":
            events.append(("start", cue, uc.reg_read(UC_ARM_REG_R1),
                           uc.reg_read(UC_ARM_REG_R2), uc.reg_read(UC_ARM_REG_R3)))
        elif name == "func_02034df4":
            events.append(("loss", cue))
        elif name == "func_02033b5c":
            events.append(("stop", cue, uc.reg_read(UC_ARM_REG_R1)))
        else:
            events.append(("query", cue))
            uc.reg_write(UC_ARM_REG_R0, int(cue in active))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def checked(group, mask, fade):
        result = []
        for i, cue in enumerate(group):
            if not (mask >> i) & 1:
                result.append(("query", cue))
                if cue in active:
                    result.append(("stop", cue, fade))
        return result

    saved = bytes(cpu.mem_read(context + 0x4C, 0x18))
    try:
        for name in ("func_02034b80", "func_02033b5c", "func_020359d4", "func_02034df4"):
            pc = addr[name]
            hooks.append(cpu.hook_add(UC_HOOK_CODE, sound, name, begin=pc, end=pc))
        cpu.mem_write(context + 0x60, struct.pack("<I", 300))
        call("Race_StopSceneCue", 5)
        call("Race_StopSceneCueDefault", state)
        expect("scene cue", events, [("stop", 300, 5), ("stop", 300, 15)])
        for count in range(5):
            cpu.mem_write(context + 0x4C, struct.pack("<I", count))
            events.clear()
            call("Race_StartDriverCues", state)
            expect("active riders", events, [("start", cue, 0xFFFFFFFF, 15, 1) for cue in cues[:count]])
            for common_mask, player_mask, fade in ((0, 0, 5), (1, 1 << 29, 15), (0xFF, 0x3FFFFFFF, 15)):
                events.clear()
                if fade == 15:
                    cpu.reg_write(UC_ARM_REG_R2, player_mask)
                    call("Race_StopEffectsDefault", state, common_mask)
                else:
                    cpu.reg_write(UC_ARM_REG_R2, fade)
                    call("Race_StopEffects", common_mask, player_mask)
                expected = [("stop", cue, fade) for cue in cues[:count]]
                if count:
                    expected[1:1] = checked(player, player_mask, fade)
                expected.extend(checked(common, common_mask, fade))
                expected.extend(checked(other, 0, fade))
                expect("stop order and keep masks", events, expected)
        active.clear()
        check_impact_cues(cpu, addr, driver, call, events, *impacts)
        # Exercise the actual result dispatch up to the next driver update.
        active.update((318, *impacts, 328, 329))
        update = addr["func_ov029_02169290"]
        settings = addr["data_ov029_02180180"]
        # Both loss paths use the same incoming masks. Only bit zero selects the alternate path.
        for result, flags, mask, scene_fade in (
            (-1, 0, 8, 180),
            (60, 0, 8 if fade_crash else 0x48, 5),
            (61, 0, 0x48, 5),
            (60, 1, 8 if fade_alt else 0x48, 180),
            (60, 2, 8 if fade_crash else 0x48, 5),
            (60, 3, 8 if fade_alt else 0x48, 180),
            (61, 1, 0x48, 180),
            (62, 0, 0x48, 180),
        ):
            cpu.mem_write(settings + 4, struct.pack("<II", 0, flags))
            cpu.mem_write(context + 0x4C, struct.pack("<4i", 1, 4, 0, result))
            cpu.mem_write(context + 0x10C, bytes(4))
            events.clear()
            cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
            cpu.reg_write(UC_ARM_REG_R0, state)
            cpu.emu_start(update, update + 0x6C0, count=10000)
            expect("end of result dispatch", cpu.reg_read(UC_ARM_REG_PC), update + 0x6C0)
            expected = [("stop", 300, scene_fade), ("stop", cues[0], 180)]
            expected.extend(checked(player, mask, 180))
            expected.extend(checked(common, 0, 180))
            expected.extend(checked(other, 0, 180))
            if scene_fade == 5:
                expected.append(("loss", 59))
            expect(f"finish result {result}, flags {flags}", events, expected)
        # Reuse the crash result outside the normal fade, changing one argument at a time.
        cpu.mem_write(context + 0x58, struct.pack("<I", 60))
        for common_mask, player_mask, fade in ((0, 0x48, 15), (1, 0x48, 180), (0, 0x49, 180)):
            events.clear()
            cpu.reg_write(UC_ARM_REG_R2, fade)
            call("Race_StopEffects", common_mask, player_mask)
            expect("keep crash outside the result fade", ("query", 328) in events, False)
    finally:
        cpu.mem_write(context + 0x4C, saved)
        for hook in hooks:
            cpu.hook_del(hook)
    print(f"Driver cues {cues}: start, scene stop and masked stops for zero to four riders")


def check_pitch(cpu, addr, context, driver, scale, cues=DRIVER_CUES, *, span=1000):
    """Run the speed branch through the sound library's track command writer."""
    state = addr["gRaceState"]
    effects = addr["Race_UpdateDriverEffects"]
    slot = addr["data_021278a0"]
    player, buffer = 0x02230000, 0x02230100
    commands = []

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def intercept(uc, pc, size, name):
        if name == "func_0208b02c":
            uc.reg_write(UC_ARM_REG_R0, buffer)
        elif name == "func_0208b08c":
            expect("command buffer", uc.reg_read(UC_ARM_REG_R0), buffer)
            commands.append(struct.unpack("<5I", uc.mem_read(buffer + 4, 20)))
        else:
            # Supply an in-range rival without constructing a camera.
            uc.reg_write(UC_ARM_REG_R0, 1)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def sample(speed, expected, *, course=1, phase=3, rider=0, blocked=False):
        commands.clear()
        cue = cues[rider]
        store(slot + 0x28, cue)
        store(slot + 0x14, 0x7FFF)
        store(driver + 0x1C0, speed)
        store(addr["data_ov029_0217ded4"], course)
        store(context + 0x50, phase)
        store(context + 0x84, int(blocked))
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_R6, driver)
        cpu.reg_write(UC_ARM_REG_R9, rider)
        # Stop just after the pitch call, before rival pan and volume or the next effect.
        stop = effects + (0x650 if rider else 0x734)
        cpu.emu_start(effects + 0x4F0, stop, count=200000)
        expect("end of pitch branch", cpu.reg_read(UC_ARM_REG_PC), stop)
        label = f"cue {cue}, course {course}, phase {phase}, speed {speed}"
        expect(label, commands, [] if expected is None else [(7, 0x02000003, 0xFFFF, 12, expected)])
        expect("stored pitch", struct.unpack("<h", cpu.mem_read(slot + 0x14, 2))[0],
               0x7FFF if expected is None else expected)
        expect("unchanged speed", struct.unpack("<I", cpu.mem_read(driver + 0x1C0, 4))[0], speed)

    # Supply an active cue and sequence player 3. Keep lookup and command packing intact.
    cpu.mem_write(slot, bytes(0x6C))
    store(slot + 4, player)
    store(player + 0x3C, 3)
    store(context + 0x104, 0)
    store(context + 0xE884, 0)
    store(state + 8, 100)
    hooks = []
    try:
        for name in ("func_0208b02c", "func_0208b08c", "func_ov028_02152560", "func_ov028_02152624"):
            pc = addr[name] & ~1
            hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc))
        limit = 100 + ((1365 * scale) >> 12)
        sample(0, 100)
        sample(40960, limit)
        sample(0xF000, 100 + scale // 2, phase=2)
        sample(0x1E000, 100 + scale)
        sample(40960, None, phase=1)
        sample(40960, None, blocked=True)
        for speed in (0, 40960):
            sample(speed, 800 + (959 * span >> 12), course=5)
        for offset, pitch in ((-0x37000, 800), (0x3E800, 800 + span // 2), (0xB4000, 800 + span)):
            store(context + 0xE884, offset & 0xFFFFFFFF)
            sample(40960, pitch, course=5)
            expect("unchanged object offset", struct.unpack("<i", cpu.mem_read(context + 0xE884, 4))[0], offset)
        sample(40960, None, course=5, phase=1)
        sample(40960, None, course=5, blocked=True)
        sample(40960, limit, course=6)
        store(context + 0xE884, 0)
        for rider in range(1, 4):
            sample(40960, limit, course=5, rider=rider)
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
    print(f"Pitch scale {scale}: base 100, loaner limit {limit}, course 5 player range 800..{800 + span}")


def check_input(cpu, addr, context, driver, call, prepare, mode):
    """Run the player and rival readers, then the speed and course 5 branches."""
    auto = mode in ("auto", "both")
    fast = mode in ("fast", "both")
    source = addr["data_ov028_0215b928"]
    course = addr["data_ov029_0217ded4"]

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))

    def word(address):
        return struct.unpack("<i", cpu.mem_read(address, 4))[0]

    def read_keys(keys):
        cpu.mem_write(source, struct.pack("<4H", 0x20, 0x10, keys, 0x40))
        before = bytes(cpu.mem_read(source, 8))
        call("Race_ReadPlayerKeys", context, 0)
        expected = keys | 1 if auto and not keys & 2 else keys
        expect("driver keys", struct.unpack("<H", cpu.mem_read(driver + 0x51C, 2))[0], expected)
        expect("shared keys", bytes(cpu.mem_read(source, 8)), before)

    def run(start, end):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.emu_start(start, end, count=200000)
        expect("end of race block", cpu.reg_read(UC_ARM_REG_PC), end)

    prepare(4, 0)
    for keys in (0, 1, 2, 3, 0x20, 0x112, 0x210):
        read_keys(keys)
    for number, control, flags in ((5, 0, 0), (1, 1, 0), (1, 0, 0x200)):
        store(course, number)
        store(driver + 0x570, control)
        store(driver + 0x56C, flags)
        store(driver + 0x51C, 0xFFFF)
        call("Race_ReadOpponentKeys", context, 0)
        expect("inactive rival", word(driver + 0x51C), 0)

    brake = 410 if mode == "brake" else 205
    drag = 12 if mode == "drag" else 6
    coast = 8192 - 4 * drag
    if mode in ("stock", "brake", "drag"):
        def update(keys, speed, expected):
            store(driver + 0x1C0, speed)
            store(driver + 0x764, 0)
            store(driver + 0x768, 0)
            read_keys(keys)
            call("func_ov029_0217049c")
            expect("previous speed", word(driver + 0x1C4), speed)
            expect(f"keys {keys} at {speed}", word(driver + 0x1C0), expected)
            return (word(driver + 0x56C) >> 6 & 1, word(driver + 0x764) & 1, word(driver + 0x768) & 1)

        prepare(4, 0)
        expect("drag and brake", (word(driver + 0x200), word(driver + 0x204)), (drag, brake))
        update(1, 0, 42)
        update(1, 40959, 40960)
        update(1, 40960, 40960)
        # Last speed with zero drag after the two Q12 multiplications.
        threshold = 835 if mode == "drag" else 1182
        update(0, threshold, threshold)
        update(0, threshold + 1, threshold)
        update(0, 16384, 16384 - 16 * drag)
        # Latch, start event and release event. Clear pending events between samples.
        expect("B at rest", update(2, 0, 0), (0, 0, 0))
        expect("press B", update(2, 8192, coast - brake), (1, 1, 0))
        expect("hold A+B", update(3, 8192, coast - brake), (1, 0, 0))
        expect("coast", update(0, 8192, coast), (0, 0, 1))
        expect("stop", update(2, 1, 0), (1, 1, 0))
        prepare(10, 0)
        update(2, 8192, 7750)
        for side, extra, stronger in ((7, 205, 13), (8, 410, 14), (9, 410, 14)):
            prepare(4, side)
            coefficient = stronger if mode == "drag" else 7
            expect(f"side {side} drag and brake", (word(driver + 0x200), word(driver + 0x204)),
                   (coefficient, brake + extra))

        # Vary just the divisor in emulated RAM across a rounding boundary.
        divisor = addr["gDuelRunnerFrames"] + 4 * 0x50 + 0x40
        original = bytes(cpu.mem_read(divisor, 4))
        expect("frame drag divisor", struct.unpack("<f", original)[0], 350 if mode == "drag" else 700)
        try:
            for value, coefficient in ((630, 7), (631, 6)):
                cpu.mem_write(divisor, struct.pack("<f", value))
                prepare(4, 0)
                expect(f"divisor {value}", word(driver + 0x200), coefficient)
                update(0, 8192, 8192 - 4 * coefficient)
        finally:
            cpu.mem_write(divisor, original)
        print(f"Beta Frame I: drag {drag}, brake {brake}, B at 8192 -> {coast - brake}, coast -> {coast}")

    prepare(4, 0)
    factors = addr["gRaceSpeedFactors"]
    for column in range(4):
        expect("factor pointer", word(addr["func_ov029_0217049c"] + 0x604 + 4 * column), factors + 4 * column)
    for counter, steps in ((599, (84 if fast else 42, 63, 67, 71, 76)), (600, (42, 38, 38, 38, 38))):
        for index, step in enumerate(steps):
            for keys, speed, result in ((1, 0, step), (0, 0, step if auto else 0), (2, 8192, coast - brake),
                                        (3, 8192, coast - brake)):
                store(driver + 0x560, index << 5)
                store(driver + 0x568, counter)
                store(driver + 0x1C0, speed)
                read_keys(keys)
                call("func_ov029_0217049c")
                expect(f"speed row {index}, counter {counter}, keys {keys}", word(driver + 0x1C0), result)

    # Advance along a supplied unit vector using the speed of a fresh launch.
    prepare(4, 0)
    read_keys(1)
    call("func_ov029_0217049c")
    store(driver + 0x104, -4096)
    store(driver + 0x10C, 0)
    store(driver + 0xBC, 0x10000)
    cpu.reg_write(UC_ARM_REG_R5, driver)
    move = addr["func_ov029_0216def8"]
    run(move + 0x1A8, move + 0x1E4)
    expect("rider X", word(driver + 0xBC), 0x10000 - (84 if fast else 42))

    # Enter the course branch after the normal speed update, before the next position copy.
    update = addr["func_ov029_02170f2c"]
    prepare(4, 0)
    for number, keys, boost, start, end in (
        (1, 1, 0, 0, 0),
        (5, 1, 0, 0, 0x2000),
        (5, 0, 0, 0x2000, 0x4000 if auto else 0x1800),
        (5, 0, 0, -0x400, 0x1C00 if auto else 0),
        (5, 2, 0, 0, -0x2000),
        (5, 3, 0, 0, -0x2000),
        (5, 1, 1, 0xB3000, 0xB4000),
        (5, 2, 0, -0x36000, -0x37000),
        (5, 2, 1, 0x2000, 0x2000),
    ):
        store(course, number)
        store(context + 0xE884, start)
        store(context + 0xE888, 0)
        store(driver + 0x528, boost)
        store(driver + 0x1C0, 0x1000)
        read_keys(keys)
        for reg, value in ((UC_ARM_REG_R4, context + 0xE000), (UC_ARM_REG_R5, context + 0xE884),
                           (UC_ARM_REG_R7, driver), (UC_ARM_REG_R8, 0), (UC_ARM_REG_R9, context),
                           (UC_ARM_REG_R10, context + 0xE888), (UC_ARM_REG_R11, -0x37000)):
            cpu.reg_write(reg, value)
        run(update + 0x188, update + 0x32C)
        expect("relative offset", word(context + 0xE884), end)
        expect("boost offset", word(context + 0xE888), boost * 0xC00)
        expect("speed floor", word(driver + 0x1C0), 0xD000 if number == 5 else 0x1000)
        if number == 5:
            display = driver + 0x1000
            store(context + 0xEBE0, 0)
            store(context + 0xEBF8, display)
            store(context + 0xEBF0, 0x5000)
            store(driver + 0xC4, 0x9000)
            cpu.reg_write(UC_ARM_REG_R10, driver)
            objects = addr["func_ov029_0216f318"]
            run(objects + 0xBB0, objects + 0xBF4)
            expect("object Z", word(display + 0x2C), 0xE000 + end)
            expect("rider Z", word(driver + 0xC4), 0x9000)


def check_steering(cpu, addr, loaded, slow, raised, quick, boost, jet, surface, pitch_scale=None, driver_cues=None,
                   controls=None, chip=None, course5_pitch=False, course_steering=None, bonus_controllers=(7,),
                   start_cost=1):
    state = addr["gRaceState"]
    options = addr["data_ov029_02180180"]
    source = addr["data_020b6d90"]
    context, driver, stop = 0x02200000, 0x02210000, 0x023F8000

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def word(address):
        return struct.unpack("<i", cpu.mem_read(address, 4))[0]

    def call(name, r0=driver, r1=0):
        cpu.reg_write(UC_ARM_REG_R0, r0)
        cpu.reg_write(UC_ARM_REG_R1, r1)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, stop)
        cpu.emu_start(addr[name], stop, count=200000)
        expect(name, cpu.reg_read(UC_ARM_REG_PC), stop)
        return cpu.reg_read(UC_ARM_REG_R0)

    use_loaner = False
    story_start = False

    def select_parts(uc, pc, size, data):
        key = uc.reg_read(UC_ARM_REG_R0)
        if key == 0x2788 and chip in ("stock", "rapid", "early", "short"):
            uc.reg_write(UC_ARM_REG_R0, int(story_start))
        else:
            expect("loaner flag", key, 0x2737)
            uc.reg_write(UC_ARM_REG_R0, int(use_loaner))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    entry = addr["Save_GetVariable"] & ~1
    hook = cpu.hook_add(UC_HOOK_CODE, select_parts, begin=entry, end=entry)
    store(addr["data_020b910c"] + 0x2C, 0x10001)
    store(state + 12, context)
    store(context, options)
    store(context + 0x178, driver)
    store(context + 0x4C, 1)

    def tick(keys):
        cpu.mem_write(driver + 0x51C, struct.pack("<H", keys))
        call("func_ov029_0217049c")
        return word(driver + 0x1C8)

    def prepare(frame, side, *, engine=1, controller=1, booster=0, slot6=0, loaner=False):
        nonlocal use_loaner
        use_loaner = loaner
        cpu.mem_write(source, bytes(0x2B4))
        store(source, 1)
        parts = bytearray(runner_parts(side))
        parts[:3] = bytes((frame, engine, controller))
        parts[5] = booster
        parts[6] = slot6
        cpu.mem_write(addr["gSaveProfile"] + 0x2E, bytes(parts))
        call("func_ov029_0216a43c")
        call("Race_InitDrivers")
        call("func_ov029_02166278")
        expect("course multiplier index", word(addr["data_ov029_0217ded4"]), 1)
        expect("first road", word(driver + 4), addr["data_ov029_0217deec"])
        expect("tuning copy", cpu.mem_read(driver + 0x1D0, 0x54) == cpu.mem_read(options + 0x20, 0x54), True)
        return tuple(word(driver + i) for i in (0x208, 0x20C, 0x210, 0x540))

    def check_turns(label, step, recovery, limit):
        to_limit = (limit + step - 1) // step
        to_center = (limit + recovery - 1) // recovery
        for keys, sign in ((0x20, 1), (0x10, -1)):
            for n in range(1, to_limit + 2):
                expect(f"{label} keys {keys} turn {n}", tick(keys), sign * min(n * step, limit))
            for n in range(1, to_center + 2):
                expect(f"{label} keys {keys} release {n}", tick(0), sign * max(limit - n * recovery, 0))
        return to_limit, to_center

    def check_course_steering():
        update = addr["func_ov029_0217049c"]
        for offset, field in ((0x620, "Step"), (0x624, "Return"), (0x628, "Limit")):
            table = addr[f"gRaceSteering{field}Factors"]
            expect(f"{field} pointer", word(update + offset), table)

        # Select the multiplier row on the first road, keeping the equipment and surface fixed.
        slow_course = course_steering == "slow"
        expect("unscaled equipment", prepare(4, 0), (*NORMAL, 70))
        course = addr["data_ov029_0217ded4"]
        for number in range(7):
            store(course, number)
            step, recovery, limit = NORMAL
            if number == 5:
                step, recovery, limit = 894785, 447392, 8589060
            elif number == 1 and slow_course:
                step = 74565
            turns, releases = check_turns(f"row {number}", step, recovery, limit)
            expect(f"row {number} speed", word(driver + 0x1C0), 0)
            if number in (1, 5):
                print(f"Row {number}: step {step}, limit in {turns} updates, centered in {releases}")

        store(course, 1)
        # The course edit also affects Alpha Frame I, unlike the frame-specific edit.
        expect("Alpha Frame I", prepare(1, 0), (745654, 559241, 22368256, 50))
        expect("Alpha Frame I on course 1", tick(0x20), 93207 if slow_course else 745654)

    def check_start_boost():
        early = chip in ("early", "short")
        duration = 4 if chip == "short" else 360
        course = addr["data_ov029_0217ded4"]

        def update(count, keys=1, timer=0, *, story=False, flags=0):
            nonlocal story_start
            story_start = story
            store(options + 8, flags)
            store(context + 0x14, count - 1)
            store(driver + 0x54C, timer & 0xFFFFFFFF)
            cpu.mem_write(driver + 0x51C, struct.pack("<H", keys))
            call("Race_UpdateStartBoost", context)
            expect("start counter", word(context + 0x14), count - int(word(course) == 5))
            return word(driver + 0x54C)

        def launch(keys=1):
            store(driver + 0x1C0, 0)
            tick(keys)
            return word(driver + 0x1C0)

        expect("start deadlines", struct.unpack("<4I", cpu.mem_read(addr["gRaceStartBoostLast"], 16)),
               (221, 223, 224, 225))
        for part in range(16):
            prepare(4, 0, slot6=part)
            expect(f"Rapid Chip rank for ID {part}", word(driver + 0x560) >> 14 & 3, max(0, part - 12))

        # Slot 6 ID, inclusive deadline, first A increment without and with the start boost.
        for part, last, normal, boosted in (
            (0, 221, 42, 672), (10, 221, 59, 936),
            (13, 223, 33, 528), (14, 224, 29, 464), (15, 225, 25, 400),
        ):
            prepare(4, 0, slot6=part)
            immediate = early and part >= 13
            for count in (1, 218, 219, 222, last, last + 1):
                active = (immediate or count >= 219) and count <= last
                label = f"chip {part}, update {count}"
                expect(label, update(count), duration if active else -1)
                expect(label + " speed", launch(), boosted if active else normal)
            for story in (False, True):
                for flags in (0, 1, 2):
                    blocked = story and flags == 1 and not immediate
                    expect("story gate", update(219, story=story, flags=flags), -1 if blocked else duration)

        expect("no throttle", update(219, 0), 0)
        expect("missed start stays missed", update(219, timer=-1), -1)
        expect("A and B on first press", update(219, 3), duration)
        for keys in (0, 1, 2, 3):
            expect("keep only with A and no B", update(226, keys, duration), duration if keys == 1 else -1)
        store(course, 5)
        expect("course 5 bypass", update(219), 0)
        store(course, 1)

        # Toru supplies the loaner over a profile with Quick Chip III.
        prepare(4, 0, slot6=12, loaner=True)
        expect("loaner chip", cpu.mem_read(addr["gRaceDefaults"] + 14, 1)[0], 0 if chip == "stock" else 13)
        expect("loaner start", update(1, story=True, flags=1), duration if early else -1)
        expect("loaner first A", launch(), {"stock": 42, "rapid": 33, "early": 528, "short": 528}[chip])

        if early:
            # From the normal update entry through the first driver's speed call.
            # Reset speed between samples to measure acceleration at the same point.
            block = addr["func_ov029_02170f2c"]
            lines = context + 0x5678
            store(lines, 0x80)
            cpu.mem_write(addr["data_ov028_0215b928"] + 4, struct.pack("<H", 1))

            def step(read_input=1):
                store(driver + 0x1C0, 0)
                cpu.reg_write(UC_ARM_REG_R0, context)
                cpu.reg_write(UC_ARM_REG_R1, read_input)
                cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
                cpu.emu_start(block, block + 0x188, count=200000)
                expect("after player speed", cpu.reg_read(UC_ARM_REG_PC), block + 0x188)
                return word(driver + 0x54C)

            for elapsed in range(1, (duration + start_cost - 1) // start_cost + 2):
                remaining = max(0, duration - elapsed * start_cost)
                expect("remaining start boost", step(), remaining)
                expect("speed lines", word(lines), 0xA0 if remaining > 0 else 0x80)
                expect("first increment", word(driver + 0x1C0), 528 if remaining > 0 else 33)

            # The native decrement clears the line bit even on a partial final step.
            for timer in sorted({-1, 0, 1, start_cost - 1, start_cost, min(start_cost + 1, 0x7FFFFFFF), 0x7FFFFFFF}):
                store(driver + 0x54C, timer & 0xFFFFFFFF)
                store(lines, 0xA0 if timer > 0 else 0x80)
                remaining = max(0, timer - start_cost) if timer > 0 else timer
                expect(f"timer from {timer}", step(), remaining)
                expect("unrelated line flags preserved", word(lines), 0xA0 if remaining > 0 else 0x80)

            # Input suppression and AI control skip the player reader but still spend the native tick.
            flags = word(driver + 0x56C)
            for read_input, bits, control in ((0, 0, -1), (1, 4, -1), (1, 8, -1), (1, 0, 1)):
                store(driver + 0x54C, 3)
                store(driver + 0x56C, (flags | bits) & 0xFFFFFFFF)
                store(driver + 0x570, control & 0xFFFFFFFF)
                expect("native cost without player input", step(read_input), 2)
                expect("lines remain active", word(lines), 0xA0)
            store(driver + 0x56C, flags & 0xFFFFFFFF)
            store(driver + 0x570, 0xFFFFFFFF)
            store(lines, 0x80)

            # A second player reader must not charge the first rider or its own timer.
            other = driver + 0x1000
            store(context + 0x17C, other)
            store(other + 0x54C, 3)
            call("Race_ReadPlayerKeys", context, 1)
            expect("second rider", (word(other + 0x54C), word(driver + 0x54C)), (3, 2))

            # Isolate the index guard with a synthetic timer on driver 1.
            store(driver + 0x54C, 1)
            store(driver + 0x1C0, 0)
            cpu.reg_write(UC_ARM_REG_R6, context + 0x555C)
            cpu.reg_write(UC_ARM_REG_R7, driver)
            cpu.reg_write(UC_ARM_REG_R8, 1)
            cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
            cpu.emu_start(block + 0x130, block + 0x188, count=200000)
            expect("after rival speed", cpu.reg_read(UC_ARM_REG_PC), block + 0x188)
            expect("rival skips decrement", (word(driver + 0x54C), word(lines), word(driver + 0x1C0)), (1, 0x80, 528))
            print(f"Start boost: {duration} ticks, player cost {start_cost}, normal acceleration at zero, "
                  "rival timer unchanged")

    def check_chips():
        strong = chip == "strong"
        table = addr["gDuelRunnerChips"]
        expect("slot 6 pointer", word(addr["DuelRunner_ApplyEquipment"] + 0xF9C), table)
        for part in range(16):
            prepare(4, 0, slot6=part)
            index = part - 9 if 10 <= part <= 12 else 0
            expect(f"slot 6 ID {part}", word(driver + 0x560) >> 5 & 7, index)

        def step(speed, keys=1):
            store(driver + 0x1C0, speed)
            tick(keys)
            return word(driver + 0x1C0)

        # The profile selects the row. Cross 600 through the phase gate in the effects update.
        def advance(phase):
            store(context + 0x50, phase)
            cpu.reg_write(UC_ARM_REG_R7, state)
            cpu.reg_write(UC_ARM_REG_R6, driver)
            cpu.reg_write(UC_ARM_REG_R5, 0)
            cpu.reg_write(UC_ARM_REG_R4, 1)
            block = addr["Race_UpdateDriverEffects"]
            cpu.emu_start(block + 0xAA0, block + 0xB58, count=100)
            expect("end of counter block", cpu.reg_read(UC_ARM_REG_PC), block + 0xB58)

        # Frame, chip, first curve increment, early and late increments, equipment maxSpeed.
        for frame, part, base, early, late, limit in (
            (4, 0, 42, 42, 42, 36864),
            (4, 10, 95 if strong else 39, 143 if strong else 59, 85 if strong else 35, 38625),
            (4, 11, 33, 53, 30, 38830),
            (4, 12, 29, 49, 26, 38912),
            (10, 10, 207 if strong else 85, 311 if strong else 128, 186 if strong else 76, 47104),
            (10, 11, 91, 146, 82, 49152),
            (10, 12, 97, 165, 87, 51200),
        ):
            prepare(frame, 0, slot6=part)
            label = f"frame {frame}, chip {part}"
            expect(label + " tuning", (word(driver + 0x1D4), word(driver + 0x21C)), (base, limit))
            expect(label + " launch", step(0), early)
            expect(label + " brake", step(8192, 2), 7963 if frame == 4 else 7750)
            road = word(driver + 4)
            expect("first road flags", word(road + 0x60), 0)
            store(driver + 0x568, 599)
            for phase, count in ((2, 599), (3, 600)):
                advance(phase)
                expect("phase counter", word(driver + 0x568), count)
                for flag in (0, 1, 2, 4):
                    store(road + 0x60, flag)
                    # Start at the floor imposed by bit 0. No object contacts are dispatched.
                    increment = early if count < 600 else (base if flag == 1 else late)
                    expect(f"{label} at {count}, flag {flag}", step(4096), 4096 + increment)
                store(road + 0x60, 0)
            print(f"{label}: first A {early}, at 600 {late}")

        # Isolate Quick Chip I's load without changing the rank or percentages.
        load = table + 10 * 0x40 + 0x20
        expect("chip load", word(load), 8)
        try:
            store(load, 0)
            prepare(4, 0, slot6=10)
            expect("weightless Quick Chip I", step(0), 216 if strong else 89)
        finally:
            store(load, 8)

        # Select the story loaner over a profile with Quick Chip III.
        prepare(4, 0, slot6=12, loaner=True)
        expect("loaner chip", cpu.mem_read(addr["gRaceDefaults"] + 14, 1)[0], 0 if chip == "stock" else 10)
        expect("loaner launch", step(0), {"stock": 42, "loaner": 59, "strong": 143}[chip])

    def check_curve():
        first, second, third, last = (61, 33, 20, 8) if raised else (86 if quick else 42, 23, 14, 5)
        engine_limit = addr["gDuelRunnerEngines"] + 0x30 + 0x2C
        first_threshold = addr["gDuelRunnerControllers"] + 0x4C + 0x2C
        expect("DWE-L100 speed limit", word(engine_limit), 10)
        expect("KPC-200 first threshold", word(first_threshold), 3)

        def accelerate(speed, expected):
            store(driver + 0x1C0, speed)
            tick(1)
            expect(f"A at {speed}", word(driver + 0x1C0), expected)

        steering = FULL if raised else NORMAL
        expect("loaner steering and life", prepare(4, 0), (*steering, 70))
        expect("speed curve", struct.unpack("<10i", cpu.mem_read(driver + 0x1D0, 40)),
               (12288, first, 24576, second, 36864, third, 20480, last, 40960, last))
        for speed, result in ((0, first), (12287, 12288), (12288, 12288 + second),
                              (24576, 24576 + third), (36864, 36864 + last), (40959, 40960), (40960, 40960)):
            accelerate(speed, result)
        print(f"KPC-200: first A {first}, second increment {second}, unboosted speed limit 40960")
        if raised:
            return

        # The edit follows controller 1 across engines. Controller 2 stays unchanged.
        prepare(4, 0, engine=2)
        accelerate(0, 49 if quick else 24)
        accelerate(49151, 49152)
        prepare(4, 0, controller=2)
        accelerate(0, 56)
        accelerate(12288, 12310)

        # Change only the threshold, then only the engine limit in emulated RAM.
        try:
            store(first_threshold, 2)
            expect("earlier transition", prepare(4, 0), (*NORMAL, 70))
            accelerate(8191, 8192)
            accelerate(8192, 8215)
            store(first_threshold, 3)
            store(engine_limit, 8)
            expect("lower speed limit", prepare(4, 0), (*NORMAL, 70))
            expect("clipped curve", struct.unpack("<10i", cpu.mem_read(driver + 0x1D0, 40)),
                   (12288, first, 24576, 23, 32768, 14, 0, 0, 0, 0))
            accelerate(32767, 32768)
            accelerate(32768, 32768)
        finally:
            store(first_threshold, 3)
            store(engine_limit, 10)

    def check_load():
        # Keep the first 60 in the common part header separate from the actual capacity.
        frame = addr["gDuelRunnerFrames"] + 4 * 0x50
        capacity = 100 if raised else 60
        expect("frame load field", word(frame + 0x20), 60)
        expect("frame capacity", word(frame + 0x3C), capacity)
        expect("base steering", struct.unpack("<ffi", cpu.mem_read(frame + 0x30, 12)), (1.0, 0.5, 30))
        expect("slot 1 load", word(addr["gDuelRunnerEngines"] + 0x30 + 0x20), 60)
        expect("slot 2 load", word(addr["gDuelRunnerControllers"] + 0x4C + 0x20), 10)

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
        print(f"Beta Frame I: capacity {capacity}, load penalties and breakpoints OK")

    def check_slow_road():
        prepare(4, 0)
        road = word(driver + 4)
        original = word(road + 0x60)
        store(context + 0x7424, 0)  # No objects, including the type 4 patch.
        store(driver + 0x200, 0)  # No drag.
        store(driver + 0x70C, 1)  # Obstacle cooldown does not prevent this penalty.

        def read(offset):
            return word(driver + offset)

        def write(offset, value):
            store(driver + offset, value)

        def dispatch():
            for offset in (0x764, 0x768, 0x770):
                write(offset, 0)
            call("Race_DispatchObjectContacts", context, 0)
            return tuple(read(i) for i in (0x770, 0x74C, 0x764, 0x768))

        # Run the entry and repeat loops with the same registers as the driver update.
        def entry():
            start = addr["func_ov029_02170f2c"]
            cpu.reg_write(UC_ARM_REG_R4, 0)
            cpu.reg_write(UC_ARM_REG_R5, 1)
            cpu.reg_write(UC_ARM_REG_R7, driver)
            cpu.reg_write(UC_ARM_REG_R8, 0)
            cpu.emu_start(start + 0x6F4, start + 0x788, count=500)
            expect("end of contact entry", cpu.reg_read(UC_ARM_REG_PC), start + 0x788)

        def repeat():
            start = addr["Race_UpdateDriverEffects"]
            cpu.reg_write(UC_ARM_REG_R4, 1)
            cpu.reg_write(UC_ARM_REG_R5, 0)
            cpu.reg_write(UC_ARM_REG_R6, driver)
            cpu.emu_start(start + 0xB58, start + 0xBCC, count=500)
            expect("end of contact repeat", cpu.reg_read(UC_ARM_REG_PC), start + 0xBCC)

        hit = (1, 1, 0x100, 0x100)
        clear = (0, 0, 0, 0)
        for speed in (0x1FFF, 0x2000, 0x2001, 0x5000):
            write(0x1C0, speed)
            expect("loaded road contact", dispatch(), hit if original == 2 else clear)
            tick(0)
            expected = (speed * 3686 + 2048) >> 12 if original == 2 and speed > 0x2000 else speed
            expect("road speed", (read(0x1C0), read(0x1C4)), (expected, speed))
            expect("life on road", read(0x540), 70)

        # Compare route, slow and boost bits independently of the course list.
        for flags, contact in ((0, clear), (4, clear), (2, hit), (6, hit), (3, (1, 1, 0x2102, 0x100))):
            store(road + 0x60, flags)
            write(0x1C0, 0x5000)
            write(0x758, 0)
            expect(f"road flags {flags}", dispatch(), contact)
            expect("road boost timer", read(0x758), 180 if flags == 3 else 0)

        store(road + 0x60, 2)
        write(0x758, 0)
        for timer, kind in ((1, 1), (1, 2), (1, 3), (0, 2), (0, 3)):
            protected = timer and kind in (2, 3)
            write(0x534, timer)
            write(0x538, kind)
            write(0x1C0, 0x5000)
            expect("protected road", dispatch(), (1, 0, 0, 0) if protected else hit)
            tick(0)
            expect("protected speed", read(0x1C0), 0x5000 if protected else 0x47FE)

        gentle = surface == "gentle"
        first, cost, interval = (1, 1, 60) if gentle else (2, 2, 30)
        write(0x534, 6)
        write(0x538, 2)
        write(0x76C, 0)
        expect("protected entry", dispatch(), (1, 0, 0, 0))
        entry()
        expect("entry cost", (read(0x534), read(0x76C)), (6 - first, 1))
        dispatch()
        entry()
        expect("no second entry cost", read(0x534), 6 - first)
        for _ in range(interval - 1):
            repeat()
        expect("before repeat", (read(0x534), read(0x774)), (6 - first, interval - 1))
        repeat()
        expect("repeat cost", (read(0x534), read(0x774)), (6 - first - cost, 0))
        write(0x534, 1)
        write(0x56C, 2)
        write(0x774, interval - 1)
        repeat()
        expect("expiry during contact", (read(0x534), read(0x56C)), (0, 0))
        expect("unprotected on same road", dispatch(), hit)
        store(road + 0x60, 0)
        expect("leave slow road", dispatch(), clear)
        entry()
        expect("contact cleared", read(0x76C), 0)
        store(road + 0x60, 2)
        write(0x534, 1)
        write(0x56C, 2)
        dispatch()
        entry()
        expect("protection expires", (read(0x534), read(0x56C)), (0, 0))
        expect("next contact", dispatch(), hit)
        store(road + 0x60, original)

        # The remaining five slots use the same loops with independent counters.
        for index, (initial, recurring, period) in enumerate(
            ((3, 3, 30), (3, 3, 30), (10, 0, 30), (30, 0, 30), (4, 4, 9)), 1
        ):
            write(0x534, 100)
            write(0x770, 1 << index)
            entry()
            counter = 0x774 + 4 * index
            expect("other entry", (read(0x534), read(counter)), (100 - initial, 0))
            write(counter, period - 2)
            repeat()
            expect("other interval", read(counter), period - 1)
            repeat()
            expect("other cost", (read(0x534), read(counter)), (100 - initial - recurring, 0))
        print(f"Road contact: entry {first}, repeat {cost} every {interval} updates")

    def check_surface():
        # Keep the loader's flags and the linked effect table intact.
        prepare(10, 0)
        store(context + 0x7424, 0)
        for speed in (0, 0x7000, 0x7001):
            active = surface == "opening" and speed <= 0x7000
            store(driver + 0x1C0, speed)
            store(driver + 0x758, 0)
            store(driver + 0x764, 0)
            call("Race_DispatchObjectContacts", context, 0)
            expected = max(speed, 0x1000) if active else speed
            expect("surface speed", word(driver + 0x1C0), expected)
            expect("surface timer", word(driver + 0x758), 180 if active else 0)
            expect("surface events", word(driver + 0x764), 0x2002 if active else 0)
            if speed == 0:
                tick(1)
                expect("first A after contact", word(driver + 0x1C0), 0x1000 + 976 if active else 61)
                expect("remaining duration", word(driver + 0x758), 179 if active else 0)
            expect("life", word(driver + 0x540), 80)

    if surface:
        if surface in ("stock", "opening"):
            check_surface()
        if surface != "opening":
            check_slow_road()
        cpu.hook_del(hook)
        return

    def check_jet():
        def read(offset):
            return word(driver + offset)

        def write(offset, value):
            store(driver + offset, value)

        def dispatch():
            call("Race_DispatchObjectContacts", context, 0)

        # The first road has no boost flag. Set it in RAM, without any nearby objects.
        count = context + 0x7424
        obj = context + 0x7428
        for part, duration in ((0, 180), (1, 180), (7, 0 if jet == "disabled" else 360), (8, 540), (9, 720)):
            prepare(10, 0, booster=part)
            road = read(4)
            expect("ordinary road", word(road + 0x60), 0)
            store(count, 0)
            store(road + 0x60, 1)
            for speed in (0xFFF, 0x1000, 0x7000, 0x7001):
                write(0x1C0, speed)
                write(0x758, 0)
                write(0x764, 0)
                dispatch()
                expect(f"road speed {speed}", read(0x1C0), max(speed, 0x1000))
                expect(f"road timer for part {part}", read(0x758), duration if speed <= 0x7000 else 0)
                expect("road events", read(0x764), 0x2002 if speed <= 0x7000 else 0)
            store(road + 0x60, 0)

            # A type 9 pad on the same road accepts higher speeds. Use its first corner.
            distances = word(road + 0x5C)
            store(road + 0x5C, 0x02260000)  # Zero distance between two points on this row.
            store(count, 1)
            cpu.mem_write(obj, bytes(0x3E0))
            store(obj, 10)
            store(obj + 4, road)
            store(obj + 8, read(0))
            store(obj + 0x3D0, 0x02220000)
            cpu.mem_write(obj + 0x48, bytes(cpu.mem_read(driver + 0xBC, 12)))
            write(0x554, 2)
            dispatch()
            expect("type 10", (read(0x758), read(0x764), read(0x554)), (0, 0, 2))
            store(obj, 9)
            dispatch()
            expect(f"pad timer for part {part}", read(0x758), duration)
            expect("pad events", read(0x764), 0x2002)
            expect("pad speed", read(0x1C0), 0x7001)
            expect("player effect count", read(0x554), 1)
            write(0x1C0, 0)
            tick(1)
            expect("after pad", (read(0x1C0), read(0x758)), (976 if duration else 61, max(duration - 1, 0)))
            write(0x74C, 0x20)
            write(0x758, 0)
            dispatch()
            expect("repeat contact", (read(0x758), read(0x554)), (duration, 1))
            store(obj + 0x18, 4096)
            write(0xBC, (read(0xBC) + 4096) & 0xFFFFFFFF)
            write(0x758, 0)
            dispatch()
            expect("outside pad", (read(0x758), read(0x74C) & 0x20), (0, 0))
            store(count, 0)
            store(road + 0x5C, distances)
            expect("life", read(0x540), 80)
            print(f"Slot 5 ID {part}: road and pad timer {duration}")

        # Contact boost accelerates without A. The multiplier drops from 16 to 4 at 0x8000.
        prepare(10, 0, booster=7)
        for speed, result in ((0x7FFF, 33087), (0x8000, 32848)):
            write(0x1C0, speed)
            write(0x758, 1)
            tick(0)
            expect("last boost update", (read(0x1C0), read(0x758)), (result, 0))

    if chip:
        if chip in ("stock", "rapid", "early", "short"):
            check_start_boost()
        if chip not in ("rapid", "early", "short"):
            check_chips()
        cpu.hook_del(hook)
        return

    if course_steering:
        check_course_steering()
        cpu.hook_del(hook)
        return

    if controls:
        check_input(cpu, addr, context, driver, call, prepare, controls)
        cpu.hook_del(hook)
        return

    if driver_cues:
        cues = (345, 319, 346, 347) if driver_cues == "swap" else DRIVER_CUES
        cpu.hook_del(hook)
        impacts = (327, 326) if driver_cues == "swap-impact" else (326, 327)
        check_driver_cues(cpu, addr, context, driver, call, cues, impacts,
                          fade_crash=driver_cues in ("fade-crash", "fade-both"),
                          fade_alt=driver_cues in ("fade-alt", "fade-both"))
        check_pitch(cpu, addr, context, driver, 5000, cues)
        return

    if course5_pitch:
        pitch_scale = 5000
    if pitch_scale is not None:
        check_defaults(cpu, addr, 0, pitch_scale=pitch_scale)
        check_curve()
        prepare(4, 0)
        cpu.hook_del(hook)
        check_pitch(cpu, addr, context, driver, pitch_scale, span=500 if course5_pitch else 1000)
        return

    if jet:
        check_jet()
        cpu.hook_del(hook)
        return

    if boost:
        check_boosts(prepare, tick, lambda offset: word(driver + offset),
                     lambda offset, value: store(driver + offset, value), boost == "strong")
        cpu.hook_del(hook)
        return

    check_part_tables(cpu, addr, call, quick, bonus_controllers)
    if not slow:
        check_curve()
        if not quick:
            check_load()

    for frame, side, stock, edited, recovery, limit, life in CASES:
        step = edited if slow else stock
        if raised and frame == 4:
            step, recovery, limit = NORMAL if side == 6 else FULL
        label = f"frame {frame}, side {side}"
        expect(label, prepare(frame, side), (step, recovery, limit, life))
        expect("centered", word(driver + 0x1C8), 0)
        to_limit, to_center = check_turns(label, step, recovery, limit)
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
    edits.add_argument("--chip", choices=("stock", "loaner", "strong", "rapid", "early", "short"),
                       help="check the original loaner, Quick Chip I bonuses or Rapid Chip start timing")
    edits.add_argument("--course-steering", choices=("stock", "slow"),
                       help="check the original steering tables or a course 1 step factor of 512")
    edits.add_argument("--controls", choices=("stock", "auto", "fast", "both", "brake", "drag"),
                       help="test throttle, early acceleration, a 0.1 brake step or a 350 drag divisor on Beta Frame I")
    edits.add_argument("--driver-cues",
                       choices=("stock", "swap", "swap-impact", "fade-crash", "fade-alt", "fade-both"),
                       help="check rider and impact sounds and the crash fade policy")
    edits.add_argument("--course5-pitch", action="store_true", help="expect the 500-unit range on course 5")
    edits.add_argument("--pitch-scale", type=int, choices=(5000, 2696), help="check the speed-dependent track pitch")
    edits.add_argument("--surface", choices=("stock", "opening", "slow", "gentle"),
                       help="expect stock roads, a boost, a slow road or a slow road with lower effect costs")
    edits.add_argument("--jet", choices=("stock", "disabled"), help="expect Turbo Jet I contact boost of 360 or 0")
    edits.add_argument("--boost", choices=("stock", "strong"), help="check slot 5 with Booster I at 3x or 6x")
    edits.add_argument("--bonus-controllers", type=int, nargs="*", choices=range(1, 8), default=(7,),
                       help="slot 2 IDs with the pickup bonus, empty for none")
    edits.add_argument("--quick-start", action="store_true", help="expect KPC-200 first acceleration 0.03")
    edits.add_argument("--raised-capacity", action="store_true", help="expect Beta Frame I load capacity 100")
    edits.add_argument("--slow", action="store_true", help="expect Beta Frame I steering step 0.125")
    parser.add_argument("--start-cost", type=int, help="expected player cost per input update with --chip early or short")
    args = parser.parse_args()
    if args.start_cost is not None and (args.chip not in ("early", "short") or not 1 <= args.start_cost <= 0x7FFFFFFF):
        parser.error("--start-cost requires --chip early or short and a positive signed 32-bit value")
    for root in args.links:
        files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
        check = partial(check_steering, slow=args.slow, raised=args.raised_capacity,
                        quick=args.quick_start, boost=args.boost, jet=args.jet, surface=args.surface,
                        pitch_scale=args.pitch_scale, driver_cues=args.driver_cues, controls=args.controls,
                        chip=args.chip, course5_pitch=args.course5_pitch, course_steering=args.course_steering,
                        bonus_controllers=args.bonus_controllers, start_cost=args.start_cost or 1)
        check_archive(root, files[race_road.ARCHIVE], first_course=check,
                      surface="slow" if args.surface == "gentle" else args.surface)
        if args.chip in ("rapid", "early", "short"):
            print(f"{root} OK: {args.chip}, 16 slot 6 IDs, start windows, cancellation, story gate and loaner speed")
        elif args.chip:
            print(f"{root} OK: chip mode {args.chip}, 16 slot 6 IDs, phase counter, road flags and braking")
        elif args.course_steering:
            print(f"{root} OK: {args.course_steering} steering, seven course rows and two frames")
        elif args.controls:
            print(f"{root} OK: {args.controls} controls, braking, five factor rows and course 5 object offset")
        elif args.driver_cues:
            print(f"{root} OK: {args.driver_cues} driver cues, pitch and stop masks")
        elif args.pitch_scale is not None or args.course5_pitch:
            print(f"{root} OK: speed curve, driver cues, track commands and course 5 override")
        elif args.surface:
            print(f"{root} OK: {args.surface} road effects, route pointers and opening contact")
        elif args.jet:
            print(f"{root} OK: road and type 9 contact boost, speed boundaries and life")
        elif args.boost:
            print(f"{root} OK: boost activation, steering, speed and expiry across 13 slot 5 IDs")
        else:
            print(f"{root} OK: both directions, saturation, release and life for {len(CASES)} part combinations")


if __name__ == "__main__":
    main()
