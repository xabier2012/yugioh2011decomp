"""Follow the crs01 race request through the clock, finish conditions and story result."""

import argparse
import struct
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import pac
import race_road
import rpg_ws
from check_display_cells import expect
from check_race import check_archive, road_at
from check_story_milestones import Milestones
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

ARCHIVE = "Data_arc_pac/RPG_SCRIPT_J.pac"
SCRIPT = "crs01.lzws"
CALL = 0x4BD5
OFFSET = 0x24F6
VICTORY = 0x4C3C
KEY = 79
VALUE = 0x5A3C


def edit_script(files, rom, name, before, after, *, script=SCRIPT, extra=None):
    """Apply one CSV edit to a story script and verify the whole archive after undoing it."""
    members = pac.parse_pac(files[ARCHIVE])
    original = dict(members)[script]

    def pack(blob):
        return pac.pack_pac([(name, blob if name == script else data) for name, data in members])

    with TemporaryDirectory() as temp:
        template = Path(temp) / script
        template.write_bytes(original)
        folder = Path(temp) / "edits"
        output = Path(temp) / "out" / script
        rpg_ws.export(template, folder)
        table = folder / name
        expect(f"{script} {name}", table.read_bytes(), before)
        table.write_bytes(after)
        rpg_ws.build(template, folder, output, extra=extra)
        edited = output.read_bytes()
        table.write_bytes(before)
        rpg_ws.build(template, folder, output)
        expect("restored archive", pack(output.read_bytes()) == files[ARCHIVE], True)
    changed = {**files, ARCHIVE: pack(edited)}
    if rom is not None:
        expect(f"only the requested {script} edits in NitroFS", pac.nitrofs_files(rom) == changed, True)
    return changed, rpg_ws.parse(original), rpg_ws.parse(edited)


def change_race(files, rom=None, *, timer=False):
    if timer:
        before = b"call,record,original,seconds\n0x4bd5,0x24f6,180,180\n"
        changed, source, script = edit_script(files, rom, "race_limits.csv", before, before[:-4] + b"7\n")
    else:
        before = b"call,record,original,course\n0x4bd5,0x24f6,1,1\n"
        changed, source, script = edit_script(files, rom, "race_courses.csv", before, before[:-2] + b"2\n")
    data = bytearray(source.data)
    data[OFFSET + 12 if timer else OFFSET] = 7 if timer else 1
    expect("one race byte", script == replace(source, data=bytes(data)), True)
    return changed


def own_equipment(files, rom=None):
    """Check the single operand controlling Toru's temporary Duel Runner."""
    members = pac.parse_pac(files[ARCHIVE])
    source = rpg_ws.parse(dict(members)[SCRIPT])
    code = bytearray(source.code)
    expect("stock equipment operand", code[0x4BBB:0x4BBD], b"\x01\x00")
    code[0x4BBB] = 0
    edited = replace(source, code=bytes(code)).pack()
    archive = pac.pack_pac([(name, edited if name == SCRIPT else data) for name, data in members])
    changed = {**files, ARCHIVE: archive}
    if rom is not None:
        expect("only the Toru equipment edit in NitroFS", pac.nitrofs_files(rom) == changed, True)
    return changed


def runner_parts(side):
    """Alpha Frame I with the next two slots filled and no color changes."""
    return bytes((1, 1, 1, 0, side)) + bytes(5) + b"\xff" * 28


def victory_write(files, rom=None):
    """Add a write before West's victory line, optionally on top of the timer edit."""
    header = b"call,speaker,message,variable,value\n"
    row = f"{VICTORY:#x},0xdb,103,{KEY},{VALUE:#x}\n".encode("ascii")
    changed, source, script = edit_script(files, rom, "before_message.csv", header, header + row)
    start = len(source.code)
    expect("extension", (start, len(script.code)), (0x880B, start + 16))
    expect("unchanged data and metadata", replace(script, code=source.code) == source, True)
    expect("startup slots", rpg_ws.registrations(script.code), rpg_ws.registrations(source.code))
    listing = rpg_ws.instructions(script.code)
    for pc, ins in rpg_ws.instructions(source.code).items():
        expect("original instruction", listing[pc], replace(ins, value=start) if pc == VICTORY else ins)
    expect("setter and message", (listing[start + 8].value, listing[start + 13].value), (0x1D41, 0x1AFD))
    return changed


class Race(Milestones):
    def replay(self, course, seconds=180, *, write=False, own=False):
        self.own = own
        self.write = write
        self.course = course
        self.seconds = seconds
        self.prepare_events()
        self.story_requests("crs01", False)
        return self.config

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        expect("interaction slots", [r.slot for r in rows if r.target == 0x86E2], [12, 20])
        for option in (1, 10, 0):
            with self.maps.isolated(), b.case(f"crs01 choice {option}", {0x2835: 1, 0x2837: 0,
                                                                       0x2788: 0, 0x2737: 0, 0x2836: 0}):
                self.choose(b, script, option)
        for result in (1, 2, 0):
            with self.maps.isolated(), b.case(f"crs01 result {result}", {8: result, KEY: 123, 0x2737: self.loaner, 0x2C0F: 0}):
                self.dialogue(b, script, result)

    def dialogue(self, b, script, result):
        """Enter the post-race routine. Acknowledge presentation and execute the variable commands."""
        b.expect(0x4BE2, 0x901, 0x2C0F, start=0x4BDD)
        b.finish(0)
        b.expect(0x4BF6, 0x900, 0x2737, 0)
        b.finish()
        b.read(0x4BFC, 8, result)
        before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
        lines = {1: ((0x4C21, 100), (VICTORY, 103)), 2: ((0x4C59, 104), (0x4C74, 105)), 0: ()}
        for speaker, (call, line) in zip((0xCA, 0xDB), lines[result]):
            for expected in (0x550, 0x552, 0x554, 0xA01):
                b.results, b.ips = [], []
                self.until(b.returned, b.dispatch)
                command, _ = self.command(b.label, script.code, b.vm, b.data)
                expect("presentation", command, expected)
                self.cpu.mem_write(b.data + 0x104, bytes(4))
                self.cpu.reg_write(UC_ARM_REG_R0, 0)
            args = (speaker, line, 0xFFFFFFFF, 0, 1)
            self.message_call(b, call, args)
            self.cpu.mem_write(b.data + 0x104, bytes(4))
            self.cpu.reg_write(UC_ARM_REG_R0, 0)
        b.expect(0x4C79, 0x888, 0)
        if result:
            expect("return from West", (0x1B15, lines[result][-1][0] + 3) in pairwise(b.ips), True)
        expected = bytearray(before)
        if self.write and result == 1:
            expected[0xC2:0xC4] = VALUE.to_bytes(2, "little")
        expect("story bytes at common exit", self.cpu.mem_read(b.story_save, 0x4AC) == expected, True)
        self.variables({KEY: VALUE if self.write and result == 1 else 123, 8: result, 0x2737: 0})

    def message_call(self, b, call, args):
        if self.write and call == VICTORY:
            start = len(b.script.code) - 16
            b.expect(start + 8, 0x900, KEY, VALUE)
            expect("redirected call", (call + 3, start) in pairwise(b.ips), True)
            b.finish()
            b.results = []
            self.until(b.returned, b.dispatch)
            expect("jump to message", (start + 16, 0x1AFD) in pairwise(b.ips), True)
            b.pending(call, 0x882, *args, entry=start)
        else:
            b.expect(call, 0x882, *args)

    def choose(self, b, script, option):
        b.expect(0x8762, 0x901, 0x2835, start=0x86E2, argument=8)
        b.finish(1)
        b.read(0x876C, 0x2837, 0)
        sequence = [0x312, 0x886]
        if option == 0:
            sequence += [0x550, 0x552, 0x554, 0xA01, 0x882, 0x554, 0xA01, 0x888,
                         0x900, 0x900, 0x900, 0x989, 0xA82]
        for expected in sequence:
            b.results, b.ips = [], []
            self.until(b.returned, b.dispatch)
            command, ip = self.command(b.label, script.code, b.vm, b.data)
            expect("command order", command, expected)
            if command == 0xA82:
                expect("race call", (CALL + 3, 0x2063) in pairwise(b.ips), True)
                expect("race record and path", (ip, self.word(b.data + 4), self.word(b.data + 8)),
                       (0x207B, 0x2502, 0x2526))
                b.finish()
                config = self.addr["data_020b6d90"]
                expect("course and other parameters", [self.word(config + offset)
                       for offset in (0, 4, 0x78, 0x18, 0x2AC)], [self.course, 0, 0, ticks(self.seconds), self.course - 1])
                self.config = bytes(self.cpu.mem_read(config, 0x2B4))
                expect("return script", self.cpu.mem_read(b.story_save + 4, 14), b"data/crs01.ws\0")
                expect("mode", self.word(self.addr["data_020b910c"] + 0x2C), 0x10001)
            elif command == 0x900:
                b.finish()
            else:
                # Supply the menu choice and acknowledge presentation commands.
                if command == 0x886:
                    expect("prompt", [self.word(b.data + i) for i in (4, 8, 12, 16)], [0, 316, 350, 351])
                result = option if command == 0x886 else 0
                self.cpu.mem_write(b.data + 0x104, result.to_bytes(4, "little"))
                self.cpu.reg_write(UC_ARM_REG_R0, 0)
        if option:
            self.until(b.returned, b.maps.return_pc)
            expect("no race after refusal", 0x2063 in b.ips, False)
        accepted = int(option == 0)
        self.variables({0x2836: accepted, 0x2788: accepted})
        flag = self.call("Save_GetVariable", 0x2737, thumb=True)
        expect("Toru loaner", flag, int(accepted and not self.own))
        if accepted:
            self.loaner = flag


def check_defaults(cpu, addr, side, *, pitch_scale=5000):
    """The overlay uses the same base for the radar name, the loaner and later tables."""
    base = addr["gRaceDefaults"]
    for reader, offset in (
        ("Race_UpdateDriverEffects", 0xC04), ("func_ov029_02163118", 0x440),
        ("func_ov029_021639cc", 0x128), ("func_ov029_021688fc", 0x224),
        ("func_ov029_02168fa0", 0x1F8), ("func_ov029_02169290", 0x7FC),
        ("func_ov029_0216a43c", 0x170),
    ):
        expect(f"{reader} defaults pointer", int.from_bytes(cpu.mem_read(addr[reader] + offset, 4), "little"), base)
    radar = addr["data_ov029_021798a0"]
    expect("radar name", bytes(cpu.mem_read(radar, 8)), b"r_radar\0")
    parts = bytes((4, 1, 1, 0, side)) + bytes(5)
    expect("race defaults", bytes(cpu.mem_read(base, 20)), struct.pack("<II10s2x", radar, pitch_scale, parts))
    expect("next table", addr["data_ov029_0217939c"], base + 0x14)
    expect("common cue table", addr["gRaceCommonCues"], base + 0x154)
    expect("common cue IDs", struct.unpack("<8I", cpu.mem_read(base + 0x154, 32)), (317, 73, 74, 78, 81, 316, 364, 362))
    return parts


def first_road_row(cpu, addr, loaded, row):
    """Locate a segment midpoint on the first loaded road."""
    raw = loaded[0][2]
    record = race_road.RECORD
    a, b = [record.unpack_from(raw, i * record.size)[15:] for i in (row, row + 1)]
    point = tuple((x + y) // 2 for x, y in zip(a, b, strict=True))
    hit = road_at(cpu, addr, loaded, point)
    expect("first straight", hit, (0, row))
    return hit[1]


def check_equipment(root, files, changed, *, seconds=180, loaner_side=0, short=False):
    """Pass the two scripts' actual flags and setup records into the rider initializer."""
    runs = []
    for own, image in ((False, files), (True, changed)):
        race = Race(root, image)
        config = race.replay(1, seconds, own=own)
        runs.append((race.loaner, config))
    expect("unchanged race request", runs[0][1] == runs[1][1], True)

    def first_course(cpu, addr, loaded):
        state = addr["gRaceState"]
        options = addr["data_ov029_02180180"]
        profile = addr["gSaveProfile"] + 0x2E
        context, driver, stop = 0x02200000, 0x02210000, 0x023F8000

        def store(address, value):
            cpu.mem_write(address, value.to_bytes(4, "little"))

        def word(address):
            return int.from_bytes(cpu.mem_read(address, 4), "little")

        def call(name):
            cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
            cpu.reg_write(UC_ARM_REG_LR, stop)
            cpu.emu_start(addr[name], stop, count=200000)
            expect(name, cpu.reg_read(UC_ARM_REG_PC), stop)

        def intercept(uc, pc, size, name):
            if name == "Save_GetVariable":
                expect("equipment flag", uc.reg_read(UC_ARM_REG_R0), 0x2737)
                uc.reg_write(UC_ARM_REG_R0, loaner)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        def check_loaner_finish():
            # Use the initialized loaner for the first input, then supply the two road positions.
            def update(name):
                cpu.reg_write(UC_ARM_REG_R0, driver)
                cpu.reg_write(UC_ARM_REG_R1, 0)
                call(name)

            update("func_ov029_02166278")
            expect("stationary loaner", word(driver + 0x1C0), 0)
            cpu.mem_write(driver + 0x51C, struct.pack("<H", 1))
            update("func_ov029_0217049c")
            expect("first road", word(driver + 4), addr["data_ov029_0217deec"])
            expect("first A input", word(driver + 0x1C0), 18 if loaner_side else 42)
            expect("life at finish", word(driver + 0x540), 100 if loaner_side else 70)
            expect("no completed lap", word(driver + 0x544), 0)
            for row, due, result in ((119, False, 0), (120, True, 61), (120, False, 0xFFFFFFFF)):
                store(driver, first_road_row(cpu, addr, loaded, row))
                store(driver + 0x56C, 2)
                store(context + 0x58, 0)
                cpu.mem_write(options + 0x10, struct.pack("<Q", ticks(seconds) - int(not due)))
                call("Race_CheckFinish")
                expect("finish decision", cpu.reg_read(UC_ARM_REG_R0), int(bool(result)))
                expect("finish result", word(context + 0x58), result)
                expect("finish flags", word(driver + 0x56C), 0x82 if result else 2)

        # Exit restores the profile after freeing resources. Skip those calls and the result export.
        hooks = []
        for name in ("Save_GetVariable", "Race_ExportResult", "func_ov028_0214fec0",
                     "func_ov028_0214c940", "func_ov029_0215d380"):
            entry = addr[name] & ~1
            hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=entry, end=entry))

        store(addr["data_020b910c"] + 0x2C, 0x10001)
        store(state + 12, context)
        store(context, options)
        store(context + 0x178, driver)
        store(context + 0x4C, 1)
        loaner_parts = check_defaults(cpu, addr, loaner_side)
        for loaner, config in runs:
            for side, life in ((0, 50), (4, 80), (6, 100)):
                original = runner_parts(side)
                if side == 4:
                    # Use distinct test values to catch reordered words or a stale copy of the loaner's -1 values.
                    original = original[:10] + struct.pack("<7i", *range(-8, -1))
                words = original[10:]
                cpu.mem_write(addr["data_020b6d90"], config)
                cpu.mem_write(profile, original)
                call("func_ov029_0216a43c")
                expected = loaner_parts if loaner else original[:10]
                expect("equipped parts and colors", bytes(cpu.mem_read(profile, 10)), expected)
                expect("saved parts and colors", bytes(cpu.mem_read(state + 0x1C, 10)), original[:10])
                expect("saved equipment words", bytes(cpu.mem_read(addr["data_ov029_02180164"], 28)), words)
                expect("active equipment words", bytes(cpu.mem_read(profile + 10, 28)),
                       b"\xff" * 28 if loaner else words)
                expect("opponents", [word(options + 0x8C * i) for i in (2, 3, 4)], [70, 70, 50])
                call("Race_InitDrivers")
                if loaner:
                    steering = (149130, 74565, 4473651) if loaner_side else (596523, 298261, 17894604)
                    expect("loaner steering", struct.unpack("<3i", cpu.mem_read(options + 0x58, 12)), steering)
                expected_life = (100 if loaner_side else 70) if loaner else life
                expect("rider life", word(driver + 0x540), expected_life)
                expect("maximum life", word(driver + 0x53C), 170)
                call("Race_UpdateLifeGauge")
                window = int.from_bytes(cpu.mem_read(0x04000040, 2), "little")
                expect("life window", window, {50: 0x102A, 70: 0x152A, 80: 0x172A, 100: 0x1B2A}[expected_life])
                if short and loaner and side == 0:
                    check_loaner_finish()
                # Make a missing restore visible even when the selected parts match the profile.
                cpu.mem_write(profile, bytes(38))
                call("func_ov029_02169fb8")
                expect("equipment after exit", bytes(cpu.mem_read(profile, 38)), original)
        for hook in hooks:
            cpu.hook_del(hook)

    check_archive(root, files[race_road.ARCHIVE], first_course=first_course)
    if short:
        print("Loaner: first acceleration, row 119 active, row 120 victory, timeout takes priority")
    print(f"{root} OK: Toru {seconds} s, loaner side {loaner_side}, life {100 if loaner_side else 70}, "
          "profile 50/80/100, unchanged opponents and equipment restored")


def ticks(seconds):
    return (seconds * 1000 + 9) * 0x82EA // 0xFA00


def check_timer(cpu, addr, loaded, config, seconds, *, sweep, short, start_life, beta_life, armor_life, survival=False):
    """Run the linked ov029 setup, limit display and a controlled racing frame."""
    state = addr["gRaceState"]
    size = addr["func_ov029_021681fc"] - addr["Race_CheckFinish"]
    if survival:
        expect("extended finish code", size > 0x3E8, True)
    else:
        expect("finish code size", size, 0x3FC if short else 0x3E8)
    options = addr["data_ov029_02180180"]
    source = addr["data_020b6d90"]
    context, driver = 0x02200000, 0x02210000
    stop = 0x023F8000
    # Paused time carries into the high word of the clock.
    start, paused = 0x1FFFFFFF0, 0x100
    limit = ticks(seconds)
    now = start + paused

    def store(address, value, size=4):
        cpu.mem_write(address, value.to_bytes(size, "little"))

    def read(address, size=4):
        return int.from_bytes(cpu.mem_read(address, size), "little")

    def call(name, *, thumb=False):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, stop)
        cpu.emu_start(addr[name] | int(thumb), stop, count=200000)
        expect(name, cpu.reg_read(UC_ARM_REG_PC), stop)

    def intercept(uc, pc, size, name):
        if name == "OS_GetTick":
            uc.reg_write(UC_ARM_REG_R0, now & 0xFFFFFFFF)
            uc.reg_write(UC_ARM_REG_R1, now >> 32)
        elif name == "Save_GetVariable":
            expect("story race flag", uc.reg_read(UC_ARM_REG_R0), 0x2737)
            uc.reg_write(UC_ARM_REG_R0, story_flag)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    # Supply the flag set by the script. Skip resource setup, movement and
    # presentation. The game copies the settings and checks expiry itself.
    for name in ("OS_GetTick", "Save_GetVariable",
                 "func_ov029_02170f2c", "func_ov029_02163118"):
        entry = addr[name] & ~1
        cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=entry, end=entry)

    profile = addr["gSaveProfile"] + 0x2E
    store(addr["data_020b910c"] + 0x2C, 0x10001)

    def prepare(frame, side):
        cpu.mem_write(source, config)
        cpu.mem_write(profile, bytes((frame, 1, 1, 0, side)) + bytes(5) + b"\xFF" * 28)
        call("func_ov029_0216a43c")
        expect("saved equipment", (read(state + 0x1C, 1), read(state + 0x20, 1)), (frame, side))

    story_flag = 0
    if seconds == 180:
        # Without the temporary story equipment, exercise the two life sources independently.
        frames = (0, 50, 75, 100, beta_life, 95, 120, 30, 55, 80, 80, 80, 100, 60, 80, 120, 15)
        sides = (0, 0, 0, 0, armor_life, 40, 50, 0, 0, 0, 0, 0, 0)
        for frame, life in enumerate(frames):
            cpu.reg_write(UC_ARM_REG_R0, frame)
            call("DuelRunner_GetFrameFlag")
            expect(f"frame {frame} flag", cpu.reg_read(UC_ARM_REG_R0), int(1 <= frame <= 10 or frame >= 15))
            for side, bonus in enumerate(sides):
                prepare(frame, side)
                expect(f"frame {frame} side {side}", read(options + 0x8C), life + bonus)
                expect("other riders", [read(options + 0x8C * i) for i in (2, 3, 4)], [70, 70, 50])

        cpu.mem_write(profile, bytes(range(1, 11)))
        for slot in (*range(8), 0xFFFFFFFF):
            cpu.reg_write(UC_ARM_REG_R0, slot)
            call("DuelRunner_GetEquippedPart")
            expect("part slot", cpu.reg_read(UC_ARM_REG_R0), slot + 1 if slot < 7 else 0)

    story_flag = 1
    prepare(1, 0)
    expect("story equipment", bytes(cpu.mem_read(profile, 10)), bytes((4, 1, 1)) + bytes(7))
    expect("setup copy", cpu.mem_read(options, len(config)) == cpu.mem_read(source, len(config)), True)
    expect("mode", read(options + 4), 0)
    expect("limit", read(options + 0x18, 8), limit)
    store(state + 12, context)
    store(context, options)
    store(context + 0x178, driver)
    store(context + 0x4C, 1)
    expect("equipment and lineup", [read(options + 0x8C * i) for i in range(1, 5)], [beta_life, 70, 70, 50])
    call("Race_InitDrivers")
    for damage in (0, 5):
        if damage:
            cpu.reg_write(UC_ARM_REG_R0, driver)
            cpu.reg_write(UC_ARM_REG_R1, damage)
            call("Race_ApplyObjectImpact")
        life = start_life - damage
        expect("life and maximum", (read(driver + 0x540), read(driver + 0x53C)), (life, 170))
        call("Race_UpdateLifeGauge")
        window = {70: 0x152A, 65: 0x142A, 100: 0x1B2A, 95: 0x1A2A}[life]
        expect("life window", (read(0x04000040, 2), read(0x04000044, 2)), (window, 0x1217))

    store(driver + 0x540, 1)
    store(context + 0x1C, start, 8)
    store(context + 0x170, paused, 8)

    def check_duration(duration, threshold):
        nonlocal now
        call("func_ov029_02166ac0")
        label = "".join(chr(read(context + 0xE20 + i * 0x140, 2) + 0x25) for i in range(8))
        minutes, remainder = divmod(duration, 60)
        expect("display", label, f"{minutes:02d}:{remainder:02d}:00")

        # One OS tick early, exactly due and one elapsed unit late.
        for offset in (-1, 0, 1000):
            now = start + paused + threshold * 1000 + offset
            expired = offset >= 0
            store(context + 0x50, 3)
            store(context + 0x58, 0)
            store(driver + 0x56C, 2)
            call("func_ov029_02169290")
            expect("elapsed", read(options + 0x10, 8), threshold if expired else threshold - 1)
            expect("state", read(context + 0x50), 4 if expired else 3)
            expect("result", read(context + 0x58), 61 if expired else 0)
            expect("driver", read(driver + 0x56C), 0x82 if expired else 2)

    def check_story_result(won):
        # The result exporter overwrites the configuration used on entry.
        effects = addr["data_020b910c"]
        state = addr["gOverlayState"]
        store(effects + 0x2C, 0x10001)
        store(effects + 0x34, 0x57 if won else 0x55)
        call("Race_ExportResult")
        expect("race result bit", read(effects + 0x34), 0x55 if won else 0x57)
        expect("returned course", read(source), read(options))
        tag = read(options + 0x2AC) | (0x4000 if read(options + 0xB8) & 0x100 else 0)
        variant = read(options + 0x2B0)
        expect("result fields", (read(source + 0x30), read(source + 0x34)), (tag, variant))
        expect("result halfwords", (read(effects + 0x3C, 2), read(effects + 0x3E, 2)), (tag, variant))
        expect("returned life", read(source + 0x10), read(driver + 0x540))
        cpu.mem_write(state, bytes(0x28))
        store(addr["gOverlayContext"], 0x02240000)
        store(addr["gStorySave"] + 0x34, 0)
        call("Game_RequestPostDuelTransition", thumb=True)
        expect("story variable 8", read(addr["gStorySave"] + 0x34), 1 if won else 2)
        expect("cleared alternate overlay", read(effects + 0x2C), 1)
        expect("pending story request", [read(state + i) for i in (0, 4, 0x20, 0x24)],
               [31, 28, 1, addr["func_ov031_0215f568"]])
        cpu.mem_write(source, config)

    road = addr["data_ov029_0217deec"]
    expect("linked first road", read(road + 8), 0)
    store(driver + 4, road)

    def finish(row, result, *, course=1, life=1, laps=0, due=False):
        nonlocal now
        # Movement is intercepted. Locate a segment midpoint on the loaded road.
        store(driver, first_road_row(cpu, addr, loaded, row))
        store(driver + 0x540, life)
        store(driver + 0x544, laps)
        store(driver + 0x56C, 2)
        store(options, course)
        store(context + 0x50, 3)
        store(context + 0x58, 0)
        now = start + paused + limit * 1000 - int(not due)
        call("func_ov029_02169290")
        expect("finish state", read(context + 0x50), 4 if result else 3)
        expect("finish reason", read(context + 0x58), result & 0xFFFFFFFF)
        expect("finish flags", read(driver + 0x56C), 0x82 if result and life else 2)
        if result:
            check_story_result(result == -1)

    finish(119, 0)
    finish(120, -1 if short else 0)
    finish(121, -1 if short else 0)
    finish(120, 0, course=2)  # Only the selector changes. No course 2 geometry here.
    finish(119, -1, laps=1)
    finish(120, 61, due=True)
    finish(120, 61, laps=1, due=True)
    finish(120, 60, laps=1, life=0, due=True)

    # Isolate the mode 0 expiry rule from the normal finish line and the exported fields.
    finish(119, 0, life=70)
    finish(119, 61, life=69, due=True)
    finish(119, 61, course=2, life=70, due=True)
    clear = -1 if survival else 61
    finish(119, clear, life=70, due=True)
    finish(119, clear, life=71, due=True)
    for offset, value in ((0x2AC, 4), (0x2B0, 2), (0xB8, 0x100)):
        original = read(options + offset)
        store(options + offset, value)
        finish(119, clear, life=70, due=True)
        store(options + offset, original)
    store(driver, 1)
    store(driver + 0x540, 1)
    store(driver + 0x544, 0)

    check_duration(seconds, limit)
    if sweep:
        # Keep the linked settings for this course. Vary only the copied
        # limit in RAM to isolate the display and the elapsed clock.
        for duration in range(1, rpg_ws.MAX_RACE_SECONDS + 1):
            threshold = ticks(duration)
            store(options + 0x18, threshold, 8)
            check_duration(duration, threshold)

        # The next whole second is unreachable even with sufficient OS ticks.
        store(options + 0x18, ticks(3600), 8)
        now = start + paused + ticks(3600) * 1000
        store(context + 0x50, 3)
        store(context + 0x58, 0)
        store(driver + 0x56C, 2)
        call("func_ov029_02169290")
        expect("clock saturation", read(options + 0x10, 8), 1885162)
        expect("unreachable timeout", read(context + 0x50), 3)
        print("ov029 OK: 1..3599 seconds displayed and expired, 3600 unreachable")

    if seconds == 180:
        check_modes(cpu, context, options, call, read, store)


def check_modes(cpu, context, options, call, read, store):
    """Call the predicate alone with two synthetic riders and independent road ends."""
    drivers = (0x02210000, 0x02220000)
    for i, pointer in enumerate(drivers):
        store(context + 0x178 + 4 * i, pointer)
        store(pointer, 1)
        store(pointer + 4, pointer + 0x1000)
    store(options + 0xC, 2)
    store(options + 0x18, 1 << 32, 8)

    def test(mode, reason=None, *, first=0, second=0, end=None, laps=(2, 2), life=1, elapsed=0):
        store(context + 0x58, 0xAA)
        store(options + 4, mode)
        store(options + 0x10, elapsed, 8)
        for i, pointer in enumerate(drivers):
            store(context + 0x736C + i * 4, (first, second)[i])
            store(pointer + 0x540, life if i == 0 else 1)
            store(pointer + 0x544, laps[i])
            store(pointer + 0x55C, 0xCC)
            store(pointer + 0x56C, 2)
            store(pointer + 0x1008, pointer if end == i else 0)

        call("Race_CheckFinish")
        done = reason is not None
        expect("race done", cpu.reg_read(UC_ARM_REG_R0), int(done))
        expect("reason", read(context + 0x58), reason & 0xFFFFFFFF if done else 0xAA)
        both = done and life != 0 and mode in (1, 4, 6)
        for i, pointer in enumerate(drivers):
            marked = both or (i == 0 and done and life != 0 and mode in (0, 5))
            expect("driver flags", read(pointer + 0x56C), 0x82 if marked else 2)
            expect("driver position", read(pointer + 0x55C), (first, second)[i] if both else 0xCC)
        expect("elapsed", read(options + 0x10, 8), min(elapsed, 1 << 32))

    test(0, -1, laps=(0, 0), end=0)
    test(0, laps=(0, 0), end=1)
    test(1, first=4, second=4)
    test(1, 62, first=5, second=4, end=0)
    test(1, -1, first=4, second=5, end=0)
    test(2, laps=(2, 3))
    test(2, -1, laps=(3, 2))
    test(3)
    test(3, -1, laps=(2, 3))
    test(3, -1, laps=(3, 2))
    test(4, first=4, second=4, end=0)
    test(4, -1, first=4, second=5, end=1)
    test(4, 63, first=5, second=4, end=1)
    test(5, elapsed=(1 << 32) - 1)
    test(5, -1, elapsed=1 << 32)
    test(5, -1, elapsed=(1 << 32) + 1)
    test(6)
    test(6, -1, end=0)
    test(6, -1, end=1)
    test(6, -1, life=0)
    test(7)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    edits = parser.add_mutually_exclusive_group()
    edits.add_argument("--loaner-side", type=int, choices=(0, 4), help="check the loaner's side part against the profile")
    edits.add_argument("--equipment-save-rom", type=Path, help="check the equipment edit with a seven-second limit")
    edits.add_argument("--equipment-rom", type=Path, help="check the profile equipment edit in crs01")
    edits.add_argument("--rom", type=Path, help="check the course 2 edit from ninja pac")
    edits.add_argument("--limit-rom", type=Path, help="check the seven-second edit from ninja pac")
    edits.add_argument("--victory-rom", type=Path, help="check the write before message 103")
    edits.add_argument("--loss-rom", type=Path, help="check that write with the seven-second timer")
    life = parser.add_mutually_exclusive_group()
    life.add_argument("--start-life", type=int, choices=(70, 100), help="course 1 override in race_driver.c")
    life.add_argument("--beta-life", type=int, choices=(70, 100), default=70, help="Beta Frame I in frames.c")
    parser.add_argument("--armor-life", type=int, choices=(20, 30), default=30, help="Side Armor I in side_parts.c")
    parser.add_argument("--short-finish", action="store_true", help="expect course 1 to finish at road index 120")
    args = parser.parse_args()
    start_life = args.start_life or args.beta_life
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    if args.equipment_rom or args.equipment_save_rom or args.loaner_side is not None:
        if args.start_life or args.beta_life != 70 or args.armor_life != 30:
            parser.error("equipment checks require stock life and parts")
        if args.short_finish and args.loaner_side is None:
            parser.error("equipment ROM checks require the stock finish")
        if args.loaner_side is not None:
            changed = own_equipment(files)
            for root in args.links:
                check_equipment(root, files, changed, loaner_side=args.loaner_side, short=args.short_finish)
            return
        if args.equipment_save_rom:
            files = change_race(files, timer=True)
        changed = own_equipment(files, (args.equipment_save_rom or args.equipment_rom).read_bytes())
        for root in args.links:
            check_equipment(root, files, changed, seconds=7 if args.equipment_save_rom else 180)
        return
    changed = change_race(files, args.rom.read_bytes() if args.rom else None)
    timed = change_race(files, args.limit_rom.read_bytes() if args.limit_rom else None, timer=True)
    victory = victory_write(files, args.victory_rom.read_bytes() if args.victory_rom else None)
    loss = victory_write(timed, args.loss_rom.read_bytes() if args.loss_rom else None)
    for root in args.links:
        Race(root, changed).replay(2)
        Race(root, victory).replay(1, write=True)
        Race(root, loss).replay(1, 7, write=True)
        for settings, seconds in ((files, 180), (timed, 7)):
            config = Race(root, settings).replay(1, seconds)

            sweep = args.limit_rom is not None and root == args.links[0] and seconds == 7

            def timer(cpu, addresses, loaded, config=config, seconds=seconds, sweep=sweep):
                check_timer(cpu, addresses, loaded, config, seconds, sweep=sweep, short=args.short_finish,
                            start_life=start_life, beta_life=args.beta_life, armor_life=args.armor_life)

            check_archive(root, settings[race_road.ARCHIVE], first_course=timer)
        print(f"{root} OK: crs01 courses 1 and 2, no and cancel skip the race, return path preserved, "
              f"221 equipment pairs, life {start_life} -> {start_life - 5}, 180 s and 7 s displayed and expired, "
              f"row 120 {'finishes' if args.short_finish else 'continues'}, story outcomes 1 and 2, "
              "variable 79 changed only before victory line 103")


if __name__ == "__main__":
    main()
