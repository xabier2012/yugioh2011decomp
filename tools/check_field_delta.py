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
            expect("callback", m.word(row + 4), m.addr["DuelAI_CheckPrimeMaterial"] | 1)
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


def check_masks(m):
    """The mask lookup uses candidate identity, even for an otherwise identical copy."""
    base = m.addr["data_ov003_0229a7fc"]
    masks = m.addr["data_ov003_0229deac"] + 0x262E8
    for i in range(16):
        m.store(masks + 4 * i, 1 << (i + 16))
    for i in range(16):
        expect(f"mask {i}", m.call("DuelAI_GetCandidateFieldMask", base + 36 * i), 1 << (i + 16))
    copy = RETURN - 0xA00
    m.cpu.mem_write(copy, bytes(m.cpu.mem_read(base, 36)))
    for address in (base - 36, base + 1, base + 16 * 36, copy):
        expect(f"outside stack {address:#x}", m.call("DuelAI_GetCandidateFieldMask", address), 0)
    m.cpu.mem_write(masks, bytes(64))


def check_zone_response(m, falcon):
    """Distinguish the physical zone test from the shared final check."""
    card = RETURN - 0x900
    other = m.addr["data_ov003_0229a7fc"] + 4 * 36
    mask = m.addr["data_ov003_0229deac"] + 0x262E8 + 4 * 4
    scores = m.addr["data_ov003_0229deac"] + 0x25F24
    table = m.addr["data_ov005_02392e4c"]
    zone = 1 << (16 + 2)
    extra = 1 << (16 + 11)
    both = zone | extra
    m.cpu.mem_write(scores, bytes(8))
    trace = []
    hooks = []
    for name, label in (("func_ov005_02310d3c", "tie"), ("DuelAI_GetCandidateFieldMask", "mask"),
                        ("func_ov005_02315879_unk", "final")):
        pc = m.addr[name]
        hooks.append(m.cpu.hook_add(UC_HOOK_CODE, lambda cpu, pc, size, tag: trace.append(tag),
                                    label, begin=pc, end=pc))
    try:
        for index, cid in enumerate((PRIME_MATERIAL_DRAGON, PRIME_MATERIAL_FALCON), 68):
            row = m.call("DuelAI_GetRule", 1, table, index)
            enabled = cid == PRIME_MATERIAL_DRAGON or falcon
            # Primary score, opposing candidate's side, mask, result, observed calls.
            for score, owner, bits, answer, calls in (
                (0, 0, both, int(enabled), "tie mask final mask" if enabled else "tie"),
                (0, 0, zone, 0, "tie mask final mask" if enabled else "tie"),
                (0, 0, extra, 0, "tie mask" if enabled else "tie"),
                (0, 0, extra | (zone << 1), 0, "tie mask" if enabled else "tie"),
                (0, 1, both, 0, ""),
                (1, 0, both, 0, ""),
                (-1, 0, both, 1, "final"),
            ):
                label = f"row {index} primary {score} other {owner} mask {bits:#x}"
                m.cpu.mem_write(scores + 0x1A0, struct.pack("<4h", score, 1, 0, 0))
                m.cpu.mem_write(card, struct.pack("<HBB32x", cid, 1, 2))
                m.cpu.mem_write(other, struct.pack("<HBBxB30x", THOUSAND_EYES_IDOL, owner, 2, 1))
                m.store(mask, bits)
                trace.clear()
                expect(f"zone response {label}", m.call("DuelAI_RunRule", card, other, row), answer)
                expect(f"route {label}", trace, calls.split())
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)


def check_link(root, break_ties, falcon):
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
    check_masks(m)
    check_zone_response(m, falcon)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--break-minus-one", action="store_true", help="use secondary scores on ties at -1 too")
    parser.add_argument("--falcon-zone", action="store_true", help="also check Falcon's zone when tied")
    args = parser.parse_args()
    for root in args.links:
        check_link(root, args.break_minus_one, args.falcon_zone)
        print(f"{root} OK: 6 delta calls, 7 score pairs per side and rule, rows 68 and 69, "
              f"16 masks, break minus one={args.break_minus_one}, Falcon zone={args.falcon_zone}")


if __name__ == "__main__":
    main()
