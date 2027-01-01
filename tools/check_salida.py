"""Compare Salida Noula's first activation with her original deck and Rossi's.

Run tools/check_salida.py build/eur with an optional --rom for the row 23 edit.
Both deals use the linked story selection, deck loader, recorder and duel AI.
The test fixes the seed and first side and supplies no hand choice.
"""

import argparse
import re
import struct
from pathlib import Path

import pac
from check_deck_redirect import ROSSI, SALIDA, prepare_encounter, redirect
from check_display_cells import ARGS, RETURN, expect
from check_dreadmaster import check_dreadmaster
from check_duel_ai import ANSWER, DRAW, Decision
from check_fusion_choice import (
    DRAGON,
    JOKER,
    check_growth,
    check_scores,
    fusion_files,
    observe_choice,
)
from check_fusion_reply import TRUNADE, check_reply, reply_files
from check_future_fusion import PROMPT, check_ai_placement, check_summon
from check_last_turn import answer_prompt, instance
from check_shift import AI_TEXT_END, destination, overlays, word
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

SEED = 201
PLAYER = (4772, 5505, 8055, 7199, 8440)


def check_materials(duel, first):
    """Compare every linked lookup with a linear scan of the two recipe tables."""
    recipes = {}
    reverse = {}
    for name, count, width in (("gDuelFusionShort", 161, 4), ("gDuelFusionLong", 5, 6)):
        data = duel.cpu.mem_read(duel.addr[name], count * width * 2)
        previous = 0
        for cid, *materials in struct.iter_unpack(f"<{width}h", data):
            expect("sorted unique fusion CID", cid > previous and cid not in recipes, True)
            previous = cid
            if materials[-1] == 0:
                materials.pop()
            expect(f"positive materials for {cid}", min(materials) > 0, True)
            recipes[cid] = materials
            for key in set(materials):
                reverse.setdefault(key, []).append(cid)

    expect("Arcana Knight Joker", recipes[6454], [first, 5559, 5558])
    for cid, materials in recipes.items():
        expect(f"material count for {cid}", duel.call("Duel_GetFusionMaterialCount", cid), len(materials))
        for index, key in enumerate(materials):
            expect(f"material {index} for {cid}", duel.call("Duel_GetFusionMaterial", cid, index), key)
    expect("missing fusion", duel.call("Duel_GetFusionMaterialCount", 0), 0)
    expect("missing material", duel.call("Duel_GetFusionMaterial", 0, 0), 0)
    out = RETURN - 0x400
    for key in reverse.keys() | {0, 5503, 5581, 0x7FFF}:
        expected = reverse.get(key, [])
        duel.store(out + 4 * len(expected), 0xFFFFFFFF)
        expect(f"fusion count for {key}", duel.call("Duel_ListFusionsForMaterial", key, out), len(expected))
        expect(f"fusion list for {key}", [duel.word(out + i * 4) for i in range(len(expected))], expected)
        expect("end of list", duel.word(out + 4 * len(expected)), 0xFFFFFFFF)

    active = duel.addr["data_ov003_0229abfc"] + 0x68
    saved = duel.word(active)
    for cid in (6734, 7403, 8413, 6454, 0):
        duel.store(active, cid)
        expect(f"variable recipe {cid}", duel.call("Duel_IsVariableMaterialFusion"), int(cid in (6734, 7403, 8413)))
    duel.store(active, saved)


def check_resolution(duel, tick, first, *, mixed=False, dragon=False):
    """Decline the response. Leave both target selection and material choice to the AI."""
    player = duel.players + 0xB3C
    deck = player + 0x304
    counts = player + 12
    before = list(struct.unpack("<34I", duel.cpu.mem_read(deck, 136)))
    hand = bytes(duel.cpu.mem_read(player + 0x124, 20))
    expect("hand, deck, graveyard and extra", struct.unpack("<4I", duel.cpu.mem_read(counts, 16)), (5, 34, 0, 3))
    expect("response prompt", duel.advance(tick + 9)[-1], (tick + 9, (4, 5, 0, 0)))
    duel.call("func_ov003_0224c4cc", 5)
    expect("response", duel.advance(tick + 11), [(tick + 11, (54, 3, 1, 4))])
    answer_prompt(duel, False, window=PROMPT)
    duel.advance(tick + 25)
    state = duel.addr["data_ov003_0229abfc"]
    recipe = (5581, 5582) if dragon else (first, 5559, 5558)
    count = len(recipe)
    target = (DRAGON, 83, 2) if dragon else (JOKER, 85 if mixed else 83, 3)
    expect("fusion CID, instance and count", struct.unpack("<3I", duel.cpu.mem_read(state + 0x68, 12)), target)
    materials = duel.addr["data_ov003_0229ac80"]
    expect("selected materials", struct.unpack(f"<{count}I", duel.cpu.mem_read(materials, 4 * count)), recipe)

    events = duel.advance(tick + (48 if dragon else 56))
    if dragon:
        slots, expected = (31, 0), (5581, 5582)
    elif first == 5503:
        slots, expected = (6, 19, 21), (5559, 5558, 5503)
    else:
        slots, expected = (6, 0, 19), (5559, 5581, 5558)
    sent = tuple(before[index] for index in slots)
    expect("cards sent", tuple(word & 0x3FFF for word in sent), expected)
    first_move = 40 if dragon else 44
    expect("material moves", [(t - tick, e[1]) for t, e in events if e[0] == 26],
           [(first_move + 4 * i, instance(word)) for i, word in enumerate(sent)])
    expect("graveyard", struct.unpack(f"<{count}I", duel.cpu.mem_read(player + 0x55C, 4 * count)), sent)
    expect("final counts", struct.unpack("<4I", duel.cpu.mem_read(counts, 16)), (5, 34 - count, count, 3))
    expect("unchanged hand", duel.cpu.mem_read(player + 0x124, 20), hand)
    left = 34 - count
    expect("remaining deck", sorted(struct.unpack(f"<{left}I", duel.cpu.mem_read(deck, 4 * left))),
           sorted(word for i, word in enumerate(before) if i not in slots))


def check_turtle(duel):
    """Check all three entry points separately from the live choice."""
    seen = []
    side = RETURN - 0x100
    duel.store(side, 1)

    def capture(cpu, pc, size, data):
        seen.append(tuple(cpu.reg_read(reg) for reg in ARGS[:3]))
        cpu.reg_write(ARGS[0], 1)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    pc = duel.addr["func_ov005_0230f1d5_unk"]
    hook = duel.cpu.hook_add(UC_HOOK_CODE, capture, begin=pc, end=pc)
    for name in ("DuelAI_CheckTurtleFusion", "DuelAI_CheckFusionWithoutTurtle", "DuelAI_CheckFusionWithoutGate"):
        expect("Turtle result", duel.call(name, side), 1)
    duel.cpu.hook_del(hook)
    expect("Turtle flags", seen, [(side, 0, 0), (side, 1, 0), (side, 0, 1)])


def check_effect_calls(root, rom, addr, require_materials, avoid_field):
    """Check all direct calls and callback pointers when the unit moves to the end of code."""
    original = Path("extract/eur/arm9_overlays/ov005.bin").read_bytes()
    image = (root / "build/arm9_ov005.bin").read_bytes()
    start = overlays(rom)["ov005"][1]
    delta = start - 0x022C5900
    targets = {0x023108D8: addr["DuelAI_EvaluateEffectMode"], 0x02310904: addr["DuelAI_CheckEffectMode"]}
    expect("resized effect unit", tuple(targets.values()), (AI_TEXT_END + delta, AI_TEXT_END + 0x2C + delta))
    growth = addr["gDuelAIMainRules"] - (0x023945DC + delta)
    expect("effect code growth", growth, 340 if avoid_field else 288 if require_materials else 108)
    calls = dict.fromkeys(targets, 0)
    pointers = 0
    for offset in range(0, len(original) - 3, 2):
        pair = word(original, offset)
        site = start + offset
        if pair == 0x02310905:
            # Callback tables move with the read-only data after the code.
            expect(f"effect pointer at {site + growth:#x}", word(image, offset + growth), targets[pair - 1] | 1)
            pointers += 1
        if pair & 0xF800F800 != 0xF800F000:
            continue
        target = destination("thumb_call", site - delta, pair)
        if target in targets:
            linked = word(image, offset)
            expect(f"effect BL at {site:#x}", linked & 0xF800F800, 0xF800F000)
            expect(f"effect call at {site:#x}", destination("thumb_call", site, linked), targets[target])
            calls[target] += 1
    expect("effect calls", calls, {0x023108D8: 20, 0x02310904: 57})
    expect("effect callback pointers", pointers, 42)


def check_deck_counts(duel):
    """Compare the linked counters with individual card lookups after the real duel."""
    for side in range(2):
        player = duel.players + side * 0xB3C
        deck = [duel.word(player + 0x304 + 4 * i) & 0x3FFF for i in range(duel.word(player + 16))]
        extra = [duel.word(player + 0x4E4 + 4 * i) & 0x3FFF for i in range(duel.word(player + 24))]
        before = duel.cpu.mem_read(player, 0xB3C)
        monsters = sum(bool(duel.call("Card_GetInternalIdBit15", cid)) for cid in deck)
        spells = [cid for cid in deck if duel.call("Card_IsSpell", cid)]
        expect("deck monsters", duel.call("Duel_CountDeckMonsters", side), monsters)
        for label, field, cards in (("DeckRace", "Race", deck), ("DeckAttribute", "Attribute", deck),
                                    ("DeckSpellIcon", "Icon", spells), ("ExtraFrame", "Frame", extra)):
            values = [duel.call("Card_Get" + field, cid) for cid in cards]
            for value in {*values, 0x7FFF}:
                expect(label, duel.call("Duel_Count" + label, side, value), values.count(value))
        for zone, cards, predicate in (("Deck", deck, "Card_IsSpell"), ("Extra", extra, "Card_IsFusion")):
            matches = sum(bool(duel.call(predicate, cid)) for cid in cards)
            expect(zone, duel.call(f"Duel_Count{zone}Matches", side, duel.addr[predicate] | 1), matches)
            for name in (5503, 5582, JOKER, DRAGON):
                count = sum(bool(duel.call("Card_IsInSameNameRing", cid, name)) for cid in cards)
                expect(zone, duel.call(f"Duel_Count{zone}Name", side + 2, name), count)
        expect("unchanged zones", duel.cpu.mem_read(player, 0xB3C), before)


def set_decks(duel, main, extra):
    player = duel.players + 0xB3C
    for count, offset, cards in ((16, 0x304, main), (24, 0x4E4, extra)):
        duel.store(player + count, len(cards))
        for i, cid in enumerate(cards):
            duel.store(player + offset + 4 * i, cid | 0x81804000)


def check_modes(duel, wait_for_fusion, require_materials, avoid_field):
    """Probe the call boundary separately, after the real activation."""
    seen = []
    card = RETURN - 0x100
    arg = card + 0x40
    out = RETURN - 0x300
    run = "DuelAI_RunEffectCheck"

    # Mode 39 finishes on the first step. Both optional snapshots start clear.
    for first, second in ((out, 0), (0, out + 0x24), (out, out + 0x24)):
        duel.cpu.mem_write(out - 1, b"\xCC" * 0x122)
        expect("declined effect", duel.call(run, 1, 39, 5328, 17, 0, first, second), 0)
        expected = bytes(0x24) if first else b"\xCC" * 0x24
        expected += bytes(0xFC) if second else b"\xCC" * 0xFC
        expect("optional snapshots", duel.cpu.mem_read(out - 1, 0x122), b"\xCC" + expected + b"\xCC")

    def observe(cpu, pc, size, name):
        seen.append((name, *(cpu.reg_read(reg) for reg in ARGS)))
        cpu.reg_write(ARGS[0], 17 if name == "DuelAI_GetEffectArgument" else 23)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("DuelAI_GetEffectArgument", run):
        pc = duel.addr[name]
        hooks.append(duel.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc))

    # Only side 1 has Future Fusion, in slot zero. The lookup uses the
    # hand owner, while evaluation still uses the possibly flipped side.
    for side, cid in enumerate((5328, 6782)):
        player = duel.players + side * 0xB3C
        duel.store(player + 12, 1)
        duel.store(player + 0x124, cid)
    set_decks(duel, (5581, 5582), (DRAGON,))
    for side, zone, cid in ((1, 11, 5328), (0, 11, 5328), (1, 10, 5328), (1, 11, 8978)):
        for flip in (0, 1):
            duel.cpu.mem_write(card, struct.pack("<HBB2xB29x", cid, side, zone, flip))
            for mode in (0, 1, 5, 6, 7, 39, 16383):
                seen.clear()
                expect("forwarded result", duel.call("DuelAI_CheckEffectMode", card, 0, mode), 23)
                expect("default argument", [entry[:2] for entry in seen[:-1]], [("DuelAI_GetEffectArgument", card)])
                skip = wait_for_fusion and (side, zone, cid, mode) == (1, 11, 5328, 0)
                expect("effective mode", seen[-1], (run, side ^ flip, 39 if skip else max(6, mode), cid, 17))
            seen.clear()
            duel.store(arg, 42)
            expect("explicit argument", duel.call("DuelAI_EvaluateEffectMode", card, 5, arg), 23)
            expect("no lookup or clamp", seen, [(run, side ^ flip, 5, cid, 42)])

    # Explicit recipes need every copy in the Main Deck. Group keys,
    # absent recipes and cards in the hand do not supply a named material.
    duel.cpu.mem_write(card, struct.pack("<HBB32x", 5328, 1, 11))
    duel.store(player + 12, 2)
    duel.store(player + 0x128, 5582)
    for main, extra, available in (
        ((5581, 5582), (), False),
        ((5581, 5582), (5328,), False),
        ((5581, 5582), (JOKER, DRAGON), True),
        ((5581,), (DRAGON,), False),
        ((4780, 4780, 4780), (3787,), True),
        ((4780, 4780), (3787,), False),
        ((1, 1, 1, 1, 1), (5502,), False),
    ):
        set_decks(duel, main, extra)
        seen.clear()
        before = duel.cpu.mem_read(duel.addr["data_ov003_0229abfc"], 0x98 + 2 * 0xB3C)
        expect("callback result", duel.call("DuelAI_CheckEffectMode", card, 0, 0), 23)
        skip = wait_for_fusion and (not require_materials or available)
        expect("material condition", seen[-1], (run, 1, 39 if skip else 6, 5328, 17))
        expect("fusion state and players", duel.cpu.mem_read(duel.addr["data_ov003_0229abfc"], len(before)), before)
    # For each recipe, change only the supplied slot. A material on the other
    # side or outside the five monster slots must not block this recipe.
    for owner, zone, monster, blocked in (
        (1, 0, 5581, True), (1, 4, 5582, True), (1, 5, 5582, False),
        (0, 0, 5581, False), (1, 2, 5503, False), (1, 2, 0, False),
    ):
        address = duel.players + owner * 0xB3C + 0x34 + 20 * zone
        previous = bytes(duel.cpu.mem_read(address, 20))
        duel.cpu.mem_write(address, struct.pack("<5I", monster, 7, 1, 0, 1 << 26))
        for alternate in (False, True):
            extra = (DRAGON, JOKER) if alternate else (DRAGON,)
            set_decks(duel, (5581, 5582, 5503, 5559, 5558), extra)
            for flip in (0, 1):
                duel.cpu.mem_write(card, struct.pack("<HBB2xB29x", 5328, 1, 11, flip))
                before = duel.cpu.mem_read(duel.players, 2 * 0xB3C)
                seen.clear()
                expect("field callback", duel.call("DuelAI_CheckEffectMode", card, 0, 0), 23)
                skip = wait_for_fusion and not (avoid_field and blocked and not alternate)
                expect("field condition", seen[-1], (run, 1 ^ flip, 39 if skip else 6, 5328, 17))
                expect("unchanged field and decks", duel.cpu.mem_read(duel.players, len(before)), before)
        duel.cpu.mem_write(address, previous)
    for hook in hooks:
        duel.cpu.hook_del(hook)


def check_target_calls(root, rom, addr, moved, cap, distinct):
    """Cover both effect passes and the separate caller immediately before the step."""
    image = (root / "build/arm9_ov005.bin").read_bytes()
    start = overlays(rom)["ov005"][1]
    delta = addr["DuelAI_StepEffectCheck"] - 0x023683E8
    target = addr["DuelAI_SearchEffectTargets"]
    tail = AI_TEXT_END + delta
    search_start = tail + (0x200 if cap else 0)
    if distinct:
        # The selector grows by a different amount from the optional count cap.
        symbols = (root / "arm9.o.xMAP").read_text()
        match = re.search(r"^\s*([0-9A-F]{8}) ([0-9A-F]{8}) \.text\s+DuelAI_SelectMultipleTargets\s", symbols, re.MULTILINE)
        if not match:
            raise SystemExit("missing multi-target selector")
        search_start = sum(int(value, 16) for value in match.groups())
    expect("search entry point", target, search_start if moved else 0x023681DC + delta)
    for site in (0x023683D8, 0x023684F4, 0x02368522):
        pair = word(image, site + delta - start)
        expect(f"search call at {site:#x}", pair & 0xF800F800, 0xF800F000)
        expect(f"search destination at {site:#x}", destination("thumb_call", site + delta, pair), target)
    first = tail if cap or distinct else 0x02367A0C + delta
    one = addr["DuelAI_SelectOneTarget"]
    many = addr["DuelAI_SelectMultipleTargets"]
    expect("selector entries", (addr["DuelAI_ChooseTarget"], one, many), (first, first + 0x64, first + 0xCC))
    # A resized search can move all four call sites. Decode the actual destinations.
    end = tail + addr["gDuelAIMainRules"] - (0x023945DC + delta) if moved else target + 0x1D4
    calls = []
    for site in range(target, end - 3, 2):
        pair = word(image, site - start)
        if pair & 0xF800F800 == 0xF800F000:
            callee = destination("thumb_call", site, pair)
            if callee in (one, many):
                calls.append(callee)
    expect("single, exact, flexible and zero-allowed calls", calls, [one, many, many, many])


def check_target_marks(duel):
    """Exercise all fields of the last row and the rank setter's upper bound."""
    cpu = duel.cpu
    last = duel.addr["gDuelTargetMarks"] + 2 * 299
    saved = bytes(cpu.mem_read(last, 4))
    try:
        duel.store(last, 0xABCD001D)
        duel.call("Duel_SetTargetRank", 299, 511)
        duel.call("Duel_SetTargetBlocked", 299, 1)
        expect("packed mark", duel.word(last), 0xABCDFFDD)
        expect("mark side", duel.call("Duel_GetTargetSide", 299), 1)
        expect("mark zone", duel.call("Duel_GetTargetZone", 299), 14)
        expect("mark rank", duel.call("Duel_GetTargetRank", 299), 511)
        expect("mark blocked", duel.call("Duel_IsTargetBlocked", 299), 1)
        duel.call("Duel_SetTargetBlocked", 299, 0)
        expect("rank preserved", duel.word(last), 0xABCD7FDD)
        duel.call("Duel_SetTargetRank", 299, 512)
        duel.call("Duel_SetTargetRank", 300, 0)
        expect("rank truncated and next word intact", duel.word(last), 0xABCD001D)
    finally:
        cpu.mem_write(last, saved)


def check_target_counts(duel, minimum, strict, cap, distinct):
    """Supply candidate counts and chooser replies. Keep the selection loops and rank writes."""
    cpu = duel.cpu
    header = duel.addr["gDuelTargetList"]
    answer = duel.addr["gDuelState"] + 0x3134
    state = RETURN - 0x800
    for kind, count, limit in (
        (5, 2, 0), (6, 2, 1), (7, 2, 1), (8, 1, 1), (8, 2, 2),
        (37, 32, 31), (38, 129, 128), (39, 2, 1), (40, 2, 1),
        (70, 32, 31), (71, 129, 128), (72, 4, 4), (74, 0, 0),
    ):
        cpu.mem_write(header, struct.pack("<Hhhh", 1, kind, 0, count))
        expect(f"selection limit {kind}", duel.call("Duel_GetTargetSelectionLimit"), limit)

    def intercept(uc, pc, size, name):
        value = 0
        if name == "func_ov005_0235b374":
            expect("list request", tuple(uc.reg_read(r) for r in ARGS), (1, cid, 17, mode))
            uc.mem_write(header, struct.pack("<Hhhh", 1, mode, 0, rows))
            if retry and mode == 41:
                uc.mem_write(header + 12, struct.pack("<II", 6660, 6660 | 1 << 23))
        elif name == "DuelAI_ChooseTarget":
            value = replies.pop(0)
        uc.reg_write(ARGS[0], value & 0xFFFFFFFF)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("func_ov005_022dc070", "func_ov005_022dc134", "func_ov005_0235b374",
                 "func_ov005_0235b43c", "func_ov005_02368b40", "DuelAI_ChooseTarget"):
        pc = duel.addr[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc))

    # CID, mode, rows, retry, supplied indices, statuses, number actually selected.
    cases = [
        (5328, 6, 0, 0, [], [0], 0),
        (5328, 6, 14, 0, [0], [1], 1),
        (5328, 74, 1, 0, [0], [1], 1),
        (8978, 6, 1, 0, [0], [1], 1),
        (5328, 7, 2, 0, [0], [1], 1),
        (5328, 8, 0, 1, [], [0], 0),
        (5328, 8, 1, 0, [], [0], 0),
        (5328, 8, 1, 1, [], [0], 0) if strict else (5328, 8, 1, 1, [0], [1], 1),
        (5328, 8, 2, 0, [0, 1], [-2, 1], 2),
        (5328, 8, 2, 1, [0, -1], [-2, 0], 1),
        (5328, 40, 2, 0, [-1], [0], 0),
        (5328, 72, 2, 0, [-1], [1], 0),
    ]
    # A chooser can take several updates before returning a row. A refusal after
    # one pick is a partial success only for flexible modes.
    for mode in (41, 72):
        if cap == 1:
            cases.append((6661, mode, 2, 0, [-2, 0], [-2, 1], 1))
        else:
            cases.append((6661, mode, 2, 0, [-2, 0, -1], [-2, -2, 1], 1))
    if cap != 1:
        for source in (6661, 5328):
            skip = distinct and source == 6661
            cases.append((source, 41, 2, 1, [0, -1 if skip else 1], [-2, 1], 1 if skip else 2))
    take = min(cap or 3, 3)
    cases.append((6661, 72, 3, 1, list(range(take)), [-2] * (take - 1) + [1], take))
    for count in (1, 2, 12, 13):
        accept = int(count >= minimum)
        cases.append((5328, 6, count, 0, [0] * accept, [accept], accept))
    for cid, mode, rows, retry, indices, statuses, selected in cases:
        cpu.mem_write(state, bytes(0x36C))
        duel.store(answer, 123)
        replies = indices.copy()
        for status in statuses:
            value = duel.call("DuelAI_SearchEffectTargets", 1, mode, cid, 17, retry, state)
            expect(f"mode {mode}, rows {rows}, retry {retry}", value, status & 0xFFFFFFFF)
        if retry and mode == 41:
            expect("retry duplicate exclusion", duel.call("Duel_IsTargetBlocked", 1), int(distinct and cid == 6661))
        expect("chooser replies consumed", replies, [])
        expect("selected count", duel.word(answer), selected)
        expect("completed search", cpu.mem_read(state + 2, 2), bytes(2))
        for index in range(selected):
            expect("target rank", duel.call("Duel_GetTargetRank", index), index + 1)
    for hook in hooks:
        cpu.hook_del(hook)


def check_effect_steps(duel):
    """Supply the inner search replies and check how the real step and loop consume them."""
    cpu = duel.cpu
    work = duel.addr["data_ov003_0229deac"]
    depth = duel.addr["data_ov003_0229e6ac"] + 0x20
    current = duel.addr["data_ov003_022c33b4"]
    request = RETURN - 0x600
    out = RETURN - 0x300
    saved = bytes(range(0xFC))
    duel.store(duel.addr["data_ov003_022c432c"] + 0x58, request)
    cpu.mem_write(work + 0x24B30 + 2 * 0xFC, saved)
    cpu.mem_write(work, struct.pack("<hh", 3, 1))
    seen = []

    def reply(uc, pc, size, action):
        value = 0
        if action == "save":
            expect("save slot", uc.reg_read(ARGS[0]), 0xFFFFFFFF)
            value = 2
        if action == "search":
            retry, state = struct.unpack("<II", uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 8))
            expect("effect arguments", tuple(uc.reg_read(r) for r in ARGS), (1, 6, 5328, 17))
            expect("retry selector", retry, int("retry" in seen))
            expect("request flags", duel.word(request + 0x16) & 0xFFFF, 0xC2)
            value = responses.pop(0)
            uc.mem_write(state + 0x1C, bytes([len(seen)]) * 0x24)
            uc.mem_write(state + 0x270, bytes([0xA0 + retry]) * 0xFC)
        if action == "release":
            expect("release slot", uc.reg_read(ARGS[0]), 0xFFFFFFFE)
            expect("restored snapshot", uc.mem_read(current, 0xFC), saved)
        seen.append(action)
        uc.reg_write(ARGS[0], value & 0xFFFFFFFF)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    helpers = {
        "022dc718": "save", "023802e0": "push", "0238462c": "prepare", "0238e3e0": "begin",
        "DuelAI_SearchEffectTargets": "search", "0238e648": "retry", "0238e5b4": "end", "0238034c": "pop", "022dc78c": "release",
    }
    for suffix, action in helpers.items():
        pc = duel.addr[suffix if suffix.startswith("DuelAI_") else "func_ov005_" + suffix]
        cpu.hook_add(UC_HOOK_CODE, reply, action, begin=pc, end=pc)

    for level, top, allow, answers, pushes in (
        (0, 0, 0, [0], 1),
        (1, 4, 1, [-1, 1], 0),
        (2, 5, 1, [0, -1, 1], 2),
    ):
        seen.clear()
        responses = answers.copy()
        duel.store(depth, level << 8)
        if level:
            cpu.mem_write(work + 0x824 + (level - 1) * 0x448, struct.pack("<hh", top, 1))
        cpu.mem_write(request + 0x16, b"\xC0\0")
        cpu.mem_write(current, bytes(0xFC))
        cpu.mem_write(out - 1, b"\xCC" * 0x122)
        result = duel.call("DuelAI_RunEffectCheck", 1, 6, 5328, 17, allow, out, out + 0x24)
        expect("final effect status", result, answers[-1])
        sequence = ["save"]
        if pushes == 2:
            sequence.append("push")
        if pushes:
            sequence.extend(("prepare", "push"))
        sequence.append("begin")
        if allow and answers[0] == 0:
            sequence += ["search", "retry"]
        sequence += ["search"] * (len(answers) - sequence.count("search"))
        snapshots = bytes([len(sequence) - 1]) * 0x24 + bytes([0xA1 if "retry" in sequence else 0xA0]) * 0xFC
        expect("step order", seen, sequence + ["end"] + ["pop"] * pushes + ["release"])
        expect("last result and details", cpu.mem_read(out - 1, 0x122), b"\xCC" + snapshots + b"\xCC")
        expect("cleared request bit", duel.word(request + 0x16) & 0xFFFF, 0x82)


def check_fusion(duel):
    """Probe the linked callbacks after the real duel. Stop at the two external calls."""
    card = RETURN - 0x100
    other = card + 0x30
    cursor = other + 0x30
    state = duel.addr["data_ov003_0229abfc"] + 0x74
    counts = duel.addr["data_ov003_0229acac"]
    duel.store(duel.addr["data_ov003_022c572c"] + 0x70, cursor)
    duel.store(state, 0xABCD)
    seen = []

    def observe(cpu, pc, size, name):
        if name == "func_ov003_022325b5_unk":
            seen.append(("lookup", cpu.reg_read(ARGS[0]), duel.word(state)))
            value = 7
        else:
            seen.append(("evaluate", *(cpu.reg_read(reg) for reg in ARGS[:3]), duel.word(state)))
            value = result
        cpu.reg_write(ARGS[0], value)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name in ("func_ov003_022325b5_unk", "DuelAI_TryFusion"):
        pc = duel.addr[name]
        duel.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)

    # Check the one-based cursor, the per-side bound and the independent limit of 16.
    for indexed, flip, index, count, result, after in (
        (False, 0, 9, 3, 5, 9),
        (True, 0, 0, 3, 0, 2),
        (True, 1, 2, 3, 0, 3),
        (True, 1, 3, 3, 0, 0),
        (True, 0, 15, 20, 0, 16),
        (True, 0, 16, 20, 0, 0),
        (True, 0, 2, 3, 5, 0),
    ):
        seen.clear()
        name = "DuelAI_CheckIndexedFusion" if indexed else "DuelAI_CheckFusion"
        cid = 0x1F06 if indexed else 0x1A7E
        duel.cpu.mem_write(card, struct.pack("<HBB2xB29x", cid, 1, 11, flip))
        duel.store(counts + flip * 0xB3C, 0)
        duel.store(counts + (1 ^ flip) * 0xB3C, count)
        duel.cpu.mem_write(cursor + 6, struct.pack("<H", index))
        flags = (0x10000000 | (max(1, index) - 1)) if indexed else 0
        expect("fusion result", duel.call(name, card, other, 17), result)
        expect("fusion arguments", seen, [("lookup", cid, 0xABCD), ("evaluate", card, other, flags, 7)])
        expect("restored fusion state", duel.word(state), 0xABCD)
        expect("fusion cursor", duel.cpu.mem_read(cursor + 6, 2), struct.pack("<H", after))


def check_activation(root, rom, files, stem, hand, slot, tick, packed_size, *, mode=0, minimum=0, strict=False,
                     cap=0, elemental=False, maximum=2, position=2, copies=None, fusion_first=False,
                     wait_for_fusion=False, require_materials=False, avoid_field=False, field_queen=False,
                     first_material=5503, mixed=False, prefer_dragon=False, missing=False, summon_turn=None,
                     cancel=False, reply=None, ai_placement=False):
    _, recorder, decks = prepare_encounter(root, files, SALIDA, stem, first=1, seed=SEED)
    lengths = struct.unpack("<2H", recorder.cpu.mem_read(recorder.log + 0x238, 4))
    expect("packed player and opponent lengths", lengths, (67, packed_size))
    # The first action is three bytes after both variable-length deck records.
    cursor = 0x240 + sum(lengths) + 3
    duel = Decision(root, rom, recorder, extra=cursor - 0x2C8)
    if wait_for_fusion:
        check_effect_calls(root, rom, duel.addr, require_materials, avoid_field)
    expect("story controllers", (duel.word(duel.modes), duel.word(duel.modes + 4)), (0, 1))
    duel.play(decks, 0, first=1, seed=SEED, expired=False)
    events = duel.advance(64)
    expect("automatic draw", duel.trace, [(ANSWER, DRAW)])
    for side, cards in enumerate((PLAYER, hand)):
        player = duel.players + side * 0xB3C
        expect("hand size", duel.word(player + 12), len(cards))
        words = tuple(duel.word(player + 0x124 + 4 * i) for i in range(len(cards)))
        expect("cards after draw", tuple(word & 0x3FFF for word in words), cards)
    if stem == SALIDA.stem:
        rules = duel.addr["gDuelAIMainRules"]
        row = rules + (84 if fusion_first else 40) * 8
        fusion = rules + (40 if fusion_first else 84) * 8
        expect("Future Fusion rule", duel.word(fusion), 6782 | (15 << 14))
        expect("fusion callback", duel.word(fusion + 4), duel.addr["DuelAI_CheckFusion"] | 1)
        expect("Reinforcement rule", duel.word(row), 5328 | (15 << 14) | (mode << 18))
        expect("mode callback", duel.word(row + 4), duel.addr["DuelAI_CheckEffectMode"] | 1)
    if field_queen:
        # Supply one face-up monster after the draw. Move its actual instance
        # and leave another copy in the Main Deck for Future Fusion.
        player = duel.players + 0xB3C
        expect("deck after draw", duel.word(player + 16), 34)
        deck = [duel.word(player + 0x304 + 4 * i) for i in range(34)]
        queens = [i for i, card in enumerate(deck) if card & 0x3FFF == 5503]
        expect("Queen copies", len(queens), 2)
        queen = deck.pop(queens[0])
        duel.cpu.mem_write(player + 0x304, struct.pack("<34I", *deck, 0))
        duel.store(player + 16, len(deck))
        expect("empty monster zone", duel.word(player + 0x34) & 0x3FFF, 0)
        duel.cpu.mem_write(player + 0x34, struct.pack("<5I", queen, 7, 1, 0, 0))
        expect("remaining Queen", duel.call("Duel_CountDeckName", 1, 5503), 1)
    cid = hand[slot]
    trace = observe_choice(duel) if mixed else None
    observed = []

    def observe_list(uc, pc, size, data):
        observed.append(struct.unpack("<Hhhh", uc.mem_read(duel.addr["gDuelTargetList"], 8)))

    hook = None
    if stem == SALIDA.stem and not (fusion_first or wait_for_fusion or mode == 39):
        pc = duel.addr["Duel_GetTargetSelectionLimit"]
        hook = duel.cpu.hook_add(UC_HOOK_CODE, observe_list, begin=pc, end=pc)
    events += duel.advance(tick)
    if hook is not None:
        duel.cpu.hook_del(hook)
        expect("Reinforcement candidates", observed[:1], [(1, 6, 0, 13)])
    choice = (1, 11, slot, 3)
    expect("first hand decision", [row[1] for row in duel.trace if row[0] == ANSWER], [DRAW, choice])
    decline = mode == 39 or minimum > 13 or (wait_for_fusion and first_material != 5582 and not field_queen)
    spells = [5328, 6782] if decline else [cid]
    expect("evaluated spells", [row for row in duel.trace if row[0] == "evaluate"],
           [("evaluate", spell, 2) for spell in spells])
    if stem == SALIDA.stem:
        callbacks = [("callback", 6782 if fusion_first else 5328, 40)]
        if decline:
            callbacks.append(("callback", 6782, 84))
        expect("main rules in order", [row for row in duel.trace if row[0] == "callback"], callbacks)
    end = duel.word(duel.game + 0x1C78)
    # The slot-zero activation uses a shorter record in this deal.
    action = bytes.fromhex("83 03 B1") if slot == 0 else struct.pack("<HH", 0x381, 0x17 + 64 * slot)
    stream = bytes.fromhex("88 01 86 88 00 08 00") * 3 + action
    expect("recorded action length", end - duel.cursor, len(stream))
    expect("recorded actions", bytes(duel.cpu.mem_read(duel.cursor, len(stream))), stream)
    events += duel.advance(tick + 14)
    expect("first activation", [(t, e[:3]) for t, e in events if e[0] == 34], [(tick + 14, (34, 16399, cid))])
    if field_queen:
        expect("Queen still on field", duel.word(player + 0x34) & 0x3FFF, 5503)
        return
    if stem == SALIDA.stem:
        if cid == 6782:
            check_resolution(duel, tick + 14, first_material, mixed=mixed, dragon=prefer_dragon and not missing)
            if reply:
                check_reply(duel, *reply)
                return
            if mixed:
                check_scores(trace, prefer_dragon, missing)
                if ai_placement:
                    check_ai_placement(duel, prefer_dragon, summon_turn)
                    return
                if summon_turn:
                    check_summon(duel, prefer_dragon and not missing, 5 if missing else summon_turn, cancel=cancel)
        if cid == 5328 and not (mode or wait_for_fusion or minimum):
            check_dreadmaster(duel, cap, elemental, maximum, position, copies)
        check_turtle(duel)
        check_materials(duel, first_material)
        check_deck_counts(duel)
        check_modes(duel, wait_for_fusion, require_materials, avoid_field)
        check_fusion(duel)
        check_target_calls(root, rom, duel.addr, minimum or strict, cap, copies == "distinct")
        check_target_marks(duel)
        check_target_counts(duel, minimum, strict, cap, copies == "distinct")
        check_effect_steps(duel)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path, help="PAC build with only row 23 redirected to Rossi")
    edit = parser.add_mutually_exclusive_group()
    parser.add_argument("--summon-position", type=int, choices=(0, 1, 2), help="0 or 1 for fixed, 2 for controller")
    parser.add_argument("--max-summons", type=int, choices=range(1, 6), help="expected Dreadmaster summon limit")
    parser.add_argument("--elemental-heroes", action="store_true", help="expect Dreadmaster to target Elemental Heroes")
    edit.add_argument("--copies", choices=("stock", "distinct"), help="supply two copies of Diamond Dude")
    edit.add_argument("--flexible-cap", type=int, choices=(0, 1, 2), default=0,
                      help="expected cap on the number of optional targets, zero for stock")
    edit.add_argument("--minimum-rows", type=int, choices=(0, 13, 14), default=0,
                      help="expected minimum number of Reinforcement candidates")
    parser.add_argument("--strict-retry", action="store_true", help="require the full count on both passes")
    edit.add_argument("--mode", type=int, choices=(0, 6, 39), default=0, help="expected Reinforcement rule mode")
    edit.add_argument("--wait-for-fusion", action="store_true", help="decline Reinforcement with Future Fusion in hand")
    edit.add_argument("--require-materials", action="store_true", help="also check for a complete named recipe")
    edit.add_argument("--avoid-field-materials", action="store_true", help="skip recipes with a material on our field")
    edit.add_argument("--fusion-first", action="store_true", help="expect main rules 40 and 84 swapped")
    material = parser.add_mutually_exclusive_group()
    material.add_argument("--missing-material", action="store_true", help="expect Joker to require Pitch-Dark Dragon")
    material.add_argument("--dark-blade", action="store_true", help="expect Dark Blade in place of Queen's Knight")
    deck = parser.add_mutually_exclusive_group()
    deck.add_argument("--fusion-rom", type=Path, help="PAC build with the two-target Salida deck")
    deck.add_argument("--reply-rom", type=Path, help="PAC build with the player's turn 2 spell")
    parser.add_argument("--prefer-dragon", action="store_true", help="expect the Future Fusion score bonus")
    parser.add_argument("--ai-placement", action="store_true", help="follow Salida's AI through the delayed summon only")
    typhoon = parser.add_mutually_exclusive_group()
    typhoon.add_argument("--summon-turn", type=int, choices=(3, 5), help="check the delayed summon and cancellation")
    typhoon.add_argument("--set-only", action="store_true", help="expect no legal target for Typhoon")
    typhoon.add_argument("--banish-target", action="store_true", help="expect Typhoon to banish the selected spell")
    typhoon.add_argument("--return-target", action="store_true", help="expect Typhoon to return its target to hand")
    args = parser.parse_args()
    if (args.set_only or args.return_target or args.banish_target) and not args.reply_rom:
        parser.error("Typhoon edits require --reply-rom")
    if args.ai_placement and not (args.fusion_rom and args.summon_turn):
        parser.error("--ai-placement requires --fusion-rom and --summon-turn")
    if args.summon_turn and not (args.fusion_rom or args.reply_rom):
        parser.error("--summon-turn requires --fusion-rom or --reply-rom")
    if args.fusion_rom and args.summon_turn == 3 and not args.prefer_dragon:
        parser.error("turn 3 requires --prefer-dragon")
    if (args.fusion_rom or args.reply_rom) and (args.rom or args.dark_blade or not args.fusion_first):
        parser.error("the deck edit requires --fusion-first without --rom or --dark-blade")
    if args.prefer_dragon and not args.fusion_rom:
        parser.error("--prefer-dragon requires --fusion-rom")
    if args.missing_material and not args.require_materials:
        parser.error("--missing-material requires --require-materials")
    if args.avoid_field_materials and args.dark_blade:
        parser.error("--avoid-field-materials needs the original Queen's Knight recipe")
    require_materials = args.require_materials or args.avoid_field_materials
    wait_for_fusion = args.wait_for_fusion or require_materials
    if args.copies and (args.elemental_heroes or args.max_summons or args.summon_position is not None):
        parser.error("--copies uses the original Dreadmaster rule, limit and position")
    if (args.copies or args.elemental_heroes or args.max_summons or args.summon_position is not None) and (
            args.mode or args.fusion_first or args.minimum_rows or wait_for_fusion):
        parser.error("Dreadmaster checks require the original Reinforcement opening")
    if args.strict_retry and wait_for_fusion:
        parser.error("--strict-retry cannot be combined with a resized effect callback")
    decline = args.mode == 39 or args.minimum_rows > 13 or (wait_for_fusion and not args.missing_material)
    if args.dark_blade and not (args.fusion_first or decline):
        parser.error("--dark-blade requires a Future Fusion opening")
    rom = (args.link / "yugioh2011_eur.nds").read_bytes()
    files = pac.nitrofs_files(rom)
    slot = 0 if args.fusion_first or decline else 1
    tick = 86 if decline else 85
    hand = (6782, 5328, 5323, 5503, 5323, 5799)
    if args.reply_rom:
        files, draw = reply_files(files, rom, args.reply_rom)
        if (args.set_only or args.return_target or args.banish_target or args.summon_turn) and draw == TRUNADE:
            parser.error("Typhoon edits require the Typhoon draw")
        turn = args.summon_turn or 5
        if args.summon_turn:
            check_growth(args.link, rom, False)
        for activate in ((False,) if args.set_only else (False, True)):
            check_activation(args.link, rom, files, SALIDA.stem, hand, slot, tick, 69, fusion_first=True,
                             reply=(draw, activate, args.set_only, args.return_target, args.banish_target, turn))
        if args.set_only:
            print("Future Fusion OK: Typhoon cannot activate, Joker on turn 5")
            return
        result = "Giant Trunade returned it to hand" if draw == TRUNADE else "Mystical Space Typhoon destroyed it"
        if args.banish_target:
            result = "Mystical Space Typhoon banished it"
        elif args.return_target:
            result = "Mystical Space Typhoon returned it to hand"
        print(f"Future Fusion OK: Joker on turn {turn} when passing, no summon after {result}")
        return
    edited = pac.nitrofs_files(args.rom.read_bytes()) if args.rom else None
    changed = redirect(files, ROSSI, edited, target=SALIDA)
    if args.fusion_rom:
        check_growth(args.link, rom, args.prefer_dragon)
        both, missing = fusion_files(files, rom, args.fusion_rom)
        if args.ai_placement:
            check_activation(args.link, rom, both, SALIDA.stem, hand, slot, tick, 69, fusion_first=True,
                             mixed=True, prefer_dragon=args.prefer_dragon, summon_turn=args.summon_turn, ai_placement=True)
            monster = "Dragon Knight" if args.prefer_dragon else "Joker"
            print(f"Salida AI OK: {monster} on turn {args.summon_turn}, two cards left in Extra Deck")
            return
        cases = [(both, False, False), (missing, True, False)]
        if args.summon_turn:
            cases.append((both, False, True))
        for deck, absent, cancel in cases:
            check_activation(args.link, rom, deck, SALIDA.stem, hand, slot, tick, 69, fusion_first=True,
                             mixed=True, prefer_dragon=args.prefer_dragon, missing=absent,
                             summon_turn=args.summon_turn, cancel=cancel)
    else:
        check_activation(args.link, rom, files, SALIDA.stem, hand, slot, tick, 69, mode=args.mode,
                         elemental=args.elemental_heroes, maximum=args.max_summons or 2,
                         position=2 if args.summon_position is None else args.summon_position,
                         fusion_first=args.fusion_first, wait_for_fusion=wait_for_fusion,
                         minimum=args.minimum_rows, strict=args.strict_retry, cap=args.flexible_cap, copies=args.copies,
                         require_materials=require_materials, avoid_field=args.avoid_field_materials,
                         first_material=5582 if args.missing_material else 5581 if args.dark_blade else 5503)
        if args.avoid_field_materials:
            check_activation(args.link, rom, files, SALIDA.stem, hand, 1, 85, 69, wait_for_fusion=True,
                             require_materials=True, avoid_field=True, field_queen=True)
            print("Queen's Knight on field: Reinforcement on update 99 with one copy still in the Main Deck")
    check_activation(args.link, rom, changed, ROSSI, (7425, 5355, 5355, 5537, 4965, 6642), 3, 76, 68)
    if args.fusion_rom:
        target = "Dark Blade the Dragon Knight" if args.prefer_dragon else "Arcana Knight Joker"
        if args.summon_turn:
            print(f"Delayed summon OK: {target} on turn {args.summon_turn}, Joker control on turn 5, "
                  "no summon after removing the registration")
        print(f"Two targets OK: {target}, Joker without Pitch-Dark Dragon")
    elif slot == 0:
        print("Arcana Knight Joker OK: three cards sent, top", "King's Knight" if args.dark_blade else "Queen's Knight")
    if args.summon_position is not None:
        print(f"Dreadmaster OK: position mode {args.summon_position}, graveyard transfers and field instances")
    if args.max_summons:
        print(f"Dreadmaster OK: maximum {args.max_summons}, full field, lost zone, cancellation and AI requests")
    if args.elemental_heroes:
        print("Dreadmaster OK: Elemental Heroes, Fear Monger still selects Destiny Heroes")
    if args.copies:
        print(f"Dreadmaster copies OK: {args.copies}, both legal, exact count preserved")
    if args.flexible_cap:
        print(f"Dreadmaster probe OK: {args.flexible_cap} of two optional targets, both mandatory targets")
    spell = "Future Fusion" if slot == 0 else "Reinforcement of the Army"
    print(f"{args.link} OK: Salida Noula, seed 201, row mode {args.mode}, {spell} on update {tick + 14}, "
          "Rossi control Terraforming, same player hand")


if __name__ == "__main__":
    main()
