"""Follow the five linked draw calls around command 44 in the hand preview replay."""

import struct
from contextlib import contextmanager
from typing import NamedTuple

from check_display_cells import ARGS, STACK, expect
from check_lesson import button_maps, overlay
from check_lesson_oam import TIMES, timer_sprites
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

BG0 = 0x06031000
PLACEMENT = 1 << 13


class SummonProbe(NamedTuple):
    timer: bool = False
    invert_option: bool = False
    invert_panel: bool = False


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


def control_tiles(tick, selected, alternate):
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
        if selected:
            calls.append((3, 1))
            for y, first in enumerate((0x70AF, 0x70B2, 0x70BE), 1):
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
        for address in (0x0216E41C, 0x021688DC, 0x0215DA58, 0x0217B758, 0x0216E444):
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

    def draw_timer(self, tick):
        m = self.m
        game = m.addr["gGameState"]
        state = m.addr["data_ov003_022943f8"]
        queue = m.addr["data_ov003_0229a360"]
        guard = m.addr["data_ov003_0228fa60"]
        expect("clock initial", tuple(m.read32(a) for a in (guard, game + 0x38, game + 0xB80,
               game + 0xBB4, game + 0xBB8, state + 0x12C, state + 0x130, state + 0x154)),
               (9, 0, 0, 0, 0, 0, 0, 0))
        expect("timer queue", (m.read32(queue + 8), m.read32(queue + 12)), (0, int(tick < 50)))
        self.queries.clear()
        calls = []
        changes = {}
        self.timers = []
        if self.probe.timer:
            limit, left, right = TIMES[tick % len(TIMES)]
            mode = 2 if tick % 16 == 12 else 1
            changes = {
                game + 0x38: tick, game + 0xBB4: 1, game + 0xBB8: limit, game + 0xB80: mode,
                state + 0x12C: left, state + 0x130: right, state + 0x154: 1,
                self.effect + 0xCE8: 3 if tick & 2 else 0,
            }
            self.timers = timer_sprites(limit, left, right, mode, 0x400 if tick & 2 else 0,
                                        None if tick == 50 else 0, tick)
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
        expect("placement option", bool(previous & PLACEMENT), not self.automatic)
        expect("initial control panel", m.read32(self.panel), int(self.automatic))
        alternate = self.automatic ^ self.probe.invert_panel
        selected = (not self.automatic) ^ self.probe.invert_option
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
        calls, stores = control_tiles(tick, selected, alternate)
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
