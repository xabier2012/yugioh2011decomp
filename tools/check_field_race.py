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


def check_score_calls(m):
    """Check every call to the two readers, even when the second entry moves independently."""
    delta = m.addr["DuelAI_CheckRivalry"] - 0x02320B38
    lines = Path("config/eur/arm9/overlays/ov005/relocs.txt").read_text().splitlines()
    for target, name, count in (
        (0x023511FC, "DuelAI_GetFieldScore", 239),
        (0x0235122C, "DuelAI_GetSecondaryFieldScore", 12),
    ):
        suffix = f"kind:thumb_call to:{target:#010x} module:overlay(5)"
        sites = [int(line.split()[0][5:], 16) + delta for line in lines if line.endswith(suffix)]
        expect(f"calls to {name}", len(set(sites)), count)
        for site in sites:
            expect(f"{name} call at {site:#x}", destination("thumb_call", site, m.word(site)), m.addr[name])


def scored_fields(root, check_calls, cases, neutral):
    """Start each position before the first evaluation. Changing a slot leaves cached results behind."""
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)

    def fresh():
        m = Decision(root, rom, recorder)
        m.decide(decks, deal, local=True)
        return m

    empty = fresh()
    check_calls(empty)
    check_score_calls(empty)
    for side in (0, 1):
        for reader in ("DuelAI_GetFieldScore", "DuelAI_GetSecondaryFieldScore"):
            expect("empty field", empty.call(reader, side, limit=3000000), 0)

    for cid, multiple, left, right in cases:
        for owner, value in enumerate((left, right)):
            m = fresh()
            place(m, owner, cid)
            for side in (0, 1):
                if value is None:
                    # Zero-index synthetic card. The two evaluations diverge in this position.
                    score, secondary = ((-2, 1), (-1, -2))[side]
                else:
                    score = secondary = value if owner == side else -value
                if neutral and 0 < score <= 1800:
                    score = 0
                label = f"{cid:#x} on side {owner}, evaluated for {side}"
                expect(label, m.call("DuelAI_GetFieldScore", side, limit=3000000), score & 0xFFFFFFFF)
                expect(f"secondary {label}", m.call("DuelAI_GetSecondaryFieldScore", side), secondary & 0xFFFFFFFF)
                own = side == owner
                accepted = own and not multiple if score > 0 else not own and multiple
                yield m, side, label, int(accepted)


def check_rivalry(root, extra_machine, neutral):
    cases = ((DARIUS, False, 1700, 2000), (LAQUARI, extra_machine, 1800, 2000), (0x0E66, True, None, 2000))
    card = RETURN - 0x900
    for m, side, label, accepted in scored_fields(root, check_callers, cases, neutral):
        row = m.call("DuelAI_GetRule", side, m.addr["gDuelAIPhaseRules"], 455)
        expect("phase rule", m.word(row), 0x3C000 | RIVALRY)
        expect("callback", m.word(row + 4), m.addr["DuelAI_CheckRivalry"] | 1)
        m.cpu.mem_write(card, struct.pack("<HB33x", RIVALRY, side))
        expect(f"Rivalry {label}", m.call("DuelAI_RunRule", card, 0, row, limit=3000000), accepted)
        expect("paired candidate", m.call("DuelAI_CheckRivalry", card, card + 36, 0), 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--laquari-machine", action="store_true", help="expect Laquari to also count as Machine")
    parser.add_argument("--machine-zombie", action="store_true", help="also check the edited DNA Surgery callback")
    parser.add_argument("--dna-first", action="store_true", help="let DNA Surgery win ties against Piaano")
    parser.add_argument("--neutral-1800", action="store_true", help="treat primary scores 1 to 1800 as zero")
    args = parser.parse_args()
    cards, _, archives, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        check_field(Opening(root, cards), args.laquari_machine, args.dna_first)
        check_rivalry(root, args.laquari_machine, args.neutral_1800)
        record_dna(root, cards, archives, slots, DRAGON, DRAGON, laquari_machine=args.laquari_machine)
        if args.machine_zombie:
            record_dna(root, cards, archives, slots, MACHINE, ZOMBIE, laquari_machine=args.laquari_machine)
        print(f"{root} OK: both sides, Rivalry, neutral={args.neutral_1800}, Laquari Machine={args.laquari_machine}, "
              f"DNA Machine to Zombie={args.machine_zombie}, DNA wins ties={args.dna_first}")


if __name__ == "__main__":
    main()
