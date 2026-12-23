"""Follow overlay 3 hand costs and Fengsheng Mirror through a type 8 answer."""

import struct

from check_card_pictures import CACHE
from check_display_cells import ARGS, expect
from check_duel_hand import TEMP, HandChecks
from check_lesson import tutorial_panel
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

MIRROR = 0x1509
EFFECT = "DuelEffect_FengshengMirror"
POLL = "func_ov003_0219daa4"
# Source CID, predicate suffix, accepted and rejected payment, required count.
COSTS = (
    (0x1D89, "DarkLevel5OrHigher", 0xEE0, 0xFE0, 1),
    (0x1E20, "Monster", 0xED9, 0xD48, 3),
    (0x20B6, "Level8OrHigher", 0xED9, 0xEE0, 1),
    (0x20F7, "Monster", 0x14FE, 0xD48, 1),
    (0x2115, "Water", 0x107B, 0xED9, 1),
    (0x22EB, "SameRace", 0x14FE, 0xED9, 1),
    (0x24DA, "SameRace", 0x1145, 0xED9, 1),
    (0x237C, "Level4OrLower", 0x14FE, 0xED9, 1),
)


class HandSelection(HandChecks):
    def __init__(self, machine):
        super().__init__(machine)
        addr = machine.addr
        self.players = addr["data_ov003_0229ac94"]
        self.query = addr["data_ov003_0229dd94"]
        self.response = addr["data_ov003_0229de14"]
        self.result = addr["data_ov003_0229de94"]
        self.queue = addr["data_ov003_0229a360"] + 8
        self.commands = addr["data_ov003_02299b68"]
        self.scans = []
        self.visits = []
        self.answers = []
        self.messages = []
        for name, symbol in (
            ("scan", "Duel_CountHandMatches"), ("visit", "DuelSelection_FilterOwnHand"),
            ("answer", "func_ov003_0224c28c"), ("notify", "func_ov003_02148aa0"),
            ("sound", "func_02034b80"), ("icon", "func_ov003_0216d1b4"),
        ):
            pc = addr[symbol]
            self.cpu.hook_add(UC_HOOK_CODE, self.trace, name, begin=pc, end=pc)

    def trace(self, cpu, pc, size, name):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        if name == "scan":
            self.scans.append(args[0])
        elif name == "visit":
            self.visits.append(args[:3])
        elif name == "answer":
            self.answers.append(args)
        elif name == "notify":
            self.messages.append(args)
            if args[0] != 54:
                return
        if name in ("sound", "icon", "notify"):
            cpu.reg_write(ARGS[0], int(name == "notify"))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def costs(self, viewer):
        m = self.m
        scratch = m.addr["data_ov003_02298a28"]
        for cid, predicate, valid, invalid, count in COSTS:
            for enough in (False, True):
                # The opposite side always has enough. The source at slot zero
                # must not pay its own cost, even if it matches the predicate.
                for side in (0, 1):
                    self.side = side
                    last = valid if enough or side != viewer else invalid
                    self.backing([cid] + [valid] * (count - 1) + [last])
                    m.store(self.players + side * 0xB3C + 12, count + 1)
                before = self.cpu.mem_read(scratch, 0x40)
                self.scans.clear()
                flags = m.call("func_ov003_0225e51c", viewer, viewer)
                check(f"hand cost {cid:#x}", flags, 4 if enough else 0)
                expect("payment scan", self.scans, [m.addr["DuelHandCost_" + predicate] | 1])
                expect("restored effect context", self.cpu.mem_read(scratch, 0x40), before)

    def consume(self, *expected):
        check("one command", self.m.read32(self.queue), 1)
        expect("queued command", struct.unpack("<4H", self.cpu.mem_read(self.commands, 8)), expected)
        # Model the queue drain. No command handler or rendering runs here.
        self.m.store(self.queue, 0)

    def update(self, step, active=1):
        m = self.m
        check("selection update", m.call("DuelSelection_Update"), 1)
        check("selection step", m.read32(self.response + 0x78), step)
        check("selection active", m.read32(self.response + 0x6C), active)

    def prompt(self, viewer, target):
        m, q = self.m, self.query
        own = target == viewer
        callback = m.addr["DuelSelection_FilterOwnHand" if own else "DuelSelection_FilterOtherHand"] | 1
        self.update(1)
        expect("hand count", self.scans, [callback] if own else [])
        order = [(side, 11, i) for side in (0, 1) for i in range(10)]
        expect("hand enumeration", self.visits, order if own else [])
        expect("selection message", self.messages, [(54, 0, 41 if own else 244, 0)])
        if not own:
            self.update(2)
            self.consume(0x53 | target << 15, 1, 0, 0)
            m.store(self.players + target * 0xB3C + 0x120, 2)
            self.update(3)
        check("type 8 callback", m.read32(self.response + 12), callback)
        expect("query", struct.unpack("<4I", self.cpu.mem_read(q + 0x4C, 16)), (8, 0, 0, 0))
        check("query CID", m.read32(q + 0x60), MIRROR)
        check("choosing side", m.read32(q + 0x74), viewer)
        self.messages.clear()
        for _ in range(2):
            check("pending answer", m.call(POLL), 1)
        expect("single prompt", self.messages, [(4, 8, MIRROR, 0)])
        for side in (0, 1):
            mask = 0x120000 if side == target else 0
            check("visible Spirits", m.read32(m.field + 0x8B0 + side * 4), mask)
            for index in range(10):
                allowed = side == target and index in (2, 4, 7)
                check("Spirit filter", m.call("func_ov003_0224bc40", side, 11, index), 0x800 if allowed else 0)
            check("field excluded", m.call("func_ov003_0224bc40", side, 1, 0), 0)

    def touch(self, viewer, target, cards):
        m, q = self.m, self.query
        output, cursor = TEMP + 0x200, m.addr["data_020b9904"]
        m.store(m.addr["data_020b9900"], output)
        m.store(cursor, output)
        self.cpu.mem_write(output - 1, b"\xCC" * 6)
        row = viewer ^ target
        with tutorial_panel(self.cpu, m.addr, lambda _: m.call("Touch_Update"), m.store) as sample:
            for index in (5, 4):
                # Change Y between taps so each edge takes a single sample.
                column = index - 3
                x = 52 + row + 24 * (6 - column if row else column)
                y = (184, 8)[row] + 2 * (index == 5)
                m.store(m.cache + CACHE.size, cards[index])
                for contact in (1, 0):
                    sample(x, y, contact)
                    m.arm("func_ov003_0216d624", m.field)
                    accepted = index == 4 and not contact
                    expect("release", self.answers, [(target, 11, 4, 11)] if accepted else [])
                    check("record cursor", m.read32(cursor), output + 4 * accepted)
                    check("query type", m.read32(q + 0x4C), 0 if accepted else 8)
                    check("answer ready", m.read32(q + 0x58), int(accepted))
        action = struct.pack("<BBH", 1 | viewer << 7, 11, 4 << 6 | 22 | target)
        expect("type 8 action", self.cpu.mem_read(output - 1, 6), b"\xCC" + action + b"\xCC")
        check("absolute index", m.read32(self.response), 4)
        expect("answer card", struct.unpack("<3I", self.cpu.mem_read(q + 0x64, 12)), (cards[4], 8 | target, 11))
        check("answer consumed", m.call(POLL), 0)
        check("poll reset", m.read32(q + 0x54), 0)

    def mirror(self, viewer, own):
        m = self.m
        target = viewer if own else viewer ^ 1
        cards = [0x1DA5, 0xD48, 0x14FD, 0xED9, 0x14FE, 0x110E, 0x1CCB, 0x1504, 0xDC0, 0xF08]
        m.store(m.addr["data_ov003_02299114"] + 4, viewer)
        m.store(m.addr["data_0212606c"] + 0x438, 0x2000)
        for side in (0, 1):
            self.side = side
            self.hand = m.field + 0x610 + 0x144 * side
            m.arm("func_ov003_0215201c", self.hand, side)
            self.reset(cards, 3)
            m.store(self.players + side * 0xB3C + 12, len(cards))
        ctx, stage = TEMP + 0x800, m.addr["data_ov003_0229aafc"] + 0x70
        m.store(ctx, MIRROR | viewer << 16)
        m.store(stage, 128)
        if own:
            self.cpu.mem_write(ctx + 15, b"\x01")
            m.store(ctx + 0x24, 0x12DA)  # Mystical Refpanel
        count = self.players + target * 0xB3C + 12
        for size, expected in ((0, 0), (2, 100), (10, 127)):
            m.store(count, size)
            check("Fengsheng Mirror", m.call(EFFECT, ctx), expected)
            check("job started", m.read32(self.response + 0x6C), int(size == 10))
        job = struct.unpack("<4I", self.cpu.mem_read(self.response + 0x70, 16))
        argument = MIRROR if own else MIRROR | (1 << 16)
        expect("selection job", job, (viewer, 7 if own else 6, 0, argument))
        self.prompt(viewer, target)
        self.touch(viewer, target, cards)
        step = 2 if own else 4
        self.update(step)
        saved = struct.unpack("<2H", self.cpu.mem_read(self.result + 6, 4))
        expect("saved choice", saved, (4, (8 | target) if own else 0))
        self.update(step + 1)
        self.consume(0x28 | target << 15, 11, 8 | target, 0)
        if not own:
            self.update(6)
            self.consume(0x53 | target << 15, 0, 0, 0)
            m.store(self.players + target * 0xB3C + 0x120, 0)
        self.update(3 if own else 6, active=0)
        m.store(stage, 127)
        check("effect continuation", m.call(EFFECT, ctx), 0)
        self.consume(0x3E, (0x216, 0x257)[target], 0x5C | target, 1)
