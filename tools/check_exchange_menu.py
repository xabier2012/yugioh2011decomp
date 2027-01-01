"""Drive the overlay 8 exchange prompt from the selection screen through the fade."""

import json
import struct
import zlib
from dataclasses import dataclass

import fw_font
import game_text
import lcfont
import pac
from card_prop import RECORD_COUNT
from check_display_cells import ARGS, expect
from check_fw_font import FontCache
from check_story_rewards import CARDS
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

FILES = 0x02300000
WORK = 0x02340000
FADE = 0x02350000
VARIABLE = 48
OFFSET = 0x84  # Halfword in gStorySave.
TILES = 0x06210040
SOUND = "func_02034b80"
# Leave the prompt script, text, tile map and input live. Skip card/list refresh
# and the two frame graphics loads, which depend on the rest of the screen.
SKIP = (
    "func_ov008_0215b0e8", "func_ov008_0215f8e8", "func_ov008_0216bf54", "func_ov008_0216bed0",
    "CardList_UpdateFilterState", "func_ov008_0215abf4", "func_ov008_0215b4b4", "func_ov008_0215c120",
    "func_ov008_021703c0", "func_ov008_02170444", SOUND,
)
# Stock GAME 1212. Final pen, largest line end and CRC32 of all FW tiles.
LABELS = {
    "j": (116, 34, 128, 0x181A72C1),
    "e": (163, 10, 163, 0xB63AC6EC),
    "g": (164, 10, 164, 0x3F28D27B),
    "f": (86, 22, 195, 0x49C610E7),
    "i": (186, 10, 186, 0xDB8E50B5),
    "s": (77, 22, 187, 0x9911B2E1),
    "k": (80, 23, 143, 0x1293C6FE),
}


COLLECTION = 0x906
FLAGS = RECORD_COUNT // 2
COLLECTION_SIZE = FLAGS + RECORD_COUNT


@dataclass(frozen=True)
class Trade:
    variable: bytes
    before: bytes
    paid: bytes


def bind_cards(m, root, cards):
    cpu, addr = m.cpu, m.addr
    cpu.mem_write(addr["func_ov008_0214c840"], (root / "build/arm9_ov008.bin").read_bytes())
    m.call("Card_InitFiles", FILES)
    for field, base, name in ((0x38, FILES + 0x1000, "card_prop.bin"), (0x3C, FILES + 0x20000, "card_intid.bin")):
        cpu.mem_write(FILES + field, struct.pack("<I", base))
        cpu.mem_write(base, cards[name])
    expect("candidate count", cpu.mem_read(addr["gCardCount"], 4), struct.pack("<I", 4306))
    excluded = [3400, 3500, *(cid for cid in range(3900, 3976) if cid not in (3928, 3930, 3932, 3968))]
    expect("excluded CIDs", cpu.mem_read(addr["gTradeExcludedCids"], 74 * 4), struct.pack("<74I", *excluded))
    m.call("func_ov008_0214c840", 0, thumb=False)
    expect("exchange list IDs", struct.unpack("<6I", cpu.mem_read(addr["data_ov008_0217c9a0"], 24)),
           (0, 0, 4, 3, 2, 1))
    return addr["data_ov008_021fe2c4"]


def advance(seed):
    return (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF


class ExchangeMenu(FontCache):
    preselected = True
    layers = 0
    skip = SKIP

    def __init__(self, root, cards, fonts, lang, old, seed, *, empty=False, early=False):
        super().__init__(root, *fonts)
        cpu, addr = self.cpu, self.addr
        table = bind_cards(self, root, cards)
        cpu.mem_map(0x01FF8000, 0x8000)
        cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
        for base in (0x04001000, 0x05000000, 0x07000000, 0x02FFF000):
            cpu.mem_map(base, 0x1000)
        for base in (0x06000000, 0x06200000, 0x06600000):
            cpu.mem_map(base, 0x20000)
        self.lang = lang
        self.prompt = addr["data_ov008_02221db0"]
        self.variable = addr["gStorySave"] + OFFSET
        self.old = old
        self.empty = empty
        self.seed = seed
        self.cues = []
        self.calls = []
        self.passes = []
        self.store(addr["gSaveProfile"] + 0x2438, LANGUAGES.index(lang) << 8)
        for key, base, field in (("indx", 0x02280000, 0x1C), ("text", 0x02290000, 0x20)):
            cpu.mem_write(base, cards[f"game_{key}_{lang}.bin"])
            self.store(FILES + field, base)
        self.store(addr["gOverlayState"] + 0x2C, self.call("NNS_FndCreateExpHeapEx", 0x02360000, 0x30000, 0))
        self.call("Script_Init")
        self.call("Script_SetOption", 1, 1)  # Skip 3D pools.
        self.store(addr["gGxDmaChannel"], -1)
        self.store(addr["data_ov008_0221bc0c"], FADE)
        self.store(FADE, 7)
        self.work = addr["data_ov008_0221bc1c"]
        if self.preselected:
            self.store(self.work + 0x104, 1, 11 if early else 12, 7, 9)
            self.store(self.work + 0x11C, 1)
            self.store(self.work + 0x6F0, seed)
            cpu.mem_write(table + 0x12954, struct.pack("<H", int(not empty)))
            cpu.mem_write(table + 0x1B860, struct.pack("<H", old))
        # Both selected cards have even indices. Use nonzero neighbors and an
        # unrelated flag bit to detect writes outside the card being changed.
        self.collection = addr["gSaveProfile"] + COLLECTION
        initial = bytearray(COLLECTION_SIZE)
        for cid, (index, _, _) in CARDS.items():
            expect("even card index", index % 2, 0)
            count = 1 if cid == old else (8 if lang == "e" else 0)
            initial[index // 2] = 0x50 | count
            initial[FLAGS + index] = 0x21 if count else 0x20
        self.before = bytes(initial)
        cpu.mem_write(self.collection, self.before)
        cpu.mem_write(self.variable - 2, struct.pack("<3H", 7, 123, 8))
        # The field reuses these addresses even after menu functions acquire descriptive names.
        start = addr["func_ov008_0214c840"]
        end = start + (root / "build/arm9_ov008.bin").stat().st_size
        self.menu_hooks = []
        for name in (*self.skip, "TextPage_Render", "GameText_Get", "Script_Start", "Script_Stop",
                     "Card_GetCid", "Card_RemoveCopies", "Save_SetVariable"):
            pc = addr[name]
            handle = cpu.hook_add(UC_HOOK_CODE, self.observe, name, begin=pc, end=pc)
            if start <= pc < end:
                self.menu_hooks.append(handle)

    def store(self, address, *values):
        self.cpu.mem_write(address, struct.pack(f"<{len(values)}I", *(v & 0xFFFFFFFF for v in values)))

    def word(self, address):
        return int.from_bytes(self.cpu.mem_read(address, 4), "little")

    def observe(self, cpu, pc, size, name):
        if name in self.skip:
            if name == SOUND:
                self.cues.append(cpu.reg_read(ARGS[0]))
            cpu.reg_write(ARGS[0], 1)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        elif name == "TextPage_Render":
            self.passes.append((cpu.reg_read(ARGS[0]), cpu.reg_read(ARGS[2])))
        else:
            count = 2 if name in ("Card_RemoveCopies", "Save_SetVariable") else 1
            self.calls.append((name, *(cpu.reg_read(reg) for reg in ARGS[:count])))

    def tick(self, key=0, repeat=0, touch=None, *, draw=None, done=False):
        self.store(self.addr["gDuelSetup"] + 0x54, key | repeat << 16)
        finger = self.addr["gTouch"]
        if touch:
            x, y, down = touch
            self.store(finger, x, y)
            self.store(finger + 0x28, int(down), int(down), int(not down))
        else:
            self.store(finger + 0x28, 0, 0, 0)
        expect("selection frame", self.call("func_ov008_02158908", self.work, thumb=False, limit=3000000),
               int(done))
        self.seed = advance(self.seed)
        if draw is not None:
            for index in (draw if isinstance(draw, tuple) else (draw,)):
                self.seed = advance(self.seed)
                expect("raw draw index", ((self.seed >> 16) & 0x7FFF) % RECORD_COUNT, index)
        expect("generator state", self.word(self.work + 0x6F0), self.seed)

    def open(self, *, expected_label=None):
        if self.word(self.work + 0x108) == 11:
            self.tick(2)
            expect("before input", (self.word(self.work + 0x160), self.word(self.work + 0x178), self.cues), (0, 0, []))
        self.tick(2)
        expect("request enabled", self.word(self.work + 0x160), 1)
        expect("deferred prompt", [self.word(self.work + off) for off in (0x178, 0x17C, 0x180)], [6, 43, 0])
        expect("no instant prompt", (self.word(self.prompt), self.calls, self.cues), (0, [], [0x51]))
        self.tick()
        p = self.prompt
        self.script = self.word(p)
        expect("live prompt script", self.word(self.script + 4), self.addr["data_ov008_0217a5f0"])
        expect("script entries", self.word(self.script + 0x14), 3)
        expect("request consumed", self.cpu.mem_read(self.work + 0x178, 12), bytes(12))
        expect("dialogue and script", self.calls, [
            ("GameText_Get", 1212), ("Script_Start", self.addr["data_ov008_0217a5f0"]),
        ])
        self.calls.clear()
        expect("prompt layers", self.word(0x04001000), self.layers | 0x600)
        width = 21 if self.lang == "j" else 24
        expect("prompt columns", [self.word(p + i) for i in (0x70, 0x7C, 0x80, 0x84, 0x8C)],
               [43, width + 1, 11, 2, 0])
        expect("four outlined passes", self.passes, [(p + 4, TILES)] * 4)
        expect("page dimensions", (self.word(p + 4), self.word(p + 12)), (width, 6))
        tilemap = bytearray(2048)
        for i in range(width * 6):
            row, col = divmod(i, width)
            struct.pack_into("<H", tilemap, 2 * (32 * row + col), 0xE002 + i)
        expect("label map", self.cpu.mem_read(0x06202000, len(tilemap)), tilemap)
        tiles = self.cpu.mem_read(TILES, width * 6 * 32)
        pen = (self.word(p + 16), self.word(p + 20), self.word(p + 40))
        expect(self.lang + " label", (*pen, zlib.crc32(tiles)), expected_label or LABELS[self.lang])

    def close(self, choice, cues, new=None, *, indices=None):
        p = self.prompt
        expect("choice", self.word(p + 0x6C), choice & 0xFFFFFFFF)
        expect("stopped script", (self.word(self.script + 4), self.word(self.script + 0x14)), (0, 0))
        expect("closed prompt", (self.word(p), self.word(0x04001000)), (0, self.layers))
        expect("sounds", self.cues, [0x51, *cues])
        calls = [("Script_Stop", self.script)]
        if choice == 0:
            if not self.empty:
                if indices is None:
                    indices = (CARDS[new][0],)
                calls.extend(("Card_GetCid", index) for index in (CARDS[self.old][0], *indices))
                calls.append(("Card_RemoveCopies", self.old, 1))
            calls.append(("Save_SetVariable", VARIABLE, new))
        expect("calls through exchange", self.calls, calls)
        expect("copies retained", self.call("Card_GetOwnedCount", self.old), int(choice != 0 or self.empty))
        expect("save field", self.cpu.mem_read(self.variable - 2, 6),
               struct.pack("<3H", 7, new if choice == 0 else 123, 8))
        expected = bytearray(self.before)
        if choice == 0 and not self.empty:
            expected[CARDS[self.old][0] // 2] -= 1
        expect("paid collection", self.cpu.mem_read(self.collection, COLLECTION_SIZE) == expected, True)
        expect("fade requested", self.word(self.work + 0x154), int(choice == 0))
        expect("exit route", self.word(self.work + 0x110), 0 if choice == 0 else 9)
        if choice != 0:
            return

        # Type 7 holds for four updates, then darkens both screens over eight.
        for frame in range(1, 13):
            self.call("func_ov008_02157e50", FADE, thumb=False)
            self.tick()
            brightness = 0 if frame <= 4 else 0x8000 | (frame - 4) * 2
            expect("both screens", (self.word(0x0400006C), self.word(0x0400106C)), (brightness,) * 2)
            expect("selection stage", self.word(self.work + 0x104), 1 if frame < 12 else 2)
            expect("script flag", self.call("ScriptState_GetVar", 0), int(frame == 12))
        self.tick(done=True)
        expect("single trade", self.calls, calls)
        paid = bytes(self.cpu.mem_read(self.collection, COLLECTION_SIZE))
        expect("collection after fade", paid == expected, True)
        return Trade(bytes(self.cpu.mem_read(self.variable, 2)), self.before, paid)


def edited_prompt(root, cards, fonts):
    """Move GAME 1212 in the Spanish table, replace it, then restore both files."""
    original = cards["game_indx_s.bin"], cards["game_text_s.bin"]
    rows = game_text.export_lines("s", *original)
    edited = rows.copy()
    edited[1211] = json.dumps({"id": 1211, "text": "[TEST]  " + json.loads(rows[1211])["text"]})
    edited[1212] = json.dumps({"id": 1212, "text": "\u00bfConfirmar el canje?"})
    pair = game_text.build_files("game", "s", *original, edited)
    starts = [struct.unpack_from("<2I", index, 1212 * 4) for index, _ in (original, pair)]
    expect("relocated prompt and next row", starts, [(14060, 14100), (14068, 14092)])
    changed = cards.copy()
    changed["game_indx_s.bin"], changed["game_text_s.bin"] = pair
    menu = ExchangeMenu(root, changed, fonts, "s", 0x2044, 940)
    menu.open(expected_label=(139, 10, 139, 0x2F2EC915))
    menu.tick(1, draw=3420)
    menu.close(0, [0x4A], 0x2098)
    expect("restored Spanish GAME files", game_text.build_files("game", "s", *pair, rows) == original, True)


def verify_menu(root, files, cards):
    fonts = tuple(dict(pac.parse_pac(files[path])) for path in (fw_font.ARCHIVE, lcfont.ARCHIVE))
    outputs = {}
    for lang in LANGUAGES:
        old, seed = (0x2098, 1464) if lang == "e" else (0x2044, 940)
        menu = ExchangeMenu(root, cards, fonts, lang, old, seed, empty=lang == "g", early=lang == "f")
        menu.open()
        if lang == "j":
            menu.tick(1, draw=3420)
            outputs[0x2098] = menu.close(0, [0x4A], 0x2098)
        elif lang == "e":
            menu.tick(touch=(92, 120, True))
            menu.tick(touch=(92, 120, False), draw=3344)
            outputs[0x2044] = menu.close(0, [0x4A], 0x2044)
        elif lang == "g":
            menu.tick(1)
            outputs[0] = menu.close(0, [0x4A], 0)
        elif lang == "f":
            menu.tick(2)
            menu.close(-1, [0x4E])
        elif lang == "i":
            menu.tick(repeat=0x20)
            expect("left wraps", menu.word(menu.prompt + 0x8C), 1)
            menu.tick(1)
            menu.close(1, [0x49, 0x4A])
        elif lang == "s":
            menu.tick(touch=(92, 120, True))
            menu.tick(touch=(164, 120, False))
            expect("drag keeps prompt", (menu.word(menu.prompt), menu.calls), (menu.script, []))
            menu.tick(2)
            menu.close(-1, [0x49, 0x4E])
        else:
            menu.tick(touch=(164, 120, True))
            menu.tick(touch=(164, 120, False))
            menu.close(1, [0x49, 0x4A])
    edited_prompt(root, cards, fonts)
    return outputs
