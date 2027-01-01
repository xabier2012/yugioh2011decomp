"""Run both hand type declarations with original card data and the linked duel RNG."""

import argparse
import struct
from pathlib import Path

from check_display_cells import expect
from check_draw_counts import source
from check_duel_opening import read_opening
from check_field_value import slot
from check_last_turn import STRIDE
from check_replay_turns import WINDOW
from check_shift import destination
from check_speed_spells import open_ai
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1

GUESS = "DuelAI_GuessHandCardType"
DECLARATION = "func_ov005_02390531_unk"
ORDEAL = "func_ov005_0238f0fd_unk"
OMINOUS = "func_ov005_02388381_unk"
SKULL, OATH, EYE = 0x0FBE, 0x169D, 0x137B
TYPES = {SKULL: 0, OATH: 1, EYE: 2}


def forecast(hand, seed, blind):
    """Sample a list of categories with the same draw bounds as the game."""
    bounds = []

    def draw(bound):
        nonlocal seed
        bounds.append(bound)
        seed = (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
        return (((seed >> 16) & 0x7FFF) * bound) >> 15

    known = 0 if blind else (len(hand) + 1) // 2
    categories = [TYPES[cid] for cid in hand[:known]]
    for _ in hand[known:]:
        categories.append(0 if draw(2) else 1 if draw(2) else 2)
    index = draw(len(hand))
    return sorted(categories)[index] if hand else 2, seed, bounds, list(range(known))


def check(root, cards, blind, fixed):
    m = open_ai(root, cards)
    row = m.word(m.addr[DECLARATION] + 0xD0) + 5 * 8
    expect("Ominous row", (m.word(row), m.word(row + 4)), (0x1519, m.addr[OMINOUS] | 1))
    expect("Ominous tail call", m.word(m.addr[OMINOUS] + 0x10), m.addr[GUESS] | 1)
    site = m.addr[ORDEAL] + 0x42C
    expect("Ordeal call", destination("thumb_call", site, m.word(site)), m.addr[GUESS])
    seed_address = m.players + 0x30A8
    bounds, requests, reads = [], [], []

    def observe(cpu, pc, size, data):
        if pc == m.addr[GUESS]:
            # The Ominous dispatcher may inspect the hand before asking for a type.
            reads.clear()
            requests.append((cpu.reg_read(UC_ARM_REG_R0), cpu.reg_read(UC_ARM_REG_R1)))
        else:
            bounds.append(cpu.reg_read(UC_ARM_REG_R0))

    def observe_card(cpu, access, addr, size, value, data):
        reads.append((addr - hand_start) // 4)

    for name in (GUESS, "Duel_RandomBelow"):
        m.cpu.hook_add(UC_HOOK_CODE, observe, begin=m.addr[name], end=m.addr[name])
    for side in (0, 1):
        player = m.players + side * STRIDE
        hand_start = player + 0x124
        watch = m.cpu.hook_add(UC_HOOK_MEM_READ, observe_card, begin=hand_start, end=hand_start + 19)
        source(m, 0x1519, 1 - side)
        eye = slot(m, 1 - side, 5)
        for hand in ((SKULL, OATH, EYE), (EYE, EYE, EYE), (SKULL,) * 5, (OATH, SKULL), (EYE,), ()):
            m.store(player + 12, len(hand))
            for i, cid in enumerate(hand):
                m.store(hand_start + 4 * i, cid | (side << 14) | ((49 + i) << 23))
            for visible in (False, True):
                if visible and not hand:
                    continue
                m.cpu.mem_write(eye, struct.pack("<5I", EYE, 1, 1, 0, 0) if visible else bytes(20))
                expect("continuous reveal", m.call("Duel_ShouldRevealHand", side), int(visible))
                for index in range(len(hand) or 1):
                    m.store(m.addr["gDuelEffectDispatch"] + 0x74, index)
                    paths = [(DECLARATION, (WINDOW, 7)), (ORDEAL, (1 - side, 0x153F, index))]
                    if not hand:
                        paths = [(GUESS, (side, 0))]
                    for initial in ((6,) if visible else (0, 1, 6, 15040)):
                        if visible:
                            expected = TYPES[hand[index]], initial, [], [index]
                        elif fixed is not None:
                            expected = fixed, initial, [], []
                        else:
                            expected = forecast(hand, initial, blind)
                        for name, args in paths:
                            bounds.clear()
                            requests.clear()
                            reads.clear()
                            m.store(seed_address, initial)
                            result = m.call(name, *args)
                            label = f"{name}, side {side}, {hand}, visible {visible}, index {index}, seed {initial}"
                            expect(label + " request", requests, [(side, index)])
                            expect(label, (result, m.word(seed_address), bounds, reads), expected)
        m.cpu.hook_del(watch)
        m.cpu.mem_write(eye, bytes(20))
    print(f"{root} OK: both declarations, revealed and hidden hands, blind guesses {blind}, fixed {fixed}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fixed", type=int, choices=range(3), help="expect a fixed hidden declaration")
    mode.add_argument("--blind", action="store_true", help="expect no card reads in hidden hands")
    parser.add_argument("--save", type=Path, help="create a private shop save with Skull Servant and Ordeal of a Traveler")
    args = parser.parse_args()
    if args.save and len(args.links) != 1:
        parser.error("--save needs a single link")
    for root in args.links:
        _, cards, _ = read_opening(root / "yugioh2011_eur.nds")
        check(root, cards, args.blind, args.fixed)
    if args.save:
        from check_melonds_shop import start
        from check_replay_decks import Slot

        data = start(args.links[0], Slot.deck(([SKULL] * 32 + [0x153F] * 8, [], [])))
        with args.save.open("xb") as save:
            save.write(data)


if __name__ == "__main__":
    main()
