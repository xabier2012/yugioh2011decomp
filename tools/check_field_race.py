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
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP

BEAST_WARRIOR, DRAGON = 12, 1
RIVALRY = 0x15F6
THOUSAND_EYES_IDOL = 0x1283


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
    """Check calls to both readers and the refresh, including those from relocated readers."""
    delta = m.addr["DuelAI_CheckRivalry"] - 0x02320B38
    lines = Path("config/eur/arm9/overlays/ov005/relocs.txt").read_text().splitlines()
    moved = {
        0x0235120C: m.addr["DuelAI_GetFieldScore"] + 0x10,
        0x0235123C: m.addr["DuelAI_GetSecondaryFieldScore"] + 0x10,
    }
    # Each caller can move independently or change its instruction offsets.
    for original, caller, size, target in (
        (0x0235126E, "DuelAI_GetFieldScoreDelta", 0x38, "DuelAI_GetFieldScore"),
        (0x02351280, "DuelAI_GetFieldScoreDelta", 0x38, "DuelAI_GetSecondaryFieldScore"),
        (0x0232AF50, "DuelAI_CheckPrimeMaterial", 0x90, "DuelAI_GetFieldScoreDelta"),
        (0x0232AF98, "DuelAI_CheckPrimeMaterial", 0x90, "DuelAI_GetCandidateFieldMask"),
    ):
        start = m.addr[caller]
        calls = [pc for pc in range(start, start + size, 2)
                 if m.word(pc) & 0xF800F800 == 0xF800F000
                 and destination("thumb_call", pc, m.word(pc)) == m.addr[target]]
        expect(f"{caller} calls to {target}", len(calls), 1)
        moved[original] = calls[0]
    for target, name, count in (
        (0x02358008, "DuelAI_GetCandidateFieldMask", 11),
        (0x0235125C, "DuelAI_GetFieldScoreDelta", 6),
        (0x023511FC, "DuelAI_GetFieldScore", 239),
        (0x0235122C, "DuelAI_GetSecondaryFieldScore", 12),
        (0x023830F4, "DuelAI_RefreshFieldScores", 15),
    ):
        suffix = f"kind:thumb_call to:{target:#010x} module:overlay(5)"
        original = [int(line.split()[0][5:], 16) for line in lines if line.endswith(suffix)]
        sites = [moved.get(pc, pc + delta) for pc in original]
        expect(f"calls to {name}", len(set(sites)), count)
        for site in sites:
            expect(f"{name} call at {site:#x}", destination("thumb_call", site, m.word(site)), m.addr[name])


def check_refresh(m):
    """Count real evaluator entries on an empty field, without replacing the score calculation."""
    passes = []
    evaluator = m.addr["DuelAI_EvaluateFieldScores"]
    counter = m.addr["gDuelResponse"] + 0x14
    original = m.word(counter)

    request_second = False

    def observe(cpu, *_):
        if request_second:
            # Supply only the request flag. Both passes still run the original evaluator.
            m.store(m.addr["data_ov003_022c412c"] + 0x64, 1)
        passes.append((m.word(cpu.reg_read(UC_ARM_REG_SP) + 4), m.word(counter)))

    hook = m.cpu.hook_add(UC_HOOK_CODE, observe, begin=evaluator, end=evaluator)
    try:
        # The reader can bypass refresh even before the ready flag has been set.
        m.call("func_ov003_022696dc", 14)
        m.call("DuelAI_GetFieldScore", 0, limit=3000000)
        expect("suppressed refresh", passes, [])
        m.call("func_ov003_02269ad4", 14)
        for side in (0, 1):
            for reader in ("DuelAI_GetFieldScore", "DuelAI_GetSecondaryFieldScore"):
                expect("empty field", m.call(reader, side, limit=3000000), 0)
        during = (original - 1) & 0xFFFFFFFF
        first = [(0, during)]
        expect("one evaluation for both sides", passes, first)
        expect("ready", m.call("func_ov003_0226969c", 12), 1)
        m.call("func_ov003_022696dc", 13)
        m.call("DuelAI_RefreshFieldScores", 1, limit=3000000)
        expect("busy flag blocks a forced refresh", passes, first)
        m.call("func_ov003_02269ad4", 13)
        m.call("DuelAI_RefreshFieldScores", 1, limit=3000000)
        expect("forced refresh", passes, first * 2)
        place(m, 0, THOUSAND_EYES_IDOL)
        request_second = True
        passes.clear()
        m.call("DuelAI_RefreshFieldScores", 1, limit=3000000)
        expect("second pass includes candidates", passes, first + [(1, during)])
        expect("second pass primary", m.call("DuelAI_GetFieldScore", 0), 0xFFFFFFFE)
        expect("second pass secondary", m.call("DuelAI_GetSecondaryFieldScore", 0), 1)
        expect("busy flag cleared", m.call("func_ov003_0226969c", 13), 0)
        expect("response counter restored", m.word(counter), original)
    finally:
        m.cpu.hook_del(hook)


def scored_fields(root, check_calls, cases, neutral, best):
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
    check_refresh(empty)

    for cid, multiple, left, right in cases:
        for owner, value in enumerate((left, right)):
            m = fresh()
            place(m, owner, cid)
            for side in (0, 1):
                if value is None:
                    # Both Thousand-Eyes Idol and the synthetic CID diverge on side 0.
                    score, secondary = ((-2, 1), (-1, -2))[side]
                else:
                    score = secondary = value if owner == side else -value
                if best:
                    score = max(score, secondary)
                if neutral and 0 < score <= 1800:
                    score = 0
                label = f"{cid:#x} on side {owner}, evaluated for {side}"
                expect(label, m.call("DuelAI_GetFieldScore", side, limit=3000000), score & 0xFFFFFFFF)
                expect(f"secondary {label}", m.call("DuelAI_GetSecondaryFieldScore", side), secondary & 0xFFFFFFFF)
                own = side == owner
                accepted = own and not multiple if score > 0 else not own and multiple
                yield m, side, label, int(accepted)


def check_rivalry(root, extra_machine, neutral, best):
    cases = (
        (DARIUS, False, 1700, 2000),
        (LAQUARI, extra_machine, 1800, 2000),
        (THOUSAND_EYES_IDOL, False, None, 2000),
        (0x0E66, True, None, 2000),
    )
    card = RETURN - 0x900
    for m, side, label, accepted in scored_fields(root, check_callers, cases, neutral, best):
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
    scores = parser.add_mutually_exclusive_group()
    scores.add_argument("--neutral-1800", action="store_true", help="treat primary scores 1 to 1800 as zero")
    scores.add_argument("--best-score", action="store_true", help="copy the higher score after the first pass")
    args = parser.parse_args()
    cards, _, archives, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        check_field(Opening(root, cards), args.laquari_machine, args.dna_first)
        check_rivalry(root, args.laquari_machine, args.neutral_1800, args.best_score)
        record_dna(root, cards, archives, slots, DRAGON, DRAGON, laquari_machine=args.laquari_machine)
        if args.machine_zombie:
            record_dna(root, cards, archives, slots, MACHINE, ZOMBIE, laquari_machine=args.laquari_machine)
        print(f"{root} OK: both sides, Rivalry, best={args.best_score}, neutral={args.neutral_1800}, "
              f"Laquari Machine={args.laquari_machine}, "
              f"DNA Machine to Zombie={args.machine_zombie}, DNA wins ties={args.dna_first}")


if __name__ == "__main__":
    main()
