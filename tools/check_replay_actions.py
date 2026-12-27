"""Follow the opening duel through the first replay requests with Unicorn 2.1.4.

    python tools/check_replay_actions.py build/eur build/eur/shift-ov003

Use the linked writer and save/list path. Transfer the setup snapshot to
a fresh engine, leaving graphics and the player's surrender input outside.
"""

import argparse
import struct
from functools import partial
from pathlib import Path

from check_display_cells import ARGS, expect
from check_duel_opening import MODE, Opening, shuffled
from check_replay_decks import (
    Recorder,
    check_log,
    from_list,
    position,
    read_slots,
    restore,
)
from duel_state import query_state
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R11,
)

START = 0x30C  # Two packed decks and three bytes of padding.
GUARD = b"\x69\x69" + b"\xA5" * 4


class Duel(Opening):
    def __init__(self, root, cards, source, *, replay, stream=None, life=None):
        super().__init__(root, cards)
        self.log = self.addr["data_020b6d90"]
        self.result = self.addr["data_ov003_02299414"]
        read = source.cpu.mem_read
        self.first = source.word(source.setup + 0x28)
        seed, side = struct.unpack("<2I", read(source.setup, 8))
        # Both live recordings and replays opened from Records have a verified header.
        recorded_seed = source.word(source.log + 0x218)
        expect("initial setup", (seed, side, self.first), (recorded_seed, 1, source.word(source.game + 0xF88)))
        expect("mode and phase", (source.word(source.config + 0x80), source.word(source.config + 0x84)),
               (1, 17 if replay else 0))
        expect("player flags", read(source.config + 0x2D0, 2), b"\0\1")
        position(source, START, 0)
        decks = [bytes(read(source.config + 0x48C + i * 192, 192)) for i in range(2)]
        for i, deck in enumerate(decks):
            self.cpu.mem_write(self.setup + 0x2C + i * 192, deck)
        self.store(self.setup, seed)
        self.store(self.game + 0xB84, source.word(source.config + 0x84))
        self.store(self.game + 0x1C74, self.log)
        self.store(self.game + 0x1C78, self.log + START)
        # Transfer the whole buffer, including padding and the guard after the list copy.
        self.cpu.mem_write(self.log, bytes(read(source.log, 0xEFC)))
        if stream is not None:
            self.cpu.mem_write(self.log + START, stream)
            if life is not None:
                self.cpu.mem_write(self.log + 0x220, struct.pack("<HH", *life))
        self.initial = self.cpu.mem_read(self.log, 0xEFC)
        self.initialize(side, MODE._replace(flag=side), turn=self.first, expire=False)
        final, self.piles = shuffled(decks, self.first, seed)
        expect("post-shuffle seed", self.word(self.duel + 0x28), final)

        # Continue from the end of initialize, with the log cursor and LP override pointers.
        self.cpu.reg_write(UC_ARM_REG_R4, self.game + 0x1C78)
        self.cpu.reg_write(UC_ARM_REG_R5, self.game + 0x12AA)
        self.cpu.reg_write(UC_ARM_REG_R11, 0)
        stage = self.addr["func_ov003_02144d40"]
        # A live duel consumes the nonzero story LP halfwords once.
        # With an intact recording the reader must get both values from the log.
        if life and not replay:
            override = self.addr["gStorySave"] + 0x2E
            points = tuple(lp if lp != 8000 else 0 for lp in life)
            self.cpu.mem_write(override, struct.pack("<hh", *points))
            before = len(self.events)
        self.run_arm(stage + 0x894, stage + 0x968)
        if life and not replay:
            expect("consumed story LP", self.cpu.mem_read(override, 4), bytes(4))
            expect("LP notifications", self.events[before:], [(15, i, lp, 0) for i, lp in enumerate(points) if lp])
        expect("controllers", [self.word(self.modes + i * 4) for i in range(4)], [4 if replay else 0] * 4)
        expected = life or (8000, 8000)
        expect("initial LP", tuple(self.word(self.players + i * 0xB3C) for i in range(2)), expected)
        expect("log LP", self.cpu.mem_read(self.log + 0x220, 4), struct.pack("<HH", *expected))
        self.reads, self.requests, self.writers = [], [], []
        for name in ("0219e684", "0219e59c"):
            pc = self.addr["func_ov003_" + name]
            self.cpu.hook_add(UC_HOOK_CODE, self.observe_action, name, begin=pc, end=pc)
        access = UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE if replay else UC_HOOK_MEM_READ
        self.cpu.hook_add(access, self.observe_log, begin=self.log, end=self.log + 0xEFB)

    def observe_action(self, cpu, pc, size, name):
        a, b = (cpu.reg_read(reg) for reg in ARGS[:2])
        if name == "0219e684":
            if b == 16:
                caller = self.addr["func_ov003_022567a8"]
                expect("stage zero caller", cpu.reg_read(UC_ARM_REG_LR), caller + 0x9F)
            self.requests.append((self.updates, a, b))
        else:
            self.writers.append((self.updates, a, b))

    def observe_log(self, cpu, access, addr, size, value, data):
        self.reads.append((self.updates, access, addr - self.log - START, size))

    def step(self, end=False):
        self.events.clear()
        self.updates += 1
        self.run_arm(self.frame + 0xE8, self.frame + 0x114, limit=3000000)
        expect(f"update {self.updates}", self.cpu.reg_read(ARGS[0]), int(end))

    def deal(self):
        for _ in range(24):
            self.step()
        self.drawn = [5, 5]
        self.hands()
        self.command(2, 0, 0, 0)
        position(self, START, 0)
        expect("no early action", (self.requests, self.writers, self.reads), ([], [], []))

    def finish(self, player):
        winner = 2 if player == self.side else 1
        expect("pending surrender", (self.word(self.duel + 0x30), self.word(self.queue + 8)), (1, 1))
        expect("surrender command", struct.unpack("<4H", self.cpu.mem_read(self.commands, 8)),
               (0x22 | player << 15, 13, 0, 0))
        for i in range(1, 9):
            self.step(end=i == 8)
            if i == 1:
                expect("lost LP", self.events, [(15, player, 0, 0)])
            elif i == 5:
                expect("winner notification", self.events, [(2, winner, 13, 0)])
            elif i == 6:
                expect("return notification", self.events, [(54, 12, 0, 0)])
        expect("result", (self.word(self.result + 0x30), self.word(self.result + 0x34)), (winner, 13))


def capture(root, cards, slots, first):
    source = Recorder(root, cards)
    header, offset = source.header(slots, turn=first)
    expect("first action", offset, START)
    m = Duel(root, cards, source, replay=False)
    m.deal()
    m.call("func_ov003_0219cf38", first)
    m.step()
    m.finish(first)
    expect("recording calls", m.writers, [(26, 17, first), (30, 18, 0)])
    expect("no playback request", m.requests, [])
    expect("writer halfword reads", m.reads, [(26, UC_MEM_READ, 0, 2), (30, UC_MEM_READ, 0, 2)])
    position(m, START + 2, 2)
    struct.pack_into("<HH", header, 0x220, 8000, 8000)
    header[START:START + 2] = bytes([0x11 | first << 7, 0x12])
    check_log(m, header[:START + 8])
    return bytes(m.cpu.mem_read(m.log, START + 2))


def ending(make, first):
    # The reader uses the requesting player even if bit 7 disagrees.
    for mismatch in (False, True):
        m = make(stream=bytes([0x11 | (first ^ 1) << 7]), life=(4300, 7500)) if mismatch else make()
        m.deal()
        m.step()
        m.finish(first)
        expect("mode 16 surrender", m.requests, [(25, first, 16)])
        expect("surrender and end", m.writers, [(26, 17, first), (30, 18, 0)])
        # The byte peek and the halfword fetched by the copy both start
        # at the surrender. Only one byte is consumed, even on the last update.
        expect("last action reads", m.reads, [(25, UC_MEM_READ, 0, 1), (25, UC_MEM_READ, 0, 2)])
        position(m, START + 1, 1)
        check_log(m, m.initial)


def stalled(make, first):
    for missing in (False, True):
        m = make(stream=b"\0")
        m.deal()
        if missing:
            m.store(m.game + 0x1C78, 0)
        for _ in range(6):
            m.step()
        expect("stage retries", m.requests, [(i, first, 16) for i in range(25, 31)])
        expect("no consumption", m.reads, [] if missing else [(i, UC_MEM_READ, 0, 1) for i in range(25, 31)])
        expect("still pending", (m.word(m.duel + 0x74), m.word(m.duel + 0x78), m.writers), (0, 1, []))
        expect("cursor", m.word(m.game + 0x1C78), 0 if missing else m.log + START)
        expect("counter", m.word(m.state + 0x1A0), 0)


def phase(make, first):
    other = first ^ 1
    requests = [(25, first, 16), (35, first, 8), (37, other, 8), (41, first, 8),
                (43, other, 8), (52, first, 8), (54, other, 8), (63, first, 1)]
    peeks = [(i, UC_MEM_READ, 0, 1) for i, _, _ in requests]
    # The loaded record ends after two action bytes. Change only the
    # in-memory copy, including the two bytes of list alignment padding.
    for action, slot, pad in ((0x12, 5, 0x11), (0x92, 5, 0x11), (0x69, 5, 0x11),
                              (7 | first << 7, 5, 0x69), (7 | first << 7, 5, 0x11 | other << 7)):
        m = make(stream=bytes([action, slot, pad, 0x12]))
        m.deal()
        while m.updates < 63:
            m.step()
        expect("first phase requests", m.requests, requests)
        expect("record length", m.word(m.log), START + 2)
        if action & 0x7F != 7:
            position(m, START, 0)
            expect("peek only", (m.reads, m.writers), (peeks, []))
            continue
        position(m, START + 2, 1)
        query = query_state(m.addr)
        expect("phase result", (m.word(query + 0x6C), m.word(query + 0x74)), (18, first))
        while m.updates < 67:
            m.step()
        reads = peeks + [(63, UC_MEM_READ, 0, 2), (67, UC_MEM_READ, 2, 1)]
        writers = [(63, 7, first)]
        surrender = pad != 0x69
        if surrender:
            m.finish(other)
            reads.append((67, UC_MEM_READ, 2, 2))
            writers.extend([(68, 17, other), (72, 18, 0)])
        expect("request at declared end", m.requests, requests + [(67, other, 8)])
        expect("padding access", (m.reads, m.writers), (reads, writers))
        position(m, START + 2 + surrender, 1 + surrender)
        check_log(m, m.initial)


def notices(make, first):
    # Hold the game counters constant except for the tested comparison.
    # A recorded 16 and the two independent clock tests can all queue 9.
    for byte, delta, flag, subcode in (
        (0x10 | first << 7, None, 0, 1), (0x10 | (first ^ 1) << 7, None, 0, 0),
        (0x12, 1, 0, 1), (0x12, 1, 1, 0), (0x12, 2, 0, 0),
        (0x12, 3, 0, 0), (0x12, 4, 0, 2), (0x12, 4, 1, 2), (0x12, 5, 0, 0),
    ):
        m = make(stream=bytes([byte]))
        m.deal()
        if delta is not None:
            m.store(m.duel + 0x40, 7)
            m.store(m.guard, 7 - delta)
            m.store(m.duel + 0x54, flag)
        m.step()
        consumed = int(delta is None and subcode == 1)
        expect("notice request", m.requests, [(25, first, 16)])
        expect("notice queue", m.word(m.queue + 8), int(bool(subcode)))
        if subcode:
            expect("notice command", struct.unpack("<4H", m.cpu.mem_read(m.commands, 8)),
                   (9 | first << 15, subcode, 0, 0))
            m.step()
            expect("notice", m.events, [(65, subcode, 396 + subcode, 0)])
            expect("guard", m.word(m.guard), 0xFFFFFFFF if consumed else 7 - delta)
        expect("notice writer", m.writers, [(26, 16, first)] if subcode == 1 else [])
        expect("notice log", m.reads, [(25, UC_MEM_READ, 0, size) for size in range(1, 2 + consumed)])
        position(m, START + consumed, consumed)
        check_log(m, m.initial)


def replay(source, slots, record, *, root, cards):
    restore(source, slots, record)
    check_log(source, record + GUARD)
    make = partial(Duel, root, cards, source, replay=True)
    first = record[9]
    ending(make, first)
    stalled(make, first)
    phase(make, first)
    notices(make, first)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    cards, files, archives, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        for first in (0, 1):
            record = capture(root, cards, slots[:2], first)
            from_list(root, cards, files, archives, slots[:2], record, play=partial(replay, root=root, cards=cards))
        print(f"{root} OK: 2 recorded endings, 2 cartridge loads, 4 surrenders, 4 stalls, "
              "10 phase and padding cases, 18 notice cases")


if __name__ == "__main__":
    main()
