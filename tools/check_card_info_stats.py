"""Replay both statistics panels, their timers and description marker lookups."""

import struct
from itertools import pairwise, product
from typing import NamedTuple

import card_prop
import fw_font
import pac
from check_card_info_icons import ATTRIBUTES, ICONS, MAIN, SUB, PanelIcons
from check_display_cells import ARGS, SCRATCH, STACK, expect
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

DB = SCRATCH + 0x8000
IDS = DB + 0x100
PROPS = DB + 0x4000
INDEX = DB + 0xD000
TEXT = INDEX + 0x200
# Bit numbers in the order of the numbered eff16 files, starting at eff16_02.
ORDER = (2, 5, 6, 37, 15, 0, 1, 10, 11, 12, 13, 14, 7, 16, 17, 18, 19, 20, 9,
         8, 4, 3, 32, 30, 29, 36, 35, 38, 34, 39, 40, 41, 42, 43, 44)


class TextRun(NamedTuple):
    text: bytes
    base: int
    x: int
    y: int
    size: int
    columns: int
    rows: int
    advances: tuple[int, int]
    single_byte: int

    def draw(self, tiles, fonts):
        # The renderer skips leading spaces. Interior spaces still advance the pen.
        text, base, x, y, size, columns, rows, (step, _), _ = self
        font = fonts[f"font/fw_r{size}{size}l.bin"]
        widths = fw_font.unpack(font[:128])
        pixels = []
        for code in text.lstrip(b" "):
            start = 128 + code * size * size // 2
            glyph = fw_font.unpack(font[start:start + size * size // 2])
            pixels.extend((x + i % size, y + i // size, value) for i, value in enumerate(glyph) if value)
            x += step or widths[code]

        def put(px, py, value):
            if not (0 <= px < 8 * columns and 0 <= py < 8 * rows):
                raise SystemExit(f"glyph outside page at {px},{py} for {text!r}")
            address = base + (py // 8 * columns + px // 8) * 32 + py % 8 * 4 + px % 8 // 2
            shift = px % 2 * 4
            tiles[address] = (tiles[address] & ~(15 << shift)) | (value << shift)

        # The ITCM outline pass expands only nibbles of at least four.
        for px, py, value in pixels:
            if value >= 4:
                for dx, dy in product((-1, 0, 1), repeat=2):
                    put(px + dx, py + dy, 1)
        for pixel in pixels:
            put(*pixel)


class Stats(PanelIcons):
    def __init__(self, root, files, *, def_first=False):
        super().__init__(root, files, folders=("duel2d", "trunk"), hooks=(
            "TextPage_DrawOutlined", "File_ReadPart", "CardInfo_DrawName", "CardInfo_DrawStats",
        ))
        data = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
        self.def_first = def_first
        self.ids = data["card_intid.bin"]
        self.cids = card_prop.cids_by_index(self.ids)
        self.props = data["card_prop.bin"]
        self.genres = data["card_genre.bin"]
        self.call("Card_InitFiles", DB)
        self.cpu.mem_write(IDS, self.ids)
        self.cpu.mem_write(PROPS, self.props)
        self.write(DB + 0x38, PROPS, IDS)
        # Mirror Card_LoadDialogTexts with the English labels and their 80 offsets.
        offsets = struct.unpack_from("<80I", data["dlg_indx_e.bin"], 500 * 4)
        blob = data["dlg_text_e.bin"]
        self.labels = [blob[a:b].split(b"\0")[0] for a, b in pairwise(offsets)]
        self.cpu.mem_write(INDEX, struct.pack("<80I", *offsets))
        self.cpu.mem_write(TEXT, blob[offsets[0]:offsets[-1]])
        self.write(DB + 0x14, INDEX, TEXT)
        self.cpu.mem_map(0x01FF8000, 0x8000)
        self.cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
        self.fonts = {f"font/{name}": data for name, data in pac.parse_pac(files["Data_arc_pac/font.pac"])}
        self.mode = self.addr["gTextSingleByte"]
        expect("font mode address", self.mode, self.addr["gTextState"] + 8)

    def hook(self, cpu, pc, size, name):
        if name == "CardInfo_DrawName":
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
            return
        if name == "CardInfo_DrawStats":
            expect("statistics CID", cpu.reg_read(ARGS[0]), self.cids[self.record])
            return
        if name not in ("TextPage_DrawOutlined", "File_ReadPart"):
            return super().hook(cpu, pc, size, name)
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        if name == "File_ReadPart":
            path = bytes(cpu.mem_read(a, 32)).split(b"\0")[0].lower()
            if path.startswith(b"font/"):
                data = self.fonts[path.decode("ascii")][c:c + d]
                expect("font record size", len(data), d)
                cpu.mem_write(b, data)
                cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
                return
            expect("genre record", (path, c, d), (b"bin2/card_genre.bin", self.record * 8, 8))
            cpu.mem_write(b, self.row)
            self.events.append("genres")
        else:
            expect("stat page", a, self.addr["gTextPage"])
            width, _, rows = struct.unpack("<3I", cpu.mem_read(a, 12))
            advances = struct.unpack("<II", cpu.mem_read(a + 0x18, 8))
            y, height = struct.unpack("<II", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 8))
            text = bytes(cpu.mem_read(b, 64)).split(b"\0")[0]
            self.events.append(TextRun(text, c - self.bg, d, y, height, width, rows, advances, self.single_byte()))
            if self.paint:
                return
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def single_byte(self):
        return struct.unpack("<I", self.cpu.mem_read(self.mode, 4))[0]

    def update(self, mode, incoming, single):
        # Stop just after the selected BL. Picture and queue work is checked by PanelUpdates.
        self.write(self.panel, 1, 0xFFFFFFFF)
        self.write(self.panel + 0x38, mode, 0)
        self.write(self.addr["gSaveProfile"] + 0x2438, single << 8)
        entry = self.addr["CardInfo_UpdateCard"]
        end = entry + (0xD2, 0x106, 0x13A)[mode]
        self.events.clear()
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(ARGS[0], incoming)
        self.cpu.emu_start(entry | 1, end, count=200000)
        expect("return to card update", self.cpu.reg_read(UC_ARM_REG_PC), end)
        expect("card update stack", self.cpu.reg_read(UC_ARM_REG_SP), STACK - 0xC8)
        expect("statistics from update", self.events, self.expected)
        expect("all images consumed", len(self.pending), 0)
        self.expected.clear()

    def case(self, record, *, sprites=0, zone=4, mask=None, single=0, mode=None):
        self.paint = not sprites and mask is None and mode is None
        self.layers(sprites)
        self.write(self.panel + 0x28, 0xFFFFFFFF, 0xFFFFFFFF)
        self.write(self.panel + 0xA8, zone)
        self.cpu.mem_write(self.sprites + 0x40, bytes(36))
        self.call("Font_SetLanguage", single)
        self.record = record
        cid = self.cids[record]
        internal = struct.unpack_from("<H", self.ids, (cid - 0xD48) * 2)[0] if cid else 0
        expect("record", internal & 0x3FFF, record)
        monster = internal >> 15
        prop = struct.unpack_from("<Q", self.props, record * 8)[0]
        attr, level, icon, race = (prop >> 38) & 15, (prop >> 42) & 15, (prop >> 46) & 7, (prop >> 49) & 31
        address = SUB + 0x9000 if sprites else MAIN + 0x9800
        screen = bytearray(b"X" * 2048)
        self.cpu.mem_write(address, bytes(screen))
        self.cpu.mem_write(self.bg + 0x1820, b"X" * 0xA00)
        self.cpu.mem_write(self.bg + 0x26A0, b"X" * 0x200)

        def rect(x, y, tile, width=2, height=2):
            for row in range(height):
                for col in range(width):
                    value = tile + width * row + col if tile else 0
                    struct.pack_into("<H", screen, 2 * (32 * (y + row) + x + col), value)

        slots = [0] * 9
        if sprites:
            rect(9, 3, 0x1111)
            rect(29, 17, 0x2115)
            slots[0] = int(monster or zone < 5)
            slots[4] = slots[7] = slots[8] = 1
            slots[5] = int(bool(race if slots[0] else icon))
            key = race if slots[0] else icon + 23
        else:
            rect(0, 22, 0x1111)
            if attr:
                self.request("attr16_" + ATTRIBUTES[attr - 1], self.bg + 0x2220, self.palette + 32)
            label = self.labels[30 + attr] if attr else b""
            self.expected.append(TextRun(label, 0x1FA0, 2, 2, 12, 10, 2, (0, 0), single))
            rect(2, 22, 0xFD, 10)
            key = 0xFFFFFFFF
            if monster:
                atk_x, def_x = (71, 1) if self.def_first else (1, 71)
                for prefix, shift, x in ((b"ATK/", 14, atk_x), (b"DEF/", 23, def_x)):
                    value = (prop >> shift) & 511
                    text = prefix + (b"   ?" if value == 511 else b"%4d" % (10 * value))
                    self.expected.append(TextRun(text, 0x1820, x, 2, 12, 17, 2, (8, 0), 1))
                rect(14, 22, 0xC1, 17)
            else:
                key = icon + 23
                rect(14, 22, 0x2115)
                if icon:
                    self.request("icon16_" + ICONS[icon - 1], self.bg + 0x22A0, self.palette + 64)
                label = self.labels[70 + icon] if icon else b""
                self.expected.append(TextRun(label, 0x1820, 2, 2, 12, 15, 2, (0, 0), single))
                rect(16, 22, 0xC1, 15)

            self.expected.append("genres")
            self.row = self.genres[8 * record:8 * record + 8] if mask is None else struct.pack("<Q", mask)
            bits = int.from_bytes(self.row, "little")
            chosen = [i + 2 for i, bit in enumerate(ORDER) if bits & (1 << bit)][:6]
            for slot in range(6):
                if slot < len(chosen):
                    self.request(f"eff16_{chosen[slot]:02d}", self.bg + 0x2320 + 128 * slot,
                                 self.palette + 96 + 32 * slot)
                rect(2 * slot, 20, 0x3119 + 0x1004 * slot if slot < len(chosen) else 0)
            if monster:
                self.request("info_icon", self.bg + 0x27C0, self.palette + 384, folder="trunk", shape=(1, 7))
                self.expected.append(TextRun(b"%4d" % level, 0x26A0, 1, 7, 10, 3, 3, (0, 0), 1))
                if level < 10:
                    for x, y in ((8, 6), (9, 5), (9, 7)):
                        rect(x, y, 0x13E, 1, 1)
                column = 9 if level < 10 else 8
                rect(column, 6, 0xC140, 1, 1)
                rect(column + 1, 5, 0x135, 3, 3)

        tiles = bytearray(0x27C0)
        if self.paint:
            for event in self.expected:
                if isinstance(event, TextRun):
                    event.draw(tiles, self.fonts)
        if mode is None:
            self.run("CardInfo_DrawStats", cid, limit=4000000)
        else:
            self.update(mode, self.cids[158], single)
        expect(f"tilemap {cid:#x}", self.cpu.mem_read(address, 2048) == screen, True)
        expect("icon keys", self.cpu.mem_read(self.panel + 0x28, 8), struct.pack("<II", attr, key))
        expect("sprite slots", self.cpu.mem_read(self.sprites + 0x40, 36), struct.pack("<9I", *slots))
        expect("restore font mode", self.single_byte(), single)
        expected = bytes(0x780) + b"X" * 0x280 if sprites else tiles[0x1820:0x2220]
        expect(f"stat tiles {cid:#x}", self.cpu.mem_read(self.bg + 0x1820, 0xA00) == expected, True)
        if sprites:
            expect("untouched level", self.cpu.mem_read(self.bg + 0x26A0, 512), b"X" * 512)
        else:
            star = self.transfers[0][1] if monster else bytes(224)
            if level < 10:
                star = bytes(32) + star[32:]
            expect(f"level tiles {cid:#x}", self.cpu.mem_read(self.bg + 0x26A0, 512), tiles[0x26A0:] + star)


def check_stat_calls(m):
    for mode, sprites in product(range(3), range(2)):
        record = 0 if mode == 1 and not sprites else 158
        m.case(record, sprites=sprites, single=sprites, mode=mode)


def check_stat_order(root, files, def_first):
    """Cover both renderers, including the three cards seen in Helio's selection."""
    m = Stats(root, files, def_first=def_first)
    check_stat_calls(m)
    # Blank, spell, two monsters and each combination of unknown values.
    for record in (0, 3421, 3345, 3344, 172, 1752, 1769):
        m.case(record, single=1)


def check_panel_stats(root, files, all_cards):
    m = Stats(root, files)
    for enabled, present, timer in product((0, 1), (0, 1), (0, 110, 111, 112)):
        before = bytearray(b"X" * 0xB4)
        for offset, value in ((0, enabled), (8, 16), (16, timer), (0x34, present), (0x98, 17)):
            struct.pack_into("<I", before, offset, value)
        m.cpu.mem_write(m.panel, bytes(before))
        expect("timer result", m.call("CardInfo_UpdateTimers"), enabled)
        if enabled:
            struct.pack_into("<I", before, 0x98, 18)
            if present:
                struct.pack_into("<I", before, 16, timer + 1 if timer < 111 else 0)
        expect("timer fields", m.cpu.mem_read(m.panel, len(before)), before)

    for offset in range(4):
        for key, text in ((b"\x81\x9c", b"xx\x81\x9c\x81\x9c"), (b"\x81\x9c", b"xy\x81"),
                          (b"\x9d", b"a\x9d"), (b"\xa1\xdc", b"\xa1\xdc"), (b"a", b""),
                          (b"xyz", b"yxy"), (b"z", b"x\0z")):
            ptr = TEXT + 0x2000 + offset
            m.cpu.mem_write(ptr, text + bytes(8))
            m.cpu.mem_write(ptr + 64, key + bytes(8))
            end = text.split(b"\0")[0]
            expect("byte count", m.call("STD_GetStringLength", ptr), len(end))
            pos = end.find(key[:2])
            expect("marker", m.call("CardInfo_FindDescriptionMarker", ptr + 64, ptr), ptr + pos if pos >= 0 else 0)

    check_stat_calls(m)
    for zone, record in product((4, 5), (0, 1, 158, 619)):
        m.case(record, sprites=1, zone=zone)
    for mask in (0, (1 << 64) - 1, *(1 << bit for bit in range(64))):
        m.case(1, mask=mask)
    # Include the blank panel, levels 9 and 10 and all four known/unknown stat combinations.
    records = range(len(m.cids)) if all_cards else (0, 1, 158, 165, 172, 361, 619, 1752, 1769)
    for record in records:
        m.case(record, single=1)
    return len(records)
