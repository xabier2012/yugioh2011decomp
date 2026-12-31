"""Follow a shop duel from the opening deal through an attack or a pass."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, SALIDA, StoryDuel, record_setup
from check_display_cells import ARGS, RETURN, expect
from check_dna_surgery import LAQUARI
from check_duel_ai import ANSWER, Decision
from check_field_value import slot
from check_last_turn import answer_prompt, instance
from check_replay_decks import Slot
from check_shift import destination
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP

SKULL, GILA, GUAIBA = 0x0FBE, 0x1488, 0x20CD
SEED = 44967
DECK = Slot.deck(([SKULL] * 20 + [GILA] * 20, [], []))
ATTACKER = "DuelAI_ChooseAttacker"
PLAN = "DuelAI_UpdateAttackPlan"
CHOOSE = "DuelAI_ChooseAttackTarget"
ADVANCE = "DuelAI_AdvanceAttackSearch"
STEP = "DuelAI_StepAttackSearch"


class AttackDecision(Decision):
    def observe_choice(self, cpu, pc, size, name):
        # Turn four also visits row 13 of a separate table with a different alignment.
        if name == "DuelAI_RunRule" and cpu.reg_read(ARGS[2]) == self.addr["data_ov005_02391aa0"] + 13 * 8:
            self.trace.append(("secondary rule", 13))
            return
        super().observe_choice(cpu, pc, size, name)


def deal(root, fixed, opponent):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    story = StoryDuel(root, pac.nitrofs_files(rom), extra_archives=("deck",))
    profile = story.addr["gSaveProfile"]
    story.cpu.mem_write(profile + 0xEC, struct.pack("<B21sHB3x", 1, b"My Deck", SKULL, 0) + DECK)
    story.cpu.mem_write(profile + 0x2438, struct.pack("<I", 1 << 8))
    story.cpu.mem_write(profile + 0x2448, b"Test\0")
    if fixed:
        opponent = opponent._replace(turn_option=0)
    decks = story.select_loaded(opponent, opponent.stem, DECK)
    recorder, ordered = record_setup(root, story.archives.members["bin2"], story.config, decks, 0, SEED,
                                     from_script=fixed)
    sizes = struct.unpack("<2H", recorder.cpu.mem_read(recorder.log + 0x238, 4))
    m = AttackDecision(root, rom, recorder, extra=0x243 + sum(sizes) - 0x2C8)
    expect("controllers", (m.word(m.modes), m.word(m.modes + 4)), (0, 1))
    m.play(ordered, 0, first=0, seed=SEED, expired=False)
    return m


def check_calls(m):
    delta = m.addr[STEP] - 0x022F2248
    # The selector has one caller in the duel controller and 65 in the AI overlay.
    records = Path("config/eur/arm9/overlays/ov005/relocs.txt").read_text().splitlines()
    sites = {int(line.split()[0][5:], 16) + delta for line in records
             if line.endswith("kind:thumb_call to:0x02307a60 module:overlay(5)")}
    expect("AI attacker calls", len(sites), 65)
    sites.add(m.addr["func_ov003_0226a8c8"] + 0x70)
    for address in sites:
        pair = m.word(address)
        expect(f"attacker BL at {address:#x}", pair & 0xF800F800, 0xF800F000)
        expect(f"attacker at {address:#x}", destination("thumb_call", address, pair), m.addr[ATTACKER])
    for caller, offset in (("DuelAI_StepAttackPlan", 0x42), ("func_ov005_02335cb8", 0x5C)):
        site = m.addr[caller] + offset
        expect(f"attacker list in {caller}", destination("thumb_call", site, m.word(site)),
               m.addr["DuelAI_ListAttackers"])
    site = m.addr["DuelAI_StepAttackPlan"] + 0x80
    expect("adjust list", destination("thumb_call", site, m.word(site)), m.addr["DuelAI_AdjustAttackers"])
    site = m.addr[PLAN] + 0xA
    expect("planner step", destination("thumb_call", site, m.word(site)), m.addr["DuelAI_StepAttackPlan"])
    for target, sites in ((PLAN, (0x02306A92, 0x02306ABC)), (ADVANCE, (0x022F3942, 0x022F3A94, 0x022F3B16)),
                          (CHOOSE, (0x02307B4A,))):
        for site in sites:
            address = site + delta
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


def controls(m, before, prefer):
    # Replay only the search against the snapshot taken before the target prompt.
    out = RETURN - 0x900
    for mask, force, expected in ((1 << 15, 1, (1, 2)), (1 << 14, 1, (1, 3)), (0, 0, (0, 5))):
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


def plan_controls(m, snapshot, passes):
    """Query copies of the position just before Narumi selects an attacker."""
    plans = []

    def observe(cpu, pc, size, data):
        sp = cpu.reg_read(UC_ARM_REG_SP)
        plan = m.word(sp + 4)
        plans.append(bytes(cpu.mem_read(plan + 0x60, 4)))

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
        expect("planner cursor, count and zones", plans[1], bytes((0, 2, 2, 3) if second else (0, 1, 2, 0)))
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


def priority_controls(m, snapshot, priority):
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
        if priority and not disabled and 2 in zones:
            expected = (2, *(z for z in zones if z != 2))
        expect(f"priority {zones}, effects {marked}, kind {kind}, value {value}, disabled {disabled}",
               m.cpu.mem_read(out, len(zones) + 2), bytes((0xBD, *expected, 0xBD)))
        expect("planner flag", result, int(len(zones) == 1))


def check_order(m, policy):
    """Continue the actual deal. Decline to play any cards on turn three."""
    expect("third turn draw", advance(m, 572)[-1], (572, (4, 1, 0, 0xFFFFFFFF)))
    m.call(ANSWER, 0, 13, 0, 12)
    expect("third turn main", advance(m, 608)[-1], (608, (4, 2, 0, 0)))
    m.call("func_ov003_0224c4cc", 5)
    expect("fourth turn battle", (828, (5, 1, 3, 0)) in advance(m, 837), True)
    snapshot = bytes(m.cpu.mem_read(0x02000000, 0x400000))
    monsters = [(8563, 69), (GUAIBA, 63), (8096, 35)]
    expect("three attackers", [card(m.word(slot(m, 1, z))) for z in range(1, 4)], monsters)
    plans = []

    def observe(cpu, pc, size, data):
        plan = m.word(cpu.reg_read(UC_ARM_REG_SP) + 4)
        if cpu.mem_read(plan + 0x61, 1)[0] == 3:
            plans.append(tuple(cpu.mem_read(plan + 0x62, 3)))

    hook = m.cpu.hook_add(UC_HOOK_CODE, observe, begin=m.addr[PLAN], end=m.addr[PLAN])
    events = advance(m, 839)
    m.cpu.hook_del(hook)
    extra = policy != "first"
    expect("first plan", plans[0], (2, 1, 3) if extra else (1, 2, 3))
    order = {"first": (1, 2, 3), "last": (2, 3, 1), "guaiba": (2, 1, 3)}[policy]
    expect("selected zone plus one", m.word(m.addr["data_ov003_022c346c"] + 0x30) & 7, order[0] + 1)
    events += advance(m, 1126 if extra else 1078)
    expect("end of battle", events[-1], (m.updates, (5, 1, 4, 0)))
    attacks = [(e[1], e[3]) for _, e in events if e[0] == 12]
    expect("declarations and targets", attacks, [
        (1 + 256 * zone, target) for zone, victim in zip(order, (3, 5, 5)) for target in (0xFFFFFFFF, victim)
    ])
    expect("battle damage", [e[1:] for _, e in events if e[0] == 13],
           [(1400, 0, 6), (1700, 0, 4), (1700, 0, 4)])
    expect("Skull Servant destroyed", [e for _, e in events if e[0] == 32], [(32, 0, 3, 24)])
    expect("both LP", (m.word(m.players), m.word(m.players + 0xB3C)), (2900, 8000))
    expect("attackers and extra Dino", [card(m.word(slot(m, 1, z))) for z in range(1, 5)],
           [*monsters, (8563, 67) if extra else (0, 0)])
    priority_controls(m, snapshot, policy == "guaiba")
    print(f"Turn 4: attacks {order}, 2900 LP, extra Dino: {extra}")


def check(root, prefer, fixed, passes, salida, attack_order=None):
    m = deal(root, fixed, SALIDA if salida else NARUMI)
    check_calls(m)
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

    def observe(cpu, pc, size, name):
        side, attacker, third, fourth = (cpu.reg_read(reg) for reg in ARGS)
        options = struct.unpack("<III", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 12))
        if name == CHOOSE:
            calls.append((name, side, attacker, fourth, options))
        else:
            calls.append((name, side, attacker, third, (fourth, *options[:2])))

    hooks = [m.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=m.addr[name], end=m.addr[name])
             for name in (CHOOSE, ADVANCE)]
    events = advance(m, 402)
    for hook in hooks:
        m.cpu.hook_del(hook)
    target, damage = (3, 1400) if prefer else (2, 300)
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
    controls(m, before, prefer)
    plan_controls(m, snapshot, passes)
    print(f"{root} OK: Guaiba attacked zone {target}, {damage} damage, {8000 - damage} LP")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--prefer-skull", action="store_true")
    choice.add_argument("--pass-guaiba", action="store_true", help="expect Narumi to decline Guaiba's attack")
    choice.add_argument("--attack-order", choices=("first", "last", "guaiba"), help="check turn four priority")
    choice.add_argument("--salida", action="store_true", help="check the other shop opponent with the same deck")
    parser.add_argument("--fixed-deal", action="store_true", help="require the first turn and seed from story code")
    parser.add_argument("--save", type=Path, help="also create a new private shop save for a manual emulator check")
    args = parser.parse_args()
    check(args.link, args.prefer_skull, args.fixed_deal, args.pass_guaiba, args.salida, args.attack_order)
    if args.save:
        from check_melonds_shop import start

        data = start(args.link, DECK, salida=args.salida)
        with args.save.open("xb") as save:
            save.write(data)


if __name__ == "__main__":
    main()
