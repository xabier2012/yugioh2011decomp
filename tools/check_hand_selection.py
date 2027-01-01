"""Follow overlay 3 hand selections through discards and special summons."""

import struct

from check_card_pictures import CACHE
from check_display_cells import ARGS, expect
from check_duel_hand import TEMP, HandChecks
from check_lesson import tutorial_panel
from check_shift import check
from check_summon_controls import DEFAULT_PROBE
from check_summon_display import SummonDisplay
from duel_state import query_state
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

MIRROR = 0x1509
CANNON = 0x24DA
COST_JOB = "DuelHandCost_Update"
EFFECT = "DuelEffect_FengshengMirror"
POLL = "func_ov003_0219daa4"
POLL_DIALOGUE = "func_ov003_0219af00"
SUMMON = "func_ov003_02268918"
# Source CID, predicate suffix, accepted and rejected payment, required count.
COSTS = (
    (0x1D89, "DarkLevel5OrHigher", 0xEE0, 0xFE0, 1),
    (0x1E20, "Monster", 0xED9, 0xD48, 3),
    (0x20B6, "Level8OrHigher", 0xED9, 0xEE0, 1),
    (0x20F7, "Monster", 0x14FE, 0xD48, 1),
    (0x2115, "Water", 0x107B, 0xED9, 1),
    (0x22EB, "SameRace", 0x14FE, 0xED9, 1),
    (CANNON, "SameRace", 0x1145, 0xED9, 1),
    (0x237C, "Level4OrLower", 0x14FE, 0xED9, 1),
)


class HandSelection(HandChecks):
    def __init__(self, machine):
        super().__init__(machine)
        addr = machine.addr
        self.players = addr["gDuelState"]
        self.query = query_state(addr)
        self.response = addr["gDuelFieldSelection"]
        self.result = addr["gDuelSelectionResult"]
        self.queue = addr["data_ov003_0229a360"] + 8
        self.commands = addr["data_ov003_02299b68"]
        self.scans = []
        self.recounts = []
        # First instruction after the BL to Duel_CountHandMatches.
        pc = addr[COST_JOB] + 0x256
        self.cpu.hook_add(UC_HOOK_CODE, self.trace, "recount", begin=pc, end=pc)
        # The table dispatcher branches here immediately after BLX to the cost job.
        self.cost_results = []
        pc = addr["func_ov003_02264d9c"] + 0x24
        self.cpu.hook_add(UC_HOOK_CODE, self.trace, "cost result", begin=pc, end=pc)
        self.visits = []
        self.answers = []
        self.messages = []
        self.sounds = []
        self.display = None
        for name, symbol in (
            ("display poll", "func_ov003_0214b490"),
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
        elif name == "recount":
            side = self.m.read32(self.query + 0x74)
            count = self.m.read32(self.players + side * 0xB3C + 12)
            self.recounts.append((args[0], self.m.read32(self.queue), count))
        elif name == "cost result":
            self.cost_results.append(args[0])
        elif name == "visit":
            self.visits.append(args[:3])
        elif name == "answer":
            self.answers.append(args)
        elif name == "notify":
            # The positive instance path formats message 327 into a temporary stack buffer.
            if args[:2] == (54, 37) and args[3]:
                text = bytes(cpu.mem_read(args[2], 0x200)).split(b"\0", 1)[0]
                args = (*args[:2], text + b"\0", args[3])
            self.messages.append(args)
            if self.display is not None and args[0] in (26, 38, 57):
                return
            # Run the mask builder, repeat question, position prompt and placement notice.
            if args[0] == 4 or args[:2] in ((54, 2), (54, 8), (54, 37)):
                return
        elif name == "icon" and self.m.read32(self.query + 0x4C) == 7:
            return  # The placement notice checks the linked cursor load.
        elif name == "display poll" and self.display is not None and self.display.polls is not None:
            self.display.polls.append(args[0])
            return
        elif name == "display poll" and (args[0] == 54 or (args[0] == 24 and self.display is not None)):
            return
        elif name == "sound":
            self.sounds.append(("sound", *args))
        if name in ("sound", "icon", "notify", "display poll"):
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

    def deal(self, viewer, hands, first=0):
        m = self.m
        m.store(m.addr["data_ov003_02299114"] + 4, viewer)
        m.store(m.addr["data_0212606c"] + 0x438, 0x2000)
        self.hands = []
        self.graves = [[], []]
        for side, cards in enumerate(hands):
            self.side = side
            self.hand = m.field + 0x610 + 0x144 * side
            m.arm("func_ov003_0215201c", self.hand, side)
            self.reset(cards, first)
            m.store(self.players + side * 0xB3C + 12, len(cards))
            self.hands.append([cid | side << 14 | i << 23 for i, cid in enumerate(cards)])
        self.zones()

    def zones(self):
        for side in (0, 1):
            player = self.players + side * 0xB3C
            for name, count, offset, cards in (
                ("hand", 12, 0x124, self.hands[side]),
                ("grave", 20, 0x55C, self.graves[side]),
            ):
                check(f"{name} size", self.m.read32(player + count), len(cards))
                # Include empty slots so a stale copy after compaction fails too.
                expected = struct.pack("<10I", *(cards + [0] * (10 - len(cards))))
                expect(f"side {side} {name}", self.cpu.mem_read(player + offset, 40), expected)

    def dispatch(self, command, *messages, discard=None, summon=None):
        m = self.m
        check("one command", m.read32(self.queue), 1)
        packed = struct.pack("<4H", *command)
        expect("queued command", self.cpu.mem_read(self.commands, 8), packed)
        before = len(self.messages)
        self.zones()
        code = command[0] & 0x7FFF
        if self.display is not None:
            self.display.before(code, self.hands)
        steps = {68: (0,), 83: (1, 1), 97: (1,)}.get(code, (1, 2, 2))
        moving = self.display is not None and code in (62, 44)
        if moving:
            steps = (1,) + (2,) * (10 if code == 62 else 50)
        for tick, step in enumerate(steps):
            if moving:
                self.display.animation.update(tick, frame=self.display.frame if code == 44 else None)
                self.display.polls = []
            busy = int(tick + 1 < len(steps))
            check("dispatch", m.call("func_ov003_021c4028"), busy)
            check("queue drained", m.read32(self.queue), 0)
            check("command busy", m.read32(self.queue + 4), busy)
            check("command step", m.read32(self.queue + 8), step)
            if busy:
                expect("active command", self.cpu.mem_read(m.addr["data_ov003_02299b60"], 8), packed)
            if tick == 0 and summon is not None:
                self.hands[summon].pop(0)
            if tick == 1 and discard is not None:
                side, index, flags = discard
                self.graves[side].append(self.hands[side].pop(index) | flags)
            self.zones()
            if moving:
                count = int(code == 44) if tick == 0 else len(messages)
                expect("movement notifications", self.messages[before:], list(messages[:count]))
                self.display.step(code, tick, messages, self.hands, self.graves)
                self.display.polls = None
        expect("command notification", self.messages[before:], list(messages))
        if self.display is not None and code in (62, 44, 68):
            if code == 68:
                self.display.icons()
            self.display.hands(self.hands)

    def reveal(self, side, show):
        flags = self.players + side * 0xB3C + 0x120
        check("initial hand flags", self.m.read32(flags), 0 if show else 6)
        self.dispatch((83 | side << 15, show, 0, 0), (20, side, show, 0))
        check("final hand flags", self.m.read32(flags), 6 if show else 4)

    def discard(self, side, index, instance, reason, *, revealed=False):
        # The command identifies the original instance. Its notification
        # reports the current hand index and the new graveyard index.
        source = 0x16 | side
        dest = 0x401C | side | len(self.graves[side]) << 6
        self.dispatch(
            (62, source | instance << 6, 0x5C | side, reason),
            (26, instance, source | index << 6 | int(revealed) << 14, dest),
            discard=(side, index, 0x80000 if reason else 0),
        )

    def update(self, step, active=1):
        m = self.m
        check("selection update", m.call("DuelSelection_Update"), 1)
        check("selection step", m.read32(self.response + 0x78), step)
        check("selection active", m.read32(self.response + 0x6C), active)

    def visibility(self, active, jurassic):
        """Check individual marks, continuous reveals and the close/shuffle callback."""
        m = self.m
        cards = [0x14FD, 0x14FE, 0x1504, 0xD48, 0x15DC]
        self.deal(active, (cards, cards))
        m.store(self.players + 0x30B4, active)
        player = self.players + active * 0xB3C
        flags = player + 0x120
        # The whole-hand bit wins even for an invalid index. Individual marks
        # must match all nine instance bits, including the owner and high bit.
        node = m.addr["data_ov003_0229d33c"] + 10
        self.cpu.mem_write(player + 0x11A, struct.pack("<H", 1))
        for index in (0, 1):
            m.store(player + 0x124 + index * 4, 0x15DC | index << 14 | 255 << 23)
        for key in (0xFE0, 0x1DB9, 0x12A1):
            for instance in (254, 510, 511):
                self.cpu.mem_write(node, struct.pack("<5H", key, 0, instance, 0, 0))
                for opened in (0, 1):
                    m.store(flags, opened << 1)
                    check("whole hand", m.call("Duel_IsHandRevealed", active), opened)
                    for index in (0, 1, 5, 0xFFFFFFFF):
                        marked = key != 0x12A1 and index < 2 and instance == 510 + index
                        check("hand entry", m.call("Duel_IsHandCardRevealed", active, index), int(opened or marked))
        self.cpu.mem_write(player + 0x11A, bytes(2))
        self.cpu.mem_write(node, bytes(10))
        m.store(flags, 0)
        self.cpu.mem_write(player + 0x124, struct.pack("<5I", *self.hands[active]))

        def place(side, zone, cid=0, status=0):
            slot = self.players + side * 0xB3C + 0x34 + zone * 20
            self.cpu.mem_write(slot, struct.pack("<5I", cid, int(bool(cid)), int(bool(cid)), 0, status))

        def required(*sides):
            for side in (0, 1):
                check("continuous reveal", m.call("Duel_ShouldRevealHand", side), int(side in sides))

        other = active ^ 1
        for cid, zone in ((0x137B, 5), (0x17E7, 0), (0x1CA6, 0), (0x135E, 5)):
            place(other, zone, cid)
            required(active)
            for status in (2, 1 << 26):
                place(other, zone, cid, status)
                required()
            place(other, zone)
        # Clear World checks LIGHT on this side and a local Clear Vice Dragon.
        place(other, 10, 0x215B)
        required()
        place(active, 0, 0x15DC)
        required(active)
        place(active, 1, 0x215A)
        required()
        place(active, 1, 0x215A, 1 << 26)
        required(active)
        place(active, 1)
        place(active, 0, 0x15DC, 1 << 21)
        required()
        place(active, 0)
        place(other, 10)

        # The chosen card and its control occupy different zones.
        bell, world = (0, 0x1340), (10, 0x1AA7)
        enabled, disabled = (world, bell) if jurassic else (bell, world)
        place(other, *disabled)
        required()
        check("no change", m.call("Duel_UpdateHandVisibility"), 0)
        place(other, disabled[0])
        place(other, *enabled, 1 << 26)
        required()
        place(other, *enabled)
        required(0, 1)
        for side in (active, other):
            check("open one hand", m.call("Duel_UpdateHandVisibility"), 1)
            self.reveal(side, 1)
            check("continuous effect prevents closing", m.call("Duel_QueueHandVisibility", side, 0), 0)
        check("both hands open", m.call("Duel_UpdateHandVisibility"), 0)
        check("no duplicate commands", m.read32(self.queue), 0)
        place(other, enabled[0])
        for side in (active, other):
            check("close one hand", m.call("Duel_UpdateHandVisibility"), 1)
            self.reveal(side, 0)
            m.store(self.players + 0x30A8, 0x12345678)
            check("shuffle one hand", m.call("Duel_UpdateHandVisibility"), 1)
            self.shuffle(side)
        check("no further update", m.call("Duel_UpdateHandVisibility"), 0)
        check("queue empty", m.read32(self.queue), 0)

    def shuffle(self, side):
        m = self.m
        check("one shuffle", m.read32(self.queue), 1)
        expect("shuffle seed", struct.unpack("<4H", self.cpu.mem_read(self.commands, 8)),
               (79 | side << 15, 0x5678, 0x1234, 0))
        self.messages.clear()
        before = self.hands[side]
        self.hands[side] = [before[i] for i in (0, 3, 1, 4, 2)]
        for busy in (1, 0):
            check("shuffle dispatch", m.call("func_ov003_021c4028"), busy)
            self.zones()
            check("shuffle flag cleared", m.read32(self.players + side * 0xB3C + 0x120), 0)
            check("updated seed", m.read32(self.players + 0x30A8), 0xE0A1FCBC)
        expect("shuffle notification", self.messages, [(18, side, 0, 0)])

    def hand_requests(self, side, keep_revealed):
        """Check the halfwords passed by all four wrappers and the no-answer branches."""
        m = self.m
        for suffix, args, expected in (
            ("HandPenalty", (0x1FFFF,), (5, 0, 0xFFFF0000)),
            ("OtherHand", (0x116D3, 0x12345), (6, 0, 0x234516D3)),
            ("OwnHand", (0x115DC,), (7, 0, 0x15DC)),
            ("OwnHandWithArg", (0x1216A, 0x10001), (7, 0, 0x1216A)),
        ):
            m.call("DuelSelection_Start" + suffix, side, *args)
            job = struct.unpack("<5I", self.cpu.mem_read(self.response + 0x6C, 20))
            expect(suffix, job, (1, side, *expected))

        # A revealed hand must not change another spell's filter or the upper bits.
        flags = self.players + (side ^ 1) * 0xB3C + 0x120
        m.store(flags, 6)
        for cid, expected in ((0x16D3, 0x2345), (MIRROR, 0x2344 if keep_revealed else 0x2345)):
            m.call("DuelSelection_StartOtherHand", side, cid, 0x2345)
            check("reveal bit", m.read32(self.response + 0x7C), cid | expected << 16)
        m.store(flags, 0)

        # With no Spirits, the count ends job 7 without a prompt.
        self.deal(side, ([0xD48], [0xD48]))
        m.call("DuelSelection_StartOwnHand", side, MIRROR)
        self.update(0, active=0)
        check("no candidate", m.read32(self.result + 6), 0xFFFF)
        for cid in (MIRROR, 0x15DC, 0xDFA, 0x198D):
            for ready, zone in ((0, 11), (1, 1)):
                # Enter the answer step directly with no answer or the wrong zone.
                m.call("DuelSelection_StartOwnHand", side, cid)
                m.store(self.response + 0x78, 1)
                m.store(self.query + 0x58, ready)
                m.store(self.query + 0x6C, zone)
                m.store(self.result + 6, 0xDEADBEEF)
                retry = cid in (MIRROR, 0x15DC)
                self.update(0 if retry else 1, active=int(retry))
                check("retry or cancel", m.read32(self.result + 6), 0xDEADBEEF if retry else 0xFFFF)

    def prompt(self, viewer, target, reveal, already_open):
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
            if already_open:
                check("no redundant reveal", m.read32(self.queue), 0)
            else:
                self.reveal(target, 1)
            self.update(3)
        check("type 8 callback", m.read32(self.response + 12), callback)
        expect("query", struct.unpack("<4I", self.cpu.mem_read(q + 0x4C, 16)), (8, 0, 0, 0))
        query_cid = MIRROR if own or reveal else 29
        check("query CID", m.read32(q + 0x60), query_cid)
        check("choosing side", m.read32(q + 0x74), viewer)
        self.messages.clear()
        for _ in range(2):
            check("pending answer", m.call(POLL), 1)
        expect("single prompt", self.messages, [(4, 8, query_cid, 0)])
        for side in (0, 1):
            mask = 0x120000 if side == target else 0
            check("visible Spirits", m.read32(m.field + 0x8B0 + side * 4), mask)
            for index in range(10):
                allowed = side == target and index in (2, 4, 7)
                check("Spirit filter", m.call("func_ov003_0224bc40", side, 11, index), 0x800 if allowed else 0)
            check("field excluded", m.call("func_ov003_0224bc40", side, 1, 0), 0)

    def touch(self, viewer, target, cards, instance):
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
        expect("answer card", struct.unpack("<3I", self.cpu.mem_read(q + 0x64, 12)), (cards[4], instance, 11))
        check("answer consumed", m.call(POLL), 0)
        check("poll reset", m.read32(q + 0x54), 0)

    def mirror(self, viewer, own, *, duplicate=False, already_open=False, keep_revealed=False):
        m = self.m
        target = viewer if own else viewer ^ 1
        cards = [0x1DA5, 0xD48, 0x14FD, 0xED9, 0x14FE, 0x110E, 0x1CCB, 0x1504, 0xDC0, 0xF08]
        if duplicate:
            cards[2] = cards[4]
        self.deal(viewer, (cards, cards), first=3)
        if duplicate:
            # Swap instances without changing any CID, screen position or eligibility.
            hand = self.hands[target]
            hand[2], hand[4] = hand[4], hand[2]
            self.cpu.mem_write(self.players + target * 0xB3C + 0x124, struct.pack("<10I", *hand))
            self.zones()
        instance = (4 if duplicate else 8) | target
        flags = self.players + target * 0xB3C + 0x120
        if already_open:
            m.call("Duel_QueueHandVisibility", target, 1)
            self.reveal(target, 1)
            self.messages.clear()
        ctx, stage = TEMP + 0x800, m.addr["gDuelEffectDispatch"] + 0x70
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
        reveal = not own and not (already_open and keep_revealed)
        argument = MIRROR | (int(reveal) << 16)
        expect("selection job", job, (viewer, 7 if own else 6, 0, argument))
        self.prompt(viewer, target, reveal, already_open)
        self.touch(viewer, target, cards, instance)
        # Job 6 leaves the second halfword untouched and looks up the instance later.
        self.cpu.mem_write(self.result + 8, b"\xEF\xBE")
        step = 2 if own else 4
        self.update(step)
        saved = struct.unpack("<2H", self.cpu.mem_read(self.result + 6, 4))
        expect("saved choice", saved, (4, instance if own else 0xBEEF))
        self.update(step + 1)
        self.dispatch((40 | target << 15, 11, instance, 0), (25, target, 0x40B, 1))
        if not own:
            self.update(6)
            if reveal:
                self.reveal(target, 0)
            else:
                check("no hide", m.read32(self.queue), 0)
                check("still revealed", m.read32(flags), 6)
        self.update(3 if own else 6, active=0)
        m.store(stage, 127)
        check("effect continuation", m.call(EFFECT, ctx), 0)
        self.discard(target, 4, instance, 1, revealed=already_open and keep_revealed)
        if not own:
            check("visibility after discard", m.read32(flags), 4 if reveal else 6)
            # No continuous reveal is active here. Even if Mirror omitted the
            # close, the next field update closes the hand before shuffling it.
            if not reveal:
                check("delayed close", m.call("Duel_UpdateHandVisibility"), 1)
                self.reveal(target, 0)
            check("pending shuffle", m.call("Duel_UpdateHandVisibility"), 1)
            check("shuffle target", m.read32(self.commands) & 0xFFFF, 79 | target << 15)

    def cannon(self, viewer, available, payments, language, position=0, slot=None, *,
               buttons=False, playback=None, probe=DEFAULT_PROBE):
        """Pay with one to three Machines, recording or replaying the complete input stream."""
        m, q = self.m, self.query
        ctx = m.addr["data_ov003_02298a28"]
        row = m.addr["data_ov003_0228f158"] + 0x420
        check("last cost CID", m.read32(row), CANNON)
        check("cost job callback", m.read32(row + 4), m.addr[COST_JOB] | 1)
        hands = [[CANNON, 0xED9] + [0x1145] * (available if s == viewer else 3) + [0xD48] for s in (0, 1)]
        self.deal(viewer, hands)
        self.display = SummonDisplay(m, viewer, CANNON, language, automatic=slot is None and playback is None,
                                     playback=playback is not None, probe=probe)
        output = TEMP + 0x200
        cursor = m.addr["data_020b9904"]
        # Three selections, two answers, position and slot use at most 21 bytes.
        log = bytearray()
        m.store(m.addr["data_020b9900"], output)
        m.store(cursor, output)
        self.cpu.mem_write(output - 1, b"\xCC" + (playback or b"").ljust(22, b"\xCC"))
        if playback is not None:
            m.store(m.addr["gDuelControlModes"] + 4 * viewer, 4)
        # Reproduce the hand command's caller with instance zero on the acting side.
        m.store(q + 0x78, viewer)
        m.store(q + 0x68, viewer)
        check("start special summon", m.call("func_ov003_02261444", 1, 1, 0), 1)
        initial = struct.unpack("<12H", self.cpu.mem_read(ctx, 24))
        expect("summon context", initial, (viewer, viewer, 0, 1, 2, 0, viewer, CANNON, 0, 0, 1, 1))
        predicate = m.addr["DuelHandCost_SameRace"] | 1

        def advance(step, paid, messages=(), *, done=False):
            self.messages.clear()
            self.cost_results.clear()
            check("summon during cost", m.call(SUMMON, limit=3000000 if step == 6 else 200000), 1)
            expect("cost result", self.cost_results, [int(done)])
            state = struct.unpack("<2H", self.cpu.mem_read(ctx + 0x24, 4))
            expect("cost step and count", state, (step, 0 if done else paid))
            check("cost total and sentinel", m.read32(ctx + 0x30), 0xFFFF0000 | paid)
            expect("cost messages", self.messages, list(messages))

        def verify_log(count):
            check("cost action count", m.read32(m.state + 0x1A0), count)
            check("cost action cursor", m.read32(cursor), output + len(log))
            expected = playback if playback is not None else bytes(log)
            expect("cost action bytes", self.cpu.mem_read(output - 1, 23), b"\xCC" + expected.ljust(22, b"\xCC"))

        for paid in range(payments):
            advance(3, paid, () if paid or playback is not None else [(54, 0, 58, 0)])
            check("payment predicate", m.read32(self.response + 12), predicate)
            check("payment side", m.read32(q + 0x74), viewer)
            check("payment CID", m.read32(q + 0x60), CANNON)
            check("payment type", m.read32(q + 0x4C), 8)
            self.messages.clear()
            remaining = available - paid
            if playback is None:
                if not paid:
                    check("initial notice", m.read32(q + 0x2C), 1)
                    check("dismiss notice", m.call(POLL_DIALOGUE), 0)
                    check("notice cleared", m.read32(q + 0x2C), 0)
                check("pending payment", m.call(POLL), 1)
                expect("payment prompt", self.messages, [(4, 8, CANNON, 0xFFFFFFFF if paid else 0)])
                for side in (0, 1):
                    for i in range(len(self.hands[side])):
                        allowed = side == viewer and 2 <= i < 2 + remaining
                        check("Machine filter", m.call("func_ov003_0224bc40", side, 11, i), 0x800 if allowed else 0)
                check("select payment", m.call("func_ov003_0224c28c", viewer, 11, 2, 11), 0)
            check("consume payment", m.call(POLL), 0)
            log.extend(struct.pack("<BBH", 1 | viewer << 7, 11, 2 << 6 | 22 | viewer))
            verify_log(2 * paid + 1)
            self.scans.clear()
            self.recounts.clear()
            advance(5 if remaining >= 2 else 4, paid + 1)
            expect("recount predicate", self.scans, [predicate])
            expect("recount before removal", self.recounts, [(remaining, 1, len(self.hands[viewer]))])
            self.discard(viewer, 2, (2 + paid) * 2 + viewer, 0)
            if remaining >= 2:
                pay_again = paid + 1 < payments
                if playback is None:
                    with m.dialogue.open(language, viewer, kind=2, returning=bool(paid)):
                        advance(6, paid + 1, [(54, 2, 83, 0)])
                    check("repeat pending", m.call(POLL_DIALOGUE), 1)
                    verify_log(2 * paid + 1)
                    m.dialogue.choose(self.sounds, 0 if pay_again else 1)
                else:
                    advance(6, paid + 1)
                    check("playback skips repeat window", m.read32(m.dialogue.owner), 0)
                check("repeat query", m.read32(q + 0x2C), 2)
                check("repeat side", m.read32(q + 0x30), viewer)
                verify_log(2 * paid + 1)
                check("repeat resolved", m.call(POLL_DIALOGUE), 0)
                check("repeat cleared", m.read32(q + 0x2C), 0)
                check("repeat answer", m.read32(q + 0x34), int(pay_again))
                log.extend((8 | viewer << 7, int(pay_again)))
                verify_log(2 * paid + 2)
                advance(2 if pay_again else 4, paid + 1)
        # The parent resets the local step and count but retains the total.
        advance(0, payments, done=True)
        check("no extra payment", m.read32(self.queue), 0)
        count = payments + min(payments, available - 1)
        verify_log(count)
        self.zones()
        log.extend(self.summon_cannon(viewer, payments, language, position, slot, buttons=buttons,
                                      returning=payments == available > 1, replay=playback is not None))
        verify_log(count + 2)
        record = bytes(self.cpu.mem_read(output, len(log)))
        expect("complete summon record", record, bytes(log))
        return record

    def place(self, side, slot, cursor, start, *, buttons):
        """Run the window and field updates, then both draws in overlay 3 order."""
        m = self.m
        # One initial field update and ten more per completed payment.
        field_tick = 1 + 10 * len(self.graves[side])
        mask = m.field + 0x8B0
        owner = m.dialogue.owner
        delay = m.state + 0x124
        keys = m.addr["gDuelSetup"] + 0x50
        saved = bytes(self.cpu.mem_read(keys, 10))
        previous = 0
        check("initial field cursor", m.read32(mask + 8), side << 16 | 0x4000 | side)
        check("initial query choice", m.read32(self.query + 0x50), 0xFFFFFFFF)
        check("field delay", m.read32(delay), 8)
        check("initial field opacity", m.read32(owner + 0x40), 0)
        expect("no automatic answer", self.answers, [])

        def draw(opacity, target, zone, held, accepted):
            m.arm("func_ov003_0215da58", owner)
            self.display.field.draw_placement(self.hands, self.graves[side], field_tick, target, zone, held, accepted)
            check("field notice opacity", m.read32(owner + 0x40), opacity)
            check("field notice blend", m.read32(0x04000050) >> 16, opacity | (16 - opacity) << 8)
            check("field notice layers", m.read32(0x04000000) & 0xC00, 0xC00 if opacity >= 8 else 0x800)
            # The first eligible zone belongs to the viewer. Center the border at y=73.
            y = 73 - 4 * m.read32(owner + 0x3C)
            for reg in (0x04000018, 0x0400001C):
                check("field notice scroll", m.read32(reg), (-y & 511) << 16)

        def frame(zone, opacity, *, target=side, key=0, repeat=0, touch=(0, 0, 0),
                  moved=False, held=None, accepted=False):
            nonlocal previous, field_tick
            self.sounds.clear()
            sample(*touch)
            press = key & ~previous
            self.cpu.mem_write(keys, struct.pack("<5H", previous, key, press, press, repeat))
            previous = key
            if m.read32(delay):
                m.store(delay, m.read32(delay) - 1)
            m.arm("func_ov003_02159f1c", owner)
            m.arm("func_ov003_0216d624", m.field)
            field_tick += 1
            draw(opacity, target, zone, held, accepted)
            check("field notice pending", m.read32(owner + 0x4C), 0)
            location = 0x4000 | zone << 1 | target
            check("field cursor", m.read32(mask + 8), side << 16 | location)
            check("own field mask", m.read32(mask + 4 * side), 0 if accepted else 0x1F)
            check("opposing field mask", m.read32(mask + 4 * (side ^ 1)), 0)
            check("field action cursor", m.read32(cursor), start + 3 * accepted)
            check("field query type", m.read32(self.query + 0x4C), 0 if accepted else 7)
            # The type 7 setup leaves the last payment's ready flag set.
            check("payment flag retained", m.read32(self.query + 0x58), 1)
            check("field result", m.read32(self.response + 4), slot if accepted else 0)
            expect("field answer", self.answers, [(side, slot, 0, 11)] if accepted else [])
            sound = [("sound", 73, 0xFFFFFFFF, 0, 3)] if moved else []
            expect("field sound", self.sounds, [("sound", 74, 0xFFFFFFFF, 0, 1)] if accepted else sound)

        with tutorial_panel(self.cpu, m.addr, lambda _: m.call("Touch_Update"), m.store) as sample:
            # During the delay a tap in slot 4 animates the saved slot 0
            # without changing the cursor or submitting an answer.
            for tick, opacity in enumerate((3, 6, 9, 12, 15, 16, 16)):
                tap = tick == 4
                frame(0, opacity, touch=(196, 119, int(tap)), held=0 if tap else None)
                check("delayed press origin", m.read32(mask + 12) & 0xFFFF, 0x4000 | side)
            check("last blocked field frame", m.read32(delay), 1)
            if buttons:
                # Right in +0x54 and +0x56 alone does not move the cursor.
                frame(0, 16, key=16)
                frame(0, 16)
                if slot:
                    # Releasing A over a different slot cancels the first press.
                    frame(0, 16, key=1, held=0)
                    frame(1, 16, key=17, repeat=16, moved=True, held=0)
                    check("field press origin", m.read32(mask + 12) >> 16, 0x4000 | side)
                    frame(1, 16)
                for zone in range(2, slot + 1):
                    frame(zone, 16, key=16, repeat=16, moved=True)
                    frame(zone, 16)
                # Keep a quick press in slot 0 and a full marker cycle elsewhere.
                for _ in range(8 if slot else 1):
                    frame(slot, 16, key=1, held=slot)
                check("field A press", m.read32(mask + 12) >> 16, 0x4000 | slot << 1 | side)
                frame(slot, 16, accepted=True)
                opacity = 16
            else:
                # A tap in the opposing row moves the cursor without accepting it.
                frame(4, 16, target=side ^ 1, touch=(62, 69, 1), moved=True)
                frame(4, 16, target=side ^ 1, touch=(62, 69, 0))
                x = 63 + 33 * slot
                opacity = 16
                for tick in range(4 if slot else 1):
                    opacity -= 2
                    frame(slot, opacity, touch=(x, 120, 1), moved=tick == 0, held=slot)
                opacity -= 2
                frame(slot, opacity, touch=(x, 120, 0), accepted=True)

        self.cpu.mem_write(keys, saved)
        # The next window update observes the cleared query and starts closing.
        for value in range(opacity - 2, -1, -2):
            m.arm("func_ov003_02159f1c", owner)
            check("field notice closing", m.read32(owner + 0x4C), 1)
            check("field notice still active", m.read32(owner), 1)
            m.arm("func_ov003_0216d624", m.field)
            field_tick += 1
            draw(value, side, slot, None, True)
            check("closed field mask", m.read32(mask + 4 * side), 0)
        m.dialogue.close_field_notice()
        check("single placement record", m.read32(cursor), start + 3)

    def summon_cannon(self, side, paid, language, position, slot, *, buttons, returning, replay):
        """Choose the position with buttons, then place the monster automatically, by touch or with keys."""
        m, q = self.m, self.query
        ctx = m.addr["data_ov003_02298a28"]
        cursor = m.addr["data_020b9904"]
        start = m.read32(cursor)
        automatic = slot is None
        if automatic:
            slot = 2
        flag = side << 7
        choices = bytes((8 | flag, position, 3 | flag, 11, slot << 4 | side))
        self.messages.clear()

        def advance(step, *, busy=1, queued=0, prompt=False):
            check("summon update", m.call(SUMMON, limit=3000000 if prompt else 200000), busy)
            check("summon step", m.read32(ctx + 0x24), step)
            check("summon count", m.read32(ctx + 0x30), 0xFFFF0000 | paid)
            check("queued summon commands", m.read32(self.queue), queued)
            expect("summon prompt", self.messages, [(54, 8, 247, 0x10000 | side)] if prompt else [])
            self.messages.clear()

        def stats(active):
            # The counter is already on the field before the effect becomes active.
            player = self.players + side * 0xB3C
            cid = CANNON | side << 14 | int(active) << 15
            flags = 0x440110 if active else 0x600100
            field = struct.pack("<5I", cid, 1 | position << 16, 1, paid, flags)
            expected = bytes(20 * slot) + field + bytes(20 * (4 - slot))
            expect("summoned monster", self.cpu.mem_read(player + 0x34, 100), expected)
            result = TEMP + 0x800
            self.cpu.mem_write(result, b"\xCC" * 36)
            m.call("Duel_GetMonsterStats", side, slot, result)
            values = struct.unpack("<4I", self.cpu.mem_read(result + 0x10, 16))
            expect("current and base ATK/DEF", values, (800 * paid if active else 0, 2200, 0, 2200))

        if replay:
            advance(1)
            check("playback skips position window", m.read32(m.dialogue.owner), 0)
        else:
            with m.dialogue.open(language, side, kind=8, returning=returning):
                advance(1, prompt=True)
            check("position instance", m.read32(m.dialogue.owner + 8), 0x10000 | side)
            check("position CID", m.read32(m.dialogue.owner + 0x10), CANNON)
            check("position pending", m.call(POLL_DIALOGUE), 1)
            m.dialogue.choose(self.sounds, position)
        check("position query", m.read32(q + 0x2C), 8)
        check("position not yet recorded", m.read32(cursor), start)
        check("consume position", m.call(POLL_DIALOGUE), 0)
        check("position", m.read32(q + 0x34), position)
        check("position cursor", m.read32(cursor), start + 2)
        if automatic and not replay:
            m.store(m.addr["data_0212606c"] + 0x438, 0)
        advance(3, queued=1)
        check("field query", m.read32(q + 0x4C), 7)
        check("field query instance", m.read32(q + 0x60), side)
        check("field predicate", m.read32(self.response + 12), m.addr["func_ov003_022656dd_unk"] | 1)
        self.dispatch(
            (97 | side << 15, 0x8000 | side, position, 6),
            (68, side, 0x8000 | side, position << 8 | 6), (9, 0, 0, 0),
        )
        self.messages.clear()
        check("no placement window before poll", m.read32(m.dialogue.owner), 0)
        if not replay:
            self.answers.clear()
            messages = [(4, 7, side, 0xFFFFFFFF)]
            if automatic:
                check("automatic selection pending", m.call(POLL), 1)
                expect("automatic field answer", self.answers, [(side, 2, 0, 11)])
            else:
                message = m.dialogue.field_notice(m.addr[POLL], language, side, CANNON)
                messages.append((54, 37, message, side))
                self.place(side, slot, cursor, start + 2, buttons=buttons)
            expect("field prompt", self.messages, messages)
            self.messages.clear()
        check("consume field slot", m.call(POLL), 0)
        check("no pending field window", m.read32(m.dialogue.owner), 0)
        check("field slot", m.read32(self.response + 4), slot)
        advance(10, queued=1)
        check("field ready cleared", m.read32(q + 0x58), 0)
        dest = 0x4000 | slot << 1 | side | position << 15
        with self.display.frame.inputs():
            self.dispatch(
                (44 | side << 15, dest | 0x40, side, paid),
                (26, 0x20000 | side, 22 | side, dest), (38, 0, 0, 0), (57, dest, side, 0),
                summon=side,
            )
        self.messages.clear()
        stats(False)
        advance(12)
        advance(20)
        advance(21, queued=1)
        self.dispatch((68 | side << 15, slot, 5, 0), (38, 0, 0, 0))
        self.messages.clear()
        advance(22)
        advance(23)
        advance(23)
        advance(23, busy=0)
        stats(True)
        self.zones()
        return choices
