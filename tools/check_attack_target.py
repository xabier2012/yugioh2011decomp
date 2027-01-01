"""Follow a shop duel from the opening deal through an attack or a pass."""

import argparse
import re
import struct
import time
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, SALIDA, StoryDuel, record_setup
from check_display_cells import ARGS, RETURN, expect
from check_dna_surgery import LAQUARI
from check_duel_ai import ANSWER, Decision
from check_field_value import slot
from check_last_turn import STRIDE, answer_prompt, instance
from check_replay_decks import Slot
from check_shift import (
    AI_TEXT_END,
    AUTO_END,
    GEMINI_END,
    HAND_END,
    HAND_OPTIONS_END,
    destination,
    summon_crossings,
)
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

SKULL, GILA, GUAIBA = 0x0FBE, 0x1488, 0x20CD
BRONTO = 7339
APOCATEQUIL, SKYBLASTER = 0x21B9, 0x1CD8
IMMEDIATE = "DuelAI_RunSummonSearch"
AUTO = "DuelAI_RunAutoSummonSearch"
DOUBLE = "DuelAI_CheckDoubleSummon"
CHAIN = "DuelAI_CheckChainSummoning"
COORDINATOR = "DuelAI_StepSummonSearch"
GEMINI = "DuelAI_StepGeminiSummonSearch"
HAND = "DuelAI_StepHandSummonSearch"
BUILD_OPTIONS = "DuelAI_BuildHandSummonOptions"
CLEAN_OPTIONS = "DuelAI_PruneAlternateSummons"
PREVIEW_MASKS = {"preview-7": 7, "preview-5": 5}
LEVEL_CASES = {"level-5": 5, "level-4": 4}
ALTERNATE_CASES = ("alternate-first", "alternate-last", *PREVIEW_MASKS, *LEVEL_CASES)
DOUBLE_CASES = ("double", "preview-double", "last-copy")
BRONTO_CASES = ("bronto", "skip-bronto", "hand-only", "block-bronto")
SEED = 44967
DECK = Slot.deck(([SKULL] * 20 + [GILA] * 20, [], []))
ATTACKER = "DuelAI_ChooseAttacker"
PLAN = "DuelAI_UpdateAttackPlan"
CHOOSE = "DuelAI_ChooseAttackTarget"
ADVANCE = "DuelAI_AdvanceAttackSearch"
STEP = "DuelAI_StepAttackSearch"
COMPARE_ALL = ("compare", "protops", "cap699", "damage")


class AttackDecision(Decision):
    def observe_choice(self, cpu, pc, size, name):
        # Turn four also visits row 13 of a separate table with a different alignment.
        if name == "DuelAI_RunRule" and cpu.reg_read(ARGS[2]) == self.addr["data_ov005_02391aa0"] + 13 * 8:
            self.trace.append(("secondary rule", 13))
            return
        super().observe_choice(cpu, pc, size, name)


def deal(root, fixed, opponent, *, bronto=False, deck_rom=None, double=False, main=None, player_deck=DECK):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    files = pac.nitrofs_files(rom)
    if bronto or main is not None:
        path = "Data_arc_pac/deck.pac"
        decks = dict(pac.parse_pac(files[path]))
        key = NARUMI.stem.lower() + ".ydc"
        if main is None:
            main = [0x1C33] * 20 + [BRONTO] * 20 if double else [4007] * 35 + [BRONTO] * 5
        decks[key] = decks[key][:8] + struct.pack("<H40H2H", 40, *main, 0, 0)
        files[path] = pac.pack_pac(list(decks.items()))
        if deck_rom:
            rom = deck_rom.read_bytes()
            expect("only the Narumi deck in NitroFS", pac.nitrofs_files(rom) == files, True)
    story = StoryDuel(root, files, extra_archives=("deck",))
    profile = story.addr["gSaveProfile"]
    marker, = struct.unpack_from("<H", player_deck, 12)
    story.cpu.mem_write(profile + 0xEC, struct.pack("<B21sHB3x", 1, b"My Deck", marker, 0) + player_deck)
    story.cpu.mem_write(profile + 0x2438, struct.pack("<I", 1 << 8))
    story.cpu.mem_write(profile + 0x2448, b"Test\0")
    if fixed:
        opponent = opponent._replace(turn_option=0)
    decks = story.select_loaded(opponent, opponent.stem, player_deck)
    recorder, ordered = record_setup(root, story.archives.members["bin2"], story.config, decks, 0, SEED,
                                     from_script=fixed)
    sizes = struct.unpack("<2H", recorder.cpu.mem_read(recorder.log + 0x238, 4))
    m = AttackDecision(root, rom, recorder, extra=0x243 + sum(sizes) - 0x2C8)
    expect("controllers", (m.word(m.modes), m.word(m.modes + 4)), (0, 1))
    m.play(ordered, 0, first=0, seed=SEED, expired=False)
    return m


def thumb_calls(m, start, end, target):
    """Find calls even when a scoring rule has moved or resized the caller."""
    calls = []
    for site in range(start, end - 2, 2):
        pair = m.word(site)
        if pair & 0xF800F800 == 0xF800F000 and destination("thumb_call", site, pair) == m.addr[target]:
            calls.append(site)
    return calls


def plan_calls(m, target):
    return thumb_calls(m, m.addr["DuelAI_StepAttackPlan"], m.addr[PLAN], target)


def check_calls(m, root, *, preview=False):
    options_size = m.addr[CLEAN_OPTIONS] - m.addr[BUILD_OPTIONS]
    delta = m.addr[STEP] - 0x022F2248 - (options_size - 0x200)
    # The selector has one caller in the duel controller and 65 in the AI overlay.
    records = Path("config/eur/arm9/overlays/ov005/relocs.txt").read_text().splitlines()
    growth = {
        HAND_OPTIONS_END: options_size - 0x200,
        GEMINI_END: m.addr["DuelAI_TryHandSummonVariant"] - m.addr[GEMINI] - 0x170,
        HAND_END: m.addr[IMMEDIATE] - m.addr[HAND] - 0x15C,
        AUTO_END: m.addr[COORDINATOR] - m.addr[AUTO] - 0x18,
    }

    def linked(address):
        return address + delta + sum(size for end, size in growth.items() if address >= end)

    for boundary, size in growth.items():
        if not size:
            continue
        start = 0x022C5900
        text = Path("extract/eur/arm9_overlays/ov005.bin").read_bytes()[:AI_TEXT_END - start]
        # The builder itself can change size. Compare its outgoing calls
        # by destination instead of assuming their offsets are fixed.
        builder_calls = []
        for site, target in summon_crossings(start, text, boundary):
            if HAND_OPTIONS_END - 0x200 <= site < HAND_OPTIONS_END and growth[HAND_OPTIONS_END]:
                builder_calls.append(linked(target))
                continue
            moved, expected = linked(site), linked(target)
            if preview and site == 0x02328D44:
                expect("original Double Summon call", target, 0x0230EAE8)
                expected = m.addr["DuelAI_PreviewExtraSummon"]
            pair = m.word(moved)
            expect(f"summon BL at {moved:#x}", pair & 0xF800F800, 0xF800F000)
            expect(f"summon destination at {moved:#x}", destination("thumb_call", moved, pair), expected)
        if builder_calls:
            actual = []
            for pc in range(m.addr[BUILD_OPTIONS], m.addr[CLEAN_OPTIONS] - 2, 2):
                pair = m.word(pc)
                if pair & 0xF800F800 == 0xF800F000:
                    target = destination("thumb_call", pc, pair)
                    if target >= linked(boundary):
                        actual.append(target)
            expect("hand option call targets", sorted(actual), sorted(builder_calls))
    sites = set()
    for line in records:
        if line.endswith("kind:thumb_call to:0x02307a60 module:overlay(5)"):
            site = int(line.split()[0][5:], 16)
            sites.add(linked(site))
    expect("AI attacker calls", len(sites), 65)
    sites.add(m.addr["func_ov003_0226a8c8"] + 0x70)
    for address in sites:
        pair = m.word(address)
        expect(f"attacker BL at {address:#x}", pair & 0xF800F800, 0xF800F000)
        expect(f"attacker at {address:#x}", destination("thumb_call", address, pair), m.addr[ATTACKER])
    for name in ("DuelAI_ListAttackers", "DuelAI_AdjustAttackers", "DuelAI_PreferAttackResult", ADVANCE):
        expect(f"planner calls to {name}", len(plan_calls(m, name)), 3 if name == ADVANCE else 1)
    site = m.addr["func_ov005_02335cb8"] + 0x5C
    expect("attacker list", destination("thumb_call", site, m.word(site)), m.addr["DuelAI_ListAttackers"])
    compare = m.addr["DuelAI_PreferAttackResult"]
    for caller, offset in ((STEP, 0x5E0), ("func_ov005_02371994", 0x100)):
        site = m.addr[caller] + offset
        expect(f"result comparison in {caller}", destination("thumb_call", site, m.word(site)), compare)
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    size, = re.findall(rf"^\s*{compare:08X} ([0-9A-F]{{8}}) \.text\s+DuelAI_PreferAttackResult\s", symbols, re.MULTILINE)
    for helper in ("DuelAI_HasAttackTiePriority", "DuelAI_DamagesMarkedTarget"):
        expect(f"comparator calls to {helper}", len(thumb_calls(m, compare, compare + int(size, 16), helper)), 3)
    site = m.addr[PLAN] + 0xA
    expect("planner step", destination("thumb_call", site, m.word(site)), m.addr["DuelAI_StepAttackPlan"])
    for target, sites in ((PLAN, (0x02306A92, 0x02306ABC)),
                          (CHOOSE, (0x02307B4A,))):
        for site in sites:
            address = linked(site)
            expect(f"{target} at {address:#x}", destination("thumb_call", address, m.word(address)), m.addr[target])
    site = m.addr[ADVANCE] + 0x20
    expect("step call", destination("thumb_call", site, m.word(site)), m.addr[STEP])


def advance(m, until):
    events = []
    while m.updates < until:
        events.extend(m.advance(m.updates + 1, limit=48000000))
        if m.word(m.query + 0x2C) == 3:
            answer_prompt(m, False, window=RETURN - 0x800)
    return events


def card(word):
    return word & 0x3FFF, instance(word)


def target_controls(m, before, pair, minimum_gain, tolerance):
    """Repeat the real forced comparison on copies, changing one input at a time."""
    candidate = RETURN - 0xA00
    current = candidate + 0x30
    prefer = "DuelAI_PreferAttackResult"
    m.cpu.mem_write(0x02000000, before)
    m.cpu.mem_write(candidate, pair[0])
    m.cpu.mem_write(current, pair[1])
    damage_first = 0 < minimum_gain <= 1100
    # Keep Gilasaurus ahead on total score and vary only the hit on Skull Servant.
    for gain in (1, 1099, 1100, 1101, 1102):
        m.store(candidate + 0x10, 300 + gain)
        for force in (0, 1):
            skull = int(force and 0 < minimum_gain <= gain)
            expect(f"damage gain {gain}, force {force}", m.call(prefer, 1, candidate, current, force), skull)
            expect(f"reverse gain {gain}, force {force}", m.call(prefer, 1, current, candidate, force), 1 - skull)
    m.store(candidate + 0x10, 1400)
    expect("normal comparison", m.call(prefer, 1, candidate, current, 0), 0)
    expect("forced comparison", m.call(prefer, 1, candidate, current, 1), int(damage_first))
    expect("reversed defenders", m.call(prefer, 1, current, candidate, 1), int(not damage_first))
    # Keep both real forecasts except for the cost of attacking Gilasaurus.
    # An unfiltered status on Guaiba counts against that attack before damage is compared.
    m.call("DuelAI_SetBattleStatus", current, 1, 14)
    row = m.call("func_ov005_022cc958", 1, 2)
    for cached in (0, 1, 2, 6, 7):
        m.cpu.mem_write(row + 0x26, bytes((7 | cached << 5,)))
        affected = cached == 7 or cached <= tolerance
        for force in (0, 1):
            skull = int(affected or (force and damage_first))
            expect("status comparison", m.call(prefer, 1, candidate, current, force), skull)
            expect("reverse status comparison", m.call(prefer, 1, current, candidate, force), 1 - skull)
    m.call("DuelAI_SetBattleStatus", current, 1, 0)
    m.store(candidate + 0x10, m.word(current + 0x10))
    expect("equal damage keeps the larger total", m.call(prefer, 1, candidate, current, 1), 0)
    m.store(candidate + 0x10, 1400)
    m.store(candidate, (m.word(candidate) & ~14) | (2 << 1))
    expect("lower outcome still loses", m.call(prefer, 1, candidate, current, 1), 0)


def cache_controls(m, before, work, side, tolerance):
    """Read an uncomputed filter twice, including a dirty record and the clamp at six."""
    m.cpu.mem_write(0x02000000, before)
    m.cpu.mem_write(work, bytes(0x30))
    m.call("DuelAI_SetBattleZone", work, side, 2)
    row = m.call("func_ov005_022cc958", side, 2)
    expect("AI record", row, m.addr["data_ov003_0229deac"] + 0x5138 + (side * 5 + 2) * 0x34)
    expect("record zone", m.call("DuelAI_GetRecordZone", row), 2)
    filtered = "DuelAI_GetFilteredBattleStatus"
    for cached in range(7):
        m.call("DuelAI_SetBattleStatus", work, side, 14)
        m.cpu.mem_write(row + 0x26, bytes((6 | side | cached << 5,)))
        expect("cached value", m.call("DuelAI_GetBattleStatusFilter", row), cached)
        expect("filtered status", m.call(filtered, work, side), 0 if cached > tolerance else 14)
        expect("raw status unchanged", m.call("DuelAI_GetBattleStatus", work, side), 14)

    def observe(cpu, pc, size, name):
        calls.append(name)
        expect("record arguments", tuple(cpu.reg_read(reg) for reg in ARGS[:3]), (side, 2, row))
        if name == calculate:
            expect("cleared before calculation", cpu.mem_read(row + 0x26, 1)[0], 6 | side)
            if supplied:
                cpu.reg_write(ARGS[0], supplied.pop(0))
                cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    refresh, calculate = "DuelAI_RefreshBattleRecord", "func_ov005_022dfba8"
    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=m.addr[name], end=m.addr[name])
             for name in (refresh, calculate)]
    try:
        # Use the actual evaluator first. Supply only its return values for the last three cases.
        for dirty, values, resolved in ((False, (), 0), (True, (), 0), (False, (6, 6), 6),
                                        (False, (7,), 6), (False, (1, 2), 2)):
            calls, supplied = [], list(values)
            initial = bytes((0xE6 | side | dirty << 4,))
            m.cpu.mem_write(row + 0x26, initial)
            m.call("DuelAI_SetBattleStatus", work, side, 0)
            expect("zero bypass", m.call(filtered, work, side), 0)
            expect("untouched sentinel", m.cpu.mem_read(row + 0x26, 1), initial)
            expect("no work on zero", calls, [])
            m.call("DuelAI_SetBattleStatus", work, side, 14)
            expected = ([refresh] if dirty else []) + [calculate] * (len(values) or 2)
            for _ in range(2):
                expect("resolved status", m.call(filtered, work, side), 0 if resolved > tolerance else 14)
                expect("refresh and evaluation calls", calls, expected)
                expect("stored filter", m.cpu.mem_read(row + 0x26, 1)[0], 6 | side | resolved << 5)
                expect("prediction retained", m.call("DuelAI_GetBattleStatus", work, side), 14)

        # No field card or no assigned zone must leave even a dirty record untouched.
        calls = []
        m.store(slot(m, side, 2), 0)
        for tag in (0xF6 | side, 0xF0 | side):
            m.cpu.mem_write(row + 0x26, bytes((tag,)))
            expect("no card", m.call("DuelAI_GetBattleStatusFilter", row), 0)
            expect("no refresh", calls, [])
            expect("record untouched", m.cpu.mem_read(row + 0x26, 1)[0], tag)
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)


def search_controls(m, before, tolerance):
    """Distinguish a forced fallback from a live candidate. Keep the two masks separate."""
    work = RETURN - 0xA00
    for force, cursor in ((0, 7), (1, 3)):
        m.cpu.mem_write(0x02000000, before)
        m.cpu.mem_write(work, bytes(0x34))
        status = m.call(STEP, 1, 2, 3 << 14, 0, force, 0, work, limit=48000000)
        expect("search initialized", status, 0xFFFFFFFF)
        expect("legal but excluded", m.cpu.mem_read(work, 4), bytes((8 | cursor, 12, 0, 0)))

    for side in (0, 1):
        cache_controls(m, before, work, side, tolerance)


def controls(m, before, prefer, tolerance):
    # Replay only the search against the snapshot taken before the target prompt.
    out = RETURN - 0x900
    search_controls(m, before, tolerance)
    for mask, force, expected in ((1 << 15, 1, (1, 2)), (1 << 14, 1, (1, 3)),
                                  (3 << 14, 1, (1, 2)), (0, 0, (0, 5))):
        m.cpu.mem_write(0x02000000, before)
        result = m.call(CHOOSE, 1, 2, out, mask, 0, force, 0, limit=48000000)
        zone = m.call("DuelAI_GetBattleZone", out, 0)
        expect(f"excluded {mask:#x}, force {force}", (result, zone), expected)

    # Change only the two CIDs in disposable copies. Preserve instance IDs and field order.
    for left, right, expected in ((SKULL, SKULL, 2 if prefer else 3), (GILA, GILA, 3),
                                  (SKULL, GILA, 2 if prefer else 3)):
        m.cpu.mem_write(0x02000000, before)
        for zone, cid in enumerate((left, right), 2):
            field = slot(m, 0, zone)
            m.store(field, (m.word(field) & ~0x3FFF) | cid)
        result = m.call(CHOOSE, 1, 2, out, 0, 0, 1, 0, limit=48000000)
        expect(f"pair {left}, {right}", (result, m.call("DuelAI_GetBattleZone", out, 0)), (1, expected))


def plan_controls(m, snapshot, passes, *, compare=False):
    """Query copies of the position just before Narumi selects an attacker."""
    plans = []

    def observe(cpu, pc, size, data):
        sp = cpu.reg_read(UC_ARM_REG_SP)
        plan = m.word(sp + 4)
        plans.append(bytes(cpu.mem_read(plan + 0x60, 8)))

    hook = m.cpu.hook_add(UC_HOOK_CODE, observe, begin=m.addr[PLAN], end=m.addr[PLAN])
    for cid, second, mode, option in (
        (GUAIBA, False, 0, 0), (LAQUARI, False, 0, 0), (GUAIBA, True, 0, 0),
        (GUAIBA, False, 1, 0), (GUAIBA, False, 0, 1), (GUAIBA, False, -1, 0),
    ):
        m.cpu.mem_write(0x02000000, snapshot)
        field = slot(m, 1, 2)
        m.store(field, (m.word(field) & ~0x3FFF) | cid)
        if second:
            # Use a distinct synthetic instance beyond the 80 dealt cards.
            other = (40 << 23) | LAQUARI
            m.cpu.mem_write(slot(m, 1, 3), struct.pack("<5I", other, 4, 1, 0, 0))
        plans.clear()
        zone = m.call(ATTACKER, 1, mode, option, limit=48000000)
        expect("planned zone plus one", m.word(m.addr["data_ov003_022c346c"] + 0x30) & 7, 3)
        # The synthetic second attacker forces a resume even though Guaiba still wins.
        cursor = 2 if second and compare else 0
        expected = (cursor, 2, 2, 3) if second else (0, 1, 2, 0)
        expect("planner cursor, count and zones", plans[1][:4], bytes(expected))
        if second:
            expect("compare and accepted flags", plans[1][7] & 3, 3 if compare else 0)
        decline = passes and cid == GUAIBA and mode == 0 and option == 0
        expect(f"attacker {cid}, second {second}, mode {mode}, option {option}", zone, 0xFFFFFFFF if decline else 2)
    m.cpu.hook_del(hook)


def check_pass(m, events, salida):
    tick = 560 if salida else 434
    expect("next draw", events[-1], (tick, (4, 1, 0, 0xFFFFFFFF)))
    expect("turn and side", (m.word(m.duel + 0x40), m.word(m.duel + 0x34), m.word(m.query + 0x74)), (2, 0, 0))
    expect("no attack, damage or destruction", [e for _, e in events if e[0] in (12, 13, 32)], [])
    expect("turn change", [e for _, e in events if e[0] in (5, 6)][-3:],
           [(5, 1, 5, 0), (6, 0, 0, 0), (5, 0, 0, 0)])
    expect("both LP", (m.word(m.players), m.word(m.players + 0xB3C)), (8000, 8000))
    expect("empty graveyard", m.word(m.players + 0x14), 0)
    expect("both defenders", [card(m.word(slot(m, 0, z))) for z in (2, 3)], [(GILA, 48), (SKULL, 24)])
    expect("opposing card", card(m.word(slot(m, 1, 2))), (5503, 31) if salida else (GUAIBA, 63))


def priority_controls(m, snapshot, policy):
    """Use disposable copies of the pre-selection field for the slot-effect cases."""
    out = RETURN - 0xA00
    pool = m.addr["data_ov003_0229d33c"]
    for zones, marked, kind, value, disabled, original in (
        ((), (), 0, 1, False, ()),
        ((2,), (), 0, 1, False, (2,)),
        ((1, 3), (), 0, 1, False, (1, 3)),
        ((1, 2, 3), (), 0, 1, True, (1, 2, 3)),
        ((1, 2, 3), (3,), 0, 1, False, (3, 1, 2)),
        ((1, 2, 3), (2, 3), 0, 1, False, (2, 1, 3)),
        ((1, 2, 3), (3,), 0, 2, False, (1, 2, 3)),
        ((1, 2, 3), (3,), 6, 1, False, (1, 2, 3)),
    ):
        m.cpu.mem_write(0x02000000, snapshot)
        for zone in marked:
            node = 32 + zone
            m.cpu.mem_write(slot(m, 1, zone) + 10, struct.pack("<H", node))
            m.cpu.mem_write(pool + 10 * node, struct.pack("<5H", 0x1BDD, kind, value, 0, 0))
        if disabled:
            flags = slot(m, 1, 2) + 16
            m.store(flags, m.word(flags) | (1 << 26))
        m.cpu.mem_write(out, bytes((0xBD, *zones, 0xBD)))
        result = m.call("DuelAI_AdjustAttackers", 1, len(zones), out + 1)
        expected = original
        if policy == "guaiba" and not disabled and 2 in zones:
            expected = (2, *(z for z in zones if z != 2))
        expect(f"priority {zones}, effects {marked}, kind {kind}, value {value}, disabled {disabled}",
               m.cpu.mem_read(out, len(zones) + 2), bytes((0xBD, *expected, 0xBD)))
        compare_all = len(zones) == 1 or (policy in COMPARE_ALL and len(zones) > 1)
        expect("planner flag", result, int(compare_all))

    # Change only the active side or phase on copies of the three-attacker position.
    state = m.addr["gDuelState"]
    for active, phase in ((0, 3), (1, 2)):
        m.cpu.mem_write(0x02000000, snapshot)
        m.store(state + 0x30B4, active)
        m.store(state + 0x30C8, phase)
        m.cpu.mem_write(out, bytes((1, 2, 3)))
        expect("ordinary comparison outside the active battle", m.call("DuelAI_AdjustAttackers", 1, 3, out), 0)


def tie_controls(m, snapshot, protops, damage_first):
    """Compare equal outcomes and isolate the two tie helpers on disposable field copies."""
    tie = "DuelAI_HasAttackTiePriority"
    marked = "DuelAI_DamagesMarkedTarget"
    prefer = "DuelAI_PreferAttackResult"
    out = RETURN - 0xA00
    current = out + 0x30
    m.cpu.mem_write(0x02000000, snapshot)
    for zone in (1, 2, 3):
        expect(f"priority for zone {zone}", m.call(tie, 1, zone), int(protops and zone == 3))

    # Synthetic field copies exercise the stock flag independently of the physical CID override.
    field = slot(m, 1, 3)
    for cid in (0x19F8, 0x1F49, 0x23FE, 0x1FA0, GUAIBA):
        for enabled in (False, True):
            m.cpu.mem_write(0x02000000, snapshot)
            m.store(field, (m.word(field) & ~0x3FFF) | cid)
            m.store(field + 0x10, (m.word(field + 0x10) & ~(1 << 23)) | (enabled << 23))
            expected = (protops and cid == 0x1FA0) or (enabled and cid in (0x19F8, 0x1F49, 0x23FE))
            expect(f"tie priority {cid}, flag {enabled}", m.call(tie, 1, 3), int(expected))
    m.cpu.mem_write(0x02000000, snapshot)

    # Side 1 attacks Skull Servant in zone 3. Preserve the observed status and zone flags.
    def result(address, zone, outcome, damage, extra):
        m.cpu.mem_write(address, bytes(0x30))
        m.store(address, 1 | (outcome << 1))
        m.store(address + 8, 14)
        m.store(address + 0xC, 3)
        m.store(address + 0x10, damage)
        m.store(address + 0x14, extra)
        m.store(address + 0x20, 0x40000000 | zone)

    result(current, 1, 3, 1400, 600)
    result(out, 2, 3, 1400, 2300)
    m.store(out + 0x1C, 0x20CD0)
    expect("Guaiba over Dino", m.call(prefer, 1, out, current, 0), 1)
    for rank in (1, 2, 3):
        m.call("DuelAI_UpdateAttackerRank", out, rank)
        expect("higher rank blocks Guaiba", m.call(prefer, 1, out, current, 0), 0)
        m.call("DuelAI_SetBattleFlag29", out, 1, 1)
        expect("bit 29 bypasses the rank check", m.call(prefer, 1, out, current, 0), 1)
        m.call("DuelAI_SetBattleFlag29", out, 1, 0)
    m.call("DuelAI_UpdateAttackerRank", out, 0)
    m.store(out + 0x14, 599)
    expect("only Guaiba's extra term reduced", m.call(prefer, 1, out, current, 0), 0)
    result(current, 2, 3, 1400, 2300)
    m.store(current + 0x1C, 0x20CD0)
    result(out, 3, 3, 1500, 600)
    for extra in (699, 700, 701):
        m.store(current + 0x14, extra)
        expect(f"Protops against 1400 + {extra}", m.call(prefer, 1, out, current, 0),
               int(protops or damage_first or extra < 700))
    m.store(current + 0x14, 2300)
    for outcome, expected in ((2, False), (3, protops or damage_first), (4, True)):
        result(out, 3, outcome, 1500, 600)
        expect(f"Protops vs Guaiba, outcome {outcome}", m.call(prefer, 1, out, current, 0), int(expected))
        expect(f"reverse comparison {outcome}", m.call(prefer, 1, current, out, 0), int(not expected))

    # Equal own-side totals. Only the optional final comparison drops the extra term.
    for offset, amount in ((0x24, 1), (0x20, 1 << 8)):
        result(out, 1, 3, 1400, 600)
        result(current, 1, 3, 1400, 600)
        m.store(out + 0x28, 1)
        m.store(current + offset, m.word(current + offset) + amount)
        for option in (0, 1, 2):
            expect(f"ignore extra, field {offset:#x}, option {option}",
                   m.call(prefer, 1, out, current, option), int(bool(option)))
            expect("reverse own-side cost", m.call(prefer, 1, current, out, option), 0)

    # Keep one attacker. The immediate damage preference must not reorder its target search.
    result(out, 1, 3, 1500, 600)
    result(current, 1, 3, 1400, 2300)
    expect("same attacker, different totals", m.call(prefer, 1, out, current, 0), 0)
    result(out, 2, 3, 1500, 600)
    expect("different attackers, same target", m.call(prefer, 1, out, current, 0), int(damage_first))
    expect("reverse damage preference", m.call(prefer, 1, current, out, 0), int(not damage_first))
    m.store(out + 4, 1 << 17)
    expect("affected zones take precedence", m.call(prefer, 1, out, current, 0), 0)

    # Direct attacks with an empty opposing field and cards in hand favor the smaller hit.
    for occupied, hand in ((0, 1), (0, 0), (1, 1)):
        m.cpu.mem_write(0x02000000, snapshot)
        m.store(m.players + 0xC, hand)
        if not occupied:
            m.cpu.mem_write(slot(m, 0, 3), bytes(0x14))
        expect("occupied slots", m.call("Duel_CountOccupiedFieldSlots", 0), occupied)
        for damage in (1699, 1700, 1701):
            result(out, 1, 3, damage, 0)
            result(current, 2, 3, 1700, 0)
            for address in (out, current):
                m.store(address + 8, 0)
                m.store(address + 0xC, 5)
            smaller = hand and not occupied
            expect(f"direct {damage}, occupied {occupied}, hand {hand}", m.call(prefer, 1, out, current, 0),
                   int(damage < 1700 if smaller else damage > 1700))
    m.cpu.mem_write(0x02000000, snapshot)

    for side in (0, 1):
        field = slot(m, 1 - side, 3)
        for marker, damage in ((0, 1), (1, 0), (1, 1), (0x100, -1)):
            m.cpu.mem_write(field + 6, struct.pack("<H", marker))
            m.cpu.mem_write(out, bytes(0x30))
            m.store(out + 0x10 + (1 - side) * 0x14, damage & 0xFFFFFFFF)
            expect(f"marked target {side}, {marker}, {damage}", m.call(marked, side, 3, out),
                   int(bool(marker and damage)))


def preview_terms(m, snapshot):
    """Observe the original forecast before the planner can cap a candidate's extra score."""
    out = RETURN - 0xA00
    bonus = m.addr["func_ov005_022e37e4"] + 0x3F4
    target = m.addr["func_ov005_022eabf8"] + 0x82
    terms = []

    def observe(cpu, pc, size, data):
        if pc == bonus:
            expect("projected card", (cpu.reg_read(ARGS[0]), cpu.reg_read(ARGS[1])), (1, GUAIBA))
        elif pc == target:
            expect("target slot", (cpu.reg_read(ARGS[0]), cpu.reg_read(ARGS[1])), (0, 3))
        else:
            terms.append(cpu.reg_read(ARGS[0]))

    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)
             for pc in (bonus, bonus + 4, target, target + 4)]
    for zone, damage, values in ((2, 1400, [1700, 600]), (3, 1500, [600])):
        m.cpu.mem_write(0x02000000, snapshot)
        terms.clear()
        m.call("DuelAI_PreviewBattle", 1, zone, 3, out, limit=8000000)
        expect("uncapped contributions", terms, values)
        expect("prediction", (m.word(out + 0x10), m.word(out + 0x14)), (damage, sum(values)))
        expect("projected CID", m.word(out + 0x1C) >> 4 & 0x3FFF, GUAIBA if zone == 2 else 0)
    for hook in hooks:
        m.cpu.hook_del(hook)


def check_order(m, policy):
    """Continue the actual deal. Decline to play any cards on turn three."""
    expect("third turn draw", advance(m, 572)[-1], (572, (4, 1, 0, 0xFFFFFFFF)))
    m.call(ANSWER, 0, 13, 0, 12)
    expect("third turn main", advance(m, 608)[-1], (608, (4, 2, 0, 0)))
    m.call("func_ov003_0224c4cc", 5)
    # Extra comparisons in the active side's simulated battles cost nine updates.
    compare = policy in COMPARE_ALL
    protops = policy in ("protops", "cap699", "damage")
    delay = 9 if compare else 0
    expect("fourth turn battle", (828 + delay, (5, 1, 3, 0)) in advance(m, 837 + delay), True)
    snapshot = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    monsters = [(8563, 69), (GUAIBA, 63), (8096, 35)]
    expect("three attackers", [card(m.word(slot(m, 1, z))) for z in range(1, 4)], monsters)
    searches = []
    results = []

    def result(cpu, pc, size, data):
        candidate = cpu.reg_read(ARGS[1])
        current = cpu.reg_read(ARGS[2])
        results.append((m.word(candidate + 0x20) & 7, m.word(current + 0x20) & 7,
                        m.word(candidate) >> 1 & 7, m.word(candidate + 0xC) & 7,
                        m.word(candidate + 0x10), m.word(candidate + 0x14)))

    def observe(cpu, pc, size, data):
        # The seventh argument points to the search at queue + 8. Record the
        # first plan only, before any simulated attacker leaves the list.
        queue = m.word(cpu.reg_read(UC_ARM_REG_SP) + 8) - 8
        cursor, count, *zones, flags = cpu.mem_read(queue, 8)
        if count == 3:
            searches.append((tuple(zones[:count]), cursor, cpu.reg_read(ARGS[1]), flags & 3))

    hook = m.cpu.hook_add(UC_HOOK_CODE, observe, begin=m.addr[ADVANCE], end=m.addr[ADVANCE])
    site, = plan_calls(m, "DuelAI_PreferAttackResult")
    compare_hook = m.cpu.hook_add(UC_HOOK_CODE, result, begin=site, end=site)
    events = advance(m, 839 + delay)
    m.cpu.hook_del(compare_hook)
    m.cpu.hook_del(hook)
    extra = policy != "first" and not protops
    ranked = (2, 1, 3) if policy in ("last", "guaiba") else (1, 2, 3)
    expected = [(ranked, 1, ranked[0], 0)]
    if compare:
        expect("attacker, incumbent, class, target, damage, extra", results[:3], [
            (1, 5, 3, 3, 1400, 600),
            (2, 1, 3, 3, 1400, 699 if policy == "cap699" else 2300),
            (3, 2, 3, 3, 1500, 600),
        ])
        expected = [(ranked, 1, 1, 1), (ranked, 2, 2, 3), (ranked, 3, 3, 3)]
    expect("initial list, cursor, evaluated attacker and flags", searches, expected)
    order = {"first": (1, 2, 3), "last": (2, 3, 1), "guaiba": (2, 1, 3),
             "compare": (2, 1, 3), "protops": (3, 1, 2), "cap699": (3, 1, 2),
             "damage": (3, 1, 2)}[policy]
    expect("selected zone plus one", m.word(m.addr["data_ov003_022c346c"] + 0x30) & 7, order[0] + 1)
    end = 1086 if protops else (1126 if extra else 1078) + delay
    events += advance(m, end)
    expect("end of battle", events[-1], (m.updates, (5, 1, 4, 0)))
    attacks = [(e[1], e[3]) for _, e in events if e[0] == 12]
    expect("declarations and targets", attacks, [
        (1 + 256 * zone, target) for zone, victim in zip(order, (3, 5, 5)) for target in (0xFFFFFFFF, victim)
    ])
    expect("battle damage", [e[1:] for _, e in events if e[0] == 13],
           [(1500 if protops else 1400, 0, 6), (1700, 0, 4), (1700, 0, 4)])
    expect("Skull Servant destroyed", [e for _, e in events if e[0] == 32], [(32, 0, 3, 24)])
    remaining = 2800 if protops else 2900
    expect("both LP", (m.word(m.players), m.word(m.players + 0xB3C)), (remaining, 8000))
    expect("attackers and extra Dino", [card(m.word(slot(m, 1, z))) for z in range(1, 5)],
           [*monsters, (8563, 67) if extra else (0, 0)])
    priority_controls(m, snapshot, policy)
    tie_controls(m, snapshot, policy == "protops", policy == "damage")
    preview_terms(m, snapshot)
    print(f"Turn 4: first plan {ranked}, {len(searches)} evaluated, attacks {order}, "
          f"{remaining} LP, extra Dino: {extra}")


def summon_controls(root, local):
    """Isolate a value gain and exercise the exceptions to the restricted mask."""
    from check_duel_opening import read_opening
    from check_last_turn import STRIDE
    from check_speed_spells import open_ai

    _, cards, _ = read_opening(root / "yugioh2011_eur.nds")
    m = open_ai(root, cards)
    current = m.addr["data_ov003_022c33b4"]
    saved = m.addr["data_ov003_022a2f90"]
    best = RETURN - 0x600
    plan = best + 0x100
    for side in (0, 1):
        cache = m.addr["data_ov003_0229deac"] + 0x25F38 + side * 0x1A0
        head = m.players + side * STRIDE + 0x11A
        node = 100 + side
        # A Frozen Soul effect makes side flag 5 true without stubbing the query.
        m.cpu.mem_write(m.addr["data_ov003_0229d33c"] + 10 * node, struct.pack("<5H", 0x16A1, 0, 1, 0, 0))
        for frozen in (False, True):
            m.cpu.mem_write(head, struct.pack("<H", node if frozen else 0))
            restricted = local and not frozen
            cases = [(n, n, 7700, 4, not restricted or n in (-2, -1)) for n in (-3, -2, -1, 0, 1700)]
            if not frozen:
                cases.extend([
                    (1701, 1700, 7700, 0x84, not local),
                    (1699, 1700, 7700, 0, False),
                    (1700, 1700, 7600, 0x4C, True),
                ])
            for score, previous, lp, flags, accept in cases:
                m.store(cache, 0)
                for ptr, value, other, field in ((current, 4500, lp, score), (best, 2800, 7700, previous)):
                    m.cpu.mem_write(ptr, bytes(0xFC))
                    # Skip the zone search and use a follow-up outside the special card cases.
                    m.cpu.mem_write(ptr + 2, struct.pack("<HHH4xihhh", 0x1000, 0, 1, value, 8000, other, field))
                m.cpu.mem_write(plan, bytes(0x1C))
                m.store(plan + 8, 123)
                m.store(saved + 8, 0)
                expect("shared comparison", m.call("DuelAI_CompareEffectDetails", current, best), flags)
                result = m.call("DuelAI_TrySaveSummonPlan", side, 0, 0, plan, best)
                expect(f"side {side}, Frozen Soul {frozen}, score {score}", result, int(accept))
                expect("stored value", m.word(best + 12), 4500 if accept else 2800)
                expect("stored plan", m.word(saved + 8), 123 if accept else 0)


def check_summon(m, root, summon):
    """Observe the engine's simulation inputs and the caller's mask without changing either."""
    inputs = []
    results = []
    proposals = []
    searches = []
    phases = []
    hand_plan = m.addr["DuelAI_StepHandSummonPlan"]
    simulation = m.addr["DuelAI_StepSummonSimulation"]
    call, = thumb_calls(m, hand_plan, m.addr["DuelAI_StepFieldSummonPlan"], "DuelAI_StepSummonSimulation")
    hand = m.addr[HAND]
    gemini = m.addr[GEMINI]
    selector = "DuelAI_TrySaveSummonPlan"
    hand_call, = thumb_calls(m, hand, m.addr[IMMEDIATE], selector)
    gemini_call, = thumb_calls(m, gemini, m.addr["DuelAI_TryHandSummonVariant"], selector)
    compare = m.addr["DuelAI_CompareEffectDetails"]
    test = m.addr["DuelAI_TrySaveSummonPlan"] + 0x1D4

    def observe(cpu, pc, size, data):
        if pc == simulation:
            if cpu.reg_read(UC_ARM_REG_LR) == call + 5:
                sp = cpu.reg_read(UC_ARM_REG_SP)
                work = m.word(sp + 40)
                if not m.word(work + 4) & 0xFFFF:
                    phases.append((cpu.reg_read(ARGS[2]), m.word(sp + 36)))
        elif pc in (hand, gemini):
            searches.append((m.updates, pc))
        elif pc in (hand_call, gemini_call):
            candidate, plan = (cpu.reg_read(reg) for reg in ARGS[2:4])
            expect("hand proposal", pc, hand_call)
            expect("plan and best", (plan, m.word(cpu.reg_read(UC_ARM_REG_SP))), (candidate + 0x48, candidate + 0x64))
            proposals.append((m.updates, cpu.reg_read(ARGS[1]), m.word(plan) & 0xFF))
        elif pc == compare:
            # Monster counts, simulation value and signed field score.
            inputs.append((m.updates, *(struct.unpack("<2xH8xi4xh", cpu.mem_read(cpu.reg_read(reg), 22))
                                        for reg in ARGS[:2])))
        else:
            results.append((m.updates, cpu.reg_read(ARGS[0]), cpu.reg_read(ARGS[1])))

    sites = (compare, test, hand_call, gemini_call, hand, gemini, simulation)
    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc) for pc in sites]
    short = summon == "phases-2"
    events = advance(m, 227 if short else 402)
    for hook in hooks:
        m.cpu.hook_del(hook)
    exclude = summon == "exclude-guaiba"
    dino = exclude or summon in ("dino", "local-dino")
    expect("field then hand", searches[:2], [(190, gemini), (191, hand)])
    if short or summon == "guaiba":
        expect("hand simulation flags", phases, [(i, 2 if short else 0) for i in (0, 2, 3, 4, 5)])
    if short:
        expect("proposals", proposals, [(191, 0x2173, 0), (194, GUAIBA, 4), (195, 0x1FA2, 5)])
        expect("no score comparisons", (inputs, results), ([], []))
        expect("Dino summon", (227, (26, 65605, 23, 16389)) in events, True)
        expect("Dino", card(m.word(slot(m, 1, 2))), (0x2173, 69))
        # Combat after this summon diverges from melonDS in the isolated update loop.
        print(f"{root} OK: Guaiba proposed, Dino summoned. Check combat in melonDS.")
        return
    expected = [(198, 0x2173, 0), (202, 0x2174, 2), (216, GUAIBA, 4), (221, 0x1FA2, 5)]
    if exclude:
        expected.pop(2)
    expect("source CIDs and hand slots at selector", proposals, expected)
    mask = 0x158 if summon == "local-dino" else 0x15C
    incumbent = (0x8209, 2800, 1700)
    candidate = (0x820A, 4500, 1700)
    expected_inputs = [
        (202, (0x0209, 600, -1400), incumbent),
        (221, (0x8401, 3400, 1500), incumbent if dino else candidate),
    ]
    expected_results = [(202, 0, mask), (221, 0, mask)]
    if not exclude:
        expected_inputs.insert(1, (216, candidate, incumbent))
        expected_results.insert(1, (216, 2 if summon == "dino" else 6, mask))
    expect("simulated summon options", inputs, expected_inputs)
    expect("comparison flags and accepted mask", results, expected_results)
    expect("summon", (253, (26, 65605, 23, 16389) if dino else (26, 65599, 279, 16389)) in events, True)
    expect("attacker", card(m.word(slot(m, 1, 2))), (8563, 69) if dino else (GUAIBA, 63))
    expect("target, damage and destruction", [(t, e) for t, e in events if t >= 338 and e[0] in (12, 13, 32)], [
        (338, (12, 513, 0, 2)), (377, (13, 300, 0, 6)), (400, (32, 0, 2, 48)),
    ])
    expect("player LP", m.word(m.players), 7700)
    print(f"{root} OK: {summon}, {'Dino' if dino else 'Guaiba'} summoned, Gilasaurus destroyed, 7700 LP")


def check_tribute_options(root, fixed):
    """Bracket the level-four cards with Silver Fang and Curse of Dragon on an empty field."""
    m = deal(root, fixed, NARUMI, main=[0x0FCD] * 20 + [0x0FE7] * 20)
    play_to_opponent(m)
    advance(m, 189)
    saved = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    search = m.addr["data_ov003_0229deac"] + 0x25674
    plan = RETURN - 0x980
    for index, cid, physical, level, actions in ((0, 0x0FE7, 69, 3, 0x50), (1, 0x0FCD, 31, 5, 0)):
        expect("control card", card(m.word(m.players + STRIDE + 0x124 + index * 4)), (cid, physical))
        expect("printed level", m.call("Card_GetLevel", cid), level)
        expect("engine actions", m.call("Duel_GetAvailableSummonActions", 1, physical, 1, 0), actions)
    # The AI can consume a matching option even though the engine offers no summon.
    for index, mask, action, option, passed, count in (
        (0, 7, 1, 0, 1, 0),
        (0, 7, 2, 0, 0, 0),
        (1, 7, 1, 0, 0, 1),
        (1, 7, 2, 0, 0, 0),
        (1, 7, 2, 1, 1, 0),
        (1, 7, 2, 2, 0, 1),
        (1, 3, 2, 1, 0, 0),
    ):
        m.cpu.mem_write(0x02000000, saved)
        cid, physical = card(m.word(m.players + STRIDE + 0x124 + index * 4))
        m.store(search + 8, mask)
        m.cpu.mem_write(plan, bytes(0x1C))
        m.store(plan, option << 27)
        result = m.call("DuelAI_PrepareHandSummonAction", 1, cid, physical, action, plan, 0, limit=8000000)
        expect(f"card {cid:#x}, mask {mask}, action {action}, option {option}",
               (result, m.word(plan) >> 24, m.word(plan + 4)), (passed, option << 3 | count, 0))


def check_hand_preview(m, saved, default_mask, minimum=5):
    """Call the single-card preview on copies of the live hand, without supplying simulation results."""
    search = m.addr["data_ov003_0229deac"] + 0x25674
    candidate, plan = RETURN - 0xA00, RETURN - 0x980
    preview = m.addr["DuelAI_PreviewHandSummon"]
    step = m.addr["DuelAI_StepHandSimulation"]
    call, = thumb_calls(m, preview, m.addr[HAND], "DuelAI_StepHandSimulation")
    evaluate = m.addr["DuelAI_EvaluateHandSummonAction"]
    trace, results, flags = [], [], []

    def observe(cpu, pc, size, data):
        if pc == step:
            sp = cpu.reg_read(UC_ARM_REG_SP)
            expect("preview parameters", struct.unpack("<4I", cpu.mem_read(sp, 16)), (plan, 0, 0, 1))
            trace.append((m.word(search + 8) & 31, m.word(search) >> 16, m.word(cpu.reg_read(ARGS[3]))))
        elif pc == evaluate:
            flags.append(m.word(cpu.reg_read(UC_ARM_REG_SP)))
        else:
            results.append(cpu.reg_read(ARGS[0]))

    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc) for pc in (step, evaluate, call + 4)]
    try:
        for index, attack, instance_id in ((0, 1800, 69), (1, 1100, 31)):
            m.cpu.mem_write(0x02000000, saved)
            cid, physical = card(m.word(m.players + STRIDE + 0x124 + index * 4))
            expect("preview instance", physical, instance_id)
            expect("preview level", m.call("Card_GetLevel", cid), 4)
            expect("preview engine actions", m.call("Duel_GetAvailableSummonActions", 1, physical, 1, 0), 0x50)
            for action, mask in ((-1, default_mask), (0, 1), (1, 2), (2, 4), (3, default_mask)):
                m.cpu.mem_write(0x02000000, saved)
                m.cpu.mem_write(candidate, bytes(0x24) + b"guard")
                m.cpu.mem_write(plan, bytes(0x1C))
                m.store(plan, 0x40000000)  # The hand path must clear the Gemini flag.
                before = bytes(m.cpu.mem_read(search, 0x56C))
                trace.clear()
                flags.clear()
                results.clear()
                result = m.call("DuelAI_PreviewHandSummon", 1, index, candidate, action & 0xFFFFFFFF, plan,
                                limit=48000000)
                label = f"hand index {index}, action {action}"
                resume = 3 if minimum == 4 and mask & 4 else 2
                evaluated = resume == 3 or bool(mask & 2)
                retries = 2 if evaluated else 0
                expect(label + " priority", trace, [(mask, 0, 0xFFFFFFFF)] + [(mask, resume, 0x40001)] * retries)
                expect(label + " results", results, [0xFFFFFFFF] * retries + [0])
                expect(label + " return", result, 0)
                expect(label + " flags", flags, [0] * 3 if evaluated else [])
                expect(label + " attack", m.word(candidate + 16), attack if evaluated else 0xFFFFFFFF)
                expect(label + " candidate guard", bytes(m.cpu.mem_read(candidate + 0x24, 5)), b"guard")
                expect(label + " plan", m.word(plan), index | (0xFF0100 if evaluated else 0))
                expect(label + " instance", m.word(plan + 4), instance_id << 4)
                expect(label + " restored search", m.cpu.mem_read(search, len(before)) == before, True)
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)


def check_alternate_tie(m, last, preview_mask=None, minimum=None):
    """Observe the original evaluator and the option passed to each hand simulation."""
    advance(m, 189)
    saved = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    prune = m.addr[CLEAN_OPTIONS]
    collect = m.addr["DuelAI_CollectHandSummonOptions"]
    query, = thumb_calls(m, prune, collect, "DuelAI_GetSummonPriority")
    field = m.addr[GEMINI]
    simulate = m.addr["DuelAI_StepHandSimulation"]
    options = m.addr["data_ov003_0229deac"] + 0x25674 + 0x10
    evaluate = m.addr["DuelAI_EvaluateHandSummonAction"]
    preview = m.addr["DuelAI_PreviewHandSummon"]
    masks, priorities, trials, evaluations = [], [], [], []

    def observe(cpu, pc, size, data):
        if pc in (prune, field):
            masks.append((m.updates, m.word(options)))
        elif pc == query:
            priorities.append((cpu.reg_read(ARGS[1]),))
        elif pc == query + 4:
            priorities[-1] += (cpu.reg_read(ARGS[0]),)
        elif pc == preview:
            raise SystemExit("unexpected isolated preview in the tied hand search")
        elif pc == evaluate:
            pair = cpu.reg_read(ARGS[1]), m.word(cpu.reg_read(UC_ARM_REG_SP))
            if not evaluations or evaluations[-1] != pair:
                evaluations.append(pair)
        else:
            trial = cpu.reg_read(ARGS[1]), m.word(cpu.reg_read(UC_ARM_REG_SP) + 12)
            if not trials or trials[-1] != trial:
                trials.append(trial)

    sites = (prune, field, query, query + 4, simulate, evaluate, preview)
    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc) for pc in sites]
    try:
        events = advance(m, 336 if last else 297)
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)
    mask = 0xD if last else 0x7
    expect("alternate priorities", priorities, [(APOCATEQUIL, 0x40001), (SKYBLASTER, 0x40001)])
    expect("before and after pruning", masks, [(190, 0xF), (190, mask)])
    expect("simulation modes", trials, [(0, 0xFFFFFFFF if last else 0), (1, 0 if last else 0xFFFFFFFF)])
    expect("evaluation masks", evaluations, [(0, 6 if last else 0), (1, 0 if last else 6)])
    expect("summon command", (ANSWER, (1, 11, int(last), 4)) in m.trace, True)
    expect("summoned instance", card(m.word(slot(m, 1, 2))), (SKYBLASTER, 31) if last else (APOCATEQUIL, 69))
    expect("Skyblaster effect", (245, (34, 16389, SKYBLASTER, 31)) in events, last)
    expect("token", card(m.word(slot(m, 1, 3))), (0x0F5F, 83) if last else (0, 0))
    expect("battle", events[-1], (336 if last else 297, (5, 1, 3, 0)))

    if minimum is not None:
        check_hand_preview(m, saved, 7, minimum)
        print(f"hand action 2 OK: minimum level {minimum}, tribute options and engine controls")
    elif preview_mask is not None:
        check_hand_preview(m, saved, preview_mask)
        print(f"single-card preview OK: default mask {preview_mask}, explicit actions 0, 1 and 2")

    # Reuse the pre-search state for the one-pass caller and prepared hand controls.
    m.cpu.mem_write(0x02000000, saved)
    out = RETURN - 0x900
    count = m.call("DuelAI_CollectHandSummonOptions", 1, out, 0, 0, 0xFFFFFFFF, limit=8000000)
    expect("direct collection", (count, m.word(out)), (1, mask))
    player = m.players + STRIDE
    for cids, expected in (
        ((), 0),
        ((0x100C, 0x1DF9), 0x7),
        ((0x1DF9, 0x100C), 0xD),
        ((0x100C, 0x22BD), 0xD),
        ((0x1DF9, 0x100C, 0x1152), 0x35 if last else 0x1D),
    ):
        m.store(player + 12, len(cids))
        for index, cid in enumerate(cids):
            m.store(player + 0x124 + 4 * index, cid)
        m.store(out, (1 << (2 * len(cids))) - 1)
        count = m.call(CLEAN_OPTIONS, 1, out, limit=8000000)
        expect(f"alternate bits for {cids}", (count, m.word(out)), (int(bool(cids)), expected))


def hand_copy_controls(m, last_copy):
    """Use a disposable hand to isolate duplicate handling from card legality."""
    player = m.addr["gDuelState"] + 0xB3C
    options = RETURN - 0xA00
    filter_pc = RETURN - 0xB00
    garnet = 0x22BD
    hand = [0] * 61
    hand[0] = hand[16] = garnet
    hand[59], hand[60] = GUAIBA, SKULL
    m.store(player + 12, len(hand))
    m.cpu.mem_write(player + 0x124, struct.pack("<61I", *hand))
    m.cpu.mem_write(options, b"\xff" * 24)
    m.call("DuelAI_ResetHandSummonOptions", 1, options)
    expect("reset five words", bytes(m.cpu.mem_read(options, 24)), bytes(20) + b"\xff" * 4)

    def answer(cpu, pc, size, value):
        cpu.reg_write(ARGS[0], value)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    replies = {
        m.addr["func_ov005_023802b0"]: 0,
        m.addr["DuelAI_GetSummonActions"]: 0x10,
        m.addr["DuelAI_GetSummonPriority"]: 0,
        m.addr["func_ov005_0234e874"]: 0x10,
        m.addr["func_ov005_022d10cc"]: 0,
        filter_pc: 0x10,
    }
    hooks = [m.cpu.hook_add(UC_HOOK_CODE, answer, value, begin=pc, end=pc) for pc, value in replies.items()]
    try:
        # The last in-range slot contributes bits 118 and 119. Slot 60 is out of range.
        end = 3 << 118
        for index, callback, mask in (
            (0xFFFFFFFF, 0, end | (3 << 32 if last_copy else 3)),
            (0xFFFFFFFF, filter_pc | 1, end | 3),
            (0, 0, 3),
            (16, 0, 0),
        ):
            m.cpu.mem_write(options, bytes(20))
            m.call(BUILD_OPTIONS, 1, options, callback, 0, index, 1)
            expect("hand option pairs", int.from_bytes(m.cpu.mem_read(options, 20), "little"), mask)
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)


def check_double_summon(m, preview, last_copy):
    """Distinguish a preview from activation, resolution and the second Normal Summon."""
    work = m.addr["data_ov003_0229deac"] + 0x25674
    field = m.addr[GEMINI]
    actions = m.addr["DuelAI_GetSummonActions"]
    site, = thumb_calls(m, m.addr[BUILD_OPTIONS], m.addr[CLEAN_OPTIONS], "DuelAI_GetSummonActions")
    options, queries = [], []

    def observe(cpu, pc, size, data):
        if pc == field:
            options.append((m.updates, m.word(work + 0x10), bool(cpu.reg_read(ARGS[1]))))
        elif cpu.reg_read(UC_ARM_REG_LR) == site + 5:
            queries.append((m.updates, cpu.reg_read(ARGS[1]), m.word(cpu.reg_read(UC_ARM_REG_SP))))

    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc) for pc in (field, actions)]
    try:
        events = advance(m, 405)
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)
    # The first and last Garnets occupy slots 0 and 4. Guaiba stays in slot 5.
    garnet = 63 if last_copy else 69
    expect("Garnet hand slot", (ANSWER, (1, 11, 4 if last_copy else 0, 4)) in m.trace, True)
    expected = [(190, 0xF00 if last_copy else 0xC03, False)]
    expected += [(263, 0xC3, True), (307, 0xC3, False)] if preview else [(263, 0, False), (276, 0, False)]
    expect("hand options and filter", options, expected)
    expect("preview instances", [q for q in queries if q[0] == 263],
           [(263, 73 if last_copy else 71, int(preview)), (263, 41, int(preview))])
    expect("ordinary queries", all(not flag for tick, _, flag in queries if tick != 263), True)
    expect("activate from hand", (ANSWER, (1, 11, 0, 3)) in m.trace, preview)
    actions_seen = [(t, e) for t, e in events if e[0] in (34, 51, 56, 72)]
    resolved = [(239, (72, 1, 0x22BD, 1)), (242, (56, 16389, garnet, 0))]
    if preview:
        resolved += [
            (270, (72, 1, 0x1C33, 1)), (278, (34, 16399, 0x1C33, 31)), (282, (51, 1, 7, 1)),
            (332, (72, 1, GUAIBA, 1)), (335, (56, 16391, 41, 0)),
        ]
    expect("spell and summons", actions_seen, resolved)
    expect("battle", (399 if preview else 308, (5, 1, 3, 0)) in events, True)
    expect("Garnet", card(m.word(slot(m, 1, 2))), (0x22BD, garnet))
    expect("Guaiba", card(m.word(slot(m, 1, 3))), (GUAIBA, 41) if preview else (0, 0))
    expect("spent Normal Summon", m.call("Duel_CountRemainingNormalSummons", 1), 0)
    expect("no third summon", m.call("Duel_GetAvailableSummonActions", 1, 71, 1, 0), 0)
    if preview:
        # Intercept the search only after observing the unmodified duel sequence.
        entry = m.addr[IMMEDIATE]
        filters = []

        def capture(cpu, pc, size, data):
            filters.append(cpu.reg_read(ARGS[2]))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        hook = m.cpu.hook_add(UC_HOOK_CODE, capture, begin=entry, end=entry)
        try:
            for cid in (0x1D20, 0x1C33):
                m.store(RETURN - 0xA00, cid | 1 << 16)
                m.call("DuelAI_PreviewExtraSummon", 1, RETURN - 0xA00, 0, 0xFFFFFFFF)
        finally:
            m.cpu.hook_del(hook)
        expect("Chain Summoning has no filter", filters[0], 0)
        expect("Double Summon filter", bool(filters[1]), True)


def extra_summon_controls(m, minimum):
    """Run both linked rules with controlled slot effects, summon count and search result."""
    candidate = RETURN - 0xA00
    active = m.addr["gDuelState"] + 0x30B4
    state = m.addr["data_ov003_022c3dd8"] + 0x1A0
    double = m.addr[DOUBLE]
    chain = m.addr[CHAIN]
    row = m.addr["gDuelAIMainRules"] + 796 * 8
    last = m.addr["data_ov005_02392e4c"] + 0x850
    for ptr, cid, rule in ((row, 0x1C33, double), (last, 0x1D20, chain)):
        expect("extra summon row", (m.word(ptr) & 0x3FFF, m.word(ptr + 4)), (cid, rule | 1))
    expect("Chain Summoning delegation", thumb_calls(m, chain, chain + 0x1C, DOUBLE), [chain + 0x12])
    expect("own effect call", thumb_calls(m, double, double + 0x68, "func_ov005_02311188"), [double + 0x26])
    effect = m.addr["Duel_HasSlotEffect"]
    count = m.addr["Duel_CountRemainingNormalSummons"]
    auto = m.addr[AUTO]
    queries = []

    def answer(cpu, pc, size, data):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        if pc == effect:
            expect("effect slot", args[:2], (1, 11))
            queries.append(args[2])
            result = args[2] == blocked
        elif pc == count:
            expect("remaining side", args[0], 1)
            queries.append("count")
            result = remaining
        else:
            expect("search arguments", args, (1, 0, 0, 0xFFFFFFFF))
            queries.append("search")
            result = 1
        cpu.reg_write(ARGS[0], int(result))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    hooks = [m.cpu.hook_add(UC_HOOK_CODE, answer, begin=pc, end=pc) for pc in (effect, count, auto)]
    try:
        # This machine is discarded after the controls. Keep the adjacent bits set.
        for rule, cid, effects in ((DOUBLE, 0x1C33, [0x1D20, 0x1C33]), (CHAIN, 0x1D20, [0x1D20])):
            m.store(candidate, cid | 1 << 16)
            m.store(active, 1)
            blocked = remaining = 0
            for value in (-1, minimum - 1, minimum, 511):
                m.store(state, 0xFFC00FFF | (value & 0x3FF) << 12)
                queries.clear()
                allowed = value >= minimum
                expect("signed threshold", m.call(rule, candidate, 0, 0), int(allowed))
                expect("rule queries", queries, effects + ["count"] + (["search"] if allowed else []))
            remaining = 1
            queries.clear()
            expect("normal summon left", m.call(rule, candidate, 0, 0), 0)
            expect("stop after count", queries, effects + ["count"])
            remaining = 0
            for index, blocked in enumerate(effects):
                queries.clear()
                expect("active effect", m.call(rule, candidate, 0, 0), 0)
                expect("effect veto", queries, effects[:index + 1])
        m.store(active, 0)
        queries.clear()
        expect("opponent's turn", m.call(CHAIN, candidate, 0, 0), 0)
        expect("no delegation", queries, [])
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)


def check_immediate(m, hand_only, minimum):
    """Observe Double Summon after the normal turn search has summoned Bronto."""
    work = m.addr["data_ov003_0229deac"] + 0x25674
    context = m.addr["data_ov003_022c40ac"] + 0x64
    auto = m.addr[AUTO]
    caller = m.addr[DOUBLE]
    site, = thumb_calls(m, caller, caller + 0x68, AUTO)
    simulate = m.addr["DuelAI_StepFieldSummonPlan"]
    field = m.addr[GEMINI]
    hand = m.addr[HAND]
    init = m.addr["DuelAI_InitSummonSearch"]
    probes, simulations, modes, starts = [], [], [], []
    saved = None
    values = []

    def snapshot():
        return bytes(m.cpu.mem_read(work, 0x56C)), m.word(context)

    def observe(cpu, pc, size, data):
        nonlocal saved
        if pc == caller:
            values.append((m.updates, (m.word(m.addr["data_ov003_022c3dd8"] + 0x1A0) >> 12) & 0x3FF))
        elif pc == auto:
            expect("automatic query", tuple(cpu.reg_read(reg) for reg in ARGS), (1, 0, 0, 0xFFFFFFFF))
            saved = snapshot()
        elif pc == site + 4:
            expect("restored search and context", snapshot() == saved, True)
            probes.append((m.updates, cpu.reg_read(ARGS[0])))
            saved = None
        elif pc == simulate:
            simulations.append((m.updates, cpu.reg_read(ARGS[1])))
        elif pc == init:
            starts.append((m.updates, cpu.reg_read(ARGS[1]), m.word(cpu.reg_read(UC_ARM_REG_SP))))
        else:
            modes.append((m.updates, pc, cpu.reg_read(ARGS[2])))

    sites = (caller, auto, site + 4, simulate, field, hand, init)
    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc) for pc in sites]
    try:
        events = advance(m, 322)
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)
    expect("Double Summon values", values, [(210, 128), (255, 128), (268, 128)])
    ticks = [] if minimum > 128 else [255, 268]
    expect("automatic actions", starts, [(tick, 0xFFFF, 0xFFFFFFFF) for tick in [190, *ticks]])
    expect("ordinary field step", modes[0], (190, field, 0))
    expect("Bronto summoned", (232, (26, 65605, 23, 16389)) in events, True)
    expect("Double Summon decisions", probes, [(tick, 0) for tick in ticks])
    for tick in ticks:
        expect("immediate field mode", (tick, field, int(hand_only)) in modes, True)
        expect("unchanged hand mode", (tick, hand, 0) in modes, True)
    expect("zone simulations", simulations, [] if hand_only else [(tick, 2) for tick in ticks])
    expect("battle", (300, (5, 1, 3, 0)) in events, True)


def check_immediate_plan(m, hand_only):
    """Ask the immediate caller directly just before the turn-four search."""
    expect("third turn draw", advance(m, 470)[-1], (470, (4, 1, 0, 0xFFFFFFFF)))
    m.call(ANSWER, 0, 13, 0, 12)
    advance(m, 506)
    m.call("func_ov003_0224c4cc", 5)
    advance(m, 571)
    work = m.addr["data_ov003_0229deac"] + 0x25674
    context = m.addr["data_ov003_022c40ac"] + 0x64
    plan = m.addr["data_ov003_022a2f90"]
    output = m.addr["data_ov003_022c33b4"]
    saved = bytes(m.cpu.mem_read(work, 0x56C))
    m.store(context, 0x13572468)
    expect("field candidate", card(m.word(slot(m, 1, 2))), (BRONTO, 73))
    result = m.call(AUTO, 1, 0, 0, 0xFFFFFFFF, limit=48000000)
    expect("direct result", result, int(not hand_only))
    expect("plan index", m.word(plan) & 0xFF, 0xFF if hand_only else 2)
    if not hand_only:
        expect("published score", m.word(output + 0x14) & 0xFFFF, 2300)
    expect("saved context", m.word(context), 0x13572468)
    expect("restored work", m.cpu.mem_read(work, len(saved)) == saved, True)


def summon_stage_controls(m):
    """Check busy requests and the final handoff without running a simulation."""
    base = m.addr["data_ov003_0229deac"]
    work = base + 0x25674
    request = m.addr["data_ov003_02298a28"]
    phase = m.addr["gDuelState"] + 0x30C8
    context = m.addr["data_ov003_022c40ac"] + 0x64
    plan = m.addr["data_ov003_022a2f90"]
    output = m.addr["data_ov003_022c33b4"]
    # A failed availability check could also return zero. Verify that the gate is never reached.
    calls = []
    gate = m.addr["DuelAI_CheckSummonAvailability"]
    hook = m.cpu.hook_add(UC_HOOK_CODE, lambda *args: calls.append(1), begin=gate, end=gate)
    try:
        for busy, active, side, current_phase in ((1, 0, 0, 2), (0, 1, 0, 2), (0, 0, 1, 2), (0, 0, 0, 5)):
            m.store(base, 0)
            m.store(work, 0)
            m.store(work + 12, 0xFFFF1234)
            m.cpu.mem_write(request + 0x14, struct.pack("<H8xH", busy, active))
            m.store(phase, current_phase)
            expect("blocked summon", m.call(COORDINATOR, side), 0)
            expect("clear instance only", m.word(work + 12), 0x1234)
            expect("availability skipped", calls, [])
    finally:
        m.cpu.hook_del(hook)
    snapshot = bytes(range(0xFC))
    m.cpu.mem_write(work + 0x8C, snapshot)
    for index in (-1, 0):
        m.store(work, 3)
        m.store(context, 1)
        m.cpu.mem_write(plan, struct.pack("<b", index))
        m.cpu.mem_write(output, bytes(len(snapshot)))
        expect("plan available", m.call(COORDINATOR, 0), int(index >= 0))
        expect("reset stage and context", (m.word(work), m.word(context)), (0, 0))
        expect("restore best", bytes(m.cpu.mem_read(output, len(snapshot))), snapshot if index >= 0 else bytes(0xFC))


def gemini_calls(m):
    """Check all external callers when the mod link moves the two predicates."""
    for target, sites in (
        ("Duel_CheckGeminiSummonZone", (
            ("func_ov003_021f2bfd_unk", 0x9A), ("func_ov003_021fcde9_unk", 0x8E),
            ("func_ov003_02200be1_unk", 0xC4), ("func_ov003_0220d80d_unk", 0xE0),
            ("func_ov003_0224bc40", 0x556),
        )),
        ("Duel_CanGeminiSummon", (
            ("func_ov003_0224bc40", 0x178), ("func_ov003_0226be00", 0x48),
            ("func_ov005_0230a3c0", 0x40), ("func_ov005_0230a4ac", 0x6CA),
            ("DuelAI_StepSummonSimulation", 0x1D0), ("func_ov005_0237fdfc", 0x15C),
            ("func_ov005_02387315_unk", 0xE4),
        )),
    ):
        for caller, offset in sites:
            site = m.addr[caller] + offset
            pair = m.word(site)
            expect(f"Gemini BL at {site:#x}", pair & 0xF800F800, 0xF800F000)
            expect(f"{target} at {site:#x}", destination("thumb_call", site, pair), m.addr[target])


def gemini_action_controls(m, block):
    """Check legal actions separately from the AI's two candidate searches."""
    modes = m.addr["gDuelControlModes"]
    for side in (0, 1):
        field = slot(m, side, 4)
        control = modes + side * 4
        saved = m.word(control)
        m.store(field + 8, 1)
        for controller in (0, 1, 2, 4):
            m.store(control, controller)
            for cid, flags, valid in (
                (BRONTO, 0, True), (8465, 0, True), (GUAIBA, 0, False),
                (BRONTO, 0x40, False), (BRONTO, 0x1000, False),
            ):
                m.store(field, cid)
                m.store(field + 16, flags)
                case = f"side {side}, controller {controller}, CID {cid}, flags {flags:#x}"
                expect(f"zone {case}", m.call("Duel_CheckGeminiSummonZone", side, 4), int(valid))
                excluded = block and controller == 1 and cid == BRONTO
                expect(f"action {case}", m.call("Duel_CanGeminiSummon", side, 4), int(valid and not excluded))
        # A legal Crusader zone still needs an unused Normal Summon.
        m.store(control, 1)
        m.store(field, 8465)
        m.store(field + 16, 0)
        status = m.players + side * 0xB3C + 0x120
        flags = m.word(status)
        m.store(status, flags | (1 << 20))
        expect("Crusader zone", m.call("Duel_CheckGeminiSummonZone", side, 4), 1)
        expect("summon spent", m.call("Duel_CanGeminiSummon", side, 4), 0)
        m.store(status, flags)
        m.store(control, saved)
        m.store(field, 0)
        m.store(field + 8, 0)
        m.store(field + 16, 0)


def gemini_controls(root, summon):
    """Stop at simulation entry to isolate the field eligibility checks."""
    from check_duel_opening import read_opening
    from check_speed_spells import open_ai
    from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

    _, cards, _ = read_opening(root / "yugioh2011_eur.nds")
    m = open_ai(root, cards)
    gemini_calls(m)
    gemini_action_controls(m, summon == "block-bronto")
    skip = summon == "skip-bronto"
    work = m.addr["data_ov003_0229deac"] + 0x25674
    simulate = m.addr["DuelAI_StepFieldSummonPlan"]
    callback = RETURN - 0x100
    trace = []

    def intercept(cpu, pc, size, data):
        if pc == callback:
            trace.append(("filter", *(cpu.reg_read(reg) for reg in ARGS[:3])))
            cpu.reg_write(ARGS[0], mask)
        else:
            trace.append(("simulate", cpu.reg_read(ARGS[0]), cpu.reg_read(ARGS[1])))
            # Nonzero step leaves the simulation pending for the next update.
            cpu.mem_write(work + 4, struct.pack("<H", 1))
            cpu.reg_write(ARGS[0], 2)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for pc in (callback, simulate):
        m.cpu.hook_add(UC_HOOK_CODE, intercept, begin=pc, end=pc)
    for side in (0, 1):
        # The AI uses a substitute CID for hidden opposing monsters.
        m.store(m.addr["data_ov003_0229deac"], side | side << 16)
        for cid, flags, mode, mask, filtered, entered in (
            (BRONTO, 2, 0, 0x10, not skip, not skip),
            (8465, 2, 0, 0x10, True, True),
            (8465, 2, 0, 0x0F, True, False),
            (8465, 2, 1, 0x10, False, False),
            (8465, 1, 0, 0x10, False, False),
            (GUAIBA, 2, 0, 0x10, False, False),
        ):
            trace.clear()
            m.cpu.mem_write(work, struct.pack("<6xhH", -1, flags))
            m.store(slot(m, side, 4), cid)
            m.store(slot(m, side, 4) + 8, 1)  # Face-up Attack Position on either side.
            expect("visible field CID", m.call("DuelAI_GetFieldCid", side, 4), cid)
            expected = [("filter", side, 4, 0)] if filtered else []
            if entered:
                expected.append(("simulate", side, 4))
            result = m.call(GEMINI, side, callback | 1, mode)
            expect(f"Gemini {side} {cid} {flags} {mode} {mask}", trace, expected)
            expect("pending or exhausted", result, 0 if entered else 0xFFFFFFFF)
            if entered:
                mask = 0
                trace.clear()
                m.call(GEMINI, side, callback | 1, mode)
                expect("resume without refiltering", trace, [("simulate", side, 4)])
        m.store(slot(m, side, 4), 0)
    summon_stage_controls(m)


def check_gemini(m, root, summon):
    """Distinguish the hand summon from the second summon of the same instance."""
    proposals = []
    steps = []
    block = summon == "block-bronto"
    skip = summon != "bronto"
    field_mode = int(summon == "hand-only")
    start = m.addr[COORDINATOR]
    end = m.addr["func_ov005_0230ec04"]
    init, = thumb_calls(m, start, end, "DuelAI_InitSummonSearch")
    field, = thumb_calls(m, start, end, GEMINI)
    hand, = thumb_calls(m, start, end, HAND)
    dispatch = {init: [], field: [], hand: []}
    simulate = m.addr["DuelAI_StepFieldSummonPlan"]
    selector = m.addr["DuelAI_TrySaveSummonPlan"]

    def observe(cpu, pc, size, data):
        if pc in dispatch:
            dispatch[pc].append((m.updates, cpu.reg_read(ARGS[1]), cpu.reg_read(ARGS[2])))
        elif pc == simulate:
            steps.append((m.updates, cpu.reg_read(ARGS[0]), cpu.reg_read(ARGS[1])))
        else:
            plan = cpu.reg_read(ARGS[3])
            proposals.append((m.updates, cpu.reg_read(ARGS[1]), m.word(plan) & 0xFF, bool(m.word(plan) & 0x40000000)))

    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc) for pc in (*dispatch, simulate, selector)]
    try:
        opening = advance(m, 470)
        expect("Bronto summoned from hand", (229, (26, 65609, 215, 16389)) in opening, True)
        expect("Gilasaurus destroyed", (376, (32, 0, 2, 48)) in opening, True)
        expect("first hit", m.word(m.players), 7900)
        expect("third turn draw", opening[-1], (470, (4, 1, 0, 0xFFFFFFFF)))
        m.call(ANSWER, 0, 13, 0, 12)
        expect("third turn main", advance(m, 506)[-1], (506, (4, 2, 0, 0)))
        m.call("func_ov003_0224c4cc", 5)
        battle = advance(m, 860)
    finally:
        for hook in hooks:
            m.cpu.hook_del(hook)
    # Check the stepped caller independently of the synchronous search.
    expect("automatic actions", dispatch[init][0], (190, 0xFFFF, 0))
    expect("first field step", dispatch[field][0], (190, 0, field_mode))
    expect("first hand step", dispatch[hand][0], (191, 0, 0))
    expect("turn four field mode", (572, 0, field_mode) in dispatch[field], True)
    expected = [(198, BRONTO, 3, False)]
    if not skip:
        expected.append((574, BRONTO, 2, True))
    expect("hand and field proposals", proposals, expected)
    # A rejected action ends the simulation on entry. The AI retries after combat.
    updates = () if skip else (572, 573, 574)
    if block:
        updates = (572, 596, 743)
    expect("Gemini simulation", steps, [(t, 1, 2) for t in updates])
    expect("same attacker", card(m.word(slot(m, 1, 2))), (BRONTO, 73))
    damage = 1200 if skip else 2000
    expect("second attack", [e for _, e in battle if e[0] in (13, 32)], [(13, damage, 0, 6), (32, 0, 3, 24)])
    expect("LP after Skull Servant", m.word(m.players), 7900 - damage)
    # Another rule can still summon Bronto in Main Phase 2, without a field proposal.
    if block:
        second, main_two = None, 742
    elif skip:
        second, main_two = 751, 740
    else:
        second, main_two = 601, 780
    expect("second summon of instance 73", [(t, e) for t, e in battle if e[0] == 56],
           [] if block else [(second, (56, 16389, 73, 2))])
    expect("Main Phase 2", (main_two, (5, 1, 4, 0)) in battle, True)
    expect("turn five draw", battle[-1][1], (4, 1, 0, 0xFFFFFFFF))
    expect("Bronto flag at next draw", bool(m.word(slot(m, 1, 2) + 16) & 0x1000), not block)
    print(f"{root} OK: Bronto, proposals={len(proposals)}, {damage} damage, {7900 - damage} LP, "
          f"second summon: {second}")


def check(root, prefer, fixed, passes, salida, attack_order=None, target_damage=False, summon=None, deck_rom=None,
          tolerance=0):
    if summon in ALTERNATE_CASES:
        last = summon == "alternate-last"
        main = [APOCATEQUIL] * 20 + [SKYBLASTER] * 20
        m = deal(root, fixed, NARUMI, main=main, deck_rom=deck_rom)
        check_calls(m, root)
        play_to_opponent(m)
        if summon in LEVEL_CASES:
            check_tribute_options(root, fixed)
        check_alternate_tie(m, last, PREVIEW_MASKS.get(summon), LEVEL_CASES.get(summon))
        print(f"{root} OK: {summon}, {'Phantom Skyblaster and token' if last else 'Apocatequil'}")
        return
    if summon in DOUBLE_CASES:
        preview = summon == "preview-double"
        main = [0x1C33] * 15 + [GUAIBA] * 10 + [0x22BD] * 15
        m = deal(root, fixed, NARUMI, main=main, deck_rom=deck_rom)
        check_calls(m, root, preview=preview)
        play_to_opponent(m)
        last_copy = summon == "last-copy"
        check_double_summon(m, preview, last_copy)
        hand_copy_controls(m, last_copy)
        print(f"{root} OK: {summon}, Garnet in slot {4 if last_copy else 0}, "
              f"{1 + int(preview)} Normal Summon(s) before battle")
        return
    bronto = summon in BRONTO_CASES
    immediate = summon in ("immediate", "immediate-hand", "extra-129")
    if bronto:
        gemini_controls(root, summon)
    elif summon and not immediate and summon != "dino":
        summon_controls(root, summon == "local-dino")
    if immediate:
        if fixed:
            raise SystemExit("immediate controls use in-memory decks and a fixed seed")
        minimum = 129 if summon == "extra-129" else 1
        for double in (True, False):
            m = deal(root, False, NARUMI, bronto=True, double=double)
            if double:
                check_calls(m, root)
            play_to_opponent(m)
            if double:
                check_immediate(m, summon == "immediate-hand", minimum)
                extra_summon_controls(m, minimum)
                if minimum == 129:
                    print(f"{root} OK: both thresholds at 129, no immediate search after Bronto")
                    return
            else:
                check_immediate_plan(m, summon == "immediate-hand")
        print(f"{root} OK: {summon}, Double Summon probes, saved search and turn four plan")
        return
    m = deal(root, fixed, SALIDA if salida else NARUMI, bronto=bronto, deck_rom=deck_rom)
    check_calls(m, root)
    play_to_opponent(m)
    if bronto:
        check_gemini(m, root, summon)
        return
    if summon:
        check_summon(m, root, summon)
        return
    check_attack(m, root, prefer, passes, salida, attack_order, target_damage, tolerance)


def play_to_opponent(m):
    expect("draw", m.advance(31), [(31, (4, 1, 0, 0xFFFFFFFF))])
    m.call(ANSWER, 0, 13, 0, 12)
    expect("main", m.advance(67)[-1], (67, (4, 2, 0, 0)))
    # Special Summon Gilasaurus, then Normal Summon Skull Servant.
    for command, tick, prompt in (
        ((11, 0, 2), 73, (4, 7, 48, 0xFFFFFFFF)),
        ((2, 0, 11), 97, (4, 2, 0, 0)),
        ((11, 1, 4), 102, (4, 7, 24, 0xFFFFFFFF)),
        ((3, 0, 11), 123, (4, 2, 0, 0)),
    ):
        m.call(ANSWER, 0, *command)
        expect(f"prompt after {command}", advance(m, tick)[-1], (tick, prompt))
    m.call("func_ov003_0224c4cc", 5)


def check_attack(m, root, prefer, passes, salida, attack_order, target_damage, tolerance):
    if salida:
        check_pass(m, advance(m, 560), True)
        print(f"{root} OK: Salida reached turn 3 without attacking")
        return
    opening = advance(m, 328)
    expect("Guaiba summoned", (253, (26, 65599, 279, 16389)) in opening, True)
    expect("battle phase", (319, (5, 1, 3, 0)) in opening, True)
    expect("candidate", card(m.word(slot(m, 1, 2))), (GUAIBA, 63))
    snapshot = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    choices = []

    def record(cpu, pc, size, name):
        choices.append((name, m.updates, *(cpu.reg_read(reg) for reg in ARGS[:3])))

    hooks = [m.cpu.hook_add(UC_HOOK_CODE, record, name, begin=m.addr[name], end=m.addr[name])
             for name in (ATTACKER, CHOOSE)]
    decision = advance(m, 434 if passes else 330)
    for hook in hooks:
        m.cpu.hook_del(hook)
    expect("attacker query", choices, [(ATTACKER, 329, 1, 0, 0)])
    if passes:
        check_pass(m, opening + decision, False)
        expect("no attack answer", (ANSWER, (1, 2, 0, 0)) in m.trace, False)
        plan_controls(m, snapshot, passes)
        print(f"{root} OK: Guaiba passed, both defenders and 8000 LP on turn 3")
        return
    expect("attack declaration", [(t, e) for t, e in decision if e[0] == 12], [(330, (12, 513, 0, 0xFFFFFFFF))])
    defenders = {2: (GILA, 48), 3: (SKULL, 24)}
    for zone, identity in defenders.items():
        field = slot(m, 0, zone)
        expect(f"defender {zone}", (card(m.word(field)), m.word(field + 8) & 0xFFFF), (identity, 1))
    expect("attacker", card(m.word(slot(m, 1, 2))), (GUAIBA, 63))
    expect("LP before", m.word(m.players), 8000)
    before = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    calls = []
    comparisons = []
    pairs = []
    searches = []
    compare = "DuelAI_PreferAttackResult"

    def forecast(result):
        return (m.word(result) >> 1 & 7, m.word(result + 0xC) & 7,
                m.word(result + 0x10), m.word(result + 0x14))

    def observe(cpu, pc, size, name):
        side, attacker, third, fourth = (cpu.reg_read(reg) for reg in ARGS)
        options = struct.unpack("<III", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 12))
        if name == compare:
            comparisons.append((side, fourth, forecast(attacker), forecast(third)))
            pairs.append((bytes(cpu.mem_read(attacker, 0x30)), bytes(cpu.mem_read(third, 0x30))))
        elif name == STEP:
            searches.append(bytes(cpu.mem_read(options[2], 4)))
        elif name == CHOOSE:
            calls.append((name, side, attacker, fourth, options))
        else:
            calls.append((name, side, attacker, third, (fourth, *options[:2])))

    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=m.addr[name], end=m.addr[name])
             for name in (CHOOSE, ADVANCE, STEP, compare)]
    events = advance(m, 402)
    for hook in hooks:
        m.cpu.hook_del(hook)
    if not prefer:
        expect("cursor, legal, candidates, outcomes", searches, [
            bytes(4), bytes((11, 12, 12, 0)), bytes((4, 12, 12, 4)), bytes((7, 12, 12, 12)),
        ])
        expect("side, option, candidate and incumbent", comparisons,
               [(1, 1, (3, 3, 1400, 2300), (3, 2, 300, 4500))])
    target, damage = (3, 1400) if prefer or 0 < target_damage <= 1100 else (2, 300)
    victim = defenders[target]
    expect("attack and target", [entry[1] for entry in m.trace if entry[0] == ANSWER][-2:],
           [(1, 2, 0, 0), (0, target, 0, 11)])
    expect("defender prompt", calls[0], (CHOOSE, 1, 2, 0, (0, 1, 0)))
    mask = (0x3F ^ (1 << target)) << 12 if prefer else 0
    expect("search arguments", set(calls[1:]), {(ADVANCE, 1, 2, mask, (0, 1, 0))})
    expect("battle", [(t, e) for t, e in events if e[0] in (12, 13, 32)], [
        (338, (12, 513, 0, target)), (377, (13, damage, 0, 6)), (400, (32, 0, target, victim[1])),
    ])
    expect("LP after", (m.word(m.players), m.word(m.players + 0xB3C)), (8000 - damage, 8000))
    expect("graveyard", (m.word(m.players + 0x14), card(m.word(m.players + 0x55C))), (1, victim))
    expect("vacated", m.word(slot(m, 0, target)), 0)
    expect("survivor", card(m.word(slot(m, 0, 5 - target))), defenders[5 - target])
    expect("attacker after", card(m.word(slot(m, 1, 2))), (GUAIBA, 63))
    if attack_order:
        check_order(m, attack_order)
    if not prefer:
        target_controls(m, before, pairs[0], target_damage, tolerance)
    controls(m, before, prefer, tolerance)
    plan_controls(m, snapshot, passes, compare=attack_order in COMPARE_ALL)
    print(f"{root} OK: Guaiba attacked zone {target}, {damage} damage, {8000 - damage} LP")


def play_attack(link, emulator, skull):
    """Check Guaiba, the remaining LP and both defender slots on the fixed English deal."""
    from check_melonds_shop import duel_session, play, start

    # Select Gilasaurus's Special Summon and Attack Position, summon Skull Servant, end the turn.
    steps = iter(((17, 113, 178), (4, 175, 177), (4, 141, 138), (4, 103, 121), (9, 154, 178),
                  (4, 141, 138), (7, 103, 121), (9, 154, 178), (4, 141, 138), (7, 239, 96)))
    pending = next(steps)
    summoned = False
    expected = (0x39C68AFE, 0xB30E17E6, 0x7ACDE3AF) if skull else (0x98FDA62A, 0x62BF1446, 0x7E8FB830)

    def inspect(crc, tap):
        nonlocal pending, summoned
        if pending:
            delay, x, y = pending
            time.sleep(delay)
            tap(x, y)
            pending = next(steps, None)
            return
        if crc((0, 0, 180, 18)) == 0x71D7BD6F:
            summoned = True
        regions = ((6, 151, 35, 162), (113, 301, 141, 329), (147, 301, 173, 329))
        if summoned and tuple(map(crc, regions)) == expected:
            return True

    with duel_session(emulator, link / "yugioh2011_eur.nds", start(link, DECK)) as root:
        play(root, 9, 0, attack=inspect)
    print(f"melonDS OK: Guaiba attacked {'Skull Servant, 6600 LP' if skull else 'Gilasaurus, 7700 LP'}")


def check_defender_tie(root, preferred):
    """Stage tied defenders after the attacker has already been declared."""
    patrician, vampire, helpoemer = 0x139C, 0x1522, 0x1571
    m = deal(root, False, NARUMI)
    check_calls(m, root)
    play_to_opponent(m)
    advance(m, 330)
    expect("declared attacker", card(m.word(slot(m, 1, 2))), (GUAIBA, 63))
    before = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    effect = "Duel_IsFieldEffectMonsterOrGemini"
    hidden = "DuelAI_IsFieldCardHidden"
    out = RETURN - 0x900

    def place(side, zone, cid):
        field = slot(m, side, zone)
        m.store(field, (m.word(field) & ~0x3FFF) | cid)
        row = m.call("func_ov005_022cc958", side, zone)
        m.call("DuelAI_RefreshBattleRecord", side, zone, row)

    def stage(left, right):
        m.cpu.mem_write(0x02000000, before)
        place(1, 2, 4007)  # Blue-Eyes White Dragon
        for zone, cid in enumerate((left, right), 2):
            place(0, zone, cid)
            expect("visible defender", m.call(hidden, 0, zone), 0)
            expect("AI reads CID", m.call("DuelAI_GetFieldCid", 0, zone), cid)
            expect("effect monster", m.call(effect, 0, zone), 1)

    # Hidden cards depend on both side fields. A reveal overrides the perspective.
    field = slot(m, 0, 3)
    flags = m.word(field + 16)
    for sides in (0, 1, 0x10000, 0x10001):
        m.store(m.addr["data_ov003_0229deac"], sides)
        for shown in (False, True):
            m.store(field + 16, (flags & ~0x100) | (shown << 8))
            expect("field visibility", m.call(hidden, 0, 3), int(not shown and sides != 0))
    m.cpu.mem_write(0x02000000, before)
    for cid, expected in ((SKULL, 0), (patrician, 1), (BRONTO, 1)):
        place(0, 3, cid)
        expect("include Gemini", m.call(effect, 0, 3), expected)
    for cid, expected in ((0x1472, 0), (SKULL, 1)):
        m.store(field, (m.word(field) & ~0x3FFF) | cid)
        m.store(field + 16, flags | (1 << 10))
        expect("trap monster flag", m.call("Duel_IsFieldEffectMonster", 0, 3), expected)

    # Exercise both orders and a pair without the preferred monster.
    for left, right in ((patrician, vampire), (vampire, patrician), (helpoemer, vampire), (helpoemer, patrician)):
        stage(left, right)
        result = m.call(CHOOSE, 1, 2, out, 0, 0, 1, 0, limit=48000000)
        expect(f"target for {left:#x}, {right:#x}", (result, m.call("DuelAI_GetBattleZone", out, 0)),
               (1, 3 if right == preferred else 2))

    # An active Patrician gives the opponent the target prompt. Suppress only that effect.
    stage(vampire, patrician)
    copies = "Duel_CountActiveFieldCopies"
    expect("active Patrician", m.call(copies, 0, patrician, 0xFFFFFFFF), 1)
    m.store(field + 16, m.word(field + 16) | (1 << 26))
    expect("inactive Patrician", m.call(copies, 0, patrician, 0xFFFFFFFF), 0)
    pairs = []
    compare = "DuelAI_PreferAttackResult"

    def record(cpu, pc, size, data):
        expect("forced search", cpu.reg_read(ARGS[3]), 1)
        pairs.append(tuple(bytes(cpu.mem_read(cpu.reg_read(r), 0x30)) for r in ARGS[1:3]))

    hook = m.cpu.hook_add(UC_HOOK_CODE, record, begin=m.addr[compare], end=m.addr[compare])
    try:
        events = advance(m, 402)
    finally:
        m.cpu.hook_del(hook)
    expect("one comparison", len(pairs), 1)
    candidate, current = pairs[0]
    expect("only target differs", candidate[:12] + candidate[13:], current[:12] + current[13:])
    expect("target order", (candidate[12], current[12]), (3, 2))
    target = 3 if preferred == patrician else 2
    expect("target answer", [e[1] for e in m.trace if e[0] == ANSWER][-1], (0, target, 0, 11))
    expect("attack, damage and removal", [(t, e) for t, e in events if e[0] in (12, 13, 32)], [
        (338, (12, 513, 0, target)), (377, (13, 1000, 0, 6)), (400, (32, 0, target, 24 if target == 3 else 48)),
    ])
    expect("LP after tie", (m.word(m.players), m.word(m.players + STRIDE)), (7000, 8000))
    expect("vacated", m.word(slot(m, 0, target)), 0)
    expect("survivor", card(m.word(slot(m, 0, 5 - target)))[0], vampire if target == 3 else patrician)

    stage(vampire, patrician)
    m.cpu.mem_write(out, candidate + current)
    for a, b in ((out, out + 0x30), (out + 0x30, out)):
        expect("skip optional tie break", m.call(compare, 1, a, b, 0), 0)
    print(f"{root} OK: staged defender tie, {preferred:#x} in zone {target}, 1000 damage")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--summon", choices=("guaiba", "dino", "local-dino", "exclude-guaiba", "immediate", "immediate-hand",
                                           "extra-129", "phases-2", *DOUBLE_CASES, *BRONTO_CASES, *ALTERNATE_CASES),
                        help="check the summon rule on turn two or four")
    parser.add_argument("--deck-rom", type=Path, help="check the packed Narumi deck from ninja pac")
    choice.add_argument("--defender-tie", choices=("patrician", "vampire"), help="stage equal defender scores in ARM")
    choice.add_argument("--prefer-skull", action="store_true")
    choice.add_argument("--status-tolerance", type=int, choices=range(7), default=0,
                        help="expect this DUEL_AI_STATUS_FILTER_TOLERANCE in the battle filter")
    choice.add_argument("--target-damage", action="store_const", const=1,
                        help="prefer any immediate damage advantage")
    choice.add_argument("--target-min-gain", dest="target_damage", type=int, metavar="N",
                        help="prefer immediate damage from this advantage onward")
    choice.add_argument("--pass-guaiba", action="store_true", help="expect Narumi to decline Guaiba's attack")
    choice.add_argument("--attack-order", choices=("first", "last", "guaiba", *COMPARE_ALL),
                        help="check turn four attack planning")
    choice.add_argument("--salida", action="store_true", help="check the other shop opponent with the same deck")
    parser.add_argument("--fixed-deal", action="store_true", help="require the first turn and seed from story code")
    parser.add_argument("--save", type=Path, help="also create a new private shop save for a manual emulator check")
    parser.add_argument("--melonds", type=Path, help="also check the fixed turn two attack in Windows melonDS 1.1")
    args = parser.parse_args()
    if args.defender_tie:
        if args.fixed_deal or args.melonds or args.save or args.deck_rom:
            parser.error("--defender-tie uses a staged ARM field and the default deal")
        check_defender_tie(args.link, 0x139C if args.defender_tie == "patrician" else 0x1522)
        return
    if args.melonds and (not args.fixed_deal or args.summon or args.attack_order or args.salida or args.pass_guaiba):
        parser.error("--melonds requires --fixed-deal and the turn two attack scenario")
    if args.target_damage is None:
        args.target_damage = 0
    elif not 1 <= args.target_damage <= 0x7FFFFFFF:
        parser.error("target damage gain must fit in a positive signed 32-bit integer")
    packed_cases = BRONTO_CASES + DOUBLE_CASES + ALTERNATE_CASES
    if args.deck_rom and args.summon not in packed_cases:
        parser.error(f"--deck-rom requires --summon with one of {', '.join(packed_cases)}")
    check(args.link, args.prefer_skull, args.fixed_deal, args.pass_guaiba, args.salida, args.attack_order,
          args.target_damage, args.summon, args.deck_rom, args.status_tolerance)
    if args.melonds:
        play_attack(args.link, args.melonds, args.prefer_skull or 0 < args.target_damage <= 1100)
    if args.save:
        from check_melonds_shop import start

        data = start(args.link, DECK, salida=args.salida)
        with args.save.open("xb") as save:
            save.write(data)


if __name__ == "__main__":
    main()
