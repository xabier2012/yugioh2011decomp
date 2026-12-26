"""Follow the crs01 race request into the course setup, clock and timeout checks."""

import argparse
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import pac
import race_road
import rpg_ws
from check_display_cells import expect
from check_race import check_archive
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


def change_race(files, rom=None, *, timer=False):
    """Edit one field, check the exact data bytes and undo the CSV change."""
    members = pac.parse_pac(files[ARCHIVE])
    original = dict(members)[SCRIPT]

    def pack(blob):
        return pac.pack_pac([(name, blob if name == SCRIPT else data) for name, data in members])

    with TemporaryDirectory() as temp:
        template = Path(temp) / SCRIPT
        template.write_bytes(original)
        folder = Path(temp) / "edits"
        output = Path(temp) / "out" / SCRIPT
        rpg_ws.export(template, folder)
        if timer:
            table = folder / "race_limits.csv"
            before = table.read_bytes()
            expect("crs01 limit", before, b"call,record,original,seconds\n0x4bd5,0x24f6,180,180\n")
            table.write_bytes(before[:-4] + b"7\n")
        else:
            table = folder / "race_courses.csv"
            before = table.read_bytes()
            expect("crs01 selector", before, b"call,record,original,course\n0x4bd5,0x24f6,1,1\n")
            table.write_bytes(before[:-2] + b"2\n")
        rpg_ws.build(template, folder, output)
        edited = output.read_bytes()
        source = rpg_ws.parse(original)
        data = bytearray(source.data)
        data[OFFSET + 12 if timer else OFFSET] = 7 if timer else 1
        expect("one race byte", rpg_ws.parse(edited) == replace(source, data=bytes(data)), True)
        table.write_bytes(before)
        rpg_ws.build(template, folder, output)
        expect("restored archive", pack(output.read_bytes()) == files[ARCHIVE], True)
    changed = {**files, ARCHIVE: pack(edited)}
    if rom is not None:
        actual = pac.nitrofs_files(rom)
        expect("only crs01 race limit in NitroFS" if timer else "only crs01 course 2 in NitroFS", actual == changed, True)
        return actual
    return changed


class Race(Milestones):
    def replay(self, course, seconds=180):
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
        self.variables(dict.fromkeys((0x2836, 0x2788, 0x2737), int(option == 0)))


def ticks(seconds):
    return (seconds * 1000 + 9) * 0x82EA // 0xFA00


def check_timer(cpu, addr, config, seconds, *, sweep):
    """Run the linked ov029 setup, limit display and a controlled racing frame."""
    state = addr["data_ov029_0218010c"]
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

    def call(name):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, stop)
        cpu.emu_start(addr[name], stop, count=200000)
        expect(name, cpu.reg_read(UC_ARM_REG_PC), stop)

    def intercept(uc, pc, size, name):
        if name == "OS_GetTick":
            uc.reg_write(UC_ARM_REG_R0, now & 0xFFFFFFFF)
            uc.reg_write(UC_ARM_REG_R1, now >> 32)
        elif name == "Save_GetVariable":
            expect("story race flag", uc.reg_read(UC_ARM_REG_R0), 0x2737)
            uc.reg_write(UC_ARM_REG_R0, 1)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    # Supply the flag set by the script. Skip resource setup, movement and
    # presentation. The game copies the settings and checks expiry itself.
    for name in ("OS_GetTick", "Save_GetVariable", "func_ov028_02152a1c",
                 "func_ov029_02170f2c", "func_ov029_02163118"):
        entry = addr[name] & ~1
        cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=entry, end=entry)

    cpu.mem_write(source, config)
    store(addr["data_020b910c"] + 0x2C, 0x10001)
    call("func_ov029_0216a43c")
    expect("setup copy", cpu.mem_read(options, len(config)) == cpu.mem_read(source, len(config)), True)
    expect("mode", read(options + 4), 0)
    expect("limit", read(options + 0x18, 8), limit)
    store(state + 12, context)
    store(context, options)
    store(context + 0x178, driver)
    store(driver + 4, driver + 0x1000)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    edits = parser.add_mutually_exclusive_group()
    edits.add_argument("--rom", type=Path, help="check the course 2 edit from ninja pac")
    edits.add_argument("--limit-rom", type=Path, help="check the seven-second edit from ninja pac")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    changed = change_race(files, args.rom.read_bytes() if args.rom else None)
    timed = change_race(files, args.limit_rom.read_bytes() if args.limit_rom else None, timer=True)
    for root in args.links:
        Race(root, changed).replay(2)
        for settings, seconds in ((files, 180), (timed, 7)):
            config = Race(root, settings).replay(1, seconds)

            sweep = args.limit_rom is not None and root == args.links[0] and seconds == 7

            def timer(cpu, addresses, loaded, config=config, seconds=seconds, sweep=sweep):
                check_timer(cpu, addresses, config, seconds, sweep=sweep)

            check_archive(root, settings[race_road.ARCHIVE], first_course=timer)
        print(f"{root} OK: crs01 courses 1 and 2, no and cancel skip the race, return path preserved, "
              "180 s and 7 s displayed and expired")


if __name__ == "__main__":
    main()
