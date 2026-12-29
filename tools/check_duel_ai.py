"""Run Narumi's first hand decision and the same deal under local control.

Use the story deck selector and linked duel updates. Fix the turn and seed,
serve the genre records from NitroFS and observe activation without drawing
the UI. No rule, candidate, draw or action is supplied to the AI.
"""

import argparse
import struct
from pathlib import Path
from typing import NamedTuple

import card_ids
import card_prop
import pac
from check_deck_redirect import NARUMI, SEED, StoryOpening, prepare_encounter
from check_display_cells import ARGS, RETURN, expect
from check_last_turn import answer_prompt, instance
from check_shift import check_ai_hand_calls, check_ai_score_calls, overlays
from duel_state import query_state
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R4, UC_ARM_REG_SP

FOSSIL_DIG = 0x20A0
JURASSIC_WORLD = 0x1AA7
TARGET_RULE = "DuelAI_HasEnoughEffectTargets"


class Deal(NamedTuple):
    seed: int
    tick: int
    player: tuple[int, ...]
    opponent: tuple[int, ...]
    fossil_instance: int | None
    jurassic_instance: int | None
    targets: int | None


# Two deals differ only in the order of the two spells on Narumi's side.
# The last two test fallback when either of them is missing.
DEALS = (
    Deal(SEED, 89, (0x2226, 0x2137, 0x2130, 0x2130, 0x152B),
         (0x2176, 0x1FA2, 0x2030, JURASSIC_WORLD, FOSSIL_DIG, 0x20CD), 57, 25, 15),
    Deal(44967, 93, (0x2146, 0x19C9, 0x2146, 0x2191, 0x2130),
         (0x202F, FOSSIL_DIG, JURASSIC_WORLD, 0x1FA2, 0x2030, 0x2173), 55, 25, 15),
    Deal(10195, 93, (0x1F77, 0x2105, 0x2105, 0x207A, 0x1C1F),
         (0x202F, JURASSIC_WORLD, FOSSIL_DIG, 0x1FA2, 0x2030, 0x2173), 57, 27, 15),
    Deal(7362, 89, (0x152B, 0x17E5, 0x2130, 0x1F5D, 0x1F77),
         (0x1FA2, FOSSIL_DIG, JURASSIC_WORLD, 0x2175, 0x1AA1, 0x2174), 55, 25, 16),
    Deal(2600, 95, (0x207A, 0x17E5, 0x132D, 0x2137, 0x21EA),
         (0x2173, 0x202F, 0x1FA1, JURASSIC_WORLD, 0x20CD, 0x2176), None, 25, None),
    Deal(282, 95, (0x132D, 0x1C1F, 0x1CB5, 0x17E5, 0x2226),
         (0x2173, FOSSIL_DIG, 0x1FA2, 0x2176, 0x1FA1, 0x202F), 57, None, 14),
)
DRAW = (1, 13, 0, 12)
ANSWER = "func_ov003_0224c28c"


class Decision(StoryOpening):
    # The usual card buffers overlap the AI overlay.
    card_buffers = 0x023A0000, 0x023B0000, 0x023C0000

    def __init__(self, root, rom, recorder, *, extra=9):
        cards = recorder.cards
        super().__init__(root, cards, recorder)
        start, length, bss = overlays(rom)["ov005"][1:4]
        code = (root / "build/arm9_ov005.bin").read_bytes()
        expect("AI overlay length", len(code), length)
        expect("AI overlay fits", start + length + bss <= self.card_buffers[0], True)
        self.cpu.mem_write(start, code + bytes(bss))
        self.cpu.ctl_remove_cache(start, start + length)
        self.cpu.mem_map(0x05000000, 0x1000)  # palette writes after the draw
        self.cpu.mem_write(0x023C4000, cards["card_link.bin"])
        self.store(self.card_buffers[0] + 0x40, 0x023C4000)
        self.genre = cards["card_genre.bin"]

        # Continue the story recording, including the header from both decks.
        self.cursor = recorder.word(recorder.game + 0x1C78)
        expect("story cursor", self.cursor - recorder.log, 0x2C8 + extra)
        self.cpu.mem_write(recorder.log, bytes(recorder.cpu.mem_read(recorder.log, 0xEFC)))
        self.store(self.game + 0x1C74, recorder.log)
        self.store(self.game + 0x1C78, self.cursor)
        self.query = query_state(self.addr)
        self.trace = []
        for name in ("File_ReadPart", "DuelAI_TryHandCard", "DuelAI_TryCandidate",
                     "DuelAI_EvaluateCandidate", "DuelAI_RunRule", "func_ov003_02269614", ANSWER):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.observe_choice, name, begin=pc, end=pc)

        # The Thumb comparison after DuelAI_CountEffectTargets returns.
        pc = self.addr[TARGET_RULE] + 0x1E
        self.cpu.hook_add(UC_HOOK_CODE, self.observe_choice, TARGET_RULE, begin=pc, end=pc)

    def observe_choice(self, cpu, pc, size, name):
        a, b, c, d = args = tuple(cpu.reg_read(reg) for reg in ARGS)
        if name == "File_ReadPart":
            path = bytes(cpu.mem_read(a, 80)).split(b"\0")[0]
            expect("genre read", (path, c % 8, d), (b"bin2/CARD_Genre.bin", 0, 8))
            data = self.genre[c:c + d]
            expect("complete record", len(data), d)
            cpu.mem_write(b, data)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        elif name == "DuelAI_TryHandCard":
            cid = self.word(cpu.reg_read(UC_ARM_REG_SP))
            if cid in (FOSSIL_DIG, JURASSIC_WORLD):
                self.trace.append(("rule", a, cid, self.word(b) & 0x3FFF))
        elif name == "DuelAI_TryCandidate":
            if d == 11:
                self.trace.append(("hand", c, self.word(cpu.reg_read(UC_ARM_REG_SP))))
        elif name == "DuelAI_EvaluateCandidate":
            self.trace.append(("evaluate", self.word(c) & 0x3FFF, d))
        elif name == TARGET_RULE:
            self.trace.append(("targets", a, cpu.reg_read(UC_ARM_REG_R4)))
        elif name == "DuelAI_RunRule":
            row, offset = divmod(c - self.addr["gDuelAIMainRules"], 8)
            expect("rule alignment", offset, 0)
            self.trace.append(("callback", self.word(a) & 0xFFFF, row))
        else:
            self.trace.append((name, args))

    def after_update(self, cpu, pc, size, data):
        if self.updates < 28:
            super().after_update(cpu, pc, size, data)
        else:
            self.updates += 1
            expect("duel update", cpu.reg_read(ARGS[0]), 0)

    def advance(self, until, *, limit=8000000):
        events = []
        while self.updates < until:
            self.events.clear()
            self.run_arm(self.frame + 0xE8, self.frame + 0x114, limit=limit)
            events.extend((self.updates, event) for event in self.events)
        expect("update count", self.updates, until)
        return events

    def check_deal(self, deal):
        for side, expected in enumerate((deal.player, deal.opponent)):
            base = self.players + side * 0xB3C
            count = self.word(base + 12)
            expect("hand size", count, len(expected))
            actual = tuple(self.word(base + 0x124 + i * 4) & 0x3FFF for i in range(count))
            expect("cards after draw", actual, expected)

    def decide(self, decks, deal, *, local=False, prefer_jurassic=False, slots=None, minimum=0):
        expect("story controllers", (self.word(self.modes), self.word(self.modes + 4)), (0, 1))
        if local:
            self.store(self.modes + 4, 0)
        self.play(decks, 0, first=1, seed=deal.seed, expired=False)
        if local:
            expect("local draw prompt", self.advance(31), [(31, (4, 1, 0, 0xFFFFFFFF))])
            self.call(ANSWER, *DRAW)
            events = self.advance(64)
            self.check_deal(deal)
            expect("local main prompt", events[-1], (64, (4, 2, 0, 0)))
            expect("only the supplied draw", self.trace, [(ANSWER, DRAW)])
            return

        events = self.advance(deal.tick - 1)
        self.check_deal(deal)
        expect("automatic draw", self.trace, [(ANSWER, DRAW)])
        command = 3
        tick = deal.tick
        events += self.advance(tick)
        expected = [(ANSWER, DRAW)]
        order = (JURASSIC_WORLD, FOSSIL_DIG) if prefer_jurassic else (FOSSIL_DIG, JURASSIC_WORLD)
        for cid, row in zip(order, (34, 1208), strict=True):
            expected.append(("rule", 1, cid, cid))
            if cid not in deal.opponent:
                continue
            slot = deal.opponent.index(cid)
            if slots is not None and slot >= slots:
                continue
            expected.extend([("hand", 1, slot), ("evaluate", cid, 2), ("callback", cid, row)])
            if cid == FOSSIL_DIG:
                expected.append(("targets", deal.targets, max(1, minimum)))
                if deal.targets < minimum:
                    expect("rejection before fallback", self.trace, expected)
                    tick += 1
                    events += self.advance(tick)
                    if deal.seed == 7362:
                        # Row 246 tries Jurrac Aeolo before the field spell.
                        expected.append(("hand", 1, deal.opponent.index(0x2175)))
                    continue
            break
        else:
            # With no Jurassic World, the AI retries before using a different command.
            expect("single-spell rejection", deal.seed, 282)
            events += self.advance(171)
            expected.extend(expected[1:])
            slot, command, cid = 4, 4, 0x1FA1
            tick = 171
        choice = (1, 11, slot, command)
        expect(f"AI hand choice for seed {deal.seed}", self.trace, [
            *expected, ("func_ov003_02269614", choice), (ANSWER, choice),
        ])
        end = self.word(self.game + 0x1C78)
        stream = bytes.fromhex("88018688000800") * 3 + struct.pack("<HH", 0x81 + 256 * command, 0x17 + 64 * slot)
        expect("recorded length", end - self.cursor, len(stream))
        expect("recorded action", bytes(self.cpu.mem_read(self.cursor, len(stream))), stream)
        if command == 4:
            events += self.advance(tick + 10)
            expect("alternative command", [(n, event) for n, event in events if event[0] in (4, 72)],
                   [(181, (72, 1, cid, 1))])
            return
        if cid == FOSSIL_DIG:
            tick, zone, target, instance = tick + 6, 7, 16399, deal.fossil_instance
        else:
            tick, zone, target, instance = tick + 3, 10, 16405, deal.jurassic_instance
        events += self.advance(tick + 12)
        expect("no local prompts", [event for _, event in events if event[0] == 4], [])
        notices = [(n, event) for n, event in events if event[0] in (72, 34, 51)]
        expect("activation and placement", notices, [
            (tick, (72, 1, cid, 1)), (tick + 8, (34, target, cid, instance)), (tick + 12, (51, 1, zone, 1)),
        ])


def check_target_list(duel, cards, level):
    """Compare every generated word with the remaining deck, including duplicate CIDs."""
    build = "Duel_BuildTargetList"
    count = "Duel_CountListTargets"
    info = duel.addr["gDuelTargetList"]
    table = duel.addr["gDuelTargetRules"]
    callback = duel.addr["Duel_ListDeckTargets"] | 1
    mask = 0x48800002 | level << 18
    expect("Fossil Dig index", duel.call("Duel_FindTargetRule", FOSSIL_DIG, 0), 965)
    expect("Fossil Dig rule", struct.unpack("<HhII", duel.cpu.mem_read(table + 965 * 12, 12)),
           (FOSSIL_DIG, -1, callback, mask))
    expect("shared generator", (duel.word(table + 9 * 12 + 4), duel.word(table + 9 * 12 + 8)), (callback, 2))

    base = duel.players + 0xB3C
    expect("deck after draw", duel.word(base + 0x10), 34)
    deck = bytes(duel.cpu.mem_read(base + 0x304, 34 * 4))
    ids = card_ids.TABLE.unpack(cards["card_intid.bin"])
    monsters, targets = [], []
    for word, in struct.iter_unpack("<I", deck):
        cid = word & 0x3FFF
        entry = ids[cid - card_prop.CID_FIRST]
        if not entry & 0x8000:
            continue
        monsters.append(word)
        prop, = struct.unpack_from("<Q", cards["card_prop.bin"], (entry & card_prop.INDEX_MASK) * 8)
        if (prop >> 49 & 31) == 9 and (prop >> 42 & 15) <= level:
            targets.append(word)

    def check_rows(start, words):
        expected = struct.pack(f"<{len(words)}I", *words)
        expect("target order", duel.cpu.mem_read(info + 12 + start * 4, len(expected)), expected)

    expect("all monsters", duel.call(build, 1, 0x0DBF, 0), len(monsters))
    check_rows(0, monsters)
    header = bytes(duel.cpu.mem_read(info, 12))
    expect("append count", duel.call(count, 1, FOSSIL_DIG, 0), len(targets))
    expect("restored list header", duel.cpu.mem_read(info, 12), header)
    check_rows(0, monsters + targets)
    expect("missing rule count", duel.call(count, 1, 0, 0), 0)
    expect("preserved list", duel.cpu.mem_read(info, 12), header)
    expect("replace count", duel.call(build, 1, FOSSIL_DIG, 0), len(targets))
    check_rows(0, targets)
    expect("deck unchanged", duel.cpu.mem_read(base + 0x304, len(deck)), deck)
    expect("missing rule clears list", duel.call(build, 1, 0, 0), 0)
    expect("cleared length", duel.word(info + 4) >> 16, 0)
    return len(targets)


def check_filter_boundaries(duel, level):
    """Use a disposable local controller after the ordinary decision checks."""
    info = duel.addr["gDuelTargetList"]
    base = duel.players + 0xB3C
    # Dinosaurs at levels 5 and 6, another race at 4, and the spell itself.
    deck = (0x2043, 0x2176, 0x2191, FOSSIL_DIG)
    duel.store(base + 0x10, len(deck))
    duel.cpu.mem_write(base + 0x304, struct.pack("<4I", *deck))
    expect("level and race boundary", duel.call("Duel_BuildTargetList", 1, FOSSIL_DIG, 0), level - 4)
    expect("first target", duel.word(info + 12), 0x2043)
    if level == 6:
        expect("second target", duel.word(info + 16), 0x2176)
    for previous in (298, 299):
        duel.cpu.mem_write(info + 6, struct.pack("<h", previous))
        expect("saturated count", duel.call("Duel_CountListTargets", 1, FOSSIL_DIG, 0), 299 - previous)
        expect("saturated length restored", duel.word(info + 4) >> 16, previous)
    output = RETURN - 0x100
    duel.store(info + 8, output)
    expect("mask request", duel.call("Duel_BuildTargetList", 1, FOSSIL_DIG, 0), 0)
    expect("returned filter", duel.word(output), 0x48800002 | level << 18)


def check_fossil_resolution(duel, level, defense_first, bonus_200, priority_stauriko, grown):
    """Continue the fixed 44967 duel from placement through the deck shuffle."""
    index, selected = (3, 0x11806174) if level == 2 else (1, 0x0B80602E)
    if defense_first or (level == 2 and grown):
        index, selected = 2, 0x100060CE
    if priority_stauriko:
        index, selected = 11, 0x100060CE
    if bonus_200 and level == 2:
        index, selected = 0, 0x12006175
    count = {2: 4, 5: 14, 6: 15}[level]
    query = duel.query
    info = duel.addr["gDuelTargetList"]
    player = duel.players + 0xB3C
    deck = player + 0x304
    hand = player + 0x124
    before = bytes(duel.cpu.mem_read(hand, 20))
    remaining = list(struct.unpack("<34I", duel.cpu.mem_read(deck, 34 * 4)))
    expect("only one selected instance", remaining.count(selected), 1)
    source = remaining.index(selected) << 6 | 27
    remaining.remove(selected)
    expect("placement", (duel.updates, duel.word(player + 12), duel.word(player + 16)), (111, 5, 34))

    calls = []
    fallback = []
    conditional = []
    extra = []
    scores = []
    results = []

    def observe(cpu, pc, size, name):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        if name == "DuelAI_HasConditionalPriority":
            conditional.append(args[:2])
            return
        if name == "DuelAI_IsExtraPriorityCard":
            extra.append(args[0])
            return
        if name == "DuelAI_StepTargetFallback":
            expect("fallback side, size and mode", args[:3], (1, 4, 1))
            fallback.append(duel.updates)
            return
        if name == "DuelAI_ScoreTargetStats":
            row, mode, work = args[:3]
            expect("score mode and original CID", (mode, duel.word(work + 12) & 0xFFFF), (1, FOSSIL_DIG))
            sp = cpu.reg_read(UC_ARM_REG_SP)
            scores.append((row, duel.word(sp), duel.word(sp + 4)))
            return
        side, cid, argument, flags = args
        if name == "Duel_BuildTargetList":
            expect("search arguments", (side, cid, argument), (1, FOSSIL_DIG, 0))
        elif name == "DuelAI_ChooseTarget":
            expect("choice arguments", (side, cid, argument, flags), (1, FOSSIL_DIG, 0, 0))
        elif name == "Duel_SetTargetIndex":
            expect("chosen index", side, index)
        calls.append((duel.updates, name))

    for name in ("Duel_BuildTargetList", "DuelAI_ChooseTarget", "Duel_SetTargetIndex",
                 "DuelAI_StepTargetFallback", "DuelAI_ScoreTargetStats",
                 "DuelAI_HasConditionalPriority", "DuelAI_IsExtraPriorityCard"):
        pc = duel.addr[name]
        duel.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
    # The common epilogue still holds the raw score before caller weighting.
    if not defense_first:
        pc = duel.addr["DuelAI_ScoreTargetStats"] + 0x16C
        duel.cpu.hook_add(UC_HOOK_CODE, lambda cpu, *_: results.append(cpu.reg_read(ARGS[0])), begin=pc, end=pc)
    expect("response window", duel.advance(113), [(113, (54, 3, 1, 0))])
    answer_prompt(duel, False)
    expect("spell resolution", duel.advance(125), [(121, (52, 1, 7, 1))])
    expect("open list", (duel.word(query + 0x2C), duel.word(query + 0x34)), (21, 0))
    expect("target header", struct.unpack("<4H", duel.cpu.mem_read(info, 8)), (1, 6, 0, count))
    expect("eligible instance", duel.word(info + 12 + index * 4), selected)
    if level == 6:
        expect("same fifteen instances", struct.unpack("<15I", duel.cpu.mem_read(info + 12, 60)), (
            0x11006173, 0x0B80602E, 0x09005FA1, 0x0F8060CD, 0x09805FA1,
            0x08805FA0, 0x12006175, 0x0A805FA2, 0x08005FA0, 0x0C80602F,
            0x12806175, 0x100060CE, 0x11806174, 0x13006176, 0x0F0060CD,
        ))
    if level == 2:
        expect("same four instances", struct.unpack("<4I", duel.cpu.mem_read(info + 12, 16)),
               (0x12006175, 0x12806175, 0x100060CE, 0x11806174))
    delay = int(level == 2 and not grown)
    expected_scores = []
    if delay:
        expect("fallback update", duel.advance(126), [])
        # The second copy of Aeolo stays in the list but is unavailable for scoring.
        expect("available rows", [duel.call("DuelAI_IsTargetAvailable", 0, i) for i in range(4)], [1, 0, 1, 1])
        for row, attack, defense in ((0, 200, 200), (2, 500, 400), (3, 1200, 0)):
            expect("attack", duel.call("DuelAI_GetTargetAttack", 1, row, 1), attack)
            expect("defense", duel.call("DuelAI_GetTargetDefense", 1, row, 1), defense)
            expected_scores.append((row, defense, attack) if defense_first else (row, attack, defense))
        expect("answer pending", (duel.word(query + 0x2C), duel.word(query + 0x34)), (21, 0))
    expect("selection update", duel.advance(126 + delay), [])
    if level == 6:
        expected = [0x202E, 0x1FA1, 0x20CD, 0x1FA0, 0x2175, 0x20CE] if priority_stauriko else [0x202E]
        expect("conditional checks", conditional, [(cid, 0) for cid in expected])
        expect("extra priority checks", extra, expected)
    if level == 2:
        expected = [0x2175, 0x20CE] if grown else [0x2175, 0x20CE, 0x2174]
        expect("conditional checks", conditional, [(cid, 0) for cid in expected])
        expect("extra priority checks", extra, [0x2175] if grown else expected)
    steps = [(123, "Duel_BuildTargetList"), (125, "Duel_BuildTargetList"), (125, "DuelAI_ChooseTarget")]
    if delay:
        steps.append((126, "DuelAI_ChooseTarget"))
    expect("fallback updates", fallback, [125, 126] if delay else [])
    expect("scored rows and inputs", scores, expected_scores)
    if not defense_first:
        expected = [200200, 120500, 121200] if bonus_200 else [200200, 200500, 201200]
        expect("automatic score results", results, expected if delay else [])
    expect("automatic choice", calls, steps + [(125 + delay, "Duel_SetTargetIndex")])
    expect("closed list", (duel.word(query + 0x2C), duel.word(query + 0x34)), (0, 1))
    expect("selected row", duel.word(info + 4) & 0xFFFF, index)
    expect("recorded row", duel.cpu.mem_read(duel.cursor + 35, 2), bytes((0x89, index)))
    expect("selected target", duel.call("Duel_GetSelectedTarget"), info + 12 + index * 4)
    for row in range(count):
        expect("only one rank", duel.call("func_ov003_0219c8b8", row), int(row == index))
    expect("transfer and shuffle", duel.advance(134 + delay), [
        (128 + delay, (26, instance(selected), source, 343)),
        (131 + delay, (19, 1, 5, 0)), (133 + delay, (21, 1, 0, 0)), (134 + delay, (22, 1, 13, 0)),
    ])
    expect("hand and deck sizes", (duel.word(player + 12), duel.word(player + 16)), (6, 33))
    expect("sixth card", duel.cpu.mem_read(hand, 24), before + struct.pack("<I", selected))
    after = struct.unpack("<33I", duel.cpu.mem_read(deck, 33 * 4))
    expect("remaining deck", sorted(after), sorted(remaining))
    return selected & 0x3FFF


def check_conditional_growth(root):
    """Compare the isolated insertion with the reference link before fixing the story seed."""
    start = 0x022C5900
    original = (root.parent / "build/arm9_ov005.bin").read_bytes()
    edited = (root / "build/arm9_ov005.bin").read_bytes()
    expected = bytearray(original)
    # The reader passes a byte count. The following tables move by a whole word.
    expect("old list size", original[0x0235AA2E - start], 68)
    expected[0x0235AA2E - start] = 70
    records = Path("config/eur/arm9/overlays/ov005/relocs.txt")
    moved = 0
    for line in records.read_text().splitlines():
        if "kind:load " not in line or "module:overlay(5)" not in line:
            continue
        site = int(line.split()[0].split(":")[1], 0) - start
        target, = struct.unpack_from("<I", original, site)
        if 0x02397A94 <= target < 0x0239A114:
            struct.pack_into("<I", expected, site, target + 4)
            moved += 1
    expect("moved list pointers", moved, 63)
    insert = 0x02397A90 - start
    expected[insert:insert] = struct.pack("<H", 0x20CE)
    expected[insert + 6:insert + 6] = bytes(2)
    # The new entry and its padding consume four bytes of final alignment.
    expect("overlay size", len(edited), len(original))
    if edited != expected[:-4]:
        offset = next(i for i, value in enumerate(edited) if value != expected[i])
        raise SystemExit(f"unexpected conditional edit at {start + offset:#010x}")


def check_conditional_priority(duel, grown):
    """Check list membership separately from the exceptions and the later priority tests."""
    count = 35 if grown else 34
    table = duel.addr["gDuelAIConditionalCids"]
    entries = struct.unpack(f"<{count}h", duel.cpu.mem_read(table, 2 * count))
    expect("sorted conditional list", list(entries), sorted(set(entries)))
    expect("conditional cards", (0x2020 in entries, 0x20CE in entries), (True, grown))
    lookup = "DuelAI_InConditionalList"
    predicate = "DuelAI_HasConditionalPriority"
    for cid in sorted({v + offset for v in entries for offset in (-1, 0, 1)}):
        expect(f"direct lookup {cid:#x}", duel.call(lookup, cid, 0), int(cid in entries))
    expect("Speed Spell - Gold Sarcophagus", [duel.call(lookup, 0x0DF6, i) for i in (0, 1)], [0, 1])
    expect("resolved priority", duel.call(predicate, 0x0DF6, 1), 1)
    if grown:
        following = duel.addr["data_ov005_02397a94"]
        expect("aligned next table", following, table + 72)
        expect("next table pointer", duel.word(0x0235AD20), following)

    # Entry 26 has a valid bit and a result bit. Supply both results only on this local controller.
    cache = duel.addr["data_ov003_0229deac"] + 0x262B4
    saved = duel.word(cache)
    for result in (0, 1):
        duel.store(cache, (saved & ~(3 << 20)) | (1 << 20) | (result << 21))
        for cid in (*entries, 0x24A6, 0x24E5):
            for param in (0, 1, -1):
                accept = cid in entries
                if cid in (0x1466, 0x1522, 0x1645, 0x185C, 0x1CF1, 0x1CF2):
                    accept &= param == 0
                if cid in (0x1322, 0x1466, 0x1EDF):
                    accept &= not result
                expect(f"priority {cid:#x}/{param}/{result}", duel.call(predicate, cid, param), int(accept))
    duel.store(cache, saved)


def check_priority_targets(duel, state, grown):
    """Use synthetic rows on the disposable local controller only."""
    rows = duel.addr["gDuelTargetList"] + 12
    any_card = "DuelAI_FindAnyPriorityTarget"
    non_monster = "DuelAI_FindNonMonsterPriorityTarget"
    expect("token default", duel.call("DuelAI_GetCopyLimit", 0x0F3C), 3)
    expect("Stauriko priority", duel.call("DuelAI_IsPriorityCard", 0x20CE, 0), int(grown))
    # Substitoad precedes Future Fusion. Preserve the instance bits in each word.
    for index, cid in ((0, 0x1DB1), (2, 0x1A7E)):
        address = rows + 4 * index
        duel.store(address, (duel.word(address) & ~0x3FFF) | cid)
    expect("first priority row", duel.call(any_card, state), 0)
    expect("skip monsters", duel.call(non_monster, state), 2)
    duel.call("Duel_SetTargetRank", 0, 1)
    expect("skip ranked row", duel.call(any_card, state), 2)
    duel.call("Duel_SetTargetRank", 2, 1)
    expect("no priority row", duel.call(any_card, state), 0xFFFFFFFF)


def check_stat_bands(duel, state, row, bonus_200):
    """Probe the general tiers with a single Stauriko and a fixed defense."""
    for attack, threshold, upper, ordinary, edited in (
        (199, 0, 0, 200199, 120199),
        (200, 0, 0, 200200, 200200),
        (201, 0, 0, 200201, 120201),
        (500, 499, 499, 200500, 120500),
        (500, 500, 500, 150500, 150500),
        (500, 501, 501, 120500, 120500),
        (500, 0, 499, 300500, 300500),
        (500, 0, 500, 200500, 120500),
        (500, 0, 501, 200500, 120500),
    ):
        work = bytearray(0x2C)
        struct.pack_into("<hH8xhh", work, 0, 1, FOSSIL_DIG, FOSSIL_DIG, threshold)
        struct.pack_into("<h4xh", work, 0x18, threshold, upper)
        duel.cpu.mem_write(state, bytes(work))
        score = duel.call("DuelAI_ScoreTargetStats", row, 1, state, 0, attack, 400)
        expect(f"score for {attack}/{threshold}/{upper}", score, edited if bonus_200 else ordinary)

    # Disable the genre comparison so only the signed offset at +0x1A can
    # trigger the LP bonus. Mode 1 bypasses both LP comparisons.
    lp = duel.word(duel.players)
    expect("opposing LP", lp, 8000)
    for attack, offset, lethal in (
        (lp - 1, 0, False), (lp, 0, True), (lp + 1, 0, True),
        (lp, 1, False), (lp + 1, 1, True), (lp, -1, False),
    ):
        work = bytearray(0x2C)
        struct.pack_into("<hH8xh", work, 0, 1, FOSSIL_DIG, FOSSIL_DIG)
        struct.pack_into("<hhh", work, 0x16, -1, 0, offset)
        duel.cpu.mem_write(state, bytes(work))
        for mode in (0, 1):
            score = duel.call("DuelAI_ScoreTargetStats", row, mode, state, 0, attack, 400)
            bonus = 120000 if bonus_200 else 200000
            if mode == 0 and lethal:
                bonus = 400000
            expect(f"LP score for {mode}/{attack}/{offset}", score, attack + bonus)


def check_priority_lists(duel, state, stauriko):
    """Probe the sorted tables and both lookup strides on a disposable controller."""
    def read(name, count):
        values = struct.unpack(f"<{count}h", duel.cpu.mem_read(duel.addr[name], count * 2))
        expect(name, list(values), sorted(set(values)))
        return set(values)

    primary = read("gDuelAIPrimaryDefenseCids", 32)
    defense = primary | read("gDuelAISecondaryDefenseCids", 26)
    extra = read("gDuelAIExtraPriorityCids", 14)
    expect("extra priority", (0x202E in extra, 0x20CE in extra), (not stauriko, stauriko))
    for name, members in (("DuelAI_IsPrimaryDefenseCard", primary), ("DuelAI_IsDefenseCard", defense),
                          ("DuelAI_IsExtraPriorityCard", extra)):
        for cid in sorted({v + offset for v in members for offset in (-1, 0, 1)}):
            expect(f"{name} {cid:#x}", duel.call(name, cid), int(cid in members))

    table = state + 0x200
    duel.cpu.mem_write(table, struct.pack("<6h", 1, 0x12EC, 1, -3, 0x12EC, 2))
    expect("unmapped Speed Spell", duel.call("DuelAI_ResolveSpeedSpell", 0x0DAD), 0x0DAD)
    expect("Shift Down", duel.call("DuelAI_ResolveSpeedSpell", 0x0DB0), 0x12EC)
    for resolve, size, found in ((0, 4, 0), (1, 2, 0), (1, 4, 1)):
        expect("CID lookup", duel.call("DuelAI_CardListContains", 0x0DB0, table, size, resolve), found)
        pair = duel.call("DuelAI_FindCardPair", 0x0DB0, table + 4, 2 * size, resolve)
        expect("pair lookup", pair, table + 8 if found else 0)

    row = duel.addr["gDuelTargetList"] + 12
    saved = duel.word(row)
    duel.cpu.mem_write(state, struct.pack("<hH8xh10xh18x", 1, FOSSIL_DIG, FOSSIL_DIG, 500))
    for cid, expected in ((0x1770, 110400), (0x2030, 110400), (0x202E, 1), (0x20CE, 1)):
        duel.store(row, (saved & ~0x3FFF) | cid)
        expect(f"defense score {cid:#x}", duel.call("DuelAI_ScoreTargetStats", 0, 1, state, 0, 0, 400), expected)
    duel.store(row, saved)


def check_score_scope(duel, state, count, defense_first, fossil_only, bonus_200):
    """Vary the mode and both card IDs independently on a fixed Stauriko row."""
    expect("restore targets", duel.call("Duel_BuildTargetList", 1, FOSSIL_DIG, 0), count)
    rows = duel.addr["gDuelTargetList"] + 12
    indices = [i for i in range(count) if duel.word(rows + i * 4) & 0x3FFF == 0x20CE]
    expect("one Stauriko", len(indices), 1)
    inputs = []

    def observe(cpu, pc, size, data):
        sp = cpu.reg_read(UC_ARM_REG_SP)
        inputs.append((duel.word(sp), duel.word(sp + 4)))

    pc = duel.addr["DuelAI_ScoreTargetStats"]
    hook = duel.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)
    for mode in (0, 1, 2):
        for cid in (FOSSIL_DIG, 0x0DBF):
            for original in (FOSSIL_DIG, 0x0DBF):
                duel.cpu.mem_write(state, struct.pack("<hH8xh30x", 1, cid, original))
                inputs.clear()
                score = duel.call("DuelAI_ScoreTarget", indices[0], mode, state, 0)
                swap = defense_first or (fossil_only and mode == 1 and original == FOSSIL_DIG)
                expected = (400, 500) if swap else (500, 400)
                expect(f"score inputs {mode}/{cid:#x}/{original:#x}", inputs, [expected])
                bonus = 120000 if bonus_200 else 200000
                expect("Stauriko score", score, 0 if mode == 2 else bonus + expected[0])
    duel.cpu.hook_del(hook)
    saved = bytes(duel.cpu.mem_read(state, 0x2C))
    check_stat_bands(duel, state, indices[0], bonus_200)
    duel.cpu.mem_write(state, saved)


def resolve_fossil(root, rom, files, level, defense_first, fossil_only, bonus_200, priority_stauriko, grown):
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, decks = prepare_encounter(root, files, NARUMI, NARUMI.stem, first=1, seed=deal.seed)
    local = Decision(root, rom, recorder)
    local.decide(decks, deal, local=True)
    count = check_target_list(local, recorder.cards, level)
    expect("Fossil Dig candidates", count, {2: 4, 5: 14, 6: 15}[level])
    # The missing rule above left an empty list. No row may be chosen.
    state = RETURN - 0x800
    local.cpu.mem_write(state, bytes(0x400))
    expect("empty target list", local.call("DuelAI_SelectOneTarget", 1, FOSSIL_DIG, 0, 0, state), 0xFFFFFFFF)
    if fossil_only:
        expect("fixed scoring entry", local.addr["DuelAI_ScoreTarget"], 0x0235DF74)
        expect("priority search moved", local.addr["DuelAI_FindPriorityTarget"], 0x023629E8 + 24)
        start = overlays(rom)["ov005"][1]
        check_ai_score_calls(start, (root / "build/arm9_ov005.bin").read_bytes(), 24)
    check_score_scope(local, state, count, defense_first, fossil_only, bonus_200)
    if grown:
        check_conditional_growth(root)
    check_conditional_priority(local, grown)
    if count == 4:
        check_priority_targets(local, state, grown)
    if level == 6:
        check_priority_lists(local, state, priority_stauriko)
    ai = Decision(root, rom, recorder)
    ai.decide(decks, deal._replace(targets=count))
    selected = check_fossil_resolution(ai, level, level == 2 and (defense_first or fossil_only),
                                       bonus_200, priority_stauriko, grown)
    print(f"{root} OK: 44967, {count} targets through level {level}, 0x{selected:04X} to hand, deck 34 to 33")


def check_target_counts(duel, targets):
    """Probe synthetic candidates after the local control, outside the automatic decision."""
    card = RETURN - 0x100
    for cid, count in ((FOSSIL_DIG, targets), (0x205A, 0)):
        duel.cpu.mem_write(card, struct.pack("<HBB32x", cid, 1, 11))
        for param in (0, 1, 2, 15, 16, 16383):
            duel.trace.clear()
            result = duel.call(TARGET_RULE, card, 0, param, limit=8000000)
            expect("target comparison", duel.trace, [("targets", count, max(1, param))])
            expect("target predicate", result, int(count >= max(1, param)))
    duel.cpu.mem_write(card, struct.pack("<HBB32x", 0x2054, 1, 11))  # Coat of Justice
    expect("no eligible options", duel.call("DuelAI_HasEnoughEffectOptions", card, 0, 0, limit=8000000), 0)


def check_searches(duel, cards):
    """Probe the real hands, then replace one with an alias pair and an empty hand."""
    ids = card_ids.TABLE.unpack(cards["card_intid.bin"])
    props = cards["card_prop.bin"]
    for side, hand in enumerate((DEALS[0].player, DEALS[0].opponent)):
        words = [ids[cid - card_prop.CID_FIRST] for cid in hand]
        levels = [struct.unpack_from("<Q", props, 8 * (word & card_prop.INDEX_MASK))[0] >> 42 & 15
                  for word in words]
        for player in (side, side + 2):
            expect("monster flags", duel.call("Duel_CountHandMonsters", player), sum(w >> 15 for w in words))
            for bound in (-1, 0, 1, 4, 5, 12, 13):
                expect("minimum", duel.call("Duel_CountHandLevelAtLeast", player, bound),
                       sum(level >= bound for level in levels))
                expect("maximum", duel.call("Duel_CountHandLevelUpTo", player, bound),
                       sum(0 < level <= bound for level in levels))
    expect("first duplicate", duel.call("Duel_FindHandName", 2, 0x2130), 2)
    expect("absent", duel.call("Duel_FindHandName", 0, FOSSIL_DIG), 0xFFFFFFFF)
    duel.store(duel.players + 12, 2)
    duel.store(duel.players + 0x124, 0xFFFFCE10)
    duel.store(duel.players + 0x128, 0x2400)
    expect("first alias", duel.call("Duel_FindHandName", 0, 0x2400), 0)
    duel.store(duel.players + 12, 0)
    expect("empty search", duel.call("Duel_FindHandName", 0, 0x2400), 0xFFFFFFFF)
    expect("empty count", duel.call("Duel_CountHandLevelAtLeast", 0, 0), 0)


def check_rules(duel, prefer_jurassic, minimum):
    """Check all four composite lists at both sides of each join."""
    addr = duel.addr
    count = "DuelAI_CountRules"
    get = "DuelAI_GetRule"
    main = addr["gDuelAIMainRules"]
    prefix = addr["gDuelAIPrefixRules"]
    suffix = addr["gDuelAIPhaseSuffix"]
    phase = addr["gDuelAIPhaseRules"]
    for phase_id in (2, 4, 3):
        duel.store(duel.duel + 0x48, phase_id)
        expect("phase-gated list", duel.call(count, 1, suffix, 0), 515 if phase_id == 3 else 0)
    for name, length in (("data_ov005_023919b8", 12), ("data_ov005_02392e4c", 267)):
        for enabled in (0, 1):
            expect("optional list", duel.call(count, 1, addr[name], enabled), enabled * length)
    short = addr["data_ov005_023918e8"]
    tail = addr["data_ov005_02391aa0"]
    for table, sections in (
        (main, ((prefix, 188), (main, 1240))),
        (suffix, ((phase, 487), (suffix, 28))),
        (short, ((short, 6), (addr["data_ov005_023918c0"], 5), (prefix, 188))),
        (tail, ((addr["data_ov005_023918a0"], 4), (tail, 21))),
    ):
        pos = 0
        for start, n in sections:
            for i in (0, n - 1):
                expect("list boundary", duel.call(get, 1, table, pos + i), start + i * 8)
            pos += n
        expect("composite count", duel.call(count, 1, table, 0), pos)
    for cid, callback, row, param in (
        (FOSSIL_DIG, TARGET_RULE, 1208 if prefer_jurassic else 34, minimum),
        (JURASSIC_WORLD, "func_ov005_02314029_unk", 34 if prefer_jurassic else 1208, 0),
        (0x205A, TARGET_RULE, 241, 2),  # Gottoms' Emergency Call
    ):
        rule = duel.call(get, 1, main, 188 + row)
        expect("rule and Thumb callback", (duel.word(rule), duel.word(rule + 4)),
               (param << 18 | 0x3C000 | cid, addr[callback] | 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--grown-hand", action="store_true", help="check the four-byte candidate expansion in mod")
    edit = parser.add_mutually_exclusive_group()
    edit.add_argument("--hand-slots", type=int, choices=(4, 5), help="expect the temporary slot limit")
    edit.add_argument("--prefer-jurassic", action="store_true", help="expect the two main rules exchanged")
    edit.add_argument("--minimum", type=int, default=0, help="expect this Fossil Dig target parameter")
    edit.add_argument("--resolve-fossil", type=int, choices=(2, 5, 6), metavar="LEVEL",
                      help="check the card taken at level limit 2, 5 or 6 with the original AI minimum")
    scoring = parser.add_mutually_exclusive_group()
    scoring.add_argument("--grown-conditional", action="store_true", help="expect Stauriko in a 35-entry conditional list")
    scoring.add_argument("--priority-stauriko", action="store_true", help="expect Stauriko instead of Ptera in the extra list")
    scoring.add_argument("--defense-first", action="store_true", help="expect globally swapped scoring inputs")
    scoring.add_argument("--bonus-200", action="store_true", help="restrict the 200000 bonus to 200 ATK")
    scoring.add_argument("--fossil-only", action="store_true", help="expect the 24-byte Fossil Dig scoring edit")
    parser.add_argument("--fossil-level", type=int, default=6, choices=(5, 6), help="expected maximum deck level")
    args = parser.parse_args()
    if args.grown_conditional and args.resolve_fossil not in (2, 6):
        parser.error("--grown-conditional requires --resolve-fossil 2 or 6")
    if args.priority_stauriko and args.resolve_fossil != 6:
        parser.error("--priority-stauriko requires --resolve-fossil 6")
    if args.bonus_200 and args.resolve_fossil not in (2, 6):
        parser.error("--bonus-200 requires --resolve-fossil 2 or 6")
    if args.fossil_only and args.resolve_fossil not in (2, 6):
        parser.error("--fossil-only requires --resolve-fossil 2 or 6")
    if args.defense_first and args.resolve_fossil not in (2, 6):
        parser.error("--defense-first requires --resolve-fossil 2 or 6")
    if args.resolve_fossil and (args.grown_hand or args.fossil_level != 6):
        parser.error("--resolve-fossil takes its own level and uses the original hand check")
    if not 0 <= args.minimum < 1 << 14:
        parser.error("--minimum must be in 0..16383")
    for root in args.links:
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        if args.grown_hand:
            start = overlays(rom)["ov005"][1]
            check_ai_hand_calls(start, (root / "build/arm9_ov005.bin").read_bytes(), 4)
        files = pac.nitrofs_files(rom)
        if args.resolve_fossil:
            resolve_fossil(root, rom, files, args.resolve_fossil, args.defense_first, args.fossil_only,
                           args.bonus_200, args.priority_stauriko, args.grown_conditional)
            continue
        for deal in DEALS:
            _, recorder, decks = prepare_encounter(root, files, NARUMI, NARUMI.stem, first=1, seed=deal.seed)
            local = Decision(root, rom, recorder)
            local.decide(decks, deal, local=True)
            count = check_target_list(local, recorder.cards, args.fossil_level)
            if deal.targets is not None:
                removed = int(args.fossil_level == 5 and 0x2176 not in deal.opponent)
                expect(f"Fossil Dig targets for seed {deal.seed}", count, deal.targets - removed)
                deal = deal._replace(targets=count)
            if deal.seed == SEED:
                if args.grown_hand:
                    expect("fixed candidate entry", local.addr["DuelAI_TryHandCard"], 0x0234688C)
                    expect("shifted rule list", local.addr["gDuelAIMainRules"], 0x023945E0)
                check_searches(local, recorder.cards)
                check_rules(local, args.prefer_jurassic, args.minimum)
            elif deal.seed == 44967:
                check_target_counts(local, count)
                check_filter_boundaries(local, args.fossil_level)
            ai = Decision(root, rom, recorder)
            ai.decide(decks, deal, prefer_jurassic=args.prefer_jurassic, slots=args.hand_slots,
                      minimum=args.minimum)
        changed = args.hand_slots == 4 or args.prefer_jurassic or args.minimum > 15
        card = "Jurassic World from slot 3" if changed else "Fossil Dig from slot 4"
        paired_count = 15 if args.fossil_level == 6 else 14
        priority = "Jurassic World" if args.prefer_jurassic or args.minimum > paired_count else "Fossil Dig"
        print(f"{root} OK: Narumi activates {card}, local side waits, hand searches and signed levels, "
              f"{priority} first in both hand orders, both single-spell controls, "
              f"Fossil Dig parameter {args.minimum} across six deals, "
              f"ordered deck targets through level {args.fossil_level}", flush=True)


if __name__ == "__main__":
    main()
