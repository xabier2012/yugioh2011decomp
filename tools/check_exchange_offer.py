"""Build the overlay 8 collection and choose an offer before the exchange prompt."""

import json
import struct
import zlib

import game_text
from check_display_cells import ARGS, expect
from check_exchange_menu import COLLECTION_SIZE, FADE, FILES, SKIP, TILES, ExchangeMenu
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

INDEX = 0x022B0000
NAMES = 0x022C0000
SORT = FILES + 0x28000
TEMP = FILES + 0x30000
LIMIT = b"Bin/limit201009.bin"
KANA = b"/bin2/CARD_Kana1_J.bin"
HEADER = 0x06218040
ORDER = {
    "j": (0x2044, 0x2099, 0x2045),
    "e": (0x2099, 0x2045, 0x2044, 0x2098),
    "g": (0x2044, 0x2045, 0x2099),
}


def edited_header(cards):
    original = cards["game_indx_e.bin"], cards["game_text_e.bin"]
    rows = game_text.export_lines("e", *original)
    edited = rows.copy()
    edited[1211] = json.dumps({"id": 1211, "text": "Pick one"})
    pair = game_text.build_files("game", "e", *original, edited)
    starts = [struct.unpack_from("<3I", index, 1211 * 4) for index, _ in (original, pair)]
    expect("relocated confirmation and next row", starts, [(12600, 12616, 12644), (12600, 12612, 12640)])
    expect("restored English GAME files", game_text.build_files("game", "e", *pair, rows) == original, True)
    changed = cards.copy()
    changed["game_indx_e.bin"], changed["game_text_e.bin"] = pair
    return changed


class OfferMenu(ExchangeMenu):
    preselected = False
    layers = 0x800  # BG3 remains visible behind the confirmation.
    # Treat the graphics slots as loaded. Skip card icons and submenu art,
    # leaving the actual header, input, script contexts and list operations live.
    skip = (*SKIP, "func_ov008_02158014", "func_ov008_0216d0cc", "func_ov008_02161214",
            "func_ov008_02160b74", "func_ov008_02160e90", "func_ov008_0216df90",
            "func_ov008_0216eb24", "func_ov008_0216e860", "func_ov008_0216ee4c")

    def watch(self, name, handler):
        pc = self.addr[name]
        return self.cpu.hook_add(UC_HOOK_CODE, handler, name, begin=pc, end=pc)

    def words(self, base, *offsets):
        return tuple(self.word(base + off) for off in offsets)

    def check_lists(self, offered):
        order = ORDER[self.lang]
        counts = {0x2044: 1, 0x2045: 5, 0x2099: 5}
        if self.lang == "e":
            counts.update({0x2044: 8, 0x2098: 1})
        total = sum(counts.values())
        n = int(offered)
        counts[self.old] -= n
        sizes = (len(order), n, 0, 0, 0, total - n, n, 0, 0, 0, total, 0, 0, 0, 0)
        expect("rows, copies and original totals",
               struct.unpack("<15H", self.cpu.mem_read(self.table_base + 0x12948, 30)), sizes)
        for offset, keys in ((0xDA00, sorted(counts)), (0x16D18, order)):
            rows = b"".join(struct.pack("<HBB", cid, counts[cid], 0) for cid in keys)
            expect("collection rows", self.cpu.mem_read(self.table_base + offset, len(rows)), rows)
        for offset in (0x1B460, 0x1B860):
            row = struct.pack("<HBB", self.old, 1, 0) if offered else bytes(4)
            expect("single offer", self.cpu.mem_read(self.table_base + offset, 8), row + bytes(4))
        expect("unpaid collection", self.cpu.mem_read(self.collection, COLLECTION_SIZE) == self.before, True)
        expect("no result yet", self.cpu.mem_read(self.variable, 2), struct.pack("<H", 123))

    def header(self, offered, edited):
        # The Japanese label changes after reserving a copy. Both other
        # languages redraw the same title. Check all 32 x 2 tiles each time.
        row, x, crc = {
            "j": (1210, 227, 0xB3B4C488) if offered else (1209, 218, 0x49FD1F09),
            "e": (1211, 186, 0x0F77DF16) if edited else (1211, 201, 0xECFD4775),
            "g": (1211, 200, 0xED3A018F),
        }[self.lang]
        page = self.work + 0xAC
        expect("exchange header", self.calls, [("GameText_Get", row)])
        expect("measure and draw", [dest for _, dest in self.passes], [0, HEADER])
        expect("header page", self.passes[-1][0], page)
        expect("page and pen", self.words(page, 0, 8, 12, 16), (32, 25, x, 4))
        expect("header tiles", zlib.crc32(self.cpu.mem_read(HEADER, 0x800)), crc)
        self.calls.clear()
        self.passes.clear()

    def move(self, row):
        keys = self.addr["gDuelSetup"] + 0x58
        self.store(keys, 0x80)
        self.tick(0x80)
        self.store(keys, 0)
        self.tick()
        expect("down one row", self.words(self.work + 0x19C, 0, 4, 8), (0, row, 0))

    def select(self, cid, cancel=False):
        self.tick(1)
        self.tick()
        context = self.addr["data_ov008_02221c34"]
        script = self.word(context + 0x1C)
        expect("card submenu", self.words(context, 0x94, 0xB4), (cid, 33))
        expect("submenu script", self.word(script + 4), self.addr["data_ov008_0217c220"])
        self.tick(2 if cancel else 1)
        expect("submenu closed", self.words(context, 0x1C, 0xAC), (0, 0xFFFFFFFF if cancel else 4))
        expect("submenu lifetime", self.calls, [
            ("Script_Start", self.addr["data_ov008_0217c220"]), ("Script_Stop", script),
        ])
        self.calls.clear()
        expect("queued offer", self.words(self.work, 0x178, 0x17C, 0x180), (0, 0, 0) if cancel else (1, 1, 0))

    def reject_second(self):
        self.move(1)
        self.select(0x2099)
        self.tick()
        expect("one-card limit", self.words(self.work, 0x178, 0x17C, 0x180), (6, 44, 0x2099))
        self.tick()
        script = self.word(self.prompt)
        expect("warning", self.word(self.prompt + 0x70), 44)
        expect("outlined warning", self.passes, [(self.prompt + 4, TILES)] * 4)
        self.tick(2)
        self.tick()
        expect("dismissed warning", self.words(self.prompt, 0, 0x6C), (0, 0xFFFFFFFF))
        expect("rejection script", self.calls, [
            ("GameText_Get", 1213), ("Script_Start", self.addr["data_ov008_0217a5f0"]), ("Script_Stop", script),
        ])
        self.calls.clear()
        self.passes.clear()
        self.check_lists(True)

    def choose(self, cards, limits, *, reject_second, edited):
        cpu, addr = self.cpu, self.addr
        self.table_base = addr["data_ov008_021fe2c4"]
        self.store(FILES, LANGUAGES.index(self.lang), NAMES, INDEX, SORT)
        for key, base in (("name", NAMES), ("indx", INDEX), ("sort", SORT)):
            cpu.mem_write(base, cards[f"card_{key}_{self.lang}.bin"])

        # File_Load owns one temporary block at a time. The limit loader
        # reads 0x88 bytes beyond the last entry, as in check_deck_limits.
        resources = {LIMIT: limits + bytes(0x88), KANA: cards["card_kana1_j.bin"]}
        loads = []

        def resource(uc, pc, size, name):
            ptr = uc.reg_read(ARGS[0])
            if name == "File_Load":
                path = bytes(uc.mem_read(ptr, 32)).split(b"\0")[0]
                expect("list resource", path in resources, True)
                expect("load parameters", tuple(uc.reg_read(r) for r in ARGS[1:3]), (4, 0))
                expect("free temporary block", len(loads) % 2, 0)
                loads.append(path)
                uc.mem_write(TEMP, resources[path])
                uc.reg_write(ARGS[0], TEMP)
            elif ptr == TEMP:
                loads.append(None)
            else:
                return
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        handles = [self.watch(name, resource) for name in ("File_Load", "Heap_Free")]
        cpu.ctl_flush_tb()
        self.call("LimitList_ResetCache")
        expect("collection init", self.call("func_ov008_02151e20", self.table_base, thumb=False, limit=40000000), 1)
        scan = [("Card_GetCid", index) for index in range(1, 4306)]
        expect("two full CID scans", self.calls == scan * 2, True)
        self.calls.clear()
        kana = [KANA, None] if self.lang == "j" else []
        expect("initial sort", loads, [LIMIT, None] + kana * 5)
        self.check_lists(False)

        # Match the sprite pool capacity at 0x02150AE0 and the mode at 0x02150DC8.
        self.call("Script_SetInitArg", 5, 0xB8)
        self.store(addr["gGameState"] + 0x38, self.seed)
        self.call("func_ov008_021581e8", self.work, 7, 0, thumb=False)
        self.call("func_ov008_0216d150", addr["data_ov008_02221c34"], thumb=False)
        # Run the cursor/count part of the skipped list drawing routine.
        self.call("func_ov008_0215da9c", self.work, thumb=False)
        expect("collection selected", self.words(self.work, 0x10C, 0x114, 0x11C, 0x6F0), (7, 1, 0, self.seed))
        for _ in range(15):
            self.call("func_ov008_02157e50", FADE, thumb=False)
            self.tick()
        expect("input boundary", self.words(self.work, 0x104, 0x108, 0x160), (1, 12, 0))
        expect("selection script", self.calls.pop(0), ("Script_Start", addr["data_ov008_02177d80"]))
        self.header(False, edited)
        order = ORDER[self.lang]
        expect("cursor", self.words(self.work + 0x19C, 0, 4, 8, 12, 16), (0, 0, 0, len(order), len(order)))
        row = order.index(self.old)
        for i in range(1, row + 1):
            self.move(i)
        self.select(self.old, cancel=self.empty)
        self.check_lists(False)  # The request is deferred for one frame.
        self.tick()
        expect("request consumed", self.words(self.work, 0x178, 0x17C, 0x180), (0, 0, 0))
        self.check_lists(not self.empty)
        cues = [0x100] * row + [0x51, 0x4E if self.empty else 0xFF]
        if not self.empty:
            self.header(True, edited)
        if reject_second:
            self.reject_second()
            cues.extend([0x100, 0x51, 0xFF, 0x101, 0x4E])
        self.tick(2)
        self.tick()
        expect("toolbar", self.word(self.work + 0x114), 0)
        expect("input cues", self.cues, cues + [0x4E])
        self.cues.clear()
        expect("no early dialog", (self.calls, self.passes), ([], []))
        expect("resort two lists", loads, [LIMIT, None] + kana * 7)
        for handle in handles:
            cpu.hook_del(handle)
        cpu.ctl_flush_tb()
