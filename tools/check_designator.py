"""Check D.D. Designator from Narumi's edited deck through effect resolution."""

import argparse
import struct
from pathlib import Path

from check_deck_redirect import NARUMI, SALIDA, prepare_encounter
from check_display_cells import RETURN, expect
from check_duel_ai import Decision
from check_last_turn import STRIDE, answer_prompt, instance
from check_oath import SELECT
from check_oath_duel import PLAYER_HAND, SEED, spell_files
from check_salida import check_target_calls
from check_shift import EFFECT_TABLES
from unicorn import UC_HOOK_CODE

DESIGNATOR = 0x16D3
LOCUSTS = 0x152B
SABER_BEETLE = 0x19C9
NAMES = {
    0x0227AB3C: 0x169D, 0x0227FCFC: 0x1368, 0x02280A4C: 0x1568,
    0x02281394: DESIGNATOR, 0x02281B14: 0x1803, 0x02287B8C: 0x15DE,
}


def check_play_row(m, row):
    """Probe the optional AI rule after the duel trace has been checked."""
    setup = m.addr["gDuelSetup"]
    main = m.addr["gDuelAIMainRules"]
    entry = RETURN - 0x900
    expect("Narumi deck", m.word(setup + 0xEC), NARUMI.row)
    expect("deck callback", m.word(main + 1240 * 8 + 4), m.addr["DuelAI_CheckDesignatorDeck"] | 1)

    def check(index, cid, side, allowed):
        rule = main + index * 8
        expect("rule CID", m.word(rule) & 0x3FFF, cid)
        m.cpu.mem_write(entry, struct.pack("<HBB32x", cid, side, 11))
        expect(f"rule {index}, side {side}", m.call("DuelAI_RunRule", entry, 0, rule), int(allowed))

    for deck in (NARUMI.row, SALIDA.row):
        m.store(setup + 0xEC, deck)
        check(1240, DESIGNATOR, 1, deck == row)
        check(1240, DESIGNATOR, 0, False)
        check(50, 0x1D19, 1, True)  # Original unconditional callback.
    m.store(setup + 0xEC, row)
    for offset in (0x80, 0xBC, 0x464, 0xE8):
        expect("standard duel setup", m.word(setup + offset), 0)
        m.store(setup + offset, 1)
        check(1240, DESIGNATOR, 1, False)
        m.store(setup + offset, 0)
    m.store(setup + 0xEC, NARUMI.row)


def check_link(root, path, guess, keep, blocked, other_row=False, play_row=None):
    hit = guess in (LOCUSTS, SABER_BEETLE)
    penalty = not hit and not keep
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    files = spell_files(rom, path, DESIGNATOR)
    config, recorder, decks = prepare_encounter(root, files, NARUMI._replace(turn_option=1), NARUMI.stem,
                                                first=1, seed=SEED)
    expect("fixed story seed", struct.unpack_from("<I", config, 0x460), (SEED,))
    lengths = struct.unpack("<2H", recorder.cpu.mem_read(recorder.log + 0x238, 4))
    m = Decision(root, rom, recorder, extra=0x240 + sum(lengths) + 3 - 0x2C8)
    m.play(decks, 0, first=1, seed=SEED, expired=False)
    m.advance(64)
    delta = m.addr["data_ov003_02275c04"] - EFFECT_TABLES[0][0]
    for row, cid in NAMES.items():
        expect("name source", m.word(row + delta), cid)
        expect("name selector", m.word(row + delta + 20), m.addr[SELECT] | 1)
    expect("Designator resolver", m.word(0x02281398 + delta), m.addr["Duel_ResolveDDDesignator"] | 1)
    main = m.addr["gDuelAIMainRules"]
    expect("appended rule", m.word(main + 1240 * 8), DESIGNATOR | 15 << 14)
    expect("original last rule", m.word(main + 1239 * 8) & 0x3FFF, 0x228F)
    check_target_calls(root, rom, m.addr, hit or other_row or play_row is not None, 0, False)

    def hand(base):
        return sorted(m.word(base + 0x124 + 4 * i) & 0x3FFF for i in range(m.word(base + 12)))

    player, rival = m.players, m.players + STRIDE
    expect("opening hand", hand(player), sorted(PLAYER_HAND))
    expect("Narumi's hand", hand(rival), sorted((8097, 8098, DESIGNATOR, 8239, 8398, 6818)))
    skipped = play_row == SALIDA.row
    if blocked or skipped:
        checks = []
        gate = m.addr["Duel_CheckDesignatorActivation"]

        def observe(cpu, address, size, data):
            checks.append(m.word(player + 12))

        m.cpu.hook_add(UC_HOOK_CODE, observe, begin=gate, end=gate)
        # A legal card adds one AI rule evaluation on each of the two attempts.
        # The summon announcement precedes removal from the hand by one update.
        events = m.advance(179 if skipped else 177)
        expect("checked both attempts", checks, [5, 5])
        expect("AI evaluations", m.trace.count(("callback", DESIGNATOR, 1240)), 2 if skipped else 0)
        expect("alternative action", [args for _, args in events if args[0] in (34, 72)], [(72, 1, 8097, 1)])
        expect("Designator still in hand", hand(rival), sorted((8098, DESIGNATOR, 8239, 8398, 6818)))
        expect("player's hand", hand(player), sorted(PLAYER_HAND))
        reason = "skipped by AI" if skipped else "blocked with five opposing cards"
        print(f"{root} Designator {reason}, Jurrac Velo summoned")
        return m
    events = m.advance(114)
    expect("additional rule used", ("callback", DESIGNATOR, 1240) in m.trace, True)
    expect("placement", (108, (34, 16399, DESIGNATOR, 7)) in events, True)
    expect("declaration", m.word(player + 0x3134), guess)
    expect("same random stream at response", m.word(player + 0x30A8), 0x47CFE74B)
    expect("first response", events[-1], (114, (54, 1, 1, 1)))
    answer_prompt(m, False)
    expect("second response", m.advance(117)[-1], (117, (54, 3, 1, 0)))
    answer_prompt(m, False)
    events = m.advance(160)
    expect("hand visibility", [args for _, args in events if args[0] == 20], [(20, 0, 1, 0), (20, 0, 0, 0)])
    expect("hand picker", [args[1] for _, args in events if args[0] == 80],
           [1] if penalty else [0] if guess == SABER_BEETLE else [])
    expect("banished counts", (m.word(player + 28), m.word(rival + 28)), (int(hit), int(penalty)))
    remaining = list(PLAYER_HAND)
    if hit:
        remaining.remove(guess)
        expect("banished CID", m.word(player + 0x7B4) & 0x3FFF, guess)
    elif penalty:
        expect("penalty CID", m.word(rival + 0x7B4) & 0x3FFF, 6818)
    if guess == SABER_BEETLE:
        expect("picked first of two copies", instance(m.word(player + 0x7B4)), 28)
        copies = [m.word(player + 0x124 + 4 * i) for i in range(len(remaining))]
        expect("other copy retained", [instance(card) for card in copies if card & 0x3FFF == guess], [30])
    expect("player's remaining hand", hand(player), sorted(remaining))
    expect("Narumi's remaining hand", hand(rival), sorted([8097, 8098, 8239, 8398] + ([] if penalty else [6818])))
    expect("spent spell", m.word(rival + 0x55C) & 0x3FFF, DESIGNATOR)
    print(f"{root} Designator OK: six selectors, rule 1240, seed {SEED}, guess={guess:#x}, penalty={penalty}")
    return m


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("rom", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--hit", dest="guess", action="store_const", const=LOCUSTS, help="expect 0x152B")
    mode.add_argument("--copies", dest="guess", action="store_const", const=SABER_BEETLE, help="expect 0x19C9")
    mode.add_argument("--other-row", action="store_true", help="expect a relocated search but no override for Narumi")
    mode.add_argument("--keep-miss", action="store_true", help="expect DD_DESIGNATOR_KEEP_ON_MISS on a miss")
    mode.add_argument("--blocked", action="store_true", help="expect Jurrac Velo with the six-card minimum")
    parser.add_argument("--play-row", type=int, choices=(NARUMI.row, SALIDA.row),
                        help="expect the extra AI rule to accept only this deck row")
    args = parser.parse_args()
    if args.play_row and args.blocked:
        parser.error("test the AI rule with the original hand threshold")
    if args.play_row == SALIDA.row and (args.guess or args.keep_miss or args.other_row):
        parser.error("Narumi skips the spell when only Salida can play it")
    m = check_link(args.link, args.rom, args.guess or 0x1F77, args.keep_miss, args.blocked, args.other_row,
                   args.play_row)
    if args.play_row:
        check_play_row(m, args.play_row)


if __name__ == "__main__":
    main()
