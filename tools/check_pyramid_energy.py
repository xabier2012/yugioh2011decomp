"""Run Pyramid Energy from the AI option request to the actual ATK and DEF values."""

import argparse
import struct
from pathlib import Path

from check_display_cells import RETURN, expect
from check_duel_opening import Opening, read_opening
from check_field_value import command, slot
from check_shift import destination
from check_speed_spells import DARK_MAGICIAN, open_ai
from duel_state import query_state

PYRAMID, TETROGRE, ERADICATOR = 0x153D, 0x24AD, 0x1BF1
SELECT = "Duel_SelectLabeledOption"
RESOLVE = "Duel_QueueMonsterStatEffects"
SOURCE = RETURN - 0x900
BASE = (2500, 2100, 2500, 2100)


def prepare(m, cid, side):
    m.cpu.mem_write(SOURCE, struct.pack("<HBB32x", cid, side, 7))
    for owner, zone, position in ((side, 2, 1), (side, 3, 0), (1 - side, 2, 1)):
        card = DARK_MAGICIAN | (owner << 14) | ((zone + 1) << 23)
        m.cpu.mem_write(slot(m, owner, zone), struct.pack("<5I", card, 7, position, 0, 0))


def stats(m, side, zone):
    result = RETURN - 0x800
    m.call("Duel_GetMonsterStats", side, zone, result)
    return struct.unpack("<4I", m.cpu.mem_read(result + 0x10, 16))


def check_routes(m):
    delta = m.addr["data_ov003_02279d74"] - 0x02279D74
    for site in (0x0227FFE8, 0x02280900, 0x02280C78, 0x02281E00, 0x02284EA8, 0x02285370, 0x0228C990, 0x0228CFD8):
        expect(f"stat effect pointer at {site:#x}", m.word(site + delta), m.addr[RESOLVE] | 1)
    for site in (0x0222B732, 0x0222BDE2):
        site += m.addr["Duel_GetFieldCid"] - 0x021A36EC
        expect("stat effect call", destination("thumb_call", site, m.word(site)), m.addr[RESOLVE])


def check_labels(m):
    cases = (
        (PYRAMID, "data_ov003_0227e64c", 370, [408, 409]),
        (TETROGRE, "data_ov003_02279d74", 771, [440, 441, 442]),
        (ERADICATOR, "data_ov003_0227e64c", 826, [441, 442]),
    )
    for cid, table, index, labels in cases:
        row = m.addr[table] + 24 * index
        expect("selection row", (m.word(row), m.word(row + 20)), (cid, m.addr[SELECT] | 1))
        prepare(m, cid, 1)
        m.store(m.addr["gDuelResponse"], 0)
        expect("prompt", m.call(SELECT, SOURCE), 0)
        expect("option count", m.word(m.addr["gDuelTargetList"] + 4) >> 16, len(labels))
        base = m.addr["data_ov003_02299458"]
        expect("option labels", [m.word(base + i * 4) & 0x3FFF for i in range(len(labels))], labels)
        answer = len(labels) - 1
        m.store(query_state(m.addr) + 0x34, answer)
        expect("record", m.call(SELECT, SOURCE), 1)
        expect("one-based option", m.word(SOURCE + 0x14), answer + 1)
        command(m, 0x8008, 2, cid, answer)
        m.store(m.queue + 8, 0)


def check_bonus(m, side, defending, boosts, second):
    prepare(m, PYRAMID, side)
    expect("initial stats", stats(m, side, 2), BASE)
    battle = m.addr["gDuelAIBattleContext"]
    m.store(battle, side << 8)
    m.store(battle + 8, 2 << 16)
    m.store(slot(m, side, 2) + 4, 7 | (defending << 16))

    # Mark this side's AI context as initialized, then run the real job.
    m.store(m.addr["gDuelControlModes"] + 4 * side, 1)
    ai = m.addr["data_ov003_0229deac"]
    m.store(ai + 0x262B0, 2 << (2 * side))
    work = ai + 0x5104
    expect("request", m.call(SELECT, SOURCE), 0)
    expect("AI job and mask", (m.word(work), m.word(work + 44)), (0x3E9, 3))
    reply = query_state(m.addr) + 0x34
    m.store(reply, 0xDEAD)
    expect("AI job finished", m.call("func_ov003_0226ad8c", limit=5000000), 1)
    answer = int(second or defending)
    expect("AI answer", m.word(reply), answer)
    expect("record", m.call(SELECT, SOURCE), 1)
    expect("stored count and value", struct.unpack("<2H", m.cpu.mem_read(SOURCE + 18, 4)), (1, answer + 1))
    command(m, 8 | (side << 15), 2, PYRAMID, answer)
    m.call("func_ov003_021c4028")

    expect("resolve", m.call(RESOLVE, SOURCE), 0)
    expect("bonus count", m.word(m.queue + 8), boosts)
    for i in range(boosts):
        record = struct.unpack("<4H", m.cpu.mem_read(m.commands + i * 8, 8))
        expect("stat command", record, (53 | (side << 15), 0x202, PYRAMID, answer + 1))
    for _ in range(boosts):
        m.call("func_ov003_021c4028")
    expect("queue drained", m.word(m.queue + 8), 0)
    atk = 2500 if answer else 2500 + 200 * boosts
    defense = 2100 + 500 * boosts if answer else 2100
    expect("current and base stats", stats(m, side, 2), (atk, defense, 2500, 2100))
    expect("face-down card", stats(m, side, 3), BASE)
    expect("opponent", stats(m, 1 - side, 2), BASE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--boosts", type=int, choices=(1, 2), default=1)
    parser.add_argument("--pyramid-second", action="store_true", help="expect the AI to prefer option 1")
    args = parser.parse_args()
    for root in args.links:
        _, cards, _ = read_opening(root / "yugioh2011_eur.nds")
        m = Opening(root, cards)
        check_routes(m)
        check_labels(m)
        # Half or Nothing uses the same resolver and still queues half the opposing ATK once.
        m = Opening(root, cards)
        prepare(m, 0x1F7E, 1)
        m.call(RESOLVE, SOURCE)
        command(m, 53, 0x202, 0x1F7E, 1250)
        for side in (0, 1):
            for defending in (0, 1):
                check_bonus(open_ai(root, cards), side, defending, args.boosts, args.pyramid_second)
        print(f"{root} OK: both sides, {args.boosts} boost(s), second option preferred={args.pyramid_second}")


if __name__ == "__main__":
    main()
