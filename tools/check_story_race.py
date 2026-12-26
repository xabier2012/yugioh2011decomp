"""Follow the crs01 yes, no and cancel paths to the story race request."""

import argparse
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import pac
import rpg_ws
from check_display_cells import expect
from check_story_milestones import Milestones
from unicorn.arm_const import UC_ARM_REG_R0

ARCHIVE = "Data_arc_pac/RPG_SCRIPT_J.pac"
SCRIPT = "crs01.lzws"
CALL = 0x4BD5
OFFSET = 0x24F6


def change_course(files, rom=None):
    """Edit a single selector, verify the data bytes and undo the CSV change."""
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
        table = folder / "race_courses.csv"
        before = table.read_bytes()
        expect("crs01 selector", before, b"call,record,original,course\n0x4bd5,0x24f6,1,1\n")
        table.write_bytes(before[:-2] + b"2\n")
        rpg_ws.build(template, folder, output)
        edited = output.read_bytes()
        source = rpg_ws.parse(original)
        data = bytearray(source.data)
        data[OFFSET] = 1
        expect("one course byte", rpg_ws.parse(edited) == replace(source, data=bytes(data)), True)
        table.write_bytes(before)
        rpg_ws.build(template, folder, output)
        expect("restored archive", pack(output.read_bytes()) == files[ARCHIVE], True)
    changed = {**files, ARCHIVE: pack(edited)}
    if rom is not None:
        actual = pac.nitrofs_files(rom)
        expect("only crs01 course 2 in NitroFS", actual == changed, True)
        return actual
    return changed


class Race(Milestones):
    def replay(self, course):
        self.course = course
        self.prepare_events()
        self.story_requests("crs01", False)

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
                       for offset in (0, 4, 0x78, 0x18, 0x2AC)], [self.course, 0, 0, 94262, self.course - 1])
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="check the edited NitroFS from ninja pac")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    changed = change_course(files, args.rom.read_bytes() if args.rom else None)
    for root in args.links:
        Race(root, files).replay(1)
        Race(root, changed).replay(2)
        print(f"{root} OK: crs01 courses 1 and 2, no and cancel skip the race, return path preserved")


if __name__ == "__main__":
    main()
