"""Exercise the linked overlay 3 replay choices and type 5 save list after a duel."""

import struct
from contextlib import ExitStack

from check_display_cells import ARGS, expect
from check_story_save import LOCK
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

READBACK = 0x02360000
TAG = READBACK + 0x1000
STAMP = (12, 25, 18, 52)
SOUND = "func_02034b80"
TIME = "func_0208a510"


def seed_replays(m, sizes):
    """Write distinct, displayable list entries through the linked save code."""
    records = []
    for i, size in enumerate(sizes):
        # A zero at +0x21C and no packed decks select the second player name.
        record = bytearray(size)
        struct.pack_into("<I", record, 0, size)
        record[0x11] = 1
        record[0x4E:0x54] = f"Guest{i + 1}".encode("ascii")
        struct.pack_into("<5I", record, 0x224, 12, 10 + i, 18, 52, i)
        record[0x240:] = bytes([i + 1]) * (size - 0x240)
        m.cpu.mem_write(READBACK, bytes(record))
        expect("previous record", m.call("Save_WriteList5", i, READBACK, size, 3, limit=5000000), 1)
        records.append((bytes(record), 3))
    return records


class ReplayChoice:
    def __init__(self, path, hooks, save):
        self.m = m = path.m
        self.cpu = path.cpu
        self.path = path
        self.log = m.word(m.game + 0x1C74)
        self.length = m.word(self.log)
        self.save = save
        self.watch(hooks)
        m.store(m.addr["gSaveLockId"], LOCK)
        m.call("Save_ResetDirectory")
        expect("normal save mode", m.word(m.addr["gSaveMode"]), 0)
        expect("decision", self.state(), (2, 0, int(self.length != 0), 0))

    def watch(self, hooks):
        self.events = []
        self.sounds = []
        self.rows = []
        self.writes = []
        for name in (SOUND, "RTC_GetDate", TIME, "GameText_Get", "Save_CountAvailableBlocks",
                     "Save_CountType5", "Save_WriteList5", "Save_Reload"):
            hooks.callback(self.cpu.hook_del, self.path.hook(name, self.observe))
        self.cpu.ctl_flush_tb()

    def observe(self, cpu, pc, size, name):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        if name == "GameText_Get":
            self.rows.append(args[0])
            return
        if name == SOUND:
            self.sounds.append(args[0])
        else:
            self.events.append(name)
            if name == "RTC_GetDate":
                cpu.mem_write(args[0], struct.pack("<4I", 26, *STAMP[:2], 5))
            elif name == TIME:
                cpu.mem_write(args[0], struct.pack("<3I", *STAMP[2:], 10))
            else:
                if name == "Save_WriteList5":
                    self.writes.append(args)
                return
        cpu.reg_write(ARGS[0], 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def state(self):
        return struct.unpack("<4I", self.cpu.mem_read(self.m.config + 0x64, 16))

    def tick(self, key=0, *, held=0, touch=None):
        m, cpu = self.m, self.cpu
        cpu.mem_write(m.config + 0x52, struct.pack("<HH", held, key))
        finger = m.addr["gTouch"]
        cpu.mem_write(finger, bytes(60))
        if touch:
            x, y, down = touch
            cpu.mem_write(finger, struct.pack("<2I", x, y))
            cpu.mem_write(finger + 0x18, struct.pack("<2I", x, y))
            cpu.mem_write(finger + 0x24, struct.pack("<4I", down, down, down, not down))
        expect("prompt dispatcher", m.call_entry(m.word(m.game), limit=5000000), 0)

    def prepare(self, choice, *, record=None):
        m, cpu = self.m, self.cpu
        # Keep the actual length from cleanup. Use a distinct synthetic payload
        # to catch a shifted copy or damage outside the timestamp.
        length = self.length
        captured = record is not None
        if not captured:
            record = struct.pack("<I", length) + bytes((i * 37 + 5) & 255 for i in range(length - 4))
            cpu.mem_write(self.log + 4, record[4:])
        else:
            expect("captured replay", cpu.mem_read(self.log, length) == record, True)
        self.data = record
        self.needed = (length + 4 + 127) // 128
        self.request = 5 | self.needed << 8 | (int(m.phase == 0) << 16)
        # A fresh directory has 190 available blocks. Fill it through the
        # linked writer, including the list metadata and directory copies.
        sizes = {
            "touch-save": [30] * 6 + [5],
            # Leave room for overlay 46's map scratch buffer on the test heap.
            "append": [6] * 6 if captured else [30] * 5 + [10],
            "manage": [30] * 6 + ([] if length == 0xEF8 else [6]),
            "decline": [30] * 6 + [6],
        }.get(choice, [])
        self.records = seed_replays(m, (blocks * 128 - 8 for blocks in sizes))
        self.available = 190 - sum(sizes)
        expect("available blocks", m.call("Save_CountAvailableBlocks"), self.available)
        expect("existing replays", m.call("Save_CountType5"), len(sizes))
        self.save.check_io("existing records")
        self.before = self.save.backup.copy()
        self.events.clear()
        self.writes.clear()
        self.save.transfers.clear()

    def select(self, choice):
        m = self.m
        if choice == "ok":
            self.tick(1)
            expect("OK ignores press alone", self.state(), (2, 0, 0, 0))
            self.tick(held=1)
        elif choice == "no":
            self.tick(0x11)
            expect("direction before A", self.state(), (2, 0, 1, 1))
            self.tick(1)
        elif choice == "back":
            self.tick(2)
        elif choice == "timeout":
            m.store(m.game + 0x1C68, 1)
            self.tick()
            expect("last second", m.word(m.game + 0x1C68), 0)
        elif choice in ("touch-save", "touch-no"):
            x, y = (60, 96) if choice == "touch-save" else (198, 120)
            cursor = int(choice == "touch-no")
            self.tick(touch=(x + (1 if cursor else -1), y, True))
            expect("outside button", self.state(), (2, 0, 1, 0))
            self.tick(touch=(x, y, True))
            expect("inside button", self.state(), (2, 0, 1, cursor))
            self.tick(touch=(x, y, False))
        elif choice in ("save", "append", "manage", "decline"):
            self.tick(1)
        else:
            raise ValueError(f"unknown replay case {choice!r}")
        if choice in ("decline", "manage"):
            expect("no space", self.state(), (2, 0, 3, 0))
            expect("pending replay", m.word(self.log), self.length)
            expect("list and requested blocks", m.word(m.game + 0x1C6C), self.request)
            expect("warning", self.rows, [2954])
            expect("popup", self.path.paths[-1], "/ReplaySave/Alart_popupBG.LZ5bg")
            if choice == "manage":
                self.tick(1)
            else:
                self.tick(touch=(214, 132, True))
                expect("popup edge", self.state(), (2, 0, 3, 1))
                self.tick(touch=(214, 132, False))

    def read(self, index, expected, tag):
        m, cpu = self.m, self.cpu
        cpu.mem_write(READBACK, b"\xa5" * (len(expected) + 1))
        cpu.mem_write(TAG, b"\xff")
        expect("read replay", m.call("Save_ReadList5", index, READBACK, TAG, limit=3000000), 1)
        expect("tag", cpu.mem_read(TAG, 1), bytes([tag]))
        expect("record and guard", cpu.mem_read(READBACK, len(expected) + 1) == expected + b"\xa5", True)
        self.save.check_io("replay read")

    def commit(self):
        m = self.m
        for frame in range(9):
            expect("save blend", m.word(0x04000050), 0x856 | (16 - 2 * frame) << 16 | frame << 25)
            expect("pending length", m.word(self.log), self.length)
            expect("no early transfer", self.save.transfers, [])
            self.tick()
        index = len(self.records)
        expect("save events", self.events, ["Save_CountAvailableBlocks", "RTC_GetDate", TIME,
                                             "Save_CountType5", "Save_WriteList5"])
        expect("save arguments", self.writes, [(index, self.log, self.length, 0)])
        expect("confirmation", self.rows, [1839])
        expect("confirmation frame", self.path.paths[-1], "/ReplaySave/MojiWaku.LZ5bg")
        expect("changed cartridge", self.save.backup != self.before, True)
        self.save.check_io("replay write")
        expect("appended replay", m.call("Save_CountType5"), index + 1)
        expect("remaining blocks", m.call("Save_CountAvailableBlocks"), self.available - self.needed)
        stamped = self.data[:0x224] + struct.pack("<4I", *STAMP) + self.data[0x234:]
        self.records.append((stamped, 0))
        for remaining in range(90, 0, -1):
            expect("confirmation hold", self.state(), (2, 0, 2, remaining))
            self.tick()

    def finish(self, choice, *, resumed=False):
        m = self.m
        writing = choice in ("save", "touch-save", "append")
        manage = choice == "manage"
        if writing:
            self.commit()
        else:
            reloads = [] if choice in ("ok", "manage") else ["Save_Reload"]
            checks = ["Save_CountAvailableBlocks"] if choice in ("decline", "manage") else []
            expect("cancel or redirect", self.events, checks + reloads)
        sounds = {"no": [0x49, 0x4B], "timeout": [0x68, 0x4B], "decline": [0x4A, 0x4B]}
        cue = 0x4B if choice in ("back", "touch-no") else 0x4A
        expect("button sounds", self.sounds, sounds.get(choice, [cue]))
        expect("remaining length", m.word(self.log), self.length if manage else 0)
        expect("remaining flags", m.word(m.game + 0x1C6C), self.request if manage else 0)
        # The decision or last hold tick has already drawn brightness zero.
        for level in range(17):
            if level:
                self.tick()
            for base in (0x04000000, 0x04001000):
                expect("exit fade", m.word(base + 0x54), level)
            expect("exit stage", self.state()[0], 3 if level == 16 else 2)
        request = tuple(m.word(m.overlay + off) for off in (0, 4, 0x20, 0x24))
        if manage:
            expect("space management", request, (7, 43, 1, m.addr["func_ov043_0214d814"]))
        else:
            expect("no overlay request", request, (2, 0xFFFFFFFF, 0, 0))
            self.tick()
            expect("return to setup", m.word(m.game), m.addr["DuelSetup_Update"] | 1)
            expect("release and return", m.stage3[-2:], ["Card_FreeAll", "Overlay_SetCallback"])
        # When the caller also saved a story, it checks a fresh Save_Load itself.
        if resumed:
            return
        if not writing:
            expect("no cartridge I/O", self.save.transfers, [])
            expect("unchanged cartridge", self.save.backup == self.before, True)
            expect("no new entries", m.call("Save_CountType5"), len(self.records))
        else:
            self.reload()

    def reload(self):
        # Discard both the in-memory directory and list before reading the
        # copy published by the last write. Rebuild the list from cartridge.
        m = self.m
        frozen = self.save.backup.copy()
        m.call("Save_ResetDirectory")
        expect("cleared list", m.call("Save_CountType5"), 0)
        directory = m.addr["gSaveDirectory"]
        expect("directory read", m.call("Save_ReadDirectory", directory, len(self.records) & 1), 0)
        expect("valid directory", m.call("Save_CheckDirectory", directory), 0)
        m.call("Save_RepairDirectory", limit=5000000)
        expect("restored list", m.call("Save_CountType5"), len(self.records))
        expect("restored capacity", m.call("Save_CountAvailableBlocks"), self.available - self.needed)
        for i, (record, tag) in enumerate(self.records):
            self.read(i, record, tag)
        expect("reload preserved cartridge", self.save.backup == frozen, True)


def choose_replay(path, choice, save, *, seed_story=False):
    with ExitStack() as hooks:
        replay = ReplayChoice(path, hooks, save)
        if seed_story:
            expect("initial story", path.m.call("Save_CommitStory", limit=5000000), 0)
        replay.prepare(choice)
        replay.select(choice)
        replay.finish(choice)
        if choice == "manage":
            return replay
