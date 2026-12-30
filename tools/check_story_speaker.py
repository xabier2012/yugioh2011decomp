"""Replay both Klaus home calls and check the same IDs in another map."""

import argparse
import zlib
from pathlib import Path

import pac
from check_display_cells import expect
from check_rpg_paths import StoryReplay
from check_story_dialogue import check_dialogue, message
from check_story_lines import caption_image
from check_story_text import PAGE_BYTES, SUB_BG
from message_text import LANGUAGES

# Script call, original name, message.
CASES = {
    "hom01": ((0x3BAF, 201, 52), (0x3BE5, 201, 52), (0x3DC6, 201, 120)),
    "man10": ((0x3F6C, 201, 52),),
    "dae05": ((0x59E1, 0x812C, 451),),
}


class SpeakerReplay(StoryReplay):
    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        profile = self.addr["gSaveProfile"] + 12
        for call, name, line in CASES[stem]:
            group = "system" if name & 0x8000 else stem
            title = 204 if self.hidden and (stem, name, line) == ("hom01", 201, 52) else name & 0x7FFF
            for lang in ("e", "s"):
                with self.maps.isolated(), b.case(f"{stem} {call:#x} {lang}", {}):
                    self.call("func_ov031_0216b044", self.state + 0x500)
                    argument = name if name < 0x8000 else name | 0xFFFF0000
                    self.call("TextPage_Init", self.state + 0x3DC + 0xA4, 32, 24, thumb=True)
                    self.cpu.mem_write(SUB_BG, bytes(PAGE_BYTES))
                    b.expect(call, 0x882, argument, line, 0xFFFFFFFF, 0, 1, start=call - 11)
                    before = bytes(self.cpu.mem_read(profile, 22))
                    check_dialogue(b, LANGUAGES.index(lang), caption=(group, name, line), title_id=title)
                    expect("profile name and language", self.cpu.mem_read(profile, 22) == before, True)
                    label = message(self.archives, lang, title)[0]
                    if name & 0x8000:
                        expect("empty speaker", label, b"")
                    elif title == 204:
                        expect("unknown speaker", label, b"???")
                    else:
                        expect("ordinary speaker", label, b"Klaus")
                    if call == 0x3BE5 and lang == "e":
                        self.page = caption_image(self.cpu.mem_read(SUB_BG + 14 * 1024, 7 * 1024))
                        expect("speaker ink", self.page.histogram()[15], 39 if self.hidden else 81)


def check_screen(emulator, link, rom, page):
    from check_melonds_race import REPLIES, check

    def matches(screen):
        if zlib.crc32(screen.crop((6, 136, 188, 183)).tobytes()) != REPLIES["EN"][52]:
            return False
        # Compare the speaker with the linked renderer while leaving the frame out.
        colors = {(251, 251, 251): 15, (0, 0, 0): 8}
        pixels, indices = screen.load(), page.load()
        return all(colors.get(pixels[x, y], 0) == indices[x, y - 112]
                   for y in range(117, 130) for x in range(8, 39))

    check(emulator, link, rom, 1, home_value=0, confirm_caption="button", caption=matches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--hidden", action="store_true", help="expect CAPTION_HIDE_KLAUS_52 enabled")
    parser.add_argument("--melonds", type=Path, help="check the English label, original body and return to the map")
    args = parser.parse_args()
    for link in args.links:
        rom = link / "yugioh2011_eur.nds"
        files = pac.nitrofs_files(rom.read_bytes())
        for stem in CASES:
            replay = SpeakerReplay(link, files)
            replay.hidden = args.hidden
            replay.story_requests(stem, False)
            if args.melonds and stem == "hom01":
                check_screen(args.melonds, link, rom, replay.page)
        print(f"{link} speaker OK: hidden={args.hidden}, five calls in English and Spanish, profile unchanged")


if __name__ == "__main__":
    main()
