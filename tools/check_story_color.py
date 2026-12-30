"""Verify the field command reader and the color of a marked glyph in Klaus's line."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import expect
from check_story_home import Home
from check_story_lines import HOME
from check_story_tags import caption_overlay
from check_story_text import play_caption
from rpg_text import BUFFER_SIZE

LINE = b"A \\co05A \\co15A"
SAMPLES = (
    LINE, b"\\co03A\\co05B\\co04C", b"@M\\co05A@FZ@O!", b"\\co05A\\wa002B",
    b"\\co05A\\Na0001B", b"A\\co05B\\nC\\co15D",
)


class ColorHome(Home):
    def __init__(self, link, files, color, packed):
        super().__init__(link, files, original_language="e")
        self.color = color
        self.packed = packed

    def render_line(self, branch, lang, text, message):
        expect("Klaus message", message, 52)
        if self.packed:
            expect("packed color", text, LINE)
        body = self.addr["data_ov031_021c9cac"]
        saved = self.cpu.context_save()
        for sample in SAMPLES:
            for bit in (0, 1):
                with self.maps.saved_allocations():
                    self.cpu.context_restore(saved)
                    if sample != LINE or not self.packed:
                        self.cpu.mem_write(body, sample.ljust(BUFFER_SIZE, b"\0"))
                    # Only the independent pixel model sees the replacement.
                    expected = sample.replace(b"\\co05", b"\\co%02d" % self.color)
                    pages = []
                    play_caption(branch, lang, expected, profile_bit=bit, capture=pages.append,
                                 continuation=(HOME.call + 3, *HOME.continuation))
                    expect("one page", len(pages), 1)
                    if sample == LINE:
                        self.pages[bit] = pages
        expect("same marked line for both profiles", self.pages[0] == self.pages[1], True)

    def check_commands(self):
        box = self.state + 0x3DC
        stream = self.addr["data_ov031_021c9cac"]
        lookup = self.addr["gCaptionLookupText"]
        profile = self.addr["gSaveProfile"]

        def command(data):
            self.cpu.mem_write(stream, data + b"!\0")
            self.cpu.mem_write(box + 0x14, struct.pack("<I", stream))
            self.call("StoryCaption_ReadCommand", box)
            expect("command length", self.word(box + 0x14), stream + len(data))

        for number in (0, 4, 5, 6, 15, 99):
            command(b"co%02d" % number)
            expect("color", self.word(box + 0x20), self.color if number == 5 else number)
            command(b"sp%02d" % number)
            expect("interval", self.word(box + 0x28), number)
        for value in (-1, 0, 9, 10, 100, 9999):
            self.cpu.mem_write(box + 0x10C, struct.pack("<i", value))
            command(b"Ig00")
            digits = str(value).encode() if value > 0 else b""
            expect("decimal insertion", self.cpu.mem_read(lookup, len(digits) + 1), digits + b"\0")
        # Give single and paired results distinct values. An unknown pair uses row zero.
        pair = self.call("DuelRecords_GetPackedPair", 1, thumb=True)
        expect("fixture pair", self.call("DuelRecords_FindPairByDeck", pair, thumb=True), 1)
        self.cpu.mem_write(box + 0x110, struct.pack("<4I", 2, pair, 3, 0xFFFF))
        for index, (prefix, offset) in enumerate(((b"D", 0x2F4), (b"T", 0x760), (b"R", 0x2F8), (b"X", 0x75C))):
            counts = (index, 10 + index, 98 + index)
            self.cpu.mem_write(profile + offset, bytes(counts))
            for suffix, count in zip((b"w", b"l", b"d"), counts):
                command(prefix + suffix)
                expect("insertion mode", self.word(box), 5)
                expect("record cursor", self.word(box + 0x48), lookup)
                expect("two digits", self.cpu.mem_read(lookup, 3), b"%02d\0" % min(count, 99))


def color_matches(screen, page):
    """Match the marked ink without assuming an RGB value for palette entry 5."""
    palette = {15: (251, 251, 251), 8: (0, 0, 0)}
    pixels, indices = screen.load(), page.load()
    background = set()
    for y in range(136, 184):
        for x in range(6, 208):
            ink = indices[x, y - 136]
            rgb = pixels[x, y]
            if not ink:
                background.add(rgb)
            elif palette.setdefault(ink, rgb) != rgb:
                return False
    colors = set(palette.values())
    if len(colors) != len(palette) or colors & background:
        return False
    print(f"Klaus caption RGB by palette index: {palette}", flush=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--color", type=int, choices=(5, 15), default=5, help="expected CAPTION_COLOR_05")
    parser.add_argument("--packed", type=Path, help="require the marked line in English hom01 message 52")
    parser.add_argument("--melonds", type=Path, help="check the glyphs and shadow in a temporary home save")
    args = parser.parse_args()
    if args.melonds and not args.packed:
        parser.error("--melonds requires --packed")
    for link in args.links:
        linked = link / "yugioh2011_eur.nds"
        rom = args.packed or linked
        data = rom.read_bytes()
        if args.packed:
            expect("packed caption code", caption_overlay(data) == caption_overlay(linked.read_bytes()), True)
        story = ColorHome(link, pac.nitrofs_files(data), args.color, bool(args.packed))
        del data
        story.story_requests("hom01", False)
        story.check_commands()
        print(f"{link} OK: color 05 to {args.color}, both profiles, intervals, numbers and records", flush=True)
        if args.melonds:
            from check_melonds_race import check, hint_caption

            page = hint_caption(story.pages[0])
            check(args.melonds, link, rom, 1, home_value=0, confirm_caption="button",
                  caption=lambda screen, page=page: color_matches(screen, page))


if __name__ == "__main__":
    main()
