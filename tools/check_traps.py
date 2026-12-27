"""Check Drop Off and Fiend Comedian on linked ARM builds with Unicorn.

    python tools/check_traps.py build/eur build/eur/shift-ov003
    python tools/check_traps.py build/eur/mod --reserve 1
    python tools/check_traps.py build/eur/mod --reverse-coin

Use the field controller to set both traps. Drop Off runs through the discard.
For Fiend Comedian, test staged piles on turn two and replay both calls after a hand-limit discard.
Separate direct checks supply the source and field to test boundary conditions.
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, expect
from check_duel_opening import Opening
from check_last_turn import STRIDE, answer_prompt, instance
from check_last_turn_battle import TrapDuel, battle_slots, set_opening, trap_opening
from check_replay_actions import START
from check_replay_decks import Recorder, check_log, position, read_slots, restore
from check_replay_turns import PROFILE, WINDOW
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR

DROP_OFF, FIEND = 0x151C, 0x151D
WALL, KYCOO, VALLEY, CHIEF, FORTRESS = 0x1EB2, 0x1480, 0x159D, 0x158B, 0x1F5C
CALLBACKS = {
    DROP_OFF: ("Duel_CheckDropOffActivation", "Duel_ResolveDropOff"),
    FIEND: ("Duel_CheckFiendComedianActivation", "Duel_ResolveFiendComedian"),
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


def choose_face(m, reply):
    expect("coin prompt", m.events, [(54, 9, 56, 0)])
    expect("choice and player", (m.word(m.query + 0x2C), m.word(m.query + 0x30)), (9, 1))
    m.cpu.mem_write(WINDOW, bytes(1024))
    m.store(WINDOW + 4, 9)
    m.store(WINDOW + 0x14, 1 - reply)
    m.store(WINDOW + 0x20, reply)
    m.call("func_ov003_0215c0c4", WINDOW, thumb=False)
    expect("recorded answer", m.word(m.query + 0x34), reply)


def check_pile(m, side, count, offset, expected):
    p = m.players + side * STRIDE
    n = len(expected)
    expect("pile size", m.word(p + count), n)
    if n:
        expect("packed entries", m.cpu.mem_read(p + offset, 4 * n), struct.pack(f"<{n}I", *expected))


def resolve_fiend(m, reply, deck, grave, reverse, face):
    """Choose a face through the window callback. The linked game rolls the coin."""
    result = m.addr["gDuelSelectionResult"]
    tosses, moves = [], []

    def observe(cpu, pc, size, data):
        caller = cpu.reg_read(UC_ARM_REG_LR) - m.addr["func_ov003_02259120"]
        tosses.append((m.updates, caller, cpu.reg_read(ARGS[0])))

    pc = m.addr["func_ov003_0219c98c"]
    m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)
    while m.updates < 260:
        m.step()
        if m.updates == 167:
            choose_face(m, reply)
        if m.updates == 169:
            expect("one random draw with bound 2", tosses, [(169, 0xC7, 2)])
            expect("choice and toss actions", m.writers[-2:], [(168, 8, 1), (169, 14, 0)])
        if m.updates == 170:
            expect("coin notice", m.events, [(60, 79 | reply << 14, FIEND, face)])
        if m.updates == 172:
            expect("face and match count", struct.unpack("<HH", m.cpu.mem_read(result + 6, 4)),
                   (face, int(reply == face)))
        if m.word(m.query + 0x2C) == 3:
            answer_prompt(m, False)
        moves.extend((m.updates, *event[1:]) for event in m.events if event[0] == 26)
        if m.events == [(5, 0, 1, 0)]:
            break
    else:
        raise SystemExit("Fiend Comedian did not reach Standby")

    banish = (reply == face) != reverse
    expect("Standby update", m.updates, 203 + 5 * grave if banish else 202 + 3 * grave)
    own = m.piles[1][6:6 + deck]
    previous = m.piles[1][6 + deck:]
    other = m.piles[0][-grave:]
    if banish:
        removed = [card | 1 << 19 for card in reversed(other)]
        sent = []
        expected = [(178 + i * 5, instance(card), 16412 + (grave - 1 - i) * 64, 16414 + i * 64)
                    for i, card in enumerate(removed)]
        stages = [128, 127, 126] + [125] * (grave + 1) + [124]
    else:
        removed = []
        sent = own[:grave]
        expected = [(177 + i * 3, instance(card), 27, 16413 + (len(previous) + i) * 64)
                    for i, card in enumerate(sent)]
        stages = [128, 127, 126, 125, 124]
    expected.append((m.updates - 19, instance(m.trap), 16399, 16413 + (len(previous) + len(sent)) * 64))
    expect("card transfers", moves, expected)
    expect("resolver stages", m.stages, stages)

    check_pile(m, 0, 16, 0x304, m.piles[0][6:-grave])
    check_pile(m, 0, 20, 0x55C, [] if removed else other)
    check_pile(m, 0, 28, 0x7B4, removed)
    check_pile(m, 1, 16, 0x304, own[len(sent):])
    check_pile(m, 1, 20, 0x55C, previous + sent + [m.trap])
    check_pile(m, 1, 28, 0x7B4, [])


def record_drop_off(m, source, slots, header):
    """Finish with a surrender at Main Phase 1 and replay the recorded actions."""
    while m.updates < 211:
        m.step()
        if m.word(m.query + 0x2C) == 3:
            answer_prompt(m, False)
    expect("main phase input", m.events, [(4, 2, 0, 0)])
    expect("surrendering player", m.word(m.query + 0x74), 0)
    m.call("func_ov003_0224c4f4")
    m.call("func_ov003_0219cf38", 0)
    m.finish(0)
    actions = trap_opening() + bytes([8, 0, 0x88, 0]) * 4 + bytes([17, 18])
    struct.pack_into("<HH", header, 0x220, 8000, 8000)
    header[START:START + len(actions)] = actions
    check_log(m, header)
    position(m, START + 66, 31)
    data = bytes(m.cpu.mem_read(m.log, START + len(actions)))
    source.cpu.mem_write(source.log, data)
    source.store(source.config + 0x80, 13)
    restore(source, slots, data)
    return data, m.word(m.duel + 0x40)


def replay_drop_off(root, cards, source, drawn, trap):
    gate, handler = CALLBACKS[DROP_OFF]
    m = TrapDuel(root, cards, source, replay=True, life=None, cid=DROP_OFF, gate=gate, handler=handler)
    notices = []
    while m.updates < 210:
        m.step(end=m.updates == 209)
        if m.updates > 120:
            notices.extend((m.updates, event) for event in m.events if event[0] in (26, 75, 2))
    expect("draw, activation, discard, trap and result", notices, [
        (128, (26, drawn, 26, 342)), (136, (75, 1, 7, 1)), (161, (26, drawn, 342, 16412)),
        (169, (26, trap, 16399, 16413)), (207, (2, 1, 13, 0)),
    ])
    position(m, START + 65, 30)
    expect("remaining hand", m.cpu.mem_read(m.players + 0x124, 20), struct.pack("<5I", *m.piles[0][:5]))
    expect("discard in graveyard", instance(m.word(m.players + 0x55C)), drawn)
    check_log(m, m.initial)


def play(root, cards, slots, cid, *, deck=None, grave=None, reserve=0, reply=None, reverse=False, face=0):
    # Both shuffles place the trap first and the defender sixth. The coin lands on different faces.
    source = Recorder(root, cards, seed=(0xABC123, 0x2199)[face])
    header, offset = source.header(slots, turn=1, profile=PROFILE)
    expect("action start", offset, START)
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
        record = record_drop_off(m, source, slots, header)
        replay_drop_off(root, cards, source, instance(sixth), instance(m.trap))
        return record
    if reply is not None:
        resolve_fiend(m, reply, deck, grave, reverse, face)


def fiend_actions(reply):
    """No clock notice here. End turns two to four and discard hand index 4."""
    own, other = bytes([0x88, 0, 8, 0]), bytes([8, 0, 0x88, 0])
    pass_turn = other * 3 + bytes([7, 5, 0x88, 0]) + other
    third = own * 3 + bytes([0x87, 5, 8, 0]) + own
    discard = bytes([1, 11, 0x16, 1])
    activate = bytes([0x88, 1, 0x83, 3, 0x71])
    # Action 14 carries the same four bytes for either answer and both builds.
    toss = bytes([0x88, reply, 14, 0x4D, 0x90, 0xFC, 0x4A])
    return (set_opening() + pass_turn + third + pass_turn + discard + activate
            + other + toss + own * 3 + bytes([0x91, 18]))


def fiend_input(m, reply):
    """Supply field and window inputs until the owner surrenders in Main Phase 1."""
    turn = m.word(m.duel + 0x40)
    if m.updates == 330:
        expect("fifth turn prompt", (turn, m.events), (4, [(54, 3, 1, 1)]))
        expect("opposing graveyard", m.word(m.players + 20), 1)
        expect("discard in graveyard", instance(m.word(m.players + 0x55C)), instance(m.piles[0][4]))
    if m.word(m.query + 0x2C) == 3:
        answer_prompt(m, m.updates == 330)
    if m.updates == 359:
        choose_face(m, reply)
    for event in list(m.events):
        if event[0] != 4:
            continue
        player = m.word(m.query + 0x74)
        kind = event[1]
        if kind == 8:
            expect("hand limit", (turn, player, m.word(m.players + 12)), (3, 0, 7))
            m.call("func_ov003_0224c28c", player, 11, 4, 11)
        elif kind == 2 and turn == 4:
            expect("surrendering player", player, 1)
            m.call("func_ov003_0224c4f4")
            m.call("func_ov003_0219cf38", player)
            m.finish(player)
            return True
        else:
            m.respond(kind)
    return False


def check_fiend_transfer(m, notices, reply, banish):
    other, own = m.piles
    # The hand-limit discard sets bit 21. Banishment also sets bit 19.
    discarded = other[4] | 1 << 21
    sent = [] if banish else [own[8]]
    expected = [
        (26, instance(other[6]), 26, 406),
        (26, instance(discarded), 278, 16412),
        (26, instance(own[7]), 27, 343),
        (75, 1, 7, 1),
        (60, 79 | reply << 14, FIEND, 1),
        (26, instance(discarded), 16412, 16414) if banish else (26, instance(own[8]), 27, 16413),
        (26, instance(m.trap), 16399, 16413 + 64 * len(sent)),
    ]
    if m.replay:
        expected.append((2, 2, 13, 0))
    expect("fifth turn transfers and toss", notices, expected)
    expect("fiend stages", m.stages, [128, 127, 126, 125] + ([125] if banish else []) + [124])
    expect("turn", m.word(m.duel + 0x40), 4)
    expect("hands", (m.word(m.players + 12), m.word(m.players + STRIDE + 12)), (6, 6))
    check_pile(m, 0, 16, 0x304, other[7:])
    check_pile(m, 0, 20, 0x55C, [] if banish else [discarded])
    check_pile(m, 0, 28, 0x7B4, [discarded | 1 << 19] if banish else [])
    check_pile(m, 1, 16, 0x304, own[8 + len(sent):])
    check_pile(m, 1, 20, 0x55C, sent + [m.trap])
    check_pile(m, 1, 28, 0x7B4, [])


def record_fiend(root, cards, slots, reply, reverse=False):
    """Fill the opposing graveyard through play and replay without supplying inputs."""
    source = Recorder(root, cards)
    header, offset = source.header(slots, turn=1, profile=PROFILE)
    expect("action start", offset, START)
    gate, handler = CALLBACKS[FIEND]
    banish = (reply == 1) != reverse
    for replay in (False, True):
        m = TrapDuel(root, cards, source, replay=replay, life=None, cid=FIEND, gate=gate, handler=handler)
        notices = []
        end = (422 if banish else 419) - (16 if replay else 0)
        while m.updates < end:
            m.step(end=m.updates + 1 == end)
            if m.word(m.duel + 0x40) >= 3:
                notices.extend(ev for ev in m.events if ev[0] in (2, 26, 60, 75))
            if not replay and fiend_input(m, reply):
                break
        expect("end update", m.updates, end)
        check_fiend_transfer(m, notices, reply, banish)
        if replay:
            position(m, START + 134, 62)
            check_log(m, m.initial)
        else:
            position(m, START + 135, 63)
            actions = fiend_actions(reply)
            struct.pack_into("<HH", header, 0x220, 8000, 8000)
            header[START:START + len(actions)] = actions
            check_log(m, header)
            record = bytes(m.cpu.mem_read(m.log, START + len(actions)))
            source.cpu.mem_write(source.log, record)
            source.store(source.config + 0x80, 13)
            restore(source, slots, record)
    return record, m.word(m.duel + 0x40)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--reserve", type=int, choices=(0, 1), default=0,
                        help="minimum cards left in the deck if Fiend Comedian sends cards")
    parser.add_argument("--reverse-coin", action="store_true", help="expect the edited rule that banishes on a miss")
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
        for face in (0, 1):
            for reply in (0, 1):
                play(root, cards, fiend, FIEND, deck=4, grave=3, reserve=args.reserve,
                     reply=reply, reverse=args.reverse_coin, face=face)
        for reply in (0, 1):
            record_fiend(root, cards, fiend, reply, args.reverse_coin)
        outcome = "miss" if args.reverse_coin else "match"
        print(f"{root} OK: Drop Off discard and replay, 4 Fiend Comedian decisions, reserve {args.reserve}, "
              f"both coin faces and choices, 2 five-turn Fiend Comedian replays, banish on {outcome}")


if __name__ == "__main__":
    main()
