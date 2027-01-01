"""Play Alien Infiltrator's movement prompt in a fixed Narumi duel."""

import argparse
import time
from pathlib import Path

from check_attack_target import ANSWER, GILA, NARUMI, advance, card, deal
from check_display_cells import expect
from check_field_value import slot
from check_replay_decks import Slot
from check_servant import OPTIONS
from check_zone_move import ALIEN

DECK = Slot.deck(([ALIEN] * 20 + [GILA] * 20, [], []))


def play_hand(link, distance):
    m = deal(link, True, NARUMI, player_deck=DECK)

    def field():
        return [card(m.word(slot(m, 0, zone))) for zone in range(5)]

    def respond(zone, index, action, tick, kind):
        expect("action available", m.call(OPTIONS, 0, zone, index) & (1 << action), 1 << action)
        m.call(ANSWER, 0, zone, index, action)
        events = advance(m, tick)
        expect("next prompt", (events[-1][0], *events[-1][1][:2]), (tick, 4, kind))
        return [event for _, event in events]

    expect("draw", m.advance(31), [(31, (4, 1, 0, 0xFFFFFFFF))])
    m.call(ANSWER, 0, 13, 0, 12)
    expect("main", m.advance(67)[-1], (67, (4, 2, 0, 0)))
    hand = [card(m.word(m.players + 0x124 + i * 4)) for i in range(6)]
    expect("fixed hand", hand, [(ALIEN, 48), (ALIEN, 54), (GILA, 24), (GILA, 40), (ALIEN, 52), (ALIEN, 66)])
    respond(11, 0, 4, 72, 7)
    respond(2, 0, 11, 93, 2)
    respond(11, 1, 2, 99, 7)
    respond(3, 0, 11, 123, 2)
    empty = (0, 0)
    expect("adjacent blocker", field(), [empty, empty, hand[0], hand[2], empty])
    opening = respond(2, 0, 3, 133, 9)
    expect("prompt", opening[-2:], [(54, 0, 325, 0), (4, 9, ALIEN, 0)])
    choices = [zone for zone in range(5) if m.call(OPTIONS, 0, zone, 0) & 0x800]
    expect("destination list", choices, [1] if distance == 1 else [0, 1, 4])
    target = 1 if distance == 1 else 4
    result = respond(target, 0, 11, 161, 2)
    expect("confirmation and move", [e for e in result if e[0] in (25, 26)],
           [(25, 0, target, 1), (26, 48, 0x4004, 0x4000 | target << 1)])
    expected = [empty, empty, empty, hand[2], empty]
    expected[target] = hand[0]
    expect("only Alien moved", field(), expected)
    expect("no second activation", m.call(OPTIONS, 0, target, 0) & 8, 0)
    print(f"{link} OK: Alien from 2 to {target}, choices {choices}, Gilasaurus stayed in 3")


TITLE = (0, 0, 180, 18)
ALIEN_TITLE = 0x63A07B81
EMPTY = 0x5BE855C4
ATK_800 = 0xE6095722
ATK_1400 = 0xC421D7A6
# Each tap follows a screen check in the English version.
STEPS = (
    ("main phase", (82, 173, 172, 184), 0x625382AC, (68, 178)),
    ("summon Alien", (32, 304, 82, 316), 0x1E6DC15F, (56, 138)),
    ("normal summon response", (22, 265, 215, 298), 0xC5B4539A, (158, 121)),
    ("Alien in zone 2", (122, 324, 140, 331), ATK_800, (103, 179)),
    ("special summon", (69, 304, 141, 316), 0x6C376463, (103, 138)),
    ("attack position", (25, 262, 229, 290), 0x538AFD36, (103, 121)),
    ("special summon response", (22, 265, 215, 298), 0x200F53AA, (158, 121)),
    ("Gilasaurus in zone 3", (155, 324, 173, 331), ATK_1400, (126, 122)),
    ("activate Alien", (104, 255, 148, 270), 0x6DB2A09A, (128, 90)),
    ("movement prompt", (22, 265, 214, 296), 0x5881C6A5, (126, 120)),
    ("try zone 4", TITLE, 0xFE851551, (193, 122)),
)


def field_stats(crc):
    return tuple(crc((x, 324, x + 18, 331)) for x in (89, 122, 155, 188))


def inspect_duel(distance):
    steps = list(STEPS)
    if distance == 1:
        steps.append(("zone 4 rejected", TITLE, 0xFE851551, (95, 122)))
    expected = (ATK_800, EMPTY, ATK_1400, EMPTY) if distance == 1 else (EMPTY, EMPTY, ATK_1400, ATK_800)

    def inspect(crc, tap):
        if not steps:
            if crc(TITLE) == ALIEN_TITLE and field_stats(crc) == expected:
                return True
            return None
        label, box, value, point = steps[0]
        if crc(box) != value:
            return
        if box == TITLE and field_stats(crc)[1:3] != (ATK_800, ATK_1400):
            return
        if label == "activate Alien" and crc(TITLE) != ALIEN_TITLE:
            return
        print(label, flush=True)
        time.sleep(2 if box == TITLE or label == "main phase" else 1)
        tap(*point)
        steps.pop(0)
        if label == "try zone 4" and distance == 1:
            time.sleep(2)

    return inspect


def play_screen(link, emulator, distance):
    from check_melonds_shop import duel_session, play, start

    with duel_session(emulator, link / "yugioh2011_eur.nds", start(link, DECK)) as root:
        play(root, 9, 0, attack=inspect_duel(distance))
    print(f"melonDS OK: Alien in zone {1 if distance == 1 else 4}, Gilasaurus in zone 3")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path, help="story duel with first turn 0 and seed 44967")
    parser.add_argument("--distance", type=int, choices=(1, 2), default=1)
    parser.add_argument("--emulator", type=Path, help="also play the fixed hand in melonDS")
    args = parser.parse_args()
    play_hand(args.link, args.distance)
    if args.emulator:
        play_screen(args.link, args.emulator, args.distance)
