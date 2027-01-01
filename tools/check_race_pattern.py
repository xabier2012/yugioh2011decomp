"""Check course 5 object selection, pickup values and DP on both return paths."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import STACK, Machine, expect
from check_race_steering import controller_table
from check_rpg_paths import StoryReplay
from check_shift import overlays
from check_story_dp import DUEL_POINTS, MAX_DP, balance, signed, transaction
from check_story_race_limit import ROM, prepare, records
from check_story_rewards import presentation
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_SP

LAN03 = ("lan03.lzws", 0x47BB)
RETURN_PATH = b"data/black01.ws"
TABLES = ("data_ov029_0217821c", "data_ov029_021783d4", "data_ov029_021785b8")


def compare(base, link, pattern):
    files = pac.nitrofs_files((base / ROM).read_bytes())
    original = StoryReplay(base, files)
    edited = original
    if base != link:
        expect("unchanged NitroFS", pac.nitrofs_files((link / ROM).read_bytes()) == files, True)
        edited = StoryReplay(link, files)
    cases = records(files)
    expect("lan03 request", cases[LAN03], ((4, 0, 0, 60), RETURN_PATH))
    cases.update({
        "other course": ((3, 0, 0, 60), RETURN_PATH),
        "other mode": ((4, 3, 0, 60), RETURN_PATH),
        "other lineup": ((4, 0, 1, 60), RETURN_PATH),
        "shorter": ((4, 0, 0, 59), RETURN_PATH),
        "longer": ((4, 0, 0, 61), RETURN_PATH),
        "other return": ((4, 0, 0, 60), b"data/crs01.ws"),
        "no return": ((4, 0, 0, 60), b""),
    })
    for label, (words, name) in cases.items():
        expected = prepare(original, words, name)
        expect(f"{label} original pattern", struct.unpack_from("<I", expected, 0x2B0)[0], 0)
        actual = expected[:] if edited is original else prepare(edited, words, name)
        if label == LAN03:
            struct.pack_into("<I", expected, 0x2B0, pattern)
            settings = bytes(actual)
        expect(f"{label} complete settings", actual == expected, True)
    return settings


def race_machine(link, overlay, *, modules=None):
    game = Machine(link, duel=False, hooks=[])
    if modules is None:
        modules = overlays((link / ROM).read_bytes())
    for module in ("ov028", overlay):
        game.cpu.mem_write(modules[module][1], (link / f"build/arm9_{module}.bin").read_bytes())
    return game


def check_controllers(game, settings, bonus_controllers):
    """Compare every slot 2 ID with its original tuning, including a stale bonus bit."""
    cpu, addr = game.cpu, game.addr
    table = addr["gDuelRunnerControllers"]
    original = bytes(cpu.mem_read(addr["data_ov028_0215a3cc"], 8 * 0x4C))
    active = bytes(cpu.mem_read(table, len(original)))
    expect("only selected controller variants", active == controller_table(original, bonus_controllers), True)
    source = addr["data_020b6d90"]

    def equip(engine, controller):
        cpu.mem_write(source, settings)
        # Start with the opposite bit to catch failure to clear a previous bonus.
        cpu.mem_write(source + 0xB8, struct.pack("<I", 0 if controller in bonus_controllers else 0x200))
        cpu.mem_write(addr["gSaveProfile"] + 0x2E, bytes((4, engine, controller)) + bytes(7) + b"\xff" * 28)
        game.call("DuelRunner_ApplyEquipment", thumb=False)
        return cpu.mem_read(source, len(settings))

    flags = set()
    for controller in range(8):
        for engine in (1, 7):
            label = f"engine {engine}, controller {controller}"
            actual = equip(engine, controller)
            word, = struct.unpack_from("<I", actual, 0xB8)
            bonus = 0x200 if controller in bonus_controllers else 0
            expect(label, word & 0x300, bonus | (0x100 if engine == 7 else 0))
            if (controller == 7) != bool(bonus):
                # Replay only the changed IDs with the original race table in emulated RAM.
                try:
                    cpu.mem_write(table, original)
                    expected = equip(engine, controller)
                finally:
                    cpu.mem_write(table, active)
                expected[0xB9] ^= 2
                expect(f"{label} unchanged tuning outside bit 9", actual == expected, True)
            if engine == 1:
                flags.add(word)
                print(f"controller {controller}: bonus {bool(bonus)}")
    return sorted(flags)


def export_pickups(game, pattern, values, multiplier, flags, initial, *, close=None):
    """Supply one contact per card type, then the requested prefix of the three DP objects."""
    cpu, addr = game.cpu, game.addr

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def word(address):
        return int.from_bytes(cpu.mem_read(address, 4), "little")

    context, driver = 0x02200000, 0x02215000
    options = addr["data_ov029_02180180"]
    slot = addr["data_ov029_0217dee4"]
    first = addr[TABLES[pattern]]
    result = addr["data_020b6d90"]
    effects = addr["data_020b910c"]
    dp = addr["gSaveProfile"] + DUEL_POINTS
    store(addr["gRaceState"] + 12, context)
    cpu.mem_write(context, bytes(0x20000))
    store(context, options)
    store(context + 0x178, driver)
    store(context + 0x4C, 1)
    store(context + 0xEBC8, driver + 0x2000)
    store(context + 12, initial)
    store(options + 0xB8, flags)
    store(dp, 1234)
    store(context + 0x58, 0xFFFFFFFF)
    store(driver + 0x540, 1)
    store(effects + 0x34, 0)
    store(slot, first)
    total = initial
    for index in range(2 + len(values)):
        store(driver + 0x764, 0)
        store(context + 0xEBDC, 3)
        store(context + 0xEBE0, index)
        store(context + 0xEBF8 + 8 * index, driver + 0x3000)
        game.call("func_ov029_0216f318", context, driver, thumb=False)
        if index >= 2:
            total = (total + values[index - 2]) & 0xFFFFFFFF
        expect("pickup flag", word(driver + 0x764), 0x02000000 if index >= 2 else 0x04000000)
        expect("all counters", tuple(word(context + i) for i in (4, 8, 12, 16)),
               (int(index >= 1), 1, total, max(0, index - 1)))
    if close is None:
        game.call("Race_ExportResult", thumb=False)
    else:
        close(game, context)
    final = total * (multiplier if flags & 0x200 else 1) & 0xFFFFFFFF
    expect("total in context", word(context + 12), final)
    expect("result counters", tuple(word(result + i) for i in (0x38, 0x3C, 0x40, 0x44)), (final, len(values), 1, 1))
    expect("result halfword", word(effects + 0x3A) & 0xFFFF, final & 0xFFFF)
    expect("course tag", word(result + 0x30), word(options + 0x2AC) | (0x4000 if flags & 0x100 else 0))
    expect("DP after export", word(dp), 1234)
    mode = word(options + 4) if close else 5
    expect("returned mode and pattern", (word(result + 4), word(result + 0x34)), (mode, pattern))
    return bytes(cpu.mem_read(result, 0x60)), final


def check_objects(link, settings, pattern, values, multiplier, bonus_controllers):
    game = race_machine(link, "ov029")
    cpu, addr = game.cpu, game.addr

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def word(address):
        return int.from_bytes(cpu.mem_read(address, 4), "little")

    context, driver = 0x02200000, 0x02215000
    options = addr["data_ov029_02180180"]
    slot = addr["data_ov029_0217dee4"]
    first = addr[TABLES[pattern]]
    store(addr["gRaceState"] + 12, context)
    store(addr["data_ov029_0217ded4"], 5)
    cpu.mem_write(options, settings)
    expect("pickup table", cpu.mem_read(addr["gRacePickupValues"], 12), struct.pack("<3I", *values))
    for count, seed, choices in (
        (4, 66, (2, 3, 4)), (5, 66, (2, 3, 4)),
        (4, 1, (2, 2, 3)), (5, 1, (2, 3, 3)),
    ):
        cpu.mem_write(context, bytes(0x20000))
        store(context, options)
        store(context + 0x178, driver)
        store(context + 0x4C, 1)
        store(context + 0xEBC8, driver + 0x2000)
        store(slot, 0)
        # Stop just after table selection, before setup needs loaded road geometry.
        setup = addr["func_ov029_02166278"]
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.emu_start(setup, setup + 0xD4, count=500)
        expect("setup stop", cpu.reg_read(UC_ARM_REG_PC), setup + 0xD4)
        expect("timing table", word(slot), first)

        # Phase zero avoids unrelated random calls. The two counters select
        # the second group of weight rows once their sum reaches five.
        store(context + 4, count)
        store(context + 0xEBE0, 0xFF)
        game.call("srand", seed)
        game.call("func_ov029_0216f318", context, driver, thumb=False)
        index = choices[pattern]
        expect("object index", word(context + 0xEBE0), index)
        expect("timing row", word(slot), first + (0x2C if pattern else 0))
        expect("elapsed ticks", word(context + 0xE8B0), int(pattern == 0))

        # Skip the animation and put the active object at the rider's position.
        store(context + 0xEBDC, 3)
        store(context + 0xEBF8 + 8 * index, driver + 0x3000)
        game.call("func_ov029_0216f318", context, driver, thumb=False)
        expect("collected state", word(context + 0xEBDC), 100)
        expect("collection flag", word(driver + 0x764), 0x02000000)
        value = values[index - 2]
        expect("value and count", (word(context + 12), word(context + 16)), (value, 1))
        print(f"seed {seed}, counter sum {count}: object {index}, value {value}")

    # Use a fresh context for each export. The multiplier updates the total in place.
    result = addr["data_020b6d90"]
    effects = addr["data_020b910c"]
    equipment = check_controllers(game, settings, bonus_controllers)

    reports = []
    store(options + 4, 5)  # Course 5 overrides the requested mode during setup.
    # Export once for each distinct equipment word, even if several controllers share it.
    cases = [(flags, 0) for flags in equipment]
    cases.extend(((0x100, 0), (0x300, 65535), (0, 0xFFFFFFFF)))
    for flags, initial in cases:
        report, final = export_pickups(game, pattern, values, multiplier, flags, initial)
        print(f"flags {flags:#x}, initial {initial}: total {final}, halfword {final & 0xFFFF}")
        if not initial and flags in equipment:
            expect("success", word(effects + 0x34) & 2, 0)
            reports.append((report, final))
    check_results(game, context, driver, options, result, effects)
    return reports


def check_results(game, context, driver, options, result, effects):
    """Cover the other fields written alongside the reward, including signed tests."""
    cpu, addr = game.cpu, game.addr

    def put(base, offset, fmt, *values):
        cpu.mem_write(base + offset, struct.pack("<" + fmt, *values))

    def get(offset, fmt="I"):
        return struct.unpack("<" + fmt, cpu.mem_read(result + offset, struct.calcsize("<" + fmt)))

    # At exactly 33514 ticks the report gains 64000 ms. Stop at a repeated time.
    for mode, position, status, life, failed, mask in (
        (0, 1, 0, 0, True, 0), (2, 1, 0, 1, False, 7),
        (3, 1, 0, 1, True, 5), (5, 1, 6, 0, False, 2),
        (6, 0, 0, 0, False, 1), (6, 1, 0, 0, True, 4),
    ):
        cpu.mem_write(context, bytes(0x20000))
        put(context, 0, "I", options)
        put(context, 0x178, "I", driver)
        put(context, 0x110, "I", status)
        put(context, 0x58, "i", -1)
        put(context, 0x736C, "i", position)
        put(driver, 0x540, "i", life)
        put(options, 4, "I", mode)
        put(options, 0xB8, "I", 0)
        put(options, 0x10, "QQ", 33514, 2 * 33514)
        put(context, 0x64, "QQQ", 33514, 3 * 33514, 3 * 33514)
        put(effects, 0x34, "I", 0x55)
        # One failing member must clear its whole group. Ignore the two outer types.
        if mask:
            put(context, 0x7424, "I", 9)
            for i, kind in enumerate(range(10, 19)):
                obj = context + 0x7428 + i * 0x3E0
                put(obj, 0, "I", kind)
                put(obj, 0x170, "I", int(kind in (10, 18) or (kind == 12 and not mask & 1)
                                         or (kind == 15 and not mask & 2)))
                put(obj, 0x1E8, "i", -1 if kind == 16 or mask & 4 else 0)
        game.call("Race_ExportResult", thumb=False)
        expect("object groups", get(0x4C), (mask,))
        expect("elapsed and limit", get(0x24, "II"), (64000, 128000))
        laps = (position, 64000, 128000, 0) if mode in (2, 3, 6) else (0,) * 4
        expect("position and lap differences", get(0x50, "4i"), laps)
        expect("result bit only", cpu.mem_read(effects + 0x34, 4), struct.pack("<I", 0x57 if failed else 0x55))
        expect("shared report", cpu.mem_read(addr["gRaceState"] + 0x14, 4), struct.pack("<I", result))


def screen_rewards(link, reports, awards):
    """Run the breakdown and total formatters on one initialized results screen."""
    game = race_machine(link, "ov034")
    cpu, addr = game.cpu, game.addr
    result = addr["data_020b6d90"]
    state = addr["data_ov034_021639a4"]
    dp = addr["gSaveProfile"] + DUEL_POINTS
    text = 0x02240000

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def check_text(value):
        expected = f"{value}\0".encode()
        expect("formatted DP", cpu.mem_read(text, len(expected)), expected)

    # The fixture has one life point and no boosts. Suppress the four
    # equipment bonuses and give the unconditional placement lookup a valid index.
    cpu.mem_write(addr["gSaveProfile"] + 0x31, b"\x01" * 4)
    store(state + 8, 1)
    for report, pickups in reports:
        cpu.mem_write(result, report)
        for pattern, award in enumerate(awards):
            store(result + 0x34, pattern)
            store(result + 4, 5)
            store(dp, 1234)
            expect("pattern award", game.call("RaceScreen_FormatPatternAward", text, thumb=False), award)
            check_text(award)
            expect("unpaid breakdown", cpu.mem_read(dp, 4), struct.pack("<I", 1234))
            # Mode 1 excludes both pickups and the pattern award.
            for mode, initial in ((5, 1234), (5, MAX_DP - 1), (1, 1234)):
                store(result + 4, mode)
                store(dp, initial)
                store(state + 0x14, 0)
                total = pickups + award if mode == 5 else 0
                expected = min(MAX_DP, initial + total)
                for draw in ("first draw", "redraw"):
                    cpu.mem_write(text, b"\xff" * 16)
                    game.call("func_ov034_0215f280", text, thumb=False)
                    check_text(total)
                    expect(f"balance on {draw}", cpu.mem_read(dp, 4), struct.pack("<I", expected))
                    expect(f"paid flag on {draw}", cpu.mem_read(state + 0x14, 4), struct.pack("<I", 1))
            print(f"screen pattern {pattern}: {award} + {pickups} = {award + pickups} DP, paid once")


def story_rewards(link, reports):
    """Feed exported results into overlay 34 on the direct return path."""
    game = race_machine(link, "ov034")
    cpu, addr = game.cpu, game.addr

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    effects = addr["data_020b910c"]
    dp = addr["gSaveProfile"] + DUEL_POINTS
    # The variable setter rejects values outside -32767..32767. Include
    # a word with low halfword 1 to distinguish rejection from truncation.
    cases = reports.copy()
    for total in (0, 32767, 32768, 65537):
        test = bytearray(reports[0][0])
        struct.pack_into("<I", test, 0x38, total)
        cases.append((bytes(test), total))
    for report, total in cases:
        # A failed race bypasses the screen even when requested.
        for flags in (0, 2, 3):
            won = flags == 0
            cpu.mem_write(addr["data_020b6d90"], report)
            store(effects + 0x2C, 0x10001)
            store(effects + 0x34, flags)
            cpu.mem_write(addr["gOverlayState"], bytes(0x28))
            store(addr["gOverlayContext"], 0x02240000)
            store(dp, 1234)
            game.call("Save_SetVariable", 21, 77)
            game.call("func_ov034_0215d220", thumb=False)
            result = game.call("Save_GetVariable", 8)
            amount = game.call("Save_GetVariable", 21) & 0xFFFF
            expect("story outcome", result, 1 if won else 2)
            accepted = won and abs(signed(total)) <= 32767
            expect("story reward", amount, (total & 0xFFFF) if accepted else 77)
            expect("DP on return", cpu.mem_read(dp, 4), struct.pack("<I", 1234))
            if amount > 32767:
                raise SystemExit("negative story reward after overflow, reduce the pickup values")
            yield result, amount


def pay_pickups(story, initial, amount, *, return_event=0):
    """Continue the successful black01 branch after consuming all five card slots."""
    b = story.branches
    b.read(0x4470, 21, amount)
    if amount:
        b.expect(0x447C, 0x889, amount)
        b.finish()
        expect("caption value", story.word(story.state + 0x4E8), amount)
        presentation(b, (0x882, 0xFFFF812C, 520))
        b.expect(0x4491, 0x601, amount)
        with transaction(b, initial, amount):
            b.finish()
        presentation(b, (0x888, 0))
        b.expect(0x449E, 0x900, 21, 0)
        b.finish()
    b.read(0x44A4, 3, return_event)


class Payout(StoryReplay):
    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        self.checked = 0
        # Isolate DP from the five optional item presentations.
        for result, amount in self.rewards:
            for initial in (100, MAX_DP - 1):
                variables = {3: 0, 8: result, 16: 0, 17: 0, 18: 0, 19: 0, 20: 0, 21: amount}
                label = f"black01 outcome {result}, reward {amount}, balance {initial}"
                with self.maps.isolated(), b.case(label, variables), balance(b, initial):
                    b.expect(0x422B, 0x901, 8, start=0x4225)
                    b.finish(result)
                    if result == 1:
                        for i, site in enumerate((0x423B, 0x42AC, 0x431D, 0x438E, 0x43FF)):
                            b.read(site, 16 + i, 0)
                        pay_pickups(self, initial, amount)
                    else:
                        for site, key in ((0x4502, 16), (0x450A, 17), (0x4512, 18), (0x451A, 21)):
                            b.expect(site, 0x900, key, 0)
                            b.finish()
                        b.read(0x4520, 3, 0)
                    expect("consumed", self.call("Save_GetVariable", 21, thumb=True), 0)
                    expected = min(MAX_DP, initial + amount) if result == 1 else initial
                    expect("DP after script", self.word(self.addr["gSaveProfile"] + DUEL_POINTS), expected)
                    self.checked += 1
            print(f"black01 outcome {result}, variable 21 = {amount}: {amount if result == 1 else 0} DP before cap")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--edited", type=Path)
    parser.add_argument("--pattern", type=int, choices=range(3), default=0)
    parser.add_argument("--values", type=int, nargs=3, default=(10, 50, 100), metavar=("OBJ2", "OBJ3", "OBJ4"),
                        help="expected values before the export multiplier")
    parser.add_argument("--bonus-controllers", type=int, nargs="*", choices=range(1, 8), default=(7,),
                        help="slot 2 IDs with the pickup bonus, empty for none")
    parser.add_argument("--screen-awards", type=int, nargs=3, default=(100, 150, 200), metavar=("P0", "P1", "P2"),
                        help="mode 5 results screen awards for patterns 0 through 2")
    parser.add_argument("--multiplier", type=int, default=3, help="expected bonus factor in Race_ExportResult")
    args = parser.parse_args()
    if not 0 <= args.multiplier <= 0xFFFFFFFF:
        parser.error("multiplier must fit in an unsigned 32-bit word")
    if any(not 0 <= v <= 0xFFFFFFFF for v in args.values):
        parser.error("pickup values must fit in unsigned 32-bit words")
    if any(not 0 <= award <= MAX_DP for award in args.screen_awards):
        parser.error("screen awards must be between 0 and 9999999 DP")
    if args.pattern and not args.edited:
        parser.error("supply --edited with a nonzero pattern")
    link = args.edited or args.base
    settings = compare(args.base, link, args.pattern)
    reports = check_objects(link, settings, args.pattern, args.values, args.multiplier, args.bonus_controllers)
    if sum(args.values) * max(1, args.multiplier) > 32767:
        print("Warning: the pickup total exceeds the positive story variable range")
    screen_rewards(link, reports, args.screen_awards)
    payout = Payout(link, pac.nitrofs_files((link / ROM).read_bytes()))
    payout.rewards = sorted(set(story_rewards(link, reports)))
    payout.story_requests("black01", False)
    expect("script balance checks", payout.checked, len(payout.rewards) * 2)
    print(f"{link} OK: pattern {args.pattern}, seven story requests, seven controls, "
          f"16 equipment checks at factor {args.multiplier}, six result cases and {payout.checked} script balance checks")


if __name__ == "__main__":
    main()
