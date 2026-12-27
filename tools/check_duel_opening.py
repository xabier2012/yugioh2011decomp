"""Follow the opening draw commands through the first duel clock request.

Run tools/check_duel_opening.py build/eur build/eur/shift-ov003.
"""

import argparse
import struct
from pathlib import Path

import pac
from check_card_tables import FILES, IDS, PROPS
from check_deck_index import expected_deck
from check_display_cells import ARGS, expect
from check_duel_expiry import DuelClock, Setup
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_PC

MODE = Setup(1, 0, 0, False, True, 0)
DECKS = ("rpg001_0_syoki.ydc", "wcs053_sinparadox.ydc")


def shuffled(decks, first, seed):
    """Model the initial random step, then shuffle the turn player's deck first."""
    def draw():
        nonlocal seed
        seed = (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
        return seed >> 16 & 0x7FFF

    draw()
    piles = [[], []]
    for side in (first, 1 - first):
        deck = decks[side]
        count, = struct.unpack_from("<I", deck)
        expect("opening deck count", count, 40)
        pile = piles[side]
        # Neither fixture uses alternate artwork. The source index starts at one.
        for i, cid in enumerate(struct.unpack_from("<40H", deck, 12), 1):
            pile.append(cid | side << 14 | i << 23)
        for n in range(count, 0, -1):
            j = draw() * n >> 15
            pile[n - 1], pile[j] = pile[j], pile[n - 1]
    return seed, piles


class Opening(DuelClock):
    card_buffers = FILES, PROPS, IDS

    def __init__(self, root, cards):
        super().__init__(root)
        files, props, ids = self.card_buffers
        self.call("Card_InitFiles", files)
        for offset, base, name in ((0x38, props, "card_prop.bin"), (0x3C, ids, "card_intid.bin")):
            self.store(files + offset, base)
            self.cpu.mem_write(base, cards[name])
        self.frame = self.addr["func_ov003_02145fc0"]
        self.stage = self.addr["func_ov003_0219d320"]
        self.commands = self.addr["data_ov003_02299b68"]
        self.players = self.addr["gDuelState"]
        self.updates = 0
        self.accesses = []

    def watch(self, cpu, access, addr, size, value, data):
        pc = cpu.reg_read(UC_ARM_REG_PC)
        self.accesses.append((self.updates, pc, size, self.word(addr) if data == "read" else value))

    def observe(self):
        for kind, address, label in ((UC_HOOK_MEM_READ, self.latch, "read"), (UC_HOOK_MEM_WRITE, self.guard, "write")):
            self.cpu.hook_add(kind, self.watch, label, begin=address, end=address + 3)
        # Sample each ARM return, including the four extra calls in fast mode.
        for offset in (0x100, 0x110):
            pc = self.frame + offset
            self.cpu.hook_add(UC_HOOK_CODE, self.after_update, begin=pc, end=pc)

    def hands(self):
        for side in (0, 1):
            base = self.players + 0xB3C * side
            pile, drawn = self.piles[side], self.drawn[side]
            expect("hand and deck counts", (self.word(base + 12), self.word(base + 16)), (drawn, len(pile) - drawn))
            for offset, values in ((0x124, pile[:drawn]), (0x304, pile[drawn:])):
                count = 5 if offset == 0x124 else 40
                actual = list(struct.unpack(f"<{count}I", self.cpu.mem_read(base + offset, count * 4)))
                expect(f"side {side} cards at +{offset:#x}", actual, values + [0] * (count - len(values)))

    def command(self, code, *args):
        fields = struct.unpack("<4H", self.cpu.mem_read(self.commands, 8))
        expect("next command", fields, (code | (self.side if code in (5, 9) else self.first) << 15, *args))

    def draw_step(self, n, events):
        """Check the turn-player-first deal, before any follow-up commands."""
        if n == 0:
            events.append((1, 0, 0, 0))
        if n < 2:
            queue = (2, 1 - n, 1)
        else:
            second = n >= 13
            side = self.first ^ second
            progress = n - (13 if second else 2)
            queue = (int(not second), int(progress != 10), 2 if progress == 10 else 1 + progress % 2)
            if progress % 2:
                index = self.drawn[side]
                slot = self.piles[side][index] >> 23
                self.drawn[side] += 1
                events.append((26, slot * 2 + side, 26 + side, 22 + side + 64 * index))
        return queue

    def turn_step(self, step, events):
        queue = ((1, 0, 1 if self.expired else 2), (0, 0, 0), (1, 0, 0), (0, 1, 1), (0, 0, 1))[step]
        if step in (0, 2):
            self.command(2 if step == 0 else 10, 0, 0, 0)
        if step == 3:
            events.append((5, self.first, 0, 0))
        if step == 4:
            events.append((38, 0, 0, 1))
        return queue

    def after_update(self, cpu, pc, size, data):
        n = self.updates
        self.updates += 1
        expect("duel update", cpu.reg_read(ARGS[0]), 0)
        events = []
        if n < 23:
            queue = self.draw_step(n, events)
        elif self.expired and n < 25:
            if n == 23:
                queue = (1, 0, 2)
                self.command(9, 0, 0, 0)
            else:
                queue = (0, 1, 1)
                events.append((65, 0, 396, 0))
        else:
            step = n - (25 if self.expired else 23)
            queue = self.turn_step(step, events)
        expect(f"queue at update {n}", tuple(self.word(self.queue + i) for i in (8, 12, 16)), queue)
        expect(f"notifications at update {n}", self.events, events)
        self.events.clear()
        guard = self.replacement if self.expired and n >= 23 else 0xFFFF
        expect("request and guard", (self.word(self.latch), self.word(self.guard)), (int(self.expired), guard))
        self.hands()

    def empty_decks(self, decks, side, missing):
        # A failed draw ends the duel before the request can be consumed.
        for i, deck in enumerate(decks):
            if i not in missing:
                self.cpu.mem_write(self.setup + 0x2C + 192 * i, deck)
        self.initialize(side, MODE)
        self.cpu.hook_add(UC_HOOK_MEM_READ, self.watch, "read", begin=self.latch, end=self.latch + 3)
        result = self.addr["data_ov003_02299414"]
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, self.watch, "write", begin=result + 0x30, end=result + 0x37)
        self.events.clear()
        total = 10 if len(missing) == 2 else 20
        winner = 3 if len(missing) == 2 else 2 if side in missing else 1
        flags = [2 if 1 - player in missing else 0 for player in (0, 1)]
        for tick in range(total):
            self.updates = tick
            self.run_arm(self.frame + 0xE8, self.frame + 0x114, limit=2000000)
            expect("empty deck return", self.cpu.reg_read(ARGS[0]), int(tick == total - 1))
            if tick == total - 6:
                expect("queued result", self.word(self.queue + 8), 1)
                self.command(5, winner, *flags)
        expect("empty deck state", tuple(self.word(self.duel + i) for i in (0x30, 0x3C, 0x44, 0x50, 0x70)),
               (1, 1, 0xFFFF, winner, 2))
        expect("duel result", (self.word(result + 0x30), self.word(result + 0x34)), (winner, 2))
        expect("result notifications", self.events[-2:], [(2, winner, 2, 0), (54, 12, 0, 0)])
        # Command 5 and the final stage both write the reason. Neither reads the clock request.
        update = self.addr["func_ov003_0219d470"]
        expect("only result stores", self.accesses, [
            (total - 4, self.addr["func_ov003_021c0e08"] + 0x1B2, 4, 2),
            (total - 1, update + 0x70, 4, winner),
            (total - 1, update + 0x92, 4, 2),
        ])
        return total

    def start_deal(self, decks, side, first, seed, expired, setup):
        for address, deck in zip(("02299140", "02299200"), decks, strict=True):
            self.cpu.mem_write(self.addr["data_ov003_" + address], deck)
        self.store(self.setup, seed)
        self.initialize(side, setup, expire=expired, turn=first)

    def prepare(self, decks, side, *, first, seed, expired, fast, replacement, setup=MODE):
        self.expired = expired
        self.replacement = replacement
        self.first = first
        self.start_deal(decks, side, first, seed, expired, setup)
        final, self.piles = shuffled(decks, self.first, seed)
        self.drawn = [0, 0]
        self.hands()
        expect("post-shuffle seed", self.word(self.duel + 0x28), final)
        expect("initial replacement", self.word(self.duel + 0x40), 0)
        if replacement:
            self.store(self.duel + 0x40, replacement)
        self.store(self.game + 0xF54, int(fast))
        self.events.clear()
        self.observe()

    def play(self, decks, side, *, first, seed, expired, fast=False, replacement=0):
        self.prepare(decks, side, first=first, seed=seed, expired=expired, fast=fast, replacement=replacement)
        total = 30 if expired else 28
        for _ in range(total // (5 if fast else 1)):
            self.run_arm(self.frame + 0xE8, self.frame + 0x114, limit=2000000)
        expect("dispatcher calls", self.updates, total)
        expect("hands", self.drawn, [5, 5])
        if expired:
            command = self.addr["func_ov003_021c18b4"]
            expected = [(23, self.stage + 0xC8, 4, 1), (23, self.stage + 0xD0, 4, replacement),
                        (24, command + 0x28, 4, replacement)]
        else:
            expected = [(tick, self.stage + 0xC8, 4, 0) for tick in (23, 24, 25, 27)]
        expect("flag reads and guard stores", self.accesses, expected)
        expect("duel, phase, stage and step", tuple(self.word(self.duel + i) for i in (0x30, 0x48, 0x74, 0x78)),
               (0, 0, 1, 2))
        return total


def run(root, cards, decks):
    updates = 0
    for side in (0, 1):
        for missing in ({0}, {1}, {0, 1}):
            updates += Opening(root, cards).empty_decks(decks, side, missing)
        for first in (0, 1):
            for seed in (0, 0x12345678):
                for expired, fast in ((False, False), (True, False), (True, True)):
                    updates += Opening(root, cards).play(
                        decks, side, first=first, seed=seed, expired=expired,
                        fast=fast, replacement=2 if fast and seed else 0,
                    )
    print(f"{root} opening OK: 24 deals, 6 empty deck controls, {updates} dispatcher calls")


def read_opening(rom):
    files = pac.nitrofs_files(rom.read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    members = dict(pac.parse_pac(files["Data_arc_pac/deck.pac"]))
    decks = [bytes(expected_deck(members[name])) for name in DECKS]
    return files, cards, decks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="deck and card source, defaults to the first link")
    args = parser.parse_args()
    rom = args.rom or args.links[0] / "yugioh2011_eur.nds"
    _, cards, decks = read_opening(rom)
    for root in args.links:
        run(root, cards, decks)


if __name__ == "__main__":
    main()
