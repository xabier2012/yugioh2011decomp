"""Check Speed Spell activation, the counter payment command and the AI threshold.

Run tools/check_speed_spells.py build/eur build/eur/shift-ov003.
Use --wind-cost 1 --return-minimum 2 for the example edit.
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import expect
from check_draw_counts import source
from check_duel_opening import MODE, Opening, read_opening
from check_last_turn import STRIDE
from check_replay_turns import WINDOW
from check_shift import overlays
from unicorn.arm_const import UC_ARM_REG_R4

AI_COUNTERS = "DuelAI_HasSpeedSpellCounters"
ENERGY = 0x0DB3
LIMITER = 0x0DE1
WIND = 0x0DAD
RETURN = 0x0DB2
KURIBOH = 0x0FE0
STARDUST = 0x1E36
DARK_MAGICIAN = 0x0FC9
TRAP = 0x248A
COUNTERS = "func_ov003_021a3054"
ACTIVATE = "Duel_CheckEffectActivation"


def deal(root, cards, decks, side):
    m = Opening(root, cards)
    m.start_deal(decks, side, side, 74, False, MODE)
    for _ in range(25):
        m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
    return m


def set_counters(m, side, balance):
    # Slot 11 holds a linked list of effects. Install one Speed Counter node.
    node = 100 + side
    m.cpu.mem_write(m.players + STRIDE * side + 0x11A, struct.pack("<H", node))
    m.cpu.mem_write(m.addr["data_ov003_0229d33c"] + 10 * node, struct.pack("<5H", 0xDAC, 0, balance, 0, 0))
    expect("starting counters", m.call(COUNTERS, side, 11, 14), balance)


def check_exceptions(m, side):
    # A Trap effect with a registered monster can pass either test.
    index = 100 + side
    registry = m.addr["data_ov003_0229c33c"] + 8 * index
    field = m.players + (1 - side) * STRIDE + 0x34
    saved = m.word(registry), m.word(field)

    def test(expected, *, event=0, slot=4, flag=0, cid=TRAP, owner=KURIBOH):
        source(m, cid, side)
        m.cpu.mem_write(WINDOW + 3, bytes([slot, event, 0, 0, flag]))
        m.cpu.mem_write(WINDOW + 12, struct.pack("<H", index))
        m.store(registry, owner | 0xC000)
        result = (m.call("Duel_SkipsActivationRequirement", WINDOW),
                  m.call("Duel_IsSpecialEventOrMonsterTrap", WINDOW))
        expect("requirement and Trap checks", result, expected)

    try:
        test((1, 1))
        test((0, 1), flag=1)
        test((0, 0), slot=5)
        test((0, 0), cid=WIND)
        test((0, 0), owner=TRAP)
        test((1, 1), event=0x25, slot=7, flag=1, cid=WIND)
        m.store(field, KURIBOH | side << 14 | (index >> 1) << 23)
        expect("instance on opposite field", m.call("Duel_FindFieldInstance", index), 1 - side)
        test((0, 1))
    finally:
        m.store(registry, saved[0])
        m.store(field, saved[1])


def check_spell(m, side, spell, minimum, cost):
    base = m.players + side * STRIDE
    other = side ^ 1
    # A low-level monster in the Graveyard or a face-up banished Synchro.
    count, pile, target, flags = (20, 0x55C, KURIBOH, 0) if spell == WIND else (28, 0x7B4, STARDUST, 0x8000)
    registry = m.addr["data_ov003_0229c33c"] + 8 * (120 + side)
    source(m, spell, side)
    m.store(base + count, 1)
    set_counters(m, other, 11)
    for cid in (DARK_MAGICIAN, target):
        m.store(base + pile, cid | side << 14 | flags | 60 << 23)
        m.store(registry, cid | side << 14)
        valid = cid == target
        expect("eligible targets", m.call("Duel_CountListTargets", side, spell, 0), int(valid))
        for event in (0x25, 0):
            m.cpu.mem_write(WINDOW + 4, bytes([event]))
            for n in range(13):
                set_counters(m, side, n)
                allowed = valid and (event == 0x25 or n >= max(minimum, cost))
                expect(f"{spell:#x} side {side} event {event} balance {n}", m.call(ACTIVATE, WINDOW, 0), int(allowed))
                expect("check spends nothing", m.call(COUNTERS, side, 11, 14), n)

    # Enter the payment block with the source in r4. Stop before advancing the chain.
    source(m, spell, side)
    set_counters(m, side, 12)
    entry = m.addr["func_ov003_021d3e78"]
    for kind in (1, 0):
        m.cpu.mem_write(WINDOW + 5, bytes([kind]))
        m.cpu.reg_write(UC_ARM_REG_R4, WINDOW)
        m.run_arm((entry + 0x650) | 1, entry + 0x674)
        charge = 0 if kind else cost
        expect("payment count", m.word(m.queue + 8), int(charge > 0))
        expect("balance before command", m.call(COUNTERS, side, 11, 14), 12)
        if charge:
            fields = struct.unpack("<4H", m.cpu.mem_read(m.commands, 8))
            expect("remove Speed Counters", fields, (0x3B | side << 15, 11, -charge & 0xFFFF, 14))
            m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
            expect("command consumed", m.word(m.queue + 8), 0)
        expect("after payment", m.call(COUNTERS, side, 11, 14), 12 - charge)
        expect("opponent balance", m.call(COUNTERS, other, 11, 14), 11)


class AI(Opening):
    # Use separate RAM for the card tables because overlay 5 overlaps the usual buffers.
    card_buffers = 0x023A0000, 0x023B0000, 0x023C0000


def check_ai_hand(m, side, wind, reserve):
    """Exercise the hand query and the separate candidate list builder."""
    player = m.players + side * STRIDE
    flags = m.addr["data_ov003_022c5870"] + 36 * side + 4
    m.store(m.players + 0x30B4, side)
    m.store(flags, 4)

    def hand(*cids):
        m.store(player + 12, len(cids))
        for i, cid in enumerate(cids):
            m.store(player + 0x124 + 4 * i, cid | side << 14 | (49 + i) << 23)

    hand(WIND, WIND)
    for n in range(13):
        set_counters(m, side, n)
        available = n >= wind + (reserve if wind else 0)
        for mode, copies in ((0, 1), (1, 2)):
            result = m.call("func_ov005_022dab80", side, WIND, mode)
            expect(f"Vision Wind in hand at {n}, mode {mode}", result, copies if available else 0)

    # Vision Wind is filtered out earlier in this scan. Limiter Removal
    # reaches the counter check. Speed Energy costs 1 but needs 2.
    hand(WIND, LIMITER, ENERGY)
    for n in (1, 2, 5, 6, 7, 12):
        set_counters(m, side, n)
        m.call("func_ov005_02383a78", side)
        expected = [cid for cid, need in ((LIMITER, 6 + reserve), (ENERGY, 2)) if n >= need]
        actual = [m.call("DuelAI_GetCandidateCid", i) for i in range(3)]
        expect(f"candidates at {n}", actual, expected + [0] * (3 - len(expected)))
    m.store(flags, 0)
    m.call("func_ov005_02383a78", side)
    expect("Speed Spells disabled", m.call("DuelAI_GetCandidateCid", 0), 0)
    m.store(player + 12, 0)


def check_ai_specials(m, side):
    # A negative opponent balance asks for the actual counter total.
    for own, theirs in ((0, 6), (0, 7), (6, 0), (7, 0), (11, 5), (12, 5), (12, 6), (13, 6), (5, 13)):
        set_counters(m, 1 - side, min(theirs, 12))
        ours, other = min(own, 12), min(theirs, 12)
        for supplied in (theirs, -1):
            gap = m.call(AI_COUNTERS, side, 0x0DAF, own, supplied)
            draw = m.call(AI_COUNTERS, side, 0x0DBD, own, supplied)
            expect("Gap Storm", gap, int(abs(ours - other) >= 7))
            expect("Accelerator Draw", draw, int(ours == 12 and other <= 5))
    expect("ordinary spell", m.call(AI_COUNTERS, side, 0x12EC, 12, 0), 0)


def open_ai(root, cards):
    m = AI(root, cards)
    start, length, bss = overlays((root / "yugioh2011_eur.nds").read_bytes())["ov005"][1:4]
    code = (root / "build/arm9_ov005.bin").read_bytes()
    expect("AI length", len(code), length)
    expect("card buffers clear of AI", start + length + bss <= m.card_buffers[0], True)
    m.cpu.mem_write(start, code + bytes(bss))
    return m


def check_ai(root, cards, wind, minimum, reserve):
    m = open_ai(root, cards)
    # Angel Baton and Speed Energy control for a cost alone and a mixed requirement.
    for cid, need, cost in ((WIND, 0, wind), (RETURN, minimum, 0), (0x0DAE, 0, 4), (ENERGY, 2, 1), (LIMITER, 0, 6)):
        expect("minimum", m.call("Card_GetSpeedSpellMinimumCounters", cid), need)
        expect("cost", m.call("Card_GetSpeedSpellCounterCost", cid), cost)
        threshold = max(need, cost + (reserve if cost else 0))
        for side in (0, 1):
            for balance in range(13):
                allowed = m.call(AI_COUNTERS, side, cid, balance, 0)
                expect(f"AI {cid:#x} with {balance}", allowed, int(balance >= threshold))
                enabled = m.call("DuelAI_GainEnablesSpeedSpell", side, cid, balance, 1, 0)
                expect("enabled by one counter", enabled, int(balance < threshold <= min(12, balance + 1)))
    for side in (0, 1):
        check_ai_specials(m, side)
        check_ai_hand(m, side, wind, reserve)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--wind-cost", type=int, choices=range(13), default=2)
    parser.add_argument("--return-minimum", type=int, choices=range(13), default=3)
    parser.add_argument("--ai-reserve", type=int, choices=(0, 1), default=0,
                        help="expect the AI to keep this many counters after a positive cost")
    args = parser.parse_args()
    _, cards, decks = read_opening(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        check_ai(root, cards, args.wind_cost, args.return_minimum, args.ai_reserve)
        for side in (0, 1):
            m = deal(root, cards, decks, side)
            check_exceptions(m, side)
            check_spell(m, side, WIND, 0, args.wind_cost)
            check_spell(deal(root, cards, decks, side), side, RETURN, args.return_minimum, 0)
        print(f"{root} Speed Spells OK: both sides, 0..12, Vision Wind spends {args.wind_cost}, "
              f"Synchro Return needs {args.return_minimum}, targets, exemptions, AI reserve {args.ai_reserve}")


if __name__ == "__main__":
    main()
