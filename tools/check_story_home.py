"""Follow the saved race variable into Klaus's repeat conversation at home."""

import argparse
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import pac
import rpg_text
import rpg_ws
from check_display_cells import expect
from check_rpg_paths import StoryReplay
from check_story_dialogue import check_dialogue
from check_story_race import KEY, VALUE, edit_script, victory_write
from unicorn.arm_const import UC_ARM_REG_R0

CALL = 0x3BE5
BLOCK = 0x56D2

EXAMPLE = """id,j,e,g,f,i,s,k
149,お見事！,Great win!,Toller Sieg!,Belle victoire !,Bella vittoria!,¡Gran victoria!,멋진 승리!
"""


def new_reply(files, rom):
    """Check all seven extensions against the original archives and the script edit."""
    with TemporaryDirectory() as tmp:
        table = Path(tmp) / rpg_text.HOME_TABLE
        table.write_text(EXAMPLE, encoding="utf-8")
        lines = rpg_text.home_lines(table)[149]
        changed = home_reply(files, extra=table)
    for group in (rpg_text.INDEX, rpg_text.TEXT):
        path = f"Data_arc_pac/{group}.pac"
        members = dict(pac.parse_pac(files[path]))
        for lang, block in lines.items():
            idx = f"hom01_idx_{lang}.bin"
            txt = f"hom01_txt_{lang}.bin"
            if group == rpg_text.INDEX:
                expect("index entries", len(members[idx]), 600)
                end = int.from_bytes(members[idx][-4:], "little")
                members[idx] += (end + len(block)).to_bytes(4, "little")
            else:
                members[txt] += block
        changed[path] = pac.pack_pac(list(members.items()))
    expect("only new hom01 lines and condition in NitroFS", pac.nitrofs_files(rom) == changed, True)
    return changed


def home_reply(files, rom=None, *, extra=None):
    """Build the combined example and reject unrelated NitroFS changes."""
    header = b"call,speaker,message,variable,equals,replacement\n"
    replacement = 149 if extra else 120
    row = f"{CALL:#x},0xc9,52,{KEY},{VALUE:#x},{replacement}\n".encode("ascii")
    inputs = files if extra else victory_write(files)
    changed, source, script = edit_script(inputs, rom, "message_if.csv", header, header + row,
                                          script="hom01.lzws", extra=extra)
    expect("extension", (len(source.code), len(script.code)), (BLOCK, BLOCK + 32))
    expect("unchanged data and metadata", replace(script, code=source.code) == source, True)
    expect("startup slots", rpg_ws.registrations(script.code), rpg_ws.registrations(source.code))
    listing = rpg_ws.instructions(script.code)
    for pc, ins in rpg_ws.instructions(source.code).items():
        expect("original instruction", listing[pc], replace(ins, value=BLOCK) if pc == CALL else ins)
    return changed


class Home(StoryReplay):
    new_line = False

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        expect("interaction slots", [r.slot for r in rows if r.target == 0x5570], [12, 20])
        edited = len(script.code) == BLOCK + 32
        replacement = 149 if self.new_line else 120
        cases = [(value, None) for value in (0, VALUE, VALUE - 1, VALUE + 1)]
        if self.new_line:
            for language in range(len(rpg_text.LANGUAGES)):
                with self.maps.isolated(), b.case(f"unchanged 120 {language}", {}):
                    self.call("func_ov031_0216b044", self.state + 0x500)
                    b.expect(0x3DC6, 0x882, 201, 120, 0xFFFFFFFF, 0, 1, start=0x3DBB)
                    check_dialogue(b, language, caption=(stem, 201, 120))
                cases.extend([(0, language), (VALUE, language)])
        for value, language in cases:
            flags = {0x27F9: 0, 0x27DB: 0, 0x2838: 1, 0x283A: 0, KEY: value}
            with self.maps.isolated(), b.case(f"Klaus {value:#x}", flags):
                if language is not None:
                    self.call("func_ov031_0216b044", self.state + 0x500)
                before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
                b.expect(0x55B3, 0x901, 0x27F9, start=0x5570, argument=2)
                b.finish(0)
                b.read(0x55CA, 0x27DB, 0)
                b.read(0x55E1, 0x2838, 1)
                b.read(0x55EB, 0x283A, 0)
                self.presentation(b, (0x550, 0x552, 0x554, 0xA01))
                alternate = edited and value == VALUE
                args = (201, replacement if alternate else 52, 0xFFFFFFFF, 0, 1)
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
                if language is not None:
                    check_dialogue(b, language, caption=(stem, 201, args[1]))
                    continue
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
    edits = parser.add_mutually_exclusive_group()
    edits.add_argument("--new-rom", type=Path, help="check the new localized Klaus line from ninja pac")
    edits.add_argument("--reply-rom", type=Path, help="check the combined crs01 and hom01 edits from ninja pac")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.link / "yugioh2011_eur.nds").read_bytes())
    if args.new_rom:
        home = Home(args.link, new_reply(files, args.new_rom.read_bytes()))
        home.new_line = True
        home.story_requests("hom01", False)
        print(f"{args.link} OK: Klaus 52, 120 and 149 in seven languages, same return and story bytes")
        return
    changed = home_reply(files, args.reply_rom.read_bytes() if args.reply_rom else None)
    for data in (files, changed):
        Home(args.link, data).story_requests("hom01", False)
    print(f"{args.link} OK: Klaus line 52 or 120, variable 79 and neighbors, same return and story bytes")


if __name__ == "__main__":
    main()
