"""Run Pyramid Energy from the AI option request to the actual ATK and DEF values."""

import argparse
import struct
from pathlib import Path

from check_display_cells import RETURN, expect
from check_duel_opening import Opening
from check_field_value import command, slot
from check_replay_decks import Recorder, read_slots
from check_replay_turns import PROFILE, Turns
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
    site = 0x021C3E68 + m.addr["Duel_GetFieldCid"] - 0x021A36EC
    expect("command 53", destination("thumb_call", site, m.word(site)), m.addr["Duel_ApplySlotEffect"])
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


def check_bonus(m, side, defending, boosts, second, durations):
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
    extra = durations[answer]
    count = boosts[answer]
    expect("AI answer", m.word(reply), answer)
    expect("record", m.call(SELECT, SOURCE), 1)
    expect("stored count and value", struct.unpack("<2H", m.cpu.mem_read(SOURCE + 18, 4)), (1, answer + 1))
    command(m, 8 | (side << 15), 2, PYRAMID, answer)
    m.call("func_ov003_021c4028")

    expect("resolve", m.call(RESOLVE, SOURCE), 0)
    expect("one stat command", m.word(m.queue + 8), 1)
    command(m, 53 | (side << 15), 0x202 | (extra << 12), PYRAMID, answer + 1)
    m.call("func_ov003_021c4028")
    expect("queue drained", m.word(m.queue + 8), 0)
    atk = 2500 if answer else 2500 + 200 * count
    defense = 2100 + 500 * count if answer else 2100
    expect("current and base stats", stats(m, side, 2), (atk, defense, 2500, 2100))
    expect("face-down card", stats(m, side, 3), BASE)
    expect("opponent", stats(m, 1 - side, 2), BASE)
    for _ in range(extra):
        m.call("Duel_ExpireTurnEffects")
        expect("bonus retained", stats(m, side, 2), (atk, defense, 2500, 2100))
    m.call("Duel_ExpireTurnEffects")
    expect("expired stats", stats(m, side, 2), BASE)
    expect("no remaining effects", m.word(slot(m, side, 2) + 8) >> 16, 0)


def node(m, index):
    address = m.addr["data_ov003_0229d33c"] + 10 * index
    return struct.unpack("<5H", m.cpu.mem_read(address, 10))


def check_capacity(root, cards, boosts, extra, choice):
    """The pool has 255 usable nodes. A prior command may take one after selection."""
    for free, prior in ((1, False), (2, False), (2, True)):
        m = Opening(root, cards)
        prepare(m, PYRAMID, 1)
        pool = m.addr["data_ov003_0229d33c"]
        # Mark the prefix occupied without attaching it to the staged field.
        occupied = struct.pack("<5H", 1, 3, 0, 0, 0) * (255 - free)
        m.cpu.mem_write(pool + 10, occupied)
        m.store(m.addr["gDuelState"] + 0x30AC, 0x12345678)
        m.store(SOURCE + 0x10, 1 << 16)
        m.store(SOURCE + 0x14, choice)
        if prior:
            # The instance route shares the pool but must never repeat the bonus.
            m.call("Duel_QueueSlotEffect", 1, 2, PYRAMID | 0x8000, 2, choice)
        m.call(RESOLVE, SOURCE)
        expect("one command per target", m.word(m.queue + 8), 1 + prior)
        for _ in range(1 + prior):
            m.call("func_ov003_021c4028")
        if prior:
            head = m.addr["data_ov003_0229c33c"] + 5 * 8 + 4
            expect("instance head", m.word(head) & 0xFFFF, 254)
            expect("instance node", node(m, 254), (PYRAMID, 2, choice, 0x5678, 0))
        first = 256 - free + prior
        count = boosts if free - prior >= boosts else 0
        expect("occupied prefix", m.cpu.mem_read(pool + 10, len(occupied)) == occupied, True)
        expect("field head", m.word(slot(m, 1, 2) + 8) >> 16, first if count else 0)
        for i in range(first, 256):
            link = i + 1 if i + 1 < first + count else 0
            expected = (PYRAMID, 2 | (extra << 4), choice, 0x5678, link) if i < first + count else (0,) * 5
            expect(f"pool node {i}", node(m, i), expected)
        atk, defense = (2500 + 200 * count, 2100) if choice == 1 else (2500, 2100 + 500 * count)
        expect("all or nothing", stats(m, 1, 2), (atk, defense, 2500, 2100))

    # The last queue entry can carry the entire bonus. A full queue rejects the next request.
    m = Opening(root, cards)
    prepare(m, PYRAMID, 1)
    m.store(SOURCE + 0x10, 1 << 16)
    m.store(SOURCE + 0x14, choice)
    m.store(m.queue + 8, 255)
    m.call(RESOLVE, SOURCE)
    last = struct.unpack("<4H", m.cpu.mem_read(m.commands + 255 * 8, 8))
    expect("last queue entry", last, (0x8035, 0x202 | (extra << 12), PYRAMID, choice))
    expect("queue filled", m.word(m.queue + 8), 256)
    snapshot = m.cpu.mem_read(m.commands, 256 * 8)
    m.store(SOURCE + 0x14, 3 - choice)
    m.call(RESOLVE, SOURCE)
    expect("queue still full", m.word(m.queue + 8), 256)
    expect("no overwritten commands", m.cpu.mem_read(m.commands, 256 * 8) == snapshot, True)


def check_filters(m):
    """Compare list filters with pool scans, including a slot link with the same numeric key."""
    prepare(m, PYRAMID, 1)
    pool = m.addr["data_ov003_0229d33c"]
    field = slot(m, 1, 2) + 8
    for i, choice in enumerate((1, 2, 1), 1):
        expect("register", m.call("Duel_RegisterSlotEffect", 1, 2, 2, PYRAMID, choice), i)
    expect("three bonuses", stats(m, 1, 2), (2900, 2600, 2500, 2100))
    m.call("Duel_RemoveEffectsByValue", 1, PYRAMID, 1, 0)
    expect("remove first ATK", stats(m, 1, 2), (2700, 2600, 2500, 2100))
    expect("DEF head", m.word(field) >> 16, 2)
    m.call("Duel_RemoveEffectsByValue", 2, PYRAMID, 1, 1)
    expect("leave DEF", stats(m, 1, 2), (2500, 2600, 2500, 2100))
    m.call("Duel_RemoveEffectsByKind", 2, PYRAMID, 3, 1)
    expect("wrong kind", node(m, 2)[:3], (PYRAMID, 2, 2))
    m.call("Duel_RemoveEffectsByKind", 2, PYRAMID, 2, 1)
    expect("no bonuses", stats(m, 1, 2), BASE)

    def put(index, source, kind, value, link=0):
        m.cpu.mem_write(pool + index * 10, struct.pack("<5H", source, kind, value, 0, link))

    put(1, PYRAMID, 6, 2, 2)
    put(2, PYRAMID, 2, 2, 3)
    put(3, PYRAMID, 3, 1, 4)
    put(4, TETROGRE, 2, 2)
    put(255, PYRAMID, 2, 2)
    m.call("Duel_ClearMatchingEffectValues", PYRAMID, 2)
    expect("clear value only", node(m, 2), (PYRAMID, 2, 0, 0, 3))
    expect("pool end", node(m, 255), (PYRAMID, 2, 0, 0, 0))
    m.call("Duel_RemoveMatchingEffects", PYRAMID, 0)
    expect("removed across pool", (node(m, 2), node(m, 255)), ((0,) * 5,) * 2)
    expect("different value", node(m, 3), (PYRAMID, 3, 1, 0, 4))
    m.call("Duel_RemoveEffectsBySource", 1, PYRAMID, 1)
    expect("source removed", node(m, 3), (0,) * 5)
    expect("preserved slot link", node(m, 1), (PYRAMID, 6, 2, 0, 4))
    expect("different source", node(m, 4), (TETROGRE, 2, 2, 0, 0))


def check_unlink(m):
    """Cover field and instance heads, a shared tail and forced removal."""
    pool = m.addr["data_ov003_0229d33c"]
    field = slot(m, 1, 11) + 8
    instance = m.addr["data_ov003_0229c33c"] + 511 * 8 + 4
    m.store(field, 1 << 16 | 7)
    m.store(instance, 0xABCD0001)
    # Two links from side 1 zone 5, followed by a card effect with the same numeric key.
    key = 0x501
    for i, kind in ((1, 6), (2, 7), (3, 2)):
        m.cpu.mem_write(pool + 10 * i, struct.pack("<5H", key, kind, 1, 0, i + 1 if i < 3 else 0))
    m.call("Duel_RemoveSlotLinks", 1, key, 0)
    expect("first matching link only", (m.word(field), m.word(instance)), (0x20007, 0xABCD0002))
    m.call("Duel_ClearLinksFromSlot", 1, 5)
    expect("remaining card effect", (m.word(field), m.word(instance)), (0x30007, 0xABCD0003))
    m.call("Duel_ClearLinksFromKey", key)
    expect("card key preserved", node(m, 3), (key, 2, 1, 0, 0))
    m.call("Duel_ForceRemoveEffectNode", 3)
    expect("cleared heads", (m.word(field), m.word(instance)), (7, 0xABCD0000))

    # Ordinary removal can leave a replacement. It must still visit the successor.
    m.cpu.mem_write(pool + 10, struct.pack("<10H", 0x0DE1, 2, 5, 6, 2, PYRAMID, 2, 1, 0, 0))
    m.call("Duel_RemoveEffectList", 1)
    expect("replacement", node(m, 1), (0x0FA8, 3, 1, 6, 0))
    expect("removed successor", node(m, 2), (0,) * 5)


def check_turns(root, cards, slots, boosts, durations):
    """Stage a field at the first Main Phase, then advance through normal End and Draw phases."""
    recorder = Recorder(root, cards)
    recorder.header(slots[:2], turn=1, profile=PROFILE)
    m = Turns(root, cards, recorder, replay=False)
    m.store(m.game + 0xBB4, 1)
    m.store(m.limit, 3)
    m.tick(2)
    m.tick(1, poll=True, request=True, accept=True)
    started = False
    elapsed = 0

    atk_turns, def_turns = durations
    split = atk_turns != def_turns or boosts[0] != boosts[1]
    # In the split case resolve two choices on the same monster. Otherwise retain
    # the permanent kind 3 DEF control after the timed ATK nodes.
    effects = [(1, atk_turns)] * boosts[0]
    effects += [(2, def_turns)] * boosts[1] if split else [(2, None)]

    def verify():
        atk = 2500 + (200 * boosts[0] if elapsed <= atk_turns else 0)
        defense = 2100 + (500 * boosts[1] if elapsed <= def_turns else 0) if split else 2600
        expect("turn stats", stats(m, 1, 2), (atk, defense, 2500, 2100))
        # Check the links in reverse so each survivor must point to the next live node.
        head = 0
        for i in range(len(effects), 0, -1):
            choice, duration = effects[i - 1]
            if duration is None or elapsed <= duration:
                kind = 3 if duration is None else 2 | ((duration - elapsed) << 4)
                expected = (PYRAMID, kind, choice, 0, head)
                head = i
            else:
                expected = (0,) * 5
            expect(f"turn {elapsed} node {i}", node(m, i), expected)
        expect("slot head", m.word(slot(m, 1, 2) + 8) >> 16, head)
        expect("opposing card", stats(m, 0, 2), BASE)

    while m.updates < 200 + 100 * max(durations):
        m.step()
        for event in list(m.events):
            if started and event[0] == 5 and event[2] == 0:
                elapsed += 1
                expect("completed turns", m.word(m.duel + 0x40), elapsed)
                verify()
                if elapsed == max(durations) + 1:
                    return
            if event[0] != 4:
                continue
            player = m.word(m.query + 0x74)
            kind = event[1]
            if kind == 1:
                m.call("func_ov003_0224c28c", player, 13, 0, 12)
            elif kind == 8:
                m.call("func_ov003_0224c28c", player, 11, 4, 11)
            else:
                expect("phase prompt", kind, 2)
                if not started:
                    expect("first player", player, 1)
                    prepare(m, PYRAMID, 1)
                    m.store(SOURCE + 0x10, 1 << 16)
                    m.store(SOURCE + 0x14, 1)
                    m.call(RESOLVE, SOURCE)
                    if split:
                        m.store(SOURCE + 0x14, 2)
                        m.call(RESOLVE, SOURCE)
                    else:
                        m.call("Duel_QueueSlotEffect", 1, 2, PYRAMID, 3, 2)
                    expect("pending effects", m.word(m.queue + 8), 2)
                    for _ in range(2):
                        m.call("func_ov003_021c4028")
                    started = True
                    verify()
                m.call("func_ov003_0224c4cc", 5)
    raise SystemExit("turn cleanup timed out")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--extra-turns", type=int, choices=range(16), default=0)
    parser.add_argument("--def-extra-turns", type=int, choices=range(16), help="override --extra-turns for DEF")
    parser.add_argument("--boosts", type=int, choices=(1, 2), default=1)
    parser.add_argument("--pyramid-second", action="store_true", help="expect the AI to prefer option 1")
    parser.add_argument("--def-boosts", type=int, choices=(1, 2), help="override --boosts for DEF")
    args = parser.parse_args()
    boosts = (args.boosts, args.def_boosts or args.boosts)
    durations = (args.extra_turns, args.extra_turns if args.def_extra_turns is None else args.def_extra_turns)
    for root in args.links:
        cards, _, _, slots = read_slots(root / "yugioh2011_eur.nds")
        for i in range(2):
            check_capacity(root, cards, boosts[i], durations[i], i + 1)
        check_filters(Opening(root, cards))
        check_unlink(Opening(root, cards))
        check_turns(root, cards, slots, boosts, durations)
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
                check_bonus(open_ai(root, cards), side, defending, boosts, args.pyramid_second, durations)
        print(f"{root} OK: both sides, boosts ATK/DEF {boosts}, extra turns ATK/DEF {durations}")


if __name__ == "__main__":
    main()
