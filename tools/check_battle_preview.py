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

        m.store(result, side)
        word = result + 12 + side * 20
        for bit in (29, 30, 31):
            for flag in (0, 1):
                m.call(f"DuelAI_SetBattleFlag{bit}", result, side, flag)
                expect("battle flag", m.call(f"DuelAI_GetBattleFlag{bit}", result, side), flag)
                expect("flag neighbors", m.word(word), 0xFFFFFFF8 ^ ((1 - flag) << bit))
        for value, expected in ((1, 3), (0, 0), (2, 2), (1, 2), (4, 0), (-1, 3)):
            m.call("DuelAI_UpdateAttackerRank", result, value)
            expect("attacker rank", m.call("DuelAI_GetAttackerRank", result), expected)
            expect("rank neighbors", m.word(word), 0xE7FFFFF8 | expected << 27)

        m.call("DuelAI_ClearBattleCount", result, side)
        for amount, expected in ((0, 0), (30, 30), (2, 31), (-1, 30), (-31, 31)):
            m.call("DuelAI_AddBattleCount", result, side, amount)
            expect("battle count", m.call("DuelAI_GetBattleCount", result, side), expected)
            expect("count neighbors", m.word(word), 0xFFFFFF00 | expected << 3)

        m.store(word, m.word(word) & ~(3 << 25))
        entries = result + 0x18 + side * 20
        for cid, count in ((0, 0), (91, 1), (91, 1), (72, 2), (55, 2)):
            m.call("DuelAI_AddBattleEntry", result, side, cid)
            expect("entry lookup", m.call("DuelAI_HasBattleEntry", result, side, cid), int(cid in (91, 72)))
            expect("entry count and neighbors", m.word(word), 0xF9FFFFF8 | count << 25)
            expect("stored entries", m.word(entries), (0xFFFFFFFF, 0xFFFF005B, 0x0048005B)[count])
        expect("other entries intact", m.word(result + 0x18 + (1 - side) * 20), 0xFFFFFFFF)

    delta = m.addr["DuelAI_EvaluateFieldScores"] - 0x02351508
    records = Path("config/eur/arm9/overlays/ov005/relocs.txt").read_text().splitlines()
    for name, target, count in (
        ("DuelAI_PreviewBattle", 0x022F0524, 12),
        ("DuelAI_GetBattleTargetMask", 0x023512D4, 3),
        ("DuelAI_HasAttackTarget", 0x02352638, 4),
        ("DuelAI_IsAttackTarget", 0x02352678, 19),
    ):
        sites = [int(line.split()[0][5:], 16) + delta for line in records
                 if line.endswith(f"kind:thumb_call to:{target:#010x} module:overlay(5)")]
        expect(f"{name} callers", len(set(sites)), count)
        for site in sites:
            if site == 0x02351336 + delta:
                site = preview_call(m)
            expect(f"{name} call at {site:#x}", destination("thumb_call", site, m.word(site)), m.addr[name])


def check_rules(m, accepted):
    card = RETURN - 0x900
    for index, cid in enumerate((RIVALRY, GOZEN_MATCH, BATTLE_OF_THE_ELEMENTS), 455):
        row = m.call("DuelAI_GetRule", 0, m.addr["gDuelAIPhaseRules"], index)
        expect("rule CID", m.word(row), 0x3C000 | cid)
        flip = int(index == 457)
        m.cpu.mem_write(card, struct.pack("<HB3xB29x", cid, flip, flip))
        expect(f"rule {index}", m.call("DuelAI_RunRule", card, 0, row, limit=3000000), int(accepted))


def preview_call(m):
    """The mask unit can move independently of the field evaluator."""
    start = m.addr["DuelAI_GetBattleTargetMask"]
    for site in range(start, start + 0x100, 2):
        insn = m.word(site)
        if (insn & 0xF800F800 == 0xF800F000
                and destination("thumb_call", site, insn) == m.addr["DuelAI_PreviewBattle"]):
            return site
    raise SystemExit("missing battle preview in the target mask helper")


def check_cache(m, owner, accepted):
    """Compare the two readers and the cache hit, bypass and invalidation paths."""
    zones = 1 << (owner * 16 + 2)
    expect("direct attacks excluded", m.call("DuelAI_HasAttackTarget", owner, 2, 0), 0)
    expect("direct attacks included", m.call("DuelAI_HasAttackTarget", owner, 2, 1), int(accepted))
    expect("other attacker", m.call("DuelAI_HasAttackTarget", owner, 3, 1), 0)
    expect("selected attacker", m.call("DuelAI_IsAttackTarget", 1 - owner, 5, zones), int(accepted))
    expect("excluded attacker", m.call("DuelAI_IsAttackTarget", 1 - owner, 5, zones << 1), 0)
    expect("other target", m.call("DuelAI_IsAttackTarget", 1 - owner, 4, zones), 0)
    expect("ready flag", m.call("func_ov003_0226969c", 12), 1)
    entries = []
    preview = m.addr["DuelAI_PreviewBattle"]
    hook = m.cpu.hook_add(UC_HOOK_CODE, lambda *_: entries.append(1), begin=preview, end=preview)
    rejected = RETURN - 0x800
    try:
        for ready, cached in ((True, True), (True, False), (False, True)):
            if not ready:
                m.call("func_ov003_02269ad4", 12)
            entries.clear()
            m.store(rejected, 0x80000000)
            mask = m.call("DuelAI_GetBattleTargetMask", owner, 2, 5, rejected, int(cached), limit=3000000)
            expect("preview count", len(entries), int(not (ready and cached)))
            expect("direct target", mask, 32 if accepted else 0)
            expect("rejection preserves other bits", m.word(rejected), 0x80000000 | (0 if accepted else DIRECT))
    finally:
        m.cpu.hook_del(hook)


def check_position(m, cid, owner, damage, scores, *, defended=False, accept_zero=False):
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
    returned = preview_call(m) + 4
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
    accepted = accept_zero or any(damage[0])
    if not defended:
        expect(f"target mask {label}", gate, [32 if accepted else 0])
    for side, (primary, secondary) in enumerate(scores):
        data = m.addr["data_ov003_0229deac"] + 0x25F24 + side * 0x1A0
        expect(f"current and initial scores {label}", struct.unpack("<4h", m.cpu.mem_read(data, 8)),
               (primary, secondary) * 2)
        if not defended and side == owner:
            masks = struct.unpack("<II", m.cpu.mem_read(data + 12, 8))
            expect(f"cached masks {label}", masks, (0, DIRECT) if accepted else (DIRECT, 0))
    if not defended and owner == 0:
        check_rules(m, scores[0][0] > 0)
    if not defended:
        check_cache(m, owner, accepted)


def check_link(root, prefer_idol, accept_zero):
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
    favorable = ((1, 1), (-2, -2))
    check_position(first, THOUSAND_EYES_IDOL, 0, [(0, int(prefer_idol))],
                   favorable if prefer_idol or accept_zero else zero, accept_zero=accept_zero)
    check_position(fresh(), SOITSU, 0, [(0, 0)], favorable if accept_zero else zero, accept_zero=accept_zero)
    check_position(fresh(), LAQUARI, 0, [(0, 1800)], ((1800, 1800), (-1800, -1800)))
    check_position(fresh(), THOUSAND_EYES_IDOL, 1, [(2000, 0)], reverse)
    check_position(fresh(), THOUSAND_EYES_IDOL, 0, [(2000, 0)] * 2, reverse, defended=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--prefer-idol", action="store_true", help="expect one predicted point for a direct Idol attack")
    parser.add_argument("--accept-zero", action="store_true", help="accept direct attacks with zero predicted damage")
    args = parser.parse_args()
    for root in args.links:
        check_link(root, args.prefer_idol, args.accept_zero)
        print(f"{root} OK: 12 preview calls, target masks, cache, scores and rules 455-457, "
              f"prefer Idol={args.prefer_idol}, accept zero={args.accept_zero}")


if __name__ == "__main__":
    main()
