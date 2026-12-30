"""Check a dialogue-only player alias with the original profile name still available."""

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
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

LINE = b"A\\Na0001Z"
SAMPLES = (
    LINE, b"\\Na0001\\Na0001!", b"\\co03A\\Na0001\\co15Z",
    b"X" * 119 + b"\\Na0001Z", b"@M\\Na0001@FZ@O!", b"ABC",
)


class AliasHome(Home):
    def __init__(self, link, files, alias, packed):
        super().__init__(link, files, original_language="e")
        self.alias = alias
        self.packed = packed

    def render_line(self, branch, lang, text, message):
        expect("Klaus message", message, 52)
        if self.packed:
            expect("packed player line", text, LINE)
        body = self.addr["data_ov031_021c9cac"]
        saved = self.cpu.context_save()
        for profile in (("e", b"MAX"), ("j", b"X\x82\xa0")):
            for sample in SAMPLES:
                with self.maps.saved_allocations():
                    self.cpu.context_restore(saved)
                    if sample != LINE or not self.packed:
                        self.cpu.mem_write(body, sample.ljust(BUFFER_SIZE, b"\0"))
                    pages = []
                    play_caption(branch, lang, sample, profile_bit=0, player=profile, alias=self.alias,
                                 capture=pages.append, continuation=(HOME.call + 3, *HOME.continuation))
                    if sample == LINE:
                        self.pages[profile[0]] = pages
        expect("profiles display the same name", self.pages["e"] == self.pages["j"], self.alias is not None)

    def check_names(self):
        box = self.state + 0x3DC
        stream = self.addr["data_ov031_021c9cac"]
        identity = self.addr["gSaveProfile"] + 0x0C
        buffer = self.addr["gCaptionNameText"]

        def cursor(data):
            self.cpu.mem_write(stream, data + b"!\0")
            self.cpu.mem_write(box + 0x14, struct.pack("<I", stream))

        for number in (0, 1, 9, 10, 100, 1000, 9999):
            cursor(b"%04d" % number)
            expect("name ID", self.call("StoryCaption_ReadFourDigits", box), number)
            expect("four digits consumed", self.word(box + 0x14), stream + 4)
        for language in range(8):
            for name in (b"", b"MAX", b"X" * 20):
                saved = bytes([0xF8 | language]) + name.ljust(21, b"\0")
                self.cpu.mem_write(identity, saved)
                self.cpu.mem_write(buffer, b"!" * 256)
                self.call("StoryCaption_PreparePlayerName")
                label = (b"@E" if language else b"@J") + name + b"@O\0"
                expect("label name", bytes(self.cpu.mem_read(buffer, 256)), label.ljust(256, b"!"))
                expect("profile", bytes(self.cpu.mem_read(identity, 22)), saved)

        # Isolate the other name ID path at the archive lookup boundary.
        calls = []

        def lookup(cpu, pc, size, user):
            calls.append((cpu.reg_read(UC_ARM_REG_R0), self.word(box + 0x104), self.word(box + 0x120)))
            cpu.reg_write(UC_ARM_REG_R0, stream + 16)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        cursor(b"Na0002")
        self.cpu.mem_write(stream + 16, b"OTHER\0")
        self.cpu.mem_write(box + 0x120, b"\xff" * 4)
        pc = self.addr["StoryCaption_LookupInsertion"]
        hook = self.cpu.hook_add(UC_HOOK_CODE, lookup, begin=pc, end=pc)
        try:
            self.call("StoryCaption_ReadCommand", box)
        finally:
            self.cpu.hook_del(hook)
        expect("other name lookup", calls, [(box, 2, 0)])
        expect("name command length", self.word(box + 0x14), stream + 6)
        expect("name insertion mode", self.word(box), 5)
        dest = self.addr["gCaptionScratch"] + 6
        expect("other name cursor", self.word(box + 0x48), dest)
        expect("other name text", bytes(self.cpu.mem_read(dest, 6)), b"OTHER\0")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--alias", action="store_const", const=b"ACE", help="expect CAPTION_USE_ALIAS set to 1")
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
        story = AliasHome(link, pac.nitrofs_files(data), args.alias, bool(args.packed))
        del data
        story.story_requests("hom01", False)
        story.check_names()
        print(f"{link} OK: alias={args.alias!r}, both profiles, label formatting and other name control", flush=True)
        if args.melonds:
            from check_melonds_race import check, hint_caption

            page = hint_caption(story.pages["e"])
            check(args.melonds, link, rom, 1, home_value=0, confirm_caption="button",
                  player_name=b"MAX", caption=page)


if __name__ == "__main__":
    main()
