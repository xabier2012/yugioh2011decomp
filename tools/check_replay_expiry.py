"""Check replay timer expiry in overlays 43 and 46 with Unicorn 2.1.4.

Run after building the requested links, for example
    python tools/check_replay_expiry.py build/eur build/eur/shift-ov003
"""

import argparse
from contextlib import ExitStack
from pathlib import Path

import pac
from check_display_cells import ARGS, RETURN, STACK, expect
from check_duel_cleanup import ACTIVE, RETURN_TO, Cleanup
from check_duel_return import ReturnPath
from check_duel_timeout import read_notices
from check_replay_choice import SOUND, choose_replay
from check_replay_delete import HEADER_READS, reload_list
from check_replay_list import ReplayList
from check_replay_management import Management
from check_replay_prompt import show_prompt
from check_shift import overlays
from check_story_save import StorySave
from message_text import LANGUAGES
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

# Ticks left before Y, first forced No (if any), tick of automatic Back.
# A arrives at tick 25. At tick 57 the dialog switches to its closing phase.
CASES = (
    (0, None, 0),
    (1, 9, 17),
    (25, 25, 33),
    (26, 26, 66),
    (57, 57, 66),
    (58, None, 66),
)
TIME_UP = 1631
TIMER = 2753


class TimedCleanup(Cleanup):
    def prepare_record(self):
        # Run the recording branch of duel setup up to the two pointer stores.
        # The rest of the duel and its final cursor are supplied by Cleanup.
        start = self.addr["func_ov003_02144d40"]
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.cpu.emu_start(start, start + 0x1C4, count=10000)
        expect("recording branch", self.cpu.reg_read(UC_ARM_REG_PC), start + 0x1C4)
        expect("record and cursor", (self.word(self.game + 0x1C74), self.word(self.game + 0x1C78)),
               (self.log, self.log))


class ExpiringList(ReplayList):
    def __init__(self, path, pending, manager, case):
        super().__init__(path, pending.save, pending.records, manager)
        self.ticks, self.cancel, self.back = case
        self.deleted = self.ticks > 0 and self.cancel is None
        self.deletes = []

    def leave(self, hooks):
        m, cpu = self.m, self.cpu
        timer = m.game + 0x1C68
        expect("timer after input gate", (self.manager.timer, m.word(timer)), (10783, 10782))
        for name in ("Save_DeleteList5", "func_ov046_0214fa60"):
            hooks.callback(cpu.hook_del, self.path.hook(name, self.observe_delete))
        cpu.ctl_flush_tb()
        dialog = m.addr["data_ov046_022289d8"]
        m.store(timer, self.ticks)
        self.clocks = []
        for frame in range(self.back + 1):
            self.frame = frame
            self.tick(0x800 if frame == 0 else 1 if frame == 25 else 0)
            expect("clamped timer", m.word(timer), max(0, self.ticks - frame - 1))
            expect("list phase", self.words(self.work, 0, 4), (2 if frame == self.back else 1, 1))
            expect("dialog active and selection", self.words(dialog, 0x60, 0x68),
                   (int(frame < self.back - 1), int(self.cancel is not None and frame >= self.cancel)))
            if frame < self.back - 1:
                if frame < 8:
                    counter = frame
                elif frame < 25 and (self.cancel is None or frame < self.cancel):
                    counter = 8
                else:
                    counter = self.back - 1 - frame
                expect("dialog countdown", m.word(dialog + 0x74), counter)
            expect("list count", m.word(self.work + 0x470), 5 if self.deleted and frame >= 65 else 6)
            expect("no early request", m.word(m.overlay + 0x20), 0)
        expect("clock callers", self.clocks, ["list"] + ["dialog"] * max(0, self.back - 1)
               + (["list"] if self.back else []))
        expect("delete calls", self.deletes, [(65, 0)] if self.deleted else [])
        if self.deleted:
            expect("first buffer freed", m.stage3.count(self.buffers.pop(0)), 1)
        expect("live list", (m.call("Save_CountType5"), m.call("Save_CountAvailableBlocks")),
               (5, 40) if self.deleted else (6, 10))

    def observe_delete(self, cpu, pc, size, name):
        if name == "Save_DeleteList5":
            self.deletes.append((self.frame, cpu.reg_read(ARGS[0])))
            return
        lr = cpu.reg_read(UC_ARM_REG_LR)
        callers = {self.m.addr["func_ov046_0214e640"] + 0x24: "list",
                   self.m.addr["func_ov046_0214dea8"] + 0x40: "dialog"}
        self.clocks.append(callers.get(lr, lr))

    def check_display(self):
        details = [1832, 1833, 1834, 2756]
        expect("list messages", self.rows, details + ([7350] if self.ticks else []) + (details if self.deleted else []))
        expect("selected replays", self.names, [b"@xGuest1"] + ([b"@xGuest2"] if self.deleted else []))
        cues = [0x5C] if self.ticks else []
        if self.ticks > 25:
            cues.append(0x4A)
        if self.cancel is not None:
            cues.append(0x4E)
        if self.deleted:
            cues.append(0x54)
        expect("list sounds", self.cues, [*cues, 0x4B])

    def check_exit(self):
        super().check_exit(row=0, elapsed=self.manager.timer)


class ExpiringManager(Management):
    def __init__(self, path, pending, page=None):
        super().__init__(path, pending.data, remaining=0 if page else None)
        self.save = pending.save
        self.events = []
        if page:
            self.banner = TIME_UP
            # The sub windows retain different pixels depending on whether
            # the question opened and whether the list redrew after deletion.
            if page.deleted:
                sub, obj = 0x51C4AEC5, 0x98437626
            else:
                self.count, self.used = 6, 180
                sub, obj = (0x43D439DB, 0x23F9ABB5) if page.ticks else (0x1EEAC035, 0xD37AFF45)
            self.windows = (0x252C8528, sub, 0x097AAE07, obj)

    def capture(self, cpu, pc, size, name):
        m = self.m
        if name == "GameText_Get":
            if cpu.reg_read(ARGS[0]) == TIME_UP:
                self.events.append(TIME_UP)
        else:
            self.events.append((name, m.word(self.log), m.word(m.game + 0x1C6C),
                                m.word(m.addr["gSaveMode"]), m.word(m.addr["gSaveRetry"])))

    def choose(self):
        m, cpu = self.m, self.cpu
        with ExitStack() as hooks:
            hooks.callback(cpu.hook_del, self.path.hook(SOUND, self.observe))
            for name in ("GameText_Get", "Save_Reload", "Save_Load", "Save_WriteList5"):
                hooks.callback(cpu.hook_del, self.path.hook(name, self.capture))
            cpu.ctl_flush_tb()
            self.wait_for_input()
            if not self.returning:
                expect("first active tick", m.word(self.work + 0x54), 10799)
                m.store(self.work + 0x54, 1)
                self.tick()
            expect("zero before decision", (m.word(self.work), m.word(self.work + 0x54)), (1, 0))
            self.check_request()
            expect("no early retry", (self.events, self.save.transfers), ([], []))
            self.tick(1)
            expect("expired despite A", (m.word(self.work + 8), m.word(self.work + 0x18)), (4, 1))
            self.check_retry()
            for left in range(180, 0, -1):
                expect("timeout hold", (m.word(self.work), m.word(self.work + 0x58)), (2, left))
                expect("still in manager", m.word(m.overlay + 0x20), 0)
                self.tick()
            expect("fade start", (m.word(self.work), m.word(self.work + 0x58)), (3, 0))
            for frame in range(1, 13):
                self.tick()
                amount = min(16, 2 * (frame - 3))
                self.brightness(0 if amount <= 0 else 0x8000 | amount)
                expect("exit stage", m.word(self.state), 2 if frame == 12 else 1)
                expect("no early transition", m.word(m.overlay + 0x20), 0)
            self.tick()
            self.check_retry()
        expect("timeout sound", self.cues, [0x4B])
        expect("back to setup", tuple(m.word(m.overlay + off) for off in (0, 4, 0x20, 0x24)),
               (2, 0xFFFFFFFF, 1, m.addr["DuelSetup_Update"] | 1))

    def check_retry(self):
        m = self.m
        expect("timeout and retry", self.events, [
            TIME_UP, ("Save_Reload", 0, 0x11E05, 1, 0), ("Save_Load", 0, 0x1E05, 0, 1),
        ])
        expect("cleared timer and remaining request", (m.word(m.game + 0x1C68), m.word(m.game + 0x1C6C)),
               (0, 0x1E05))
        expect("cleared length only", self.cpu.mem_read(self.log, len(self.pending)) == bytes(4) + self.pending[4:], True)
        expect("normal mode", (m.word(m.addr["gSaveMode"]), m.word(m.addr["gSaveRetry"])), (0, 0))
        expect("retry skips story", self.save.transfers[:3], HEADER_READS)
        expect("retry read count", len(self.save.transfers), 199)
        expect("read-only retry", all(kind == "read" for kind, _, _ in self.save.transfers), True)
        expect("restored replays", (m.call("Save_CountType5"), m.call("Save_CountAvailableBlocks")), (6, 10))


def expiry(root, table, cards, files, archives, case):
    m = TimedCleanup(root, cards, files, 1, 1, 0, cursor=0xEF8)
    language = LANGUAGES.index("e")
    m.store(m.addr["gSaveProfile"] + 0x2438, language << 8)
    m.run_cleanup()
    m.resume(2)
    path = ReturnPath(m, archives, language)
    path.start_log()
    show_prompt(path, m.word(m.log))
    with ExitStack() as hooks:
        save = StorySave(m, hooks, cartridge_only=True)
        pending = choose_replay(path, "manage", save, seed_story=True)
        path.install(root, table, 43)
        page = None
        if case is not None:
            manager = Management(path, pending.data)
            path.load_text(manager)
            path.transition(46, (1, 43))
            page = ExpiringList(path, pending, manager, case)
            path.load_text(page)
            path.transition(43, (1, 46))
        expired = ExpiringManager(path, pending, page)
        path.load_text(expired)
        path.transition(-1, (1, 43))
        m.network.clear()
        m.stage3.clear()
        expect("resume setup", m.call_entry(m.word(m.game)), 0)
        expect("link checks", m.network, [ACTIVE[1], "func_02010170", "Link_GetPlayerCount"])
        expect("no second prompt", m.stage3, ["Overlay_RequestTransition"])
        expect("phase and stage", (m.word(m.config + 0x84), m.word(m.config + 0xA8)), (0, 0))
        expect("link request", tuple(m.word(m.overlay + off) for off in (0, 4, 0x20, 0x24)),
               (6, 1, 1, m.addr[RETURN_TO[1]]))
        path.transition(0, (3,))
        path.load_text()
        expired.check_retry()
        for i, (record, tag) in enumerate(pending.records):
            pending.read(i, record, tag)
        expect("unmodified cartridge", save.backup == pending.before, True)
        reload_list(path, save.backup, pending.records, 10, 7)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    source = args.links[0] / "yugioh2011_eur.nds"
    cards, _, files = read_notices(source)
    archives = pac.nitrofs_files(source.read_bytes())
    for root in args.links:
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        for case in (None, *CASES):
            expiry(root, table, cards, files, archives, case)
        print(f"{root} OK: 1 manager timeout, 6 list timeouts, 4 forced refusals, 1 deferred deletion, "
              "7 retries, 7 link returns, 7 normal loads")


if __name__ == "__main__":
    main()
