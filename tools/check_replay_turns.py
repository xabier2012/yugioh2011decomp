"""Record and replay five turns and list answers on linked images with Unicorn 2.1.4.

    python tools/check_replay_turns.py build/eur build/eur/shift-ov003

Drive the local controllers at input boundaries. The engine requests the
draws, phase changes and discards. A separate set of list controls enters
the constructor directly, without activating a card on the field.
"""

import argparse
import struct
from functools import partial
from pathlib import Path

from check_display_cells import expect
from check_replay_actions import START, Duel
from check_replay_decks import (
    Recorder,
    check_log,
    from_list,
    position,
    read_slots,
    restore,
)
from duel_state import query_state
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R9

LAST_TURN = 0x151E
WINDOW = 0x02374000
# Use actual NPC portraits and one-based selectors for the emulator.
PROFILE = struct.pack("<4I", *([0x80000007, 0x80000008] * 2)) + bytes(16) + bytes([1]) * 112 + bytes(20)


def actions(first):
    """Expected bytes for both players declining field inspection and choosing End."""
    log = bytearray()
    for turn in range(5):
        side = first ^ (turn & 1)
        player, opponent = side << 7, (side ^ 1) << 7
        if turn == 1:
            log.append(16 | player)
        pair = bytes([8 | player, 0, 8 | opponent, 0])
        log.extend(pair * 3)
        if turn == 4:
            log.extend((17 | player, 18))
            break
        log.extend((7 | player, 5, 8 | opponent, 0))
        log.extend(pair)
        if turn >= 2:
            # Hand index 4 in zone 11, packed with the player in bit 0.
            log.extend((1 | player, 11, 0x16 | side, 1))
    return log


class Turns(Duel):
    def __init__(self, root, cards, source, *, replay, life=None):
        super().__init__(root, cards, source, replay=replay, life=life)
        self.query = query_state(self.addr)
        # The remaining monsters in these two decks all pass the Last Turn filter.
        types = {x & 0x3FFF: x >> 33 & 31 for x, in struct.iter_unpack("<Q", cards["card_prop.bin"])}
        self.rows = [[c for c in pile[5:] if types[c & 0x3FFF] not in (13, 14)] for pile in self.piles]
        self.deal()
        self.clock = []
        self.phases = []
        self.changes = []
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, self.changed, begin=self.latch, end=self.guard + 3)

    def changed(self, cpu, access, addr, size, value, data):
        expect("clock word", size, 4)
        self.changes.append((self.updates, addr, value, cpu.reg_read(UC_ARM_REG_PC)))

    def step(self, end=False):
        super().step(end)
        for event in self.events:
            if event[0] == 65:
                self.clock.append((self.updates, *event[1:]))
            if event[0] == 5:
                self.phases.append(event[1:])

    def check_turns(self, *, replay):
        first = self.first
        expected = [(first ^ (turn & 1), phase, 0) for turn in range(5)
                    for phase in ((0, 1, 2, 5) if turn < 4 else (0, 1, 2))]
        expect("phase order", self.phases, expected)
        advances = (83, 143, 212, 281) if replay else (87, 149, 221, 293)
        turn_update = self.addr["func_ov003_021c102c"] + 0x28
        notice = self.addr["func_ov003_021c18b4"]
        changes = [] if replay else [
            (24, self.latch, 1, self.addr["func_ov003_0219cee0"] + 0x20),
            (25, self.guard, 0, self.stage + 0xD0),
            (26, self.guard, 0, notice + 0x28),
        ]
        for number, update in enumerate(advances, 1):
            changes.append((update, self.duel + 0x40, number, turn_update))
            if number == 1:
                changes.append((update + 2, self.guard, 0, notice + 0x36))
        expect("turn and guard writes", self.changes, changes)
        expect("messages", self.clock, [(85, 1, 397, 0), (283, 2, 398, 0)] if replay else
               [(26, 0, 396, 0), (89, 1, 397, 0), (295, 2, 398, 0)])
        for side, pile in enumerate(self.piles):
            drawn = 8 if side == first else 7
            player = self.players + side * 0xB3C
            counts = tuple(self.word(player + i) for i in (12, 16, 20))
            expect("hand, deck and graveyard", counts, (drawn - 1, len(pile) - drawn, 1))
            hand = struct.unpack(f"<{drawn - 1}I", self.cpu.mem_read(player + 0x124, 4 * (drawn - 1)))
            expect("remaining hand", list(hand), pile[:4] + pile[5:drawn])
        expect("winner and reason", (self.word(self.result + 0x30), self.word(self.result + 0x34)),
               (2 if first == self.side else 1, 13))


def capture(root, cards, slots, first):
    source = Recorder(root, cards)
    header, offset = source.header(slots, turn=first, profile=PROFILE)
    expect("action start", offset, START)
    m = Turns(root, cards, source, replay=False)
    m.store(m.game + 0xBB4, 1)
    m.store(m.limit, 3)
    m.tick(2)
    m.tick(1, poll=True, request=True, accept=True)
    prompts = []
    while m.updates < 334:
        m.step()
        for event in m.events:
            if event[0] != 4:
                continue
            player = m.word(m.query + 0x74)
            kind = event[1]
            prompts.append((m.updates, player, kind))
            expect("pending input", (m.word(m.query + 0x4C), m.word(m.query + 0x54)), (kind, 1))
            if kind == 1:
                m.call("func_ov003_0224c28c", player, 13, 0, 12)
            elif kind == 8:
                m.call("func_ov003_0224c28c", player, 11, 4, 11)
            elif kind == 2 and m.word(m.duel + 0x40) < 4:
                m.call("func_ov003_0224c4cc", 5)
            else:
                expect("surrender at Main Phase 1", (kind, player, m.updates), (2, first, 334))
                m.call("func_ov003_0224c4f4")
                m.call("func_ov003_0219cf38", player)
    m.finish(first)
    m.check_turns(replay=False)
    other = first ^ 1
    expect("local inputs", prompts, [
        (33, first, 1), (66, first, 2), (95, other, 1), (128, other, 2),
        (156, first, 1), (189, first, 2), (208, first, 8),
        (228, other, 1), (261, other, 2), (280, other, 8), (301, first, 1), (334, first, 2),
    ])
    log = actions(first)
    struct.pack_into("<HH", header, 0x220, 8000, 8000)
    header[START:START + len(log)] = log
    position(m, START + 103, 51)
    expect("actions written", len(m.writers), 51)
    expect("no playback", m.requests, [])
    check_log(m, header)
    return bytes(m.cpu.mem_read(m.log, START + len(log))), m.word(m.duel + 0x40)


def replay(source, slots, record, *, root, cards):
    restore(source, slots, record)
    expect("fifth turn", source.word(source.log + 0x234), 4)
    check_log(source, record + b"\x69" + b"\xA5" * 4)
    m = Turns(root, cards, source, replay=True)
    first = m.first
    expect("restored actions", record[START:], actions(first))
    requests = []
    # Requests are relative to the Draw Phase banner. A notice adds one
    # update between the mode 16 peek and the banner on turns 2 and 5.
    for turn, banner in enumerate((27, 87, 146, 215, 285)):
        player = first ^ (turn & 1)
        requests.append((banner - (3 if turn in (1, 4) else 2), player, 16))
        for delta in (8, 14, 25):
            requests.extend(((banner + delta, player, 8), (banner + delta + 2, player ^ 1, 8)))
        requests.append((banner + 36, player, 1))
        if turn < 4:
            requests.extend(((banner + 40, player ^ 1, 8), (banner + 47, player, 8), (banner + 49, player ^ 1, 8)))
            if turn >= 2:
                requests.append((banner + 54, player, 1))
    for tick in range(25, 329):
        m.step(end=tick == 328)
        if tick == 84:
            # The replay did not expire a clock. Action 16 alone queues 9.
            expect("guard before extra turns", (m.word(m.latch), m.word(m.guard)), (0, 0xFFFF))
            position(m, START + 21, 11)
        if tick == 282:
            position(m, START + 89, 43)
            expect("sudden death guard", (m.word(m.duel + 0x40), m.word(m.guard)), (4, 0))
    m.check_turns(replay=True)
    expect("request order", m.requests, requests)
    other = first ^ 1
    expect("writer callbacks", m.writers, [
        (63, 7, first), (85, 16, other), (123, 7, other), (182, 7, first), (200, 1, first),
        (251, 7, other), (269, 1, other), (322, 17, first), (325, 18, 0),
    ])
    position(m, START + 102, 50)
    check_log(m, m.initial)


# These enter a list request directly, independently of the timed duel.
# Kind 6 with this filter comes from 0x02256DD8. Reuse its candidate
# builder for the other list shapes to isolate the replay protocol.
LISTS = ((6, (3,)), (38, (3, 7, 5)), (38, ()), (76, (LAST_TURN,)))


def open_list(m, kind, player, replay):
    m.events.clear()
    m.call("Duel_RequestTargetSelection", player, kind, LAST_TURN, 0, limit=3000000)
    expect("list notification", m.events, [] if replay else [(55, player, kind, 0)])
    check_list(m, kind, player)


def check_list(m, kind, player):
    expect("list request", (m.word(m.query + 0x2C), m.word(m.query + 0x30)), (kind + 15, player))
    info = m.addr["gDuelTargetList"]
    rows = m.rows[player]
    expect("candidate header", struct.unpack("<4H", m.cpu.mem_read(info, 8)), (player, kind, 0, len(rows)))
    expect("ordered list", m.cpu.mem_read(info + 12, 4 * len(rows)), struct.pack(f"<{len(rows)}I", *rows))
    expect("selection limit", m.call("Duel_GetTargetSelectionLimit"), len(rows) if kind == 38 else 1)


def confirm(m, kind, choices):
    # Supply the visible rows and the user's cursor, not the answer word.
    m.cpu.mem_write(WINDOW, bytes(1024))
    m.store(WINDOW + 4, -kind)
    m.store(WINDOW + 0x78, WINDOW + 0x200)
    m.store(WINDOW + 0x80, WINDOW + 0x300)
    for index, choice in enumerate(choices):
        m.store(WINDOW + (0x300 if kind == 76 else 0x200) + 4 * index, choice)
        m.store(WINDOW + 0x20, index)
        if kind == 38:
            # From the unchecked-row branch through the selection-rank store.
            start = m.addr["func_ov003_02159f1c"] + 0x20F0
            m.cpu.reg_write(UC_ARM_REG_R9, WINDOW)
            m.run_arm(start, start + 40)
    m.call("func_ov003_0215c0c4", WINDOW, thumb=False)
    expect("window closed", m.word(WINDOW + 4), 0)


def answer(m, kind, choices):
    expected = LAST_TURN if kind == 76 else len(choices)
    expect("closed query and answer", (m.word(m.query + 0x2C), m.word(m.query + 0x34)), (0, expected))
    if kind == 76:
        return
    if kind == 6:
        rows = m.addr["data_ov003_02299458"]
        expect("selected card", m.call("Duel_GetSelectedTarget"), rows + choices[0] * 4)
    for row in range(len(m.rows[m.first])):
        rank = choices.index(row) + 1 if row in choices else 0
        expect("selection rank", m.call("func_ov003_0219c8b8", row), rank)
        if rank:
            expect("rank lookup", m.call("func_ov003_0219c908", rank), row)


def lists(root, cards, slots, first):
    source = Recorder(root, cards)
    header, _ = source.header(slots, turn=first, profile=PROFILE)
    live = Turns(root, cards, source, replay=False)
    for kind, choices in LISTS:
        open_list(live, kind, first, False)
        confirm(live, kind, choices)
        expect("live poll", live.call("func_ov003_0219af00"), 0)
        answer(live, kind, choices)
    bit = first << 7
    log = bytes([9 | bit, 3, 10 | bit, 3, 11 | bit, 7, 12 | bit, 5, 6 | bit, 13 | bit, 0x1E, 0x15])
    struct.pack_into("<HH", header, 0x220, 8000, 8000)
    header[START:START + len(log)] = log
    position(live, START + 12, 6)
    check_log(live, header)

    # Read the engine's bytes in a fresh setup. This standalone list
    # sequence is not stored as a playable cartridge entry.
    record = bytes(live.cpu.mem_read(live.log, START + len(log)))
    source.cpu.mem_write(source.log, record)
    source.store(source.config + 0x80, 13)
    restore(source, slots, record)
    m = Turns(root, cards, source, replay=True)
    # A request for the other player closes without consuming the action.
    open_list(m, 6, first ^ 1, True)
    expect("wrong player", m.call("func_ov003_0219af00"), 0)
    position(m, START, 0)
    expect("other list closed", m.word(m.query + 0x2C), 0)
    expect("wrong player request", m.requests, [(24, first ^ 1, 9)])
    offset = count = 0
    for kind, choices in LISTS:
        open_list(m, kind, first, True)
        for i in range(max(1, len(choices))):
            pending = int(i + 1 < len(choices))
            expect("poll result", m.call("func_ov003_0219af00"), pending)
            expect("reader", m.requests[-1], (24, first, 9))
            offset += 3 if kind == 76 else 2 if choices else 1
            count += 1
            position(m, START + offset, count)
            if pending:
                expect("unfinished list", (m.word(m.query + 0x2C), m.word(m.query + 0x34)), (53, i + 1))
        answer(m, kind, choices)
    expect("one poll per action plus mismatch", (len(m.requests), m.writers), (7, []))
    open_list(m, 6, first, True)
    expect("zero retries", m.call("func_ov003_0219af00"), 1)
    expect("list still open", m.word(m.query + 0x2C), 21)
    position(m, START + 12, 6)
    check_log(m, m.initial)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    cards, files, archives, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    slots = slots[:2]
    for root in args.links:
        for first in (0, 1):
            lists(root, cards, slots, first)
            record, turn = capture(root, cards, slots, first)
            play = partial(replay, root=root, cards=cards)
            from_list(root, cards, files, archives, slots, record, turn=turn, play=play)
        print(f"{root} OK: 2 five-turn records, 2 cartridge replays, 396/397/398, "
              "4 discards and 8 list answers")


if __name__ == "__main__":
    main()
