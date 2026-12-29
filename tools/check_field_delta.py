"""Exercise AI score ties and the Prime Material rules in linked ARM code."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import RETURN, expect
from check_duel_ai import DEALS, Decision
from check_field_race import THOUSAND_EYES_IDOL, check_score_calls
from unicorn import UC_HOOK_CODE

PRIME_MATERIAL_DRAGON = 0x1D8F
PRIME_MATERIAL_FALCON = 0x1FCC


def check_rules(m, side, break_ties):
    card = RETURN - 0x900
    other = card + 0x40
    table = m.addr["data_ov005_02392e4c"]
    scores = m.addr["data_ov003_0229deac"] + 0x25F24 + side * 0x1A0
    # A primary tie at zero reaches a side-dependent check in this deal.
    zero_response = 1 - side
    m.cpu.mem_write(m.addr["data_ov003_0229deac"] + 0x25F24 + (1 - side) * 0x1A0, bytes(8))
    # Current pair, initial pair, expected difference, secondary reads and rule response.
    cases = (
        ((-2, 1, -2, 0), 1, 1, 0),
        ((-2, 0, -2, 1), -1, 1, 1),
        ((-1, 1, -1, 0), int(break_ties), int(break_ties), int(not break_ties)),
        ((-1, 0, -1, 1), -int(break_ties), int(break_ties), 1),
        ((0, 1, 0, 0), 0, 0, zero_response),
        ((-1, 0, -2, 1), 1, 0, 0),
        ((-2, 1, -1, 0), -1, 0, 1),
    )
    reads = []
    secondary = m.addr["DuelAI_GetSecondaryFieldScore"]
    hook = m.cpu.hook_add(UC_HOOK_CODE, lambda *_: reads.append(1), begin=secondary, end=secondary)
    try:
        for index, cid in enumerate((PRIME_MATERIAL_DRAGON, PRIME_MATERIAL_FALCON), 68):
            row = m.call("DuelAI_GetRule", side, table, index)
            expect("rule CID", m.word(row), 0x3C000 | cid)
            expect("callback", m.word(row + 4), m.addr["func_ov005_0232af41_unk"] | 1)
            for values, delta, count, response in cases:
                label = f"row {index} side {side} scores {values}"
                m.cpu.mem_write(scores, struct.pack("<4h", *values))
                m.cpu.mem_write(card, struct.pack("<HB33x", cid, side))
                m.cpu.mem_write(other, struct.pack("<HBBxB30x", THOUSAND_EYES_IDOL, 1 - side, 2, 1))
                reads.clear()
                expect(f"delta {label}", m.call("DuelAI_GetFieldScoreDelta", side), delta & 0xFFFFFFFF)
                expect(f"secondary {label}", len(reads), count)
                reads.clear()
                expect(f"response {label}", m.call("DuelAI_RunRule", card, other, row), response)
                expect(f"secondary in rule {label}", len(reads), count)
    finally:
        m.cpu.hook_del(hook)


def check_link(root, break_ties):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)
    m = Decision(root, rom, recorder)
    m.decide(decks, deal, local=True)
    check_score_calls(m)
    # Keep the prepared scores while running the original readers and both callbacks.
    m.call("func_ov003_022696dc", 14)
    for side in (0, 1):
        check_rules(m, side, break_ties)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--break-minus-one", action="store_true", help="use secondary scores on ties at -1 too")
    args = parser.parse_args()
    for root in args.links:
        check_link(root, args.break_minus_one)
        print(f"{root} OK: 6 delta calls, 7 score pairs per side and rule, rows 68 and 69, "
              f"break minus one={args.break_minus_one}")


if __name__ == "__main__":
    main()
