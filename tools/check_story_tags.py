"""Verify profile alternatives in the story reader and optionally in Klaus's English line 52."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import expect
from check_shift import overlays
from check_story_home import Home
from check_story_lines import HOME
from check_story_text import play_caption
from rpg_text import BUFFER_SIZE

LINE = b"@MA@FB@OC"
SAMPLES = (LINE, b"@MA\nD", b"@M\nQ", b"@JA@EB@0C", b"@M\\Na0001@FX@O!")


class TaggedHome(Home):
    def __init__(self, link, files, selection, packed):
        super().__init__(link, files, original_language="e")
        self.selection = selection
        self.packed = packed

    def render_line(self, branch, lang, text, message):
        expect("Klaus message", message, 52)
        if self.packed:
            expect("packed alternatives", text, LINE)
        body = self.addr["data_ov031_021c9cac"]
        saved = self.cpu.context_save()
        for bit in (0, 1):
            selected = bit if self.selection == "profile" else int(self.selection == "F")
            for sample in SAMPLES:
                with self.maps.saved_allocations():
                    self.cpu.context_restore(saved)
                    if sample != LINE or not self.packed:
                        self.cpu.mem_write(body, sample.ljust(BUFFER_SIZE, b"\0"))
                    pages = []
                    play_caption(branch, lang, sample, profile_bit=bit, expected_branch=selected,
                                 capture=pages.append, continuation=(HOME.call + 3, *HOME.continuation))
                    expect("one page", len(pages), 1)
                    if sample == LINE:
                        self.pages[bit] = pages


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
    args = parser.parse_args()
    if args.melonds and not args.packed:
        parser.error("--melonds requires --packed")
    for link in args.links:
        linked = link / "yugioh2011_eur.nds"
        rom = args.packed or linked
        data = rom.read_bytes()
        if args.packed:
            expect("packed caption code", caption_overlay(data) == caption_overlay(linked.read_bytes()), True)
        story = TaggedHome(link, pac.nitrofs_files(data), args.branch, bool(args.packed))
        del data
        story.story_requests("hom01", False)
        expect("same display across profiles", story.pages[0] == story.pages[1], args.branch != "profile")
        print(f"{link} OK: {args.branch}, both appearance bits, {len(SAMPLES)} lines each, unchanged appearance")
        if args.melonds:
            from check_melonds_race import check, hint_caption

            check(args.melonds, link, rom, 1, home_value=0, confirm_caption="button",
                  caption=hint_caption(story.pages[0]))


if __name__ == "__main__":
    main()
