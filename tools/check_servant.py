"""Summon Laquari and Reptilianne Servant through the field controller and replay both turns."""

import argparse
import struct
from pathlib import Path

import card_prop
import deck
import replay_returns
from check_display_cells import ARGS, expect
from check_last_turn import STRIDE, answer_prompt
from check_reaper import SERVANT
from check_replay_actions import START
from check_replay_decks import (
    NAMES,
    Recorder,
    Slot,
    check_log,
    position,
    read_slots,
    restore,
)
from check_replay_turns import PROFILE, Turns
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

LAQUARI = 0x1C76
ANSWER = "func_ov003_0224c28c"
OPTIONS = "func_ov003_0224bc40"


def servant_slots(cards, archives, slots, *, rival=False):
    """Substitute Servant before sorting and shuffling the decks."""
    indices = {v: i for i, v in enumerate(card_prop.cids_by_index(cards["card_intid.bin"]))}
    _, rows = deck.read_decks(archives["Data_arc_pac/deck.pac"], {f"0x{v:04X}" for v in indices})
    starter = next(row for row in rows if row["name"] == NAMES[0])
    expect("single replacement", starter["main"].count("0x2226"), 1)
    starter["main"][starter["main"].index("0x2226")] = f"0x{SERVANT:04X}"
    opponent = slots[1]
    if rival:
        row = next(row for row in rows if row["name"] == NAMES[1])
        expect("first card in opposing deck", row["main"][0], "0x1C77")
        row["main"][0] = f"0x{SERVANT:04X}"
        opponent = Slot(1, row, indices)
    return [Slot(0, starter, indices), opponent]


def actions():
    first = bytes([0x88, 0, 8, 0])
    second = bytes([8, 0, 0x88, 0])
    # Hand indices 5 and 0, normal summon (4), then monster slot 2 (11).
    laquari = bytes([0x81, 4, 0x57, 1, 0x83, 11, 0x21])
    servant = bytes([0x03, 4, 0xB0, 0x03, 11, 0x20])
    end = bytes([0x87, 5, 8, 0])
    return first * 3 + laquari + first + end + first + second * 3 + servant + second + bytes([17, 18])


def read_genre(cpu, pc, size, data):
    path, dest, offset, length = (cpu.reg_read(reg) for reg in ARGS)
    expect("card file", cpu.mem_read(path, 20), b"bin2/CARD_Genre.bin\0")
    expect("genre record", (length, offset % 8, len(data[offset:offset + length])), (8, 0, 8))
    cpu.mem_write(dest, data[offset:offset + length])
    cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))


RETURN_OFFSET = START + 43  # Immediately before Servant's normal summon.


def return_action(entry):
    records = replay_returns.returns(entry)
    expect("one inserted return", len(records), 1)
    offset, action, side, zone = records[0]
    expect("Laquari before Servant", (offset, side, zone), (RETURN_OFFSET, 1, 2))
    return action


def finished(record, turn):
    data = bytearray(record)
    struct.pack_into("<I", data, 0, len(data))
    struct.pack_into("<I", data, 0x234, turn)
    return bytes(data)


def check_return(m, action):
    player = m.players + STRIDE
    sizes = (6, 34, 0) if action == "hand" else (5, 35, 0)
    expect("Laquari piles", tuple(m.word(player + i) for i in (12, 16, 20)), sizes)
    expect("empty opposing center", m.word(player + 0x5C), 0)
    expect("Servant in play", m.word(m.players + 0x5C), m.piles[0][0])
    expect("Servant piles", tuple(m.word(m.players + i) for i in (12, 16, 20)), (5, 34, 0))
    # Another Laquari was already in hand. Compare complete instances after the hand shuffle.
    hand = list(m.piles[1][:5])
    deck_order = list(m.piles[1][6:])
    returned = m.piles[1][5] | 0x80000
    if action == "hand":
        hand.append(returned)
    else:
        deck_order.insert(0, returned)
    expect("hand instances", sorted(m.word(player + 0x124 + 4 * i) for i in range(sizes[0])), sorted(hand))
    expect("deck order", [m.word(player + 0x304 + 4 * i) for i in range(sizes[1])], deck_order)
    expect("no transfer left", m.word(m.players + 0x167C), 0)


def check_result(m, friendly_only):
    for side, index in ((1, 5), (0, 0)):
        player = m.players + side * STRIDE
        removed = side == 0 and not friendly_only
        card = m.piles[side][index]
        expect("hand, deck and graveyard", tuple(m.word(player + i) for i in (12, 16, 20)), (5, 34, int(removed)))
        expect("center monster", m.word(player + 0x5C), 0 if removed else card)
        expect("graveyard instance", m.word(player + 0x55C), card | 0x100000 if removed else 0)


def run_duel(m, replay, friendly_only, action=None):
    summoned = []
    removed = []
    transfers = []
    while m.updates < 220:
        m.step()
        if not replay and m.word(m.query + 0x2C) == 3:
            answer_prompt(m, False)
        for event in list(m.events):
            if action and event[0] == 26 and event[2] == 0x4005:
                expect("return between summons", summoned, [(1, LAQUARI, 1)])
                transfers.append(event[1:])
            if event[0] == 72:
                summoned.append(event[1:])
            if event[0] == 31:
                removed.append(event[1:])
            if event[0] != 4:
                continue
            expect("no local input during playback", replay, False)
            side = m.word(m.query + 0x74)
            kind = event[1]
            if kind == 1:
                m.call(ANSWER, side, 13, 0, 12)
            elif kind == 7:
                expect("center slot available", m.call(OPTIONS, side, 2, 0), 0x800)
                m.call(ANSWER, side, 2, 0, 11)
            elif kind == 2 and len(summoned) == 1 - side:
                index = 5 if side else 0
                card = m.word(m.players + side * STRIDE + 0x124 + index * 4)
                expect("summon from hand", card & 0x3FFF, LAQUARI if side else SERVANT)
                expect("normal summon offered", m.call(OPTIONS, side, 11, index) & 16, 16)
                m.call(ANSWER, side, 11, index, 4)
            elif kind == 2 and side == 1:
                m.call("func_ov003_0224c4cc", 5)
            else:
                expect("second main phase prompt", (kind, side, len(summoned)), (2, 0, 2))
                check_result(m, friendly_only)
                m.call("func_ov003_0224c4f4")
                m.call("func_ov003_0219cf38", 0)
                m.finish(0)
                break
        if replay and (2, 1, 13, 0) in m.events:
            for last in (False, False, True):
                m.step(end=last)
            break
        if not replay and m.word(m.result + 0x34) == 13:
            break
    else:
        raise AssertionError("duel did not reach surrender")
    expect("normal summons", summoned, [(1, LAQUARI, 1), (0, SERVANT, 1)])
    if action:
        expect("Laquari transfer", transfers, [(35, 0x4005, 343 if action == "hand" else 27)])
        expect("Servant stays", removed, [])
        expect("surrender result", m.word(m.result + 0x34), 13)
        expect("second turn", m.word(m.duel + 0x40), 1)
        check_return(m, action)
        return
    expect("Servant removal", removed, [] if friendly_only else [(0, 2, 60)])
    expect("turn", m.word(m.duel + 0x40), 1)
    check_result(m, friendly_only)


def record_servant(root, cards, archives, slots, friendly_only, *, return_entry=None):
    action = return_action(return_entry) if return_entry is not None else None

    def play(m, replay):
        run_duel(m, replay, friendly_only, action if replay else None)

    return record_duel(root, cards, archives, slots, play, actions(), 26, seed=0xABC123, return_entry=return_entry)


def record_duel(root, cards, archives, slots, play, log, count, *, seed, rival=False, return_entry=None):
    pair = servant_slots(cards, archives, slots, rival=rival)
    return record_pair(root, cards, pair, play, log, count, seed=seed, return_entry=return_entry)


def record_pair(root, cards, pair, play, log, count, *, seed, return_entry=None):
    """Check a live duel's complete action stream, then play it back with the same two decks."""
    def run(source, replay):
        m = Turns(root, cards, source, replay=replay)
        pc = m.addr["File_ReadPart"]
        m.cpu.hook_add(UC_HOOK_CODE, read_genre, cards["card_genre.bin"], begin=pc, end=pc)
        play(m, replay)
        return m

    source = Recorder(root, cards, seed=seed)
    header, offset = source.header(pair, turn=1, profile=PROFILE)
    expect("first action", offset, START)
    m = run(source, False)
    position(m, START + len(log), count)
    struct.pack_into("<HH", header, 0x220, 8000, 8000)
    header[START:START + len(log)] = log
    check_log(m, header)
    record = bytes(m.cpu.mem_read(m.log, START + len(log)))
    if return_entry is not None:
        # Keep the original setup, decks and every subsequent choice from the recording.
        expected = replay_returns.insert(finished(record, 1), RETURN_OFFSET, action=return_action(return_entry),
                                         side=1, zone=2)
        expect("only the return was inserted", return_entry == expected, True)
        # save_record needs the live header. Cleanup writes the length and turn again.
        record = record[:START] + return_entry[START:]
        count += 1
    source.cpu.mem_write(source.log, record)
    source.store(source.config + 0x80, 13)
    restore(source, pair, record)
    playback = run(source, True)
    position(playback, len(record) - 1, count - 1)
    check_log(playback, playback.initial)
    return record, playback.word(playback.duel + 0x40)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--friendly-only", action="store_true", help="expect the Servant edit")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export-entry", type=Path, help="write the two-turn recording to a new file")
    mode.add_argument("--return-entry", type=Path, help="play the recording with one inserted Laquari return")
    args = parser.parse_args()
    if args.friendly_only and args.return_entry:
        parser.error("use the original field rule with --return-entry")
    cards, _, archives, slots = read_slots(args.link / "yugioh2011_eur.nds")
    entry = args.return_entry.read_bytes() if args.return_entry else None
    record, turn = record_servant(args.link, cards, archives, slots, args.friendly_only, return_entry=entry)
    if args.export_entry:
        with args.export_entry.open("xb") as out:
            out.write(finished(record, turn))
    if entry is not None:
        print(f"{args.link} OK: {len(record)} replay bytes, Laquari to {return_action(entry)}, Servant stays")
        return
    print(f"{args.link} OK: 2 normal summons, {len(record)} replay bytes, Servant stays={args.friendly_only}")


if __name__ == "__main__":
    main()
