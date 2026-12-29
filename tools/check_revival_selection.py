"""Follow the AI's graveyard choice from a pending effect to command 40 and the field preview."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import expect
from check_dragon_ravine import observe_scores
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
from check_last_turn import instance
from check_shift import (
    EFFECT_TABLES,
    check_ai_fusion_calls,
    check_ai_score_calls,
    check_ai_turn_calls,
    destination,
    overlays,
)

GRASSCHOPPER = 0x1C1F
ATTACK = {SABER_BEETLE: 2400, GRASSCHOPPER: 2350}
EFFECT_ROWS = {CALL_OF_THE_HAUNTED: 0x0227FD8C, MONSTER_REBORN: 0x0227F5DC}
SELECT = "Duel_SelectEffectTarget"


def check_growth(root, rom, m):
    start = overlays(rom)["ov005"][1]
    growth = m.addr["DuelAI_ScoreTarget"] - 0x0235DF74
    image = (root / "build/arm9_ov005.bin").read_bytes()
    check_ai_score_calls(start, image, growth, wrapper_growth=growth)
    check_ai_fusion_calls(start, image, score_growth=growth)
    check_ai_turn_calls(Path("extract/eur/arm9_overlays/ov005.bin").read_bytes(), image, growth)


def check_storage(m):
    entry = m.addr["data_ov003_0229a7fc"]
    m.cpu.mem_write(entry, bytes(36))
    slots = [0] * 6
    for i in range(7):
        side, zone, tag, flags = i % 2, GRAVEYARD - i, 120 + i, i % 4
        m.store(m.addr["data_ov003_0229c33c"] + 8 * tag, flags << 17)
        m.store(m.addr["data_ov003_0229a9fc"] + 0x58, 37 + i)
        m.call("Duel_AppendInstanceTarget", entry, side, zone, tag)
        if i < 5:
            slots[i] = side | zone << 1 | tag << 5 | flags << 14
        elif i == 5:
            slots[i] = 42
        expect("target slots", struct.unpack("<BBH6H", m.cpu.mem_read(entry + 16, 16)), (i + 1, 0, i + 1, *slots))
        expect("queue size", m.word(m.queue + 8), i + 1)
        command = struct.unpack("<4H", m.cpu.mem_read(m.commands + 8 * i, 8))
        expect("target command", command, (40 | side << 15, zone, tag, i + 1))


def check_selector_links(m):
    # The selector can move independently of the rest of the overlay.
    delta = m.addr["data_ov003_02275c04"] - EFFECT_TABLES[0][0]
    original = Path("extract/eur/arm9_overlays/ov003.bin").read_bytes()
    counts = []
    for base, size in EFFECT_TABLES:
        count = 0
        for site in range(base + 0x14, base + size * 24, 24):
            if struct.unpack_from("<I", original, site - 0x02141700)[0] == 0x02235605:
                expect(f"effect pointer {site:#x}", m.word(site + delta), m.addr[SELECT] | 1)
                count += 1
        counts.append(count)
    expect("shared selector rows", counts, [71, 61, 93, 92])
    for pc in (0x0223639A, 0x02237A3E, 0x022380AC, 0x02238A24, 0x02238C10, 0x02238C48, 0x02238D4A):
        expect(f"selector call {pc:#x}", destination("thumb_call", pc, m.word(pc)), m.addr[SELECT])


def check_request(m, entry, response, job, source, cards, scores, bonus):
    expect("dispatch", m.call(SELECT, entry, limit=8000000), 0)
    expect("waiting", m.word(response), 2)
    expect("AI job", [m.word(job + offset) for offset in (0, 4, 44, 48)], [0x3F1, source, 6, 0])
    for _ in range(32):
        if m.call("func_ov003_0226ad8c", limit=12000000):
            break
    else:
        raise AssertionError("AI selection timed out")
    expect("finished job", m.word(job), 0)
    expected = [200000 + ATTACK[cid] + (bonus if source == CALL_OF_THE_HAUNTED and cid == GRASSCHOPPER else 0)
                for cid in cards]
    expect(f"{source:#x} scores for {cards}", scores, expected)
    winner = expected.index(max(expected))
    expect("answer count", m.word(m.players + 0x3134), 1)
    ranks = [m.call("func_ov003_0219c8b8", i) for i in range(len(cards))]
    expect("ranks", ranks, [int(i == winner) for i in range(len(cards))])
    return winner


def check_selection(m, source, cards, args):
    objects = [take(m, 0, cid) for cid in cards]
    m.store(m.players + 20, len(cards))
    for i, card in enumerate(objects):
        m.store(m.players + 0x55C + 4 * i, card)
    place(m, 0, take(m, 0, LEVEL_EATER))
    place(m, 1, take(m, 1, JURRAC_VELO))

    # Stage the pending source and AI controller, leaving the choice empty.
    row = m.addr["data_ov003_02275c04"] + EFFECT_ROWS[source] - 0x02275C04
    expect("selection callback", m.word(row + 0x14), m.addr[SELECT] | 1)
    entry = m.addr["data_ov003_0229a7fc"]
    context = m.addr["data_ov003_0229a9fc"]
    response = m.addr["gDuelResponse"]
    targets = m.addr["gDuelTargetList"]
    work = m.addr["data_ov003_0229deac"]
    job = work + 0x5104
    m.store(m.addr["gDuelControlModes"], 1)
    m.cpu.mem_write(entry, struct.pack("<HBB32x", source, 0, 5))
    m.store(context + 0x50, entry)
    m.store(context + 0x40, 1)
    m.store(response, 0)
    # Keep both monsters in the graveyard even when the edited rule excludes one.
    if args.level_five and source == CALL_OF_THE_HAUNTED:
        objects = [obj for cid, obj in zip(cards, objects, strict=True) if cid != SABER_BEETLE]
        cards = tuple(cid for cid in cards if cid != SABER_BEETLE)
    automatic = args.auto_call and source == CALL_OF_THE_HAUNTED and len(cards) == 1
    scores = observe_scores(m)
    expect("build list", m.call(SELECT, entry, limit=8000000), int(not cards))
    expect("list size", m.word(targets + 4) >> 16, len(cards))
    expect("candidate order", [m.word(targets + 12 + i * 4) for i in range(len(cards))], objects)
    expect("selection step", m.word(response), 2 if automatic else int(bool(cards)))
    expect("no early command", m.word(m.queue + 8), 0)
    if not cards:
        expect("no job", m.word(job), 0)
        expect("no scores", scores, [])
        return

    if automatic:
        expect("no AI job", m.word(job), 0)
        expect("no scoring", scores, [])
        winner = 0
    else:
        winner = check_request(m, entry, response, job, source, cards, scores, args.bonus)
    expect("accept", m.call(SELECT, entry, limit=8000000), 1)
    expect("selected index", m.word(targets + 4) & 0xFFFF, winner)
    tag = instance(objects[winner])
    packed = struct.unpack("<BBHH", m.cpu.mem_read(entry + 16, 6))
    expect("stored target", packed, (1, 0, 1, tag << 5 | GRAVEYARD << 1))
    expect("one command", m.word(m.queue + 8), 1)
    expect("command", struct.unpack("<4H", m.cpu.mem_read(m.commands, 8)), (40, GRAVEYARD, tag, 1))

    m.call("DuelAI_RefreshFieldScores", 1, limit=18000000)
    for side, sign in enumerate((1, -1)):
        address = work + 0x25F24 + 0x1A0 * side
        attack = sign * ATTACK[cards[winner]]
        # Skipping the AI request also changes the first evaluation in this position.
        first = (-2000 if automatic else -1300) * sign
        expect("preview", struct.unpack("<4h", m.cpu.mem_read(address, 8)), (attack, attack, first, first))


def check_link(root, deal, args):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)

    def fresh():
        m = Decision(root, rom, recorder)
        m.decide(decks, deal, local=True)
        return m

    m = fresh()
    check_selector_links(m)
    if args.bonus:
        check_growth(root, rom, m)
    check_storage(m)
    pair = (SABER_BEETLE, GRASSCHOPPER)
    for source in EFFECT_ROWS:
        for cards in (pair, pair[::-1], (GRASSCHOPPER,), (SABER_BEETLE,), ()):
            check_selection(fresh(), source, cards, args)
    print(f"{root} OK: 317 rows, 7 calls, 10 positions, command 40, both previews, "
          f"bonus={args.bonus}, auto={args.auto_call}, level cap={args.level_five}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--bonus", type=int, choices=(0, 50, 51), default=0,
                        help="expected Grasschopper bonus for Call of the Haunted")
    parser.add_argument("--auto-call", action="store_true", help="expect automatic selection for one legal Call target")
    parser.add_argument("--level-five", action="store_true", help="expect Call to exclude monsters above level 5")
    args = parser.parse_args()
    deal = next(d for d in DEALS if d.seed == 44967)
    for root in args.links:
        check_link(root, deal, args)


if __name__ == "__main__":
    main()
