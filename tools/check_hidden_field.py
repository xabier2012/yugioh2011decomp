"""Check hidden field estimates, cache updates and a turn-two choice against a set Skull Servant."""

import argparse
import struct
from pathlib import Path

from check_attack_target import ANSWER, GILA, NARUMI, SKULL, advance, card, deal
from check_display_cells import expect
from check_field_value import slot
from check_replay_decks import read_slots
from check_speed_spells import open_ai

ALLIGATOR, PEGASUS, RED_EYES, BLUE_EYES = 0x129F, 0x1270, 0x0FF8, 0x0FA7
HATS, MIRROR, UMI = 0x1362, 0x1317, 0x10F4
READERS = ("DuelAI_GetStoredFieldCid", "DuelAI_GetResolvedFieldCid", "DuelAI_GetFieldCid")


def check_records(root, low):
    cards = read_slots(root / "yugioh2011_eur.nds")[0]
    m = open_ai(root, cards)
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


def check_duel(root, fixed, high):
    m = deal(root, fixed, NARUMI)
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
    estimate = 2400 if high else 1300
    expect("cached ATK and DEF", (m.word(row + 16), m.word(row + 20)), (estimate, estimate))
    events += advance(m, 440)
    actions = [(t, event) for t, event in events if event[0] in (12, 32)]
    if high:
        expect("no attack", actions, [])
        expect("defender remains", card(m.word(field)), (SKULL, 24))
        expect("turn three", (413, (4, 1, 0, 0xFFFFFFFF)) in events, True)
    else:
        expect("Guaiba summoned", (202, (26, 65599, 279, 16389)) in events, True)
        expect("Guaiba attacks", actions, [(279, (12, 513, 0, 0xFFFFFFFF)), (287, (12, 513, 0, 2)),
                                           (343, (32, 0, 2, 24))])
        expect("vacated", m.word(field), 0)
        expect("graveyard", card(m.word(m.players + 0x55C)), (SKULL, 24))
    expect("LP", (m.word(m.players), m.word(m.players + 0xB3C)), (8000, 8000))
    print(f"{root} OK: estimated {estimate}, Skull Servant {'survives' if high else 'destroyed'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--blue-eyes", action="store_true", help="expect Blue-Eyes as the low-level substitute")
    parser.add_argument("--fixed-deal", action="store_true", help="require side 0 and seed 44967 from story code")
    parser.add_argument("--records-only", action="store_true", help="check only field readers and writers")
    args = parser.parse_args()
    check_records(args.link, BLUE_EYES if args.blue_eyes else ALLIGATOR)
    if not args.records_only:
        check_duel(args.link, args.fixed_deal, args.blue_eyes)


if __name__ == "__main__":
    main()
