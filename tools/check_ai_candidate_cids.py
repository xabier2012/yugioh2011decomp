"""Follow the AI's candidate order into the attack comparison with supplied scores.

Run tools/check_ai_candidate_cids.py build/eur build/eur/shift-ov005.
Use --pyramid-first with the edited build.
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import STACK, expect
from check_duel_opening import read_opening
from check_last_turn import STRIDE
from check_speed_spells import open_ai
from unicorn.arm_const import UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R7

PYRAMID = 0x153D
GOLD_DUST = 0x2480
CLEAR = "DuelAI_ClearCandidateCids"
ADD = "DuelAI_AddCandidateCid"
GET = "DuelAI_GetCandidateCid"
HAS = "DuelAI_HasCandidateCid"


def check_list(m, prefer):
    base = m.addr["data_ov003_0229deac"] + 0x262C0
    before = m.cpu.mem_read(base - 4, 40)
    try:
        m.cpu.mem_write(base - 4, b"\xAA" * 40)
        m.call(CLEAR)
        expect("clear exactly 16 entries", m.cpu.mem_read(base - 4, 40), b"\xAA" * 4 + bytes(32) + b"\xAA" * 4)
        expect("cannot insert zero", m.call(ADD, 0), 0)
        expect("zero matches free space", m.call(HAS, 0), 1)
        for i in (0, 15, 16, 0xFFFFFFFF):
            expect("empty or out of range", m.call(GET, i), 0)
        rows = [GOLD_DUST, 0x0DB3, PYRAMID] + list(range(0x1000, 0x100D))
        for cid in rows:
            expect("insert", m.call(ADD, cid), 1)
            expect("duplicate", m.call(ADD, cid), 1)
            expect("member", m.call(HAS, cid), 1)
        if prefer:
            rows[0], rows[2] = rows[2], rows[0]
        expect("no empty slots", m.call(HAS, 0), 0)
        expect("full", m.call(ADD, 0x12EC), 0)
        expect("absent", m.call(HAS, 0x12EC), 0)
        expect("all slots", [m.call(GET, i) for i in range(16)], rows)
        expect("packed list", m.cpu.mem_read(base - 4, 40), b"\xAA" * 4 + struct.pack("<16H", *rows) + b"\xAA" * 4)
        m.call(CLEAR)
        for cid in range(1, 17):
            m.call(ADD, cid)
        expect("preference cannot evict a card", m.call(ADD, PYRAMID), 0)
        expect("full list unchanged", [m.call(GET, i) for i in range(16)], list(range(1, 17)))
    finally:
        m.cpu.mem_write(base - 4, bytes(before))


def compare(m, side, order, scores):
    """Run the actual next-ID and replacement blocks, supplying the simulation in between."""
    entry = m.addr["func_ov005_02307a88"]
    current = m.addr["data_ov003_022c33b4"]
    saved = m.addr["data_ov003_022c34b0"]
    m.cpu.mem_write(STACK, bytes(0x200))
    m.store(STACK + 0x50, 0x10)
    m.store(saved, 0)
    for expected in order:
        m.run_arm((entry + 0x17A) | 1, entry + 0x2A)
        cid = m.cpu.reg_read(UC_ARM_REG_R4)
        expect("next simulation", cid, expected)
        m.cpu.mem_write(current, bytes(0xFC))
        m.store(current + 0x14, scores[cid])
        # These tags identify the copied result and plan. They are not game fields.
        m.store(current + 0xF8, cid)
        m.store(STACK + 0x20, cid)
        m.cpu.reg_write(UC_ARM_REG_R5, side)
        m.cpu.reg_write(UC_ARM_REG_R7, STACK + 0x50)
        m.run_arm((entry + 0x126) | 1, entry + 0x16E)
    winner = max(order, key=scores.get)
    expect("retained result", m.word(STACK + 0xEC + 0xF8), winner)
    expect("retained plan", m.word(saved), winner)


def check_hand(m, side, hand, prefer):
    base = m.players + side * STRIDE
    m.store(m.addr["data_ov003_0229deac"], side)
    m.store(m.players + 0x30B4, side)
    m.store(base + 12, len(hand))
    for i, cid in enumerate(hand):
        m.store(base + 0x124 + 4 * i, cid | side << 14 | (49 + i) << 23)
    cards = m.cpu.mem_read(base + 0x124, 8)
    m.call("func_ov005_02383a78", side)
    order = (PYRAMID, GOLD_DUST) if prefer else hand
    expect("hand order unchanged", m.cpu.mem_read(base + 0x124, 8), cards)
    expect("candidate order", tuple(m.call(GET, i) for i in range(3)), (*order, 0))
    for first, second in ((5, 5), (5, 6), (6, 5)):
        compare(m, side, order, {GOLD_DUST: first, PYRAMID: second})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--pyramid-first", action="store_true", help="expect Pyramid Energy to lead the list")
    args = parser.parse_args()
    _, cards, _ = read_opening(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        m = open_ai(root, cards)
        check_list(m, args.pyramid_first)
        for side in (0, 1):
            for hand in ((GOLD_DUST, PYRAMID), (PYRAMID, GOLD_DUST)):
                check_hand(m, side, hand, args.pyramid_first)
        policy = "Pyramid Energy first" if args.pyramid_first else "insertion order"
        print(f"{root} AI candidates OK: {policy}, 16 slots, both sides and hand orders, 12 comparisons")


if __name__ == "__main__":
    main()
