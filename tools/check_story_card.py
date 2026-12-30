"""Verify an optional fixed card reference in field messages without changing the script selector."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import expect
from check_story_dialogue import play_lookup
from check_story_home import Home
from check_story_lines import HOME
from check_story_rewards import CARDS, card_tables
from check_story_tags import caption_overlay
from check_story_text import play_caption
from rpg_text import BUFFER_SIZE

LINE = b"A\\Nd01Z"
BARKION = 0x2044
SOLIDARITY = 0x2098


class CardHome(Home):
    def __init__(self, link, files, lang, override, packed, hidden):
        super().__init__(link, files, original_language=lang, title_52=204 if hidden else None)
        self.override = override
        self.packed = packed

    def render_line(self, branch, lang, text, message):
        expect("Klaus message", message, 52)
        if self.packed:
            expect("packed card line", text, LINE)
        body = self.addr["gCaptionBodyText"]
        selector = self.state + 0x4E8
        saved = self.cpu.context_save()
        resume = (HOME.call + 3, *HOME.continuation)
        for initial, slot in ((-1, 1), (BARKION, 0), (BARKION, 1), (BARKION, 99), (SOLIDARITY, 0)):
            with self.maps.saved_allocations():
                self.cpu.context_restore(saved)
                self.cpu.mem_write(selector, struct.pack("<i", initial))
                sample = b"A\\Nd%02dZ" % slot
                if sample != LINE or not self.packed:
                    self.cpu.mem_write(body, sample.ljust(BUFFER_SIZE, b"\0"))
                selected = 10 if initial == -1 else initial
                cid = SOLIDARITY if self.override and slot == 1 else selected
                index = 0 if cid == 10 else CARDS[cid][0]
                pages = []
                with card_tables(self, lang, cid, index) as name:
                    play_caption(branch, lang, sample, profile_bit=0, card=name, capture=pages.append,
                                 continuation=resume)
                expect("script selector", self.word(selector), selected)
                if initial == -1:
                    self.pages[lang] = pages
                    print(f"{lang} card insertion: {name!r}", flush=True)

        # The same lookup also reads system strings using the script selector.
        with self.maps.saved_allocations():
            self.cpu.context_restore(saved)
            self.cpu.mem_write(selector, struct.pack("<i", 9))
            sample = b"A\\It00Z"
            self.cpu.mem_write(body, sample.ljust(BUFFER_SIZE, b"\0"))
            play_lookup(branch, lang, sample, 0, 9, continuation=resume)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--hidden", action="store_true", help="expect the unknown speaker for Klaus's home message 52")
    parser.add_argument("--solidarity", action="store_true", help="expect CAPTION_CARD_01 set to 0x2098")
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
        files = pac.nitrofs_files(data)
        del data
        for lang in ("s", "e"):
            story = CardHome(link, files, lang, args.solidarity, bool(args.packed) and lang == "e", args.hidden)
            story.story_requests("hom01", False)
        print(f"{link} OK: Nd01 override={args.solidarity}, Nd00, Nd99, selector, tables and system text", flush=True)
        if args.melonds:
            from check_melonds_race import check, hint_caption

            page = hint_caption(story.pages["e"])
            check(args.melonds, link, rom, 1, home_value=0, confirm_caption="button",
                  caption=page)


if __name__ == "__main__":
    main()
