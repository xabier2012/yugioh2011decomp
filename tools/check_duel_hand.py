"""Run overlay 3 hand edits, scrolling, input and animation on both sides."""

import struct

from check_display_cells import ARGS, expect
from check_shift import check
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
    def __init__(self, machine):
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
            source = self.m.addr["data_ov003_0229ac94"] + self.side * 0xB3C + 0x124 + i * 4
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

    def markers(self, count):
        m, side = self.m, self.side
        enabled = int(count > 7)
        check("hand count", m.read32(self.hand + 0x11C), count)
        expect("marker and HUD calls", self.calls, [
            ("DuelField_SetHandMarkers", m.field, side, enabled),
            (HUD, self.hud, side, 2, 1),
        ])
        self.calls.clear()
        check("marker flag", m.read32(m.field + 0x970 + 4 * side), enabled)
        writes = []
        for row in range(2):
            start = BG + 0x46 + (1 - side) * 0x580 + row * 64
            for pos in (start, start + 0x30):
                writes.extend(range(pos, pos + 4))
            tile = 0x9191 + row * 2
            tiles = (tile, tile + 1, tile + 0x401, tile + 0x400) if enabled else (0x706F,) * 4
            expect("BG0 hand arrows", struct.unpack("<2H44x2H", self.cpu.mem_read(start, 52)), tiles)
        m.verify([], [], writes)

    def edits(self, cards):
        m, hand = self.m, self.hand
        for index in (0, 5, 6, 7, 8, 30, 31, 32, 33):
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

        for count, index in ((1, 0), (7, 2), (8, 0), (9, 7), (34, 30), (34, 31), (34, 32), (34, 33)):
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
