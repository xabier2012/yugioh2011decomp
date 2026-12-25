"""Follow the first mode 1 timeout from the opening deal to the next turn command."""

import argparse
import struct
from pathlib import Path

import fw_font
import pac
from check_card_preview import duel_fonts
from check_display_cells import ARGS, expect
from check_draw_icon import LANGUAGES
from check_duel_expiry import NOTIFY
from check_duel_opening import Opening, read_opening
from check_lesson import check_background, dialogue_graphics, dialogue_sprites
from check_response_window import BORDER, LAYOUT, ResponseWindow, prompt_parts
from check_turn_display import localized_files
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R5,
    UC_ARM_REG_R8,
    UC_ARM_REG_R11,
)

SELECT = "func_ov003_02142444"
SHOW = "func_ov003_02153e70"
BUSY = "func_ov003_0214b490"
PLAY = "func_02034df4"
ADJUST = "func_02035474"
# First visible glyph on each new line in BYYP, in LANGUAGES order. Skip spaces and color escapes.
BREAKS = {
    396: ((17, 34), (29,), (26, 53), (20, 44, 70), (27, 57), (27, 50), ()),
    397: ((17, 34, 51), (25, 49, 78), (26, 46, 73, 101, 124), (23, 45, 74, 102),
          (26, 57, 82), (27, 50, 75, 101), ()),
    398: ((17, 34), (28, 50, 80), (25, 51, 76, 104), (27, 53, 77), (28, 56, 83), (24, 47, 71, 98), ()),
    399: ((16, 33, 50), (24, 48, 77), (26, 49, 77, 108, 133), (27, 50, 79, 107),
          (25, 56, 81), (26, 51, 76, 103), ()),
}
TILES = 0x06002040


def notice_pixels(files, letter, message, breaks):
    """Paint the three outline passes and foreground directly from the 12px sheets."""
    page = bytearray(26 * 18 * 64)
    if letter == "k":
        expect("unused Korean notice", message, b"\0")
        return page
    name = "fw_r1212a.bin" if letter == "j" else "fw_r1212l.bin"
    raw = files["font/" + name]
    font = fw_font.layout(name, raw)
    widths = fw_font.unpack(raw[:font.prefix])
    glyphs = []
    x = y = pos = 0
    bank = 15
    while pos < len(message) - 1:
        if message[pos] == ord("@"):
            bank = {48: 15, 50: 13, 51: 12}[message[pos + 1]]
            pos += 2
            continue
        if message[pos] == 32:
            x += 6
            pos += 1
            continue
        if len(glyphs) in breaks:
            x = 0
            y += 12
        size = 1 if font.latin else 2
        code = int.from_bytes(message[pos:pos + size], "big")
        pos += size
        start = font.offset(fw_font.locate(font, code)[0])
        glyphs.append((x, y, bank, fw_font.unpack(raw[start:start + 72])))
        x += widths[code] if font.latin else 12
    for dy in (0, 1, 2, None):
        for x, y, bank, bitmap in glyphs:
            for i, ink in enumerate(bitmap):
                if not ink or (dy is not None and ink < 4):
                    continue
                py = y + i // 12 + (1 if dy is None else dy)
                for dx in ((1,) if dy is None else (0, 1, 2)):
                    px = x + i % 12 + dx
                    tile = py // 8 * 26 + px // 8
                    page[64 * tile + py % 8 * 8 + px % 8] = bank * 16 + (ink if dy is None else 1)
    return page


class NoSprites:
    """The type 1 window loads the cursor but has no selectable buttons."""

    def submit(self, manager, source, count):
        raise SystemExit(f"unexpected timeout sprite submission at {source:#x}")

    def check_frame(self, dialogue, timers):
        expect("no sprite lists", (dialogue, timers), ([], []))


class Timeout(Opening):
    def __init__(self, root, cards, files):
        super().__init__(root, cards)
        self.cpu.mem_map(0x01FF8000, 0x8000)
        self.cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
        self.cpu.mem_map(0x06000000, 0x40000)
        self.cpu.mem_map(0x05000000, 0x1000)
        self.addresses = self.addr
        self.buffers = []
        self.dialogue = ResponseWindow(self, cards, files, self.buffers)
        self.owner = self.dialogue.owner
        self.controls = self.addr["data_ov003_02296df8"]
        self.track = self.state + 0x128
        self.audio = []
        self.polls = 0
        self.trace = []
        for name in ("File_ReadPart", "Heap_Free", PLAY, ADJUST, SHOW, BUSY):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.hook, name, begin=pc, end=pc)

    def hook(self, cpu, pc, size, name):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        if name == NOTIFY and args[0] == 65:
            self.events.append(args)  # Keep both the Thumb wrapper and the ARM dispatcher.
        elif name == BUSY:
            if args[0] == 65:
                expect("command 9 poll", cpu.reg_read(UC_ARM_REG_LR), self.addr["func_ov003_021c18b4"] + 0x61)
                self.polls += 1
        elif name == SHOW:
            self.trace.append((name, *args))
        elif name == "File_ReadPart":
            self.dialogue.read(*args)
        elif name in (PLAY, ADJUST, "Heap_Free"):
            if name == "Heap_Free":
                self.buffers.append(("buffer", args[0]))
            else:
                self.audio.append((name, *args[:2 if name == ADJUST else 4]))
            cpu.reg_write(ARGS[0], 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        else:
            super().hook(cpu, pc, size, name)

    def after_update(self, cpu, pc, size, data):
        if self.updates == 25 and self.word(self.owner):
            expect("waiting queue", [self.word(self.queue + i) for i in (8, 12, 16)], [0, 1, 1])
            expect("no duplicate notices", self.events, [])
            expect("busy result", cpu.reg_read(ARGS[0]), 0)
            return
        super().after_update(cpu, pc, size, data)

    def update(self):
        self.run_arm(self.frame + 0xE8, self.frame + 0x114, limit=3000000)

    def fast_deal(self, decks, side):
        # The type 1 constructor returns at 0x02154024 with the five-update flag set.
        self.play(decks, side, first=1 - side, seed=0x12345678, expired=True, fast=True)
        expect("suppressed constructor", self.trace, [(SHOW, self.owner, 1, 396, 0xFFFFFFFF)])
        expect("no window delay", (self.polls, self.word(self.owner), self.word(self.counter)), (1, 0, 1))
        expect("fast expiry", (self.word(self.limit), self.word(self.track)), (0, 18))
        expect("fast playback", self.audio, [(ADJUST, 0, 0xFFFFFFFF), (PLAY, 18, 1, 0, 0xFFFFFFFF), (ADJUST, 18, 0)])

    def deal(self, decks, side, track):
        self.prepare(decks, side, first=1 - side, seed=0x12345678, expired=True, fast=False, replacement=0)
        expect("opening LP", [self.word(self.players + stride) for stride in (0, 0xB3C)], [8000, 8000])
        self.store(self.game + 0xBCC, track)
        self.cpu.reg_write(UC_ARM_REG_R5, self.state)
        self.cpu.reg_write(UC_ARM_REG_R8, self.game)
        self.cpu.reg_write(UC_ARM_REG_R11, 0)
        stage = self.addr["func_ov003_02144d40"]
        self.run_arm(stage + 0x9B4, stage + 0x9E4)
        expect("initial track", self.word(self.track), track)
        expect("initial playback", self.audio, [(PLAY, track, 1, 0, 0xFFFFFFFF), (ADJUST, track, 0)])
        self.audio.clear()
        for _ in range(24):
            self.update()
        expect("dealt hands", self.drawn, [5, 5])
        expect("remaining time and replacement", (self.word(self.limit), self.word(self.guard)), (1, 0))
        expect("initial window", self.word(self.owner), 0)
        self.writes.clear()

    def open(self, language, track, key=396):
        letter = LANGUAGES[language]
        parts, message = prompt_parts(self.dialogue.cards, letter, (key,))
        breaks = BREAKS[key][language]
        height = 1 + 12 * len(breaks)
        rows = (height + 20) // 8 + 1
        self.dialogue.font = {0: "font/fw_r1212a.bin", 6: "lcfont/lc_kor12.bin"}.get(language, "font/fw_r1212l.bin")
        self.call("Font_SetLanguage", language)
        order = [LAYOUT, "Text_ReadDialog", BORDER]

        def observe(cpu, pc, size, name):
            count = 1 if name == "Text_ReadDialog" else 2
            self.trace.append((name, *(cpu.reg_read(reg) for reg in ARGS[:count])))

        files = self.dialogue.files
        with (
            localized_files(self, (), language, parts=parts),
            dialogue_graphics(self.cpu, self.addr, self.word, files, self.buffers, rows + 1, order, observe),
        ):
            if key == 396:
                self.update()
            else:
                # Supply the sibling events directly. They must leave a live clock alone.
                self.store(self.game + 0xB80, 1)
                self.store(self.limit, 7)
                self.store(self.track, track)
                result = self.call(NOTIFY, 65, key - 396, key, 0, limit=3000000)
                expect("notification result", result, 1)
                expect("remaining time", self.word(self.limit), 7)
        expect("opening sequence", self.trace, [
            (SHOW, self.owner, 1, key, 0xFFFFFFFF), (LAYOUT, self.owner, key),
            ("Text_ReadDialog", key), (BORDER, self.owner, rows + 1),
        ])
        expect("window fields", [self.word(self.owner + i) for i in (0, 4, 8, 0x38, 0x40, 0x64, 0x26C)],
               [1, 1, 0xFFFFFFFF, rows, 0, 240, 0])
        stores = [(self.limit, 4, 0)] if key == 396 else []
        expect("limit and delay writes", self.writes, [*stores, (self.counter, 4, 8)])
        audio = [(PLAY, 18, 1, 0, 0xFFFFFFFF)]
        if track != 18:
            audio = [(ADJUST, track, 0xFFFFFFFF), *audio, (ADJUST, 18, 0)]
        expect("expiry playback", self.audio, audio)
        expect("new track", self.word(self.track), 18)
        self.audio.clear()
        text = self.addr["sCardTextBuffer"]
        expect("notice", self.cpu.mem_read(text, len(message)), message)
        page = self.addr["gTextPage"]
        expect("height and end", (self.word(page + 16), self.word(page + 0x44)), (height, text + len(message) - 1))
        for row in range(18):
            start = 0x5081 + row * 26
            expect("BG2 notice map", self.cpu.mem_read(0x06001046 + row * 64, 52),
                   struct.pack("<26H", *range(start, start + 26)))
        expected = notice_pixels(files, letter, message, breaks)
        actual = self.cpu.mem_read(TILES, len(expected))
        if actual != expected:
            pos = next(i for i, (a, b) in enumerate(zip(actual, expected, strict=True)) if a != b)
            raise SystemExit(f"notice {letter} byte {pos}: got {actual[pos]}, expected {expected[pos]}")
        return rows

    def tick_window(self):
        # The ARM frame decrements the UI delay, updates the window and then polls command 9.
        self.run_arm(self.frame + 0x54, self.frame + 0x68)
        self.run_arm(self.frame + 0x78, self.frame + 0x80)
        self.update()

    def wait(self, rows, contact):
        files = self.dialogue.files
        keys = self.addr["gDuelSetup"] + 0x50
        touch = self.addr["gTouch"] + 0x24
        previous = 0
        remaining = 240
        end = remaining + len(contact)
        with dialogue_sprites(self.cpu, self.addr, self.word, files, self.buffers, False, NoSprites()) as cursor:
            for tick in range(end + 8):
                # The first draw belongs to the same frame as the notification.
                if tick:
                    held = 1 if tick in (1, 16, 239) else 0
                    press = held & ~previous
                    self.cpu.mem_write(keys, struct.pack("<5H", previous, held, press, press, 0))
                    previous = held
                    self.store(touch, int(tick in contact))
                    self.tick_window()
                    if tick not in contact:
                        remaining = max(0, remaining - 1)
                self.run_arm(self.frame + 0x164, self.frame + 0x16C)
                closing = tick >= end
                opacity = 2 * (end + 7 - tick) if closing else min(16, 3 * (tick + 1))
                delay = end + 8 - tick if closing else max(0, 8 - tick)
                expect("timer and fade", [self.word(self.owner + i) for i in (0, 0x40, 0x4C, 0x64)],
                       [1, opacity, int(closing), remaining])
                expect("delay and controls", (self.word(self.counter), self.word(self.controls + 8)),
                       (delay, int(not closing)))
                expect("command polls", self.polls, tick)
                expect("blend", self.word(0x04000050) >> 16, opacity | (16 - opacity) << 8)
                expect("visible planes", self.word(0x04000000) & 0xC00, 0xC00 if opacity >= 8 else 0x800)
                for reg in (0x04000018, 0x0400001C):
                    expect("centered text and frame", self.word(reg), ((4 * (rows + 1) - 104) & 511) << 16)
                cursor(opacity, False, rows, 104, tick, [], [])
        check_background(self.cpu, self.addr, files, self.buffers, self.word, self.store, self.tick_window, closing=False)
        expect("window closed", (self.word(self.owner), self.word(self.owner + 4)), (0, 0))
        expect("planes disabled", self.word(0x04000000) & 0xC00, 0)
        expect("command 2 queued", self.updates, 26)
        for _ in range(4):
            self.update()
        expect("turn reached", (self.updates, self.polls), (30, end + 8))
        expect("unchanged hands", self.drawn, [5, 5])
        expect("no further playback", self.audio, [])
        expect("limit, latch and guard", [self.word(i) for i in (self.limit, self.latch, self.guard)], [0, 1, 0])
        return self.polls


def check_tracks(m):
    """Probe the selector separately. Set one LP difference at a time after the deal."""
    count = 0
    m.store(m.game + 0xBCC, 5)
    for side in (0, 1):
        m.store(m.setup + 4, side)
        for guard in (0, 0xFFFF, 0x1FFFF):
            m.store(m.guard, guard)
            for previous in (5, 17, 18):
                m.store(m.track, previous)
                for delta in (-3001, -3000, -2999, -1000, -999, 0, 999, 1000, 2999, 3000, 3001):
                    m.store(m.players + 0xB3C * side, 4000)
                    m.store(m.players + 0xB3C * (1 - side), 4000 + delta)
                    if guard != 0xFFFF or delta >= (1000 if previous == 18 else 3000):
                        track = 18
                    elif delta <= (-1000 if previous == 17 else -3000):
                        track = 17
                    else:
                        track = 5
                    expect("track by LP difference", m.call(SELECT, thumb=False), track)
                    count += 1
        # A large local lead selects track 17 in mode 1. Mode 2 overrides it.
        m.store(m.guard, 0xFFFF)
        m.store(m.players + 0xB3C * (1 - side), 1)
        for mode, track in ((1, 17), (2, 18), (8, 5), (9, 5), (10, 5), (11, 5), (12, 5)):
            m.store(m.game + 0xB80, mode)
            expect("mode override", m.call(SELECT, thumb=False), track)
            count += 1
        m.store(m.game + 0xB80, 1)
    return count


def run(root, cards, decks, files):
    polls = 0
    for language in range(len(LANGUAGES)):
        replay = Timeout(root, cards, files)
        track = 18 if language & 1 else 5
        replay.deal(decks, language & 1, track)
        rows = replay.open(language, track)
        polls += replay.wait(rows, {10, 11, 242} if language & 1 else set())
        for key in (397, 398, 399):
            Timeout(root, cards, files).open(language, track, key)
    for side in (0, 1):
        Timeout(root, cards, files).fast_deal(decks, side)
    tracks = check_tracks(replay)
    print(f"{root} timeout OK: {len(LANGUAGES) * len(BREAKS)} localized notices, {polls} command polls, "
          f"2 fast deals, {tracks} track selections")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="deck, dialogue and graphic source, defaults to the first link")
    args = parser.parse_args()
    archives, cards, decks = read_opening(args.rom or args.links[0] / "yugioh2011_eur.nds")
    files = {"/duel2d/" + name: raw for name, raw in pac.parse_pac(archives["Data_arc_pac/duel2d.pac"])}
    files.update(duel_fonts(archives))
    for root in args.links:
        run(root, cards, decks, files)


if __name__ == "__main__":
    main()
