"""Replay the panel text and indicator with the linked renderer and fonts from the ROM."""

import struct
from itertools import product

import fw_font
import lcfont
import lz
import pac
from check_display_cells import ARGS, SCRATCH, Machine, expect
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

BG = 0x06000000
MAP = BG + 0x9000
TEXT = SCRATCH + 0x5000
MANAGER = 0x02350000
LC08 = 0x02320000


class PanelText(Machine):
    def __init__(self, root, files, *, hooks=()):
        super().__init__(root, duel=False, hooks=[
            "File_ReadPart", "Link_GetMode", "TextPage_DrawOutlined", "TextPage_DrawSinglePass",
            "NNS_G2dEntryOamManagerOam", *hooks,
        ])
        self.panel = self.addr["sCardInfoPanel"]
        self.sprites = self.addr["sCardInfoSprites"]
        self.page = self.panel + 0x40
        self.cpu.mem_map(0x01FF8000, 0x8000)
        self.cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
        self.cpu.mem_map(BG, 0x20000)
        self.cpu.mem_map(0x06200000, 0x20000)
        self.cpu.mem_map(0x04001000, 0x1000)
        self.files = {f"{folder}/{name}": data for folder in ("bin2", "font")
                      for name, data in pac.parse_pac(files[f"Data_arc_pac/{folder}.pac"])}
        self.call("Card_InitFiles", SCRATCH)
        self.cpu.mem_write(SCRATCH + 0x100, self.files["bin2/card_intid.bin"])
        self.write(SCRATCH + 0x3C, SCRATCH + 0x100)
        # Preload the Japanese half of font slot 5. The 12px glyphs use File_ReadPart.
        self.files.update({"lcfont/" + name: data for name, data in pac.parse_pac(files["Data_arc_pac/LCFont.pac"])})
        self.sheet = lz.decompress(self.files["lcfont/lc08.lzbin"])
        self.cpu.mem_write(LC08, self.sheet)
        self.write(self.addr["gFontSheets"] + 0x2C, LC08)
        self.layers(0)
        self.link = 0

    def write(self, addr, *values):
        self.cpu.mem_write(addr, struct.pack(f"<{len(values)}I", *values))

    def layers(self, sprites):
        first = 7 if sprites else 2
        self.write(self.panel + 0x9C, first, first + 1)
        self.write(self.sprites, sprites, 0, MANAGER)
        self.write(0x0400100C if sprites else 0x0400000C, 0x13981240)

    def hook(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        result = 0
        if name == "File_ReadPart":
            path = bytes(cpu.mem_read(a, 32)).split(b"\0")[0].decode("ascii").lower().lstrip("/")
            if "#" in path:
                lang = cpu.mem_read(self.addr["gSaveProfile"] + 0x2439, 1)[0] & 7
                pointer, = struct.unpack("<I", cpu.mem_read(self.addr["gFileSettings"] + 12 + lang * 4, 4))
                path = path.replace("#", bytes(cpu.mem_read(pointer, 1)).decode("ascii").lower())
            data = self.files[path]
            expect("panel read in bounds", 0 < d <= len(data) - c, True)
            cpu.mem_write(b, data[c:c + d])
        elif name == "Link_GetMode":
            result = self.link
        elif name == "NNS_G2dEntryOamManagerOam":
            self.events.append((a, *struct.unpack("<3H", cpu.mem_read(b, 6)), c))
            result = 1
        else:
            y, height = struct.unpack("<II", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 8))
            text = bytes(cpu.mem_read(b, 80)).split(b"\0")[0]
            self.events.append((a, c, d, y, height, text))
            return  # Observe the run, then let the linked renderer paint it.
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def readings(self, tiles, *, width=512, top=1, colors=None):
        # Compare the seven rows above the first possible outline pixel.
        expected = bytearray(7 * width)
        inks = iter(colors) if colors is not None else None
        for _, _, x, _, size, text in self.events:
            if size != 8:
                continue
            ink = 15 if inks is None else next(inks)
            for code, in struct.iter_unpack(">H", text):
                slot, _, _ = lcfont.locate("lc08.lzbin", code)
                for y, row in enumerate(self.sheet[8 * slot:8 * slot + 7]):
                    for bit in range(8):
                        if row & (0x80 >> bit):
                            expected[width * y + x + bit] = ink
                x += 8
        actual = bytes((tiles[(x // 8) * 32 + (y + top) * 4 + x % 8 // 2] >> (x % 2 * 4)) & 15
                       for y in range(7) for x in range(width))
        for offset, (pixel, want) in enumerate(zip(actual, expected, strict=True)):
            if pixel != want:
                expect(f"LC08 at {offset % width},{top + offset // width}", pixel, want)

    def names(self):
        for link, (language, cid, width, positions) in product((0, 2), (
            (0, 0xD48, 136, (1, 111, 109)),
            (0, 0xD49, 152, (17, 1, 57, 79, 69, 101, 117, 113)),
            (1, 0xD48, 96, (1,)),
        )):
            self.events.clear()
            self.link = link
            available = 240 if link else 256
            self.write(SCRATCH, language)
            self.write(self.addr["gSaveProfile"] + 0x2438, language << 8)
            self.call("Font_SetLanguage", language)
            self.write(self.panel, 1, cid, 0, available, 43)
            self.cpu.mem_write(MAP, b"\xCC" * 192)
            self.cpu.mem_write(BG, b"\xCC" * 0x1840)
            self.call("CardInfo_DrawName", limit=2000000)
            expect("name width and timer", struct.unpack("<3I", self.cpu.mem_read(self.panel + 8, 12)),
                   (width, available, 0))
            expect("centered runs", tuple(e[2] for e in self.events), positions)
            for page, dest, _, y, size, _ in self.events:
                expect("name run", (page, dest, y), (self.addr["gTextPage"], BG + 32,
                                                     6 if language else {8: 1, 12: 9}[size]))
            tiles = self.cpu.mem_read(BG + 32, 6144)
            expect("name glyphs", any(tiles[2048:]), True)
            expect("name tile guards", self.cpu.mem_read(BG, 32) + self.cpu.mem_read(BG + 0x1820, 32),
                   b"\xCC" * 64)
            if language == 0:
                self.readings(tiles)
            left = (available - width) // 16
            columns = 29 if link else 31
            expected = tuple(0xCCCC if x >= columns else 0 if x < left else 1 + row * 64 + x - left
                             for row in range(3) for x in range(32))
            expect("name map and untouched columns", struct.unpack("<96H", self.cpu.mem_read(MAP, 192)), expected)

        self.layers(1)
        self.write(self.sprites + 0x48, 2, 0, 4)
        self.write(self.panel + 16, 5)
        self.events.clear()
        self.call("CardInfo_DrawName")
        expect("sprite name request", struct.unpack("<3I", self.cpu.mem_read(self.sprites + 0x48, 12)), (2, 1, 4))
        expect("sprite name timer", self.cpu.mem_read(self.panel + 16, 4), bytes(4))
        expect("no background name draw", self.events, [])

    def descriptions(self):
        self.write(SCRATCH, 0)
        self.write(self.addr["gSaveProfile"] + 0x2438, 0)
        self.call("Font_SetLanguage", 0)
        a = b"\x82\xa0"
        tag = b"$R" + a + b"(" + a + b")"
        wide = b"$R" + a * 2 + b"(" + a + b")"
        prefix = a * 11
        # The saved pointer can point to the closing delimiter that was replaced with NUL.
        cases = (
            # input, initial Y, stop after one line, already full, pen X/Y, next, full, split tags
            (b"", 0, 0, 0, 2, 0, 0, 0, 0),
            (tag, 0, 0, 1, 2, 0, 0, 1, 0),
            (prefix + tag + b"\x81\x42", 0, 1, 0, 2, 20, 22, 0, 0),
            (prefix + tag + a, 0, 1, 0, 158, 20, 32, 0, 1),
            (prefix + wide, 0, 1, 0, 2, 20, 22, 0, 0),
            (prefix + wide, 0, 0, 0, 26, 20, 31, 0, 1),
            (a * 13 + wide, 0, 1, 0, 14, 20, 26, 0, 0),
            (tag * 12 + wide, 112, 1, 0, 2, 132, 96, 0, 12),
            (tag * 12 + wide, 113, 0, 0, 2, 133, 96, 1, 12),
            (b"@T1" + tag + wide, 0, 0, 0, 38, 0, 20, 0, 2),
        )
        # Exercise every packed pair, including odd high nibbles next to even low ones.
        packed = bytes(range(256))
        for mode, count in product((0, 1, 2), (-1, 0, 1, 127, 128, 129, 256)):
            self.write(self.addr["gTextState"], mode)
            self.cpu.mem_write(TEXT - 1, b"\xA5" + packed + b"\x5A")
            expect("FW buffer", self.call("Font_AdjustFWColors", TEXT, count), TEXT)
            count = max(0, count)
            prefix = bytes((value >> 1) & 0x77 for value in packed[:count]) if mode else packed[:count]
            expect("packed FW indices", self.cpu.mem_read(TEXT - 1, 258), b"\xA5" + prefix + packed[count:] + b"\x5A")
        for sprites in (0, 1):
            self.layers(sprites)
            dest = (0x06200000 if sprites else BG + 0x18000) + 0x28A0
            for data, top, single, initial, x, y, resume, full, split in cases:
                self.events.clear()
                self.write(self.addr["gTextState"], 0)
                self.call("TextPage_Init", self.page, 19, 19)
                self.write(self.page + 12, 2, top)
                self.cpu.mem_write(self.page + 0x32, struct.pack("<H", initial))
                self.write(self.page + 0x44, TEXT)
                self.cpu.mem_write(TEXT, data + b"\0\0")
                self.call("CardInfo_DrawRubyDescription", single, limit=2000000)
                expect("description pen", struct.unpack("<II", self.cpu.mem_read(self.page + 12, 8)), (x, y))
                expect("resume pointer", self.cpu.mem_read(self.page + 0x44, 4), struct.pack("<I", TEXT + resume))
                expect("page full", self.cpu.mem_read(self.page + 0x32, 2), struct.pack("<H", full))
                expect("description tag", self.cpu.mem_read(self.addr["gTextState"], 4),
                       struct.pack("<I", data.startswith(b"@T1")))
                expected = data.replace(b"(", b"\0", split).replace(b")", b"\0", split)
                expect("deferred tag intact", self.cpu.mem_read(TEXT, len(data) + 1), expected + b"\0")
                expect("drawn readings", sum(e[4] == 8 for e in self.events), split)
                for page, tiles, *_ in self.events:
                    expect("description destination", (page, tiles), (self.page, dest))
            self.description_ink(dest)

    def description_ink(self, dest):
        """Check the main glyph and its reading independently across tag changes."""
        state = self.addr["gTextState"]
        font = fw_font.FONTS["fw_r1212a.bin"]
        offset = font.offset(fw_font.WIDE_CODES[0x82A0])
        glyph = self.files["font/fw_r1212a.bin"][offset:offset + 72]
        reduced = bytes((value >> 1) & 0x77 for value in glyph)
        ruby = b"$R\x82\xa0(\x82\xa0)"
        for tags in ((0,), (1,), (2,), (0, 1), (1, 0)):
            self.events.clear()
            self.write(state, int(tags[0] == 0))
            self.call("TextPage_Init", self.page, 19, 19)
            self.write(self.page + 12, 2, 0)
            self.write(self.page + 0x44, TEXT)
            message = b"".join(f"@T{value}".encode() + ruby for value in tags)
            self.cpu.mem_write(TEXT, message + b"\0\0")
            self.cpu.mem_write(dest, bytes(0x2140))
            self.call("CardInfo_DrawRubyDescription", 0)
            expect("last tag", self.cpu.mem_read(state, 4), struct.pack("<I", tags[-1]))
            expect("last FW glyph", self.cpu.mem_read(self.addr["sFontFWGlyph"], 72),
                   reduced if tags[-1] else glyph)
            expect("reading positions", [(x, y) for _, _, x, y, size, _ in self.events if size == 8],
                   [(4 + 12 * i, 0) for i in range(len(tags))])
            self.readings(self.cpu.mem_read(dest, 19 * 32), width=152, top=0,
                          colors=[1 if value else 15 for value in tags])

    def indicators(self):
        for sprites, visible, tick in product((0, 1), (0, 1), range(81)):
            self.events.clear()
            self.layers(sprites)
            self.write(self.panel + 0x98, tick)
            original = b"\xCC" * 2048
            self.cpu.mem_write(MAP, original)
            self.call("CardInfo_DrawPageIndicator", visible)
            step = tick % 80 // 4
            distance = min(step, 19 - step)
            frame = max(0, distance - 3)
            shown = visible and distance < 9
            expected = bytearray(original)
            if not sprites:
                for i in range(15):
                    start = 2 * ((19 + i // 5) * 32 + 27 + i % 5)
                    tile = 0xD2AE + 15 * frame + i if shown else 0
                    struct.pack_into("<H", expected, start, tile)
            expect("indicator map", self.cpu.mem_read(MAP, 2048) == expected, True)
            obj = (MANAGER, 0x4077, 0x80E1, 0xF026 + 2 * frame, 1)
            expect("indicator sprite", self.events, [obj] if sprites and shown else [])

        for effect, mode in product((0, 0x100, 0x200, 0x300), range(4)):
            self.cpu.mem_write(TEXT, b"\xCC" * 8)
            self.call("CardInfo_InitObj", TEXT, -1, 0x103, 2, mode, 1, effect, 0x80004000, 1, 42, 9, 7)
            flags = 0x5003 | effect | mode << 10 | (0 if mode == 3 else 0x2000)
            x = 0x81FF | (7 << 9 if effect & 0x100 else 0)
            expect("packed attributes", struct.unpack("<4H", self.cpu.mem_read(TEXT, 8)),
                   (flags, x, 0x982A, 0xCCCC))
            self.call("CardInfo_SetObjTile", TEXT, 5)
            expect("replace tile", struct.unpack("<4H", self.cpu.mem_read(TEXT, 8)),
                   (flags, x, 0x9805, 0xCCCC))


def check_panel_text(root, files):
    panel = PanelText(root, files)
    panel.names()
    panel.descriptions()
    panel.indicators()
