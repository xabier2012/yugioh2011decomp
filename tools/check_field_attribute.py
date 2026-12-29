"""Exercise field attributes and the two AI phase rules that share the Gozen Match callback."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import RETURN, expect
from check_duel_ai import DEALS, Decision
from check_duel_opening import Opening
from check_field_race import check_reader_calls, place
from check_field_value import slot
from check_replay_decks import read_slots

DORIADO, ELECTRUM, LIGHT_AND_DARKNESS = 0x18C7, 0x19EF, 0x1AA5
DARK_SIMORGH, SPHERE_OF_CHAOS, DNA_TRANSPLANT = 0x1E5A, 0x1E9E, 0x171F
BLUE_EYES = 0x0FA7
LIGHT, DARK, WATER = 1, 2, 3
GOZEN_MATCH, BATTLE_OF_THE_ELEMENTS = 0x1EFE, 0x20AD
READERS = {
    0x021B92A4: "Duel_GetFieldAttribute",
    0x021B92B0: "Duel_GetFieldBaseAttribute",
    0x021B92BC: "Duel_GetFieldAttributeMask",
    0x021B938C: "Duel_HasFieldAttribute",
}


def check_mask(m, side, base, current, mask):
    expect("base attribute", m.call("Duel_GetFieldBaseAttribute", side, 2), base)
    expect("single attribute", m.call("Duel_GetFieldAttribute", side, 2), current)
    expect("attribute mask", m.call("Duel_GetFieldAttributeMask", side, 2), mask)
    for value in range(8):
        expect(f"attribute {value}", m.call("Duel_HasFieldAttribute", side, 2, value), mask >> value & 1)


def check_field(m, dark_only, blue_wind):
    for side in (0, 1):
        for cid, base, mask in (
            (0, 0, 0),
            (BLUE_EYES, LIGHT, 0x42 if blue_wind else 0x02),
            (DORIADO, LIGHT, 0x7A),
            (ELECTRUM, LIGHT, 0x7A),
            (LIGHT_AND_DARKNESS, LIGHT, 0x06),
            (SPHERE_OF_CHAOS, DARK, 0x06),
            (DARK_SIMORGH, DARK, 0x04 if dark_only else 0x44),
        ):
            place(m, side, cid)
            expect("printed attribute", m.call("Card_GetAttribute", cid), base)
            check_mask(m, side, base, base, mask)
        for flag in (1, 6, 21, 26, 0, 22):
            place(m, side, DORIADO, flags=1 << flag)
            check_mask(m, side, LIGHT, LIGHT, 0x7A if flag in (0, 22) else 0x02)
        place(m, side, DORIADO, position=0)
        check_mask(m, side, LIGHT, LIGHT, 0x02)

        # Stage a WATER declaration in the other player's spell/trap zone.
        trap = slot(m, 1 - side, 7)
        place(m, side, DARK_SIMORGH)
        for order, flags in ((0, 0), (7, 0), (7, 1 << 26)):
            m.cpu.mem_write(trap, struct.pack("<5I", DNA_TRANSPLANT, order, 1, WATER, flags))
            applied = order != 0 and not flags
            result = RETURN - 0x980
            current = WATER if applied else DARK
            expect("resolver", m.call("Duel_ResolveFieldAttribute", side, 2, result), current)
            expect("winning order", m.word(result), order if applied else 0)
            mask = 1 << WATER if applied else (0x04 if dark_only else 0x44)
            check_mask(m, side, DARK, current, mask)
        m.cpu.mem_write(trap, bytes(20))


def check_rules(root, dark_only, blue_wind):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)
    m = Decision(root, rom, recorder)
    check_reader_calls(m, READERS, 0x021B938C, 137, 35)
    m.decide(decks, deal, local=True)
    for side in (0, 1):
        expect("empty field", m.call("func_ov005_023511fc", side, limit=3000000), 0)

    card = RETURN - 0x900
    for side in (0, 1):
        for index, rule in ((456, GOZEN_MATCH), (457, BATTLE_OF_THE_ELEMENTS)):
            row = m.call("DuelAI_GetRule", side, m.addr["gDuelAIPhaseRules"], index)
            expect("rule", m.word(row), 0x3C000 | rule)
            expect("callback", m.word(row + 4), m.addr["DuelAI_CheckGozenMatch"] | 1)
            for own in (False, True):
                owner = side if own else 1 - side
                m.cpu.mem_write(slot(m, 1 - owner, 2), bytes(20))
                # Supply the signed field summary after the empty-field initialization.
                summary = m.addr["data_ov003_0229deac"] + 0x25F24 + side * 0x1A0
                m.cpu.mem_write(summary, struct.pack("<h", int(own)))
                for cid, multiple in ((BLUE_EYES, blue_wind), (DARK_SIMORGH, not dark_only), (DORIADO, True)):
                    place(m, owner, cid)
                    flip = int(index == 457)
                    m.cpu.mem_write(card, struct.pack("<HB3xB29x", rule, side ^ flip, flip))
                    expect("AI summary", m.call("func_ov005_023511fc", side), int(own))
                    expect(f"rule {index} for {cid:#x}", m.call("DuelAI_RunRule", card, 0, row, limit=3000000),
                           int(multiple != own))
                    expect("second candidate", m.call("DuelAI_CheckGozenMatch", card, card + 36, 0), 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    edit = parser.add_mutually_exclusive_group()
    edit.add_argument("--blue-wind", action="store_true", help="expect Blue-Eyes to count as WIND too")
    edit.add_argument("--dark-only", action="store_true", help="expect Dark Simorgh without the extra WIND bit")
    args = parser.parse_args()
    for root in args.links:
        cards = read_slots(root / "yugioh2011_eur.nds")[0]
        check_field(Opening(root, cards), args.dark_only, args.blue_wind)
        check_rules(root, args.dark_only, args.blue_wind)
        print(f"{root} OK: 172 references, both sides, DNA Transplant and two AI rules, "
              f"Dark Simorgh DARK only={args.dark_only}, Blue-Eyes WIND={args.blue_wind}")


if __name__ == "__main__":
    main()
