"""Check Call of the Haunted's link and both removal directions after a prepared summon."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import expect
from check_duel_ai import DEALS, Decision
from check_field_preview import (
    CALL_OF_THE_HAUNTED,
    GRAVEYARD,
    JURRAC_VELO,
    LEVEL_EATER,
    MONSTER_REBORN,
    SABER_BEETLE,
    take,
)
from check_field_race import place
from check_field_value import slot
from check_last_turn import instance
from check_reaper import commands, drain
from check_revival_selection import EFFECT_ROWS, active_graveyard, resolve_target
from check_shift import destination

SOURCE = 5
TARGET = 0
LINK = "Duel_HasFieldLink"
COUNT = "Duel_CountFieldLinks"
KIND = "Duel_GetFieldLinkKind"
RETURN_ACTION = "func_ov003_0219dc4c"
DESTROY = "Duel_QueueTargetDestruction"
SEND = "Duel_QueueTargetToGraveyard"


def check_reader(m, keep):
    for pc in (0x021A0C76, 0x021C7BC4, 0x021CBF3C, 0x021EF2A2, 0x021EF4C6, 0x02247DCA, 0x02247E1A):
        expect(f"link reader at {pc:#x}", destination("thumb_call", pc, m.word(pc)), m.addr[LINK])
    table = m.addr["gDuelLinkedRemovalCards"]
    expect("removal table", m.word(0x021CB634), table)
    original = Path("extract/eur/arm9_overlays/ov003.bin").read_bytes()
    ids = list(struct.unpack_from("<40h", original, 0x0226E940 - 0x02141700))
    if keep:
        ids[4] = ids[3]
    expect("all removal IDs", list(struct.unpack("<40h", m.cpu.mem_read(table, 80))), ids)
    for cid in set(ids) | {CALL_OF_THE_HAUNTED, 0x137C, 0x137E}:
        expect(f"membership {cid:#x}", m.call("CardList_Contains", cid, table, 40), int(cid in ids))

    # Skip a link from another source and inspect the second node.
    nodes = m.addr["data_ov003_0229d33c"]
    m.store(slot(m, 1, 3) + 8, 1 << 16)
    m.cpu.mem_write(nodes + 10, struct.pack("<5H", 0x601, 0x17, 0, 0, 2))
    expect("empty target", m.call(KIND, 1, 3, 1, 6), 0)
    expect("empty slot skipped", m.call(COUNT, 1, 6), 0)
    m.store(slot(m, 1, 3), JURRAC_VELO)
    for kind in range(16):
        for flags in (0, 1, 2, 15):
            m.cpu.mem_write(nodes + 20, struct.pack("<5H", 0x501, flags << 4 | kind, 0, 0, 0))
            linked = kind >= 10 or (kind in (6, 7) and flags & 1)
            expect(f"kind {kind}, flags {flags}", m.call(LINK, 1, 5, 1, 3), int(linked))
            expect("active link count", m.call(COUNT, 1, 5), int(linked))
            expect("stored kind", m.call(KIND, 1, 3, 1, 5), kind if kind >= 6 else 0)
    # A second linked card in the last slot of the other half of the field.
    m.store(slot(m, 0, 10), CALL_OF_THE_HAUNTED)
    m.store(slot(m, 0, 10) + 8, 3 << 16)
    m.cpu.mem_write(nodes + 30, struct.pack("<5H", 0x501, 0x17, 0, 0, 0))
    expect("both sides", m.call(COUNT, 1, 5), 2)
    expect("different source", m.call(COUNT, 1, 6), 1)
    expect("wrong source side", m.call(LINK, 0, 5, 1, 3), 0)
    expect("wrong target side", m.call(LINK, 1, 5, 0, 3), 0)
    expect("first node", m.call(LINK, 1, 6, 1, 3), 1)


def trap_instance(m):
    # Reuse a spare deck serial and update its registry entry together with the CID.
    index = m.word(m.players + 16) - 1
    address = m.players + 0x304 + 4 * index
    card = (m.word(address) & ~0x3FFF) | CALL_OF_THE_HAUNTED
    m.store(m.players + 16, index)
    m.store(address, 0)
    registry = m.addr["data_ov003_0229c33c"] + 8 * instance(card)
    m.store(registry, (m.word(registry) & ~0x3FFF) | CALL_OF_THE_HAUNTED)
    return card, (m.word(registry) >> 19) & 3


def hand(m, side):
    player = m.players + side * 0xB3C
    return [m.word(player + 0x124 + 4 * i) for i in range(m.word(player + 12))]


def check_case(m, source, zone, method, keep, *, replaced=False):
    entry = m.addr["data_ov003_0229a7fc"]
    context = m.addr["data_ov003_0229a9fc"]
    row = m.addr["data_ov003_02275c04"] + EFFECT_ROWS[source] - 0x02275C04
    m.store(m.addr["gDuelControlModes"], 1)
    m.cpu.mem_write(entry, struct.pack("<HBB32x", source, 0, SOURCE))
    m.store(context + 0x40, 1)
    m.store(context + 0x50, entry)
    monster = take(m, 0, SABER_BEETLE)
    m.store(m.players + 20, 1)
    m.store(m.players + 0x55C, monster)
    place(m, 0, take(m, 0, LEVEL_EATER))
    place(m, 1, take(m, 1, JURRAC_VELO))
    trap = 0
    if source == CALL_OF_THE_HAUNTED:
        trap, generation = trap_instance(m)
        m.cpu.mem_write(entry + 12, struct.pack("<HB", instance(trap), generation))
        if replaced:
            trap, _ = trap_instance(m)
        m.cpu.mem_write(slot(m, 0, SOURCE), struct.pack("<5I", trap, 7, 1, 0, 0))

    m.call("Duel_AppendInstanceTarget", entry, 0, GRAVEYARD, instance(monster))
    resolve_target(m, row, entry, source, monster, [monster])
    linked = bool(trap) and not replaced
    expect("link command", commands(m), [(53, 0x1700, 0x500, 0)] if linked else [])
    drain(m)
    expect("source link", m.call(LINK, 0, SOURCE, 0, TARGET), int(linked))
    expect("neighbor", m.call(LINK, 0, SOURCE + 1, 0, TARGET), 0)
    expect("linked cards", m.call(COUNT, 0, SOURCE), int(linked))
    expect("link kind", m.call(KIND, 0, TARGET, 0, SOURCE), 7 if linked else 0)
    if linked:
        index = m.word(slot(m, 0, TARGET) + 8) >> 16
        node = m.addr["data_ov003_0229d33c"] + 10 * index
        expect("link record", struct.unpack("<5H", m.cpu.mem_read(node, 10)), (0x500, 0x17, 0, 1, 0))

    cards = {TARGET: monster, SOURCE: trap}
    own, rival = hand(m, 0), hand(m, 1)
    if method == RETURN_ACTION:
        # Action 3 returns the selected card. Only the trap can take the other card with it.
        m.call(RETURN_ACTION, 0, zone, 0, 3, limit=5000000)
        expect("return destination", m.word(m.addr["gDuelFieldSelection"] + 0x44), 11)
        expect("return flags", m.word(m.addr["gDuelFieldSelection"] + 0x48), 0)
        expected = [(63, zone * 2, 342, 1)]
        own.append(cards[zone] | 0x80000)
        grave = [TARGET] if linked and zone == SOURCE and not keep else []
    else:
        m.call(method, entry, 0, zone, limit=5000000)
        expected = []
        grave = [zone]
        if linked and (zone == TARGET or not keep):
            grave.append(TARGET if zone == SOURCE else SOURCE)
    m.call("func_ov003_021cde54", limit=5000000)
    expected.extend((48, z, GRAVEYARD, instance(cards[z])) for z in grave)
    expect("ordered transfers", commands(m), expected)
    drain(m)
    m.call("func_ov003_021cde54", limit=5000000)
    expect("transfer complete", m.word(m.addr["gDuelFieldSelection"] + 24), 0)
    expect("transfer mask", m.word(m.players + 0x167C), 0)
    expect("hand", hand(m, 0), own)
    expect("other hand", hand(m, 1), rival)
    expect("graveyard", active_graveyard(m), [cards[z] | 0x100000 for z in grave])
    expect("other graveyard", m.word(m.players + 0xB3C + 20), 0)
    for z, card in cards.items():
        expect(f"zone {z}", m.word(slot(m, 0, z)), 0 if z == zone or z in grave else card)
    expect("link cleared", m.call(LINK, 0, SOURCE, 0, TARGET), 0)
    expect("no linked cards", m.call(COUNT, 0, SOURCE), 0)
    expect("kind cleared", m.call(KIND, 0, TARGET, 0, SOURCE), 0)
    expect("field stable", m.call("func_ov003_02248154", limit=5000000), 0)


def check_link(root, deal, keep):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)

    def fresh():
        m = Decision(root, rom, recorder)
        m.decide(decks, deal, local=True)
        return m

    check_reader(fresh(), keep)
    for method in (RETURN_ACTION, DESTROY, SEND):
        for zone in (SOURCE, TARGET):
            check_case(fresh(), CALL_OF_THE_HAUNTED, zone, method, keep)
    check_case(fresh(), CALL_OF_THE_HAUNTED, SOURCE, DESTROY, keep, replaced=True)
    check_case(fresh(), MONSTER_REBORN, TARGET, DESTROY, keep)
    print(f"{root} OK: 7 callers, 64 flag cases, 40 IDs and 8 summons, keep monster={keep}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--keep-monster", action="store_true", help="expect Call's removal to leave the monster")
    args = parser.parse_args()
    deal = next(d for d in DEALS if d.seed == 44967)
    for root in args.links:
        check_link(root, deal, args.keep_monster)


if __name__ == "__main__":
    main()
