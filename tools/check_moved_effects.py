"""Check which effects survive a field move through the command 60 producer and dispatcher."""

import argparse
from pathlib import Path

from check_display_cells import ARGS, expect
from check_duel_opening import Opening
from check_field_value import command, slot
from check_pyramid_energy import BASE, PYRAMID, RESOLVE, SOURCE, node, prepare, stats
from check_replay_decks import read_slots
from check_shift import destination
from check_speed_spells import DARK_MAGICIAN

FILTER = "Duel_FilterMovedEffects"
MOVE = "func_ov003_021c5c04"
DISPATCH = "func_ov003_021c4028"


def move(m, side, src, dst):
    origin, target = slot(m, side, src), slot(m, side, dst)
    card = m.word(origin)
    m.events.clear()
    m.call(MOVE, side, src << 8 | side, dst << 8 | side, 0)
    command(m, 60 | side << 15, src << 8 | side, dst << 8 | side, 1)
    expect("three dispatch steps", [m.call(DISPATCH) for _ in range(3)], [1, 1, 0])
    expect("move event", m.events, [(26, 6 + side, 0x4000 | src << 1 | side, 0x4000 | dst << 1 | side)])
    expect("empty origin", m.cpu.mem_read(origin, 20), bytes(20))
    expect("same card and instance", m.word(target), card)


def check_return(m, side, zone, choice, keep):
    prepare(m, PYRAMID, side)
    m.store(SOURCE + 0x10, 1 << 16)
    m.store(SOURCE + 0x14, choice)
    m.call(RESOLVE, SOURCE)
    command(m, 53 | side << 15, 0x202, PYRAMID, choice)
    m.call(DISPATCH)
    boosted = (2700, 2100, 2500, 2100) if choice == 1 else (2500, 2600, 2500, 2100)
    expect("initial bonus", stats(m, side, 2), boosted)
    survives = zone < 5 or keep
    label = f"side {side}, zone {zone}, choice {choice}"
    move(m, side, 2, zone)
    expect(label + " head", m.word(slot(m, side, zone) + 8) >> 16, int(survives))
    expect(label + " node", node(m, 1), (PYRAMID, 2, choice, 0, 0) if survives else (0,) * 5)
    move(m, side, zone, 2)
    expect(label + " back", stats(m, side, 2), boosted if survives else BASE)
    expect("other side", stats(m, 1 - side, 2), BASE)
    m.call("Duel_ExpireTurnEffects")
    expect(label + " expired", stats(m, side, 2), BASE)
    expect("freed node", node(m, 1), (0,) * 5)


def check_exceptions(m, cid, keep):
    """Supply a mixed list directly to distinguish key, kind, value and card checks."""
    field = slot(m, 1, 5)
    m.store(field, cid | 0x1804000)
    entries = [
        (0x164F, 2, 1, True), (0x1C40, 2, 1, True), (0x1E15, 2, 1, True),
        (0x1F70, 2, 1, True), (0x2184, 2, 1, True), (0x0FB6, 2, 1, cid == 0x20C8),
        (0x1C40, 6, 1, False), (PYRAMID, 6, 1, False), (PYRAMID, 3, 1, False),
        (PYRAMID, 2, 0, False), (PYRAMID, 2, 3, False), (PYRAMID, 0x12, 1, keep),
        (PYRAMID, 0xF2, 2, keep), (PYRAMID + 1, 2, 1, False),
    ]
    for i, (source, kind, value, _) in enumerate(entries, 1):
        expect("register", m.call("Duel_RegisterSlotEffect", 1, 5, kind, source, value), i)
    m.call(FILTER, field)
    head = 0
    for i in reversed(range(1, len(entries) + 1)):
        source, kind, value, survives = entries[i - 1]
        expected = (source, kind, value, 0, head) if survives else (0,) * 5
        expect(f"card {cid:#x}, node {i}", node(m, i), expected)
        if survives:
            head = i
    expect("filtered head", m.word(field + 8) >> 16, head)


def check_alien(m, keep):
    """Call the card's resolver with supplied destinations, bypassing the selection menu."""
    side = 1
    alien = 0x1AF1
    prepare(m, PYRAMID, side)
    m.store(slot(m, side, 2), alien | side << 14 | 3 << 23)
    m.store(SOURCE + 0x10, 1 << 16)
    m.store(SOURCE + 0x14, 1)
    m.call(RESOLVE, SOURCE)
    m.call(DISPATCH)
    expect("boosted Alien Infiltrator", stats(m, side, 2), (1000, 500, 800, 500))

    # Read the callback from the linked 24-byte effect row, including when the table moves.
    row = m.addr["data_ov003_02279d74"] + 269 * 24
    expect("Alien Infiltrator row", m.word(row), alien)
    entry = m.word(row + 4)
    expect("move resolver", entry, m.addr["func_ov003_022236b1_unk"] | 1)
    m.store(SOURCE, alien | side << 16 | 2 << 24)
    for instance, zone in ((6, 5), (7, 3), (7, 5)):
        m.store(SOURCE + 0xC, instance)
        m.store(SOURCE + 0x14, zone << 8 | side)
        m.cpu.reg_write(ARGS[0], SOURCE)
        m.call_entry(entry)
        expect("stale instance or occupied destination", m.word(m.queue + 8), int(instance == 7 and zone == 5))
    command(m, 0x803C, 0x201, 0x501, 1)
    expect("card move", [m.call(DISPATCH) for _ in range(3)], [1, 1, 0])
    move(m, side, 5, 2)
    expect("return Alien Infiltrator", stats(m, side, 2), (1000 if keep else 800, 500, 800, 500))


def check_limits(m):
    site = m.addr["func_ov003_021bd260"] + 0x2C2
    expect("filter call", destination("thumb_call", site, m.word(site)), m.addr[FILTER])
    prepare(m, PYRAMID, 1)
    field = slot(m, 1, 2)
    before = bytes(m.cpu.mem_read(field, 20))
    for src, dst in ((2, 3), (5, 2)):
        m.call(MOVE, 1, src << 8 | 1, dst << 8 | 1, 0)
        expect("occupied target or empty source", m.word(m.queue + 8), 0)
    m.call("Duel_QueueCommand", 0x803C, 0x201, 0xB01, 1)
    expect("zone 11 rejected", m.call(DISPATCH), 0)
    expect("no move", m.events, [])
    expect("unchanged source", m.cpu.mem_read(field, 20), before)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--keep-pyramid", action="store_true", help="keep timed Pyramid Energy bonuses on a move")
    args = parser.parse_args()
    for root in args.links:
        cards, _, _, _ = read_slots(root / "yugioh2011_eur.nds")
        check_limits(Opening(root, cards))
        check_alien(Opening(root, cards), args.keep_pyramid)
        for cid in (DARK_MAGICIAN, 0x20C8):
            check_exceptions(Opening(root, cards), cid, args.keep_pyramid)
        for side in (0, 1):
            for zone in (4, 5, 10):
                for choice in (1, 2):
                    check_return(Opening(root, cards), side, zone, choice, args.keep_pyramid)
        print(f"{root} OK: 12 round trips, keep Pyramid Energy {args.keep_pyramid}, Alien and expiry")
