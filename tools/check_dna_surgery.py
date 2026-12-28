"""Set DNA Surgery, declare a type through the window handler and replay the recorded duel."""

import argparse
import struct
from pathlib import Path

import card_prop
from check_display_cells import expect
from check_duel_opening import Opening
from check_field_value import DNA, OVERRIDE, check_selection, command
from check_last_turn import STRIDE, answer_prompt, instance
from check_last_turn_battle import TrapDuel, battle_slots, trap_opening
from check_replay_actions import START
from check_replay_decks import Recorder, check_log, position, read_slots, restore
from check_replay_turns import PROFILE, WINDOW

MACHINE, ZOMBIE = 7, 2
LAQUARI, DARIUS = 0x1C76, 0x1D08


def check_card_names(cards):
    for cid, name in ((LAQUARI, b"Gladiator Beast Laquari"), (DARIUS, b"Gladiator Beast Darius")):
        record = struct.unpack_from("<H", cards["card_intid.bin"], 2 * (cid - card_prop.CID_FIRST))[0]
        offset = 8 * (record & card_prop.INDEX_MASK)
        start, _, end = struct.unpack_from("<III", cards["card_indx_e.bin"], offset)
        expect("English name", cards["card_name_e.bin"][start:end].rstrip(b"\0"), name)


def check_shared_rows(m):
    """Check all six entry pointers, including records that have no playable source here."""
    for table, rows in (
        ("data_ov003_02279d74", (138,)),
        ("data_ov003_0227e64c", (91, 230, 231, 333)),
        ("data_ov003_022860d4", (197,)),
    ):
        for index in rows:
            entry = m.addr[table] + index * 24 + 20
            expect(f"{table} row {index}", m.word(entry), m.addr["Duel_SelectEffectRace"] | 1)


def check_capacity(m):
    """Five inline choices, then a marker and one command per extra choice."""
    state = m.addr["data_ov003_0229a9fc"]
    m.store(state + 0x58, 0x12345678)
    m.cpu.mem_write(WINDOW, bytes(32) + b"END!")
    for choice in range(1, 8):
        m.call("Duel_AppendEffectChoice", WINDOW, choice)
        expect("choice count", m.word(WINDOW + 0x10) >> 16, choice)
        if choice <= 5:
            expect("inline", m.word(m.queue + 8), 0)
        else:
            command(m, 40, 0xFFFF, choice, 0xFFFF)
            m.store(m.queue + 8, 0)
            m.store(state + 0x58, 0)
    expect("inline choices and marker", struct.unpack("<6H", m.cpu.mem_read(WINDOW + 20, 12)),
           (1, 2, 3, 4, 5, 0x5678))
    expect("event data untouched", m.cpu.mem_read(WINDOW + 32, 4), b"END!")


def select_race(m, race):
    expect("available races", m.events, [(54, 6, 241, 0xFFFFFFFF)])
    # Supply the display state and a zero-based cursor. The ARM handler converts it to a race.
    m.cpu.mem_write(WINDOW, bytes(1024))
    m.store(WINDOW + 4, 6)
    m.store(WINDOW + 8, m.events[0][3])
    m.store(WINDOW + 0x24, 22)
    m.store(WINDOW + 0x20, race - 1)
    expect("enabled", m.call("func_ov003_02157c34", WINDOW, race - 1, thumb=False), 1)
    m.call("func_ov003_0215c0c4", WINDOW, thumb=False)
    expect("recorded answer", m.word(m.query + 0x34), race)


def run_duel(m, choice, effective, laquari_machine):
    # Playback skips the local prompts. The gap is eight updates at activation.
    offset = 8 if m.replay else 0
    while m.updates < (202 if m.replay else 203):
        m.step(end=m.replay and m.updates == 201)
        tick = m.updates + offset
        if not m.replay:
            if m.word(m.query + 0x2C) == 3:
                answer_prompt(m, tick == 138)
            if tick == 154:
                select_race(m, choice)
            for event in list(m.events):
                if event == (6, 0, 0, 0):
                    m.check_turn()
                    player = m.players + STRIDE
                    expect("Laquari on field", m.call("Duel_GetFieldCid", 1, 2), LAQUARI)
                    expect("Darius still in hand", m.word(player + 0x124 + 8) & 0x3FFF, DARIUS)
                    if laquari_machine is not None:
                        expect("before activation", m.call("Duel_HasFieldRace", 1, 2, MACHINE), int(laquari_machine))
                if event[0] == 4 and tick < 203:
                    m.respond(event[1])
        if tick == 144:
            expect("activation", m.events, [(75, 1, 7, 1)])
            expect("registered by controller", m.registrations, [
                (m.addr["func_ov003_0224b094"] + 0xC5, (0x80070000 | DNA, instance(m.trap), 0)),
            ])
        elif tick == 151:
            expect("DNA Surgery", m.events, [(34, 16399, DNA, instance(m.trap))])
        elif tick == 156:
            command(m, 0x8039, 7, effective, 0)
        elif tick == 157:
            command(m, 0x8008, 3, effective, 0)
        elif tick == 160:
            expect("chain", m.events, [(51, 1, 7, 1)])
        elif tick == 196:
            player = m.players + STRIDE
            expect("same trap", m.word(player + 0xC0), m.trap)
            expect("stored race", m.word(player + 0xCC), effective)
            expect("still active", m.call("Duel_IsFieldCardActive", 1, 7, DNA), 1)
            expect("printed Beast-Warrior", m.call("Card_GetRace", LAQUARI), 12)
            expect("base race", m.call("Duel_GetFieldBaseRace", 1, 2), 12)
            expect("effective field race", m.call("Duel_GetFieldRace", 1, 2), effective)
            expect("field race mask", m.call("Duel_GetFieldRaceMask", 1, 2), 1 << effective)
        elif tick == 207 and m.replay:
            expect("surrender result", m.events, [(2, 1, 13, 0)])
    if not m.replay:
        expect("main phase", m.events, [(4, 2, 0, 0)])
        expect("surrendering player", m.word(m.query + 0x74), 0)
        m.call("func_ov003_0224c4f4")
        m.call("func_ov003_0219cf38", 0)
        m.finish(0)


def record_dna(root, cards, archives, slots, choice, effective, *, laquari_machine=None):
    check_card_names(cards)
    # Keep the trap at index 15 after sorting and preserve both packed deck lengths.
    pair = battle_slots(cards, archives, slots, DNA, fillers=(0x0D49, 0x10DF, 0x0D48, 0x0DE7))
    source = Recorder(root, cards)
    header, offset = source.header(pair, turn=1, profile=PROFILE)
    expect("first action", offset, START)
    for replay in (False, True):
        m = TrapDuel(root, cards, source, replay=replay, life=None, cid=DNA, gate=None, handler="Duel_SelectEffectRace")
        run_duel(m, choice, effective, laquari_machine)
        if replay:
            position(m, START + 63, 29)
            check_log(m, m.initial)
        else:
            position(m, START + 64, 30)
            actions = trap_opening() + bytes([0x88, choice]) + bytes([8, 0, 0x88, 0]) * 3 + bytes([17, 18])
            struct.pack_into("<HH", header, 0x220, 8000, 8000)
            header[START:START + len(actions)] = actions
            check_log(m, header)
            record = bytes(m.cpu.mem_read(m.log, START + len(actions)))
            source.cpu.mem_write(source.log, record)
            source.store(source.config + 0x80, 13)
            restore(source, pair, record)
    return record, m.word(m.duel + 0x40)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--machine-zombie", action="store_true", help="expect DNA Surgery to map Machine to Zombie")
    args = parser.parse_args()
    cards, _, archives, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        control = Opening(root, cards)
        check_shared_rows(control)
        check_capacity(control)
        check_selection(Opening(root, cards), 0, OVERRIDE, OVERRIDE)
        effective = ZOMBIE if args.machine_zombie else MACHINE
        for choice in (1, MACHINE, 22):
            record_dna(root, cards, archives, slots, choice, effective if choice == MACHINE else choice)
        print(f"{root} OK: five inline choices, DNA Surgery, races 1, 7 -> {effective}, 22 and three replays")


if __name__ == "__main__":
    main()
