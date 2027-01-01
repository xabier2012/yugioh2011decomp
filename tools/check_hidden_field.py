"""Check hidden field estimates, cache updates and a turn-two choice against a set Skull Servant."""

import argparse
import struct
from pathlib import Path

from check_attack_target import ANSWER, GILA, NARUMI, SALIDA, SKULL, advance, card, deal
from check_display_cells import expect
from check_field_value import slot
from check_replay_decks import read_slots
from check_speed_spells import open_ai

ALLIGATOR, PEGASUS, RED_EYES, BLUE_EYES = 0x129F, 0x1270, 0x0FF8, 0x0FA7
HATS, MIRROR, UMI = 0x1362, 0x1317, 0x10F4
READERS = ("DuelAI_GetStoredFieldCid", "DuelAI_GetResolvedFieldCid", "DuelAI_GetFieldCid")


def check_stats(m, attack_bonus, defense_bonus):
    work = m.addr["data_ov003_0229deac"]
    settings = m.addr["data_ov003_022c3dd8"]
    adjustment = m.addr["data_ov003_0229912c"]
    original = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    for side in (0, 1):
        m.store(work, side * 0x10001)
        state = settings + side * 0x1A0
        percent = adjustment + side * 4
        m.store(percent, 0)
        for mode, bands in enumerate(((2000, 2600, 3000), (1800, 2400, 2800), (1600, 2200, 2600),
                                     (1300, 2000, 2400), (0, 0, 0))):
            m.store(state, (m.word(state) & ~7) | mode)
            for level, band in ((4, 0), (5, 1), (6, 1), (7, 2)):
                expect("level estimate", m.call("DuelAI_GetLevelEstimate", level), bands[band])

        m.store(state, (m.word(state) & ~7) | 3)
        for rate, stat, threshold in ((-101, 2300, 200), (-100, 2300, 200), (-25, 1500, 800),
                                      (0, 1300, 1000), (25, 1000, 1200), (100, 0, 2000), (101, 0, 2000)):
            m.store(percent, rate & 0xFFFFFFFF)
            expect("shared estimate", m.call("DuelAI_EstimateMonsterStat", 4), stat)
            expect("battle threshold", m.call("DuelAI_AdjustBattleThreshold", 1000), threshold)
            expect("hidden ATK", m.call("DuelAI_EstimateHiddenAttack", 1 - side, 4), stat + attack_bonus)
            expect("hidden DEF", m.call("DuelAI_EstimateHiddenDefense", 1 - side, 4), stat + defense_bonus)

        # Synthetic card ID for a branch absent from the European name table.
        m.store(percent, 0)
        m.cpu.mem_write(slot(m, 1 - side, 5), struct.pack("<5I", 0x0E30 | (1 - side) << 14 | 5 << 23, 7, 1, 0, 256))
        expect("double before bonus", m.call("DuelAI_EstimateHiddenDefense", 1 - side, 4), 2600 + defense_bonus)
        expect("other side", m.call("DuelAI_EstimateHiddenDefense", side, 4), 1300 + defense_bonus)
        m.cpu.mem_write(0x02000000, original)


def check_records(root, low, attack_bonus, defense_bonus):
    cards = read_slots(root / "yugioh2011_eur.nds")[0]
    m = open_ai(root, cards)
    check_stats(m, attack_bonus, defense_bonus)
    work = m.addr["data_ov003_0229deac"]

    def place(side, zone, cid, value=0, flags=0):
        m.cpu.mem_write(slot(m, side, zone), struct.pack("<5I", cid | side << 14 | zone << 23, 7, 0, value, flags))

    for side in (0, 1):
        m.store(work, (1 - side) * 0x10001)
        for cid, value, level, seen in (
            (SKULL, 0, 1, low), (ALLIGATOR, 0, 4, low), (0x139C, 0, 5, PEGASUS),
            (PEGASUS, 0, 6, PEGASUS), (RED_EYES, 0, 7, RED_EYES), (BLUE_EYES, 0, 8, RED_EYES),
            (0x1838, 1, 4, low), (0x1CB2, 1, 4, low), (0x1864, 1, 6, PEGASUS),
        ):
            place(side, 2, cid, value)
            expect("effective level", m.call("DuelAI_GetHiddenMonsterLevel", side, 2, cid), level)
            expect("masked ID", m.call("DuelAI_GetFieldCid", side, 2), seen)
            expect("physical ID", m.call("Duel_GetFieldCid", side, 2), cid)
            place(side, 2, cid, value, 0x100)
            expect("revealed", m.call("DuelAI_GetStoredFieldCid", side, 2), cid)

        for zone, seen in ((0, low), (4, low), (5, MIRROR), (9, MIRROR), (10, UMI), (11, SKULL)):
            place(side, zone, SKULL)
            for name in READERS:
                expect(f"{name} zone {zone}", m.call(name, side, zone), seen)
        expect("empty", m.call("DuelAI_MaskFieldCid", side, 2, 0), 0)
        expect("outside field", m.call("DuelAI_MaskFieldCid", side, -1, SKULL), SKULL)
        m.store(work, side * 0x10001)
        expect("own perspective", m.call("DuelAI_GetFieldCid", side, 0), SKULL)

    # Magical Hats can supply a real monster as the identity of a hidden Spell or Trap.
    place(0, 2, MIRROR)
    m.call("Duel_RegisterSlotEffect", 0, 2, 5, HATS, 0)
    expect("no matching monster", m.call("DuelAI_GetFieldCid", 0, 2), low)
    place(0, 3, SKULL)
    m.call("Duel_RegisterSlotEffect", 0, 3, 5, HATS, 0)
    for zone in (2, 3):
        expect("Hats identity", m.call("DuelAI_GetFieldCid", 0, zone), SKULL)
    expect("unchanged trap", m.call("Duel_GetFieldCid", 0, 2), MIRROR)

    row = m.call("func_ov005_022cc958", 0, 2)
    for name, args, cid, value, dirty in (
        ("DuelAI_SetFieldCid", (GILA,), GILA, 0, True),
        ("DuelAI_SetFieldCid", (GILA,), GILA, 0, False),
        ("DuelAI_SetFieldEffectValue", (11,), GILA, 11, True),
        ("DuelAI_SetFieldEffectValue", (11,), GILA, 11, False),
        ("DuelAI_ClearFieldCid", (), 0, 11, False),
    ):
        m.cpu.mem_write(row + 0x26, b"\x06")
        m.call(name, 0, 2, *args)
        expect("field ID and instance", m.word(slot(m, 0, 2)), cid | 2 << 23)
        expect("effect value", m.word(slot(m, 0, 2) + 12), value)
        expect("refresh bit", m.cpu.mem_read(row + 0x26, 1)[0], 6 | dirty << 4)
    print(f"{root} OK: both sides, visibility, level bands, Magical Hats and field changes")


def check_profile(m, opponent, capped):
    """Probe the real LP rule and isolate the participant selector in a copy of the position."""
    setup = m.addr["gDuelSetup"]
    work = m.addr["data_ov003_0229deac"]
    state = m.addr["data_ov003_022c3dd8"] + 0x1A0
    percent = m.addr["data_ov003_0229912c"] + 4
    before = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    expect("participant and row", (m.word(setup + 0xDC), m.word(setup + 0xEC)), (opponent.participant, opponent.row))
    expect("AI perspective", m.word(work) & 0xFFFF, 1)
    expect("stored mode", m.word(state) & 7, 3)
    expect("percentage", m.word(percent), 0)
    expect("battle threshold", m.call("DuelAI_AdjustBattleThreshold", 1000), 1000)
    if opponent == SALIDA:
        m.cpu.mem_write(0x02000000, before)
        return

    for lp, trap, mode in ((300, 0, 0), (301, 0, 1), (999, 0, 1), (1000, 0, 2), (2499, 0, 2), (2500, 0, 3),
                           (8000, 0x130C, 0), (8000, 0x1720, 0), (8000, MIRROR, 3)):
        m.cpu.mem_write(0x02000000, before)
        m.store(m.players + 0xB3C, lp)
        if trap:
            m.cpu.mem_write(slot(m, 0, 5), struct.pack("<5I", trap | 5 << 23, 7, 1, 0, 256))
        m.call("func_ov005_0238462c", 1)
        expect("mode after field evaluation", m.word(state) & 7, mode)
        effective = min(mode, 1) if capped else mode
        for level, bands in ((4, (2000, 1800, 1600, 1300)), (6, (2600, 2400, 2200, 2000)),
                             (7, (3000, 2800, 2600, 2400))):
            expect("effective band", m.call("DuelAI_GetLevelEstimate", level), bands[effective])
        expect("unchanged mode", m.word(state) & 7, mode)

    # Narumi and Salida share the last three digits of their participant IDs.
    for offset, value in ((0x80, 1), (0xBC, 1), (0x464, 1), (0xE8, 1), (0xDC, SALIDA.participant),
                          (0xEC, SALIDA.row)):
        m.cpu.mem_write(0x02000000, before)
        m.store(setup + offset, value)
        expect("selector", m.call("DuelAI_GetLevelEstimate", 4), 1800 if capped and offset == 0xEC else 1300)
    m.cpu.mem_write(0x02000000, before)
    m.store(work, 0)
    expect("player perspective", m.call("DuelAI_GetLevelEstimate", 4), 1300)
    m.cpu.mem_write(0x02000000, before)


def check_duel(root, fixed, high, defense_bonus, profile=None, opponent=NARUMI):
    m = deal(root, fixed, opponent)
    capped = profile == "narumi" and opponent == NARUMI
    expect("draw", m.advance(31)[-1], (31, (4, 1, 0, 0xFFFFFFFF)))
    m.call(ANSWER, 0, 13, 0, 12)
    expect("main", m.advance(67)[-1], (67, (4, 2, 0, 0)))
    m.call(ANSWER, 0, 11, 2, 6)
    expect("set Skull Servant", advance(m, 72)[-1], (72, (4, 7, 24, 0xFFFFFFFF)))
    m.call(ANSWER, 0, 2, 0, 11)
    expect("back to main", advance(m, 87)[-1], (87, (4, 2, 0, 0)))
    m.call("func_ov003_0224c4cc", 5)
    events = advance(m, 260)
    field = slot(m, 0, 2)
    expect("actual defender", card(m.word(field)), (SKULL, 24))
    expect("face down", m.word(field + 8) & 0xFFFF, 0)
    expect("assumed CID", m.call("DuelAI_GetFieldCid", 0, 2), BLUE_EYES if high else ALLIGATOR)
    row = m.call("func_ov005_022cc958", 0, 2)
    if profile:
        check_profile(m, opponent, capped)
    attack = 2400 if high else 1800 if capped else 1300
    defense = attack + defense_bonus
    expect("current and base ATK and DEF", struct.unpack("<4i", m.cpu.mem_read(row + 16, 16)),
           (attack, defense, attack, defense))
    before = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    m.store(field + 16, m.word(field + 16) | 0x100)
    m.call("DuelAI_RefreshBattleRecord", 0, 2, row)
    expect("revealed identity", m.call("DuelAI_GetFieldCid", 0, 2), SKULL)
    expect("revealed ATK and DEF", struct.unpack("<4i", m.cpu.mem_read(row + 16, 16)), (300, 200, 300, 200))
    m.cpu.mem_write(0x02000000, before)
    events += advance(m, 520 if opponent == SALIDA else 440)
    actions = [(t, event) for t, event in events if event[0] in (12, 32)]
    if opponent == SALIDA:
        expect("Salida attacks", actions, [])
        expect("Salida defender remains", card(m.word(field)), (SKULL, 24))
        expect("Salida field", [card(m.word(slot(m, 1, z))) for z in (2, 6, 7, 8)],
               [(5503, 31), (7013, 73), (6782, 71), (6278, 69)])
        expect("Salida turn three", (501, (4, 1, 0, 0xFFFFFFFF)) in events, True)
    elif high or defense_bonus or capped:
        expect("no attack", actions, [])
        expect("defender remains", card(m.word(field)), (SKULL, 24))
        if defense_bonus:
            expect("Dino summoned", (202, (26, 65605, 23, 16389)) in events, True)
            dino = slot(m, 1, 2)
            expect("Jurrac Dino", card(m.word(dino)), (0x2173, 69))
            expect("face-up attack", m.word(dino + 8) & 0xFFFF, 1)
            expect("Seismic Shockwave", card(m.word(slot(m, 1, 7))), (0x1AA9, 31))
            expect("set back row", (299, (26, 262175, 23, 15)) in events, True)
        if capped:
            for zone, expected in ((2, (8565, 73)), (7, (6825, 31))):
                placed = slot(m, 1, zone)
                expect("Narumi set card", card(m.word(placed)), expected)
                expect("face down", m.word(placed + 8) & 0xFFFF, 0)
        draw_tick = 353 if defense_bonus else 413
        expect("turn three", (draw_tick, (4, 1, 0, 0xFFFFFFFF)) in events, True)
    else:
        expect("Guaiba summoned", (202, (26, 65599, 279, 16389)) in events, True)
        expect("Guaiba attacks", actions, [(279, (12, 513, 0, 0xFFFFFFFF)), (287, (12, 513, 0, 2)),
                                           (343, (32, 0, 2, 24))])
        expect("vacated", m.word(field), 0)
        expect("graveyard", card(m.word(m.players + 0x55C)), (SKULL, 24))
    expect("LP", (m.word(m.players), m.word(m.players + 0xB3C)), (8000, 8000))
    result = "destroyed" if actions else "survives"
    print(f"{root} OK: {opponent.name.decode()} estimated {attack}/{defense}, Skull Servant {result}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--blue-eyes", action="store_true", help="expect Blue-Eyes as the low-level substitute")
    parser.add_argument("--fixed-deal", action="store_true", help="require side 0 and seed 44967 from story code")
    parser.add_argument("--records-only", action="store_true", help="check only field readers and writers")
    parser.add_argument("--attack-bonus", type=int, default=0, help="expected ATK bonus for --records-only")
    parser.add_argument("--defense-bonus", type=int, default=0, help="expected DEF bonus, 1100 for the edited duel")
    parser.add_argument("--profiles", choices=("original", "narumi"),
                        help="compare two shop opponents with no cap or participant 31 capped at mode 1")
    args = parser.parse_args()
    if args.profiles and (args.records_only or args.blue_eyes or args.attack_bonus or args.defense_bonus):
        parser.error("--profiles requires both duels and the original substitute and bonuses")
    if not (0 <= args.attack_bonus <= 3000 and 0 <= args.defense_bonus <= 3000):
        parser.error("bonuses must be between 0 and 3000")
    if not args.records_only and (args.attack_bonus or args.defense_bonus not in (0, 1100)
                                  or (args.blue_eyes and args.defense_bonus)):
        parser.error("the duel covers the original, --blue-eyes or --defense-bonus 1100 separately")
    check_records(args.link, BLUE_EYES if args.blue_eyes else ALLIGATOR, args.attack_bonus, args.defense_bonus)
    if not args.records_only:
        check_duel(args.link, args.fixed_deal, args.blue_eyes, args.defense_bonus, args.profiles)
        if args.profiles:
            check_duel(args.link, args.fixed_deal, False, 0, args.profiles, SALIDA)


if __name__ == "__main__":
    main()
