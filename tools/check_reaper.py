"""Follow a prepared field target through the end of resolution and the graveyard transfer."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import expect
from check_duel_ai import DEALS, Decision
from check_field_target import (
    MONSTER,
    NIGHTMARE,
    REAPER,
    SERVANT,
    SOURCE,
    TRAP,
    check_target,
)
from check_field_value import slot
from check_shift import overlays


def check_list(m):
    """Include a skipped kind, duplicate keys and duplicate values on the shared list."""
    pool = m.addr["data_ov003_0229d33c"]
    for index, (key, kind, value, following) in enumerate((
        (REAPER, 6, 18, 2), (REAPER, 5, 20, 3), (NIGHTMARE, 2, 18, 4), (REAPER, 2, 18, 0)
    ), 1):
        m.cpu.mem_write(pool + 10 * index, struct.pack("<5H", key, kind, value, 0, following))
    m.store(slot(m, 1, 11) + 8, 1 << 16)
    expect("first eligible key", m.call("Duel_FindEffectByKey", 1, REAPER), pool + 20)
    expect("exact kind", m.call("Duel_FindEffectByKind", 1, REAPER, 2), pool + 40)
    expect("kind limit", m.call("Duel_FindEffectByKind", 1, REAPER, 6), 0)
    expect("exact value", m.call("Duel_FindEffectByValue", 1, REAPER, 18), pool + 40)
    expect("empty list", m.call("Duel_FindEffectByKey", 0, REAPER), 0)
    expect("shared list", m.call("Duel_HasSlotEffect", 1, 11, REAPER), 1)
    expect("other side", m.call("Duel_HasSlotEffect", 0, 11, REAPER), 0)
    for value, index in ((18, 4), (20, 2), (22, 0)):
        expect("slot index", m.call("Duel_GetSlotEffectIndex", 1, 11, REAPER, value), index)
        expect("slot value", m.call("Duel_HasSlotEffectValue", 1, 11, REAPER, value), int(index != 0))


def commands(m):
    return [struct.unpack("<4H", m.cpu.mem_read(m.commands + 8 * i, 8)) for i in range(m.word(m.queue + 8))]


def drain(m):
    # Command 48 can leave the pending queue before it updates the field.
    for _ in range(48):
        if not (m.word(m.queue + 8) or m.word(m.queue + 12)):
            return
        m.call("func_ov003_021c4028", limit=5000000)
    raise AssertionError("command still active")


def resolve(m, side, cid, owner, zone, ignore, *, stale=False):
    monster = zone == 4
    source = MONSTER if monster else TRAP
    skipped = ignore and cid == REAPER and owner != side and monster
    marked = not skipped and cid != SERVANT
    check_target(m, side, cid, (owner, zone, source, source, monster), marked)
    target = slot(m, side, 2)
    original = m.word(target)
    player = m.players + side * 0xB3C
    expect("initial graveyard", m.word(player + 20), 0)

    # Resume at step 7 after the effect body. Keep the actual choice and field marker.
    entry = m.addr["data_ov003_0229a7fc"]
    context = m.addr["data_ov003_0229a9fc"]
    stage = m.addr["gDuelEffectDispatch"] + 0x68
    m.cpu.mem_write(entry, bytes(m.cpu.mem_read(SOURCE, 36)))
    if stale:
        m.cpu.mem_write(entry + 12, struct.pack("<H", owner + 20))
    m.store(context + 0x40, 1)
    m.store(context + 0x50, entry)
    m.store(stage, 7)
    m.store(m.duel + 0x34, owner)
    card = source | owner << 14 | 9 << 23
    m.cpu.mem_write(slot(m, owner, zone), struct.pack("<5I", card, 7, 1, 0, 0))
    expect("end effect", m.call("func_ov003_021d49d4", limit=5000000), 1)
    expect("end stage", m.word(stage), 100)
    converts = marked and not stale
    flag = side << 15
    expect("second marker command", (53 | flag, 0x202, NIGHTMARE, 0) in commands(m), converts)
    drain(m)
    expect("second marker", m.call("Duel_HasSlotEffect", side, 2, NIGHTMARE), int(converts))

    # Servant alone also takes a separate removal path without either marker.
    moves = converts or cid == SERVANT
    selection = m.addr["gDuelFieldSelection"]
    mask = m.players + 0x167C
    expect("field check", m.call("func_ov003_02248154", limit=5000000), int(moves))
    expect("clear marker", commands(m), [(54 | flag, 0x102, NIGHTMARE, 1)] if converts else [])
    drain(m)
    expect("pending", m.word(selection + 24), int(moves))
    expect("mask", m.word(mask), 1 << (side * 16 + 2) if moves else 0)
    expect("still on field", m.word(target), original)
    if moves:
        expect("destination", m.word(selection + 0x44), 14)
        m.call("func_ov003_021cde54", limit=5000000)
        expect("move instance", commands(m), [(48 | flag, 2, 14, 22 + side)])
        drain(m)
        m.call("func_ov003_021cde54", limit=5000000)
    expect("transfer complete", (m.word(selection + 24), m.word(mask)), (0, 0))
    expect("field", m.word(target), 0 if moves else original)
    expect("graveyard size", m.word(player + 20), int(moves))
    expect("graveyard card", m.word(player + 0x55C), original | 0x100000 if moves else 0)
    expect("other graveyard", m.word(m.players + (1 - side) * 0xB3C + 20), 0)


def check_link(root, ignore):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, _ = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)
    m = Decision(root, rom, recorder)
    start = m.addr["data_ov003_02298e58"]
    initial = bytes(m.cpu.mem_read(start, overlays(rom)["ov005"][1] - start))
    check_list(m)
    for side in (0, 1):
        other = 1 - side
        for cid, owner, zone, stale in (
            (REAPER, other, 4, False), (REAPER, side, 4, False), (REAPER, other, 5, False),
            (REAPER, side, 4, True), (NIGHTMARE, other, 4, False), (SERVANT, other, 4, False),
        ):
            m.cpu.mem_write(start, initial)
            m.events.clear()
            resolve(m, side, cid, owner, zone, ignore, stale=stale)
    print(f"{root} OK: 6 readers, 12 resolutions, both fields and graveyards, ignore opposing monsters={ignore}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--ignore-opposing-monsters", action="store_true", help="expect the Spirit Reaper edit")
    args = parser.parse_args()
    for root in args.links:
        check_link(root, args.ignore_opposing_monsters)


if __name__ == "__main__":
    main()
