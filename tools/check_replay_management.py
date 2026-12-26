"""Follow the low-space replay request through overlay 43 and its next transition."""

import struct
import zlib
from contextlib import ExitStack

import lz
from check_display_cells import ARGS, RETURN, STACK, expect
from check_replay_choice import SOUND
from message_text import LANGUAGES
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

USAGE = (
    "Save_GetType3Usage", "Save_GetDeckUsage", "Save_GetLimitListUsage",
    "Save_GetDownloadUsage", "Save_GetType4Usage", "Save_GetType5Usage",
)
LABELS = (0xAC2, 0xAC3, 0x560, 0xC0B, 0xBC7, 0xAC4)
# Main BG, sub BG, main OBJ and sub OBJ windows after the first callback.
WINDOWS = ((0x06000000, 0x20000), (0x06200000, 0x20000), (0x06400000, 0x10000), (0x06600000, 0x20000))
CHECKSUMS = {
    1: (0xFEAB29C0, 0xC635E16A, 0x2716130F, 0x70FE6EDF),
    2: (0x15C0577B, 0xC635E16A, 0x2759CCD6, 0xDA359294),
    3: (0xB52FFDD2, 0xC635E16A, 0x83BA3151, 0x1E98F6A6),
}


class Management:
    def __init__(self, path, pending, *, remaining=None):
        self.path = path
        self.m = m = path.m
        self.cpu = m.cpu
        self.state = m.addr["data_ov043_02150b04"]
        self.work = m.addr["data_ov043_022298a0"]
        self.pending = pending
        self.log = m.word(m.game + 0x1C74)
        self.timed = m.phase == 0
        self.blocks = 30 if m.mode == 1 else 5
        self.count, self.used = (6, 180) if m.mode == 1 else (7, 186)
        self.returning = remaining is not None
        self.timer = 10800 if self.timed else 0
        if self.returning:
            self.timer = remaining
            self.count, self.used = 5, 150
        self.banner = 0xAC9 if self.returning else 0xAC0
        self.windows = (0x3AC7CDF1, 0x51C4AEC5, 0xD335A699, 0x98437626) if self.returning else CHECKSUMS[m.mode]
        self.rows = []
        self.usage = []
        self.graphics = []
        self.cues = []
        self.formats = []
        self.cursors = 0

    def check_request(self):
        m = self.m
        expect("log address", m.word(m.game + 0x1C74), self.log)
        expect("log length", m.word(self.log), 0xEF8 if m.mode == 1 else 0x238)
        expect("pending replay", self.cpu.mem_read(self.log, len(self.pending)) == self.pending, True)
        expect("space request", m.word(m.game + 0x1C6C), 5 | self.blocks << 8 | int(self.timed) << 16)
        expect("remaining time", m.word(m.game + 0x1C68), self.timer)

    def observe(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        if name in USAGE:
            self.usage.append((name, a - self.work, b - self.work))
        elif name == "Display_LoadGraphics":
            path = self.path.paths[-1]
            folder, member = path.lower().lstrip("/").split("/")
            raw = lz.decompress(self.path.members[folder][member])
            expect(path, cpu.mem_read(self.m.word(a), len(raw)) == raw, True)
            self.graphics.append(path)
        elif name == "GameText_Get":
            self.rows.append(a)
        elif name == "func_020948c8":
            # Ignore filename formatting. Only the GAME strings live in this range.
            if self.text <= b < self.end:
                self.formats.append((b - self.text, c, d))
        elif name == "func_ov043_0214efb8":
            self.cursors += 1
        elif name == SOUND:
            self.cues.append(a)
            cpu.reg_write(ARGS[0], 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def open(self):
        m, cpu = self.m, self.cpu
        suffix = LANGUAGES[self.path.language]
        index, self.text = (m.word(self.state + off) for off in (0x30, 0x34))
        self.end = self.text + len(self.path.members["bin2"][f"game_text_{suffix}.bin"])
        start = len(self.path.paths)
        with ExitStack() as hooks:
            for name in (*USAGE, "Display_LoadGraphics", "GameText_Get", "func_020948c8", "func_ov043_0214efb8"):
                hooks.callback(cpu.hook_del, self.path.hook(name, self.observe))
            cpu.ctl_flush_tb()
            cpu.emu_start(cpu.reg_read(UC_ARM_REG_PC), RETURN, count=25000000)
            expect("management return", (cpu.reg_read(UC_ARM_REG_PC), cpu.reg_read(UC_ARM_REG_SP),
                                         cpu.reg_read(ARGS[0])), (RETURN, STACK, 0))
        expect("management stage", (m.word(self.state), m.word(self.state + 4)), (1, 0))
        expect("requested blocks and icon", m.word(self.state + 8), self.blocks | int(m.mode in (1, 2)) << 8)
        expect("six usage callbacks", self.usage, [(name, 32 + 8 * i, 36 + 8 * i) for i, name in enumerate(USAGE)])
        expect("counts and block totals", struct.unpack("<13I", cpu.mem_read(self.work + 0x20, 52)),
               (0,) * 10 + (self.count, self.used, self.used))
        expect("local timer", m.word(self.work + 0x54), self.timer if self.timed else 0xFFFFFFFF)
        expect("initial save mode", m.word(m.addr["gSaveMode"]), int(self.timed))
        self.check_request()

        graphics = [f"/SavedataMenu/savedataBG_{suffix}.LZ5bg", "/SavedataMenu/Save_popupBG.LZ5bg"]
        if m.mode in (1, 2):
            icon = "wl" if m.mode == 1 else "wf"
            graphics.append(f"/Duel2D/{icon}_icons16obj.LZ5bg")
        graphics.append("/SavedataMenu/shita_savedataBG.LZ5bg")
        expect("management graphics", self.graphics, graphics)
        cells = [f"/{base}.LZ{ext}" for base in ("SavedataMenu/Savedata_256OBJ", "MenuCommon/select_cursor33")
                 for ext in ("ncer", "nanr", "ncgr", "nclr")]
        fonts = ["font/fw_r1010l.bin", "font/fw_r1212l.bin"]
        paths = [*graphics[:2], fonts[1], *graphics[2:], *cells, *(fonts * 6)]
        expect("management resources", self.path.paths[start:], paths)
        rows = [self.banner, 0xAC7]
        for label in LABELS:
            rows.extend([label, 0xAC5, 0xAC6])
        rows.extend([0x756, LABELS[0]])
        if self.timed:
            rows.append(0xAC1)
        expect("usage and timer rows", self.rows, rows)
        free = 190 - self.used
        if self.banner != 0xAC0:
            # Both the timeout and enough-space messages have no arguments.
            expect("management banner", self.formats[0][0], m.word(index + 4 * self.banner))
        else:
            expect("shortfall", self.formats[0], (m.word(index + 4 * 0xAC0), self.blocks - free, free))
        expect("occupancy", self.formats[1], (m.word(index + 4 * 0xAC7), self.used, 190))
        counts = [count for _, count, _ in self.formats[2:14]]
        expect("six formatted pairs", counts, [0] * 10 + [self.count, self.used])
        if self.timed:
            expect("initial timer format", self.formats[-1],
                   (m.word(index + 4 * 0xAC1), *divmod((self.timer + 59) // 60, 60)))
        expect("first cursor update", self.cursors, 1)
        expect("management windows", tuple(zlib.crc32(cpu.mem_read(base, size)) for base, size in WINDOWS),
               self.windows)
        expect("management allocations", m.word(m.overlay + 0x28), 23)

    def tick(self, key=0, touch=None):
        m, cpu = self.m, self.cpu
        cpu.mem_write(m.config + 0x52, struct.pack("<3H", key, key & 3, key & 0xF0))
        finger = m.addr["gTouch"]
        cpu.mem_write(finger, bytes(60))
        if touch:
            x, y, down = touch
            for offset in (0, 0x18):
                cpu.mem_write(finger + offset, struct.pack("<2I", x, y))
            cpu.mem_write(finger + 0x24, struct.pack("<4I", down, down, down, not down))
        expect("management tick", m.call_entry(m.word(m.game), limit=3000000), 0)

    def brightness(self, expected):
        expect("both displays", [self.m.word(port) for port in (0x0400006C, 0x0400106C)], [expected] * 2)

    def wait_for_input(self):
        # The opening callback already consumed the first delay tick.
        self.brightness(0x8010)
        for frame in range(1, 13):
            self.tick()
            self.brightness(0 if frame >= 11 else 0x8000 | min(16, 2 * (11 - frame)))
            expect("wait for fade", self.m.word(self.work), int(frame == 12))

    def choose(self):
        m, cpu = self.m, self.cpu
        select = m.mode == 1 and not self.returning
        sound = self.path.hook(SOUND, self.observe)
        cpu.ctl_flush_tb()
        self.wait_for_input()
        if select:
            # Wrap up from category 0, move right to replays and accept.
            for key, cursor in ((0x40, 4), (0x10, 5)):
                self.tick(key)
                expect("category", m.word(self.work + 0x10), cursor)
                self.tick()
            self.tick(1)
            action, button, cues, inputs = 2, 6, [0x49, 0x49, 0x4A], 5
        elif m.mode == 2:
            # The right and bottom edges of the back button are inclusive.
            for x, button in ((255, 0), (254, 7)):
                self.tick(touch=(x, 190, True))
                expect("back button edge", m.word(self.work + 0x18), button)
            self.tick(touch=(254, 190, False))
            action, button, cues, inputs = 3, 7, [0x49, 0x4B], 3
        else:
            self.tick(2)
            action, button, cues, inputs = 3, 0, [0x4B], 1
        expect("menu decision", [m.word(self.work + off) for off in (0, 8, 0x18)], [3, action, button])
        expect("menu sounds", self.cues, cues)
        # Selection fades to white. Back restores the original dark screens.
        for frame in range(1, 13):
            self.tick()
            amount = min(16, 2 * (frame - 3))
            self.brightness(0 if amount <= 0 else (0x4000 if select else 0x8000) | amount)
            expect("exit stage", m.word(self.state), 2 if frame == 12 else 1)
            expect("no early request", m.word(m.overlay + 0x20), 0)
        expect("menu released", m.word(m.overlay + 0x28), 13)
        self.check_request()
        # The timer runs on the first active tick, each input and the
        # first eleven exit ticks. The twelfth releases the timer object.
        if self.timed:
            self.timer -= 1 + inputs + 11
        expect("exit timer", m.word(self.work + 0x54), self.timer if self.timed else 0xFFFFFFFF)
        self.tick()
        cpu.hook_del(sound)
        request = ((7, 46, 1, m.addr["ReplayList_UpdateFromManager"]) if select
                   else (2, 0xFFFFFFFF, 1, m.addr["DuelSetup_Update"] | 1))
        expect("management destination", tuple(m.word(m.overlay + off) for off in (0, 4, 0x20, 0x24)), request)
        expect("exit save mode", m.word(m.addr["gSaveMode"]), (1 if select else 2) if self.timed else 0)
        expect("font release", cpu.mem_read(m.addr["gFontSheets"], 96), bytes(96))
        expect("group 3 remains", m.word(m.overlay + 0x28), 1)
        heap = m.word(m.overlay + 0x2C)
        expect("same survivor", (m.word(heap + 0x2C), m.word(heap + 0x30)), (m.held - 16,) * 2)
        self.check_request()
