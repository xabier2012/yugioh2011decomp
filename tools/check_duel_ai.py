"""Run Narumi's first hand decision and the same deal under local control.

Use the story deck selector and linked duel updates. Fix the turn and seed,
serve the genre records from NitroFS and observe activation without drawing
the UI. No rule, candidate, draw or action is supplied to the AI.
"""

import argparse
import struct
from pathlib import Path

import card_ids
import card_prop
import pac
from check_deck_redirect import NARUMI, SEED, StoryOpening, prepare_encounter
from check_display_cells import ARGS, expect
from check_shift import overlays
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

FOSSIL_DIG = 0x20A0
JURASSIC_WORLD = 0x1AA7
HANDS = (
    (0x2226, 0x2137, 0x2130, 0x2130, 0x152B),
    (0x2176, 0x1FA2, 0x2030, JURASSIC_WORLD, FOSSIL_DIG, 0x20CD),
)
DRAW = (1, 13, 0, 12)
ANSWER = "func_ov003_0224c28c"


class Decision(StoryOpening):
    # The usual card buffers overlap the AI overlay.
    card_buffers = 0x023A0000, 0x023B0000, 0x023C0000

    def __init__(self, root, rom, recorder):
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
        expect("story cursor", self.cursor - recorder.log, 0x2D1)
        self.cpu.mem_write(recorder.log, bytes(recorder.cpu.mem_read(recorder.log, 0xEFC)))
        self.store(self.game + 0x1C74, recorder.log)
        self.store(self.game + 0x1C78, self.cursor)
        self.trace = []
        for name in ("File_ReadPart", "DuelAI_TryHandCard", "DuelAI_TryCandidate",
                     "DuelAI_EvaluateCandidate", "func_ov003_02269614", ANSWER):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.observe_choice, name, begin=pc, end=pc)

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
        else:
            self.trace.append((name, args))

    def after_update(self, cpu, pc, size, data):
        if self.updates < 28:
            super().after_update(cpu, pc, size, data)
        else:
            self.updates += 1
            expect("duel update", cpu.reg_read(ARGS[0]), 0)

    def advance(self, until):
        events = []
        while self.updates < until:
            self.events.clear()
            self.run_arm(self.frame + 0xE8, self.frame + 0x114, limit=8000000)
            events.extend((self.updates, event) for event in self.events)
        expect("update count", self.updates, until)
        return events

    def check_deal(self):
        for side, expected in enumerate(HANDS):
            base = self.players + side * 0xB3C
            count = self.word(base + 12)
            expect("hand size", count, len(expected))
            actual = tuple(self.word(base + 0x124 + i * 4) & 0x3FFF for i in range(count))
            expect("cards after draw", actual, expected)

    def decide(self, decks, local, limited):
        expect("story controllers", (self.word(self.modes), self.word(self.modes + 4)), (0, 1))
        if local:
            self.store(self.modes + 4, 0)
        self.play(decks, 0, first=1, seed=SEED, expired=False)
        if local:
            expect("local draw prompt", self.advance(31), [(31, (4, 1, 0, 0xFFFFFFFF))])
            self.call(ANSWER, *DRAW)
            events = self.advance(64)
            self.check_deal()
            expect("local main prompt", events[-1], (64, (4, 2, 0, 0)))
            expect("only the supplied draw", self.trace, [(ANSWER, DRAW)])
            return

        events = self.advance(88)
        self.check_deal()
        expect("automatic draw", self.trace, [(ANSWER, DRAW)])
        events += self.advance(89)
        slot = 3 if limited else 4
        cid = HANDS[1][slot]
        choice = (1, 11, slot, 3)
        rules = [FOSSIL_DIG, JURASSIC_WORLD] if limited else [FOSSIL_DIG]
        expect("AI hand choice", self.trace, [
            (ANSWER, DRAW), *(("rule", 1, card, card) for card in rules),
            ("hand", 1, slot), ("evaluate", cid, 2), ("func_ov003_02269614", choice), (ANSWER, choice),
        ])
        end = self.word(self.game + 0x1C78)
        stream = bytes.fromhex("88018688000800") * 3 + bytes.fromhex("8103d700" if limited else "81031701")
        expect("recorded length", end - self.cursor, len(stream))
        expect("recorded action", bytes(self.cpu.mem_read(self.cursor, len(stream))), stream)
        events += self.advance(107)
        expect("no local prompts", [event for _, event in events if event[0] == 4], [])
        notices = [(tick, event) for tick, event in events if event[0] in (72, 34, 51)]
        expect("activation and placement", notices, [
            (92, (72, 1, cid, 1)), (100, (34, 16405, cid, 25)), (104, (51, 1, 10, 1)),
        ] if limited else [
            (95, (72, 1, cid, 1)), (103, (34, 16399, cid, 57)), (107, (51, 1, 7, 1)),
        ])


def check_searches(duel, cards):
    """Probe the real hands, then replace one with an alias pair and an empty hand."""
    ids = card_ids.TABLE.unpack(cards["card_intid.bin"])
    props = cards["card_prop.bin"]
    for side, hand in enumerate(HANDS):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--hand-slots", type=int, choices=(4, 5), help="expect the temporary C edit")
    args = parser.parse_args()
    limited = args.hand_slots == 4
    for root in args.links:
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1)
        local = Decision(root, rom, recorder)
        local.decide(decks, True, limited)
        check_searches(local, recorder.cards)
        Decision(root, rom, recorder).decide(decks, False, limited)
        card = "Jurassic World from slot 3" if limited else "Fossil Dig from slot 4"
        print(f"{root} OK: Narumi activates {card}, local side waits, hand searches and signed levels", flush=True)


if __name__ == "__main__":
    main()
