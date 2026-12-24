"""Check the linked field display during Machina Cannon's payments and summon."""

import struct

import bgmap
import ntbg
from check_card_pictures import ASSET
from check_display_cells import expect
from check_duel_hand import BG, TEMP
from check_phase_display import SUB_OBJ, SUB_PALETTE, phase_transfers
from check_shift import check

COUNT_TILES = BG + 0x4C40
SUB = {SUB_PALETTE: 0x05000600, SUB_OBJ: 0x06600000}
UPDATE_FIELD = "func_ov003_0216d624"


class SummonDisplay:
    def __init__(self, machine, viewer, cannon):
        self.m = m = machine
        self.viewer = viewer
        self.cannon = cannon
        self.grave = m.field + 0x418 + viewer * 0x150
        self.view = m.addr["data_ov003_0229777c"] + 0xC0C
        self.slots = m.addr["sCardInfoSlots"]
        m.cpu.mem_map(0x05000000, 0x1000)
        m.cpu.mem_map(SUB[SUB_OBJ], 0x20000)
        # Supply the first number sheet from the duel loader and initialize
        # both graveyards as in the field constructor (zone 14).
        self.digits = ntbg.decode(m.files["/duel2d/mini_num_bg.lz5bg"])
        m.cpu.mem_write(TEMP + 0x1000, self.digits)
        m.store(m.state + 0x1A4, TEMP + 0x1000)
        for side in (0, 1):
            m.arm("func_ov003_021521dc", m.field + 0x418 + side * 0x150, side, 14)
        m.arm(UPDATE_FIELD, m.field)
        check("initial Cannon flag", m.call("Card_TestFlag2", cannon), 0)

    def hands(self, hands):
        m = self.m
        for side, cards in enumerate(hands):
            hand = m.field + 0x610 + 0x144 * side
            check("display hand size", m.read32(hand + 0x11C), len(cards))
            for i in range(7):
                entry = hand + 40 * i
                check("active hand slot", m.cpu.mem_read(entry, 1)[0], int(i < len(cards)))
                if i < len(cards):
                    location = 0x16 | side | i << 6 | (side == self.viewer) << 14
                    expect("hand location and CID", struct.unpack("<HI", m.cpu.mem_read(entry + 10, 6)),
                           (location, cards[i] & 0x3FFF))

    def before(self, code, hands):
        m = self.m
        if code in (62, 44):
            self.hands(hands)
            check("movement guard", m.read32(m.addr["data_ov003_02296df8"] + 0x84), 0)
            # Capture the source before DuelHand_Remove compacts the display.
            index = 2 if code == 62 else 0
            source = m.field + 0x610 + self.viewer * 0x144 + index * 40
            self.start = struct.unpack("<hh", m.cpu.mem_read(source + 6, 4))
        if code == 62:
            m.cpu.mem_write(COUNT_TILES, b"\xCC" * 256)
        if code in (44, 68):
            # Require both refreshes to write their own slots, tiles and palette.
            for slot in (0, 4, 5, 8):
                m.store(self.slots + slot * 4, 0)
            for address in (m.field + 0x944, m.field + 0x950, m.state + 0x1B8):
                m.store(address, 0)
            self.events = len(m.events)
            self.writes = len(m.writes)

    def icons(self):
        m = self.m
        expect("card info slots", struct.unpack("<9I", m.cpu.mem_read(self.slots, 36)),
               (1, 0, 0, 0, 1, 1, 0, 0, 1))
        for offset in (0x944, 0x950):
            check("cleared field index", m.read32(m.field + offset), 0xFFFFFFFF)
        check("info refresh", m.read32(m.state + 0x1B8), 1)
        events, writes, copies = [], [], {}
        for op, *args in phase_transfers(0, m.files, False, icons_only=True):
            if op == "File_Load":
                path, member, _ = args
                events.append(("file", path, 4, 0))
            elif op == "release":
                events.append(("free", ASSET))
            else:
                source, offset, data = args
                events.append(("DC_FlushRange", ASSET + source - member, len(data)))
                dest = SUB[op] + offset
                writes.extend(range(dest, dest + len(data)))
                copies[dest] = data  # Both palettes go to the same bank.
        expect("icon loads", m.events[self.events:], events)
        actual = [a for a in m.writes[self.writes:] if a < BG or a >= SUB[SUB_OBJ]]
        if sorted(actual) != sorted(writes):
            raise SystemExit("unexpected sub-screen icon or palette writes")
        for dest, data in copies.items():
            if m.cpu.mem_read(dest, len(data)) != data:
                raise SystemExit(f"icon data mismatch at {dest:#x}")

    def count(self, size):
        # The 5x7 glyph starts at (11, 6) in a 2x2 sheet of 8bpp tiles.
        start = bgmap.layout(self.digits).tile_start + size * 64
        tiles = bytearray(256)
        for y in range(7):
            tile_y, pixel_y = divmod(y + 6, 8)
            row = (tile_y * 2 + 1) * 64 + pixel_y * 8 + 3
            tiles[row:row + 5] = self.digits[start + y * 8:start + y * 8 + 5]
        if self.m.cpu.mem_read(COUNT_TILES, 256) != tiles:
            raise SystemExit(f"wrong graveyard digit for {size} payments")

    def move(self, entry, dest, cid, target, ticks):
        m = self.m
        x, y = self.start
        tx, ty = target
        for counter in (*range(ticks, 0, -1), -1, 0):
            angle = 24 if not counter and dest & 0x8000 else 0
            record = struct.unpack("<BxBBxbhhHI", m.cpu.mem_read(entry, 16))
            expect("moving card", record, (1, angle, 8, counter, x, y, dest, cid))
            check("movement poll", m.arm("func_ov003_0214b490", 24), int(counter != 0))
            if counter:
                m.arm(UPDATE_FIELD, m.field)
                # The first update consumes one tick at the hand coordinates.
                # ARM signed division rounds the next offsets toward zero.
                if counter == -1:
                    x, y = target
                elif counter < 8:
                    x = tx + int((x - tx) * counter / (counter + 1))
                    y = ty + int((y - ty) * counter / (counter + 1))

    def after(self, code, messages, hands, graves):
        m, side = self.m, self.viewer
        if code in (44, 68):
            self.icons()
        if code == 68:
            self.hands(hands)
        if code not in (62, 44):
            return
        self.hands(hands)
        dest = messages[0][3]
        paid = graves[side]
        check("display graveyard", m.read32(self.grave + 80), 0x401C | side | len(paid) << 16)
        check("Cannon flag", m.call("Card_TestFlag2", self.cannon), int(code == 44))
        if code == 62:
            cid = paid[-1] & 0x3FFF
            expect("payment view", struct.unpack("<3I", m.cpu.mem_read(self.view, 12)), (12, 0, cid))
            if len(paid) > 1:
                previous = struct.unpack("<HI", m.cpu.mem_read(self.grave + 40 + 10, 6))
                expect("previous payment", previous, (dest - 64, paid[-2] & 0x3FFF))
            self.count(len(paid))
            self.move(self.grave, dest, cid, (223, 120), 8)
        else:
            slot = (dest >> 1) & 31
            entry = m.field + 0x1B8 * side + 40 * slot
            selection = slot << 1 | side
            check("summon selection", m.read32(m.selection), selection << 16 | 0x4000 | selection)
            effect = m.addr["data_ov003_022956c4"] + 0xCE8
            expect("summon effect", struct.unpack("<2I", m.cpu.mem_read(effect, 8)), (6, 4))
            expect("summon view", struct.unpack("<2I", m.cpu.mem_read(self.view, 8)), (1, 1))
            self.move(entry, dest, self.cannon, (62 + 33 * slot, 123), 0)
        self.hands(hands)
