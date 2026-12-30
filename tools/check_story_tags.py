"""Verify profile alternatives in the story reader and optionally in Klaus's English line 52."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import expect
from check_rpg_paths import STACK
from check_shift import overlays
from check_story_home import Home
from check_story_lines import HOME
from check_story_text import (
    PAGE_BYTES,
    SUB_BG,
    caption_bitmap,
    draw_caption_glyph,
    play_caption,
)
from rpg_text import BUFFER_SIZE
from unicorn.arm_const import UC_ARM_REG_R3

LINE = b"@MA@FB@OC"
SAMPLES = (LINE, b"@MA\nD", b"@M\nQ", b"@JA@EB@0C", b"@M\\Na0001@FX@O!")


# Retain the end-of-row wide glyph. The reader wraps only after drawing it.
LAYOUT = (b"W" * 120, b"A" * 119 + b"@J\x82\xa0", b"\\co03Q\\wa003Z", b"\xb7\xbc\xbd")


def check_speaker(story, body):
    """Call the whole-string path with the speaker coordinates used by the field."""
    cpu = story.cpu
    box = story.state + 0x3DC
    story.call("TextPage_Init", box + 0xA4, 32, 24, thumb=True)
    page = bytearray(PAGE_BYTES)
    cpu.mem_write(SUB_BG, bytes(page))
    cpu.mem_write(body, b"A\0")
    cpu.mem_write(STACK, struct.pack("<I", 15))
    cpu.reg_write(UC_ARM_REG_R3, body)
    font = story.addr["gTextWideLatin"]
    previous = story.word(font)
    story.call("StoryCaption_DrawSpeaker", box, 8, 116, limit=500000)
    expect("speaker font restored", story.word(font), previous)
    draw_caption_glyph(page, caption_bitmap(story.caption_fonts, "e", b"A"), 8, 117, 15)
    expect("speaker text and shadow", cpu.mem_read(SUB_BG, PAGE_BYTES) == page, True)


class TaggedHome(Home):
    def __init__(self, link, files, selection, packed, origin=None):
        super().__init__(link, files, original_language="e")
        self.selection = selection
        self.packed = packed
        self.origin = origin

    def render_line(self, branch, lang, text, message):
        expect("Klaus message", message, 52)
        if self.packed:
            expect("packed alternatives", text, LINE)
        body = self.addr["data_ov031_021c9cac"]
        saved = self.cpu.context_save()
        for bit in (0, 1):
            selected = bit if self.selection == "profile" else int(self.selection == "F")
            extra = LAYOUT if self.origin and bit == 0 else ()
            for sample in SAMPLES + extra:
                with self.maps.saved_allocations():
                    self.cpu.context_restore(saved)
                    if sample != LINE or not self.packed:
                        self.cpu.mem_write(body, sample.ljust(BUFFER_SIZE, b"\0"))
                    pages = []
                    play_caption(branch, lang, sample, profile_bit=bit, expected_branch=selected,
                                 origin=self.origin or (8, 136), capture=pages.append,
                                 continuation=(HOME.call + 3, *HOME.continuation))
                    expect("one page", len(pages), 1)
                    if sample == LINE:
                        self.pages[bit] = pages
        if self.origin:
            self.cpu.context_restore(saved)
            check_speaker(self, body)


def caption_overlay(rom):
    row = overlays(rom)["ov031"]
    fat = pac.u32(rom, 0x48)
    start, end = struct.unpack_from("<II", rom, fat + 8 * row[6])
    return row, rom[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--branch", choices=("profile", "M", "F"), default="profile")
    parser.add_argument("--packed", type=Path, help="require @MA@FB@OC in hom01 English line 52")
    parser.add_argument("--melonds", type=Path, help="check the packed line with a temporary home save")
    parser.add_argument("--origin", nargs=2, type=int, metavar=("X", "Y"),
                        help="also check the body origin, full rows, wide glyph and fixed speaker position")
    args = parser.parse_args()
    if args.melonds and not args.packed:
        parser.error("--melonds requires --packed")
    for link in args.links:
        linked = link / "yugioh2011_eur.nds"
        rom = args.packed or linked
        data = rom.read_bytes()
        if args.packed:
            expect("packed caption code", caption_overlay(data) == caption_overlay(linked.read_bytes()), True)
        story = TaggedHome(link, pac.nitrofs_files(data), args.branch, bool(args.packed), args.origin)
        del data
        story.story_requests("hom01", False)
        expect("same display across profiles", story.pages[0] == story.pages[1], args.branch != "profile")
        print(f"{link} OK: {args.branch}, both appearance bits, {len(SAMPLES)} lines each, unchanged appearance")
        if args.origin:
            print(f"Body origin {tuple(args.origin)}, {len(LAYOUT)} layout cases, speaker at (8, 117)")
        if args.melonds:
            from check_melonds_race import check, hint_caption

            prompt = set() if args.origin else None
            check(args.melonds, link, rom, 1, home_value=0, confirm_caption="button",
                  caption=hint_caption(story.pages[0]), prompt_frames=prompt)
            if prompt is not None:
                print("Prompt frames:", " ".join(f"{crc:08X}" for crc in sorted(prompt)))


if __name__ == "__main__":
    main()
