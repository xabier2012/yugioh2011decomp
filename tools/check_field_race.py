"""Check field race masks, DNA Surgery and Rivalry of Warlords in linked ARM code."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import RETURN, expect
from check_dna_surgery import DARIUS, LAQUARI, MACHINE, ZOMBIE, record_dna
from check_duel_ai import DEALS, Decision
from check_duel_opening import Opening
from check_field_value import DNA, slot
from check_replay_decks import read_slots
from check_shift import destination

BEAST_WARRIOR, DRAGON = 12, 1
RIVALRY = 0x15F6


def place(m, side, cid, *, flags=0, position=1, head=0):
    m.cpu.mem_write(slot(m, side, 2), struct.pack("<5I", cid, 7, position | head << 16, 0, flags))


def check_mask(m, side, race, mask):
    expect("single race", m.call("Duel_GetFieldRace", side, 2), race)
    expect("race mask", m.call("Duel_GetFieldRaceMask", side, 2), mask)
    for value in (race, MACHINE, BEAST_WARRIOR, DRAGON):
        expect("membership", m.call("Duel_HasFieldRace", side, 2, value), mask >> value & 1)


def check_field(m, extra_machine, dna_first):
    for side in (0, 1):
        for cid in range(0x0E65, 0x0E6D):
            # Synthetic records with zero card index bracket the six switch cases.
            place(m, side, cid)
            check_mask(m, side, 0, 0x81 if 0x0E66 <= cid <= 0x0E6B else 1)
        for flag in (1, 6, 21, 26, 0, 22):
            place(m, side, 0x0E66, flags=1 << flag)
            check_mask(m, side, 0, 0x81 if flag in (0, 22) else 1)
        place(m, side, 0x0E66, position=0)
        check_mask(m, side, 0, 1)
        # A zero-order list change can coexist with Machine. A nonzero order suppresses it.
        node = m.addr["data_ov003_0229d33c"] + 10
        place(m, side, 0x0E66, head=1)
        for order in (0, 1):
            m.cpu.mem_write(node, struct.pack("<5H", 0x246E, 1, 5, order, 0))
            check_mask(m, side, 5, 0x20 if order else 0xA0)

        for cid in (LAQUARI, DARIUS):
            base = 1 << BEAST_WARRIOR
            extra = (1 << MACHINE) if extra_machine and cid == LAQUARI else 0
            place(m, side, cid)
            check_mask(m, side, BEAST_WARRIOR, base | extra)
            place(m, side, cid, flags=1 << 26)
            check_mask(m, side, BEAST_WARRIOR, base)
            place(m, side, cid, head=1)
            trap = slot(m, 1 - side, 7)
            m.cpu.mem_write(trap, struct.pack("<5I", DNA, 7, 1, DRAGON, 0))
            for order in (6, 7, 8):
                m.cpu.mem_write(node, struct.pack("<5H", 0x246E, 1, 5, order, 0))
                race = DRAGON if order < 7 or (dna_first and order == 7) else 5
                check_mask(m, side, race, 1 << race)
                expect("base race", m.call("Duel_GetFieldBaseRace", side, 2), BEAST_WARRIOR)
            m.cpu.mem_write(trap, bytes(20))


def check_callers(m):
    """Decode references to the four readers, including the moved mask test inside the unit."""
    targets = {
        0x021B8D78: "Duel_GetFieldRace",
        0x021B8D84: "Duel_GetFieldBaseRace",
        0x021B8D90: "Duel_GetFieldRaceMask",
        0x021B8E30: "Duel_HasFieldRace",
    }
    check_reader_calls(m, targets, 0x021B8E30, 187, 16)
    resolver = m.addr["Duel_ResolveFieldRace"]
    delta = m.addr["Duel_GetFieldCid"] - 0x021A36EC
    for site in (0x021B4576 + delta, 0x021B73C0 + delta, 0x021D7E9E + delta, m.addr["Duel_GetFieldRaceMask"] + 10):
        expect(f"resolver call at {site:#x}", destination("thumb_call", site, m.word(site)), resolver)
    for reader in ("Duel_GetFieldRace", "Duel_GetFieldBaseRace"):
        expect(f"{reader} Thumb pointer", m.word(m.addr[reader] + 8), resolver | 1)


def check_reader_calls(m, targets, membership, engine_count, ai_count):
    """The membership test calls the mask reader at +4, even if the whole unit moved."""
    for module, anchor, base, expected in (
        ("ov003", "Duel_GetFieldCid", 0x021A36EC, engine_count),
        ("ov005", "DuelAI_CheckRivalry", 0x02320B38, ai_count),
    ):
        delta = m.addr[anchor] - base
        path = Path("config/eur/arm9/overlays") / module / "relocs.txt"
        count = 0
        for line in path.read_text().splitlines():
            if "to:0x021b" not in line or "module:overlay(3)" not in line:
                continue
            fields = dict(item.split(":", 1) for item in line.split())
            target = int(fields["to"], 16)
            if (target & ~1) not in targets:
                continue
            original = int(fields["from"], 16)
            site = original + delta
            if original == membership + 4:
                site = m.addr[targets[membership]] + 4
            address = m.addr[targets[target & ~1]] | (target & 1)
            expect(f"{module} reference {site:#x}", destination(fields["kind"], site, m.word(site)), address)
            count += 1
        expect(f"{module} {targets[membership]} reader references", count, expected)


def check_rivalry(root, extra_machine):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)
    m = Decision(root, rom, recorder)
    check_callers(m)
    m.decide(decks, deal, local=True)
    # Initialize the AI cache while the field is still empty.
    for side in (0, 1):
        expect("empty field", m.call("func_ov005_023511fc", side, limit=3000000), 0)
    card = RETURN - 0x900
    for side in (0, 1):
        row = m.call("DuelAI_GetRule", side, m.addr["gDuelAIPhaseRules"], 455)
        expect("phase rule", m.word(row), 0x3C000 | RIVALRY)
        expect("callback", m.word(row + 4), m.addr["DuelAI_CheckRivalry"] | 1)
        for own in (False, True):
            owner = side if own else 1 - side
            m.cpu.mem_write(slot(m, 1 - owner, 2), bytes(20))
            # Control the signed AI field summary independently of the staged monster.
            summary = m.addr["data_ov003_0229deac"] + 0x25F24 + side * 0x1A0
            m.cpu.mem_write(summary, struct.pack("<h", int(own)))
            for cid, multiple in ((DARIUS, False), (LAQUARI, extra_machine), (0x0E66, True)):
                place(m, owner, cid)
                m.cpu.mem_write(card, struct.pack("<HB33x", RIVALRY, side))
                expect("AI summary", m.call("func_ov005_023511fc", side), int(own))
                expect("Rivalry decision", m.call("DuelAI_RunRule", card, 0, row, limit=3000000),
                       int(multiple != own))
                expect("paired candidate", m.call("DuelAI_CheckRivalry", card, card + 36, 0), 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--laquari-machine", action="store_true", help="expect Laquari to also count as Machine")
    parser.add_argument("--machine-zombie", action="store_true", help="also check the edited DNA Surgery callback")
    parser.add_argument("--dna-first", action="store_true", help="let DNA Surgery win ties against Piaano")
    args = parser.parse_args()
    cards, _, archives, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        check_field(Opening(root, cards), args.laquari_machine, args.dna_first)
        check_rivalry(root, args.laquari_machine)
        record_dna(root, cards, archives, slots, DRAGON, DRAGON, laquari_machine=args.laquari_machine)
        if args.machine_zombie:
            record_dna(root, cards, archives, slots, MACHINE, ZOMBIE, laquari_machine=args.laquari_machine)
        print(f"{root} OK: both sides, Rivalry, Laquari Machine={args.laquari_machine}, "
              f"DNA Machine to Zombie={args.machine_zombie}, DNA wins ties={args.dna_first}")


if __name__ == "__main__":
    main()
