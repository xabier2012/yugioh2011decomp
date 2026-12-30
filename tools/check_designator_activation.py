"""Exercise the D.D. Designator hand threshold on linked ARM code with staged hands."""

import argparse
import struct
from pathlib import Path

from check_designator import DESIGNATOR
from check_display_cells import expect
from check_duel_opening import Opening
from check_last_turn import STRIDE
from check_replay_decks import read_slots
from check_replay_turns import WINDOW

SHARED = (0x1462, 0x15E8, 0x1803)
WALL = 0x1EB2


def check_link(root, minimum):
    cards, _, _, _ = read_slots(root / "yugioh2011_eur.nds")
    m = Opening(root, cards)
    for side in (0, 1):
        for cid in (DESIGNATOR, *SHARED):
            check_effect(m, side, cid, minimum if cid == DESIGNATOR else 1)
    print(f"{root} Designator activation OK: minimum {minimum}, both sides, three shared conditions, Imperial Iron Wall")


def check_effect(m, side, cid, minimum):
    own = m.players + side * STRIDE
    other = m.players + (1 - side) * STRIDE
    gate = "Duel_CheckDesignatorActivation" if cid == DESIGNATOR else "Duel_CheckBothHands"
    m.cpu.mem_write(WINDOW, struct.pack("<HBB8xH22x", cid, side, 7, 2 + side))
    row = m.call("func_ov003_0224a118", WINDOW)
    expect("condition pointer", m.word(row + 12), m.addr[gate] | 1)
    wall = own + 0x34 + 5 * 20

    def probe(count, in_hand, spare, flags=None):
        # The source has instance 2 or 3. A different instance of the same name counts.
        hand = [cid | side << 14 | i << 23 for i, present in ((1, in_hand), (2, spare)) if present]
        m.store(own + 12, len(hand))
        m.cpu.mem_write(own + 0x124, struct.pack("<2I", *(hand + [0] * (2 - len(hand)))))
        m.store(other + 12, count)
        m.cpu.mem_write(wall, bytes(20))
        if flags is not None:
            m.store(wall, WALL)
            m.store(wall + 8, 1)
            m.store(wall + 16, flags)
        allowed = spare and count >= minimum and not (cid == DESIGNATOR and flags == 0)
        case = f"{cid:#x}, side {side}, opposing hand {count}, own {hand}, wall {flags}"
        for name in (gate, "Duel_CheckEffectActivation", "Duel_CheckEffectRowCondition"):
            expect(f"{name} {case}", m.call(name, WINDOW, 0), int(allowed))

    for count in sorted({0, 1, 2, 5, 6, minimum - 1, minimum}):
        for in_hand in (False, True):
            for spare in (False, True):
                probe(count, in_hand, spare)
    probe(minimum, True, True, 0)
    probe(minimum, True, True, 2)
    m.cpu.mem_write(wall, bytes(20))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--minimum", type=int, default=1)
    args = parser.parse_args()
    if not 1 <= args.minimum <= 120:
        parser.error("--minimum must be between 1 and 120")
    for root in args.links:
        check_link(root, args.minimum)


if __name__ == "__main__":
    main()
