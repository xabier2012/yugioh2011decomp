"""Run effect option rules and hand type declarations with the linked duel RNG."""

import argparse
import struct
from pathlib import Path

from check_display_cells import RETURN, expect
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
PRELIMINARY = "DuelAI_ChoosePreliminaryOption"
PYRAMID = 0x153D
DECLARATION = "DuelAI_ChooseDeclaration"
ORDEAL = "func_ov005_0238f0fd_unk"
OMINOUS = "DuelAI_CallOminousType"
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


def check_marks(m, side, enabled, blind, fixed, ordeal, bounds, requests):
    """Only Ominous may use the selected card's instance mark."""
    player = m.players + side * STRIDE
    node = m.addr["data_ov003_0229d33c"] + 10
    seed = m.players + 0x30A8
    selected = m.addr["gDuelEffectDispatch"] + 0x74
    m.store(player + 12, 3)
    m.cpu.mem_write(player + 0x11A, struct.pack("<H", 1))
    instance = 510 + side
    cases = (
        (0xFE0, instance, 2, False),
        (0x1DB9, instance, 2, False),
        (0xFE0, instance, 0, False),  # Same CID, different instance.
        (0xFE0, instance ^ 1, 2, False),
        (0xFE0, instance & 0xFF, 2, False),
        (0x12A1, instance, 2, False),
        (0x12A1, instance, 2, True),  # A whole-hand flag is not an individual mark.
        (0xFE0, instance, 3, True),
        (0xFE0, instance, 0xFFFFFFFF, True),
    )

    def deal_pair(cid):
        hand = (cid, OATH, cid)
        for i, card in enumerate(hand):
            m.store(player + 0x124 + 4 * i, card | (side << 14) | ((253 + i) << 23))
        return hand

    for cid, category in TYPES.items():
        hand = deal_pair(cid)
        for key, marked, index, opened in cases:
            m.store(player + 0x120, int(opened) << 1)
            m.cpu.mem_write(node, struct.pack("<5H", key, 0, marked, 0, 0))
            m.store(selected, index)
            exact = key in (0xFE0, 0x1DB9) and marked == instance and index == 2
            expect("visible slot", m.call("Duel_IsHandCardRevealed", side, index), int(opened or exact))
            expect("no continuous reveal", m.call("Duel_ShouldRevealHand", side), 0)
            paths = [(DECLARATION, (WINDOW, 7))]
            if index < len(hand):
                paths.append((ORDEAL, (1 - side, 0x153F, index)))
            for name, args in paths:
                use_mark = enabled and name == DECLARATION and exact
                override = ordeal if name == ORDEAL and ordeal is not None else fixed
                if use_mark or override is not None:
                    answer, final, draws = category if use_mark else override, 1, []
                else:
                    answer, final, draws, _ = forecast(hand, 1, blind)
                requests.clear()
                bounds.clear()
                m.store(seed, 1)
                result = m.call(name, *args)
                label = f"{name}, side {side}, CID {cid}, mark {key}/{marked}, slot {index}, open {opened}"
                expect(label, (result, m.word(seed), bounds), (answer, final, draws))
                expect(label + " predictor", requests, [] if use_mark else [(side, index)])
    # A single option bypasses the callback. Excluding a marked Trap must
    # retain the original predictor even when there are two choices.
    hand = deal_pair(EYE)
    m.cpu.mem_write(node, struct.pack("<5H", 0xFE0, 0, instance, 0, 0))
    m.store(player + 0x120, 0)
    m.store(selected, 2)
    for mask, answer in ((1, 0), (2, 1), (4, 2)):
        requests.clear()
        m.store(seed, 1)
        expect("only available type", m.call(DECLARATION, WINDOW, mask), answer)
        expect("no prediction", (requests, m.word(seed)), ([], 1))
    requests.clear()
    m.store(seed, 1)
    result = m.call(DECLARATION, WINDOW, 3)
    answer, final = forecast(hand, 1, blind)[:2] if fixed is None else (fixed, 1)
    expect("excluded type", (result, m.word(seed), requests), (answer, final, [(side, 2)]))
    m.cpu.mem_write(node, bytes(10))
    m.cpu.mem_write(player + 0x11A, bytes(2))
    m.store(player + 0x120, 0)


def check_preliminary(m, second):
    """Cover both entries, saved decisions and the defender check for Pyramid Energy."""
    for caller, offset in (("func_ov003_0226ad8c", 0x106), ("DuelAI_SelectEffectOption", 6)):
        site = m.addr[caller] + offset
        pair = m.word(site)
        expect(f"preliminary BL at {site:#x}", pair & 0xF800F800, 0xF800F000)
        expect(caller, destination("thumb_call", site, pair), m.addr[PRELIMINARY])

    def choose(mask, answer, entry=PRELIMINARY):
        before = m.cpu.mem_read(WINDOW, 0x24)
        expect(f"{entry} mask {mask:#x}", m.call(entry, WINDOW, mask), answer)
        expect("effect source", m.cpu.mem_read(WINDOW, 0x24), before)

    battle = m.addr["gDuelAIBattleContext"]
    saved = m.addr["data_ov003_022c44ec"]
    enabled = m.addr["data_ov003_022c452c"]
    current = m.addr["data_ov003_022c432c"] + 0x58
    request = RETURN - 0x900
    field = slot(m, 1, 2)
    addresses = (battle, battle + 8, saved + 0x2C, saved + 0x38, enabled, current, field, field + 4)
    original = {address: m.word(address) for address in addresses}
    m.store(current, request)
    m.store(request + 0x14, 0)
    m.store(battle, 1 << 8)
    m.store(battle + 8, 2 << 16)
    m.store(field, SKULL)
    m.store(field + 4, 0)
    source(m, PYRAMID, 1)
    for mask, answer in ((0, 0xFFFFFFFF), (1, 0), (2, 1), (4, 2), (8, 3), (0x1000, 0xFFFFFFFF)):
        choose(mask, answer)

    for value in (0, 1):
        m.store(field + 4, value << 16)
        answer = 1 if second else value
        choose(3, answer)
        choose(3, answer, "DuelAI_SelectEffectOption")
        m.store(request + 0xC, 0x7654A53C)
        choose(3, answer, "DuelAI_RecordEffectOption")
        expect("Pyramid option", m.word(request + 0xC), 0x7654003C | (answer << 8))
        # The original multi-bit rule ignores which options are available.
        for mask in (5, 6, 7, 0x1003):
            choose(mask, value)
        source(m, PYRAMID, 1, 1)
        choose(3, int(second))
        choose(7, 0)
        source(m, PYRAMID, 1)

    # The defender would pick 1. A saved option 0 wins only when allowed.
    m.store(saved + 0x2C, PYRAMID)
    m.store(saved + 0x38, 0)
    m.store(enabled, 1 << 16)
    choose(3, 0)
    choose(6, 1)
    m.store(request + 0x14, 1 << 16)
    choose(3, 1)
    m.store(request + 0x14, 0)
    m.store(enabled, 0)
    choose(3, 1)
    for address, value in original.items():
        m.store(address, value)

    # Opposite orders, fixed choices and a comparison of the two source values.
    for cid, answer in ((0x10F8, 0), (0x1776, 3), (0x1DB0, 0), (0x15A5, 1)):
        source(m, cid, 1)
        choose(15, answer)
    source(m, 0x175A, 1)
    for first, last in ((300, 400), (400, 400), (500, 400)):
        m.store(WINDOW + 0x14, first | (last << 16))
        choose(3, int(first < last))


def check_declarations(m, preferred):
    """Exercise the fallback, a registered callback and a full candidate stack."""
    for caller, offset in (("func_ov003_0226ad8c", 0x246), ("DuelAI_SelectEffectOption", 0x12)):
        site = m.addr[caller] + offset
        pair = m.word(site)
        expect(f"declaration BL at {site:#x}", pair & 0xF800F800, 0xF800F000)
        expect(caller, destination("thumb_call", site, pair), m.addr[DECLARATION])

    def fallback(mask):
        if mask & 0x1000:
            return 0xFFFFFFFF
        options = [i for i in range(4) if mask & (1 << i)]
        return preferred if preferred in options else min(options, default=0)

    counter = m.addr["gDuelResponse"] + 0x14
    stack = m.addr["data_ov003_0229e6ac"] + 0x20
    saved = m.word(counter), m.word(m.players), m.word(m.players + STRIDE)
    m.store(counter, 27)
    m.store(m.players, 8000)
    m.store(m.players + STRIDE, 8000)

    def depth():
        return (m.word(stack) >> 20) & 63

    def choose(mask, expected, entry=DECLARATION):
        before = m.cpu.mem_read(WINDOW, 0x24), depth(), m.word(counter)
        expect(f"{entry} mask {mask:#x}", m.call(entry, WINDOW, mask), expected)
        expect("restored candidate and counter", (m.cpu.mem_read(WINDOW, 0x24), depth(), m.word(counter)), before)

    # Pyramid Energy has no declaration row. Exercise the low bits and the decline bit.
    source(m, PYRAMID, 1)
    for mask in (*range(16), 16, 0x1000, 0x1003, 0x1007):
        choose(mask, fallback(mask))

    # Koitsu tries the Union handler on an empty field, then needs the fallback.
    source(m, 0x1620, 1)
    union_calls = []
    handler = m.addr["func_ov005_0238a699_unk"]
    hook = m.cpu.hook_add(UC_HOOK_CODE, lambda *args: union_calls.append(True), begin=handler, end=handler)
    choose(7, fallback(7))
    m.cpu.hook_del(hook)
    expect("Union handler", len(union_calls), 1)
    choose(3, fallback(3), "DuelAI_SelectEffectOption")

    # Only the high byte of the request halfword changes on success.
    current = m.addr["data_ov003_022c432c"] + 0x58
    previous = m.word(current)
    request = RETURN - 0x900
    m.store(current, request)
    m.store(request + 0xC, 0x7654A53C)
    choose(3, fallback(3), "DuelAI_RecordEffectOption")
    expect("stored option", m.word(request + 0xC), 0x7654003C | (fallback(3) << 8))
    m.store(request + 0xC, 0x7654A53C)
    choose(0x1003, 0xFFFFFFFF, "DuelAI_RecordEffectOption")
    expect("declined option", m.word(request + 0xC), 0x7654A53C)
    m.store(current, 0)
    choose(3, fallback(3), "DuelAI_RecordEffectOption")
    expect("missing request", m.word(request + 0xC), 0x7654A53C)
    m.store(current, previous)

    # Poison of the Old Man has its own rule. It can return a choice even with bit 12 set.
    source(m, 0x15E7, 1)
    expect("empty stack", depth(), 0)
    m.call("DuelAI_PushCandidates", WINDOW, 15)
    expect("one free candidate", depth(), 15)
    for lp, answer in ((8000, 0), (500, 1)):
        m.store(m.players, lp)
        choose(3, answer)
        choose(0x1003, answer)
    m.call("DuelAI_PushCandidates", WINDOW, 1)
    expect("full stack", depth(), 16)
    choose(3, fallback(3))
    choose(0x1003, 0xFFFFFFFF)
    expect("unwind candidates", m.call("DuelAI_PopCandidates", 0, 16), 1)
    expect("stack after unwind", depth(), 0)
    for address, value in zip((counter, m.players, m.players + STRIDE), saved):
        m.store(address, value)


def check(root, cards, blind, fixed, marks, preferred, second, ordeal=None):
    m = open_ai(root, cards)
    check_preliminary(m, second)
    check_declarations(m, preferred)
    row = m.addr["data_ov005_02399f6c"] + 5 * 8
    expect("Ominous row", (m.word(row), m.word(row + 4)), (0x1519, m.addr[OMINOUS] | 1))
    ominous_guess = "DuelAI_GuessOminousType" if ordeal is not None else GUESS
    predictors = {m.addr[GUESS], m.addr[ominous_guess]}
    if not marks:
        expect("Ominous tail call", m.word(m.addr[OMINOUS] + 0x10), m.addr[ominous_guess] | 1)
        expect("Ominous dispatch", m.word(m.addr[OMINOUS] + 0x14), m.addr["gDuelEffectDispatch"])
    site = m.addr[ORDEAL] + 0x42C
    expect("Ordeal call", destination("thumb_call", site, m.word(site)), m.addr[GUESS])
    seed_address = m.players + 0x30A8
    bounds, requests, reads = [], [], []

    def observe(cpu, pc, size, data):
        if pc in predictors:
            # The Ominous dispatcher may inspect the hand before asking for a type.
            reads.clear()
            requests.append((cpu.reg_read(UC_ARM_REG_R0), cpu.reg_read(UC_ARM_REG_R1)))
        else:
            bounds.append(cpu.reg_read(UC_ARM_REG_R0))

    def observe_card(cpu, access, addr, size, value, data):
        reads.append((addr - hand_start) // 4)

    for address in predictors | {m.addr["Duel_RandomBelow"]}:
        m.cpu.hook_add(UC_HOOK_CODE, observe, begin=address, end=address)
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
                            # The direct empty-hand probe uses Ordeal's entry as well.
                            answer = expected
                            if not visible and name in (ORDEAL, GUESS) and ordeal is not None:
                                answer = ordeal, initial, [], []
                            expect(label, (result, m.word(seed_address), bounds, reads), answer)
        m.cpu.hook_del(watch)
        m.cpu.mem_write(eye, bytes(20))
        check_marks(m, side, marks, blind, fixed, ordeal, bounds, requests)
    print(f"{root} OK: fallback {preferred}, Pyramid second {second}, blind {blind}, fixed {fixed}, "
          f"marks {marks}, Ordeal {ordeal}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fixed", type=int, choices=range(3), help="expect a fixed hidden declaration")
    mode.add_argument("--blind", action="store_true", help="expect no card reads in hidden hands")
    parser.add_argument("--pyramid-second", action="store_true", help="prefer option 1 for Pyramid Energy with mask 3")
    parser.add_argument("--fallback", type=int, choices=range(4), default=0, help="preferred fallback option")
    parser.add_argument("--ordeal", type=int, choices=range(3), help="override only Ordeal's hidden declaration")
    parser.add_argument("--ominous-marks", action="store_true", help="expect Ominous to use individual reveal marks")
    parser.add_argument("--save", type=Path, help="create a private shop save with Skull Servant and Ordeal of a Traveler")
    args = parser.parse_args()
    if args.save and len(args.links) != 1:
        parser.error("--save needs a single link")
    for root in args.links:
        _, cards, _ = read_opening(root / "yugioh2011_eur.nds")
        check(root, cards, args.blind, args.fixed, args.ominous_marks, args.fallback, args.pyramid_second, args.ordeal)
    if args.save:
        from check_melonds_shop import start
        from check_replay_decks import Slot

        data = start(args.links[0], Slot.deck(([SKULL] * 32 + [0x153F] * 8, [], [])))
        with args.save.open("xb") as save:
            save.write(data)


if __name__ == "__main__":
    main()
