"""Trace AI battle predictions through the field evaluator and phase rules 455 to 457."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import ARGS, RETURN, expect
from check_dna_surgery import LAQUARI
from check_duel_ai import DEALS, Decision
from check_field_attribute import BATTLE_OF_THE_ELEMENTS, GOZEN_MATCH
from check_field_race import RIVALRY, THOUSAND_EYES_IDOL, place
from check_field_value import slot
from check_shift import destination
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP

SOITSU = 0x190B
DIRECT = 1 << (2 * 6 + 5)


def check_result(m):
    """Use nonzero neighboring bits and exercise the direct attack boundary on both sides."""
    result = RETURN - 0x900
    for side in (0, 1):
        m.cpu.mem_write(result, bytes([0xFF]) * 48)
        m.store(result, 1 - side)
        for zone in (4, 5, 0):
            m.call("DuelAI_SetBattleZone", result, side, zone)
            expect("zone", m.call("DuelAI_GetBattleZone", result, side), zone)
            expect("zone neighbors", m.word(result + 12 + side * 20), 0xFFFFFFF8 | zone)
            expect("direct attack", m.call("DuelAI_IsDirectAttack", result), int(zone >= 5))
        m.call("DuelAI_SetBattleStatus", result, side, 6)
        expect("status", m.call("DuelAI_GetBattleStatus", result, side), 6)
        expect("status neighbors", m.word(result + 8 + side * 20), 0xFFFFFFF6)
        expect("other side", m.call("DuelAI_GetBattleStatus", result, 1 - side), 15)

    delta = m.addr["DuelAI_EvaluateFieldScores"] - 0x02351508
    records = Path("config/eur/arm9/overlays/ov005/relocs.txt").read_text().splitlines()
    sites = [int(line.split()[0][5:], 16) + delta for line in records
             if line.endswith("kind:thumb_call to:0x022f0524 module:overlay(5)")]
    expect("preview callers", len(set(sites)), 12)
    for site in sites:
        expect(f"preview call at {site:#x}", destination("thumb_call", site, m.word(site)),
               m.addr["DuelAI_PreviewBattle"])


def check_rules(m, accepted):
    card = RETURN - 0x900
    for index, cid in enumerate((RIVALRY, GOZEN_MATCH, BATTLE_OF_THE_ELEMENTS), 455):
        row = m.call("DuelAI_GetRule", 0, m.addr["gDuelAIPhaseRules"], index)
        expect("rule CID", m.word(row), 0x3C000 | cid)
        flip = int(index == 457)
        m.cpu.mem_write(card, struct.pack("<HB3xB29x", cid, flip, flip))
        expect(f"rule {index}", m.call("DuelAI_RunRule", card, 0, row, limit=3000000), int(accepted))


def check_position(m, cid, owner, damage, scores, *, defended=False):
    place(m, owner, cid)
    if defended:
        place(m, 1, LAQUARI)

    def state():
        return [(m.word(m.players + 0xB3C * s), bytes(m.cpu.mem_read(slot(m, s, 2), 20))) for s in (0, 1)]

    before = state()
    attacks = []
    results = []
    gate = []
    preview = m.addr["DuelAI_PreviewBattle"]
    # Immediately after the simulation, and just before updating the primary maximum.
    returned = m.addr["func_ov005_023512d4"] + 0x66
    branch = m.addr["DuelAI_EvaluateFieldScores"] + (0x0235227A - 0x02351508)

    def observe(cpu, pc, *_):
        if pc == preview:
            attacks.append(tuple(cpu.reg_read(reg) for reg in ARGS[:4]))
        elif pc == returned:
            address = attacks[-1][3]
            results.append((m.word(address + 0x10), m.word(address + 0x24)))
        else:
            gate.append(m.word(cpu.reg_read(UC_ARM_REG_SP) + 0x88))

    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc) for pc in (preview, returned, branch)]
    try:
        m.call("DuelAI_GetFieldScore", 0, limit=3000000)
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)
    label = f"{cid:#x}, side {owner}, defended={defended}"
    expect(f"targets {label}", [a[:3] for a in attacks], [(0, 2, 2), (1, 2, 2)] if defended else [(owner, 2, 5)])
    expect(f"predicted damage {label}", results, damage)
    expect(f"life and cards {label}", state(), before)
    if not defended:
        expect(f"target mask {label}", gate, [32 if any(damage[0]) else 0])
    for side, (primary, secondary) in enumerate(scores):
        data = m.addr["data_ov003_0229deac"] + 0x25F24 + side * 0x1A0
        expect(f"current and initial scores {label}", struct.unpack("<4h", m.cpu.mem_read(data, 8)),
               (primary, secondary) * 2)
        if not defended and side == owner:
            masks = struct.unpack("<II", m.cpu.mem_read(data + 12, 8))
            expect(f"cached masks {label}", masks, (0, DIRECT) if any(damage[0]) else (DIRECT, 0))
    if not defended and owner == 0:
        check_rules(m, scores[0][0] > 0)


def check_link(root, prefer_idol):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)

    def fresh():
        m = Decision(root, rom, recorder)
        m.decide(decks, deal, local=True)
        return m

    zero = ((-2, 1), (-1, -2))
    reverse = ((-2000, -2000), (2000, 2000))
    first = fresh()
    check_result(first)
    check_position(first, THOUSAND_EYES_IDOL, 0, [(0, int(prefer_idol))],
                   ((1, 1), (-2, -2)) if prefer_idol else zero)
    check_position(fresh(), SOITSU, 0, [(0, 0)], zero)
    check_position(fresh(), LAQUARI, 0, [(0, 1800)], ((1800, 1800), (-1800, -1800)))
    check_position(fresh(), THOUSAND_EYES_IDOL, 1, [(2000, 0)], reverse)
    check_position(fresh(), THOUSAND_EYES_IDOL, 0, [(2000, 0)] * 2, reverse, defended=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--prefer-idol", action="store_true", help="expect one predicted point for a direct Idol attack")
    args = parser.parse_args()
    for root in args.links:
        check_link(root, args.prefer_idol)
        print(f"{root} OK: 12 preview calls, target masks, field scores and rules 455-457, prefer Idol={args.prefer_idol}")


if __name__ == "__main__":
    main()
