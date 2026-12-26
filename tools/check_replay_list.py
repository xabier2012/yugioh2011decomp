"""Follow the three overlay 46 list visits in tools/check_duel_cleanup.py."""

import struct
import zlib
from contextlib import ExitStack

from check_display_cells import ARGS, RETURN, STACK, expect
from check_replay_choice import SOUND, seed_replays
from check_story_save import LOCK, StorySave
from message_text import LANGUAGES
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

# The first three lengths place the CRC in the same block, a separate
# block after a partial tail, and a separate block after a full payload.
SIZES = (636, 637, 640, 760, 764, 884, 900)
# Main detail tiles and the sub BG window before and after navigation.
WINDOWS = {
    0: ((0xB316AAA4, 0x4FCFC7C3), (0x6EFA0323, 0x4FCFC7C3)),
    17: ((0x491ADE0F, 0xC93D40EF), (0x491ADE0F, 0xC93D40EF)),
    19: ((0x0E3FC2F5, 0x7A9B58AF), (0xC872CF39, 0xD99247AA)),
}


def direct_list(path, root, table, *, deletion=None, cartridge=None):
    """Cover an invalid remembered index and the last of seven records."""
    m = path.m
    # The direct paths skipped the earlier prompt and its CPU graphics setup.
    m.store(m.addr["gGxDmaChannel"], -1)
    for base in (0x06200000, 0x06600000):
        m.cpu.mem_map(base, 0x20000)
    with ExitStack() as hooks:
        save = StorySave(m, hooks, cartridge_only=True, allow_empty_reads=m.phase == 19)
        m.store(m.addr["gSaveLockId"], LOCK)
        m.call("Save_ResetDirectory")
        if cartridge is None:
            if deletion:
                expect("initial story", m.call("Save_CommitStory", limit=5000000), 0)
            records = seed_replays(m, SIZES if m.phase == 19 else ())
        else:
            image, records = cartridge
            save.backup[:] = image
            expect("load cartridge", m.call("Save_Load", limit=15000000), 1)
            expect("valid profile", m.word(m.addr["gSaveLoadState"]), 1)
            expect("directory generation", m.word(m.addr["gSaveDirectoryGeneration"]) & 0xFFFF, 1 + len(records))
            expect("replay count", m.call("Save_CountType5"), len(records))
            expect("no repair writes", all(kind == "read" for kind, _, _ in save.transfers), True)
            expect("immutable cartridge", save.backup == image, True)
        save.check_io("seed list")
        save.transfers.clear()
        m.cpu.mem_write(m.game + 0x1C7C, b"\x06")
        path.install(root, table, 46)
        screen = deletion or ReplayList
        path.load_text(screen(path, save, records))


class ReplayList:
    def __init__(self, path, save, records, manager=None):
        self.path, self.save, self.records, self.manager = path, save, records, manager
        expect("list language", LANGUAGES[path.language], "e" if manager else "s")
        self.m = m = path.m
        self.cpu = m.cpu
        self.original = bytes(save.backup)
        self.state = m.addr["data_ov046_02150d04"]
        self.work = m.addr["data_ov046_02228524"]
        self.last = m.addr["data_020b9908"]
        self.calls = []
        self.labels = []
        self.rows = []
        self.names = []
        self.cues = []

    def words(self, base, *offsets):
        return tuple(self.m.word(base + i) for i in offsets)

    def observe(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        if name == "ReplayList_DrawLabel":
            text = bytes(cpu.mem_read(b, 32)).split(b"\0", 1)[0]
            self.labels.append((text, c, d))
        elif name == "TextPage_Draw":
            if c == 0x06014040:
                self.names.append(bytes(cpu.mem_read(b, 16)).split(b"\0", 1)[0])
        elif name == "GameText_Get":
            self.rows.append(a)
        elif name == SOUND:
            self.cues.append(a)
            cpu.reg_write(ARGS[0], 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        elif name == "Save_CountType5":
            self.calls.append(name)
        elif name == "Save_ReadList5":
            self.calls.append((name, a, b))
        else:
            self.calls.append((name, a))

    def check_records(self):
        m, cpu = self.m, self.cpu
        n = len(self.records)
        expect("record count", m.word(self.work + 0x470), n)
        calls = [("ReplayList_LoadRecords", self.work), "Save_CountType5"]
        transfers = []
        self.buffers = []
        for i, (record, _) in enumerate(self.records):
            ptr = m.word(self.work + 8 + 4 * i)
            self.buffers.append(ptr)
            calls.extend([("Save_GetList5EntrySize", i), ("Save_ReadList5", i, ptr)])
            expect("record buffer", m.word(ptr - 12), (len(record) + 3) & ~3)
            expect("record payload", cpu.mem_read(ptr, len(record)) == record, True)
            blocks = (len(record) + 4 + 127) // 128
            expect("record blocks", cpu.mem_read(self.work + 0x300 + i, 1), bytes([blocks]))
            # These fresh, sequential writes fit without wrapping the block pool.
            start = self.original.find(record)
            expect("unique aligned payload", (start >= 0, start % 128, self.original.count(record)), (True, 0, 1))
            full, tail = divmod(len(record), 128)
            transfers.extend(("read", start + j * 128, 128) for j in range(full))
            transfers.append(("read", start + full * 128, tail))
            transfers.append(("read", start + (blocks - 1) * 128, 128))
        expect("list calls", self.calls, calls)
        expect("list reads", self.save.transfers, transfers)
        expect("next pointer", m.word(self.work + 8 + 4 * n), 0)
        expect("next block count", cpu.mem_read(self.work + 0x300 + n, 1), b"\0")
        expect("read errors", (m.word(m.addr["gSaveReadError"]), m.word(m.addr["gSaveChecksumError"])), (0, 0))
        self.save.check_io("replay list")
        self.save.transfers.clear()

    def open(self):
        m, cpu, addr = self.m, self.cpu, self.m.addr
        expect("list callback", m.word(m.game), addr["ReplayList_UpdateFromManager" if self.manager else "ReplayList_Update"])
        expect("list origin", self.words(self.state, 0, 4, 0x4C, 0x54), (0, 0, int(bool(self.manager)), 1))
        expect("remembered selection", m.word(self.last) & 255, 0 if self.manager else 6)
        start = len(self.path.paths)
        with ExitStack() as hooks:
            for name in ("ReplayList_LoadRecords", "Save_CountType5", "Save_GetList5EntrySize", "Save_ReadList5"):
                hooks.callback(cpu.hook_del, self.path.hook(name, self.observe))
            cpu.ctl_flush_tb()
            cpu.emu_start(cpu.reg_read(UC_ARM_REG_PC), RETURN, count=25000000)
            expect("list return", (cpu.reg_read(UC_ARM_REG_PC), cpu.reg_read(UC_ARM_REG_SP),
                                   cpu.reg_read(ARGS[0])), (RETURN, STACK, 0))
        expect("list initialized", self.words(self.state, 0, 4), (1, 0))
        expect("list VBlank", m.word(m.game + 4), addr["func_ov046_0214ea74"])
        self.check_records()
        expect("list allocations", m.word(m.overlay + 0x28), 28 + len(self.records))
        scroll = m.phase == 19
        expect("normalized selection", m.word(self.last) & 255, 6 if scroll else 0)
        expect("first page", self.words(self.work, 0x474, 0x478), (1, 5) if scroll else (0, 0))
        expect("scroll control", self.words(addr["data_ov001_0214c22c"], 8, 12, 16, 20),
               (1, 1, 6, 5) if scroll else (0, 0, 0, 0))
        suffix = LANGUAGES[self.path.language]
        icon = "wf" if m.mode == 2 else "wl"
        sprites = ("Record/scroll_back_button_02", "/menuCommon/select_cursor02", "/FreeDuel/SyouhaBar",
                   f"/FreeDuel/DelButton_{suffix}", "/Record/replay_bar")
        cells = [f"{base}.LZ{ext}" for base in sprites for ext in ("ncer", "nanr", "ncgr", "nclr")]
        expect("list resources", self.path.paths[start:], [
            f"/Record/replay_spectate_{suffix}.LZ5bg", f"/Duel2D/{icon}_icons16obj.LZ5bg",
            "/Closet/ClosetBG_Sita.LZ5bg", *cells, "/Common/MojiWaku.LZ5bg", "/Common/Dialog_Cursor.LZ5bg",
        ])

    def tick(self, key=0):
        m = self.m
        self.cpu.mem_write(m.config + 0x52, struct.pack("<3H", key, key & 0x803, key & 0xF0))
        expect("list tick", m.call_entry(m.word(m.game), limit=5000000), 0)

    def brightness(self, expected):
        expect("list brightness", self.words(0x0400006C, 0, 0x1000), (expected, expected))

    def windows(self, end, *, expected=None):
        regions = ((0x06014040, 0x1A80), (0x06200000, 0x20000))
        actual = tuple(zlib.crc32(self.cpu.mem_read(base, size)) for base, size in regions)
        expect("list windows", actual, expected or WINDOWS[self.m.phase][end])

    def choose(self):
        m = self.m
        with ExitStack() as hooks:
            for name in ("GameText_Get", "TextPage_Draw", "ReplayList_DrawLabel", SOUND):
                hooks.callback(self.cpu.hook_del, self.path.hook(name, self.observe))
            self.cpu.ctl_flush_tb()
            for frame in range(13):
                self.tick()
                amount = min(16, 2 * (11 - frame))
                self.brightness(0 if amount <= 0 else (0x4000 if self.manager else 0x8000) | amount)
                expect("list input gate", self.words(self.work, 0, 4), (1, int(frame == 12)))
            self.windows(0)
            self.leave(hooks)
            self.check_display()
            expect("back", self.words(self.work, 0, 4), (2, 1))
            for frame in range(1, 14):
                self.tick()
                self.brightness(0 if frame <= 4 else 0x4000 | min(16, 2 * (frame - 4)))
                expect("list exit stage", m.word(self.state), 2 if frame == 13 else 1)
                expect("no early list request", m.word(m.overlay + 0x20), 0)
            m.stage3.clear()
            self.tick()
        self.check_exit()

    def leave(self, hooks):
        self.navigate(hooks)
        self.tick(2)

    def navigate(self, hooks):
        m = self.m
        if self.manager:
            self.tick(0x80)  # Down selects the second row.
            self.tick()
        elif m.phase == 19:
            for index in reversed(range(6)):
                self.tick(0x40)  # Up scrolls only after reaching row zero.
                top = int(index > 0)
                expect("scroll position", self.words(self.work, 0x474, 0x478), (top, index - top))
                self.tick()
        else:
            self.tick(0x800)  # Y on an empty list must not open the dialog.
            self.tick()
            expect("empty list remains active", self.words(self.work, 0, 4), (1, 1))
        self.windows(1)

    def check_display(self):
        phase = self.m.phase
        numbers = {0: [1, 2], 17: [], 19: list(range(7, 0, -1))}[phase]
        expect("selected names", self.names, [f"@xGuest{i}".encode("ascii") for i in numbers])
        detail = [1832, 1833, 1834]
        rows = {0: [*detail, 2756, *detail], 17: [1835, 2756],
                19: [*detail, 2756, *(detail * 5), 2756, *detail]}
        expect("list messages", self.rows, rows[phase])
        expect("list sounds", self.cues, [0x49] * max(0, len(numbers) - 1) + [0x4B])
        title = b"Replay" if self.manager else b"Volver a jugar"
        pages = {0: [1], 17: [], 19: [2, 1]}[phase]
        expect("visible replays", self.labels,
               [(title + f" {first + i:02}".encode("ascii"), 10, 20 + i * 24) for first in pages for i in range(6)])

    def check_exit(self, *, row=None, elapsed=4):
        m = self.m
        expect("list closed", self.words(self.state, 0, 4), (3, 0))
        expect("remembered row", m.word(m.game + 0x1C7C) & 255,
               int(bool(self.manager)) if row is None else row)
        expect("list VBlank cleared", m.word(m.game + 4), 0)
        expect("released replay buffers", [p for p in m.stage3 if p in self.buffers], self.buffers)
        expect("list survivor", m.word(m.overlay + 0x28), 1)
        heap = m.word(m.overlay + 0x2C)
        expect("same group 3", self.words(heap, 0x2C, 0x30), (m.held - 16,) * 2)
        request = self.words(m.overlay, 0, 4, 0x20, 0x24)
        if self.manager:
            expect("back to manager", request, (7, 43, 1, m.addr["func_ov043_0214d814"]))
            self.manager.timer -= elapsed
            self.manager.check_request()
        else:
            expect("no list transition", request, (7, 46, 0, 0))
            expect("end of dispatch table", m.call_entry(m.word(m.game)), 1)
        expect("list save mode", m.word(m.addr["gSaveMode"]), int(bool(self.manager)))
        expect("no additional transfers", self.save.transfers, [])
        expect("unchanged list cartridge", self.save.backup == self.original, True)
        self.save.check_io("exit list")
