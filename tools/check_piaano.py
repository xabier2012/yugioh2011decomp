"""Run Piaano's choice, effect queue and field race lookup in linked ARM code."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, RETURN, expect
from check_duel_opening import Opening
from check_field_race import DRAGON, MACHINE, ZOMBIE, check_mask, place
from check_field_value import DNA, command, slot
from check_replay_decks import read_slots
from check_shift import destination, overlays
from duel_state import query_state

DRUMSS, PIAANO = 0x246D, 0x246E
SEA_SERPENT = 5
REQUEST = RETURN - 0x900


def check_entries(root, m):
    """Include the AI overlay's literal and the direct call outside the effect tables."""
    callback = m.addr["Duel_ResolveChoiceEffect"]
    delta = m.addr["data_ov003_02279d74"] - 0x02279D74
    records = Path("config/eur/arm9/overlays/ov003/relocs.txt")
    pointers = [int(line.split()[0][5:], 16) for line in records.read_text().splitlines() if "to:0x022087b5 " in line]
    expect("table entries", len(pointers), 27)
    for site in pointers:
        expect(f"callback at {site:#x}", m.word(site + delta), callback | 1)
    site = 0x02209482 + m.addr["Duel_GetFieldCid"] - 0x021A36EC
    expect("direct call", destination("thumb_call", site, m.word(site)), callback)
    start = overlays((root / "yugioh2011_eur.nds").read_bytes())["ov005"][1]
    ai = (root / "build/arm9_ov005.bin").read_bytes()
    literal = 0x02315294 + m.addr["DuelAI_CheckRivalry"] - 0x02320B38
    expect("AI literal", struct.unpack_from("<I", ai, literal - start)[0], callback | 1)


def prepare(m, side, cid, *, instance=0, choices=()):
    # The low bit identifies the owner. Nonzero instances keep a type choice
    # such as 5 from resolving to another copy of the target on side 1.
    place(m, side, PIAANO | 1 << 23 | side << 14)
    target = (2 + side) << 5 | 4 | side
    values = (target, *choices)
    m.cpu.mem_write(REQUEST, struct.pack("<HBBBB6xH2xBBH6H4x", cid, side, 2, 1, 3, instance,
                                        1, 0, len(values), *values, *([0] * (6 - len(values)))))
    return target


def check_priority(m, side, order, choice, value, dna_first):
    target = prepare(m, side, PIAANO)
    m.cpu.mem_write(slot(m, 1 - side, 7), struct.pack("<5I", DNA, 7, 1, DRAGON, 0))
    m.store(m.duel + 0x2C, order)
    row = m.call("func_ov003_0224a118", REQUEST)
    expect("Piaano row", row, m.addr["data_ov003_0227e64c"] - 18 * 24)
    expect("resolution callback", m.word(row + 4), m.addr["Duel_ResolveChoiceEffect"] | 1)

    def invoke(offset):
        m.cpu.reg_write(ARGS[0], REQUEST)
        return m.call_entry(m.word(row + offset))

    # Start with a selected target. Answer the type prompt through the local query.
    m.store(m.addr["gDuelResponse"], 2)
    expect("start selection", invoke(20), 0)
    m.call("func_ov003_0225cd44")
    expect("exclude current Dragon type", m.events, [(54, 6, 241, 0xFFFFFFFD)])
    m.store(query_state(m.addr) + 0x34, choice)
    m.call("func_ov003_0225cd44")
    expect("record selection", invoke(20), 0)
    expect("choices", struct.unpack("<3H", m.cpu.mem_read(REQUEST + 18, 6)), (2, target, choice))
    command(m, 8 | side << 15, 3, choice, 0)
    m.call("func_ov003_021c4028")
    m.events.clear()

    expect("resolve", invoke(4), 0)
    command(m, 53 | side << 15, 0x302, PIAANO, value)
    m.call("func_ov003_021c4028")
    expect("field update", m.events, [(38, 0, 0, 0)])
    expect("queue drained", m.word(m.queue + 8), 0)
    expect("head", m.word(slot(m, side, 2) + 8) >> 16, 1)
    node = m.addr["data_ov003_0229d33c"] + 10
    expect("registered effect", struct.unpack("<5H", m.cpu.mem_read(node, 10)), (PIAANO, 3, value, order, 0))
    race = DRAGON if order < 7 or (dna_first and order == 7) else value
    check_mask(m, side, race, 1 << race)
    expect("exclude field order 7", m.call("Duel_ResolveFieldRace", side, 2, 7), value)
    expect("base race", m.call("Duel_GetFieldBaseRace", side, 2), MACHINE)


def check_ties(m, side, dna_first):
    """Distinguish a tie with DNA Surgery from ties between attached effects."""
    nodes = m.addr["data_ov003_0229d33c"] + 10
    trap = slot(m, 1 - side, 7)
    field = slot(m, side, 10)
    place(m, side, PIAANO | 1 << 23 | side << 14, head=1)

    def verify(expected, ordered=True):
        check_mask(m, side, expected, 1 << expected)
        packed = m.call("Duel_ResolveFieldRace", side, 2, 0xFFFFFFFE)
        expect("type and order marker", packed, expected | (int(ordered) << 8))
        expect("base stays Machine", m.call("Duel_GetFieldBaseRace", side, 2), MACHINE)

    def effect(cid, order, next_index=0):
        return struct.pack("<5H", cid, 3, SEA_SERPENT, order, next_index)

    m.cpu.mem_write(nodes, effect(PIAANO, 0))
    verify(SEA_SERPENT, ordered=False)
    m.cpu.mem_write(nodes, effect(PIAANO, 7))
    m.cpu.mem_write(trap, struct.pack("<5I", DNA, 7, 1, DRAGON, 0))
    verify(DRAGON if dna_first else SEA_SERPENT)
    expect("skip order 7", m.call("Duel_ResolveFieldRace", side, 2, 7), SEA_SERPENT)
    expect("skip unrelated order", m.call("Duel_ResolveFieldRace", side, 2, 6),
           DRAGON if dna_first else SEA_SERPENT)
    m.cpu.mem_write(trap, struct.pack("<5I", DNA, 7, 1, DRAGON, 1 << 26))
    verify(SEA_SERPENT)

    # D. Tribe and Alien Brain still win ties. A following Piaano then beats that node.
    m.cpu.mem_write(trap, struct.pack("<5I", DNA, 7, 1, MACHINE, 0))
    for cid, expected in ((0x15AE, DRAGON), (0x21EE, 20)):
        m.cpu.mem_write(nodes, effect(cid, 7))
        verify(expected)
        m.cpu.mem_write(nodes, effect(cid, 7, 2) + effect(PIAANO, 7))
        verify(SEA_SERPENT)

    # A newer Zombie World replaces DNA Surgery before the list scan.
    m.cpu.mem_write(field, struct.pack("<5I", 0x1EB1, 8, 1, 0, 0))
    m.cpu.mem_write(nodes, effect(PIAANO, 7))
    verify(ZOMBIE)
    m.cpu.mem_write(nodes, effect(PIAANO, 8))
    verify(SEA_SERPENT)


def check_controls(m, side):
    flag = 53 | side << 15
    for cid, value in ((DRUMSS, SEA_SERPENT), (0x1E3E, 8), (0x2329, 0)):
        prepare(m, side, cid, choices=(SEA_SERPENT, 8))
        expect("callback", m.call("Duel_ResolveChoiceEffect", REQUEST, 0), 0)
        expected = [(flag, 0x302, cid, value)]
        if cid == 0x2329:  # Scrap Rage
            expected.insert(0, (flag, 0x202, cid, 0))
        expect("command count", m.word(m.queue + 8), len(expected))
        expect("effect commands", list(struct.iter_unpack("<4H", m.cpu.mem_read(m.commands, 8 * len(expected)))), expected)
        m.store(m.queue + 8, 0)
    prepare(m, side, PIAANO)
    expect("checked choice", m.call("Duel_QueueCheckedChoices", REQUEST, 3, 5), 1)
    command(m, flag, 0x302, PIAANO, 5)
    m.store(m.queue + 8, 0)
    m.call("Duel_QueueAllFieldTargets", REQUEST, 3, 5, limit=800000)
    command(m, flag, 0x302, PIAANO, 5)
    m.store(m.queue + 8, 0)
    for kind, instance, key in (
        (5, 7, PIAANO), (6, 7, None), (6, 2 + side, 0x200 | side), (0x16, 2 + side, 0x200 | side),
    ):
        prepare(m, side, PIAANO, instance=instance)
        expect("all targets", m.call("Duel_QueueChoiceEffects", REQUEST, kind, 0x12345, 0), int(key is not None))
        if key is None:
            expect("missing source", m.word(m.queue + 8), 0)
        else:
            command(m, flag, kind << 8 | 2, key, 0x2345)
            m.store(m.queue + 8, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--piaano-zombie", action="store_true", help="expect Sea Serpent to register as Zombie")
    parser.add_argument("--dna-first", action="store_true", help="let DNA Surgery win ties against Piaano")
    args = parser.parse_args()
    cards, *_ = read_slots(args.links[0] / "yugioh2011_eur.nds")
    value = ZOMBIE if args.piaano_zombie else SEA_SERPENT
    for root in args.links:
        check_entries(root, Opening(root, cards))
        for side in (0, 1):
            check_controls(Opening(root, cards), side)
            check_ties(Opening(root, cards), side, args.dna_first)
            for order in (0, 6, 7, 8):
                check_priority(Opening(root, cards), side, order, SEA_SERPENT, value, args.dna_first)
            check_priority(Opening(root, cards), side, 7, MACHINE, MACHINE, args.dna_first)
        print(f"{root} OK: 29 references, both sides, command 53, orders 0/6/7/8, "
              f"Piaano Sea Serpent -> {value}, DNA wins ties={args.dna_first}")


if __name__ == "__main__":
    main()
