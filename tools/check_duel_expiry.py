"""Exercise overlay 3's duel setup and overall clock through the original ARM callers."""

import argparse
import struct
from pathlib import Path
from typing import NamedTuple

from check_display_cells import ARGS, STACK, Machine, expect
from duel_state import turn_state
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R6,
    UC_ARM_REG_R8,
    UC_ARM_REG_SP,
)

NOTIFY = "func_ov003_0219c99c"
POLL = "func_ov003_0219efcc"
REQUEST = "func_ov003_0219cee0"
PLAYER = "func_ov003_021bad9c"


class Setup(NamedTuple):
    mode: int
    paired: int
    flag: int
    extra_commands: bool
    guarded: bool
    extra_decks: int


class DuelClock(Machine):
    def __init__(self, root):
        super().__init__(root, hooks=[NOTIFY, POLL, REQUEST, PLAYER])
        self.game = self.addr["gGameState"]
        self.state = self.addr["data_ov003_022943f8"]
        self.duel = turn_state(self.addr)
        self.setup = self.addr["data_ov003_02299114"]
        self.modes = self.addr["data_ov003_0229911c"]
        self.queue = self.addr["data_ov003_0229a360"]
        self.pending = self.addr["data_ov003_02298e58"]
        self.limit = self.game + 0xBB8
        self.latch = self.duel + 0x3C
        self.guard = self.duel + 0x44
        self.counter = self.state + 0x124
        expect("clock guard alias", self.guard, self.addr["data_ov003_0229dc94"] + 0xC4)
        self.ticks = 0
        self.writes = []
        for address in (self.limit, self.counter, self.latch):
            self.cpu.hook_add(UC_HOOK_MEM_WRITE, self.record, begin=address, end=address + 3)

    def word(self, address):
        return int.from_bytes(self.cpu.mem_read(address, 4), "little")

    def store(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))

    def record(self, cpu, access, addr, size, value, data):
        self.writes.append((addr, size, value & 0xFFFFFFFF))

    def hook(self, cpu, pc, size, name):
        if name == NOTIFY:
            # Skip display notifications during initialization. Keep the actual command writer.
            self.events.append(tuple(cpu.reg_read(reg) for reg in ARGS))
            cpu.reg_write(ARGS[0], 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        elif name == PLAYER:
            self.events.append((name, cpu.reg_read(ARGS[0])))
        else:
            self.events.append(name)

    def run_arm(self, start, end, *, limit=500000):
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.emu_start(start, end, count=limit)
        expect("caller return", self.cpu.reg_read(UC_ARM_REG_PC), end)
        expect("caller stack", self.cpu.reg_read(UC_ARM_REG_SP), STACK)

    def initialize(self, side, setup, *, expire=True, turn=None):
        mode, paired, flag = setup[:3]
        self.store(self.setup + 4, side)
        if turn is None:
            turn = side ^ int(mode in (3, 4))
        self.store(self.setup + 0x28, turn)
        self.store(self.game + 0xB80, mode)
        self.store(self.game + 0xBBC, paired)
        # Give the two players opposite flags so the wrong index selects a different path.
        self.cpu.mem_write(self.addr["gDuelSetup"] + 0x2D0, bytes(flag ^ side ^ i for i in range(2)))
        self.start_setup(side, turn, setup, expire=expire)

    def start_setup(self, side, turn, setup, *, expire, expected_limit=0):
        """Start the linked branch without overwriting an existing story setup."""
        self.side = side
        extra, guarded, extra_decks = setup[3:]
        self.cpu.reg_write(UC_ARM_REG_R6, self.setup)
        self.cpu.reg_write(UC_ARM_REG_R8, self.game)
        stage = self.addr["func_ov003_02144d40"]
        self.run_arm(stage + 0x688, stage + 0x894)  # 0x021453C8 through the setup branch.
        expect("initial notifications", self.events,
               [(kind, player, arg, 0) for kind, arg in ((15, 8000), (22, 13), (22, 12)) for player in (0, 1)])
        expect("turn and clock state", tuple(self.word(self.duel + i) for i in (0x34, 0x38, 0x3C, 0x44, 0x54, 0x5C)),
               (turn, turn, 0, 0xFFFF if guarded else 0, int(not guarded), extra_decks))
        expected = [(1, 0, 0, 0), (0x56 | turn << 15, 0xFFFF, 5, 0), (0x56 | (1 - turn) << 15, 0xFFFF, 5, 0)]
        if extra:
            expected.extend([(0x43, 0x4014, 0xD48, 0), (0x8043, 0x4015, 0xD48, 0), (0x13, 0xD48, 1, 0)])
        if not guarded:
            expected.append((9 | turn << 15, 3, 0, 0))
        expect("queued commands", (self.word(self.queue + 8), self.word(self.queue + 12)), (len(expected), 0))
        records = self.cpu.mem_read(self.addr["data_ov003_02299b68"], len(expected) * 8)
        expect("command order", list(struct.iter_unpack("<4H", records)), expected)
        clocks = (self.limit, self.game + 0xBB4, self.counter, self.pending, self.pending + 0x38, self.duel + 0x64)
        expect("initial clock", [self.word(a) for a in clocks], [expected_limit, 0, 0, 0, 0, 0])
        if not expire:
            return
        self.store(self.game + 0xBB4, 1)
        self.store(self.limit, 1)
        self.tick(1, poll=guarded, request=guarded, accept=guarded)
        self.tick(1, poll=guarded, request=guarded)  # A second tick must not set the latch again.

    def tick(self, remaining, *, poll=False, request=False, accept=False):
        self.ticks += 1
        self.events.clear()
        self.writes.clear()
        guard = self.word(self.guard)
        enabled = self.word(self.game + 0xBB4)
        events = [(PLAYER, self.side), (PLAYER, 1 - self.side)] if enabled else []
        stores = []
        start = self.word(self.limit)
        if enabled and 0 < start < 0x80000000:
            raw = start - 1 - self.word(self.game + 0x2C)
            stores.append((self.limit, 4, raw & 0xFFFFFFFF))
            if raw <= 1:
                stores.append((self.limit, 4, 1))
        if poll:
            events.append(POLL)
        if request:
            events.append(REQUEST)
            count = int.from_bytes(self.cpu.mem_read(self.counter, 4), "little", signed=True)
            stores.append((self.counter, 4, max(1, count)))
        latch = self.word(self.latch)
        if accept:
            stores.append((self.latch, 4, 1))
            latch = 1
        frame = self.addr["func_ov003_02145fc0"]
        self.cpu.reg_write(ARGS[0], 0)
        self.run_arm(frame + 0x1C, frame + 0x20)
        expect("clock calls", self.events, events)
        expect("clock stores", self.writes, stores)
        expect("remaining, guard and latch", (self.word(self.limit), self.word(self.guard), self.word(self.latch)),
               (remaining, guard, latch))

    def boundaries(self):
        # Vary one gate at a time after the default setup. Keep the busy queue intact.
        self.store(self.latch, 0)
        self.store(self.game + 0xBB4, 0)
        self.tick(1)
        self.store(self.game + 0xBB4, 1)
        for limit in (-1, 0):
            self.store(self.limit, limit)
            self.tick(limit & 0xFFFFFFFF)
        self.store(self.limit, 2)
        self.store(self.guard, 0x1FFFF)  # Only an exact 32-bit match enables the expiry poll.
        self.tick(1)
        self.store(self.guard, 0xFFFF)
        self.store(self.limit, 4)
        self.store(self.game + 0x2C, 1)
        self.tick(2)
        self.store(self.pending + 0x38, 1)
        self.tick(1, poll=True)
        self.store(self.pending + 0x38, 0)
        self.store(self.duel + 0x64, 1)
        self.store(self.modes + 4 * self.side, 2)
        self.tick(1, poll=True)
        self.store(self.duel + 0x64, 0)
        self.store(self.pending, 1)
        self.tick(1, poll=True, request=True)
        self.store(self.duel + 0x64, 1)
        self.store(self.modes + 4 * self.side, 0)
        self.store(self.modes + 4 * (1 - self.side), 2)
        self.store(self.counter, -1)
        self.tick(1, poll=True, request=True)
        self.store(self.pending, 0)
        self.store(self.counter, 7)
        self.tick(1, poll=True, request=True, accept=True)


def run(root):
    # Mode, +0xBBC, selected player's flag, extra commands, 0xFFFF guard and partner setup.
    cases = (
        Setup(1, 0, 0, False, True, 0), Setup(1, 1, 0, False, True, 1),
        Setup(2, 0, 0, False, False, 0), Setup(2, 0, 1, True, False, 0),
        Setup(3, 0, 0, True, True, 0), Setup(3, 1, 0, True, True, 1),
        Setup(4, 0, 0, True, True, 0), Setup(4, 1, 0, True, True, 1),
    )
    ticks = 0
    for side in (0, 1):
        for index, case in enumerate(cases):
            clock = DuelClock(root)
            clock.initialize(side, case)
            if not index:
                clock.boundaries()
            ticks += clock.ticks
    print(f"{root} duel expiry OK: {2 * len(cases)} setups, {ticks} ticks, both players")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    for link in parser.parse_args().roots:
        run(link)
