"""Replay both Klaus home calls and check the same IDs in another map."""

import argparse
import struct
import zlib
from pathlib import Path

import lz
import nclr
import nscr
import pac
from check_display_cells import expect
from check_rpg_paths import STACK, StoryReplay
from check_story_dialogue import check_dialogue, message
from check_story_lines import caption_image
from check_story_text import PAGE_BYTES, SUB_BG
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R3

MAP = 0x0620E000

# Script call, original name, message.
CASES = {
    "hom01": ((0x3BAF, 201, 52), (0x3BE5, 201, 52), (0x3DC6, 201, 120)),
    "man10": ((0x3F6C, 201, 52),),
    "dae05": ((0x59E1, 0x812C, 451),),
}


class SpeakerReplay(StoryReplay):
    def prepare_frame(self):
        screen = lz.decompress(self.archives.members["RPG2D"]["mess_w.lznscr"])
        self.columns = [tuple(struct.unpack_from("<H", screen, nscr.START + 64 * y + 2 * x)[0]
                              for y in range(3)) for x in range(5)]
        self.cpu.mem_write(self.state + 0x7BC, b"".join(struct.pack("<3H", *c) for c in self.columns))
        self.cpu.mem_write(MAP + 13 * 64, b"\xA5" * (5 * 64))

    def check_frame(self, label, lang):
        size = len(label)
        width = size if lang in ("j", "k") or not size else (6 * size + 11) // 8
        offset = self.inset if width and width + self.inset <= 21 else 0
        if width and width + offset + self.padding <= 21:
            width += self.padding
        pieces = ([1] + [3] * (offset - 1)) if offset else []
        pieces += [0] + [2] * width + [4] if width else [1]
        pieces += [3] * max(0, 21 - width - offset)
        expected = bytearray(b"\xA5" * (5 * 64))
        for x, piece in enumerate(pieces):
            for y, tile in enumerate(self.columns[piece]):
                struct.pack_into("<H", expected, (y + 1) * 64 + x * 2, tile)
        expect(f"{lang} frame and neighboring cells for {label!r}",
               self.cpu.mem_read(MAP + 13 * 64, len(expected)) == expected, True)
        return offset * 8, width

    def direct(self):
        """Call the string initializer with staged buffers and the profile font loader intercepted."""
        cpu = self.cpu
        box = self.state + 0x3DC
        speaker = STACK + 0x100
        body = STACK + 0x200
        loads = []

        def loader(uc, pc, size, data):
            loads.append(uc.reg_read(UC_ARM_REG_R0))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        pc = self.addr["Font_LoadPairs"]
        hook = cpu.hook_add(UC_HOOK_CODE, loader, begin=pc, end=pc)
        try:
            for lang, name in (("e", b""), ("e", b"Klaus"), ("e", b"A" * 24), ("e", b"A" * 25),
                               ("e", b"A" * 26), ("e", b"A" * 27), ("j", b"A"), ("j", b"A" * 19),
                               ("j", b"A" * 30), ("k", b"A" * 20), ("k", b"A" * 21), ("e", b"\\Na0001")):
                self.prepare_frame()
                self.call("TextPage_Init", box + 0xA4, 32, 24, thumb=True)
                cpu.mem_write(self.addr["gSaveProfile"] + 0x2438, struct.pack("<I", LANGUAGES.index(lang) << 8))
                cpu.mem_write(self.addr["gSaveProfile"] + 12, b"\xF9MAX\0")
                cpu.mem_write(speaker, name + b"\0")
                cpu.mem_write(body, b"Body\0")
                cpu.mem_write(STACK, bytes(4))
                cpu.reg_write(UC_ARM_REG_R3, 73)
                loads.clear()
                self.call("StoryCaption_OpenStrings", box, speaker, body, limit=2000000)
                player = name == b"\\Na0001"
                label = b"@EMAX@O" if player else name
                address = self.addr["gCaptionNameText"] if player else speaker
                expect("speaker pointer", self.word(box + 4), address)
                expect("speaker string", bytes(cpu.mem_read(address, len(label) + 1)), label + b"\0")
                expect("font switches", loads, [128, 128] if player else [])
                expect("body, fourth argument and cursor", (self.word(box + 8), self.word(box + 16),
                                                          self.word(box + 20)), (body, 73, body))
                self.check_frame(label, lang)
        finally:
            cpu.hook_del(hook)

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
                    self.prepare_frame()
                    b.expect(call, 0x882, argument, line, 0xFFFFFFFF, 0, 1, start=call - 11)
                    before = bytes(self.cpu.mem_read(profile, 22))
                    check_dialogue(b, LANGUAGES.index(lang), caption=(group, name, line), title_id=title)
                    expect("profile name and language", self.cpu.mem_read(profile, 22) == before, True)
                    label = message(self.archives, lang, title)[0]
                    offset, width = self.check_frame(label, lang)
                    if name & 0x8000:
                        expect("empty speaker", label, b"")
                    elif title == 204:
                        expect("unknown speaker", label, b"???")
                    else:
                        expect("ordinary speaker", label, b"Klaus")
                    if call == 0x3BE5 and lang == "e":
                        self.page = caption_image(self.cpu.mem_read(SUB_BG + 14 * 1024, 7 * 1024))
                        self.offset, self.width = offset, width
                        expect("left edge of ink", self.page.getbbox()[0], 9 + offset)
                        expect("speaker ink", self.page.histogram()[15], 39 if self.hidden else 81)
            if stem == "dae05":
                # Supply the gor01 choice arguments at the suspended system message.
                for lang in ("e", "s"):
                    with self.maps.isolated(), b.case(f"choice frame {lang}", {}):
                        self.call("func_ov031_0216b044", self.state + 0x500)
                        self.call("TextPage_Init", self.state + 0x3DC + 0xA4, 32, 24, thumb=True)
                        self.prepare_frame()
                        b.expect(call, 0x882, name | 0xFFFF0000, line, 0xFFFFFFFF, 0, 1, start=call - 11)
                        check_dialogue(b, LANGUAGES.index(lang), alternate=(5160, 5003, 0xFFFFFFFF, 112, 5160))
                        self.check_frame(message(self.archives, lang, 5160)[0], lang)


def frame_matches(screen, offset, width):
    """Match the gold outline. The translucent frame blends with the scene below it."""
    pixels = screen.load()

    def gold(x, y):
        red, green, blue = pixels[x + offset, y + 112]
        return red >= 235 and green >= 220 and blue < 100

    edge = (width + 1) * 8
    for y in range(5):
        left = range(4, 8) if not y else (4 - y,)
        right = range(4) if not y else (min(3 + y, 5),)
        for x in range(8):
            if gold(x, y) != (x in left) or gold(x + edge, y) != (x in right):
                return False
    return True


def check_cyan_rom(base, edited):
    """The example changes one palette word without changing the compressed length."""
    archive = pac.nitrofs_files(base)["Data_arc_pac/RPG2D.pac"]
    member = dict(pac.parse_pac(archive))["mess_w.lznclr"]
    colors = bytearray(lz.decompress(member))
    pos = nclr.color_offsets(colors)[1, 14]
    expect("gold stripe", struct.unpack_from("<H", colors, pos)[0], 0x039F)
    struct.pack_into("<H", colors, pos, 0x7FE0)
    cyan = lz.compress(bytes(colors), member[0])
    expect("unique frame palette", base.count(member), 1)
    expect("only the speaker stripe changed", base.replace(member, cyan) == edited, True)


def cyan_stripe(pixels, offset, width):
    """Check both ends and every repeated tile along the bottom of the nameplate."""
    edge = (width + 1) * 8
    for y in (129, 130):
        for x in range(edge + 8):
            red, green, blue = pixels[x + offset, y]
            cyan = red < 100 and green >= 220 and blue >= 220
            expected = x == edge + 4 if y == 129 else 3 <= x <= edge + 3
            if cyan != expected:
                return False
    return True


def check_screen(emulator, link, rom, page, offset, width, cyan):
    from check_melonds_race import REPLIES, check

    def matches(screen):
        if zlib.crc32(screen.crop((6, 136, 188, 183)).tobytes()) != REPLIES["EN"][52]:
            return False
        if zlib.crc32(screen.crop((80, 20, 180, 110)).tobytes()) != 0x9723B400:
            return False
        if not frame_matches(screen, offset, width):
            return False
        colors = {(251, 251, 251): 15, (0, 0, 0): 8}
        pixels, indices = screen.load(), page.load()
        if cyan and not cyan_stripe(pixels, offset, width):
            return False
        return all(colors.get(pixels[x, y], 0) == indices[x, y - 112]
                   for y in range(117, 130) for x in range(8 + offset, 39 + offset))

    check(emulator, link, rom, 1, home_value=0, confirm_caption="button", caption=matches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--inset", type=int, default=0, choices=range(22), help="speaker offset in columns")
    parser.add_argument("--padding", type=int, default=0, choices=range(21), help="extra columns at the right")
    parser.add_argument("--hidden", action="store_true", help="expect CAPTION_HIDE_KLAUS_52 enabled")
    parser.add_argument("--melonds", type=Path, help="check the English label, original body and return to the map")
    parser.add_argument("--cyan-rom", type=Path, help="check the cyan mess_w stripe in the matching PAC ROM")
    args = parser.parse_args()
    if args.cyan_rom and len(args.links) != 1:
        parser.error("--cyan-rom requires a single matching link")
    for link in args.links:
        rom = link / "yugioh2011_eur.nds"
        if args.cyan_rom:
            check_cyan_rom(rom.read_bytes(), args.cyan_rom.read_bytes())
            rom = args.cyan_rom
            print(f"{rom} cyan speaker stripe OK, other ROM bytes unchanged")
        files = pac.nitrofs_files(rom.read_bytes())
        for stem in CASES:
            replay = SpeakerReplay(link, files)
            replay.hidden = args.hidden
            replay.inset = args.inset
            replay.padding = args.padding
            replay.story_requests(stem, False)
            if args.melonds and stem == "hom01":
                check_screen(args.melonds, link, rom, replay.page, replay.offset, replay.width, bool(args.cyan_rom))
        replay.direct()
        print(f"{link} speaker OK: inset={args.inset}, padding={args.padding}, hidden={args.hidden}, "
              "five messages and one staged choice in English and Spanish, profile unchanged")


if __name__ == "__main__":
    main()
