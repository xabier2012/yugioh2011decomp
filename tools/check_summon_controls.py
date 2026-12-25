"""Follow control input and the five linked draws during command 44."""

import struct
from contextlib import contextmanager
from typing import NamedTuple

from check_display_cells import ARGS, STACK, expect
from check_lesson import button_maps, overlay, tutorial_panel
from check_lesson_oam import TIMES, timer_sprites
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

BG0 = 0x06031000
PLACEMENT = 1 << 13
SELECT = 4
GRAY_PALETTE = 0x05000260


class DuelClock(NamedTuple):
    limit: int
    extra: int

    def remaining(self, tick):
        return max(1, self.limit - tick * (self.extra + 1))


class SummonProbe(NamedTuple):
    timer: bool = False
    invert_option: bool = False
    invert_panel: bool = False
    clock: DuelClock | None = None


DEFAULT_PROBE = SummonProbe()


@contextmanager
def temporary_words(m, changes):
    saved = {address: m.read32(address) for address in changes}
    try:
        for address, value in changes.items():
            m.store(address, value & 0xFFFFFFFF)
        yield
    finally:
        for address, value in saved.items():
            m.store(address, value)


def control_tiles(tick, selected, alternate, was_selected):
    """Preserve each halfword in write order, including overwritten cells on the right."""
    calls = [(7, 1), (5, 0), (6, 0)]
    changes = []

    def row(y, x, tile):
        for i in range(3):
            changes.append((64 * y + 2 * (x + i), 2, tile + i, len(calls)))

    if tick == 0:
        if alternate:
            for y in range(3, 6):
                for x in (31, 30, 29):
                    changes.append((64 * y + 2 * x, 2, 0x706F, len(calls)))
        for y, first in enumerate((0x70A9, 0x70AC, 0x70B5), 1):
            row(y, 29, first)
    if selected != was_selected:
        calls.append((3, int(selected)))
        rows = (0x70AF, 0x70B2, 0x70BE) if selected else (0x70A9, 0x70AC, 0x70B5)
        for y, first in enumerate(rows, 1):
            row(y, 29, first)
    if tick == 9 and not alternate:
        for i in range(6):
            row(i + 1, 0, 0x7082 + i * 3)
    return calls, changes


class SummonFrame:
    """Pause the ARM caller at each return, keeping its field pointer live in r7."""

    def __init__(self, m, viewer, automatic, playback, probe):
        self.m = m
        self.viewer = viewer
        self.automatic = automatic
        self.playback = playback
        self.probe = probe
        self.clock = probe.clock
        self.selected = False
        self.caller = m.addr[overlay(0x02145FC0)]
        self.panel = m.addr["data_ov003_02296df8"]
        self.options = m.addr["gSaveProfile"] + 0x2438
        self.effect = m.addr["data_ov003_022956c4"]
        expect("placement options", self.options, m.addr["data_0212606c"] + 0x438)
        with button_maps(m.cpu, m.addr, m.read32, m.store):
            m.arm(overlay(0x02179E8C), self.panel)

        self.entries = []
        self.queries = []
        self.calls = []
        self.draws = []
        self.changes = []
        self.active = False
        for address in (0x02143268, 0x0217A6F8, 0x0216E41C, 0x021688DC, 0x0215DA58, 0x0217B758, 0x0216E444):
            pc = m.addr[overlay(address)]
            m.cpu.hook_add(UC_HOOK_CODE, self.entry, address, begin=pc, end=pc)
        for address, log in ((0x02178570, self.draws), (0x02178B6C, self.calls)):
            pc = m.addr[overlay(address)]
            m.cpu.hook_add(UC_HOOK_CODE, self.control, log, begin=pc, end=pc)
        for address, kind in ((0x021BAD9C, "player"), (0x0214B490, "poll")):
            pc = m.addr[overlay(address)]
            m.cpu.hook_add(UC_HOOK_CODE, self.query, kind, begin=pc, end=pc)
        m.cpu.hook_add(UC_HOOK_MEM_WRITE, self.record, begin=BG0, end=BG0 + 0x83F)
        # Overlay_GetModelState bypasses all five draws and the next callback.
        model = m.addr["gOverlayState"] + 0x4C
        expect("initial model state", m.read32(model), 0)
        for value in (1, 2):
            with temporary_words(m, {model: value}):
                self.start()
                self.run_to(0x184, None, None)

    def entry(self, cpu, pc, size, address):
        if self.active:
            self.entries.append((address, cpu.reg_read(ARGS[0]), cpu.reg_read(UC_ARM_REG_LR)))

    def control(self, cpu, pc, size, log):
        if self.active:
            expect("control owner", cpu.reg_read(ARGS[0]), self.panel)
            log.append(tuple(cpu.reg_read(reg) for reg in ARGS[1:3]))

    def query(self, cpu, pc, size, kind):
        if self.active:
            self.queries.append((kind, cpu.reg_read(ARGS[0])))

    def record(self, cpu, access, address, size, value, data):
        if self.active:
            self.changes.append((address - BG0, size, value, len(self.calls)))

    def start(self):
        self.next_pc = self.caller + 0x144
        self.m.cpu.reg_write(UC_ARM_REG_SP, STACK)

    def run_to(self, offset, target, owner):
        """Execute the original instructions up to the next return site in the caller."""
        cpu = self.m.cpu
        end = self.caller + offset
        self.entries.clear()
        self.active = True
        try:
            cpu.emu_start(self.next_pc, end, count=200000)
        finally:
            self.active = False
        expect("draw return", cpu.reg_read(UC_ARM_REG_PC), end)
        expect("draw stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        expect("draw target, owner and return site", self.entries, [] if target is None else [(target, owner, end)])
        self.next_pc = end

    @contextmanager
    def inputs(self):
        m = self.m
        self.keys = m.addr["gDuelSetup"] + 0x50
        saved = bytes(m.cpu.mem_read(self.keys, 10))
        self.settings = m.read32(self.options)
        self.cursor = 0 if self.playback else 0x3E
        expect("initial control cursor", m.read32(self.panel + 12), self.cursor)
        clocks = {}
        if self.clock:
            # Load both three-minute turn counters and the overall limit once.
            game = m.addr["gGameState"]
            clocks = {
                game + 0x2C: self.clock.extra, game + 0xB80: 1, game + 0xBB4: 1,
                game + 0xBB8: self.clock.limit, m.state + 0x12C: 10800, m.state + 0x130: 10800,
            }
            expect("clock setup", [m.read32(address) for address in clocks], [0] * len(clocks))
            expect("expiry guard", m.read32(m.addr["data_ov003_0229dc94"] + 0xC4), 0)
        try:
            with (temporary_words(m, clocks),
                  tutorial_panel(m.cpu, m.addr, lambda _: m.call("Touch_Update"), m.store) as sample):
                self.sample = sample
                yield
            expect("two toggles restore options", m.read32(self.options), self.settings)
        finally:
            m.cpu.mem_write(self.keys, saved)

    def advance_clock(self, tick):
        m = self.m
        expect("clock before dispatch", m.read32(m.addr["data_ov003_0229a360"] + 12), 1)
        self.queries.clear()
        self.next_pc = self.caller + 0x1C
        # The preceding exit check returned zero. The timer takes no arguments.
        m.cpu.reg_write(ARGS[0], 0)
        m.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.run_to(0x20, 0x02143268, 0)
        expect("busy clock queries", self.queries, [("player", self.viewer), ("player", self.viewer ^ 1)])
        expect("overall countdown", m.read32(m.addr["gGameState"] + 0xBB8), self.clock.remaining(tick))

    def sample_input(self, tick):
        if self.clock:
            self.advance_clock(tick)
        # Tap control 5, use SELECT to undo the change, then drag off the bottom-left corner.
        x, y = (240, 12) if tick < 20 else (232 if tick == 20 else 229, 21)
        self.sample(x, y, int(tick in (12, 13, 20, 21)))
        held = SELECT if tick in (16, 17) else 0
        previous = SELECT if tick in (17, 18) else 0
        edge = held & ~previous
        self.m.cpu.mem_write(self.keys, struct.pack("<5H", previous, held, edge, edge, 0))
        # The outer loop decrements the delay before the field and panel updates.
        delay = self.m.state + 0x124
        pending = self.m.read32(delay)
        expect("control delay", pending, int(tick == 2 and self.automatic))
        if pending:
            self.m.store(delay, pending - 1)

    def update_controls(self, tick):
        m = self.m
        writes = len(m.writes)
        self.next_pc = self.caller + 0x90
        m.cpu.reg_write(UC_ARM_REG_SP, STACK)
        with button_maps(m.cpu, m.addr, m.read32, m.store):
            self.run_to(0x98, 0x0217A6F8, self.panel)
        refresh = self.automatic and tick == 1
        self.palette_writes = list(range(GRAY_PALETTE, GRAY_PALETTE + 32)) if refresh else []
        expect("control update writes", m.writes[writes:], self.palette_writes)
        if refresh:
            expect("control palette", m.cpu.mem_read(GRAY_PALETTE, 32),
                   m.cpu.mem_read(m.addr["gTextGrayPalette"], 32))
        expect("saved cursor", m.read32(self.panel + 12), m.read32(m.selection) & 0xFFFF if self.automatic else self.cursor)
        expect("refresh delay", m.read32(m.state + 0x124), int(refresh))
        # The automatic panel retains the press target during the drag. The manual
        # panel reports only the current hit. Neither accepts release outside.
        target = tick in (12, 13, 14, 16, 20) or (self.automatic and tick in (21, 22))
        expect("control target", m.read32(self.panel + 0x74), 5 if target else 0xFFFFFFFF)
        if target:
            expect("control pressed", m.read32(self.panel + 0x80), int(tick <= 20))
        expect("placement toggle", m.read32(self.options), self.settings ^ (PLACEMENT if tick in (14, 15) else 0))

    def draw_timer(self, tick):
        m = self.m
        game = m.addr["gGameState"]
        state = m.addr["data_ov003_022943f8"]
        queue = m.addr["data_ov003_0229a360"]
        guard = m.addr["data_ov003_0228fa60"]
        initial = (9, 0, 0, 0, 0, 0, 0, 0)
        if self.clock:
            initial = (9, 0, 1, 1, self.clock.remaining(tick), 10800, 10800, 0)
        expect("clock at draw", tuple(m.read32(a) for a in (guard, game + 0x38, game + 0xB80,
               game + 0xBB4, game + 0xBB8, state + 0x12C, state + 0x130, state + 0x154)), initial)
        expect("timer queue", (m.read32(queue + 8), m.read32(queue + 12)), (0, int(tick < 50)))
        self.queries.clear()
        calls = []
        changes = {}
        self.timers = []
        if self.clock:
            self.timers = timer_sprites(self.clock.remaining(tick), 10800, 10800, 1, 0, None, 0)
        elif self.probe.timer:
            limit, left, right = TIMES[tick % len(TIMES)]
            mode = 2 if tick % 16 == 12 else 1
            changes = {
                game + 0x38: tick, game + 0xBB4: 1, game + 0xBB8: limit, game + 0xB80: mode,
                state + 0x12C: left, state + 0x130: right, state + 0x154: 1,
                self.effect + 0xCE8: 3 if tick & 2 else 0,
            }
            self.timers = timer_sprites(limit, left, right, mode, 0x400 if tick & 2 else 0,
                                        None if tick == 50 else 0, tick)
        if self.clock or self.probe.timer:
            for player in (self.viewer, self.viewer ^ 1):
                calls.append(("player", player))
                if tick == 50:
                    # The live poll clears the highlight as soon as the queue becomes idle.
                    calls.append(("poll", 54))
                    if player != self.viewer or not self.playback:
                        calls.append(("poll", 55))
        self.start()
        with temporary_words(m, changes):
            self.run_to(0x15C, 0x0216E41C, m.field)
            expect("left highlight", m.read32(state + 0x154), int(self.probe.timer and tick < 50))
        expect(f"timer queries {tick}", self.queries, calls)
        expect(f"timer sprites {tick}", m.managers.sprites[1], self.timers)

    def draw_effect(self):
        self.run_to(0x164, 0x021688DC, self.effect)

    def draw_controls(self, tick):
        m = self.m
        previous = m.read32(self.options)
        expect("placement option", bool(self.settings & PLACEMENT), not self.automatic)
        expect("initial control panel", m.read32(self.panel), int(self.automatic))
        alternate = self.automatic ^ self.probe.invert_panel
        pressed = tick in (12, 13, 14, 16, 20)
        selected = pressed or (bool(previous & PLACEMENT) ^ self.probe.invert_option)
        self.draws.clear()
        self.calls.clear()
        self.changes.clear()
        image = m.cpu.mem_read(BG0, 0x840)
        writes = len(m.writes)
        self.run_to(0x16C, 0x0215DA58, m.dialogue.owner)
        expect("idle dialogue writes", m.writes[writes:], [])
        changes = {self.panel: int(alternate), self.options: previous ^ (PLACEMENT if self.probe.invert_option else 0)}
        with temporary_words(m, changes), button_maps(m.cpu, m.addr, m.read32, m.store):
            self.run_to(0x174, 0x0217B758, self.panel)
        calls, stores = control_tiles(tick, selected, alternate, self.selected)
        self.selected = selected
        draws = [(2, 0), (0, 0)] if alternate else [(0, 1)] if tick >= 9 else []
        expect("BG0 draw calls", self.draws, draws + [(3, 1)])
        state = m.addr["data_ov003_02296de0"]
        expect("delay and selection", (m.read32(state + 4), m.read32(state + 8)),
               (0 if alternate else min(tick + 1, 10), int(selected)))
        expect(f"controls {tick}", self.calls, calls)
        expect(f"transient writes {tick}", self.changes, stores)
        expected = []
        for offset, size, value, _ in stores:
            struct.pack_into("<H", image, offset, value)
            expected.extend(range(BG0 + offset, BG0 + offset + size))
        expect(f"all writes {tick}", m.writes[writes:], expected)
        if m.cpu.mem_read(BG0, len(image)) != image:
            raise SystemExit(f"BG0 at {tick}")
        counts = struct.unpack("<7I", m.cpu.mem_read(self.panel + 0x2C, 28))
        expect("control frame counters", counts, (tick + 1,) * 7)

    def draw_field(self):
        self.run_to(0x17C, 0x0216E444, self.m.field)
