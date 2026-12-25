"""Check the field pass during Machina Cannon placement and command 44 in check_card_preview.py."""

import struct

from check_card_pictures import COUNT, PICTURE, TILES, transfer
from check_display_cells import VRAM, expect, paint
from check_shift import check


class SummonField:
    """Track first-use thumbnail slots and the indicator already painted in each hand slot."""

    def __init__(self, m, viewer, cannon, automatic):
        self.m = m
        self.viewer = viewer
        self.cannon = cannon
        self.automatic = automatic
        self.pictures = {}
        self.hand = []
        self.clock = None
        m.load_object_sheets()

    def begin(self):
        self.objects = []
        self.events = []
        self.writes = []
        self.copies = {}

    def picture(self, card):
        cid = card & 0x3FFF
        if cid not in self.pictures:
            offset = len(self.pictures) * TILES
            self.pictures[cid] = offset
            raw, reads = self.m.read_picture(self.m.records[cid])
            self.events.extend(reads)
            self.events.extend(transfer(PICTURE + len(raw) - TILES, offset, TILES))
            self.events.append(("free", PICTURE))
            self.copies[VRAM + offset] = raw[-TILES:]
        return 0x3800 + self.pictures[cid] // 128

    def indicator(self, tile, size, *, level=None, defense=None):
        """One hand icon or the field's level and pre-activation ATK/DEF."""
        dest = VRAM + tile * 128
        image = bytearray(size)
        self.copies[dest] = image

        def blit(source, x, y, width, height):
            self.events.extend([("alloc", 6 if width == 8 else 4, 4, 0), ("free", PICTURE)])
            for off, length, _ in paint(image, source, 4, 4, x, y, width, height):
                self.writes.extend(range(dest + off, dest + off + length))

        def digit(value, x, y):
            blit(self.m.digits[0x84 + 32 * value:], x, y, 5, 7)

        if defense is not None:
            blit(self.m.icons[0x220 if defense else 0x240:], 1, 24, 8, 8)
            stat = 2200 if defense else 0
            for i, value in enumerate(reversed(str(stat))):
                digit(int(value), 26 - 4 * i, 25)
        if level is not None:
            x = 20 if defense is not None else 16
            digit(level, x + 7, 1)
            blit(self.m.icons[0x280:], x, 0, 8, 8)
        else:
            blit(self.m.icons[0x160:], 19, 0, 8, 8)

    def hands(self, hands, priority):
        for side, cards in enumerate(hands):
            for i, card in enumerate(cards):
                dx = 12 * (2 * i + 1 - len(cards))
                tile = 0x1FC + 7 * side + i
                if side == self.viewer:
                    x = 112 + dx
                    cid = card & 0x3FFF
                    if i >= len(self.hand) or self.hand[i] != cid:
                        level = {self.cannon: 8, 0xED9: 8, 0x1145: 4, 0xD48: None}[cid]
                        self.indicator(tile, 128, level=level)
                    self.objects.append((0x40A6, 0x4000 | x, 0xB400 + tile + priority))
                    self.objects.append((0x20A6, 0x8000 | x, self.picture(card)))
                else:
                    if not self.hand:
                        self.copies[VRAM + tile * 128] = bytes(128)
                    self.objects.append((0x20F2, 0xB000 | (112 - dx), 0x3990 + 8 * side))
        self.hand = [card & 0x3FFF for card in hands[self.viewer]]

    def cursor(self, target, zone, rotated=False):
        own = target == self.viewer
        x = 62 + 33 * (zone if own else 4 - zone)
        y = 123 if own else 69
        self.objects.append((y - 16, 0x8000 | (x + 3), 0x17D8))
        if rotated:
            self.objects.append((0x100 | (y - 33), 0xC200 | (x - 32), 0x0A0D))
        else:
            self.objects.append((y - 32, 0xC000 | (x - 32), 0x0A0D))
        # 0x0216B25C fades both BGR555 entries toward white at tick 8 mod 32.
        weight = min(abs((self.clock & 31) - 8), 8)

        def fade(rgb):
            return sum((31 + (value - 31) * weight // 8) << (5 * i) for i, value in enumerate(rgb))

        colors = ((0, 14, 31), (0, 31, 30)) if own else ((31, 3, 18), (31, 24, 28))
        self.copies[0x0500021C] = struct.pack("<HH", *map(fade, colors))

    def grave(self, card, priority):
        self.objects.append((0x4068, 0x40CF, 0xB60C + priority))
        self.objects.append((0x2068, 0x80CF, self.picture(card)))

    def draw_placement(self, hands, grave, tick, target, zone, held, accepted):
        self.begin()
        self.clock = tick
        self.hands(hands, 0)
        self.cursor(target, zone)
        if not accepted:
            for i in range(5):
                frame = (tick if i == held else tick // 2) & 3
                self.objects.append((107, 0x8000 | (46 + 33 * i), 0xABB + 4 * frame))
            expect("placement cursor tiles", self.m.cpu.mem_read(0x06415D80, 0x800), self.m.dialogue.cursor_tiles)
        self.grave(grave[-1], 0)
        self.copies[VRAM + 0x10600] = bytes(128)
        self.draw()

    def draw_summon(self, hands, paid, tick, slot, defense, effects, frame):
        self.begin()
        if self.clock is None:
            self.clock = 1 + 10 * len(paid)
        if tick:
            self.clock += 1
        cards = hands[self.viewer]
        mask = ((1 << (len(cards) - 1)) - 1) << 18 if self.automatic else 0
        for side in (0, 1):
            check("remaining hand mask", self.m.read32(self.m.field + 0x8B0 + side * 4),
                  mask if side == self.viewer else 0)
        if self.automatic:
            # The last payment mask uses the original indices, even after
            # Cannon leaves slot zero. Draw in reverse, clipped to the new hand.
            for i in reversed(range(2, len(cards))):
                x = 112 + 12 * (2 * i + 1 - len(cards))
                self.objects.append((166, 0x8000 | x, 0xABB + 4 * ((self.clock // 2) & 3)))
        hidden = 1 <= tick <= 47
        priority = 0x400 if hidden else 0
        self.hands(hands, priority)
        if not hidden:
            self.cursor(self.viewer, slot, defense and tick >= 48)
        self.grave(paid[-1], priority)
        # Notification 26 moves Cannon before the next field update.
        if tick:
            self.copies[VRAM + 0x10600] = bytes(128)

        x = 46 + 33 * slot if tick else 112 - 12 * len(cards)
        y = 107 if tick else 166
        tile = 0x1C8 + 20 * self.viewer + 4 * slot
        if tick == 1:
            self.indicator(tile, 512, level=8, defense=defense)
        flash = 26 <= tick <= 36
        if not flash:
            self.objects.append((y, 0x8000 | x, 0xB400 + tile + priority))
        picture = self.picture(self.cannon) + (0xC000 if flash else 0)
        if defense and tick:
            self.objects.append((0x216A, 0x8000 | x | ((len(effects) + 1) << 9), picture))
        else:
            self.objects.append((0x2000 | y, 0x8000 | x, picture))
        self.draw(effects, frame)

    def draw(self, effects=(), frame=None):
        m = self.m
        check("field clock", m.read32(m.field + 0x8A4), self.clock)
        events, writes = len(m.events), len(m.writes)
        if frame is None:
            m.arm("func_ov003_0216e444", m.field)
        else:
            frame.draw_field()
        expect("field transfers", m.events[events:], self.events)
        for dest, data in self.copies.items():
            if m.cpu.mem_read(dest, len(data)) != data:
                raise SystemExit(f"field graphics at {dest:#x}, clock {self.clock}")
            self.writes.extend(range(dest, dest + len(data)))
        if sorted(m.writes[writes:]) != sorted(self.writes):
            raise SystemExit(f"field graphics writes at clock {self.clock}")
        m.verify_cache(list(self.pictures) + [0] * (COUNT - len(self.pictures)), [0] * COUNT)
        indices = m.addr["data_ov003_02295140"]
        expect("field rotations", struct.unpack("<2I", m.cpu.mem_read(indices, 8)),
               (len(effects), len(effects) + 1))
        m.managers.upload(m.arm, self.objects, frame.timers if frame else [], effects=effects)
