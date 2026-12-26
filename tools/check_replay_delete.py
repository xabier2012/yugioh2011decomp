"""Follow replay deletion and the pending overlay 3 save in check_duel_cleanup.py."""

from contextlib import ExitStack

from check_display_cells import ARGS, expect
from check_replay_choice import READBACK, TAG
from check_replay_list import ReplayList
from check_replay_management import Management
from check_replay_prompt import show_prompt
from check_rpg_paths import Replay
from check_story_save import (
    DIR_SIZE,
    DIRECTORIES,
    LOCK,
    PROFILE_SIZE,
    PROFILES,
    STORIES,
    STORY_SIZE,
    StorySave,
)
from unicorn.arm_const import UC_ARM_REG_LR

# The initial story commit selects profile 1 and story 1. List writes only
# alternate the directories. A retry preserves the live story instead.
HEADER_READS = [("read", offset, DIR_SIZE) for offset in DIRECTORIES] + [("read", PROFILES[1], PROFILE_SIZE)]


def reload_list(path, image, records, free, generation):
    """Let Save_Load choose the directory and validate its chains on a fresh CPU."""
    with ExitStack() as hooks:
        reader = StorySave(Replay(path.root), hooks, linked_heap=True, allow_empty_reads=path.m.phase == 19)
        reader.store(reader.addr["gSaveLockId"], LOCK)
        heap = reader.call("NNS_FndCreateExpHeapEx", 0x02374000, 0x10000, 0)
        expect("reader heap", heap, 0x02374000)
        reader.store(reader.addr["gOverlayState"] + 0x2C, heap)
        reader.backup[:] = image
        expect("normal load", reader.call("Save_Load"), 1)
        expect("valid profile", reader.word(reader.addr["gSaveLoadState"]), 1)
        expect("directory generation", reader.word(reader.addr["gSaveDirectoryGeneration"]) & 0xFFFF, generation)
        expect("selected copies", reader.transfers[:4], [*HEADER_READS, ("read", STORIES[1], STORY_SIZE)])
        expect("repair reads", len(reader.transfers), 55 if path.m.phase == 19 else 200)
        expect("no repair writes", all(kind == "read" for kind, _, _ in reader.transfers), True)
        expect("restored count", reader.call("Save_CountType5"), len(records))
        expect("restored capacity", reader.call("Save_CountAvailableBlocks"), free)
        for i, (record, tag) in enumerate(records):
            expect("payload size", reader.call("Save_GetList5EntrySize", i), len(record))
            reader.cpu.mem_write(READBACK, b"\xA5" * (len(record) + 1))
            reader.cpu.mem_write(TAG, b"\xFF")
            expect("read record", reader.call("Save_ReadList5", i, READBACK, TAG), 1)
            expect("record tag", reader.cpu.mem_read(TAG, 1), bytes([tag]))
            data = reader.cpu.mem_read(READBACK, len(record) + 1)
            expect(f"record {i} and guard", data == record + b"\xA5", True)
        expect("released load buffers", reader.word(reader.addr["gOverlayState"] + 0x28), 0)
        expect("unchanged cartridge on load", reader.backup == image, True)


def check_write(save, start, directory, *, append):
    """Verify all data and list transfers before the three dirty directory ranges."""
    writes = []
    if append:
        writes.extend((start + i * 128, 128) for i in range(30))
        writes.append((start + 30 * 128 - 4, 4))
        start += 30 * 128
    writes.extend((start + i * 128, 128) for i in range(4))
    writes.append((start + 508, 4))
    writes.append((directory, 128))
    ranges = ((0x380, 256), (0x500, 256)) if append else ((0x380, 384), (0x580, 128))
    writes.extend((directory + offset, size) for offset, size in ranges)
    expect("publication order", save.transfers, [("read", 0, 4)] + [("write", *pair) for pair in writes])
    save.check_io("publish replay list")


class DeleteReplay(ReplayList):
    def observe_delete(self, cpu, pc, size, name):
        if name == "Save_DeleteList5":
            caller = self.m.addr["func_ov046_0214f768"]
            expect("delete caller", cpu.reg_read(UC_ARM_REG_LR), caller + 0x2C)
            self.deletes.append((self.frame, cpu.reg_read(ARGS[0])))
        elif cpu.reg_read(ARGS[2]) == 0x06214700:
            text = bytes(cpu.mem_read(cpu.reg_read(ARGS[1]), 32)).split(b"\0", 1)[0]
            self.questions.append((self.frame, text))

    def prompt(self, answer):
        dialog = self.m.addr["data_ov046_022289d8"]
        cancel = answer == 2
        question = b"Delete this?" if self.manager else b"\xBFBorrar?"
        self.questions.clear()
        for frame in range(34 if cancel else 66):
            self.frame = frame
            self.tick(0x800 if frame == 0 else answer if frame == 25 else 0)
            remaining = (33 if cancel else 65) - frame
            counter = min(8, frame) if frame < 25 else remaining
            expect("dialog state", self.words(dialog, 0x60, 0x68, 0x74),
                   (int(remaining > 0), int(cancel and frame >= 25), counter))
            if remaining or cancel:
                expect("no early deletion", (self.deletes, self.save.transfers), ([], []))
                expect("original count", self.m.word(self.work + 0x470), len(self.records))
        expect("deletion question", self.questions, [(0, question)])

    def navigate(self, hooks):
        m, cpu = self.m, self.cpu
        self.deletes, self.questions = [], []
        self.frame = -1
        for name in ("Save_DeleteList5", "TextPage_DrawOutlined"):
            hooks.callback(cpu.hook_del, self.path.hook(name, self.observe_delete))
        cpu.ctl_flush_tb()
        if self.manager:
            self.tick(1)
            self.tick()
            expect("manager ignores playback", self.words(self.work, 0, 4), (1, 1))
        table = bytes(cpu.mem_read(self.work + 8, 0x474))
        self.prompt(2)
        expect("cancelled list", cpu.mem_read(self.work + 8, len(table)) == table, True)
        expect("cancelled cartridge", self.save.backup == self.original, True)
        expect("cancelled count", m.call("Save_CountType5"), len(self.records))
        self.prompt(1)
        removed = 0 if self.manager else 6
        expect("one deletion", self.deletes, [(65, removed)])
        freed = self.buffers.pop(removed)
        expect("freed selected buffer", m.stage3.count(freed), 1)
        remaining = self.records[1:] if self.manager else self.records[:-1]
        expect("compacted list", self.words(self.work, 0x470, 0x474, 0x478),
               (len(remaining), 0, 0 if self.manager else 5))
        for i, ((record, _), ptr) in enumerate(zip(remaining, self.buffers, strict=True)):
            expect("shifted pointer", m.word(self.work + 8 + 4 * i), ptr)
            expect("intact replay", cpu.mem_read(ptr, len(record)) == record, True)
            expect("shifted block count", cpu.mem_read(self.work + 0x300 + i, 1)[0], (len(record) + 131) // 128)
        expect("RAM count", m.call("Save_CountType5"), len(remaining))
        expect("free blocks", m.call("Save_CountAvailableBlocks"), 40 if self.manager else 154)
        if self.manager:
            expect("deferred deletion", self.save.transfers, [])
            expect("still unpublished", self.save.backup == self.original, True)
            reload_list(self.path, self.save.backup, self.records, 10, 7)
        else:
            check_write(self.save, 0x3100, DIRECTORIES[1], append=False)
            reload_list(self.path, self.save.backup, remaining, 154, 9)
            self.save.transfers.clear()
            self.original = bytes(self.save.backup)

    def check_display(self):
        details = [1832, 1833, 1834, 2756]
        expect("delete messages", self.rows, [*details, 7350, 7350, *details])
        expect("delete sounds", self.cues, [0x5C, 0x4E, 0x5C, 0x4A, 0x54, 0x4B])
        numbers = (1, 2) if self.manager else (7, 6)
        expect("selection after deletion", self.names, [f"@xGuest{i}".encode("ascii") for i in numbers])

    def check_exit(self):
        # Opening and Back each consume a tick. The manager also ignores A
        # and its release before the two dialogs (34 and 66 ticks).
        super().check_exit(row=0 if self.manager else 5, elapsed=104)

    @staticmethod
    def resume(manager, pending, answer):
        path, m = manager.path, manager.m
        save = pending.save
        path.transition(43, (1, 46))
        returned = Management(path, pending.data, remaining=manager.timer)
        path.load_text(returned)
        expect("timer after manager", returned.timer, 10666)
        expect("no manager transfers", save.transfers, [])
        path.transition(-1, (1, 43))
        m.network.clear()
        m.stage3.clear()
        expect("setup", m.call_entry(m.word(m.game)), 0)
        expect("resume log", m.stage3, ["Overlay_SetCallback"])
        expect("pending phase", (m.word(m.config + 0x84), m.word(m.config + 0xA8)), (18, 3))
        returned.check_request()
        path.start_log()
        show_prompt(path, pending.length, remaining=returned.timer)
        originals = pending.records
        pending.records = originals[1:]
        pending.available += 30
        with ExitStack() as hooks:
            pending.watch(hooks)
            pending.select(answer)
            pending.finish(answer, resumed=True)
        expect("normal mode", m.word(m.addr["gSaveMode"]), 0)
        expect("retry cleared", m.word(m.addr["gSaveRetry"]), 0)
        if answer == "save":
            check_write(save, 0x7300, DIRECTORIES[0], append=True)
            reload_list(path, save.backup, pending.records, 10, 8)
        else:
            expect("retry skips story", save.transfers[:3], HEADER_READS)
            expect("retry read count", len(save.transfers), 199)
            expect("read-only retry", all(kind == "read" for kind, _, _ in save.transfers), True)
            expect("original cartridge", save.backup == pending.before, True)
            expect("restored in RAM", (m.call("Save_CountType5"), m.call("Save_CountAvailableBlocks")), (6, 10))
            for i, (record, tag) in enumerate(originals):
                pending.read(i, record, tag)
            reload_list(path, save.backup, originals, 10, 7)
