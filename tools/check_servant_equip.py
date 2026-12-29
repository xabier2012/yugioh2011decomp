"""Equip a lone Reptilianne Servant through the field controller and replay the recorded choices."""

import argparse
import struct
from pathlib import Path

from check_display_cells import RETURN, expect
from check_duel_opening import Opening
from check_field_target import NIGHTMARE, REAPER, SERVANT
from check_field_value import slot
from check_last_turn import STRIDE, answer_prompt, instance
from check_reaper import commands
from check_replay_decks import read_slots
from check_servant import ANSWER, OPTIONS, record_duel

AXE = 0x10D6  # Axe of Despair
LUCKY = 0x1BD5  # Lucky Iron Axe


def check_reactions(root, cards, allow_axe):
    m = Opening(root, cards)
    predicate = "Duel_IsTargetReaction"
    scan = m.addr["func_ov003_02246129_unk"]
    expect("field scan callback", m.word(scan + 0x194), m.addr[predicate] | 1)
    node, target = RETURN - 0x600, RETURN - 0x610

    def check(kind, source, flags, expected, cid=SERVANT):
        m.store(target, cid)
        m.cpu.mem_write(node, struct.pack("<5H", source, kind | flags << 4, 0, 0, 0))
        expect(f"kind {kind}, source {source:#x}, flags {flags}, card {cid:#x}",
               m.call(predicate, node, target), int(expected))

    for kind in range(16):
        check(kind, NIGHTMARE, 0, kind in (2, 10, 11))
    check(2, REAPER, 1, False)
    for kind in (6, 7):
        check(kind, 4 << 8, 1, False)
        check(kind, 4 << 8, 1, True, REAPER)
        check(kind, 5 << 8, 1, True)
        check(kind, 5 << 8, 2, False)
    for owner in (0, 1):
        for zone in (4, 5, 7, 10, 11):
            packed = zone << 8 | owner
            m.store(slot(m, owner, zone), AXE)
            check(10, packed, 0, not (allow_axe and 5 <= zone <= 10))
            check(10, packed, 0, True, REAPER)
            check(11, packed, 0, True)
            m.store(slot(m, owner, zone), LUCKY)
            check(10, packed, 0, True)


def actions(index):
    first = bytes([0x88, 0, 8, 0])
    second = bytes([8, 0, 0x88, 0])
    end = bytes([0x87, 5, 8, 0])
    summon = bytes([1, 4, 0xD6, 0, 3, 11, 0x20])
    # Hand index after the summon, activation, slot 7 and target slot 2.
    equip = bytes([1, 3, 0x16 | index << 6, 0, 3, 11, 0x70, 3, 11, 0x20])
    return first * 3 + end + first + second * 3 + summon + second + equip + first + second + bytes([17, 18])


def check_field(m, monster, spell, stays):
    player = m.players
    other = player + STRIDE
    expect("opposing hand, deck and graveyard", [m.word(other + i) for i in (12, 16, 20)], [6, 34, 0])
    expect("no opposing monster", [m.word(other + 0x34 + 20 * i) for i in range(5)], [0] * 5)
    expect("hand, deck and graveyard", [m.word(player + i) for i in (12, 16, 20)], [4, 34, 0 if stays else 2])
    expect("field", [m.word(player + i) for i in (0x5C, 0xC0)], [monster, spell] if stays else [0, 0])
    grave = [0, 0] if stays else [monster | 0x100000, spell | 0x100000]
    expect("graveyard order", [m.word(player + i) for i in (0x55C, 0x560)], grave)


def answer(m, event, stage, spell, index):
    side = m.word(m.query + 0x74)
    kind = event[1]
    if kind == 1:
        m.call(ANSWER, side, 13, 0, 12)
        return stage
    if side == 1:
        expect("pass first turn", (kind, stage), (2, 0))
        m.call("func_ov003_0224c4cc", 5)
        return stage
    expect("summon, equip and target", kind, (2, 7, 2, 7, 9)[stage])
    if stage in (0, 2):
        hand, cid, action = (3, SERVANT, 4) if stage == 0 else (index, spell & 0x3FFF, 3)
        expect("hand card", m.word(m.players + 0x124 + hand * 4) & 0x3FFF, cid)
        expect("available action", m.call(OPTIONS, 0, 11, hand) & (1 << action), 1 << action)
        m.call(ANSWER, 0, 11, hand, action)
    else:
        zone = 7 if stage == 3 else 2
        if stage == 4:
            expect("targeting spell", event[2], spell & 0x3FFF)
            expect("empty monster slot", m.call(OPTIONS, 0, 1, 0), 0)
        expect("available slot", m.call(OPTIONS, 0, zone, 0), 0x800)
        m.call(ANSWER, 0, zone, 0, 11)
        if stage == 4:
            expect("selected instance", [m.word(m.query + i) for i in (0x58, 0x64, 0x68, 0x78, 0x7C)],
                   [1, SERVANT, 60, 0, 2])
    return stage + 1


def run_equip(m, replay, cid, stays):
    index = 2 if cid == AXE else 3
    monster = m.piles[0][3]
    spell = m.piles[0][2 if cid == AXE else 4]
    tag = instance(spell)
    expect("deal", (monster & 0x3FFF, instance(monster), spell & 0x3FFF), (SERVANT, 60, cid))
    stage = 0
    selected = []
    effects = []
    while m.updates < 260:
        m.step()
        queue = commands(m)
        if queue and queue[0][0] == 40:
            selected.append(queue)
        if not replay and m.word(m.query + 0x2C) == 3:
            answer_prompt(m, False)
        for event in list(m.events):
            if event[0] in (34, 36, 31):
                effects.append(event)
            if event[0] != 4:
                continue
            expect("no local playback input", replay, False)
            if stage == 5:
                expect("back in main phase", (event[1], m.word(m.query + 0x74)), (2, 0))
                check_field(m, monster, spell, stays)
                m.call("func_ov003_0224c4f4")
                m.call("func_ov003_0219cf38", 0)
                m.finish(0)
                break
            stage = answer(m, event, stage, spell, index)
        if replay and (2, 1, 13, 0) in m.events:
            for last in (False, False, True):
                m.step(end=last)
            break
        if not replay and m.word(m.result + 0x34) == 13:
            break
    else:
        raise AssertionError("equip did not finish")
    marker = [] if stays else [(53, 0x202, REAPER, tag)]
    expect("target and source marker", selected, [[(40, 2, 60, 1), *marker]])
    removed = [] if stays else [(31, 0, 2, 60), (31, 0, 7, tag)]
    expect("activation, equip and removal", effects, [(34, 16398, cid, tag), (36, 1792, 512, tag), *removed])
    expect("turn", m.word(m.duel + 0x40), 1)
    check_field(m, monster, spell, stays)


def record_equip(root, cards, archives, slots, allow_axe, cid=AXE):
    def play(m, replay):
        run_equip(m, replay, cid, allow_axe and cid == AXE)

    return record_duel(root, cards, archives, slots, play, actions(2 if cid == AXE else 3), 29, seed=34)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--allow-axe", action="store_true", help="expect the Axe of Despair exception")
    args = parser.parse_args()
    cards, _, archives, slots = read_slots(args.link / "yugioh2011_eur.nds")
    check_reactions(args.link, cards, args.allow_axe)
    axe, _ = record_equip(args.link, cards, archives, slots, args.allow_axe)
    lucky, _ = record_equip(args.link, cards, archives, slots, args.allow_axe, LUCKY)
    expect("only the chosen hand index changes", sum(a != b for a, b in zip(axe, lucky, strict=True)), 1)
    print(f"{args.link} OK: 2 equips, {len(axe)} bytes each, Servant keeps Axe of Despair={args.allow_axe}")


if __name__ == "__main__":
    main()
