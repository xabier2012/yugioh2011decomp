"""Trace 19 routes to the black01 roll and Helio's trade option through the overlay 8 load.

Run with Unicorn 2.1.4 and a linked build, for example
    python tools/check_exchange_entry.py build/eur build/eur/shift-handoff
"""

import argparse
from contextlib import ExitStack
from itertools import product
from pathlib import Path

import fw_font
import lcfont
import pac
import rpg_ws
from check_display_cells import ARGS, expect
from check_exchange_menu import COLLECTION_SIZE, VARIABLE, Trade
from check_exchange_return import FIELD, MENU, ReturnMenu
from check_exchange_save import DOWN, A, B, ExchangeSave
from check_field_reward import edited_dialogue
from check_rpg_paths import RETURN, SOURCE, StoryReplay
from check_shift import overlays
from check_story_dialogue import message
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_SP

LEFT = 32
ROLL_PENDING = 0x2711
FIRST_GATE = 0x27E0
TRADE_AVAILABLE = 0x2730
TRADE_RETURN = 0x272E
QUESTION = "Choose a card."
# The VM stores these parameters before writing the low halfword of each command.
CHOICE = 0x886
GET = 0x901
SET = 0x900
MODE8 = 0xA89
NONE = 0xFFFFFFFF


# Direct calls that set 0x2711. Each row gives the next flag (if any),
# followed by pairs of write call and path argument for command 0x280.
ROLL_SOURCES = {
    "bad02": (None, ((0x5493, 0x26F4),)),
    "crs01": (0x274F, ((0x8654, 0x30C4),)),
    "crs04": (0x274F, ((0x4031, 0x2416),)),
    "crs05": (0x274F, ((0x458A, 0x267A),)),
    "dae02": (0x274C, ((0x43B0, 0x25A0),)),
    "dae03": (0x274C, ((0x6448, 0x2C56),)),
    "lan01": (0x2752, ((0x55A1, 0x293C),)),
    "min01": (0x274E, ((0x4006, 0x2404),)),
    "nbd01": (0x2753, ((0x4503, 0x2658),)),
    "nbd02": (0x2753, ((0x3AA1, 0x234E),)),
    "nbd03": (0x2753, ((0x3D60, 0x2372),)),
    "pop01": (0x2750, ((0x55F8, 0x2B1A),)),
    "por01": (0x2754, ((0x6127, 0x2A0E),)),
    "pss01": (None, ((0x6711, 0x2BA0),)),
    "s_0010": (None, ((0x7C98, 0x2FC4), (0x8143, 0x339E), (0x81A0, 0x33AE))),
    "std01": (0x2755, ((0x4E1D, 0x2978),)),
    "tow04": (0x2751, ((0x6C82, 0x2AC0),)),
}
SEEDS = ((1, 16838, 5758), (3, 17747, 7107))


def check_roll_sources(files):
    sites = {}
    reads = []
    for name, blob in pac.parse_pac(files["Data_arc_pac/RPG_SCRIPT_J.pac"]):
        if name.endswith(".lzws"):
            rows = rpg_ws.variable_calls(rpg_ws.parse(blob).code)
            reads.extend((name, r.call) for r in rows if not r.write and r.key == TRADE_AVAILABLE)
            calls = [r.call for r in rows if r.write and r.key == ROLL_PENDING and r.value == 1]
            if calls:
                sites[name[:-5]] = calls
    expected = {stem: [call for call, _ in rows] for stem, (_, rows) in ROLL_SOURCES.items()}
    expect("direct writes of one to 0x2711", sites, expected)
    expect("direct trade availability reads", reads, [("car02.lzws", 0x3527)])


class TradeRoll(StoryReplay):
    """Carry the story save from each map request to the black01 slot 3 tests."""

    def verify(self, skip_roll=False):
        self.arrivals = []
        for stem in ROLL_SOURCES:
            self.story_requests(stem, False)
        expect("map requests", len(self.arrivals), 19 * 2 * len(SEEDS))
        self.story_requests("black01", False)
        # Read the same flag with another return path and with Helio's path.
        self.cpu.mem_write(self.addr["data_ov031_02198304"] + 0x24, SOURCE.to_bytes(4, "little"))
        self.cpu.mem_write(SOURCE, TRADE_AVAILABLE.to_bytes(4, "little"))
        self.call("Save_SetVariable", TRADE_AVAILABLE, 0, thumb=True)
        for path, value in ((b"data/car01.ws", 0), (b"data/car02.ws", int(skip_roll))):
            self.cpu.mem_write(self.addr["gStorySave"] + 4, path + b"\0")
            self.cpu.mem_write(SOURCE + 0x104, b"\xFF" * 4)
            self.call("StoryCmd_GetVariable", SOURCE)
            expect("visible roll", self.word(SOURCE + 0x104), value)
            expect("stored roll", self.call("Save_GetVariable", TRADE_AVAILABLE, thumb=True), 0)

    def flags(self, expected):
        for key, value in expected.items():
            actual = self.call("Save_GetVariable", key, thumb=True)
            expect(f"{self.branches.label} flag {key:#x}", actual, value)

    def capture_requests(self, stem):
        b = self.branches
        extra, sites = ROLL_SOURCES[stem]
        path = b"data/black01.ws\0"
        for (call, offset), gate, draw in product(sites, (0, 1), SEEDS):
            label = f"{stem} {call:#x}, gate {gate}, seed {draw[0]}"
            flags = {ROLL_PENDING: 0, FIRST_GATE: gate, TRADE_AVAILABLE: 1 - draw[1] % 2}
            if extra is not None:
                flags[extra] = 0
            with self.maps.isolated(), b.case(label, flags):
                b.expect(call, SET, ROLL_PENDING, 1, start=call - 6)
                b.finish()
                flags[ROLL_PENDING] = 1
                if extra is not None:
                    b.expect(call + 9, SET, extra, 1)
                    b.finish()
                    flags[extra] = 1
                expect(label + " path", self.cpu.mem_read(b.base + offset, len(path)), path)
                b.expect(call + (18 if extra is not None else 9), 0x280, offset, 1)
                b.finish()
                expect(label + " request", self.word(self.state + 0x77C), 1)
                expect(label + " destination", self.cpu.mem_read(b.story_save + 4, len(path)), path)
                self.flags(flags)
                saved = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
                self.arrivals.append((label, saved, flags, draw))

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        if stem != "black01":
            self.capture_requests(stem)
            return
        expect("black01 slot 3", [row.target for row in rows if row.slot == 3], [0x4807])
        # Include the no-roll cases and two isolated positive controls.
        for pending, (seed, first, second) in product((0, 1), SEEDS):
            self.call("srand", seed, thumb=True)
            flags = {ROLL_PENDING: pending, TRADE_AVAILABLE: 1 - first % 2}
            with self.maps.isolated(), b.case(f"black01 pending {pending}, seed {seed}", flags):
                self.roll(flags, first, second)
        for label, saved, flags, (seed, first, second) in self.arrivals:
            self.call("srand", seed, thumb=True)
            with self.maps.isolated(), b.case(label, {}):
                # Restore the complete record. Do not set any flags on arrival.
                self.cpu.mem_write(b.story_save, saved)
                self.flags(flags)
                self.roll(flags, first, second)

    def roll(self, flags, first, second):
        b = self.branches
        pending = flags[ROLL_PENDING]
        b.expect(0x480A, 0xA01, 1, start=0x4807)
        self.until(b.dispatch, RETURN)
        self.maps.check_wait(b.vm, 1)
        self.cpu.reg_write(UC_ARM_REG_SP, self.maps.stack)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        b.expect(0x4810, GET, 0x27D8, resume="func_ov031_02162bcc")
        b.finish(0)
        for call, key in (
            (0x482A, 0x27FA), (0x4843, 0x281F), (0x485C, 0x2846), (0x4875, 0x2870),
            (0x488E, 0x289A), (0x48A7, 0x28CB), (0x48BE, 0x2786), (0x48EC, 0x2728),
            (0x48F6, 0x2729), (0x491E, ROLL_PENDING),
        ):
            b.read(call, key, pending if key == ROLL_PENDING else 0)
        if pending:
            b.expect(0x492A, SET, ROLL_PENDING, 0)
            b.finish()
            b.expect(0x33DE, 0xA00, 2)
            b.finish(first % 2)
            b.expect(0x493A, SET, TRADE_AVAILABLE, first % 2)
            b.finish()
            b.expect(0x4572, 0x985, 20)
        else:
            self.until(b.returned, RETURN)
            expect("no roll", (b.ips[-1], self.word(b.vm + 0x14), self.word(b.data)), (0x19, 0, 0))
        available = first % 2 if pending else flags[TRADE_AVAILABLE]
        self.flags({**flags, ROLL_PENDING: 0, TRADE_AVAILABLE: available})
        expect("next random number", self.call("rand", thumb=True), second if pending else first)


class TradeEntry(ExchangeSave):
    """Start at the map origin with neither a pending card nor a return flag."""

    start = (0, 0, 0)

    def __init__(self, menu, hooks, edited, make_save, skip_roll):
        super().__init__(menu, hooks)
        self.edited = edited
        self.make_save = make_save
        self.skip_roll = skip_roll
        # The second walk with the edited question still exercises a winning roll.
        self.roll = int(edited or not skip_roll)
        self.selector = self.addr["data_020b908c"] + 0xAC
        self.overlay = self.addr["gOverlayState"]
        self.events = []
        self.parts = []
        self.requests = []

    def observe(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        lr = cpu.reg_read(UC_ARM_REG_LR)
        if name == "func_ov031_02162b4c":
            if a != 0xFFFF:
                self.events.append(("entry", a, b, c))
        elif name == "func_ov031_02165678":
            width = {GET: 1, CHOICE: 8, 0x550: 2, 0x552: 5, 0x554: 2, 0xA01: 1,
                     0x882: 5, 0x551: 1, 0x888: 1, SET: 2, MODE8: 2, 1: 1}
            args = self.menu.words(b, *range(0, 4 * width.get(a, 0), 4))
            self.events.append((a, self.word(self.vm + 0x48) & 0xFFFF, *args))
        elif name == "File_CopyPart":
            path = bytes(cpu.mem_read(a, 64)).split(b"\0", 1)[0].decode("ascii")
            self.parts.append((path, b, c, d))
        elif name == "Story_SetPostDuelMode8":
            expect("mode 8 caller", lr, self.addr["StoryCmd_OpenTrade"] + 0x28)
            base = self.word(self.vm + 0x28)
            expect("mode 8 arguments", (a, b), (base + 0x220C, base + 0x2256))
            expect("record", cpu.mem_read(a, 4), bytes(4))
            expect("return script", cpu.mem_read(b, 14), b"data/car02.ws\0")
            self.events.append(("mode", self.word(self.selector)))
        elif name == "Overlay_RequestTransition":
            self.requests.append((lr, a, b, c))
        elif name == "Save_SetVariable":
            self.events.append(("set", a, b))

    def check_menu(self, first, available, button):
        m = self.menu
        for key, value in ((FIRST_GATE, first), (TRADE_AVAILABLE, available)):
            m.call("Save_SetVariable", key, value)
        self.events.clear()
        self.parts.clear()
        self.tick(A)
        options = [301, 358, 359, 379, 391] if first and (available or self.skip_roll) else [301, 358, 359, 391]
        reads = [(GET, 0x1D74, FIRST_GATE)]
        if first:
            reads.append((GET, 0x1D74, TRADE_AVAILABLE))
        expect("actor 2 and choice", self.events, [
            ("entry", 0x48EF, 2, 1), *reads, (CHOICE, 0x1C77, 0, *options, *([NONE] * (6 - len(options))), 32),
        ])
        expect("consumed actor 2", m.words(self.actors, 0x134, 0x138), (202, 0))
        expected = []
        for row in (0, *options):
            _, reads = message(self.graphics.pacs, "e", row)
            expected.extend((path, self.addr["data_ov031_021ca054"], offset, count)
                            for path, _, offset, count in reads)
        expect("system menu reads", self.parts, expected)
        for _ in range(12):
            self.tick()
        for row in range(3):
            if row:
                self.tick(DOWN)
                self.tick()
            expect("highlight", m.words(self.state, 0xC8, 0x540, 0x69C), (2, 4, row))
        self.events.clear()
        self.tick(button)
        if button == B:
            for _ in range(5):
                self.tick()
            expect("cancelled menu", m.words(self.state, 0xC8, 0x69C), (0, 10))
            expect("cancelled script", (self.word(self.vm + 0x48) & 0xFFFF, self.word(self.vm + 0x14)), (0x3713, 0))
            expect("no action on B", (self.events, self.requests, self.word(self.selector)), ([], [], 0))
            self.check_state(first, available, 0)

    def check_state(self, first, available, returning):
        flags = [self.menu.call("Save_GetVariable", k) for k in (FIRST_GATE, TRADE_AVAILABLE, TRADE_RETURN, VARIABLE)]
        expect("trade state", flags, [first, available, returning, 0])
        expect("unpaid collection", self.cpu.mem_read(self.menu.collection, COLLECTION_SIZE) == self.menu.before, True)
        expect("no cartridge I/O", self.transfers, [])

    def accept(self):
        m = self.menu
        # Wait for the complete caption. A held press during printing may
        # accelerate the text without acknowledging the finished page.
        for elapsed in range(400):
            if m.words(self.state, 0xC8, 0x3DC) == (14, 2):
                break
            self.tick()
        else:
            raise SystemExit("Helio's trade question did not appear")
        expect("portrait and dialogue", self.events, [
            (0x550, 0x174B, 0x2244, 1), (0x552, 0x17CA, 1, 0, NONE, NONE, NONE),
            (0x554, 0x182E, 1, 2), (0xA01, 0x1F48, 20), (0x882, 0x1AF0, 47, 9, NONE, 0, 1),
        ])
        text, _ = message(self.graphics.pacs, "e", 9, "car02")
        if self.edited:
            expect("edited trade question", text, QUESTION.encode())
        body = self.addr["gCaptionBodyText"]
        expect("question bytes", self.cpu.mem_read(body, len(text) + 1), text + b"\0")
        expect("no early request", (self.requests, self.word(self.selector)), ([], 0))
        self.check_state(1, self.roll, 0)
        self.events.clear()
        self.tick(A)
        for _ in range(22):
            self.tick()
        expect("portrait release and return flag", self.events, [
            (0x554, 0x182E, 1, 3), (0xA01, 0x1F48, 20), (0x551, 0x1781, 1), (0x888, 0x1D36, 0),
            (SET, 0x1D5A, TRADE_RETURN, 1), ("set", TRADE_RETURN, 1),
            (MODE8, 0x218C, 0x220C, 0x2256), ("mode", 0),
        ])
        expect("selector and return enabled", self.word(self.selector), 8 | (1 << 16))
        expect("return path", self.cpu.mem_read(self.story + 4, 14), b"data/car02.ws\0")
        self.events.clear()
        for _ in range(22):
            self.tick()
            expect("field still owns the callback", self.requests, [])
        expect("slot 2 exit", self.events, [("entry", 0x47DC, 0, 0), (1, 0x19, 0)])
        self.tick()
        expect("field request", self.requests, [(self.addr[FIELD] + 0x188, 7, 8, self.addr[MENU])])
        expect("queued indices and active IDs", m.words(self.overlay, 0, 4, 0x10, 0x14, 0x20, 0x24),
               (7, 8, 31, 28, 1, self.addr[MENU]))
        self.check_state(1, self.roll, 1)
        return elapsed

    def load_menu(self):
        m = self.menu
        # Overlay 41 is reinstalled before the two requested images.
        m.io.clear()
        m.watch("Overlay_Install41Callbacks", m.transfer)
        self.cpu.ctl_flush_tb()
        m.call("Overlay_ApplyTransition", limit=1000000)
        expect("menu load order", m.io, [
            ("info", 0, 49), ("load", 41), ("Overlay_Install41Callbacks",),
            ("unload", 0, 31), ("unload", 0, 28), ("dma", 2), ("load", 1),
            ("dma", 2), ("load", 8), ("DC_StoreAll",),
        ])
        heap = sum(m.table["ov049"][1:4])
        expect("installed IDs", m.words(self.overlay, 0x10, 0x14, 0x1C, 0x20, 0x24, 0x2C, 0x48),
               (1, 8, 1, 0, 0, heap, 1))
        expect("menu heap and previous index", m.words(self.addr["gOverlayContext"], 0, 4), (heap, 31))
        expect("selection callback", m.words(self.addr["gGameState"], 0, 0xB64), (self.addr[MENU], 0))
        self.check_state(1, self.roll, 1)

    def checkpoint(self):
        # Capture the actual transforms from this walk. This direct call to
        # the field save handler creates a fixture beside Helio for melonDS.
        self.seed()
        self.menu.call("func_ov031_021644d8", thumb=False, limit=12000000)
        self.check_io("checkpoint")
        expect("field writes", len(self.snapshots), 3)
        self.transfers.clear()
        return bytes(self.backup), self.menu.before

    def verify(self, reward, collection):
        m = self.menu
        expect("fresh field", self.restore, ["start", "return"])
        expect("initial collection", collection == m.before, True)
        self.state, self.vm, self.graphics = reward.state, reward.vm, reward.graphics
        self.position("origin", 0, self.start)
        self.position("Helio", 2, (-61440, 0, 36864))
        for button, frames in ((LEFT, 24), (DOWN, 5), (0, 1)):
            for _ in range(frames):
                self.tick(button)
        self.position("in front of Helio", 0, (-57085, 1023, 6884))
        backup = None
        if self.make_save:
            m.call("Save_SetVariable", FIRST_GATE, 1)
            m.call("Save_SetVariable", TRADE_AVAILABLE, self.roll)
            backup = self.checkpoint()
        for name in ("func_ov031_02162b4c", "func_ov031_02165678", "Save_SetVariable",
                     "File_CopyPart", "Story_SetPostDuelMode8", "Overlay_RequestTransition"):
            m.watch(name, self.observe)
        self.cpu.ctl_flush_tb()
        if not self.edited:
            for first, available in product((0, 1), repeat=2):
                self.check_menu(first, available, B)
        self.check_menu(1, self.roll, A)
        elapsed = self.accept()
        self.load_menu()
        return elapsed, backup


def enter(root, table, files, cards, fonts, *, edited=False, make_save=False, skip_roll=False):
    m = ReturnMenu(root, cards, fonts, "e", 0x2098, 6048)
    m.cpu.mem_write(m.addr["gStorySave"] + 4, b"data/car02.ws\0")
    m.cpu.mem_write(m.variable, bytes(2))
    with ExitStack() as hooks:
        entry = TradeEntry(m, hooks, edited, make_save, skip_roll)
        m.prepare_exit(True)
        # Discard the return replay's selector. The script must set both halfwords.
        m.store(entry.selector, 0)
        m.call("Overlay_RequestTransition", 31, 28, m.addr[FIELD])
        return m.enter(root, table, Trade(bytes(2), m.before, m.before), files, False, entry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--melonds", type=Path, help="trade from a controlled English save in Windows melonDS 1.1")
    parser.add_argument("--skip-roll", action="store_true",
                        help="expect Trade with only 0x27E0 set, stop melonDS at the first card")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    fonts = tuple(dict(pac.parse_pac(files[path])) for path in (fw_font.ARCHIVE, lcfont.ARCHIVE))
    changed = edited_dialogue(files, row=9, replacement=QUESTION, shift=-76)
    check_roll_sources(files)
    for root in args.links:
        TradeRoll(root, files).verify(args.skip_roll)
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        stock, backup = enter(root, table, files, cards, fonts, make_save=bool(args.melonds),
                              skip_roll=args.skip_roll)
        edited, _ = enter(root, table, changed, cards, fonts, edited=True, skip_roll=args.skip_roll)
        expect("ticks to complete the question", (stock, edited), (287, 69))
        if args.melonds:
            from check_melonds_exchange import (
                check_trade,
                field_session,
                play,
                trade_panels,
            )

            if args.skip_roll:
                card = "Hydro Pressure Cannon"
                with field_session(args.melonds, root, backup[0], trade=True) as (_, folder, _):
                    play(folder, True, False, panels={card: trade_panels(False)[card]})
                print(f"{root} melonDS OK: Trade with 0x2730 clear, stopped before offering {card}")
            else:
                check_trade(args.melonds, root, *backup)
        print(f"{root} OK: 19 routes to black01, 76 arrivals, 4 roll controls, "
              "4 cancellations, 2 walks, 2 questions, 2 overlay 8 loads")


if __name__ == "__main__":
    main()
