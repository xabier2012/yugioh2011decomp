"""Check D.D. Designator from Narumi's edited deck to the banished card."""

import argparse
import struct
from pathlib import Path

from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import expect
from check_duel_ai import Decision
from check_last_turn import STRIDE, answer_prompt
from check_oath import SELECT
from check_oath_duel import PLAYER_HAND, SEED, spell_files
from check_salida import check_target_calls
from check_shift import EFFECT_TABLES

DESIGNATOR = 0x16D3
LOCUSTS = 0x152B
NAMES = {
    0x0227AB3C: 0x169D, 0x0227FCFC: 0x1368, 0x02280A4C: 0x1568,
    0x02281394: DESIGNATOR, 0x02281B14: 0x1803, 0x02287B8C: 0x15DE,
}


def check_link(root, path, hit):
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
    main = m.addr["gDuelAIMainRules"]
    expect("appended rule", m.word(main + 1240 * 8), DESIGNATOR | 15 << 14)
    expect("original last rule", m.word(main + 1239 * 8) & 0x3FFF, 0x228F)
    check_target_calls(root, rom, m.addr, hit, 0, False)

    def hand(base):
        return sorted(m.word(base + 0x124 + 4 * i) & 0x3FFF for i in range(m.word(base + 12)))

    player, rival = m.players, m.players + STRIDE
    expect("opening hand", hand(player), sorted(PLAYER_HAND))
    expect("Narumi's hand", hand(rival), sorted((8097, 8098, DESIGNATOR, 8239, 8398, 6818)))
    events = m.advance(114)
    expect("additional rule used", ("callback", DESIGNATOR, 1240) in m.trace, True)
    expect("placement", (108, (34, 16399, DESIGNATOR, 7)) in events, True)
    expect("declaration", m.word(player + 0x3134), LOCUSTS if hit else 0x1F77)
    expect("same random stream at response", m.word(player + 0x30A8), 0x47CFE74B)
    expect("first response", events[-1], (114, (54, 1, 1, 1)))
    answer_prompt(m, False)
    expect("second response", m.advance(117)[-1], (117, (54, 3, 1, 0)))
    answer_prompt(m, False)
    events = m.advance(155)
    expect("reveal player's hand", (129, (20, 0, 1, 0)) in events, True)
    expect("one banished card", (m.word(player + 28), m.word(rival + 28)), (int(hit), int(not hit)))
    expect("banished CID", m.word((player if hit else rival) + 0x7B4) & 0x3FFF, LOCUSTS if hit else 6818)
    expect("player's remaining hand", hand(player), sorted(PLAYER_HAND[1:] if hit else PLAYER_HAND))
    expect("Narumi's remaining hand", hand(rival), sorted([8097, 8098, 8239, 8398] + ([6818] if hit else [])))
    expect("spent spell", m.word(rival + 0x55C) & 0x3FFF, DESIGNATOR)
    print(f"{root} Designator OK: six selectors, rule 1240, seed {SEED}, hit={hit}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--hit", action="store_true", help="expect AI_DESIGNATOR_GUESS set to 0x152B")
    args = parser.parse_args()
    check_link(args.link, args.rom, args.hit)


if __name__ == "__main__":
    main()
