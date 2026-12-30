"""Follow the linked panel draw loop from a selected card through page advances."""

import struct
from itertools import pairwise

import card_prop
import card_text
from check_card_fragments import HEAP, MARKERS, SIZE, WESTERN
from check_card_info_text import MANAGER, PanelText
from check_display_cells import ARGS, SCRATCH, expect
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

DRAW = "CardInfo_DrawPanel"
RUBY = "CardInfo_DrawRubyDescription"
PLAIN = "TextPage_DrawOutlined"


def line_pixels(tiles, top, height):
    # At page boundaries a neighboring outline can be absent on the first or last row.
    return b"".join(tiles[offset:offset + 4]
                    for y in range(top + 1, top + height - 1) for x in range(19)
                    for offset in [(y // 8 * 19 + x) * 32 + y % 8 * 4])


class DrawPanel(PanelText):
    def __init__(self, root, files):
        super().__init__(root, files, hooks=[RUBY, "Heap_Alloc", "Heap_Free", "func_02034b80",
                                             "Card_GetDesc", "Card_GetRubyDesc",
                                             "TextPage_IsAtEnd", "TextPage_IsFull"])
        self.buffer = self.addr["sCardInfoDescriptionText"]
        self.saved = self.addr["sCardInfoDescription"] + 0x38
        self.ink = self.addr["gTextState"]
        self.cids = card_prop.cids_by_index(self.files["bin2/card_intid.bin"])
        self.blocks = []
        self.cues = []
        self.lookups = []
        self.lines = []
        self.headers = []
        self.polls = []

    def word(self, address):
        return int.from_bytes(self.cpu.mem_read(address, 4), "little")

    def hook(self, cpu, pc, size, name):
        if name in ("TextPage_IsAtEnd", "TextPage_IsFull"):
            expect("page query", cpu.reg_read(ARGS[0]), self.page)
            self.polls.append((name, self.word(self.page + 0x10)))
            return
        if name in ("Card_GetDesc", "Card_GetRubyDesc"):
            self.lookups.append((name, cpu.reg_read(ARGS[0])))
            return
        if name in (RUBY, PLAIN) and name == self.renderer:
            pointer = self.word(self.page + 0x44)
            if name == RUBY:
                expect("one ruby line", cpu.reg_read(ARGS[0]), 1)
            else:
                expect("plain input", cpu.reg_read(ARGS[1]), pointer)
            self.lines.append((pointer - self.buffer, self.word(self.ink), self.word(self.page + 0x10)))
        if name == RUBY:
            return
        if name not in ("Heap_Alloc", "Heap_Free", "func_02034b80"):
            return super().hook(cpu, pc, size, name)
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        result = 0
        if name == "Heap_Alloc":
            expect("fragment allocation", (0 < a <= SIZE, b, c), (True, 4, 0))
            result = HEAP + len(self.blocks) * SIZE
            self.blocks.append(result)
        elif name == "Heap_Free":
            expect("fragment release", a, self.blocks.pop(0))
        else:
            self.cues.append((a, b, c, d))
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def select(self, table, record, mask, sprites):
        lang = "jegfisk".index("j" if table == "r" else table)
        self.renderer = RUBY if table == "r" else PLAIN
        self.write(SCRATCH, lang)
        self.write(self.addr["gSaveProfile"] + 0x2438, (lang << 8) | ((table == "r") << 14))
        self.write(self.ink, 0)
        self.call("Font_SetLanguage", lang)
        self.call("CardInfo_InitPanel", *((7, 8) if sprites else (2, 3)))
        self.layers(sprites)
        self.write(self.panel + 0x34, 0)
        expect("disabled", self.call(DRAW), 0)
        self.write(self.panel, 1, self.cids[record])
        expect("no selection", self.call(DRAW), 0)
        self.write(self.panel + 0x34, 1)
        self.write(self.panel + 0xA8, 5)  # Only bit 15 of the internal ID can enable info sprites here.
        self.call("CardInfo_BeginPage", 0)
        self.call("CardInfo_SetDescriptionMask", mask & 0xFFFFFFFF)
        self.rows = 14 if sprites else 19
        self.tiles = 0x062028A0 if sprites else 0x0601A8A0
        self.map = 0x062090D8 if sprites else 0x060098D8
        self.top = 2 if sprites else 4
        self.height = 20 if table == "r" else 12
        self.lookup = ("Card_GetRubyDesc" if table == "r" else "Card_GetDesc", self.cids[record])
        index, _, data = card_text.filenames(table)
        start, _, end = struct.unpack_from("<3I", self.files["bin2/" + index], record * 8 + 4)
        text = self.files["bin2/" + data][start:end].split(b"\0", 1)[0]
        if mask < 0:
            return text
        marker, _ = MARKERS.get(lang, WESTERN)
        prefix, *pieces = text.split(marker)
        return prefix + b"".join((b"@T0" if mask >> i & 1 else b"@T1") + marker + piece
                                 for i, piece in enumerate(pieces))

    def prepare(self, text, offset, heading):
        self.events.clear()
        self.lines.clear()
        self.headers.clear()
        expect("cleared tiles", any(self.cpu.mem_read(self.tiles, self.rows * 19 * 32)), False)
        for phase in (2, 3):
            expect("draw setup", self.call(DRAW, limit=2000000), 1)
            expect("setup phase", self.word(self.panel + 0x18), phase)
            self.call("CardInfo_AdvancePage")
            expect("busy page", self.cues, [])
        expect("setup lines", self.lines, [])
        expect("description selection", self.lookups, [] if offset else [self.lookup])
        self.lookups.clear()
        expect("outstanding fragments", self.blocks, [])
        expect("first byte", self.word(self.page + 0x44), self.buffer + offset)
        expect("heading count", len(self.headers), int(bool(heading)))
        expect("initial Y", self.word(self.page + 0x10), self.top + heading)
        expect("single line", self.cpu.mem_read(self.page + 0x34, 2), b"\x01\0")
        if not offset:
            expect("expanded text", self.cpu.mem_read(self.buffer, len(text) + 1) == text + b"\0", True)
        for y in range(self.rows):
            start = 0x145 + y * 19
            expect(f"tile row {y}", struct.unpack("<19H", self.cpu.mem_read(self.map + y * 64, 38)),
                   tuple(range(start, start + 19)))

    def draw(self, table, record, mask, sprites, lengths, heading=0):
        text = self.select(table, record, mask, sprites)
        offset = ink = 0
        result = []
        for number, count in enumerate(lengths):
            self.prepare(text, offset, 0 if number else heading)
            self.polls.clear()
            if not text:
                before = self.cpu.mem_read(self.tiles, self.rows * 19 * 32)
            for tick in range(1 if sprites else count):
                expect("active panel", self.call(DRAW, limit=5000000), 1)
                expect("lines drawn", len(self.lines), count if sprites else tick + 1)
                expect("draw phase", self.word(self.panel + 0x18), 0 if sprites or tick + 1 == count else 3)
            expect("resumed line", self.lines[0], (offset, ink, self.top if number else self.top + heading))
            tiles = self.cpu.mem_read(self.tiles, self.rows * 19 * 32)
            final = number + 1 == len(lengths)
            end_y = self.word(self.page + 0x10)
            stops = [y for _, _, y in self.lines[1:]] + [end_y]
            queries = []
            for i, stop in enumerate(stops):
                queries.append(("TextPage_IsAtEnd", stop))
                at_end = final and i == count - 1
                if table != "r" and not at_end and stop <= (100 if sprites else 140):
                    queries.append(("TextPage_IsFull", stop))
            expect("end before page limit", self.polls, queries)
            if not text:
                expect("empty description preserves heading", tiles == before, True)
                expect("empty description leaves pen Y", end_y, self.top + heading)
            for i, (start, color, y) in enumerate(self.lines):
                if i:
                    step = y - self.lines[i - 1][2]
                    expect("line advance", step in ((12, 13) if table == "k" else (self.height,)), True)
                pixels = line_pixels(tiles, y, self.height)
                expect(f"line {len(result)} has ink", any(pixels), bool(text))
                result.append((start, color, pixels))
            for event in self.events:
                if len(event) == 6:
                    expect("text destination", event[:2], (self.page, self.tiles))
            offset = self.word(self.page + 0x44) - self.buffer
            expect("end of description", offset == len(text), final)
            prompt = int(len(lengths) > 1)
            expect("page flags", struct.unpack("<3I", self.cpu.mem_read(self.panel + 0x1C, 12)),
                   (prompt, number, int(final)))
            ink = self.word(self.saved if sprites else self.ink)
            expect("inactive ink", self.word(self.ink if sprites else self.saved), 0)
            if sprites and final:
                expect("finished sprite ink", ink, 0)
            self.call("CardInfo_AdvancePage")
            expect("page cue", self.cues, [(99, 0xFFFFFFFF, 0, 1)] if prompt else [])
            self.cues.clear()
            expect("advance phase", self.word(self.panel + 0x18), prompt)
            expect("next page", self.word(self.panel + 0x20), 0 if final else number + 1)
            if final and prompt:
                self.prepare(text, 0, heading)  # The NUL at the saved position forces a fresh lookup.
        expect("unexpected lookup", self.lookups, [])
        return result


class MonsterPanel(DrawPanel):
    """Supply cached labels and track the heading separately from the paged description."""

    def __init__(self, root, files):
        super().__init__(root, files)
        self.props = self.files["bin2/card_prop.bin"]
        self.cpu.mem_write(0x02310000, self.props)
        self.write(SCRATCH + 0x38, 0x02310000)

    def hook(self, cpu, pc, size, name):
        if name == self.renderer and self.word(self.panel + 0x18) == 2:
            if name == RUBY:
                expect("multiline heading", cpu.reg_read(ARGS[0]), 0)
                pointer = self.word(self.page + 0x44)
            else:
                pointer = cpu.reg_read(ARGS[1])
            self.headers.append((self.word(self.addr["gSaveProfile"] + 0x2438),
                                 bytes(cpu.mem_read(pointer, 128)).split(b"\0", 1)[0]))
            # Let the renderer execute. The heading is separate from the body lines.
            return
        return super().hook(cpu, pc, size, name)

    def labels(self, table):
        index = self.files[f"bin2/dlg_indx_{table}.bin"][500 * 4:580 * 4]
        offsets = struct.unpack("<80I", index)
        data = self.files[f"bin2/dlg_text_{table}.bin"]
        if table != "r":
            self.cpu.mem_write(0x0230C000, index)
            self.cpu.mem_write(0x0230D000, data[offsets[0]:offsets[-1]])
            self.write(SCRATCH + 0x14, 0x0230C000, 0x0230D000)
        return [data[a:b].split(b"\0", 1)[0] for a, b in pairwise(offsets)]

    def check(self, stat_y=138):
        ids = self.files["bin2/card_intid.bin"]
        records = {}
        for record, (props,) in enumerate(card_prop.PROPERTIES.record.iter_unpack(self.props)):
            if not record:
                continue
            entry, = struct.unpack_from("<H", ids, (self.cids[record] - card_prop.CID_FIRST) * 2)
            if entry & 0x8000:
                kind, race = (props >> 33) & 31, (props >> 49) & 31
                records.setdefault((kind, bool(race)), (record, race))
        expect("monster types", {kind for kind, _ in records}, set(range(11)) | set(range(15, 20)))
        expect("unknown race", [kind for kind, present in records if not present], [10])
        count = 0
        for table in ("e", "r"):
            labels = self.labels(table)
            for (kind, _), (record, race) in records.items():
                # Both tuners use label 11. Synchro types follow it in order.
                suffix = kind if kind < 11 else max(11, kind - 5)
                name = labels[race] if race else b"?"
                expected = labels[25] + name + (labels[50 + suffix] if suffix else b"") + labels[26] + b"\n"
                for sprites in (0, 1):
                    self.select(table, record, -1, sprites)
                    self.events.clear()
                    self.headers.clear()
                    settings = self.word(self.addr["gSaveProfile"] + 0x2438)
                    for phase in (2, 3):
                        self.events.clear()
                        expect("heading draw", self.call(DRAW, limit=2000000), 1)
                        expect("heading phase", self.word(self.panel + 0x18), phase)
                        objects = [event for event in self.events if len(event) == 5]
                        pair = [(MANAGER, stat_y, 0x4000, 0xE004, 1), (MANAGER, stat_y, 0x4030, 0xE005, 1)]
                        expect("info sprites", objects, pair if sprites else [])
                    expect(f"{table} heading for record {record}", self.headers, [(settings, expected)])
                    expect("restored language", self.word(self.addr["gSaveProfile"] + 0x2438), settings)
                    expect("body after heading", self.lookups, [self.lookup])
                    self.lookups.clear()
                    expect("description pointer", self.word(self.page + 0x44), self.buffer)
                    expect("heading pixels", any(self.cpu.mem_read(self.tiles, 19 * 32 * 3)), True)
                    count += 1
        return count


def check_draw(root, files):
    panel = DrawPanel(root, files)
    # Table, internal record, mask, expected lines per BG page and per sprite page.
    cases = (
        ("r", 1207, -1, (6,), (5, 1)),
        ("r", 1207, 1, (6,), (5, 1)),
        ("r", 3598, 21, (7, 7, 7, 7), (5, 5, 5, 5, 5, 3)),
        ("j", 3598, 21, (12, 12, 4), (9, 9, 9, 1)),
        ("e", 2294, 10, (12, 12, 2), (9, 9, 8)),
        ("k", 1207, 1, (6,), (6,)),
        ("g", 1207, 1, (8,), (8,)),
        ("f", 1207, 1, (8,), (8,)),
        ("i", 1207, 1, (7,), (7,)),
        ("s", 1207, 1, (7,), (7,)),
    )
    monster = MonsterPanel(root, files)
    headings = monster.check()
    # The first page also consumes the heading height in pixels. The two
    # empty descriptions still enter the renderer once before detecting NUL.
    monsters = (
        ("r", 4065, 5, 40, (5, 7, 7, 7, 2), (3, 5, 5, 5, 5, 5)),
        ("r", 2389, -1, 20, (6, 7, 7, 7, 5), (4, 5, 5, 5, 5, 5, 3)),
        ("j", 4065, 5, 24, (10, 12, 4), (7, 9, 9, 1)),
        ("e", 4065, 5, 12, (11, 12, 3), (8, 9, 9)),
        ("e", 184, -1, 12, (5,), (5,)),
        ("k", 3775, 5, 13, (10, 11, 2), (7, 8, 8)),
        ("g", 1184, 0, 12, (11, 12, 12, 3), (8, 9, 9, 9, 3)),
        ("f", 4065, 5, 12, (11, 12, 8), (8, 9, 9, 5)),
        ("i", 4065, 5, 12, (11, 12, 7), (8, 9, 9, 4)),
        ("s", 4065, 5, 12, (11, 12, 10), (8, 9, 9, 7)),
        ("i", 3906, -1, 12, (1,), (1,)),
        ("k", 239, -1, 13, (1,), (1,)),
    )
    lines = pages = 0
    plain = ((t, r, mask, 0, bg, obj) for t, r, mask, bg, obj in cases)
    for table, record, mask, heading, bg, obj in (*plain, *monsters):
        if heading:
            monster.labels(table)
        current = monster if heading else panel
        left = current.draw(table, record, mask, 0, bg, heading)
        right = current.draw(table, record, mask, 1, obj, heading)
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            label = f"{table} record {record} mask {mask} line {i}"
            expect(label + " offset and ink", a[:2], b[:2])
            expect(label + " interior pixels", a[2] == b[2], True)
        lines += len(left)
        pages += len(bg) + len(obj)
    return pages, lines, headings
