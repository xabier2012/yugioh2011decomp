"""Replay a new save-variable write before the final scene's first wait."""

import argparse
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import pac
import rpg_ws
from check_display_cells import expect
from check_shift import overlays
from check_story_credits import Ending
from message_text import LANGUAGES

ARCHIVE = "Data_arc_pac/RPG_SCRIPT_J.pac"
NAME = "pit01.lzws"
CALL = 0x551B
KEY = 79
VALUE = 0x5A3C


def edit_script(files, rom=None):
    """Build from CSV, check the exact instruction changes and restore the original archive."""
    members = pac.parse_pac(files[ARCHIVE])
    original = dict(members)[NAME]

    def pack(blob):
        return pac.pack_pac([(name, blob if name == NAME else data) for name, data in members])

    with TemporaryDirectory() as temp:
        template = Path(temp) / NAME
        template.write_bytes(original)
        folder = Path(temp) / "source"
        output = Path(temp) / "out" / NAME
        rpg_ws.export(template, folder)
        table = folder / "before_wait.csv"
        header = table.read_bytes()
        table.write_bytes(header + f"{CALL:#x},{KEY},{VALUE:#x}\n".encode("ascii"))
        rpg_ws.build(template, folder, output)
        edited = output.read_bytes()
        source = rpg_ws.parse(original)
        script = rpg_ws.parse(edited)
        start = len(source.code)
        expect("growth", len(script.code), start + 16)
        expect("unchanged data and metadata", replace(script, code=source.code) == source, True)
        expect("startup slots", rpg_ws.registrations(script.code), rpg_ws.registrations(source.code))
        listing = rpg_ws.instructions(script.code)
        for pc, ins in rpg_ws.instructions(source.code).items():
            expect("original instruction", listing[pc], replace(ins, value=start) if pc == CALL else ins)
        expect("setter and wait", (listing[start + 8].value, listing[start + 13].value), (0x1D41, 0x1F39))
        table.write_bytes(header)
        rpg_ws.build(template, folder, output)
        expect("restored script", output.read_bytes() == original, True)
        expect("restored archive", pack(output.read_bytes()) == files[ARCHIVE], True)

    expected = {**files, ARCHIVE: pack(edited)}
    if rom is None:
        return expected
    actual = pac.nitrofs_files(rom)
    expect("only the requested pit01 edit in NitroFS", actual == expected, True)
    return actual


class WriteEnding(Ending):
    check_return = False

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        with self.maps.isolated():
            tests = self.gate_tests(6)
            for previous, done in ((0, 0), (0, 1), (1, 1)):
                flags = dict.fromkeys(range(0x2959, 0x295F), 1)
                flags.update({0x295F: previous, 0x2960: done, KEY: 123})
                with b.case(f"skip {previous}/{done}", flags):
                    expect("skip scene", self.enter(6, tests, flags), False)
                    expect("no extension", len(script.code) - 16 in b.ips, False)
                    self.variables({KEY: 123})
        super().check_entries(stem, script, rows)

    def play(self, stem, lang, requests, resumes):
        b = self.branches
        start = len(b.script.code) - 16
        expect("redirected wait call", (CALL + 3, start) in pairwise(b.ips), True)
        b.results = []
        b.pending(start + 8, 0x900, KEY, VALUE)
        before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
        expect("initial variable 79", before[0xC2:0xC4], bytes(2))
        b.finish()
        expected = before[:0xC2] + VALUE.to_bytes(2, "little") + before[0xC4:]
        expect("only variable 79", self.cpu.mem_read(b.story_save, 0x4AC) == expected, True)
        b.results = []
        self.until(b.returned, b.dispatch)
        expect("jump to wait", (start + 16, 0x1F39) in pairwise(b.ips), True)
        self.check_return = True
        super().play(stem, lang, requests, resumes)
        expect("checked return", self.check_return, False)

    def command(self, label, code, vm, data):
        command, ip = super().command(label, code, vm, data)
        if self.check_return and command != 0xA01:
            ips = self.branches.ips
            expect("resume after original call", (0x1F53, CALL + 3) in pairwise(ips), True)
            self.check_return = False
        return command, ip

    def credits(self, lang):
        self.variables({KEY: VALUE})
        super().credits(lang)
        self.variables({KEY: VALUE})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="check the edited NitroFS from ninja pac")
    parser.add_argument("--all-languages", action="store_true")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    changed = edit_script(files, args.rom.read_bytes() if args.rom else None)
    languages = LANGUAGES if args.all_languages else ("e",)
    for root in args.links:
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        for lang in languages:
            replay = WriteEnding(root, changed, extra_archives=("Common", "font"))
            replay.replay_ending(root, table, lang, edited=False)
        print(f"{root} OK ({''.join(languages)}): pit01 +16 bytes, 3 skipped gates, 430 wait ticks, "
              "variable 79 restored from the credits save")


if __name__ == "__main__":
    main()
