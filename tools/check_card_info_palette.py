"""Follow overlay 8 from panel activation through a complete cycle of page prompts."""

import argparse
import struct
from pathlib import Path

import ntbg
import pac
from check_card_info_draw import PLAIN, RUBY, MonsterPanel
from check_display_cells import ARGS, SCRATCH, expect
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

PARAMS = 0x02351000
IMAGE = 0x02370000
PALETTE = 0x05000000
BG = 0x06000000
PROMPT = "/duel2d/page_lr.lz5bg"


class OverlayPanel(MonsterPanel):
    def __init__(self, root, files):
        super().__init__(root, files)
        self.assets = {f"/{folder}/{name}": data for folder in ("duel2d", "trunk")
                       for name, data in pac.parse_pac(files[f"Data_arc_pac/{folder}.pac"])}
        self.cpu.mem_map(PALETTE, 0x1000)
        self.cpu.mem_write(PALETTE, b"\xCC" * 512)
        self.write(0x0400000C, 0)  # Let the overlay program the two screen bases.
        self.write(self.addr["gGxDmaChannel"], 0xFFFFFFFF)
        self.cpu.mem_write(self.addr["func_ov008_0214c840"], (root / "build/arm9_ov008.bin").read_bytes())
        self.loaded = None
        self.ticks = 0
        for name in ("File_Load", "File_Free", "DC_FlushRange", "DC_StoreRange", "DC_StoreAll"):
            address = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.hook, name, begin=address, end=address)

    def hook(self, cpu, pc, size, name):
        if name == PLAIN and cpu.reg_read(ARGS[0]) != self.page:
            return  # Let the name and statistics render on the global page.
        if name == "File_Load":
            a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
            expect("panel load", (self.loaded, b, c), (None, 4, 0))
            self.loaded = bytes(cpu.mem_read(a, 64)).split(b"\0")[0].decode("ascii").lower()
            cpu.mem_write(IMAGE, ntbg.decode(self.assets[self.loaded]))
            cpu.reg_write(ARGS[0], IMAGE)
        elif name == "File_Free":
            expect("panel image", (self.loaded is not None, cpu.reg_read(ARGS[0])), (True, IMAGE))
            self.loaded = None
        elif name not in ("DC_FlushRange", "DC_StoreRange", "DC_StoreAll"):
            return super().hook(cpu, pc, size, name)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def update(self, key):
        self.cpu.mem_write(self.addr["gDuelSetup"] + 0x54, struct.pack("<H", key))
        expect("overlay update", self.call("func_ov008_0216be2c", PARAMS, thumb=False, limit=5000000), 0)
        self.ticks += 1
        expect("indicator timer", self.word(self.panel + 0x98), self.ticks)

    def draw_tick(self, page, phase, prompt):
        expect("overlay draw", self.call("func_ov008_0216beb0", PARAMS, thumb=False, limit=5000000), 1)
        expect("page state", struct.unpack("<3I", self.cpu.mem_read(self.panel + 0x18, 12)),
               (phase, int(prompt), page))
        expect("image released", self.loaded, None)
        expect("BG2 and BG3", self.word(0x0400000C), 0x0F000E00)
        expect("text palette", self.cpu.mem_read(PALETTE, 32), self.gray)
        expect("prompt palette", self.cpu.mem_read(PALETTE + 0x1A0, 32), self.colors)
        step = self.ticks % 80 // 4
        distance = min(step, 19 - step)
        first = 0xD2AE + 15 * max(0, distance - 3)
        for row in range(3):
            offset = 0x7000 + (19 + row) * 64 + 27 * 2
            start = first + row * 5
            entries = tuple(range(start, start + 5)) if prompt and distance < 9 else (0,) * 5
            expect("BG2 prompt", struct.unpack("<5H", self.cpu.mem_read(BG + offset, 10)), entries)

    def check(self, ruby):
        self.renderer = RUBY if ruby else PLAIN
        lang = 0 if ruby else 1
        self.write(SCRATCH, lang)
        self.write(self.addr["gSaveProfile"] + 0x2438, (lang << 8) | (ruby << 14))
        self.labels("j" if ruby else "e")
        self.call("Font_SetLanguage", lang)
        self.write(PARAMS, self.cids[4065], 0, 0, 0, 0)
        self.gray = self.cpu.mem_read(self.addr["gTextGrayPalette"], 32)
        image = ntbg.decode(self.assets[PROMPT])
        blocks = ntbg.blocks(image)
        colors, _ = blocks[b"PALT"]
        self.colors = image[colors + 4:colors + 36]
        pos, size = blocks[b"BGDT"]
        expect("activate", self.call("func_ov008_0216bed0", PARAMS, 1, thumb=False, limit=1000000), 1)
        expect("prompt sheet", self.cpu.mem_read(BG + 0x55C0, 90 * 32) == image[pos + size - 90 * 32:pos + size], True)
        lengths = (5, 7, 7, 7, 2) if ruby else (11, 12, 3)
        first = None
        for index, length in enumerate((*lengths, lengths[0])):
            number = index % len(lengths)
            # Press bit 11 on every busy tick as well as when the prompt is ready.
            self.update(0x800 if index else 0x400)
            if not index:
                self.call("CardInfo_SetDescriptionMask", 5)
            expect("cleared text", any(self.cpu.mem_read(BG + 0x28A0, 361 * 32)), False)
            self.draw_tick(number, 2, index > 0)
            self.update(0x800)
            self.draw_tick(number, 3, index > 0)
            self.lines.clear()
            for line in range(1, length + 1):
                self.update(0x800)
                self.draw_tick(number, 3 if line < length else 0, index > 0 or line == length)
                expect("one line per tick", len(self.lines), line)
            expect("page turn cues", self.cues, [(99, 0xFFFFFFFF, 0, 1)] * index)
            expect("wrap flag", self.word(self.panel + 0x24), int(number + 1 == len(lengths)))
            for row in range(19):
                start = 0x145 + 19 * row
                entries = self.cpu.mem_read(BG + 0x78D8 + row * 64, 38)
                expect("BG3 text in bank zero", struct.unpack("<19H", entries), tuple(range(start, start + 19)))
            tiles = self.cpu.mem_read(BG + 0x28A0, 361 * 32)
            expect("text indices", {b >> shift & 15 for b in tiles for shift in (0, 4)}, set(range(16)))
            if not index:
                first = tiles
            elif not number:
                expect("first page after wrap", tiles == first, True)
            # A different key must leave the completed page on screen.
            self.update(0x400)
            self.draw_tick(number, 0, True)
            expect("unrelated key", self.cpu.mem_read(BG + 0x28A0, 361 * 32) == tiles, True)
        expect("body lookups", self.lookups, [("Card_GetRubyDesc" if ruby else "Card_GetDesc", self.cids[4065])] * 2)
        expect("headings with wrap", len(self.headers), 2)
        return self.ticks


def run(root):
    files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
    ticks = sum(OverlayPanel(root, files).check(ruby) for ruby in (False, True))
    print(f"{root} overlay 8 OK: {ticks} ticks, 8 page turns, 2 wraps, BG2 and BG3 palettes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    for link in parser.parse_args().roots:
        run(link)
