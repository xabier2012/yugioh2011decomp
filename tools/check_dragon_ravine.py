"""Follow Dragon Ravine through search, discard, rescoring and transfer in linked ARM code."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter, redirect
from check_display_cells import ARGS, RETURN, expect
from check_duel_ai import DEALS, Decision
from check_last_turn import instance
from check_shift import check_ai_score_calls, overlays
from unicorn import UC_HOOK_CODE

DECK = "WCS055_Levatein"
RAVINE = 0x2359
SARCOPHAGUS = 0x1811
DUX, LEGIONNAIRE, DARKSPEAR = 0x20C4, 0x20C5, 0x20C7
ROWS = (
    0x0B8060C5, 0x0E8060C8, 0x0B0060C5, 0x0A0060C4, 0x0D0060C7,
    0x0C0060C5, 0x0A8060C4, 0x0E0060C8, 0x098060C4, 0x0F0060C8, 0x0C8060C7,
)


def observe_scores(duel):
    # Observe the caller immediately after the evaluator returns, even if its body grows.
    scores = []
    pc = duel.addr["DuelAI_ScoreTarget"] + 0x36
    duel.cpu.hook_add(UC_HOOK_CODE, lambda cpu, *_: scores.append(cpu.reg_read(ARGS[0])), begin=pc, end=pc)
    return scores


def check_deal(root, rom, files, general):
    """Use a real deck at row 22. Leave all draws, discards and decisions to the game."""
    _, recorder, decks = prepare_encounter(root, redirect(files, DECK), NARUMI, DECK, first=1, seed=43)
    duel = Decision(root, rom, recorder, extra=15)
    scores = observe_scores(duel)
    indices = []
    calls = []

    def observe(cpu, pc, size, name):
        row, mode, work = (cpu.reg_read(reg) for reg in ARGS[:3])
        expect("mode and flags", (mode, duel.word(work + 8)), (1, 0x40))
        expect("original CID", duel.word(work + 12) & 0xFFFF, RAVINE)
        calls.append((duel.updates, row, name))

    for name in ("DuelAI_ScoreTargetStats", "DuelAI_ScoreMode1"):
        pc = duel.addr[name]
        duel.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
    pc = duel.addr["Duel_SetTargetIndex"]
    duel.cpu.hook_add(UC_HOOK_CODE, lambda cpu, *_: indices.append((duel.updates, cpu.reg_read(ARGS[0]))),
                      begin=pc, end=pc)
    duel.play(decks, 0, first=1, seed=43, expired=False)
    events = duel.advance(164)
    expect("Ravine activations", [t for t, e in events if e == (34, 16405, RAVINE, 79)], [90, 132])
    expect("Darkspear discard", (144, (26, 55, 215, 16413)) in events, True)
    player = duel.players + 0xB3C
    hand = player + 0x124
    deck = player + 0x304
    before = bytes(duel.cpu.mem_read(hand, 16))
    cards = list(struct.unpack("<34I", duel.cpu.mem_read(deck, 34 * 4)))
    expect("four cards after discard", duel.word(player + 12), 4)
    expect("discarded instance", duel.word(player + 0x55C), 0x0D8060C7)
    info = duel.addr["gDuelTargetList"]
    expect("search header", struct.unpack("<4H", duel.cpu.mem_read(info, 8)), (1, 6, 3, 11))
    expect("eleven candidates", struct.unpack("<11I", duel.cpu.mem_read(info + 12, 44)), ROWS)
    initial = [201200, 200500, 201700, 201000]
    expect("scores before discard", scores, initial)
    chosen = 3 if general else 4
    word = ROWS[chosen]
    source = cards.index(word) << 6 | 27
    cards.remove(word)
    events = duel.advance(175)
    expect("simulated and actual choices", indices, [(125, 3), (165, chosen)])
    names = ["DuelAI_ScoreTargetStats"] if general else ["DuelAI_ScoreTargetStats", "DuelAI_ScoreMode1"]
    expect("evaluation order", calls, [(tick, i, name) for tick in (125, 165) for i in (0, 1, 3, 4) for name in names])
    expect("scores after discard", scores[4:], initial if general else [82700, 200500, 82200, 201000])
    expect("card to hand", events[:2], [(168, (26, instance(word), source, 279)), (171, (19, 1, 4, 0))])
    expect("hand and deck", (duel.word(player + 12), duel.word(player + 16)), (5, 33))
    expect("fifth card", duel.cpu.mem_read(hand, 20), before + struct.pack("<I", word))
    expect("remaining deck", sorted(struct.unpack("<33I", duel.cpu.mem_read(deck, 132))), sorted(cards))


def check_pair(root, rom, files, general):
    """Use a separate local controller to vary the spell and the effective race in the graveyard."""
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, decks = prepare_encounter(root, files, NARUMI, NARUMI.stem, first=1, seed=deal.seed)
    duel = Decision(root, rom, recorder)
    scores = observe_scores(duel)
    duel.decide(decks, deal, local=True)
    player = duel.players + 0xB3C
    work = RETURN - 0x900
    duel.store(duel.addr["data_ov003_022c432c"] + 0x58, work + 0x500)
    original = [duel.word(player + 0x304 + 4 * i) for i in range(3)]
    # The AI reads eight serial bits even though this deck uses only the low seven.
    row = duel.addr["gDuelTargetList"] + 12
    saved = duel.word(row)
    for serial in (0, 127, 128, 255):
        for owner in (0, 1):
            duel.store(row, 0x807F8000 | (serial << 23) | (owner << 14) | DUX)
            expect("packed CID", duel.call("DuelAI_GetTargetCid", 0), DUX)
            expect("packed owner", duel.call("DuelAI_GetTargetOwner", 0), owner)
            expect("packed instance", duel.call("DuelAI_GetTargetInstance", 0), serial * 2 + owner)
    duel.store(row, saved)
    for spell, grave, world in (
        (RAVINE, DARKSPEAR, False), (SARCOPHAGUS, DARKSPEAR, False),
        (RAVINE, 0x2175, False), (RAVINE, DARKSPEAR, True),
    ):
        duel.cpu.mem_write(work, bytes(0x700))
        duel.store(player + 0x10, 2)
        duel.store(player + 0x14, 1)
        for i, cid in enumerate((DUX, LEGIONNAIRE, grave)):
            word = (original[i] & ~0x3FFF) | cid
            duel.store(player + 0x304 + 4 * i if i < 2 else player + 0x55C, word)
            duel.store(duel.addr["data_ov003_0229c33c"] + instance(word) * 8, cid)
        if world:
            # Put Zombie World in the other player's field zone.
            duel.cpu.mem_write(duel.players + 0x34 + 20 * 10, struct.pack("<5I", 0x1EB1, 6, 1, 0, 0))
        expect("pair count", duel.call("Duel_BuildTargetList", 1, spell, 0), 2)
        for i, cid in enumerate((DUX, LEGIONNAIRE)):
            expect("CID", duel.call("DuelAI_GetTargetCid", i), cid)
            expect("CID after zone check", duel.call("DuelAI_GetTargetCidAfterFieldCheck", i), cid)
            expect("owner", duel.call("DuelAI_GetTargetOwner", i), 1)
            expect("instance", duel.call("DuelAI_GetTargetInstance", i), instance(original[i]))
        scores.clear()
        result = [duel.call("DuelAI_ChooseTarget", 1, spell, 0, 0, work) for _ in range(2)]
        special = grave == DARKSPEAR and not world and not (general and spell == RAVINE)
        expect("pair choice", result, [0xFFFFFFFE, int(special)])
        expect("pair scores", scores, [82200, 82700] if special else [201700, 201200])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--general", action="store_true", help="expect general scoring for Dragon Ravine in mode 1")
    args = parser.parse_args()
    for root in args.links:
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        if args.general:
            start = overlays(rom)["ov005"][1]
            check_ai_score_calls(start, (root / "build/arm9_ov005.bin").read_bytes(), 20, wrapper_growth=20)
        files = pac.nitrofs_files(rom)
        check_deal(root, rom, files, args.general)
        check_pair(root, rom, files, args.general)
        target = "Dux" if args.general else "Darkspear"
        print(f"{root} OK: Dragon Ravine, 11 rows, {target} to hand, two-card and Zombie World controls")


if __name__ == "__main__":
    main()
