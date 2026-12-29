"""Run the AI's two field evaluations with a pending revival and a real graveyard target."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import RETURN, expect
from check_duel_ai import DEALS, Decision
from check_field_attribute import BATTLE_OF_THE_ELEMENTS, GOZEN_MATCH
from check_field_race import RIVALRY, place
from check_last_turn import instance
from check_shift import destination
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP

CALL_OF_THE_HAUNTED, MONSTER_REBORN = 0x137D, 0x12EA
SABER_BEETLE, LEVEL_EATER, JURRAC_VELO = 0x19C9, 0x20F8, 0x1FA1
GRAVEYARD = 14


def take(m, side, cid):
    """Move a dealt deck instance without changing its registry entry or the remaining order."""
    player = m.players + side * 0xB3C
    size = m.word(player + 16)
    deck = player + 0x304
    cards = [m.word(deck + 4 * i) for i in range(size)]
    index = next(i for i, card in enumerate(cards) if card & 0x3FFF == cid)
    card = cards.pop(index)
    m.store(player + 16, size - 1)
    m.cpu.mem_write(deck, struct.pack(f"<{size}I", *cards, 0))
    return card


def check_calls(m):
    delta = m.addr["DuelAI_EvaluateFieldScores"] - 0x02351508
    refresh = m.addr["DuelAI_RefreshFieldScores"]
    for name, sites in (
        ("DuelAI_HasSingleTarget", (0x023154B8 + delta, 0x0235164E + delta, refresh + 0x106)),
        ("DuelAI_PreviewFieldTarget", (0x023516A4 + delta, 0x02351A9A + delta)),
    ):
        for pc in sites:
            expect(f"{name} call at {pc:#x}", destination("thumb_call", pc, m.word(pc)), m.addr[name])
    expect("missing candidate", m.call("DuelAI_HasSingleTarget", 0), 0)


def check_position(m, source, count, zone, skip_call):
    target = take(m, 0, SABER_BEETLE)
    m.store(m.players + 20, 1)
    m.store(m.players + 0x55C, target)
    place(m, 0, take(m, 0, LEVEL_EATER))
    place(m, 1, take(m, 1, JURRAC_VELO))
    expect("one legal target", m.call("Duel_BuildTargetList", 0, source, 0), 1)
    expect("Saber Beetle", m.word(m.addr["gDuelTargetList"] + 12), target)

    # Stage a pending effect. The count and stale zone controls deliberately disagree with the list.
    entry = m.addr["data_ov003_0229a7fc"]
    choice = instance(target) << 5 | zone << 1
    m.cpu.mem_write(entry, struct.pack("<HBB12xB1xHH14x", source, 0, 5, count, count, choice))
    m.store(m.addr["data_ov003_0229a9fc"] + 0x40, 1)
    expect("one target", m.call("DuelAI_HasSingleTarget", entry), int(count == 1))

    passes = []
    evaluator = m.addr["DuelAI_EvaluateFieldScores"]

    def observe(cpu, *_):
        passes.append(m.word(cpu.reg_read(UC_ARM_REG_SP) + 4))

    before = bytes(m.cpu.mem_read(m.players, 2 * 0xB3C))
    hook = m.cpu.hook_add(UC_HOOK_CODE, observe, begin=evaluator, end=evaluator)
    try:
        m.call("DuelAI_RefreshFieldScores", 0, limit=12000000)
    finally:
        m.cpu.hook_del(hook)
    expect("pass modes", passes, [0, 1] if count == 1 else [0])
    expect("no separate request", m.word(m.addr["data_ov003_022c412c"] + 0x64), 0)
    # Monster Reborn leaves a temporary card past the active graveyard. Check that word separately.
    after = bytes(m.cpu.mem_read(m.players, len(before)))
    residue = 0x14800000 | MONSTER_REBORN if source == MONSTER_REBORN else 0
    expect("unused graveyard slot", m.word(m.players + 0x560), residue)
    expect("players after preview", after == before[:0x560] + struct.pack("<I", residue) + before[0x564:], True)

    preview = count == 1 and zone == GRAVEYARD and not (source == CALL_OF_THE_HAUNTED and skip_call)
    card = RETURN - 0x900
    for side in (0, 1):
        sign = 1 if side == 0 else -1
        first = -2000 * sign
        score = 2400 * sign if preview else first
        address = m.addr["data_ov003_0229deac"] + 0x25F24 + 0x1A0 * side
        label = f"{source:#x}, {count} targets, zone {zone}, side {side}"
        expect(label, struct.unpack("<4h", m.cpu.mem_read(address, 8)), (score, score, first, first))
        for index, cid in enumerate((RIVALRY, GOZEN_MATCH, BATTLE_OF_THE_ELEMENTS), 455):
            row = m.call("DuelAI_GetRule", side, m.addr["gDuelAIPhaseRules"], index)
            m.cpu.mem_write(card, struct.pack("<HB33x", cid, side))
            result = m.call("DuelAI_RunRule", card, 0, row, limit=12000000)
            expect(f"rule {index}, {label}", result, int(score > 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--skip-call", action="store_true", help="omit only Call of the Haunted from the preview")
    args = parser.parse_args()
    deal = next(d for d in DEALS if d.seed == 44967)
    for root in args.links:
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        files = pac.nitrofs_files(rom)
        _, recorder, decks = prepare_encounter(root, files, NARUMI, NARUMI.stem, first=1, seed=deal.seed)
        for source, count, zone in (
            (CALL_OF_THE_HAUNTED, 1, GRAVEYARD),
            (CALL_OF_THE_HAUNTED, 0, GRAVEYARD),
            (CALL_OF_THE_HAUNTED, 2, GRAVEYARD),
            (CALL_OF_THE_HAUNTED, 1, 13),
            (MONSTER_REBORN, 1, GRAVEYARD),
        ):
            m = Decision(root, rom, recorder)
            m.decide(decks, deal, local=True)
            check_calls(m)
            check_position(m, source, count, zone, args.skip_call)
        print(f"{root} OK: 5 calls, 5 positions, both sides, rules 455-457, skip Call={args.skip_call}")


if __name__ == "__main__":
    main()
