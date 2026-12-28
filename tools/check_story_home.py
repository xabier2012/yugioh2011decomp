"""Follow the saved race variable into Klaus's repeat conversation at home."""

import argparse
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pac
import rpg_ws
from check_display_cells import expect
from check_rpg_paths import StoryReplay
from check_story_race import KEY, VALUE, edit_script, victory_write
from unicorn.arm_const import UC_ARM_REG_R0

CALL = 0x3BE5
BLOCK = 0x56D2


def home_reply(files, rom=None):
    """Build the combined example and reject unrelated NitroFS changes."""
    header = b"call,speaker,message,variable,equals,replacement\n"
    row = f"{CALL:#x},0xc9,52,{KEY},{VALUE:#x},120\n".encode("ascii")
    changed, source, script = edit_script(victory_write(files), rom, "message_if.csv", header, header + row,
                                          script="hom01.lzws")
    expect("extension", (len(source.code), len(script.code)), (BLOCK, BLOCK + 32))
    expect("unchanged data and metadata", replace(script, code=source.code) == source, True)
    expect("startup slots", rpg_ws.registrations(script.code), rpg_ws.registrations(source.code))
    listing = rpg_ws.instructions(script.code)
    for pc, ins in rpg_ws.instructions(source.code).items():
        expect("original instruction", listing[pc], replace(ins, value=BLOCK) if pc == CALL else ins)
    return changed


class Home(StoryReplay):
    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        expect("interaction slots", [r.slot for r in rows if r.target == 0x5570], [12, 20])
        edited = len(script.code) == BLOCK + 32
        for value in (0, VALUE, VALUE - 1, VALUE + 1):
            flags = {0x27F9: 0, 0x27DB: 0, 0x2838: 1, 0x283A: 0, KEY: value}
            with self.maps.isolated(), b.case(f"Klaus {value:#x}", flags):
                before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
                b.expect(0x55B3, 0x901, 0x27F9, start=0x5570, argument=2)
                b.finish(0)
                b.read(0x55CA, 0x27DB, 0)
                b.read(0x55E1, 0x2838, 1)
                b.read(0x55EB, 0x283A, 0)
                self.presentation(b, (0x550, 0x552, 0x554, 0xA01))
                alternate = edited and value == VALUE
                args = (201, 120 if alternate else 52, 0xFFFFFFFF, 0, 1)
                if edited:
                    b.expect(BLOCK + 7, 0x901, KEY)
                    expect("condition call", (CALL + 3, BLOCK) in pairwise(b.ips), True)
                    b.finish(value)
                    b.results = []
                    self.until(b.returned, b.dispatch)
                    end = BLOCK + (25 if alternate else 32)
                    expect("selected exit", (end, 0x1AFD) in pairwise(b.ips), True)
                    b.pending(CALL, 0x882, *args, entry=BLOCK)
                else:
                    b.expect(CALL, 0x882, *args)
                self.acknowledge(b)
                self.presentation(b, (0x554, 0xA01), check_return=True)
                b.expect(0x3BF2, 0x888, 0)
                expect("unchanged story", bytes(self.cpu.mem_read(b.story_save, 0x4AC)) == before, True)

    def acknowledge(self, b):
        self.cpu.mem_write(b.data + 0x104, bytes(4))
        self.cpu.reg_write(UC_ARM_REG_R0, 0)

    def presentation(self, b, sequence, *, check_return=False):
        for i, expected in enumerate(sequence):
            b.results, b.ips = [], []
            self.until(b.returned, b.dispatch)
            command, _ = self.command(b.label, b.script.code, b.vm, b.data)
            expect("portrait or wait", command, expected)
            if check_return and i == 0:
                expect("original return", (0x1B15, CALL + 3) in pairwise(b.ips), True)
            self.acknowledge(b)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--reply-rom", type=Path, help="check the combined crs01 and hom01 edits from ninja pac")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.link / "yugioh2011_eur.nds").read_bytes())
    changed = home_reply(files, args.reply_rom.read_bytes() if args.reply_rom else None)
    for data in (files, changed):
        Home(args.link, data).story_requests("hom01", False)
    print(f"{args.link} OK: Klaus line 52 or 120, variable 79 and neighbors, same return and story bytes")


if __name__ == "__main__":
    main()
