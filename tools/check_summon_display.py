"""Check the linked field display during Machina Cannon's payments and summon."""

import struct

import bgmap
import ntbg
from check_card_pictures import ASSET
from check_display_cells import ARGS, expect
from check_duel_hand import BG, TEMP
from check_phase_display import SUB_OBJ, SUB_PALETTE, phase_transfers
from check_shift import check
from check_summon_animation import DRAW, SummonAnimation
from unicorn import UC_HOOK_CODE

COUNT_TILES = BG + 0x4C40
SUB = {SUB_PALETTE: 0x05000600, SUB_OBJ: 0x06600000}
UPDATE_FIELD = "func_ov003_0216d624"


class SummonDisplay:
    def __init__(self, machine, viewer, cannon, language):
        self.m = m = machine
        self.viewer = viewer
        self.cannon = cannon
        self.grave = m.field + 0x418 + viewer * 0x150
        self.view = m.addr["data_ov003_0229777c"] + 0xC0C
        self.slots = m.addr["sCardInfoSprites"] + 0x40
        m.cpu.mem_map(0x05000000, 0x1000)
        m.cpu.mem_map(SUB[SUB_OBJ], 0x20000)
        self.animation = SummonAnimation(m, language)
        self.polls = None
        # Read r0 immediately after the dispatcher's poll and the four command polls.
        for caller, offsets in (
            ("func_ov003_021c4028", (0xA,)),
            ("func_ov003_021bc4b8", (0xD0, 0x440)),
            ("func_ov003_021c2e40", (0x70, 0x47C)),
        ):
            for offset in offsets:
                pc = m.addr[caller] + offset
                m.cpu.hook_add(UC_HOOK_CODE, self.poll_result, begin=pc, end=pc)
        # Supply the first number sheet from the duel loader and initialize
        # both graveyards as in the field constructor (zone 14).
        self.digits = ntbg.decode(m.files["/duel2d/mini_num_bg.lz5bg"])
        m.cpu.mem_write(TEMP + 0x1000, self.digits)
        m.store(m.state + 0x1A4, TEMP + 0x1000)
        for side in (0, 1):
            m.arm("func_ov003_021521dc", m.field + 0x418 + side * 0x150, side, 14)
        m.arm(UPDATE_FIELD, m.field)
        check("initial Cannon flag", m.call("Card_TestFlag2", cannon), 0)

    def poll_result(self, cpu, pc, size, data):
        if self.polls is not None:
            self.polls[-1] = (self.polls[-1], cpu.reg_read(ARGS[0]))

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

    def draw_placement(self, hands, grave, tick, target, zone, held, accepted):
        """Draw the field after the notice, then check both OAM uploads and resets."""
        m = self.m
        check("placement field tick", m.read32(m.field + 0x8A4), tick)
        m.arm("func_ov003_0216e444", m.field)
        objects = []
        pictures = {}

        def picture(card):
            # An empty cache on the first draw. Repeated CIDs keep their first slot.
            return 0x3800 + 8 * pictures.setdefault(card & 0x3FFF, len(pictures))

        for side, cards in enumerate(hands):
            for i, card in enumerate(cards):
                dx = 12 * (2 * i + 1 - len(cards))
                if side == self.viewer:
                    x = 112 + dx
                    objects.append((0x40A6, 0x4000 | x, 0xB5FC + 7 * side + i))
                    objects.append((0x20A6, 0x8000 | x, picture(card)))
                else:
                    objects.append((0x20F2, 0xB000 | (112 - dx), 0x3990 + 8 * side))

        # The pointer and ring follow the cursor even on an ineligible row.
        own = target == self.viewer
        x = 62 + 33 * (zone if own else 4 - zone)
        y = 123 if own else 69
        objects.append((y - 16, 0x8000 | (x + 3), 0x17D8))
        objects.append((y - 32, 0xC000 | (x - 32), 0x0A0D))
        if not accepted:
            # One 32x32 4bpp frame spans four 128-byte OBJ character units.
            for i in range(5):
                frame = (tick if i == held else tick // 2) & 3
                objects.append((107, 0x8000 | (46 + 33 * i), 0xABB + 4 * frame))
            expect("placement cursor tiles", m.cpu.mem_read(0x06415D80, 0x800), m.dialogue.cursor_tiles)
        objects.append((0x4068, 0x40CF, 0xB60C))
        objects.append((0x2068, 0x80CF, picture(grave[-1])))
        m.managers.upload(m.arm, objects, [])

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

    def step(self, code, tick, messages, hands, graves):
        m, side = self.m, self.viewer
        dest = messages[0][3]
        paid = graves[side]
        if code == 62:
            polls = [(0, int(2 <= tick <= 9))]
            if tick in (1, 10):
                polls.append((24 if tick == 1 else 0xFFFFFFFF, 0))
            expect("payment polls", self.polls, polls)
            if not tick:
                return
            cid = paid[-1] & 0x3FFF
            if tick == 1:
                self.hands(hands)
                check("Cannon flag before summon", m.call("Card_TestFlag2", self.cannon), 0)
                check("display graveyard", m.read32(self.grave + 80), 0x401C | side | len(paid) << 16)
                expect("payment view", struct.unpack("<3I", m.cpu.mem_read(self.view, 12)), (12, 0, cid))
                if len(paid) > 1:
                    previous = struct.unpack("<HI", m.cpu.mem_read(self.grave + 40 + 10, 6))
                    expect("previous payment", previous, (dest - 64, paid[-2] & 0x3FFF))
                self.count(len(paid))
            else:
                check("payment view cleared", m.read32(self.view), 0)
            counter = 9 - tick if tick < 9 else -1 if tick == 9 else 0
            self.move(self.grave, dest, cid, (223, 120), counter)
            m.arm(DRAW, self.animation.owner)
            return

        polls = [(0, 0)]
        if tick == 0:
            polls.append((0xFFFFFFFF, 0))
        elif tick >= 2:
            polls.append((57, int(tick < 50)))
        expect("summon polls", self.polls, polls)
        slot = (dest >> 1) & 31
        if tick <= 1:
            self.hands(hands)
            entry = m.field + 0x1B8 * side + 40 * slot
            self.move(entry, dest, self.cannon, (62 + 33 * slot, 123), tick - 1)
            selection = slot << 1 | side
            check("summon selection", m.read32(m.selection), selection << 16 | 0x4000 | selection)
            check("Cannon flag", m.call("Card_TestFlag2", self.cannon), tick)
            check("display graveyard", m.read32(self.grave + 80), 0x401C | side | len(paid) << 16)
        effect = self.animation.owner + 0xCE8
        if tick == 1:
            self.icons()
            expect("summon effect", struct.unpack("<2I", m.cpu.mem_read(effect, 8)), (6, 4))
            expect("summon view", struct.unpack("<2I", m.cpu.mem_read(self.view, 8)), (1, 1))
        check("view active", m.read32(self.view), int(1 <= tick < 50))
        if tick:
            stage = 0 if tick == 1 else 11 if tick == 2 else 12 if tick <= 48 else 21
            check("summon stage", m.read32(self.view + 12), stage)
        if 3 <= tick <= 48:
            check("summon view clock", m.read32(self.view + 16), tick - 3)
            check("summon effect clock", m.read32(effect + 8), tick - 3)
        check("effect before draw", m.read32(effect), 6 if 1 <= tick <= 2 else 19 if 3 <= tick <= 48 else 0)
        self.animation.draw(tick, slot)
        if tick == 48:
            check("effect after restore", m.read32(effect), 0)

    def move(self, entry, dest, cid, target, counter):
        x, y = self.start
        angle = 24 if not counter and dest & 0x8000 else 0
        record = struct.unpack("<BxBBxbhhHI", self.m.cpu.mem_read(entry, 16))
        expect("moving card", record, (1, angle, 8, counter, x, y, dest, cid))
        check("movement poll", self.m.arm("func_ov003_0214b490", 24), int(counter != 0))
        # The first update consumes one tick at the hand coordinates.
        # ARM signed division rounds the next offsets toward zero.
        if counter == -1:
            self.start = target
        elif 0 < counter < 8:
            self.start = tuple(t + int((p - t) * counter / (counter + 1)) for t, p in zip(target, (x, y)))
