"""Follow the car02 walk, save decision and cartridge publication in check_exchange_return.py."""

import struct
from contextlib import ExitStack

from check_display_cells import ARGS, expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, VARIABLE
from check_rpg_paths import Replay
from check_story_dialogue import message
from check_story_save import LOCK, PROFILES, STORIES, STORY_SIZE, StorySave
from unicorn import UC_HOOK_MEM_READ
from unicorn.arm_const import UC_ARM_REG_LR

ACTOR_SIZE = 0x3F4
A, B, RIGHT, DOWN = 1, 2, 16, 128


class ExchangeSave(StorySave):
    """Use one live cartridge from before the offer through the field save."""

    def __init__(self, menu, hooks):
        super().__init__(menu, hooks, cartridge_only=True)
        self.menu = menu
        self.snapshots = []
        self.store(self.addr["gSaveLockId"], LOCK)
        menu.call("Save_ResetDirectory")
        before = self.backup.copy()
        expect("initial save", menu.call("Save_CommitStory", limit=5000000), 0)
        self.check_io("initial save")
        self.check_commit(0, 0, before)
        expect("original cards", self.cpu.mem_read(menu.collection, COLLECTION_SIZE) == menu.before, True)
        self.original = self.backup.copy()
        self.original_story = self.cpu.mem_read(self.story, STORY_SIZE)
        self.transfers.clear()
        self.snapshots.clear()

    def transfer(self, source, dest, length, flags):
        super().transfer(source, dest, length, flags)
        if self.transfers[-1][0] == "write":
            self.snapshots.append(self.backup.copy())

    def tick(self, key=0):
        self.cpu.mem_write(0x04000130, struct.pack("<H", 0x3FF ^ key))
        callback = self.word(self.addr["gGameState"])
        expect("field save tick", self.menu.call_entry(callback, limit=12000000), 0)

    def verify(self, reward, collection):
        self.state = reward.state
        self.vm = reward.vm
        self.actors = self.addr["data_ov031_021bd348"]
        self.slots = []
        self.actions = []
        self.events = []
        self.commands = []
        slot = self.addr["data_ov031_021bcb78"] + 12 * 4
        self.cpu.hook_add(UC_HOOK_MEM_READ, self.read_slot, begin=slot, end=slot + 3)
        for name in ("func_ov031_02162b4c", "func_ov031_02165678", "func_ov031_021644d8",
                     "Save_CommitStory", "Save_SetVariable", "Save_WriteDirectory"):
            self.menu.watch(name, self.observe)
        self.cpu.ctl_flush_tb()

        # Walk from the exchange return point to within actor 5's interaction radius.
        self.position("start", 0, (-61440, 0, 98304))
        self.position("save actor", 5, (86016, 0, 159744))
        expect("interaction radius", self.word(self.actors + 5 * ACTOR_SIZE + 0x68), 0xF000)
        for key, frames in ((RIGHT, 43), (DOWN, 27)):
            for _ in range(frames):
                self.tick(key)
        self.position("after walk", 0, (42347, 1023, 164670))
        expect("no automatic save", (self.events, self.transfers, self.commands), ([], [], []))
        story = self.cpu.mem_read(self.story, STORY_SIZE)
        self.prompt(B)
        expect("cancelled save", (self.events, self.transfers), ([], []))
        expect("cancelled cartridge", self.backup == self.original, True)
        expect("cancelled story", self.cpu.mem_read(self.story, STORY_SIZE) == story, True)
        expect("cancelled cards", self.cpu.mem_read(self.menu.collection, COLLECTION_SIZE) == collection, True)
        self.prompt(A)
        expect("commit and publish", self.events, [
            "func_ov031_021644d8", ("Save_SetVariable", 1, 1, 0), "Save_CommitStory",
            ("Save_WriteDirectory", 3), ("Save_SetVariable", 1, 0, 4),
        ])
        self.check_io("save after exchange")
        self.finish(reward, story, collection)

    def position(self, name, actor, expected):
        expect(name, struct.unpack("<3i", self.cpu.mem_read(self.actors + actor * ACTOR_SIZE, 12)), expected)

    def read_slot(self, cpu, access, address, size, value, data):
        self.slots.append((size, self.word(address)))

    def observe(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        if name == "func_ov031_02162b4c":
            if a != 0xFFFF:
                self.actions.append((a, b, c))
        elif name == "func_ov031_02165678":
            self.commands.append((a, self.word(self.vm + 0x48) & 0xFFFF))
        elif name == "Save_SetVariable":
            self.events.append((name, a, b, len(self.transfers)))
        elif name == "Save_WriteDirectory":
            self.events.append((name, len(self.transfers)))
        else:
            if name == "Save_CommitStory":
                caller = self.addr["func_ov031_021644d8"]
                expect("commit caller", cpu.reg_read(UC_ARM_REG_LR) - caller, 0x5C)
            self.events.append(name)

    def prompt(self, answer):
        self.tick()  # Release movement or the previous button.
        self.tick(A)
        expect("slot 12", self.slots, [(4, 0x48EF)])
        expect("actor action", self.actions, [(0x48EF, 5, 1)])
        expect("interaction consumed", self.menu.words(self.actors, 0x134, 0x138), (205, 0))
        expect("save choice", self.commands, [(0x886, 0x1C77)])
        phases = [3] * 10 + [5, 6, 4] + ([9, 10, 8, 8] if answer == B else [7, 2, 8])
        for frame, phase in enumerate(phases):
            if frame:
                self.tick(answer if frame == 13 else 0)
            last = frame == len(phases) - 1
            expect("save menu", self.menu.words(self.state, 0xC8, 0x540), (1 if last else 2, phase))
            expect("no early writes", self.transfers, [])
        self.tick()
        if answer == B:
            expect("declined commands", self.commands, [(0x886, 0x1C77)])
            self.returned()
        else:
            expect("save, sound and message", self.commands,
                   [(0x886, 0x1C77), (0x800, 0x1A20), (0x980, 0x1DB2), (0x882, 0x1AF0)])
        self.slots.clear()
        self.actions.clear()
        self.commands.clear()

    def returned(self):
        expect("action return", (self.word(self.vm + 0x48) & 0xFFFF, self.word(self.vm + 0x14),
                                 self.word(self.state + 0xC8)), (0x33DA, 0, 0))

    def finish(self, reward, story, collection):
        # The handler saves twenty positions and angles and clears variable 1 only in RAM.
        for i in range(20):
            actor = self.actors + i * ACTOR_SIZE
            pos, angle = 0x390 + i * 12, 0x480 + i * 2
            story[pos:pos + 12] = self.cpu.mem_read(actor, 12)
            story[angle:angle + 2] = self.cpu.mem_read(actor + 12, 2)
        live = self.cpu.mem_read(self.story, STORY_SIZE)
        expect("captured actors", live[4:-4] == story[4:-4], True)
        saved = live.copy()
        struct.pack_into("<H", saved, 0x26, 1)
        self.check_commit(1, 0, self.original.copy(), saved_story=saved)
        expect("post-save cards", self.cpu.mem_read(self.menu.collection, COLLECTION_SIZE) == collection, True)
        expect("three complete writes", len(self.snapshots), 3)
        partial = self.original.copy()
        for snapshot, start, end in zip(self.snapshots[:2], (PROFILES[0], STORIES[0]), (PROFILES[1], STORIES[1])):
            partial[start:end] = self.backup[start:end]
            expect("unpublished write", snapshot == partial, True)
        expect("directory published last", self.snapshots[-1] == self.backup, True)
        text, _ = message(reward.graphics.pacs, self.menu.lang, 635)
        for _ in range(160):
            if self.menu.words(self.state, 0xC8, 0x3DC) == (14, 2):
                break
            self.tick()
        else:
            raise SystemExit("save confirmation did not appear")
        body = self.addr["data_ov031_021c9cac"]
        expect("save confirmation", self.cpu.mem_read(body, len(text) + 1), text + b"\0")
        self.tick(A)
        self.tick()
        self.returned()
        expect("no further transfers", len(self.transfers), 4)
        self.reload(collection, saved, reward.cid)

    def reload(self, collection, saved, cid):
        # Only the backup image crosses to the load replay. Use stale story RAM for retry.
        with ExitStack() as hooks:
            reader = StorySave(Replay(self.menu.root), hooks)
            reader.store(reader.addr["gSaveLockId"], LOCK)
            for image, index, retry in (
                (self.snapshots[0], 1, False), (self.snapshots[1], 1, False),
                (self.backup, 0, True), (self.backup, 0, False),
            ):
                reader.backup[:] = image
                reader.cpu.mem_write(reader.story, bytes(STORY_SIZE))
                reader.call("Save_SetVariable", VARIABLE, 321)
                reader.load_copy(index, 0, retry)
                cards = self.menu.before if index else collection
                expect("loaded cards", reader.cpu.mem_read(reader.profile + COLLECTION, COLLECTION_SIZE) == cards, True)
                if retry:
                    expected = (321, 0, 0, 0)
                else:
                    story = self.original_story if index else saved
                    expect("loaded story", reader.cpu.mem_read(reader.story, STORY_SIZE) == story, True)
                    expected = (123, 1, 1, 0) if index else (0, int(not cid), int(not cid), 1)
                keys = (VARIABLE, 0x272E, 0x2730, 1)
                expect("loaded exchange variables", tuple(reader.call("Save_GetVariable", k) for k in keys), expected)
