"""Summon Garnet, activate Pyramid Energy from the hand, then attack and replay the recorded choices."""

import argparse
from pathlib import Path

import card_prop
import deck
from check_display_cells import ARGS, expect
from check_last_turn import STRIDE, answer_prompt
from check_pyramid_energy import PYRAMID, RESOLVE, SELECT, stats
from check_reaper import commands
from check_replay_decks import NAMES, Slot, read_slots
from check_replay_turns import WINDOW
from check_servant import ANSWER, OPTIONS, finished, record_pair
from replay_returns import action_offsets
from unicorn import UC_HOOK_CODE

GARNET = 0x22BD


def actions(choice, extended):
    first = bytes([0x88, 0, 8, 0])
    second = bytes([8, 0, 0x88, 0])
    end = bytes([0x87, 5, 8, 0])
    summon = bytes([1, 4, 0x96, 0, 3, 11, 0x20])  # Hand 2, monster slot 2.
    spell = bytes([1, 3, 0xD6, 0, 3, 11, 0x70])  # Hand 3 after the summon, spell slot 7.
    battle = bytes([7, 3, 0x88, 0])
    attack = bytes([3, 0, 0x20])
    tail = b""
    if extended:
        # End the Battle Phase, pass the next turn and discard hand index 4 at the hand limit.
        discard = bytes([0x81, 11, 0x17, 1])
        tail = bytes([7, 5, 0x88, 0]) + first + bytes([0x88, 0]) + first * 3 + end + first + discard + second * 3
    return (first * 3 + end + first + second * 3 + summon + second + spell + bytes([8, choice])
            + first + battle + second + attack + second * 6 + tail + bytes([17, 18]))


def select(m, choice):
    expect("labeled request", m.word(m.query + 0x2C), 4)
    expect("two options", m.word(m.addr["gDuelTargetList"] + 4) >> 16, 2)
    m.cpu.mem_write(WINDOW, bytes(1024))
    m.store(WINDOW + 4, 4)
    m.store(WINDOW + 0x24, 2)
    for i in range(2):
        expect("option label", m.word(m.addr["data_ov003_02299458"] + i * 4) & 0x3FFF, 408 + i)
        expect("option enabled", m.call("func_ov003_02157c34", WINDOW, i, thumb=False), 1)
    m.store(WINDOW + 0x20, choice)
    m.call("func_ov003_0215c0c4", WINDOW, thumb=False)
    expect("option reply", m.word(m.query + 0x34), choice)


def play_duel(m, replay, choice, boosts, extra_turns):
    calls, effects, damage = [], [], []

    def observe(cpu, pc, size, name):
        source = cpu.reg_read(ARGS[0])
        calls.append((name, m.word(source) & 0xFFFF))
        if name == RESOLVE:
            expect("stored option", m.word(source + 0x14) & 0xFFFF, choice + 1)

    for name in (SELECT, RESOLVE):
        pc = m.addr[name]
        m.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
    expect("shuffled cards", [m.piles[0][i] & 0x3FFF for i in (2, 4)], [GARNET, PYRAMID])
    atk = 1900 if choice else 1900 + 200 * boosts
    defense = 500 * boosts if choice else 0
    boosted = (atk, defense, 1900, 0)
    base = (1900, 0, 1900, 0)
    extended = extra_turns is not None
    phases = []
    stage = 0
    while m.updates < 500:
        m.step()
        for cmd in commands(m):
            if cmd[0] in (8, 53) and cmd[2] == PYRAMID:
                effects.append(cmd)
        if not replay and m.word(m.query + 0x2C) == 3:
            answer_prompt(m, False)
        for event in list(m.events):
            if event[0] == 13:
                damage.append(event)
            if event == (54, 4, 127, 0):
                expect("local choice", replay, False)
                select(m, choice)
            if event[0] == 5 and event[2] == 0:
                turn = m.word(m.duel + 0x40)
                if turn >= 2:
                    phases.append((turn, event[1], stats(m, 0, 2)))
            if event[0] != 4:
                continue
            expect("no inputs on playback", replay, False)
            side = m.word(m.query + 0x74)
            kind = event[1]
            if kind == 1:
                m.call(ANSWER, side, 13, 0, 12)
                continue
            if kind == 8:
                expect("discard at the hand limit", (side, stage), (1, 8))
                m.call(ANSWER, side, 11, 4, 11)
                continue
            if side == 1 and stage == 0:
                expect("pass first turn", kind, 2)
                m.call("func_ov003_0224c4cc", 5)
                continue
            expect("active player", side, int(stage == 7))
            expect("main and battle prompts", kind, (2, 7, 2, 7, 2, 3, 3, 2, 2)[stage])
            if stage == 4:
                expect("resolved stats", stats(m, 0, 2), boosted)
                m.call("func_ov003_0224c4cc", 3)
            elif extended and stage in (6, 7):
                m.call("func_ov003_0224c4cc", 5)
            elif stage in (6, 8):
                m.call("func_ov003_0224c4f4")
                m.call("func_ov003_0219cf38", 0)
                m.finish(0)
                break
            else:
                zone, hand, action = {0: (11, 2, 4), 1: (2, 0, 11), 2: (11, 3, 3),
                                      3: (7, 0, 11), 5: (2, 0, 0)}[stage]
                expect("available action", m.call(OPTIONS, side, zone, hand) & (1 << action), 1 << action)
                m.call(ANSWER, side, zone, hand, action)
            stage += 1
        if replay and (2, 1, 13, 0) in m.events:
            for last in (False, False, True):
                m.step(end=last)
            break
        if not replay and m.word(m.result + 0x34) == 13:
            break
    else:
        raise AssertionError("Pyramid Energy duel did not finish")
    expect("selection and resolution", calls, [(SELECT, PYRAMID)] * 2 + [(RESOLVE, PYRAMID)])
    slot_effect = 0x202 | ((extra_turns or 0) << 12)
    expect("option and effect", effects, [(8, 2, PYRAMID, choice), (53, slot_effect, PYRAMID, choice + 1)])
    expect("attack", damage, [(13, 0, atk, 1024)])
    expect("opposing LP", m.word(m.players + STRIDE), 8000 - atk)
    expected = [(2, 1, boosted if extra_turns else base), (3, 0, base)] if extended else []
    expect("next two Draw Phases", phases, expected)
    expect("final stats", stats(m, 0, 2), base if extended else boosted)
    expect("spell in graveyard", m.word(m.players + 0x55C) & 0x3FFF, PYRAMID)


def record_pyramid(root, cards, archives, slots, boosts, choice=0, *, extra_turns=None):
    indices = {v: i for i, v in enumerate(card_prop.cids_by_index(cards["card_intid.bin"]))}
    _, rows = deck.read_decks(archives["Data_arc_pac/deck.pac"], {f"0x{v:04X}" for v in indices})
    starter = next(row for row in rows if row["name"] == NAMES[0])
    expect("single replacement", starter["main"].count("0x15A8"), 1)
    starter["main"][starter["main"].index("0x15A8")] = f"0x{PYRAMID:04X}"
    pair = [Slot(0, starter, indices), slots[1]]

    def play(m, replay):
        play_duel(m, replay, choice, boosts, extra_turns)

    extended = extra_turns is not None
    return record_pair(root, cards, pair, play, actions(choice, extended), 66 if extended else 44, seed=10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--boosts", type=int, choices=(1, 2), default=1)
    parser.add_argument("--extra-turns", type=int, choices=(0, 1),
                        help="play four turns and check expiration with zero or one extra turn")
    parser.add_argument("--export", type=Path, help="write the two verified replay entries to a new directory")
    parser.add_argument("--def-boosts", type=int, choices=(1, 2), help="override --boosts for DEF")
    args = parser.parse_args()
    boosts = (args.boosts, args.def_boosts or args.boosts)
    cards, _, archives, slots = read_slots(args.link / "yugioh2011_eur.nds")
    extended = args.extra_turns is not None
    entries = []
    for choice in (0, 1):
        record, turn = record_pyramid(args.link, cards, archives, slots, boosts[choice], choice, extra_turns=args.extra_turns)
        expect("last turn", turn, 3 if extended else 1)
        entries.append(finished(record, turn))
    attack, defense = entries
    size = 919 if extended else 873
    expect("entry sizes", (len(attack), len(defense)), (size, size))
    expect("option action", 0x33E in action_offsets(attack), True)
    expect("recorded ATK", attack[0x33E:0x340], bytes([8, 0]))
    expect("only the chosen option changes", defense == attack[:0x33F] + b"\x01" + attack[0x340:], True)
    if args.export:
        args.export.mkdir()
        (args.export / "atk.bin").write_bytes(attack)
        (args.export / "def.bin").write_bytes(defense)
    if extended:
        print(f"Both bonuses expire before the Draw Phase of turn {3 + args.extra_turns}")
    count = 66 if extended else 44
    print(f"{args.link} OK: {count} actions, ATK leaves {6100 - 200 * args.boosts} LP, DEF +{500 * boosts[1]} leaves 6100 LP")
