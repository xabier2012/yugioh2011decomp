"""Run a second-turn Last Turn battle in both directions and to a draw.

    python tools/check_last_turn_battle.py build/eur build/eur/shift-ov003
    python tools/check_last_turn_battle.py build/eur/mod --lp-limit 1500
    python tools/check_last_turn_battle.py build/eur/mod --reverse-discards
    python tools/check_last_turn_battle.py build/eur/mod --no-defender
    python tools/check_last_turn_battle.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --garnet-atk 1800

Use an in-memory deck edit and a starting LP override. Set the trap,
activate it on the next turn and replay the recorded actions.
"""

import argparse
import struct
from pathlib import Path
from typing import NamedTuple

import card_prop
import deck
from check_display_cells import ARGS, expect
from check_last_turn import (
    GATE,
    HANDLER,
    STRIDE,
    answer_prompt,
    boundary_points,
    eligibility,
    instance,
)
from check_replay_actions import START
from check_replay_decks import (
    NAMES,
    Recorder,
    Slot,
    check_log,
    position,
    read_slots,
    restore,
)
from check_replay_turns import LAST_TURN, PROFILE, WINDOW, Turns, check_list, confirm
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC


class BattleCase(NamedTuple):
    row: int
    attack: int
    winner: int
    reason: int
    last_update: int
    action_count: int
    no_defender: bool = False


NO_DEFENDER = BattleCase(3, 200, 2, 6, 290, 38, True)
ATTACKERS = {0: 0x22BD, 3: 0x1DAB, 6: 0x2399}
CASES = (
    BattleCase(0, 1900, 2, 6, 369, 52),
    BattleCase(3, 200, 1, 6, 377, 53),
    BattleCase(6, 1800, 3, 0, 399, 53),
)


def battle_cases(garnet_atk):
    """A tie with Garnet keeps the row 0 inputs, unlike Ranshin's longer draw."""
    garnet, ryko, ranshin = CASES
    if garnet_atk < 1800:
        garnet = ryko._replace(row=0, attack=garnet_atk)
    elif garnet_atk == 1800:
        garnet = BattleCase(0, 1800, 3, 0, 375, 52)
    else:
        garnet = garnet._replace(attack=garnet_atk)
    return garnet, ryko, ranshin


def battle_slots(cards, archives, slots, trap=LAST_TURN, *, fillers=(0x1518, 0x0DE7)):
    cids = card_prop.cids_by_index(cards["card_intid.bin"])
    _, rows = deck.read_decks(archives["Data_arc_pac/deck.pac"], {f"0x{v:04X}" for v in cids})
    indices = {v: i for i, v in enumerate(cids)}
    row = next(r for r in rows if r["name"] == NAMES[1])
    # Put the trap at sorted index 15, with 0x1C76 at 16. The normal
    # shuffle deals the trap first and puts the defender on top of the deck.
    pile = sorted((int(c, 16) for c in row["main"]), key=indices.get)
    expect("three replaced cards", pile[13:16], [0x1C74, 0x1C75, 0x1C76])
    pile[15 - len(fillers):16] = [*fillers, trap]
    row["main"] = [f"0x{v:04X}" for v in pile]
    return [slots[0], Slot(1, row, indices)]


def set_opening():
    """Summon a defender, set slot 7 and end the turn."""
    first = bytes([0x88, 0, 8, 0])
    summon = bytes([0x81, 4, 0x57, 1, 0x83, 11, 0x21])
    set_trap = bytes([0x83, 7, 0xB1, 0x83, 11, 0x71])
    return first * 3 + summon + first + set_trap + first + bytes([0x87, 5, 8, 0]) + first


def trap_opening():
    return set_opening() + bytes([8, 0, 0x88, 1, 0x83, 3, 0x71])


def actions(row, winner, no_defender=False):
    first, second = bytes([0x88, 0, 8, 0]), bytes([8, 0, 0x88, 0])
    if no_defender:
        return (trap_opening() + second * 2 + bytes([9, row, 3, 11, 0x40])
                + second * 3 + bytes([7, 5, 0x88, 0]) + second + bytes([18]))
    selection = second + bytes([0x83, 11, 0x21]) + second + bytes([9, row, 3, 11, 0x40])
    if row == 6:
        after_battle = bytes([6]) + first + bytes([0x88, 0])
    else:
        after_battle = second + bytes([0x88, 0]) * (2 if winner == 1 else 1)
    end = second * 2 + bytes([7, 5, 0x88, 0]) + second + bytes([18])
    return trap_opening() + selection + second * 6 + after_battle + end


class TrapDuel(Turns):
    """Draw a defender, summon it and set the opening trap through the field controller."""

    def __init__(self, root, cards, source, *, replay, life, cid, gate, handler):
        super().__init__(root, cards, source, replay=replay, life=life)
        self.cid, self.gate, self.handler = cid, gate, handler
        self.replay = replay
        self.trap, self.defender = self.piles[1][0], self.piles[1][5]
        expect("opening trap and drawn monster", (self.trap & 0x3FFF, self.defender & 0x3FFF), (self.cid, 0x1C76))
        self.gate_calls = []
        self.changes_of_turn = 0
        self.notices = []
        self.inputs = []
        self.stages = []
        self.registrations = []
        self.genres = cards["card_genre.bin"]
        for name in ("File_ReadPart", self.gate, self.handler, "func_ov003_021d32a0"):
            if name is None:
                continue
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.observe_call, name, begin=pc, end=pc)

    def observe_call(self, cpu, pc, size, name):
        if name == self.gate:
            expect("eligibility caller", cpu.reg_read(UC_ARM_REG_LR), self.addr["Duel_CheckEffectActivation"] + 0x7F)
            self.gate_calls.append(self.updates)
        elif name == self.handler:
            self.stages.append(self.word(self.addr["gDuelEffectDispatch"] + 0x70))
        elif name == "func_ov003_021d32a0":
            args = tuple(cpu.reg_read(r) for r in ARGS[:3])
            if args[0] & 0xFFFF == self.cid:
                self.registrations.append((cpu.reg_read(UC_ARM_REG_LR), args))
        else:
            path, dest, offset, length = (cpu.reg_read(r) for r in ARGS)
            expect("battle file", cpu.mem_read(path, 20), b"bin2/CARD_Genre.bin\0")
            data = self.genres[offset:offset + length]
            expect("genre record", (offset % 8, length, len(data)), (0, 8, 8))
            cpu.mem_write(dest, data)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def check_turn(self):
        self.changes_of_turn += 1
        expect("turn index", self.word(self.duel + 0x40), 1)
        player = self.players + STRIDE
        expect("summoned defender", (self.word(player + 0x5C), self.word(player + 0x6C)),
               (self.defender, 0x410100))
        expect("set trap", (self.word(player + 0xC0), self.word(player + 0xD0)), (self.trap, 0x100000))
        expect("hand size", self.word(player + 12), 4)
        expect("remaining hand", self.cpu.mem_read(player + 0x124, 16), struct.pack("<4I", *self.piles[1][1:5]))

    def respond(self, kind):
        player = self.word(self.query + 0x74)
        self.inputs.append((self.updates, player, kind))
        if self.replay:
            raise SystemExit("unexpected local input on playback")
        if kind == 1:
            self.call("func_ov003_0224c28c", player, 13, 0, 12)
        elif kind == 2:
            if self.updates == 64:
                self.call("func_ov003_0224c28c", player, 11, 5, 4)
            elif self.updates == 89:
                self.call("func_ov003_0224c28c", player, 11, 0, 7)
            else:
                self.call("func_ov003_0224c4cc", 5)
        elif kind == 4:
            self.call("func_ov003_0224c28c", player, 7, 0, 3)
        else:
            expect("field input", kind in (7, 9), True)
            slot = 7 if self.updates == 92 else (2 if player else 4)
            self.call("func_ov003_0224c28c", player, slot, 0, 11)


def check_targets(m, restricted):
    """Probe the callback, dispatcher and counter in a disposable duel before dealing."""
    m.cpu.mem_write(WINDOW, struct.pack("<HBB32x", LAST_TURN, 1, 7))
    for side in (0, 1):
        field = m.players + STRIDE * side + 0x34
        for slot, state in ((2, 1), (3, 0x100), (4, 0), (5, 0)):
            card = m.piles[side][slot]
            m.cpu.mem_write(field + slot * 20, struct.pack("<I4xH10x", card, state))
    for flip in (0, 1):
        m.cpu.mem_write(WINDOW + 6, bytes([flip]))
        owner = 1 ^ flip
        for side in (0, 1):
            for slot in (0, 2, 3, 4, 5):
                allowed = side == owner and (slot == 4 or (slot in (2, 3) and not restricted))
                for name in ("Duel_CheckLastTurnTarget", "Duel_CheckEffectTarget"):
                    expect(f"{name} flip {flip}, side {side}, slot {slot}",
                           m.call(name, WINDOW, side, slot), int(allowed))
        expect("eligible monster count", m.call("Duel_CountEffectTargets", WINDOW), 1 if restricted else 3)
        flags = m.players + STRIDE * owner + 0x44 + 4 * 20
        m.store(flags, 1 << 21)
        expect("raw occupied slot", m.call("Duel_CheckLastTurnTarget", WINDOW, owner, 4), 1)
        expect("dispatcher veto", m.call("Duel_CheckEffectTarget", WINDOW, owner, 4), 0)
        expect("counter veto", m.call("Duel_CountEffectTargets", WINDOW), 0 if restricted else 2)
        m.store(flags, 0)


class Battle(TrapDuel):
    def __init__(self, root, cards, source, case, *, replay, lp=1000):
        super().__init__(root, cards, source, replay=replay, life=(8000, lp),
                         cid=LAST_TURN, gate=GATE, handler=HANDLER)
        self.lp = lp
        self.row, self.attack, self.winner, self.reason, end, self.count, self.no_defender = case
        self.end = end - (10 if self.no_defender else 11) if replay else end
        self.targets = []
        pc = self.addr["Duel_CheckLastTurnTarget"]
        self.cpu.hook_add(UC_HOOK_CODE, self.observe_target, begin=pc, end=pc)
        self.attacker = self.rows[0][self.row]
        expect("attacker CID", self.attacker & 0x3FFF, ATTACKERS[self.row])

    def observe_target(self, cpu, pc, size, data):
        source, side, slot = (cpu.reg_read(r) for r in ARGS[:3])
        expect("target source", self.word(source) & 0xFFFF, LAST_TURN)
        if side == 1 and slot == 2:
            expect("defender field state", self.word(self.players + STRIDE + 0x64) & 0xFFFF, 1)
        self.targets.append((side, slot))

    def check_attack(self):
        for player, slot, card, atk in ((0, 4, self.attacker, self.attack), (1, 2, self.defender, 1800)):
            field = self.players + STRIDE * player + 0x34
            expect("battle monster", self.word(field + 20 * slot), card)
            status = WINDOW + 0x800
            self.call("Duel_GetMonsterStats", player, slot, status)
            expect("current and base ATK", (self.word(status + 16), self.word(status + 24)), (atk, atk))

    def run(self, *, blocked=False, reverse=False):
        transfers = []
        stop = 150 if blocked else self.end
        while self.updates < stop:
            self.step(end=self.updates + 1 == self.end)
            if not self.replay and self.updates == 138:
                expect("trap availability", self.events, [(54, 3, 1, int(not blocked))])
                expect("defender prompt", (self.word(self.query + 0x2C), self.word(self.query + 0x30)), (3, 1))
            if not self.replay and self.word(self.query + 0x2C) == 3:
                answer_prompt(self, self.updates == 138 and not blocked)
            if self.word(self.query + 0x2C) == 21:
                check_list(self, 6, 0)
                if not self.replay:
                    confirm(self, 6, (self.row,))
            for event in list(self.events):
                if event[0] == 4:
                    self.respond(event[1])
                elif event == (6, 0, 0, 0):
                    self.check_turn()
                elif event[0] == 26 and event[2] in (22, 23):
                    transfers.append(event)
                elif event[0] in (12, 13, 32, 63, 2, 75) or event[:3] in ((51, 1, 7), (52, 1, 7)):
                    self.notices.append(event)
                    if event[0] == 12:
                        self.check_attack()
        expect("turn changes", self.changes_of_turn, 1)
        expect("set trap from hand", transfers[:1], [(26, 1 << 18 | instance(self.trap), 23, 15)])
        if blocked:
            expect("no target search", self.targets, [])
            expect("no discards", transfers[1:], [])
            expect(f"unavailable at {self.lp} LP", self.gate_calls, [138, 144])
            expect("no activation", (self.registrations, self.notices, self.stages), ([], [], []))
            expect("Standby Phase", self.events, [(5, 0, 1, 0)])
            expect("trap still set", self.word(self.players + STRIDE + 0xC0), self.trap)
        else:
            # The trap follows the defender in the graveyard when the filter rejects it.
            occupied = 2 if self.no_defender else 1
            hands = (self.piles[0][:6], self.piles[1][1:5])
            order = (1, 0) if reverse else (0, 1)
            expect("hand transfers", transfers[1:], [
                (26, instance(card), 22 + side, 0x401C + side + 64 * (index + side * occupied))
                for side in order for index, card in enumerate(hands[side])
            ])
            self.check_result()

    def check_result(self):
        prompts = [(31, 1, 1), (64, 1, 2), (69, 1, 7), (89, 1, 2), (92, 1, 7), (104, 1, 2),
                   (132, 0, 1), (141, 1, 4)]
        prompts += [(224, 0, 7)] if self.no_defender else [(168, 1, 9), (225, 0, 7)]
        prompts.append((self.end - 26, 0, 2))
        expect("full target search", self.targets, [(p, s) for p in (0, 1) for s in range(11)])
        expect("eligibility tests", self.gate_calls, [131, 135] if self.replay else [138, 143])
        expect("packed request", self.registrations, [
            (self.addr["func_ov003_0224b094"] + 0xC5, (0x80070000 | LAST_TURN, instance(self.trap), 0)),
        ])
        expect("local inputs", self.inputs, [] if self.replay else prompts)
        selection = [] if self.no_defender else [0x7F, 0x7E]
        expect("defender selection", self.stages, [0x80] + selection + [0x7D] + [0x7C] * 11 + [0x7B])
        phases = (0, 1, 2, 5) if self.no_defender else (0, 3, 0, 1, 2, 5)
        expect("phase order", self.phases, [(1, p, 0) for p in (0, 1, 2, 5)] + [(0, p, 0) for p in phases])
        lost = [False, False] if self.no_defender else [self.attack <= 1800, self.attack >= 1800]
        notices = [(75, 1, 7, 1), (51, 1, 7, 1), (52, 1, 7, 1)]
        if not self.no_defender:
            notices += [(12, 0x400, 1, 2), (13, 0, 0, 2 * lost[0] + 512 * lost[1])]
        for player, slot, card in ((0, 4, self.attacker), (1, 2, self.defender)):
            base = self.players + player * STRIDE
            cleared = self.no_defender and player == 1
            expect("surviving monster", self.word(base + 0x34 + 20 * slot), 0 if cleared or lost[player] else card)
            discards = self.piles[1][:5] if player else self.piles[0][:6]
            if cleared:
                discards = [self.defender, *discards]
            grave = base + 0x55C
            for i, discarded in enumerate(discards):
                expect("discard order", self.word(grave + i * 4), discarded)
            next_card = self.word(grave + len(discards) * 4)
            if lost[player]:
                notices.append((32, player, slot, instance(card)))
                expect("battle loss after discards", next_card, card | 0x1C0000)
            else:
                expect("survivor stayed out of graveyard", next_card, 0)
        expect("trap left slot 7", self.word(self.players + STRIDE + 0xC0), 0)
        if self.winner != 3:
            notices.append((63, 2 - self.winner, 6, 0))
        expect("battle and result", self.notices, notices + [(2, self.winner, self.reason, 0)])
        expect("duel result", (self.word(self.result + 0x30), self.word(self.result + 0x34)), (self.winner, self.reason))
        expect("no battle damage", (self.word(self.players), self.word(self.players + STRIDE)), (8000, self.lp))
        position(self, START + len(actions(self.row, self.winner, self.no_defender)) - self.replay, self.count - self.replay)
        if self.replay:
            check_log(self, self.initial)


def record_battle(root, cards, slots, case, *, lp=1000, reverse=False):
    source = Recorder(root, cards)
    expected, offset = source.header(slots, turn=1, profile=PROFILE)
    expect("action start", offset, START)
    m = Battle(root, cards, source, case, replay=False, lp=lp)
    m.run(reverse=reverse)
    stream = actions(m.row, m.winner, m.no_defender)
    struct.pack_into("<HH", expected, 0x220, 8000, lp)
    expected[START:START + len(stream)] = stream
    check_log(m, expected)
    data = bytes(m.cpu.mem_read(m.log, START + len(stream)))
    source.cpu.mem_write(source.log, data)
    source.store(source.config + 0x80, 13)
    restore(source, slots, data)
    Battle(root, cards, source, case, replay=True, lp=lp).run(reverse=reverse)
    return data, m.word(m.duel + 0x40)


def check_limit(root, cards, slots, cases, limit, reverse=False):
    """Exercise the dispatcher first, then let the field controller offer the trap."""
    for first in (0, 1):
        source = Recorder(root, cards)
        source.header(slots, turn=first, profile=PROFILE)
        eligibility(Turns(root, cards, source, replay=False), limit)

    control = None
    for lp in boundary_points(limit):
        if lp > limit:
            source = Recorder(root, cards)
            source.header(slots, turn=1, profile=PROFILE)
            Battle(root, cards, source, cases[0], replay=False, lp=lp).run(blocked=True)
            print(f"{root} {lp} LP: unavailable, trap still set")
            continue
        data, _ = record_battle(root, cards, slots, cases[0], lp=lp, reverse=reverse)
        # With the same shuffle and answers, only the defender's LP may differ.
        fixed = data[:0x222] + data[0x224:]
        if control is None:
            control = fixed
        expect("same header and actions apart from LP", fixed == control, True)
        print(f"{root} {lp} LP: activation, battle and playback")
    for case in cases[1:]:
        record_battle(root, cards, slots, case, lp=limit, reverse=reverse)
    print(f"{root} OK: both turns, signed adjustments, three battles at {limit} LP")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--lp-limit", type=int, help="check the expected source limit and both sides of each boundary")
    parser.add_argument("--reverse-discards", action="store_true", help="expect the trap owner to discard first")
    parser.add_argument("--no-defender", action="store_true", help="expect the edited target filter against Ryko")
    parser.add_argument("--rom", type=Path, help="read the card tables and decks from the PAC build")
    parser.add_argument("--garnet-atk", type=int, default=1900, help="expected ATK of CID 0x22BD in row 0")
    args = parser.parse_args()
    if not 0 <= args.garnet_atk <= 5100 or args.garnet_atk % 10:
        parser.error("--garnet-atk must be a multiple of 10 from 0 to 5100")
    if args.lp_limit is not None and not 2 <= args.lp_limit <= 32766:
        parser.error("the limit and both neighbors must fit positive signed LP halfwords")
    if args.no_defender and (args.lp_limit is not None or args.garnet_atk != 1900):
        parser.error("--no-defender tests Ryko at 1000 LP")
    cases = battle_cases(args.garnet_atk)
    for root in args.links:
        cards, _, archives, slots = read_slots(args.rom or root / "yugioh2011_eur.nds")
        slots = battle_slots(cards, archives, slots)
        source = Recorder(root, cards)
        source.header(slots, turn=1, profile=PROFILE)
        check_targets(Turns(root, cards, source, replay=False), args.no_defender)
        if args.lp_limit is not None:
            check_limit(root, cards, slots, cases, args.lp_limit, args.reverse_discards)
            continue
        source = Recorder(root, cards)
        source.header(slots, turn=1, profile=PROFILE)
        Battle(root, cards, source, cases[0], replay=False, lp=1001).run(blocked=True)
        if args.no_defender:
            record_battle(root, cards, slots, NO_DEFENDER, reverse=args.reverse_discards)
            print(f"{root} OK: Ryko wins without battle, defender cleared before discards, trap blocked at 1001 LP")
            continue
        for case in cases:
            record_battle(root, cards, slots, case, reverse=args.reverse_discards)
        order = "4 then 6" if args.reverse_discards else "6 then 4"
        result = {1: "defender wins", 2: "attacker wins", 3: "draw"}[cases[0].winner]
        print(f"{root} OK: 3 Last Turn battles and replays, {order} discards, "
              f"Garnet {args.garnet_atk} vs 1800: {result}, Ryko loses, Ranshin draws, trap blocked at 1001 LP, "
              "both target sides and veto")


if __name__ == "__main__":
    main()
