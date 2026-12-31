"""Check the optional one-duel loan of Narumi's deck in the shop.

Run tools/check_shop_mirror.py C:/tools/melonDS.exe build/eur build/eur/mod build/eur/pac
with STORY_MIRROR_NARUMI enabled and Narumi set to opponent,48 in shop_duels.csv.
"""

import argparse
from pathlib import Path

import pac
from check_deck_index import expected_deck
from check_deck_redirect import DECK, DECK_SIZE, DECK_START, NARUMI, SALIDA
from check_display_cells import expect
from check_melonds_new_game import check as new_game
from check_melonds_shop import check as shop_duel
from check_rpg_paths import Replay
from check_starter_duel import (
    ORIGINAL,
    RIVAL,
    fixed_files,
    load_profile,
    opening,
    select_saved,
)
from check_starter_profile import NAMES, ROM

MIRROR = (8398, 6823, 6817, 5127, 9139)


def compare_loan(before, after):
    """Allow only the four fields copied from the second slot."""
    expected = bytearray(before)
    for start, size in ((0x1E4, 1), (0x1E8, 58), (0x2D4, 2), (DECK_START, DECK_SIZE)):
        expected[start:start + size] = before[start + size:start + 2 * size]
    expect("distinct player and opponent decks", expected != before, True)
    expect("only the player's deck and label changed", after == expected, True)


def compare(reference, mod, files, data):
    archive = dict(pac.parse_pac(files[DECK]))
    starter = bytes(expected_deck(archive[NAMES[0]]))
    rival = bytes(expected_deck(archive[NARUMI.stem.lower() + ".ydc"]))
    control = None
    for link, deck, hand in ((reference, starter, ORIGINAL), (mod, rival, MIRROR)):
        setup, hands = opening(link, files, data, deck)
        expect("opening hands", hands, [hand, RIVAL])
        neighbor, _ = select_saved(link, files, data, SALIDA, starter)
        if control is None:
            control = setup, neighbor.config
        else:
            compare_loan(control[0], setup)
            expect("Salida setup unchanged", neighbor.config == control[1], True)
        print(f"{link} ARM OK: player {hand}, Narumi {RIVAL}, both saved decks intact", flush=True)


def run(emulator, reference, mod, edited):
    files = pac.nitrofs_files((edited / ROM).read_bytes())
    expect("only Narumi's turn and seed changed in NitroFS", files == fixed_files(reference), True)
    fresh = new_game(emulator, reference, 1500)
    data = load_profile(Replay(reference), fresh, shop=True)
    compare(reference, mod, files, data)
    shop_duel(emulator, mod, edited / ROM, data, 9, 1330, starter_card=MIRROR[0])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("mod", type=Path)
    parser.add_argument("edited", type=Path)
    args = parser.parse_args()
    run(args.emulator, args.reference, args.mod, args.edited)
