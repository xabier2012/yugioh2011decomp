"""Check the replay copy and mode 13 handoff with Unicorn 2.1.4.

    python tools/check_replay_start.py build/eur build/eur/shift-ov003

The test records describe list rows. Stop before the duel reads their decks.
"""

import argparse
from contextlib import ExitStack
from functools import partial
from pathlib import Path

import pac
from check_display_cells import ARGS, expect
from check_duel_cleanup import ACTIVE, Cleanup
from check_duel_return import ReturnPath
from check_duel_timeout import read_notices
from check_replay_choice import SOUND
from check_replay_list import ReplayList, direct_list
from check_shift import overlays
from message_text import LANGUAGES
from unicorn.arm_const import UC_ARM_REG_LR


class StartReplay(ReplayList):
    def __init__(self, path, save, records, *, index):
        super().__init__(path, save, records)
        self.index = index
        self.events = []

    def visible_name(self):
        return f"@xGuest{self.index + 1}".encode("ascii")

    def observe_start(self, cpu, pc, size, name):
        m = self.m
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        lr = cpu.reg_read(UC_ARM_REG_LR)
        if name == "MIi_CpuCopyFast":
            if b == m.log:
                self.events.append((name, lr, a, b, c))
        elif name in ("Save_GetList5EntrySize", "Overlay_SetCallback"):
            self.events.append((name, lr, a))
        else:
            self.events.append((name, lr))

    def choose(self):
        m, cpu = self.m, self.cpu
        with ExitStack() as hooks:
            for name in (SOUND, "TextPage_Draw"):
                hooks.callback(cpu.hook_del, self.path.hook(name, self.observe))
            cpu.ctl_flush_tb()
            for _ in range(13):
                self.tick()
            expect("active list", self.words(self.work, 0, 4), (1, 1))
            self.windows(0)
            if self.records:
                for _ in range(6 - self.index):
                    self.tick(0x40)
                    self.tick()
                expect("page and row", self.words(self.work, 0x474, 0x478), (1, self.index - 1))
                expect("visible name", self.names[-1], self.visible_name())
            for name in ("Save_GetList5EntrySize", "MIi_CpuCopyFast", "DuelSetup_ResetStory", "Overlay_SetCallback"):
                hooks.callback(cpu.hook_del, self.path.hook(name, self.observe_start))
            cpu.ctl_flush_tb()
            m.stage3.clear()
            self.cues.clear()
            if self.records:
                self.start()
            else:
                self.tick(1)
                self.tick()
                expect("empty list stays active", self.words(self.work, 0, 4), (1, 1))
                expect("empty list ignores A", (m.word(self.state + 0x50), self.events, self.cues), (0, [], []))
                expect("no new callback", m.word(m.game), m.addr["ReplayList_Update"])
        expect("no cartridge I/O", self.save.transfers, [])
        expect("unchanged cartridge", self.save.backup == self.original, True)
        if self.records:
            self.setup()

    def start(self):
        m, cpu = self.m, self.cpu
        record, _ = self.records[self.index]
        size = len(record)
        padded = (size + 3) & ~3
        ptr = self.buffers[self.index]
        # Distinguish heap padding after an odd-length entry from the
        # guard in the shared log. Never change the cartridge payload.
        tail = b"\x69" * (padded - size)
        if tail:
            cpu.mem_write(ptr + size, tail)
        cpu.mem_write(m.log, b"\xA5" * (padded + 4))
        self.expected = record + tail + b"\xA5" * 4
        self.tick(1)
        action = m.addr["func_ov046_0214e930"]
        calls = [
            ("Save_GetList5EntrySize", action + 0xD4, self.index),
            ("MIi_CpuCopyFast", action + 0xF8, ptr, m.log, padded),
        ]
        expect("copy from the selected buffer", self.events, calls)
        expect("copied bytes and guard", cpu.mem_read(m.log, padded + 4) == self.expected, True)
        expect("start playback", self.words(self.work, 0, 4, 0x4A0, 0x4A4), (2, 1, 0xFFFFFFF0, 0xFFFFFFF0))
        expect("playback flag", self.words(self.state, 0x4C, 0x50), (0, 1))
        for frame in range(1, 14):
            self.tick()
            self.brightness(0 if frame <= 4 else 0x8000 | min(16, 2 * (frame - 4)))
            expect("fade stage", m.word(self.state), 2 if frame == 13 else 1)
            expect("no early mode change", m.word(m.config + 0x80), 1)
        self.tick()
        close = m.addr["func_ov046_0214d02c"]
        setup = m.addr["DuelSetup_Update"] | 1
        expect("mode 13 handoff", self.events, [
            *calls, ("DuelSetup_ResetStory", close + 0x80), ("Overlay_SetCallback", close + 0x9C, setup),
        ])
        expect("confirmation", self.cues, [0x4A])
        expect("remembered index", m.word(m.game + 0x1C7C) & 255, self.index)
        expect("release all seven buffers", [p for p in m.stage3 if p in self.buffers], self.buffers)
        expect("only group 3 remains", m.word(m.overlay + 0x28), 1)
        expect("setup and VBlank", self.words(m.game, 0, 4), (setup, 0))
        expect("no list request", self.words(m.overlay, 0x20, 0x24), (0, 0))
        expect("mode, phase and stage", self.words(m.config, 0x80, 0x84, 0xA8), (13, 0, 0))

    def setup(self):
        m = self.m
        m.stage3.clear()
        m.network.clear()
        expect("dispatch", m.call_entry(m.word(m.game)), 0)
        expect("two players", m.network, [ACTIVE[1], "func_02010170", "Link_GetPlayerCount"])
        expect("request only", m.stage3, ["Overlay_RequestTransition"])
        expect("duel stage", self.words(m.config, 0x80, 0x84, 0xA8), (13, 0, 3))
        expect("duel request", self.words(m.overlay, 0, 4, 0x20, 0x24),
               (2, 0xFFFFFFFF, 1, m.addr["func_ov003_0214651c"]))
        self.path.transition(-1, (1, 46))
        expect("log survives transition", self.cpu.mem_read(m.log, len(self.expected)) == self.expected, True)
        expect("no transfers during setup", self.save.transfers, [])


def start(root, table, cards, files, archives, index):
    empty = index is None
    m = Cleanup(root, cards, files, 2 if empty else 1, 3 if empty else 1, 17 if empty else 19)
    language = LANGUAGES.index("s")
    m.store(m.addr["gSaveProfile"] + 0x2438, language << 8)
    m.run_cleanup()
    m.resume(2)
    path = ReturnPath(m, archives, language)
    # Use the same committed cartridge as the direct deletion check.
    direct_list(path, root, table, deletion=partial(StartReplay, index=index))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    source = args.links[0] / "yugioh2011_eur.nds"
    cards, _, files = read_notices(source)
    archives = pac.nitrofs_files(source.read_bytes())
    for root in args.links:
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        for index in (None, 1, 2, 6):
            start(root, table, cards, files, archives, index)
        print(f"{root} OK: 1 empty list, 3 replay copies, 3 mode 13 requests, 3 overlay 3 loads")


if __name__ == "__main__":
    main()
