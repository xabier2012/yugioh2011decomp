"""Follow the edited starter from New Game through Narumi's shop duel.

Run tools/check_starter_duel.py C:/tools/melonDS.exe build/eur build/eur/pac
with first_turn=opponent, shuffle_seed=48 and the first Garnet edit.
"""

import argparse
import struct
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path

import pac
import rpg_ws
from check_deck_redirect import (
    DECK_START,
    NARUMI,
    StoryDuel,
    StoryOpening,
    record_setup,
)
from check_display_cells import expect
from check_melonds_new_game import check as new_game
from check_melonds_shop import check as shop_duel
from check_rpg_paths import Replay
from check_starter_profile import (
    FIRST_DECK,
    NAMED_SIZE,
    ROM,
    check_deck_edit,
    check_saved_cards,
)
from check_story_save import LOCK, PROFILE_SIZE, PROFILES, StorySave

SCRIPT = "Data_arc_pac/RPG_SCRIPT_J.pac"
ORIGINAL = (8825, 5544, 4836, 4835, 9107)
EDITED = (8893, *ORIGINAL[1:])
RIVAL = (6823, 8099, 4909, 8098, 8397)


def fixed_files(link):
    """Predict the fixed opening without using the CSV builder."""
    base = pac.nitrofs_files((link / ROM).read_bytes())
    members = dict(pac.parse_pac(base[SCRIPT]))
    script = rpg_ws.parse(members["duel01.lzws"])
    data = bytearray(script.data)
    offset = NARUMI.record - 8
    expect("original shop options", struct.unpack_from("<3H", data, offset + 0x12), (7, 0, 0))
    struct.pack_into("<3H", data, offset + 0x12, 1, 0, 48)
    members["duel01.lzws"] = replace(script, data=bytes(data)).pack()
    base[SCRIPT] = pac.pack_pac(list(members.items()))
    return base


def inputs(link, edited):
    files = pac.nitrofs_files((edited / ROM).read_bytes())
    return files, check_deck_edit(link, fixed_files(link), files, 0, 0x22BD)


def load_profile(machine, data, *, shop=False):
    """Select the game's own SYS_ copy and optionally stage a shop visit."""
    with ExitStack() as hooks:
        cart = StorySave(machine, hooks)
        cart.backup[:] = data
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        expect("load", cart.call("Save_Load"), 1)
        expect("valid profile", cart.word(cart.addr["gSaveLoadState"]), 1)
        saved = data[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
        expect("original profile", cart.cpu.mem_read(cart.profile, PROFILE_SIZE) == saved, True)
        if shop:
            cart.cpu.mem_write(cart.story + 4, b"data/car01.ws\0")
            for key in (0x27E0, 0x2797):
                cart.call("Save_SetVariable", key, 1)
            expect("commit", cart.call("Save_CommitStory"), 0)
            expect("identical new profile copy", cart.backup[PROFILES[0]:PROFILES[0] + PROFILE_SIZE] == saved, True)
        else:
            expect("shop script", bytes(cart.cpu.mem_read(cart.story + 4, 14)), b"data/car01.ws\0")
            for key, value in ((0x27E0, 1), (0x2797, 1), (3, 0), (0x2728, 0)):
                expect("shop variable", cart.call("Save_GetVariable", key), value)
        return bytes(cart.backup)


def select_saved(link, files, data, encounter, expected):
    story = StoryDuel(link, files, extra_archives=("deck",))
    load_profile(story, data)
    start = story.addr["gSaveProfile"] + FIRST_DECK
    saved = bytes(story.cpu.mem_read(start, 2 * NAMED_SIZE))
    decks = story.select_loaded(encounter, encounter.stem, expected)
    expect("both saved decks intact", story.cpu.mem_read(start, len(saved)) == saved, True)
    expect("active profile mode", story.word(story.addr["gSaveProfileMode"]), 0)
    return story, decks


def opening(link, files, data, expected):
    story, decks = select_saved(link, files, data, NARUMI._replace(turn_option=1), expected)
    config = story.config
    expect("Narumi shuffle seed", struct.unpack_from("<I", config, 0x460)[0], 48)
    recorder, ordered = record_setup(link, story.archives.members["bin2"], config, decks, 1, 48, from_script=True)
    duel = StoryOpening(link, recorder.cards, recorder)
    duel.play(ordered, 0, first=1, seed=48, expired=False)
    hands = []
    for side in (0, 1):
        packed = duel.cpu.mem_read(duel.players + side * 0xB3C + 0x124, 20)
        hands.append(tuple(value & 0x3FFF for value, in struct.iter_unpack("<I", packed)))
    return config, hands


def compare_setup(before, after):
    # The two New Game profiles have independent player identities.
    expected = bytearray(before)
    expected[0x2E4:0x2F0] = after[0x2E4:0x2F0]
    struct.pack_into("<H", expected, DECK_START + 12, 0x22BD)
    expect("only player identity and first main card differ", after == expected, True)


def run(emulator, link, edited):
    files, profiles = inputs(link, edited)
    control = None
    for folder, (decks, collection), hand in zip((link, edited), profiles, (ORIGINAL, EDITED), strict=True):
        fresh = new_game(emulator, folder, 1500)
        check_saved_cards(fresh, decks, collection)
        data = load_profile(Replay(link), fresh, shop=True)
        config, hands = opening(link, files, data, decks[0])
        expect("opening hands", hands, [hand, RIVAL])
        if control is None:
            control = config
        else:
            compare_setup(control, config)
        print(f"ARM OK: player {hand}, Narumi {RIVAL}", flush=True)
        # Both sessions boot the same edited ROM. Only New Game changes the deck.
        shop_duel(emulator, link, edited / ROM, data, 9, 1330, starter_card=hand[0])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("edited", type=Path)
    args = parser.parse_args()
    run(args.emulator, args.reference, args.edited)
