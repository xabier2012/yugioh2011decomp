"""Follow a controlled Last Turn activation request through the replay reader.

    python tools/check_last_turn.py build/eur build/eur/shift-ov003
    python tools/check_last_turn.py build/eur/mod --reverse-discards

Supply the packed effect after the deal. The linked resolver clears the hands,
registers the effect and asks for a monster. No trap is set on the field, so
the selected monster has no opponent. This is not a standalone save entry.
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, expect
from check_replay_actions import START
from check_replay_decks import Recorder, check_log, position, read_slots, restore
from check_replay_turns import (
    LAST_TURN,
    PROFILE,
    WINDOW,
    Turns,
    answer,
    check_list,
    confirm,
)
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

STRIDE = 0xB3C
GATE = "Duel_CheckLastTurnActivation"
HANDLER = "Duel_ResolveLastTurn"
REGISTER = "Duel_RegisterSlotEffect"
LIST = "Duel_RequestTargetSelection"
SELECT = "Duel_RequestTargetSummonPosition"


def instance(card):
    return (card >> 23 & 0x7F) * 2 + (card >> 14 & 1)


def expected_actions(first, row, slot):
    player, other = first << 7, (first ^ 1) << 7
    passes = bytes([8 | player, 0, 8 | other, 0])
    choice = bytes([9 | player, row, 3 | player, 11, slot << 4 | first])
    end = bytes([7 | player, 5, 8 | other, 0])
    return passes * 2 + choice + passes * 4 + end + passes + bytes([18])


def answer_prompt(m, yes, *, window=WINDOW):
    """Supply the cursor and the separate answer read at 0x0215C4A8."""
    m.cpu.mem_write(window, bytes(1024))
    m.store(window + 4, 3)
    m.store(window + 0x14, int(not yes))
    m.store(window + 0x20, int(yes))
    m.call("func_ov003_0215c0c4", window, thumb=False)
    expect("window answer", m.word(m.query + 0x34), int(yes))


def boundary_points(limit):
    """Cover both documented builds and the requested limit independently."""
    return sorted({lp + delta for lp in (1000, 1500, limit) for delta in (-1, 0, 1)})


def eligibility(m, limit=1000):
    """Test the callback separately. The packed request assumes prior validation."""
    adjust = m.addr["gDuelResponse"] + 12
    expect("LP adjustment", m.word(adjust), 0)
    for player in (m.first, m.first ^ 1):
        m.cpu.mem_write(WINDOW, struct.pack("<HBB8xH22x", LAST_TURN, player, 7, 3))
        table = m.call("func_ov003_0224a118", WINDOW)
        expect("second resolver pointer", m.word(m.addr["data_ov003_0226dcc0"] + 75 * 4), m.addr[HANDLER] + 1)
        expect("effect row", table, m.addr["data_ov003_0227e64c"] + 365 * 24)
        expect("CID and callbacks", struct.unpack("<6I", m.cpu.mem_read(table, 24)),
               (LAST_TURN, m.addr[HANDLER] + 1, m.addr["Duel_CheckLastTurnTarget"] + 1, m.addr[GATE] + 1, 0, 0))
        lp = m.players + player * STRIDE
        initial = m.word(lp)
        for points in boundary_points(limit):
            m.store(lp, points)
            for delta in (-1, 0, 1):
                m.store(adjust, delta)
                allowed = player != m.first and points + delta <= limit
                label = f"turn {m.first}, side {player}, {points} LP {delta:+d}"
                expect(f"callback at {label}", m.call(GATE, WINDOW, 0), 2 if allowed else 0)
                expect(f"dispatcher at {label}", m.call("Duel_CheckEffectActivation", WINDOW, 0), int(allowed))
        m.store(lp, initial)
        m.store(adjust, 0)


class LastTurn(Turns):
    def __init__(self, root, cards, source, *, replay, row, slot, reverse=False):
        super().__init__(root, cards, source, replay=replay)
        self.replay = replay
        self.reverse = reverse
        self.row, self.slot = row, slot
        self.card = self.rows[self.first][row]
        cid = self.card & 0x3FFF
        self.genre = cards["card_genre.bin"]
        self.offset = next(i * 8 for i, (prop,) in enumerate(struct.iter_unpack("<Q", cards["card_prop.bin"]))
                           if prop & 0x3FFF == cid)
        self.genre_reads = []
        self.entry = self.addr["data_ov003_0229a7fc"]
        self.effects = self.addr["data_ov003_0229a9fc"]
        self.dispatch = self.addr["gDuelEffectDispatch"]
        self.head = self.addr["gDuelState"] + 0x3E + 20 * 11 + STRIDE * self.first
        self.trace = []
        self.stages = []
        self.prompts = []

    def observe_call(self, cpu, pc, size, name):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        lr = cpu.reg_read(UC_ARM_REG_LR)
        if name == "File_ReadPart":
            path, dest, offset, length = args
            expect("genre file", cpu.mem_read(path, 20), b"bin2/CARD_Genre.bin\0")
            expect("selected card genre", (offset, length), (self.offset, 8))
            data = self.genre[offset:offset + length]
            expect("complete record", len(data), 8)
            cpu.mem_write(dest, data)
            self.genre_reads.append(self.updates)
            cpu.reg_write(UC_ARM_REG_PC, lr)
        elif name == HANDLER:
            expect("resolved callback", (args[0], lr), (self.entry, self.addr["func_ov003_0224aeb8"] + 0x4B))
            self.stages.append((self.updates, self.word(self.dispatch + 0x70)))
        elif name == GATE:
            expect("gate caller", lr, self.addr["Duel_CheckEffectActivation"] + 0x7F)
            self.trace.append((self.updates, name))
        elif name == REGISTER:
            if args[3] == LAST_TURN:
                self.trace.append((self.updates, name, args, self.word(cpu.reg_read(UC_ARM_REG_SP))))
        else:
            caller = self.addr["func_ov003_02256d4c"]
            expect("list or summon caller", lr, caller + (0x91 if name == LIST else 0xAF))
            self.trace.append((self.updates, name, args))
            if name == SELECT:
                expect("summon CID", self.word(cpu.reg_read(UC_ARM_REG_SP)), LAST_TURN << 16)

    def start_effect(self):
        side = self.first ^ 1
        expect("active player", self.word(self.duel + 0x34), self.first)
        expect("no active effect", (self.word(self.effects + 0x40), self.word(self.effects + 0x50)), (0, 0))
        expect("no registered effect", self.word(self.head) & 0xFFFF, 0)
        if not self.replay:
            eligibility(self)
            phase = self.dispatch + 0x70
            expect("initial stage", self.word(phase), 0)
            for stage, kind in ((0x7A, 0), (0x81, 0), (0x7B, 1), (0x7B, 2), (0x7B, 3), (0x7B, 255)):
                self.store(phase, stage)
                self.cpu.mem_write(WINDOW + 5, bytes([kind]))
                expect("inactive callback", self.call(HANDLER, WINDOW), 0)
                expect("no new command", self.word(self.queue + 8), 1)
                self.command(2, 0, 0, 0)
            # Probe the first stage on an empty field. Only bit zero blocks resolution.
            self.cpu.mem_write(WINDOW, struct.pack("<HBB8xH22x", LAST_TURN, side, 7, 3))
            field = self.players + 0x1678
            flags, kept = self.word(field), self.word(phase + 4)
            self.store(phase, 0x80)
            for value in (0, 1, 2, 0x80000000, 0xFFFFFFFF):
                self.store(field, value)
                self.store(phase + 4, 3)
                expect("field flag", self.call(HANDLER, WINDOW, 0), 0 if value & 1 else 0x7D)
                expect("kept slot", self.word(phase + 4), 3 if value & 1 else 16)
                self.command(2, 0, 0, 0)
            self.store(field, flags)
            self.store(phase + 4, kept)
            self.store(phase, 0)
        for name in (HANDLER, GATE, REGISTER, LIST, SELECT, "File_ReadPart"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.observe_call, name, begin=pc, end=pc)
        # Both recordings start at 8000 LP. Supply the same post-deal LP on playback.
        self.store(self.players + STRIDE * side, 1000)
        # Reproduce the packed arguments at 0x0224B154. Slot 7 and instance 3
        # describe the supplied source. The controller does not play it.
        packed = side << 31 | 7 << 16 | LAST_TURN
        expect("effect request", self.call("func_ov003_021d32a0", packed, 3, 0), 1)
        expect("active count", self.word(self.effects + 0x40), 1)
        expect("active entry", self.cpu.mem_read(self.entry, 36), struct.pack("<HBB8xH22x", LAST_TURN, side, 7, 3))
        position(self, START, 0)

    def advance(self, tick):
        while self.updates < tick:
            self.step()
            if self.word(self.query + 0x2C) == 3 and not self.replay:
                expect("response question", [e[:3] for e in self.events], [(54, 3, 1)])
                answer_prompt(self, False)
            for event in self.events:
                if event[0] == 4:
                    self.prompts.append((self.updates, event))
                    player, kind = self.word(self.query + 0x74), event[1]
                    expect("local prompt", (self.replay, player), (False, self.first))
                    if kind == 7:
                        self.call("func_ov003_0224c28c", player, self.slot, 0, 11)
                    elif kind == 1:
                        self.call("func_ov003_0224c28c", player, 13, 0, 12)
                    else:
                        expect("phase request", kind, 2)
                        self.call("func_ov003_0224c4cc", 5)
        expect("update", self.updates, tick)

    def resolve(self):
        side = self.first ^ 1
        for tick, event in ((28, (71, side, 0x8003, 3)), (29, (34, 0x4020 | side, LAST_TURN, 3)),
                            (33, (51, side, 7, 1)), (42, (52, side, 7, 1))):
            self.advance(tick)
            expect("source notice", self.events, [event])
        expect("current effect", self.word(self.effects + 0x50), self.entry)
        for n in range(10):
            player, index = self.first ^ int(self.reverse) ^ (n // 5), n % 5
            card = self.piles[player][index]
            self.advance(48 + 3 * n)
            expect("discard command", struct.unpack("<4H", self.cpu.mem_read(self.commands, 8)),
                   (62, (22 + player) | instance(card) << 6, 92 + player, 0))
            self.advance(50 + 3 * n)
            expect("discard in deal order", self.events,
                   [(26, instance(card), 22 + player, 0x401C + player + 64 * index)])
        for player, pile in enumerate(self.piles):
            base = self.players + STRIDE * player
            expect("empty hand", self.word(base + 12), 0)
            expect("graveyard", self.cpu.mem_read(base + 0x55C, 20), struct.pack("<5I", *pile[:5]))
        self.advance(79)
        self.command(53, 0x10B, LAST_TURN, 3)
        expect("deferred registration", self.word(self.head) & 0xFFFF, 0)
        expect("resolution stages", self.stages, [(45, 0x80), (46, 0x7D)] +
               [(48 + 3 * i, 0x7C) for i in range(11)] + [(79, 0x7B)])
        self.advance(80)
        expect("registered", self.word(self.head) & 0xFFFF, 1)
        record = self.addr["data_ov003_0229d33c"] + 10
        expect("effect record", struct.unpack("<5H", self.cpu.mem_read(record, 10)), (LAST_TURN, 1, 3, 0, 0))

    def choose(self):
        side = self.first
        self.advance(91)
        expect("start of turn", self.word(self.query + 0x10), 1)
        self.advance(92)
        expect("message", self.events, [] if self.replay else [(54, 0, 285, 0)])
        self.advance(93)
        expect("list", self.events, [] if self.replay else [(55, side, 6, 0)])
        check_list(self, 6, side)
        position(self, START + 8, 4)
        if not self.replay:
            confirm(self, 6, (self.row,))
        self.advance(94)
        answer(self, 6, (self.row,))
        expect("list consumed", self.word(self.query + 0x10), 4)
        position(self, START + 10, 5)

    def place(self):
        side, slot = self.first, self.slot
        tag = instance(self.card)
        self.advance(96)
        self.command(97, 0x8000 | tag, 0, 5)
        self.advance(97)
        expect("field query", (self.word(self.query + 0x4C), self.word(self.query + 0x60)), (7, tag))
        expect("field setup", self.events, [(68, side, 0x8000 | tag, 5), (9, 0, 0, 0)])
        self.advance(98)
        position(self, START + 13, 6)
        dest = 0x4000 | slot << 1 | side
        self.advance(99 - self.replay)
        self.command(44, dest, tag, 0)
        self.advance(100 - self.replay)
        deck = self.piles[side][5:]
        source = (26 + side) | deck.index(self.card) << 6
        expect("transfer from deck", self.events, [(26, 0x20000 | tag, source, dest)])
        self.advance(101 - self.replay)
        expect("placement", self.events, [(38, 0, 0, 0), (57, dest, tag, 0)])
        self.advance(102 - self.replay)
        self.command(53, 0x100 | slot, LAST_TURN, 0)
        self.advance(113 - self.replay)
        expect("no battle", self.word(self.query + 0x10), 9)
        self.command(54, 0x100 | slot, LAST_TURN, 1)
        self.advance(114 - self.replay)
        deck.remove(self.card)
        self.check_field(deck, 0)

    def check_field(self, deck, drawn):
        player = self.players + STRIDE * self.first
        field = bytearray(100)
        struct.pack_into("<5I", field, 20 * self.slot, self.card, 1, 1, 0, 0x448110)
        expect("selected monster and flags", self.cpu.mem_read(player + 0x34, 100), field)
        expect("empty opposing field", self.cpu.mem_read(self.players + STRIDE * (self.first ^ 1) + 0x34, 100),
               bytes(100))
        expect("hand and deck", (self.word(player + 12), self.word(player + 16)), (drawn, len(deck) - drawn))
        expect("next draw", self.word(player + 0x124), deck[0] if drawn else 0)
        remaining = deck[drawn:]
        expect("deck after selection", self.cpu.mem_read(player + 0x304, 140),
               struct.pack("<35I", *remaining, *([0] * (35 - len(remaining)))))

    def finish_effect(self):
        side, other = self.first, self.first ^ 1
        winner = 1 if side == self.side else 2
        end = 176 if self.replay else 179
        self.advance(end - 10)
        expect("phase order", self.phases, [(side, phase, 0) for phase in (0, 1, 2, 5)])
        self.advance(end - 9)
        expect("effect display", self.events, [(71, other, LAST_TURN, 0)])
        self.advance(end - 8)
        expect("source location", self.events, [(34, 32 | other, LAST_TURN, 0)])
        self.advance(end - 5)
        expect("result command", struct.unpack("<4H", self.cpu.mem_read(self.commands, 8)),
               (5 | self.side << 15, winner, 6 * other, 6 * side))
        for event in ((63, side, 6, 0), (2, winner, 6, 0), (54, 12, 0, 0)):
            self.step()
            expect("outcome", self.events, [event])
        self.step()
        self.step(end=True)
        expect("winner and reason", (self.word(self.result + 0x30), self.word(self.result + 0x34)), (winner, 6))
        deck = self.piles[side][5:]
        deck.remove(self.card)
        self.check_field(deck, 1)
        expect("callback order", self.trace, [
            (24, GATE),
            (80, REGISTER, (side, 11, 1, LAST_TURN), 3),
            (93, LIST, (side, 6, LAST_TURN, 0)),
            (94, SELECT, (side, self.addr["data_ov003_02299458"] + self.row * 4, 1, 0)),
            (103 - self.replay, REGISTER, (side, self.slot, 1, LAST_TURN), 0),
            (end - 6, REGISTER, (side, 11, 5, LAST_TURN), 0),
        ])
        expect("local inputs", self.prompts, [] if self.replay else [
            (98, (4, 7, instance(self.card), 0xFFFFFFFF)), (120, (4, 1, 0, 0xFFFFFFFF)), (153, (4, 2, 0, 0)),
        ])
        # CID 0x1C16 is the only selection in these runs with no genre reads.
        reads = [103, 106, 113, 116, 122, 137, 150, 160, 170] if self.replay else [
            104, 107, 114, 117, 124, 139, 152, 163, 173,
        ]
        expect("genre reads", self.genre_reads, [] if self.card & 0x3FFF == 0x1C16 else reads)
        if self.replay:
            expect("playback requests", self.requests, [
                (36, side, 8), (38, other, 8), (87, side, 8), (89, other, 8), (94, side, 9), (98, side, 1),
                (107, side, 8), (109, other, 8), (113, side, 16), (123, side, 8), (125, other, 8),
                (129, side, 8), (131, other, 8), (140, side, 8), (142, other, 8), (151, side, 1),
                (155, other, 8), (162, side, 8), (164, other, 8),
            ])
            expect("playback writer callbacks", self.writers, [(98, 3, side), (151, 7, side), (173, 18, 0)])
            # The outcome triggers the return callback without reading the final action.
            position(self, START + 37, 18)
            check_log(self, self.initial)
        else:
            expect("no playback requests during recording", self.requests, [])
            position(self, START + 38, 19)

    def run(self):
        self.start_effect()
        self.resolve()
        self.choose()
        self.place()
        self.finish_effect()


def run(root, cards, slots, first, row, slot, reverse=False):
    source = Recorder(root, cards)
    expected, _ = source.header(slots, turn=first, profile=PROFILE)
    m = LastTurn(root, cards, source, replay=False, row=row, slot=slot, reverse=reverse)
    m.run()
    struct.pack_into("<HH", expected, 0x220, 8000, 8000)
    expected[START:START + 38] = expected_actions(first, row, slot)
    check_log(m, expected)
    data = bytes(m.cpu.mem_read(m.log, START + 38))
    source.cpu.mem_write(source.log, data)
    source.store(source.config + 0x80, 13)
    restore(source, slots, data)
    LastTurn(root, cards, source, replay=True, row=row, slot=slot, reverse=reverse).run()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--reverse-discards", action="store_true", help="expect the inactive player to discard first")
    args = parser.parse_args()
    cards, _, _, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        for first in (0, 1):
            for row, slot in ((0, 0), (1, 1), (2, 2), (3, 3), (3, 4), (0, 4)):
                run(root, cards, slots[:2], first, row, slot, args.reverse_discards)
        order = "inactive" if args.reverse_discards else "active"
        print(f"{root} OK: 12 Last Turn records and replays, 10 discards, {order} side first, 38 bytes and reason 6 each")


if __name__ == "__main__":
    main()
