"""Check Drop Off and Fiend Comedian on linked ARM builds with Unicorn.

    python tools/check_traps.py build/eur build/eur/shift-ov003
    python tools/check_traps.py build/eur/mod --reserve 1

Use the field controller to set both traps. Drop Off runs through the discard.
For Fiend Comedian, stage the pile sizes on turn two and stop before the toss.
Separate direct checks supply the source and field to test boundary conditions.
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, expect
from check_duel_opening import Opening
from check_last_turn import STRIDE, answer_prompt, instance
from check_last_turn_battle import TrapDuel, battle_slots
from check_replay_decks import Recorder, read_slots
from check_replay_turns import PROFILE, WINDOW
from unicorn import UC_HOOK_CODE

DROP_OFF, FIEND = 0x151C, 0x151D
WALL, KYCOO, VALLEY, CHIEF, FORTRESS = 0x1EB2, 0x1480, 0x159D, 0x158B, 0x1F5C
CALLBACKS = {
    DROP_OFF: ("Duel_CheckDropOffActivation", "func_ov003_02214dc0"),
    FIEND: ("Duel_CheckFiendComedianActivation", "func_ov003_02214de8"),
}


def check_row(m, cid, side):
    gate, handler = CALLBACKS[cid]
    m.cpu.mem_write(WINDOW, struct.pack("<HBB8xH22x", cid, side, 7, 3))
    row = m.call("func_ov003_0224a118", WINDOW)
    index = 363 if cid == DROP_OFF else 364
    expect("effect row", row, m.addr["data_ov003_0227e64c"] + index * 24)
    expect("CID and callbacks", struct.unpack("<6I", m.cpu.mem_read(row, 24)),
           (cid, m.addr[handler] + 1, 0, m.addr[gate] + 1, 0, 0))
    return gate


def check_drop_off(root, cards):
    m = Opening(root, cards)
    for side in (0, 1):
        gate = check_row(m, DROP_OFF, side)
        other = 1 - side
        player = m.players + other * STRIDE
        # Instance 255 uses both the high seven bits and the owner bit.
        m.cpu.mem_write(player + 0x124, struct.pack("<II", 0x151E | 127 << 23 | 1 << 14, 0x151E))
        for turn in (0, 1):
            m.store(m.players + 0x30B4, turn)
            for event in (26, 27, 28):
                m.cpu.mem_write(WINDOW + 4, bytes([event]))
                for flags in (0, 0x200, 0x400, 0x600):
                    for tag in (0, 1, 254, 255, 256, 511):
                        m.store(WINDOW + 0x20, tag | flags)
                        for count in (0, 1, 2):
                            m.store(player + 12, count)
                            valid = turn == other and event == 27 and flags == other << 9
                            allowed = valid and tag in (255, 0)[:count]
                            for func in (gate, "Duel_CheckEffectActivation"):
                                expect(f"{func} side {side}, turn {turn}, event {event}, "
                                       f"flags {flags}, tag {tag}, hand {count}", m.call(func, WINDOW, 0), int(allowed))


def check_fiend(root, cards, reserve):
    m = Opening(root, cards)
    trace = []

    def observe(cpu, pc, size, n):
        trace.append(tuple(cpu.reg_read(reg) for reg in ARGS[:n]))

    for name, n in (("Duel_CanBanishFromGraveyard", 2), ("Duel_CanSendDeckToGraveyard", 1)):
        pc = m.addr[name]
        m.cpu.hook_add(UC_HOOK_CODE, observe, n, begin=pc, end=pc)

    for side in (0, 1):
        check_fiend_side(m, side, reserve, trace)


def check_fiend_side(m, side, reserve, trace):
    other = 1 - side
    gate = check_row(m, FIEND, side)

    def probe(deck, grave, field=(), blocked=0):
        # Give the opposite sides decoy counts and clear the eleven field slots.
        for player in (0, 1):
            p = m.players + player * STRIDE
            m.store(p + 0x10, deck if player == side else 0)
            m.store(p + 0x14, grave if player == other else 70)
            m.cpu.mem_write(p + 0x34, bytes(11 * 20))
        for player, slot, cid, flags in field:
            z = m.players + player * STRIDE + 0x34 + slot * 20
            m.store(z, cid)
            m.store(z + 8, 1)
            m.store(z + 16, flags)
        allowed = grave != 0 and not blocked and deck >= grave + reserve
        sequence = [] if grave == 0 else [(side, other)]
        if grave and blocked != 1:
            sequence.append((side,))
        for func in (gate, "Duel_CheckEffectActivation"):
            trace.clear()
            case = f"{func} side {side}, deck {deck}, graveyard {grave}, field {field}"
            expect(case, m.call(func, WINDOW, 0), int(allowed))
            expect("filter calls " + case, trace, sequence)

    # The high values distinguish unsigned comparisons from signed ones.
    counts = (0, 1, 2, 39, 40, 41, 60, 0xFFFFFFFF)
    for turn in (0, 1):
        m.store(m.players + 0x30B4, turn)
        for deck in counts:
            for grave in counts:
                probe(deck, grave)
        for player in (side, other):
            for cid, slot, blocked in ((WALL, 5, 1), (KYCOO, 0, int(player == other)),
                                       (VALLEY, 10, 1), (CHIEF, 0, 0), (FORTRESS, 0, 2)):
                probe(4, 3, ((player, slot, cid, 0),), blocked)
                probe(4, 3, ((player, slot, cid, 2),))
            for chief in (side, other):
                probe(4, 3, ((player, 10, VALLEY, 0), (chief, 0, CHIEF, 0)), int(chief != other))
        probe(4, 3, ((other, 5, WALL, 0), (side, 0, FORTRESS, 0)), 1)


def seed(m, side, keep):
    # Move the tail into the same player's empty graveyard. Keep draw order.
    base = m.players + side * STRIDE
    pile = m.piles[side][5 + side:]
    expect("deck length", m.word(base + 16), len(pile))
    expect("remaining deck", m.cpu.mem_read(base + 0x304, 4 * len(pile)), struct.pack(f"<{len(pile)}I", *pile))
    expect("empty graveyard", m.word(base + 20), 0)
    n = len(pile) - keep
    if n:
        m.cpu.mem_write(base + 0x304 + 4 * keep, bytes(4 * n))
        m.cpu.mem_write(base + 0x55C, struct.pack(f"<{n}I", *pile[keep:]))
        m.store(base + 16, keep)
        m.store(base + 20, n)


def play(root, cards, slots, cid, *, deck=None, grave=None, reserve=0):
    source = Recorder(root, cards)
    source.header(slots, turn=1, profile=PROFILE)
    gate, handler = CALLBACKS[cid]
    m = TrapDuel(root, cards, source, replay=False, life=None, cid=cid, gate=gate, handler=handler)
    drop = cid == DROP_OFF
    allowed = drop or (grave > 0 and deck >= grave + reserve)
    sixth = m.piles[0][5]
    stop = 144 if allowed else 150
    while m.updates < stop:
        m.step()
        if m.updates == 135 and drop:
            expect("draw", m.events, [(26, instance(sixth), 26, 342)])
            response = m.addr["gDuelResponse"]
            expect("queued event", (m.word(response + 0x30), m.word(response + 0x38) & 255), (1, 27))
            expect("draw payload", m.word(response + 0x58) & 0x7FFF, 0x6800 | instance(sixth))
            expect("drawn card in hand", m.word(m.players + 0x124 + 20), sixth)
        if m.updates == 138:
            expect("trap availability", m.events, [(54, 3, 1, 3 if drop else int(allowed))])
            expect("defender prompt", (m.word(m.query + 0x2C), m.word(m.query + 0x30)), (3, 1))
        if m.word(m.query + 0x2C) == 3:
            answer_prompt(m, m.updates == 138 and allowed)
        for event in list(m.events):
            if event[0] == 4:
                m.respond(event[1])
            elif event == (6, 0, 0, 0):
                expect("start of second turn", m.updates, 125)
                m.check_turn()
                if not drop:
                    seed(m, 1, deck)
                    seed(m, 0, len(m.piles[0]) - 5 - grave)
    expect("turn change", m.changes_of_turn, 1)
    expect("eligibility tests", m.gate_calls, [138, 143 if allowed else 144])
    if not allowed:
        expect("no activation", m.registrations, [])
        expect("Standby Phase", m.events, [(5, 0, 1, 0)])
        expect("trap still set", m.word(m.players + STRIDE + 0xC0), m.trap)
        return
    expect("trap selected", m.inputs[-1], (141, 1, 4))
    expect("activation notice", m.events, [(75, 1, 7, 1)])
    expect("packed request", m.registrations, [
        (m.addr["func_ov003_0224b094"] + 0xC5, (0x80070000 | cid, instance(m.trap), 0)),
    ])
    if drop:
        while m.updates < 169:
            m.step()
            if m.word(m.query + 0x2C) == 3:
                answer_prompt(m, False)
        expect("discard", m.events, [(26, instance(sixth), 342, 16412)])
        expect("original hand", m.cpu.mem_read(m.players + 0x124, 20), struct.pack("<5I", *m.piles[0][:5]))
        expect("hand and graveyard", (m.word(m.players + 12), m.word(m.players + 20)), (5, 1))
        expect("discarded instance", instance(m.word(m.players + 0x55C)), instance(sixth))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--reserve", type=int, choices=(0, 1), default=0,
                        help="minimum cards left in the deck if Fiend Comedian sends cards")
    args = parser.parse_args()
    cards, _, archives, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    drop = battle_slots(cards, archives, slots, DROP_OFF)
    fiend = battle_slots(cards, archives, slots, FIEND)
    for root in args.links:
        check_drop_off(root, cards)
        check_fiend(root, cards, args.reserve)
        play(root, cards, drop, DROP_OFF)
        for deck, grave in ((1, 0), (1, 1), (2, 1), (1, 2)):
            play(root, cards, fiend, FIEND, deck=deck, grave=grave, reserve=args.reserve)
        print(f"{root} OK: Drop Off discarded the draw, 4 Fiend Comedian decisions, reserve {args.reserve}")


if __name__ == "__main__":
    main()
