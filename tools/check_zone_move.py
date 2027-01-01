"""Exercise the Alien Infiltrator field query and both queued commands in linked ARM code."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, expect
from check_duel_opening import Opening
from check_field_value import command, slot
from check_moved_effects import DISPATCH
from check_pyramid_energy import SOURCE, prepare
from check_replay_decks import read_slots
from check_shift import destination
from check_speed_spells import open_ai
from duel_state import query_state

ALIEN = 0x1AF1
ACTIVATE = "Duel_CanActivateZoneMove"
MARK = "Duel_QueueSlotMarker0FB6"
SELECT = "Duel_SelectMoveZone"
FILTER = "Duel_CanMoveToZone"
RESOLVE = "Duel_ResolveZoneMove"


def check_filter(m, distance):
    for index, cid in ((266, 0x1AEF), (267, 0x1AF0), (269, ALIEN)):
        row = m.addr["data_ov003_02279d74"] + 24 * index
        expect("effect key", m.word(row), cid)
        expect("selector", m.word(row + 20), m.addr[SELECT] | 1)
        expect("resolver", m.word(row + 4), m.addr[RESOLVE] | 1)
        limit = distance if cid == ALIEN else 1
        for origin in range(5):
            m.store(SOURCE, cid | origin << 24)
            for zone in range(11):
                allowed = zone < 5 and 0 < abs(zone - origin) <= limit
                label = f"{cid:#x}, {origin} to {zone}"
                expect(label, m.call(FILTER, SOURCE, 0, zone), int(allowed))
                expect(label + " opponent", m.call(FILTER, SOURCE, 1, zone), 0)
                if allowed:
                    field = slot(m, 0, zone)
                    m.store(field, ALIEN)
                    expect(label + " occupied", m.call(FILTER, SOURCE, 0, zone), 0)
                    m.store(field, 0)


def check_activation(m, distance):
    site = 0x021E5E20 + m.addr["Duel_GetFieldCid"] - 0x021A36EC
    expect("direct activation call", destination("thumb_call", site, m.word(site)), m.addr[ACTIVATE])
    table = m.addr["data_ov003_02279d74"]
    for index, cid in ((266, 0x1AEF), (267, 0x1AF0), (269, ALIEN)):
        row = table + 24 * index
        entry = m.word(row + 12)
        if index != 267:
            expect("activation", entry, m.addr[ACTIVATE] | 1)
            expect("marker", m.word(row + 16), m.addr[MARK] | 1)
        for side in (0, 1):
            for origin in range(5):
                m.store(SOURCE, cid | side << 16 | origin << 24)
                # Isolate each available zone, then fill the entire row.
                for free in (*range(5), None):
                    if free == origin:
                        continue
                    for zone in range(5):
                        m.store(slot(m, side, zone), 0 if zone == free else cid | side << 14)
                    limit = distance if cid == ALIEN else 1
                    allowed = free is not None and abs(free - origin) <= limit
                    m.cpu.reg_write(ARGS[0], SOURCE)
                    expect(f"activate {cid:#x} from {origin}, free {free}", m.call_entry(entry),
                           (2 if index == 267 else 1) if allowed else 0)
            for zone in range(5):
                m.store(slot(m, side, zone), 0)


def check_ai(m, side, distance):
    # Another effect calls the column search directly, outside the moved unit.
    site = 0x02374C76 + m.addr["func_ov005_0237c16c"] - 0x0237C16C
    expect("shared column call", destination("thumb_call", site, m.word(site)), m.addr["DuelAI_FindOpenColumn"])
    row = m.addr["data_ov005_023994c0"] + 110 * 12
    expect("AI key", m.word(row), ALIEN)
    expect("AI callback", m.word(row + 4), m.addr["DuelAI_ChooseAlienMove"] | 1)
    # Origin, occupied friendly zones, opposing zones, open column, original step, extended step.
    cases = (
        (2, (), (), -1, -1, -1),
        (2, (), (2,), 3, 3, 3),
        (2, (), (7, 6), 1, 1, 1),
        (2, (1, 3), (2,), 4, 3, 4),
        (2, (1, 3, 4), (2,), 0, 1, 0),
        (2, (0, 1, 3, 4), (2,), -1, -1, -1),
        (0, (), (4, 3, 2, 1), 4, 1, 2),
        (4, (2,), (0, 1, 2), 1, 3, 3),
        (0, (1, 2), (4,), 3, 1, -1),
    )
    for origin, own, other, column, original, extended in cases:
        for zone in range(10):
            m.store(slot(m, side, zone), ALIEN if zone in own else 0)
            m.store(slot(m, 1 - side, zone), ALIEN if zone in other else 0)
        m.store(slot(m, side, origin), ALIEN | side << 14 | 3 << 23)
        m.store(SOURCE, ALIEN | side << 16 | origin << 24)
        expect("open column", m.call("DuelAI_FindOpenColumn", SOURCE), column & 0xFFFFFFFF)
        chosen = original if distance == 1 else extended
        proposal = m.call("func_ov005_0237c16c", SOURCE, side, ALIEN, 0, 0, 0)
        expect(f"AI from {origin}, blocked {own}", proposal, 0xFFFFFFFF if chosen < 0 else chosen << 8 | side)
        if distance == 2 and chosen >= 0:
            expect("legal AI destination", m.call(FILTER, SOURCE, side, chosen), 1)


def dispatch(m, event):
    expect("dispatch", [m.call(DISPATCH) for _ in range(3)], [1, 1, 0])
    expect("event", m.events, [event])
    m.events.clear()


def check_selection(m, side, zone, distance):
    prepare(m, ALIEN, side)
    m.cpu.mem_write(slot(m, side, 3), bytes(20))
    card = ALIEN | side << 14 | 3 << 23
    origin = slot(m, side, 2)
    m.store(origin, card)
    m.cpu.mem_write(SOURCE, struct.pack("<HBB8xH22x", ALIEN, side, 2, 6 + side))
    m.store(m.addr["data_ov003_0229a9fc"] + 0x50, SOURCE)
    blocked = (1, 3) if abs(zone - 2) == 2 else ()
    for neighbor in blocked:
        m.store(slot(m, side, neighbor), ALIEN | side << 14)
    expect("can activate", m.call(ACTIVATE, SOURCE), 1)
    query = query_state(m.addr)
    for attempt in range(2):
        expect("start", m.call(SELECT, SOURCE), 0)
        expect("prompt", m.events, [(54, 0, 0x145, 0)])
        m.events.clear()
        expect("installed filter", m.word(m.addr["gDuelFieldSelection"] + 12), m.addr[FILTER] | 1)
        expect("query", m.word(query + 0x4C), 9)
        if not attempt:
            expect("retry without a choice", m.call(SELECT, SOURCE), 0)
            expect("no command", m.word(m.queue + 8), 0)
            expect("no choice", m.word(SOURCE + 0x10), 0)

    # Supply the active query state normally set outside the selector.
    m.store(query + 0x54, 1)
    for owner in (0, 1):
        for target in range(5):
            allowed = owner == side and target not in blocked and 0 < abs(target - 2) <= distance
            expect(f"query {owner}:{target}", m.call("func_ov003_0224bc40", owner, target, 0),
                   0x800 if allowed else 0)
    m.call("func_ov003_0224c28c", side, zone, 0, 11)
    expect("accept", m.call(SELECT, SOURCE), 0)
    expect("done", m.call(SELECT, SOURCE), 1)
    expect("choice count", m.word(SOURCE + 0x10) >> 16, 1)
    expect("choice", m.word(SOURCE + 0x14), zone << 8 | side)
    command(m, 40 | side << 15, zone, 0, 0)
    dispatch(m, (25, side, zone, 1))
    expect("set marker", m.call(MARK, SOURCE), 1)
    command(m, 53 | side << 15, 0x202, 0xFB6, 0)
    expect("apply marker", m.call(DISPATCH), 0)
    expect("marker display", m.events, [(38, 0, 0, 0)])
    m.events.clear()
    expect("used at origin", m.call(ACTIVATE, SOURCE), 0)
    expect("resolve", m.call(RESOLVE, SOURCE), 0)
    command(m, 60 | side << 15, 2 << 8 | side, zone << 8 | side, 1)
    dispatch(m, (26, 6 + side, 0x4004 | side, 0x4000 | zone << 1 | side))
    expect("empty origin", m.cpu.mem_read(origin, 20), bytes(20))
    expect("moved card", m.word(slot(m, side, zone)), card)
    m.store(SOURCE, ALIEN | side << 16 | zone << 24)
    expect("marker left origin", m.call("Duel_HasSlotEffect", side, 2, 0xFB6), 0)
    expect("marker moved", m.call("Duel_HasSlotEffect", side, zone, 0xFB6), 1)
    expect("used at destination", m.call(ACTIVATE, SOURCE), 0)
    m.call("Duel_ExpireTurnEffects")
    expect("next turn", m.call(ACTIVATE, SOURCE), 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--distance", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    for root in args.links:
        cards, _, _, _ = read_slots(root / "yugioh2011_eur.nds")
        check_filter(Opening(root, cards), args.distance)
        check_activation(Opening(root, cards), args.distance)
        ai = open_ai(root, cards)
        for side in (0, 1):
            check_ai(ai, side, args.distance)
        for side in (0, 1):
            for zone in range(5):
                if 0 < abs(zone - 2) <= args.distance:
                    check_selection(Opening(root, cards), side, zone, args.distance)
        print(f"{root} OK: activation, expiry, AI and movement on both sides, range {args.distance}")
