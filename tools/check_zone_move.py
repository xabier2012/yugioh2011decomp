"""Exercise the Alien Infiltrator field query and both queued commands in linked ARM code."""

import argparse
import struct
from pathlib import Path

from check_display_cells import expect
from check_duel_opening import Opening
from check_field_value import command, slot
from check_moved_effects import DISPATCH
from check_pyramid_energy import SOURCE, prepare
from check_replay_decks import read_slots
from duel_state import query_state

ALIEN = 0x1AF1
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
            allowed = owner == side and 0 < abs(target - 2) <= distance
            expect(f"query {owner}:{target}", m.call("func_ov003_0224bc40", owner, target, 0),
                   0x800 if allowed else 0)
    m.call("func_ov003_0224c28c", side, zone, 0, 11)
    expect("accept", m.call(SELECT, SOURCE), 0)
    expect("done", m.call(SELECT, SOURCE), 1)
    expect("choice count", m.word(SOURCE + 0x10) >> 16, 1)
    expect("choice", m.word(SOURCE + 0x14), zone << 8 | side)
    command(m, 40 | side << 15, zone, 0, 0)
    dispatch(m, (25, side, zone, 1))
    expect("resolve", m.call(RESOLVE, SOURCE), 0)
    command(m, 60 | side << 15, 2 << 8 | side, zone << 8 | side, 1)
    dispatch(m, (26, 6 + side, 0x4004 | side, 0x4000 | zone << 1 | side))
    expect("empty origin", m.cpu.mem_read(origin, 20), bytes(20))
    expect("moved card", m.word(slot(m, side, zone)), card)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--distance", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    for root in args.links:
        cards, _, _, _ = read_slots(root / "yugioh2011_eur.nds")
        check_filter(Opening(root, cards), args.distance)
        for side in (0, 1):
            for zone in range(5):
                if 0 < abs(zone - 2) <= args.distance:
                    check_selection(Opening(root, cards), side, zone, args.distance)
        print(f"{root} OK: three effect rows, both sides, Alien Infiltrator range {args.distance}")
