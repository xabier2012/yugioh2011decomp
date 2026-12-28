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
from check_story_text import play_caption
from PIL import Image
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
        return localized_reply(files, table, 149, rom)


def localized_reply(files, table, message, rom=None):
    """Route Klaus to one translation row, keeping all earlier IDs and the final sentinel."""
    lines = rpg_text.home_lines(table)
    if message not in lines:
        raise ValueError(f"{table}: missing message {message}")
    changed = home_reply(files, extra=table, replacement=message)
    for group in (rpg_text.INDEX, rpg_text.TEXT):
        path = f"Data_arc_pac/{group}.pac"
        members = dict(pac.parse_pac(files[path]))
        for lang in rpg_text.LANGUAGES:
            if group == rpg_text.INDEX:
                idx = f"hom01_idx_{lang}.bin"
                expect("index entries", len(members[idx]), 600)
                end = int.from_bytes(members[idx][-4:], "little")
                offsets = bytearray()
                for row in lines.values():
                    end += len(row[lang])
                    offsets.extend(end.to_bytes(4, "little"))
                members[idx] += offsets
            else:
                members[f"hom01_txt_{lang}.bin"] += b"".join(row[lang] for row in lines.values())
        changed[path] = pac.pack_pac(list(members.items()))
    if rom is not None:
        expect("only new hom01 lines and condition in NitroFS", pac.nitrofs_files(rom) == changed, True)
    return changed


def home_reply(files, rom=None, *, extra=None, replacement=120):
    """Build the combined example and reject unrelated NitroFS changes."""
    header = b"call,speaker,message,variable,equals,replacement\n"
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


def row_advances(lang, text):
    """Measure occupied rows of a plain caption, including trailing spaces and wide glyphs."""
    widths = []
    previous = 0
    for _, column, _, _, glyph in rpg_text.caption_steps(lang, text):
        if glyph:
            if previous == 0:
                widths.append(0)
            widths[-1] = 6 * (previous + len(glyph))
        previous = column
    return widths


def caption_image(tiles):
    """Unpack the seven bottom rows of sub BG tiles with a high-contrast preview palette."""
    pixels = bytearray()
    for y in range(56):
        for tile in range(32):
            start = (y // 8 * 32 + tile) * 32 + y % 8 * 4
            for pair in tiles[start:start + 4]:
                pixels.extend((pair & 15, pair >> 4))
    page = Image.frombytes("P", (256, 56), bytes(pixels))
    palette = [(21, 54, 83)] + [(245, 249, 255)] * 15
    palette[8] = (2, 12, 24)
    page.putpalette(bytes(channel for color in palette for channel in color))
    return page


class Home(StoryReplay):
    def __init__(self, root, files, *, message=None):
        super().__init__(root, files)
        self.message = message
        self.pages = {}

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        expect("interaction slots", [r.slot for r in rows if r.target == 0x5570], [12, 20])
        edited = len(script.code) == BLOCK + 32
        replacement = self.message if self.message is not None else 120
        cases = [(value, None) for value in (0, VALUE, VALUE - 1, VALUE + 1)]
        if self.message is not None:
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
                    text = check_dialogue(b, language, caption=(stem, 201, args[1]))
                    lang = rpg_text.LANGUAGES[language]
                    continuation = (CALL + 3, 0x554, 0x182E, (1, 3))
                    if alternate:
                        widths = row_advances(lang, text)
                        pages = self.pages[lang] = []
                        count = play_caption(b, lang, text, profile_bit=0, capture=pages.append,
                                             continuation=continuation)
                        expect("rendered pages", count, (len(widths) + 2) // 3)
                        expect("captured pages", len(pages), count)
                        print(f"{replacement} {lang}: {count} page(s), row advances in pixels {widths}")
                    elif lang == "s":
                        play_caption(b, lang, text, profile_bit=0, continuation=continuation)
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
    parser.add_argument("--table", type=Path, help="preview a hom01_extra.csv row without rebuilding the ROM")
    parser.add_argument("--message", type=int, help="row to select with --table (default 149)")
    parser.add_argument("--preview", type=Path, help="write the rendered pages to a new directory")
    args = parser.parse_args()
    if args.message is not None and not args.table:
        parser.error("--message requires --table")
    if args.table and args.reply_rom:
        parser.error("--table cannot be combined with --reply-rom")
    if args.preview and not (args.table or args.new_rom):
        parser.error("--preview requires --table or --new-rom")
    if args.preview and args.preview.exists():
        parser.error(f"choose a new preview directory, {args.preview} already exists")
    files = pac.nitrofs_files((args.link / "yugioh2011_eur.nds").read_bytes())
    if args.table or args.new_rom:
        message = 149 if args.message is None else args.message
        rom = args.new_rom.read_bytes() if args.new_rom else None
        try:
            changed = localized_reply(files, args.table, message, rom) if args.table else new_reply(files, rom)
        except (ValueError, OSError) as error:
            parser.error(str(error))
        home = Home(args.link, changed, message=message)
        home.story_requests("hom01", False)
        if args.preview:
            expect("preview languages", set(home.pages), set(rpg_text.LANGUAGES))
            args.preview.mkdir(parents=True)
            for lang, pages in home.pages.items():
                for index, tiles in enumerate(pages, 1):
                    caption_image(tiles).save(args.preview / f"hom01_{message}_{lang}_{index}.png")
        print(f"{args.link} OK: Klaus 52, 120 and {message} in seven languages, same return and story bytes")
        return
    changed = home_reply(files, args.reply_rom.read_bytes() if args.reply_rom else None)
    for data in (files, changed):
        Home(args.link, data).story_requests("hom01", False)
    print(f"{args.link} OK: Klaus line 52 or 120, variable 79 and neighbors, same return and story bytes")


if __name__ == "__main__":
    main()
