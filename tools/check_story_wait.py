"""Check explicit story waits in Klaus's first line and optionally time the pause in melonDS."""

import argparse
from pathlib import Path

import pac
from check_display_cells import expect
from check_story_home import Home
from check_story_lines import HOME
from check_story_tags import caption_overlay
from check_story_text import play_caption
from rpg_text import BUFFER_SIZE

LINE = b"A\\wa300B"
SAMPLES = (
    b"A", b"AB", b"A\\wa000B", b"A\\wa001B", b"A\\wa029B", b"A\\wa030B", b"A\\wa031B",
    b"A\\wa001\\wa060B", b"A\\wa060\\nB", b"A\\Na0001\\wa060B", LINE,
)


class WaitHome(Home):
    def __init__(self, link, files, cap, packed):
        super().__init__(link, files, original_language="e")
        self.cap = cap
        self.packed = packed

    def render_line(self, branch, lang, text, message):
        expect("Klaus message", message, 52)
        if self.packed:
            expect("packed wait", text, LINE)
        body = self.addr["data_ov031_021c9cac"]
        saved = self.cpu.context_save()
        for sample in SAMPLES:
            with self.maps.saved_allocations():
                self.cpu.context_restore(saved)
                if sample != LINE or not self.packed:
                    self.cpu.mem_write(body, sample.ljust(BUFFER_SIZE, b"\0"))
                pages = []
                play_caption(branch, lang, sample, profile_bit=0, wait_cap=self.cap, capture=pages.append,
                             continuation=(HOME.call + 3, *HOME.continuation))
                expect("one page", len(pages), 1)
                self.pages[sample] = pages
        expect("unchanged final pixels", self.pages[LINE] == self.pages[b"AB"], True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--cap", type=int, choices=(0, 30), default=0, help="expected CAPTION_MAX_WAIT")
    parser.add_argument("--packed", type=Path, help=r"require A\wa300B in English hom01 line 52")
    parser.add_argument("--melonds", type=Path, help="compare the first glyph and final page in a temporary home save")
    args = parser.parse_args()
    if args.melonds and not args.packed:
        parser.error("--melonds requires --packed")
    for link in args.links:
        linked = link / "yugioh2011_eur.nds"
        rom = args.packed or linked
        data = rom.read_bytes()
        if args.packed:
            expect("packed caption code", caption_overlay(data) == caption_overlay(linked.read_bytes()), True)
        story = WaitHome(link, pac.nitrofs_files(data), args.cap, bool(args.packed))
        del data
        story.story_requests("hom01", False)
        print(f"{link} OK: {len(SAMPLES)} lines, wait cap {args.cap}, pixels and script continuation", flush=True)
        if args.melonds:
            from check_melonds_race import check, hint_caption

            check(args.melonds, link, rom, 1, home_value=0, confirm_caption="button",
                  caption=hint_caption(story.pages[LINE]), caption_wait=(hint_caption(story.pages[b"A"]), args.cap))


if __name__ == "__main__":
    main()
