"""Run overlay 3 hand edits, scrolling, input and animation on both sides."""

import struct

from check_card_pictures import CACHE
from check_display_cells import ARGS, expect
from check_lesson import DuelDraw, tutorial_panel
from check_shift import check
from duel_state import query_state
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

BG = 0x06000000
TEMP = 0x02350000
HUD = "func_ov003_02189500"
POSITION = "func_ov003_02151920"
HIT = "func_ov003_02151bb4"
UPDATE = "func_ov003_02152084"
MASKS = (0xD5A53F81, 0xB67A557F, 0x80000001, 3)


class HandChecks:
    def __init__(self, machine, marker_column=3, marker_min=8):
        self.marker_min = marker_min
        self.marker_x = (8 * marker_column, 240 - 8 * marker_column)
        self.m = machine
        self.cpu = machine.cpu
        self.hud = machine.addr["data_ov003_022972d4"]
        self.mode = machine.addr["gGameState"] + 0xB80
        self.calls = []
        self.cpu.mem_map(BG, 0x10000)
        for name in (HUD, "DuelField_SetHandMarkers"):
            site = machine.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.observe, name, begin=site, end=site)

    def observe(self, cpu, pc, size, name):
        args = ARGS if name == HUD else ARGS[:3]
        self.calls.append((name, *(cpu.reg_read(reg) for reg in args)))
        if name == HUD:
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def backing(self, cards):
        for i, cid in enumerate(cards):
            source = self.m.addr["gDuelState"] + self.side * 0xB3C + 0x124 + i * 4
            self.m.store(source, cid | self.side << 14 | i << 23)
            self.m.store(self.m.addr["data_ov003_0229c33c"] + (2 * i + self.side) * 8, cid)

    def reset(self, cards, first=0, mode=0):
        self.m.store(self.mode, mode)
        self.m.store(self.m.selection, 0x3E)
        self.backing(cards)
        self.m.store(self.hand + 0x11C, len(cards))
        self.m.arm("DuelHand_Refresh", self.hand, first, 1)
        check("requested window", self.m.read32(self.hand + 0x120), first)

    def masks(self):
        return struct.unpack("<4I", self.cpu.mem_read(self.hand + 0x134, 16))

    def marker_base(self, row, arrow):
        # BG0 stores two bytes per eight pixels, one tile row below the screen origin.
        return BG + 64 + (1 - row) * 0x580 + self.marker_x[arrow] // 4

    def markers(self, count):
        m, side = self.m, self.side
        enabled = int(count >= self.marker_min)
        check("hand count", m.read32(self.hand + 0x11C), count)
        expect("marker and HUD calls", self.calls, [
            ("DuelField_SetHandMarkers", m.field, side, enabled),
            (HUD, self.hud, side, 2, 1),
        ])
        self.calls.clear()
        check("marker flag", m.read32(m.field + 0x970 + 4 * side), enabled)
        writes = []
        for row in range(2):
            tile = 0x9191 + row * 2
            for arrow, pair in enumerate(((tile, tile + 1), (tile + 0x401, tile + 0x400))):
                pos = self.marker_base(side, arrow) + row * 64
                writes.extend(range(pos, pos + 4))
                expect("BG0 hand arrows", struct.unpack("<2H", self.cpu.mem_read(pos, 4)),
                       pair if enabled else (0x706F, 0x706F))
        m.verify([], [], writes)

    def edits(self, cards):
        m, hand = self.m, self.hand
        for index in (0, 4, 5, 6, 7, 8, 30, 31, 32, 33):
            self.reset(cards[:index])
            self.backing(cards[:index + 1])
            self.cpu.mem_write(hand + 0x134, struct.pack("<4I", *MASKS))
            record = bytearray(range(40))
            record[0] = 1
            struct.pack_into("<HI", record, 10, 0x4016 | self.side | index << 6, cards[index])
            self.cpu.mem_write(TEMP, bytes(record))
            m.arm("DuelHand_Append", hand, TEMP)
            self.markers(index + 1)
            check("scroll to last", m.read32(hand + 0x120), max(0, index - 6))
            expect("appended display", self.cpu.mem_read(hand + min(index, 6) * 40, 40), record)
            expected = list(MASKS)
            expected[index // 32] &= ~(1 << (index % 32))
            expect("only new bit cleared", self.masks(), tuple(expected))

        for count, index in ((1, 0), (6, 1), (7, 2), (8, 0), (9, 7), (34, 30), (34, 31), (34, 32), (34, 33)):
            self.reset(cards[:count], max(0, count - 7))
            remaining = cards[:index] + cards[index + 1:count]
            self.backing(remaining)
            self.cpu.mem_write(hand + 0x134, struct.pack("<4I", *MASKS))
            m.arm("DuelHand_Remove", hand, index)
            self.markers(count - 1)
            # Delete a bit within its word. Each subsequent word loses its
            # own low bit, including when removing absolute index 31.
            expected = []
            for word, mask in enumerate(MASKS):
                bits = list(f"{mask:032b}"[::-1])
                if index < (word + 1) * 32:
                    bits.pop(max(0, index - word * 32))
                expected.append(int("".join(reversed(bits)), 2))
            expect("independent mask words", self.masks(), tuple(expected))
            first = max(0, count - 8)
            check("clamp after removal", m.read32(hand + 0x120), first)
            for slot in range(7):
                entry = hand + slot * 40
                i = first + slot
                check("active after removal", self.cpu.mem_read(entry, 1)[0], int(i < len(remaining)))
                if i < len(remaining):
                    visible = self.side == 0 or bool(expected[i // 32] & (1 << (i % 32)))
                    location = 0x16 | self.side | i << 6 | visible << 14
                    expect("refreshed card", struct.unpack("<HI", self.cpu.mem_read(entry + 10, 6)),
                           (location, remaining[i]))

    def transfers(self, cards, token):
        m, hand, side = self.m, self.hand, self.side
        place, remove = "func_ov003_0216a7e8", "func_ov003_0216a8e0"
        for mode in (0, 10):
            self.reset(cards[:5], mode=mode)
            m.store(TEMP, 0x4016 | side | 5 << 6)
            m.arm(place, m.field, cards[5], TEMP)
            check("placed card", m.read32(hand + 5 * 40 + 12), cards[5])
            if mode == 10:
                self.markers(6)
            else:
                check("placement without append", m.read32(hand + 0x11C), 5)
            m.arm(remove, m.field, TEMP)
            check("inactive after removal", self.cpu.mem_read(hand + 5 * 40, 1)[0], 0)
            if mode == 10:
                self.markers(5)
            else:
                check("deactivation without removal", m.read32(hand + 0x11C), 5)
                expect("no marker or HUD", self.calls, [])

        # Normal play uses the move path. Zone 2 holds the source and
        # zone 11 is the hand. A token leaves the field without entering it.
        move = "func_ov003_0216aa38"
        slot = m.field + 0x1B8 * side + 2 * 40
        for cid in (cards[0], token):
            self.reset(cards[:7])
            m.store(TEMP, 0x4004 | side)
            m.store(TEMP + 4, 0x4016 | side | 7 << 6)
            m.arm(place, m.field, cid, TEMP)
            check("active field source", self.cpu.mem_read(slot, 1)[0], 1)
            if cid != token:
                self.backing(cards[:7] + [cid])
            m.arm(move, m.field, cid, TEMP, TEMP + 4)
            check("field source consumed", self.cpu.mem_read(slot, 1)[0], 0)
            if cid == token:
                check("token excluded", m.read32(hand + 0x11C), 7)
                expect("no token markers", self.calls, [])
                continue
            self.markers(8)
            check("scrolled to eighth card", m.read32(hand + 0x120), 1)
            check("new hand CID", m.read32(hand + 6 * 40 + 12), cid)
            m.arm(move, m.field, cid, TEMP + 4, TEMP)
            self.markers(7)
            check("field record restored", self.cpu.mem_read(slot, 1)[0], 1)
            check("field CID", m.read32(slot + 12), cid)
            check("first card visible again", m.read32(hand + 0x120), 0)

    def geometry(self, cards):
        m, hand, side = self.m, self.hand, self.side
        direction = 1 - 2 * side
        y = (182, 2)[side]
        miss = 0xFFFFFFFF

        def position(i, x, height=y, selected=0):
            m.arm(POSITION, TEMP, hand, i, selected)
            expect("hand coordinates", struct.unpack("<2i", self.cpu.mem_read(TEMP, 8)), (x, height))
            m.arm("func_ov003_0216b450", TEMP, m.field, side, 11, i, selected)
            expect("field coordinates", struct.unpack("<2i", self.cpu.mem_read(TEMP, 8)), (x, height))

        for count, first, mode, width in ((1, 0, 0, 1), (6, 0, 0, 6), (6, 0, 10, 7), (10, 1, 0, 7)):
            self.reset(cards[:count], first, mode)
            left = 128 - direction * 12 * (width - 1)
            for column in range(width):
                x = left + direction * column * 24
                position(first + column, x)
                for offset in (-12, 0, 11):
                    px = x + direction * offset
                    check("hand touch", m.arm(HIT, hand, px, y), first + column)
                    check("nearest card", m.arm("func_ov003_02151ed0", hand, px), first + column)
            for px in (23, 24, 232, 233):
                target = count if mode == 10 and 24 <= px <= 232 else miss
                check("mode 10 extra slot", m.arm(HIT, hand, px, y), target)
        position(0, 128 - direction * 96)
        position(9, 128 + direction * 96)
        check("past visible window", m.arm(HIT, hand, 128 + direction * 84, y), miss)
        check("clamp to last card", m.arm("func_ov003_02151ed0", hand, 128 + direction * 84), 9)
        outside, inside = ((165, 166), (18, 17))[side]
        check("outside touch strip", m.arm(HIT, hand, 128, outside), miss)
        check("inside touch strip", m.arm(HIT, hand, 128, inside), 4)

        self.reset(cards[:5])
        if side == 0:
            m.request(hand, 2)
        else:
            m.store(m.selection, 0x4016 | side | 2 << 6)
        for i, x in enumerate(((76, 100, 128, 156, 180), (176, 152, 128, 104, 80))[side]):
            position(i, x, selected=1)
        if side == 0:
            for px, py, i in ((128, 154, miss), (112, 155, 2), (144, 155, 2), (111, 160, miss),
                              (111, 161, 1), (145, 161, 3)):
                check("raised card touch", m.arm(HIT, hand, px, py), i)
        # Both coordinate paths and the six touches consult the selected
        # card. Only the viewer's hand can request its cached trap frame.
        m.verify([("request", m.cache, 8, cards[2])] * (22 if side == 0 else 0), [])
        m.store(m.selection, 0x3E)
        for delay, tick, amount in ((0, 0, 0), (8, 0, 24), (16, 0, 0), (1, 12, 24), (0, 6, 12), (0, 24, 0)):
            m.store(hand + 0x12C, delay)
            m.store(self.hud + 0xAC + side * 4, tick)
            position(2, 128, y + direction * amount)
        m.store(self.hud + 0xAC + side * 4, 0)

    def animation(self, cards):
        m, hand = self.m, self.hand
        self.reset(cards[:34], 27)
        m.store(hand + 0x12C, 10)
        before = self.cpu.mem_read(hand, 0x144)
        m.arm("func_ov003_02151f98", hand, 0)
        expect("no reveal", self.cpu.mem_read(hand, 0x144), before)
        m.arm("func_ov003_02151f98", hand, 1)
        for i in range(7):
            check("start flip", self.cpu.mem_read(hand + 40 * i + 5, 1)[0], 8)
        m.arm(UPDATE, hand)
        check("hand delay", m.read32(hand + 0x12C), 9)
        expect("absolute bits 27 through 33", self.masks(), (0xF8000000, 3, 0, 0))
        m.arm(UPDATE, hand)
        check("hand refresh delay", m.read32(hand + 0x12C), 8)
        expect("cleared at midpoint", self.masks(), (0, 0, 0, 0))
        for i in range(7):
            loc = struct.unpack("<H", self.cpu.mem_read(hand + 40 * i + 10, 2))[0]
            check("visibility after refresh", loc >> 14, 1 - self.side)

    def run(self, cards, token):
        # Keep the first trap at index 2 for the selection and cache test.
        cards = [cid for cid, *_ in cards if cid != token] * 5
        for side in (0, 1):
            self.side = side
            self.hand = self.m.field + 0x610 + 0x144 * side
            self.cpu.mem_write(self.hand, b"\xA5" * 0x144)
            self.m.arm("func_ov003_0215201c", self.hand, side)
            expect("hand init", self.cpu.mem_read(self.hand, 0x144),
                   b"\xA5" * 0x118 + struct.pack("<7I", side, 0, 0, 0, 0, 0, 0) + b"\xA5" * 16)
            self.edits(cards)
            self.transfers(cards, token)
            self.geometry(cards)
            self.animation(cards)
        self.m.verify([], [])


class CursorChecks(HandChecks):
    """Drive the field with ten cards per player and a controlled mode 7 query."""

    # Absolute indices accepted by the test callback for each player.
    CHOICES = ({0, 2, 4, 7, 9}, {1, 2, 5, 6, 8})
    LOW = (0x1234, 0x2345)

    def intercept(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        if name == "query":
            self.queries.append((a, b, c))
            cpu.reg_write(ARGS[0], int(c in self.CHOICES[a]))
        else:
            self.sounds.append(a)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def windows(self, first, *, refresh):
        # The acting player's row is scanned first, backwards. The bit
        # written to the high half names a visible slot, not the card.
        expected = []
        for side in (self.viewer, self.viewer ^ 1):
            start = first if side == self.side else 0
            check("window start", self.m.read32(self.m.field + 0x730 + side * 0x144), start)
            if refresh:
                expected.extend((side, 11, i) for i in reversed(range(start, min(start + 7, 10))))
            mask = sum(1 << (i - start) for i in self.CHOICES[side] if start <= i < start + 7)
            check("selectable columns", self.m.read32(self.m.field + 0x8B0 + side * 4),
                  self.LOW[side] | mask << 16)
        expect("hand queries", self.queries, expected)
        self.queries.clear()

    def location(self, index):
        return 0x4016 | self.side | index << 6

    def dispatch(self, cards):
        m, row = self.m, self.side ^ self.viewer
        y = (182, 8)[row]
        # An ordinary hit updates only the current halfword. The caller
        # commits the second cursor once it accepts the movement.
        for first in (0, 1, 3):
            self.reset(cards, first)
            m.arm("func_ov003_0216d24c", m.field, 0)
            self.windows(first, refresh=True)
            left = 44 + row
            for column in range(-1, 8):
                for x in (left + 24 * column, left + 24 * column + 23):
                    m.store(m.selection, 0xDEAD003E)
                    m.store(m.selection + 4, 0xBEEF1234)
                    hit = 0 <= column < 7
                    target = first + (6 - column if row else column)
                    check("field touch", m.arm("func_ov003_0216b614", m.field, x, y), int(hit))
                    check("field selection", m.read32(m.selection),
                          0xDEAD0000 | (self.location(target) if hit else 0x3E))
                    check("saved selection", m.read32(m.selection + 4), 0xBEEF1234)
                    self.windows(first, refresh=False)

        # The extra position moves the window even though only six
        # entries remain. The callback never receives the empty slot.
        for x in (23, 24, 232, 233):
            self.reset(cards, 1, mode=10)
            m.arm("func_ov003_0216d24c", m.field, 0)
            self.windows(1, refresh=True)
            hit = x in (24, 232)
            check("extra position", m.arm("func_ov003_0216b614", m.field, x, y), int(hit))
            check("extra selection", m.read32(m.selection), self.location(10) if hit else 0x3E)
            self.windows(4 if hit else 1, refresh=hit)
            if hit:
                check("empty seventh slot", self.cpu.mem_read(self.hand + 6 * 40, 1)[0], 0)
                self.extra_slot()
        self.reset(cards)
        m.verify([], [])

    def extra_slot(self):
        # With bit 11 set the extra slot takes precedence over both the
        # column mask and the query type gate. Test the predicate directly.
        m = self.m
        mask = m.field + 0x8B0 + 4 * self.side
        original = m.read32(mask)
        kind_before = m.read32(self.query + 0x4C)
        selection = m.read32(m.selection)
        allowed = 7 + self.side
        for kind in range(1, 8):
            m.store(self.query + 0x4C, kind)
            for extra in (False, True):
                m.store(mask, original | (extra << 11))
                for index in (allowed, 10):
                    m.store(m.selection, self.location(index))
                    valid = index == 10 if extra else index == allowed and kind in (1, 7)
                    check("mode 10 selection", m.arm("func_ov003_0216d3e8", m.field), int(valid))
        m.store(mask, original)
        m.store(self.query + 0x4C, kind_before)
        m.store(m.selection, selection)

    def tiles(self, row, arrow, *, pressed=False, enabled=True):
        base = self.marker_base(row, arrow)
        for line in (0, 1):
            first = 0x9191 + 4 * pressed + 2 * line
            pair = (first + 0x401, first + 0x400) if arrow else (first, first + 1)
            yield base + 64 * line, struct.pack("<2H", *(pair if enabled else (0x706F, 0x706F)))

    def visibility(self):
        """Run the draw dispatcher and both hand queries, skipping unrelated sprite work."""
        m = self.m
        hooks, passes = [], []

        def skip(cpu, pc, size, name):
            passes.append(name)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        try:
            for name in (DuelDraw.ROTATE, *DuelDraw.PASSES):
                pc = m.addr[name]
                hooks.append(self.cpu.hook_add(UC_HOOK_CODE, skip, name, begin=pc, end=pc))
            for side in (0, 1):
                row = side ^ self.viewer
                for mode, zone, count in ((9, 11, 5), (9, 11, 6), (9, 11, 7), (9, 11, 8),
                                          (10, 11, 5), (10, 11, 7), (9, 10, 8)):
                    enabled = int(zone == 11 and count + (mode == 10) >= self.marker_min)
                    m.store(self.mode, mode)
                    m.store(m.selection, 0x4000 | zone << 1 | side)
                    for player in (0, 1):
                        m.store(m.field + 0x610 + player * 0x144 + 0x11C, count if player == side else 9)
                    flags = [0, 0]
                    flags[row] = enabled
                    for slot, flag in enumerate(flags):
                        m.store(m.field + 0x970 + 4 * slot, 1 - flag)
                    for window in (0, 1):
                        m.store(m.addr["data_ov003_022952e4"], window)
                        m.store(m.field + 0x914, 1)
                        self.calls.clear()
                        passes.clear()
                        m.arm("DuelField_Draw", m.field)
                        expected = [DuelDraw.ROTATE, *DuelDraw.PASSES]
                        if window:
                            expected.remove(DuelDraw.PASSES[2])
                        expect("field draw order", passes, expected)
                        check("window suppresses pass", m.read32(m.field + 0x914), 1 - window)
                        rows = [] if window else [self.viewer, self.viewer ^ 1]
                        expect("only changed hand rows", self.calls, [
                            ("DuelField_SetHandMarkers", m.field, slot, flags[slot]) for slot in rows
                        ])
                        for slot, flag in enumerate(flags):
                            check("selected hand", m.read32(m.field + 0x970 + 4 * slot), flag)
                        m.verify([], [copy for slot in rows for arrow in (0, 1)
                                      for copy in self.tiles(slot, arrow, enabled=flags[slot])])
        finally:
            for hook in hooks:
                self.cpu.hook_del(hook)

    def boundaries(self):
        m, row = self.m, self.side ^ self.viewer
        y = (176, 0)[row]
        for enabled in (0, 1):
            m.arm("DuelField_SetHandMarkers", m.field, row, enabled)
            m.verify([], [copy for a in (0, 1) for copy in self.tiles(row, a, enabled=enabled)])
            for arrow, x in enumerate(self.marker_x):
                for dx, dy in ((-1, 8), (17, 8), (8, -1), (8, 17), (0, 0), (16, 16)):
                    hit = enabled and 0 <= dx <= 16 and 0 <= dy <= 16
                    check("arrow bounds", m.arm("DuelField_TouchHandMarker", m.field, self.side,
                                               arrow, x + dx, (y + dy) & 0xFFFFFFFF), int(hit))
                    m.verify([], self.tiles(row, arrow, pressed=True) if hit else [])
                    m.arm("DuelField_UpdateHandMarkers", m.field)
                    m.verify([], self.tiles(row, arrow) if hit else [])

    def controls(self):
        """Check the related list resets and the silent and audible feedback paths."""
        m, control = self.m, self.control
        slots = control + 0x48
        saved = bytes(self.cpu.mem_read(control, 0x80))
        flags = m.field + 0x8B0
        for offset, name in ((4, "func_ov003_0217a0f4"), (8, "func_ov003_0217a148")):
            for enabled in (0, 1):
                self.cpu.mem_write(control, saved)
                m.store(control + offset, 1 - enabled)
                m.store(control + 0xC, 0xABCD4057)
                m.store(control + 0x78, 7)
                m.store(control + 0x7C, 3)
                self.cpu.mem_write(flags, b"\xAA" * 8)
                m.arm(name, control, enabled)
                check("control flag", m.read32(control + offset), enabled)
                check("reset zone", m.read32(control + 0xC), 0xABCD407F)
                expect("reset slots", self.cpu.mem_read(slots, 28), b"\xFF" * 28)
                expect("reset counts", self.cpu.mem_read(control + 0x78, 8), bytes(8))
                clear = offset == 4 and enabled
                expect("reset masks", self.cpu.mem_read(flags, 8), bytes(8) if clear else b"\xAA" * 8)

        for name, sounds in (("func_ov003_0217a184", []), ("func_ov003_0217a224", [74])):
            for count, delay in ((0, 0), (2, 0), (2, 9)):
                self.cpu.mem_write(control, saved)
                m.store(control + 0x78, count)
                m.store(m.state + 0x120, 0)
                m.store(m.state + 0x124, delay)
                for slot, value in ((0, 3), (1, 7), (0, -1)):
                    m.arm("func_ov003_021795a8", control, slot, value)
                m.arm(name, control, 0)
                expect("retained entries", self.cpu.mem_read(slots, 8), struct.pack("<2I", 3, 7))
                check("feedback active", m.read32(m.state + 0x120), int(bool(count)))
                check("feedback delay", m.read32(m.state + 0x124), max(6, delay) if count else delay)
                state = (4, 0xFFFFFFFF, 2) if count else (0, 0, 0)
                expect("list state", struct.unpack("<3I", self.cpu.mem_read(control + 0x64, 12)), state)
                expect("feedback sound", self.sounds, sounds if count else [])
                self.sounds.clear()
        m.verify([], [])

    def observe_answer(self, cpu, pc, size, data):
        # Type 7 stores only zone + index. Check all four arguments before
        # the linked handler discards the side and action.
        self.answers.append(tuple(cpu.reg_read(reg) for reg in ARGS))

    def check_answer(self, index, accepted):
        m, query = self.m, self.query
        expect("hand answer", self.answers, [(self.side, 11, index, 11)] if accepted else [])
        self.answers.clear()
        check("query type", m.read32(query + 0x4C), 0 if accepted else 7)
        check("query ready", m.read32(query + 0x58), int(accepted))
        check("query result", m.read32(self.result), 11 + index if accepted else 0)

    def replay(self, index, output, record):
        m, query = self.m, self.query
        player = m.addr["data_ov003_02299114"]
        cursor = m.addr["data_020b9904"]
        # Suppress recording as the reader calls the same query handler.
        m.store(player + 8, 4)
        for viewer, mode in ((self.viewer, 0), (self.viewer ^ 1, 1), (self.viewer, 1)):
            m.store(cursor, output)
            m.store(m.state + 0x1A0, 0)
            m.store(query + 0x4C, 7)
            m.store(query + 0x58, 0)
            m.store(self.result, 0)
            check("hand playback", m.call("func_ov003_0219e684", viewer, mode), 0)
            # Mode 1 reads all four bytes even for the other player.
            check("playback cursor", m.read32(cursor), output + 4 * mode)
            check("playback count", m.read32(m.state + 0x1A0), mode)
            self.check_answer(index, mode == 1 and viewer == self.viewer)
            expect("unchanged record", self.cpu.mem_read(output - 1, 6), record)
            m.verify([], [])

    def release(self, sample, index, card, *, deferred=False, changed=False, count=2):
        m, control = self.m, self.control
        row = self.side ^ self.viewer
        cid, _, frame, _ = card
        column = index - 3
        x = 44 + row + 24 * (6 - column if row else column) + 8
        y = (184, 8)[row] + (0 if deferred else 2)
        output = TEMP + 0x200
        cursor = m.addr["data_020b9904"]
        m.store(m.addr["data_020b9900"], output)
        m.store(cursor, output)
        self.cpu.mem_write(output - 1, b"\xCC" * 6)
        m.store(control + 0x78, count)
        self.cpu.mem_write(control + 0x48, struct.pack("<2I", 3, 7))
        # Isolate input from the cache miss and transfer tests.
        m.store(m.cache + CACHE.size, cid)

        def tick(contact, selected, latch, *, moved=False, released=False):
            sample(x, y, contact)
            m.arm("func_ov003_0216d624", m.field)
            check("touch release", m.read32(m.addr["gTouch"] + 0x30), int(released))
            check("cursor", m.read32(m.selection), 0xDEAD0000 | self.location(selected))
            check("saved cursor", m.read32(m.selection + 4), 0xBEEF0000 | self.location(selected))
            check("selection latch", m.read32(m.field + 0x8C0), latch)
            check("window after tap", m.read32(self.hand + 0x120), 3)
            if not released:
                self.check_answer(index, False)
                check("pending record", m.read32(cursor), output)
                expect("tap sound", self.sounds, [73] if moved else [])
                self.sounds.clear()
                self.windows(3, refresh=False)
                m.verify([], [])

        # Reusing the last release's Y coordinate delays both edges by one sample.
        if deferred:
            tick(1, 9, 0)
        tick(1, index, 0, moved=True)
        if deferred:
            tick(0, index, 1)
        if changed:
            # Inject a different saved selection immediately before release.
            m.store(m.selection + 4, 0xBEEF0000 | self.location(9))
        tick(0, index, 0, released=True)

        accepted = not changed and index in self.CHOICES[self.side]
        feedback = not accepted and (changed or deferred) and count > 0
        self.check_answer(index, accepted)
        check("control enabled", m.read32(control), int(not accepted))
        check("control entries", m.read32(control + 0x78), 0 if accepted else count)
        check("feedback active", m.read32(m.state + 0x120), int(feedback))
        check("feedback delay", m.read32(m.state + 0x124), 6 if feedback else 0)
        expected = (4, 0xFFFFFFFF if changed else 0, 2) if feedback else (0, 0, 0)
        expect("feedback state", struct.unpack("<3I", self.cpu.mem_read(control + 0x64, 12)), expected)
        expect("release sound", self.sounds, [74] if accepted or feedback else [])
        self.sounds.clear()
        check("action cursor", m.read32(cursor), output + 4 * accepted)
        check("action count", m.read32(m.state + 0x1A0), int(accepted))
        if not accepted:
            self.windows(3, refresh=False)
            expect("no action", self.cpu.mem_read(output - 1, 6), b"\xCC" * 6)
            m.verify([], [])
            return

        expect("cleared field masks", self.cpu.mem_read(m.field + 0x8B0, 8), bytes(8))
        expect("empty controls", self.cpu.mem_read(control + 0x48, 28), b"\xFF" * 28)
        expect("no rescan", self.queries, [])
        m.verify([] if row else [("request", m.cache, frame, cid)] * 7, [])
        action = struct.pack("<BBH", 1 | self.viewer << 7, 11, self.location(index) & 0x3FFF)
        record = b"\xCC" + action + b"\xCC"
        expect("hand action", self.cpu.mem_read(output - 1, 6), record)
        self.replay(index, output, record)

    def releases(self, sample, records):
        m = self.m
        touch = m.addr["gTouch"]
        panel = bytes(self.cpu.mem_read(touch, 0x3C))
        initial = bytes(self.cpu.mem_read(m.state, self.result + 4 - m.state))
        blocked, allowed = ((5, 4), (4, 6))[self.side]
        # At start 3 each of these cards has the opposite permission to
        # the same column at start 0. Also accept an index beyond column 6.
        for index, options in (
            (blocked, {}), (blocked, {"deferred": True, "count": 0}),
            (blocked, {"deferred": True}), (allowed, {"changed": True}),
            (allowed, {}), (7 + self.side, {"deferred": True}),
        ):
            self.release(sample, index, records[index], **options)
            self.cpu.mem_write(m.state, initial)
            self.cpu.mem_write(touch, panel)

    def movement(self, sample, repeat):
        m, row = self.m, self.side ^ self.viewer
        arrow = 1 - row
        x, y = self.marker_x[arrow] + 8, (184, 8)[row]
        keys = m.addr["gDuelSetup"] + 0x58
        m.store(m.selection, 0xDEAD0000 | self.location(6))
        m.store(m.selection + 4, 0xBEEF0000 | self.location(6))
        m.arm("func_ov003_0216d24c", m.field, 0)
        self.windows(0, refresh=True)

        def tick(contact, index, first, timer, *, moved=False, refresh=False, writes=(), key=0):
            sample(x, y, contact)
            self.cpu.mem_write(keys, struct.pack("<H", key))
            m.arm("func_ov003_0216d624", m.field)
            check("hand repeat", m.read32(m.field + 0x978), timer & 0xFFFFFFFF)
            check("cursor", m.read32(m.selection), 0xDEAD0000 | self.location(index))
            check("saved cursor", m.read32(m.selection + 4), 0xBEEF0000 | self.location(index))
            self.windows(first, refresh=refresh)
            expect("cursor sound", self.sounds, [73] if moved else [])
            self.sounds.clear()
            m.verify([], writes)

        # Hold through a wrap. Only the initial press and release write BG0.
        for index in (7, 8, 9, 0):
            first = max(0, index - 6)
            tick(1, index, first, 2, moved=True, refresh=True,
                 writes=self.tiles(row, arrow, pressed=True) if index == 7 else [])
            if index:
                for elapsed in range(1, repeat):
                    tick(1, index, first, 1 if repeat == 2 else elapsed - repeat)
            else:
                # Interrupt an extended wait before testing the first D-pad sample.
                if repeat > 2:
                    tick(1, index, first, 1 - repeat)
                tick(0, index, first, 1, writes=self.tiles(row, arrow))

        # Reverse across the seam with the D-pad and move within the window.
        back, forward = (0x10, 0x20) if row else (0x20, 0x10)
        tick(0, 9, 3, 0, moved=True, refresh=True, key=back)
        tick(0, 8, 3, 0, moved=True, key=back)
        tick(0, 9, 3, 0, moved=True, key=forward)
        tick(0, 0, 0, 0, moved=True, refresh=True, key=forward)
        tick(0, 0, 0, 0)

        # After using the D-pad the second sample selects the middle card.
        x = 128
        tick(1, 0, 0, 0)
        tick(1, 3, 0, 0, moved=True)
        tick(0, 3, 0, 0)
        check("deferred release", m.read32(m.field + 0x8C0), 1)
        tick(0, 3, 0, 0)
        check("completed release", m.read32(m.field + 0x8C0), 0)

        # Scroll back to the last window before testing card confirmation.
        for index in (2, 1, 0, 9):
            tick(0, index, 3 if index == 9 else 0, 0, moved=True, refresh=index == 9, key=back)
        tick(0, 9, 3, 0)

    def run(self, records, viewer, repeat=2):
        cards = [cid for cid, *_ in records]
        check("cursor fixture size", len(cards), 10)
        m = self.m
        self.viewer = viewer
        self.queries, self.sounds = [], []
        self.control = control = m.addr["data_ov003_02296df8"]
        self.query = query = query_state(m.addr)
        self.result = m.addr["gDuelFieldSelection"] + 4
        self.answers = []
        answer = m.addr["func_ov003_0224c28c"]
        self.cpu.hook_add(UC_HOOK_CODE, self.observe_answer, begin=answer, end=answer)
        callback = TEMP + 0x100
        for name, pc in (("query", callback), ("sound", m.addr["func_02034b80"])):
            self.cpu.hook_add(UC_HOOK_CODE, self.intercept, name, begin=pc, end=pc)
        m.store(m.addr["data_ov003_02299114"] + 4, viewer)
        m.store(query + 0x4C, 7)
        m.store(query + 0x74, viewer)
        m.store(m.addr["gDuelFieldSelection"] + 0xC, callback)
        for side in (0, 1):
            self.side, self.hand = side, m.field + 0x610 + 0x144 * side
            m.arm("func_ov003_0215201c", self.hand, side)
            self.reset(cards)
            m.store(m.addr["gDuelState"] + 0xB3C * side + 0xC, len(cards))
            m.store(m.field + 0x8B0 + side * 4, 0xFFFF0000 | self.LOW[side])

        for enabled in (0, 1):
            m.store(control, enabled)
            m.arm("func_ov003_0216d24c", m.field, 0)
            for side in (0, 1):
                check("control and query gates", m.read32(m.field + 0x8B0 + side * 4),
                      self.LOW[side] | (0 if enabled else 0xFFFF0000))
            expect("inactive callback", self.queries, [])
        m.store(query + 0x54, 1)
        for side in (0, 1):
            with tutorial_panel(self.cpu, m.addr, lambda _: m.call("Touch_Update"), m.store) as sample:
                self.side, self.hand = side, m.field + 0x610 + 0x144 * side
                self.dispatch(cards)
                self.boundaries()
                self.movement(sample, repeat)
                self.releases(sample, records)
                self.reset(cards)
        self.controls()
        self.visibility()
