"""Compare Salida Noula's first activation with her original deck and Rossi's.

Run tools/check_salida.py build/eur with an optional --rom for the row 23 edit.
Both deals use the linked story selection, deck loader, recorder and duel AI.
The test fixes the seed and first side and supplies no hand choice.
"""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import ROSSI, SALIDA, prepare_encounter, redirect
from check_display_cells import expect
from check_duel_ai import ANSWER, DRAW, Decision

SEED = 201
PLAYER = (4772, 5505, 8055, 7199, 8440)


def check_activation(root, rom, files, stem, hand, slot, tick, packed_size):
    _, recorder, decks = prepare_encounter(root, files, SALIDA, stem, first=1, seed=SEED)
    lengths = struct.unpack("<2H", recorder.cpu.mem_read(recorder.log + 0x238, 4))
    expect("packed player and opponent lengths", lengths, (67, packed_size))
    # The first action is three bytes after both variable-length deck records.
    cursor = 0x240 + sum(lengths) + 3
    duel = Decision(root, rom, recorder, extra=cursor - 0x2C8)
    expect("story controllers", (duel.word(duel.modes), duel.word(duel.modes + 4)), (0, 1))
    duel.play(decks, 0, first=1, seed=SEED, expired=False)
    events = duel.advance(64)
    expect("automatic draw", duel.trace, [(ANSWER, DRAW)])
    for side, cards in enumerate((PLAYER, hand)):
        player = duel.players + side * 0xB3C
        expect("hand size", duel.word(player + 12), len(cards))
        words = tuple(duel.word(player + 0x124 + 4 * i) for i in range(len(cards)))
        expect("cards after draw", tuple(word & 0x3FFF for word in words), cards)
    cid = hand[slot]
    events += duel.advance(tick)
    choice = (1, 11, slot, 3)
    expect("first hand decision", [row[1] for row in duel.trace if row[0] == ANSWER], [DRAW, choice])
    expect("evaluated spell", [row for row in duel.trace if row[0] == "evaluate"], [("evaluate", cid, 2)])
    end = duel.word(duel.game + 0x1C78)
    expect("recorded action length", end - duel.cursor, 25)
    expect("recorded spell and slot", duel.cpu.mem_read(end - 4, 4), struct.pack("<HH", 0x381, 0x17 + 64 * slot))
    events += duel.advance(tick + 14)
    expect("first activation", [(t, e[:3]) for t, e in events if e[0] == 34], [(tick + 14, (34, 16399, cid))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path, help="PAC build with only row 23 redirected to Rossi")
    args = parser.parse_args()
    rom = (args.link / "yugioh2011_eur.nds").read_bytes()
    files = pac.nitrofs_files(rom)
    edited = pac.nitrofs_files(args.rom.read_bytes()) if args.rom else None
    changed = redirect(files, ROSSI, edited, target=SALIDA)
    check_activation(args.link, rom, files, SALIDA.stem, (6782, 5328, 5323, 5503, 5323, 5799), 1, 85, 69)
    check_activation(args.link, rom, changed, ROSSI, (7425, 5355, 5355, 5537, 4965, 6642), 3, 76, 68)
    print(f"{args.link} OK: Salida Noula, seed 201, Reinforcement of the Army -> Terraforming, same player hand")


if __name__ == "__main__":
    main()
