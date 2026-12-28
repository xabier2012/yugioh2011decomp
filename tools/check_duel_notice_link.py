"""Relay extra-turn and sudden-death windows between two isolated overlay 3 instances."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, expect
from check_duel_timeout import Timeout, read_notices
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R5,
    UC_ARM_REG_R8,
    UC_ARM_REG_R11,
)

RECORD = 0x02350020
SLOTS = (1, 3)


class Peer(Timeout):
    def __init__(self, root, cards, files, slot, slots=SLOTS):
        super().__init__(root, cards, files)
        self.slots = slots
        self.player_count = len(slots)
        self.slot = slot
        self.other = SLOTS[1 - SLOTS.index(slot)]
        self.link = self.addr["data_ov003_022949f8"]
        self.stage_word = self.addr["gDuelFieldSelection"] + 0x14
        self.sent = []
        self.delivery = None
        self.probes = []
        for name in ("Link_Send", "Link_Receive", "Link_GetPlayerCount", "func_02010170", "Link_GetLocalPeer"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.hook, name, begin=pc, end=pc)
        # Nonadjacent slots distinguish indices, local slots and the broadcast destination.
        self.call("OverlaySession_SetField14", self.player_count)
        for i, peer in enumerate(slots):
            self.call("OverlaySession_SetSlot", i, peer)
        self.call("func_ov003_0214cbbc", thumb=False)
        expect("session setup", [self.word(self.link + i) for i in (0, 4, 8)], [1, len(slots), 0])
        expect("session slots", [self.word(self.link + 0x1C + 4 * i) for i in range(len(slots))], list(slots))
        self.store(self.duel + 0x64, 1)
        self.store(self.setup + 4, SLOTS.index(slot))
        for stride in (0, 0xB3C):
            self.store(self.players + stride, 8000)
        self.cpu.reg_write(UC_ARM_REG_R5, self.state)
        self.cpu.reg_write(UC_ARM_REG_R8, self.game)
        self.cpu.reg_write(UC_ARM_REG_R11, 0)

    def hook(self, cpu, pc, size, name):
        peer, kind, address, length = (cpu.reg_read(reg) for reg in ARGS)
        if name == "Link_Send":
            self.sent.append((peer, kind, bytes(cpu.mem_read(address, length))))
            result = 1
        elif name == "Link_Receive":
            self.probes.append(peer)
            expect("link receive", (kind, length), (5, 512))
            result = 0
            if peer == self.other and self.delivery is not None:
                cpu.mem_write(address, self.delivery)
                result = len(self.delivery)
                self.delivery = None
        elif name == "Link_GetPlayerCount":
            result = self.player_count
        elif name == "func_02010170":
            result = 0
        elif name == "Link_GetLocalPeer":
            result = self.slot
        else:
            return super().hook(cpu, pc, size, name)
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def status(self):
        """Session, pending, acknowledged, balance, receive step, command busy and transmit step."""
        return tuple(self.word(address) for address in (
            self.link, self.pending + 8, self.pending + 12, self.pending + 0x38,
            self.pending + 0x44, self.queue + 12, self.stage_word,
        ))

    def receive(self):
        expect("receive message", self.call("func_ov003_0219eb08"), 1)
        expect("peer scan", self.probes, list(range(self.other + 1)))
        expect("delivery consumed", self.delivery, None)

    def queue_sibling(self, key, side):
        if self.delivery is None:
            super().queue_sibling(key, side)
            expect("broadcast wait", self.status(), (2, 0, 0, 1, 0, 1, 1))
        else:
            self.store(self.addr["data_020b9900"], RECORD)
            self.store(self.addr["data_020b9904"], RECORD)
            self.cpu.mem_write(RECORD, b"\xCC\x5A")
            self.receive()
            expect("return slot", self.word(self.link + 8), self.other)
            expect("pending command", self.cpu.mem_read(self.pending + 0x3C, 8),
                   struct.pack("<4H", 9 | side << 15, key - 396, 0, 0))
            expect("received command", self.status(), (3, 1, 0, 0xFFFFFFFF, 0, 0, 0))
            expect("remote command", self.dispatch(), 1)
            expect("remote wait", self.status(), (3, 1, 0, 0xFFFFFFFF, 1, 1, 0))
            expect("remote notification", self.events, [(65, key - 396, key, 0)])
            recorded = int(key == 397)
            expect("remote action", self.cpu.mem_read(RECORD, 2),
                   bytes((16 | side << 7 if recorded else 0xCC, 0x5A)))
            expect("remote log position", (self.word(self.addr["data_020b9904"]), self.word(self.state + 0x1A0)),
                   (RECORD + recorded, recorded))
        self.events.clear()
        self.outgoing = len(self.sent)

    def dispatch(self):
        return self.call("func_ov003_021c4028", limit=3000000)

    def update(self):
        expect("held dispatch", self.dispatch(), 1)
        if self.word(self.owner):
            expect("no early reply", len(self.sent), self.outgoing)

    def close(self, rows, contact):
        polls = self.fade(rows, contact)
        expect("single notice", (self.events, self.audio), ([], []))
        expect("live limit", self.word(self.limit), 7)
        return polls


class Sender(Peer):
    """Observe the receive and dispatch returns within the normal duel update."""

    def __init__(self, root, cards, files, slot, slots):
        super().__init__(root, cards, files, slot, slots)
        entry = self.addr["func_ov003_0219d470"]
        self.steps = []
        self.replies = {}
        self.confirmed = set()
        for name, pc in (("receive", entry + 0x1A), ("dispatch", entry + 0x26),
                         ("turn", self.stage)):
            self.cpu.hook_add(UC_HOOK_CODE, self.observe_step, name, begin=pc, end=pc)

    def observe_step(self, cpu, pc, size, name):
        self.steps.append((name, cpu.reg_read(ARGS[0])))

    def turn_step(self, expected, result=0):
        self.steps.clear()
        self.probes.clear()
        expect("duel update", self.call("func_ov003_0219d470", limit=3000000), result)
        expect("receive, dispatch and turn order", self.steps, expected)

    def update(self):
        if not self.replies:
            return super().update()
        # The receiver has already finished its replay. Deliver the bytes on the
        # corresponding local tick. Additional slots reuse the same reply.
        tick = self.polls + 1
        scan = range(4)
        if tick in self.replies:
            self.other, self.delivery = self.replies[tick]
            self.confirmed.add(self.other)
            scan = range(self.other + 1)
        complete = self.confirmed == set(self.slots) - {self.slot}
        busy = int(bool(self.word(self.owner)))
        steps = [("receive", 1), ("dispatch", busy)]
        if not busy:
            steps.append(("turn", self.stage | 1))
        self.turn_step(steps)
        expect("ordered slot scan", self.probes, list(scan))
        expect("consumed reply", self.delivery, None)
        expect("per-slot replies", [self.word(self.link + 12 + i * 4) for i in range(4)],
               [int(not complete and i in self.confirmed) for i in range(4)])
        expect("broadcast and window", self.status(),
               (1 if complete else 2, 0, int(complete), int(not complete), 0, busy, busy))
        expect("turn progress", tuple(self.word(self.duel + i) for i in (0x68, 0x70, 0x74, 0x78)),
               (0, 0, 0, 1 - busy))


def exchange(root, cards, files, key, slot, side, local, remote, *, early=False, slots=SLOTS):
    sender = Sender(root, cards, files, slot, slots) if early else Peer(root, cards, files, slot)
    receiver = Peer(root, cards, files, sender.other, slots)
    rows = sender.open(local, 5, key, queued_side=side)
    sent = (4, 5, struct.pack("<5H", 5, 9 | side << 15, key - 396, 0, 0))
    expect("command broadcast", sender.sent, [sent])
    receiver.delivery = sender.sent[0][2]
    remote_rows = receiver.open(remote, 18, key, queued_side=side)
    expect("same guard", receiver.word(receiver.guard), sender.word(sender.guard))
    touches = {10, 11, 242}
    if not early:
        sender.close(rows, set())
        expect("local polls", sender.polls, 248)
        # Hold the reply while the local window is already gone.
        for _ in range(3):
            expect("missing acknowledgement", sender.dispatch(), 1)
            expect("sender blocked", sender.status(), (2, 0, 0, 1, 0, 0, 2))
    receiver.close(remote_rows, set() if early else touches)
    expect("remote polls", receiver.polls, 248 if early else 251)
    expect("reply", receiver.sent, [(slot, 5, struct.pack("<4H", 6, 0, 0, 0))])
    expect("remote completion", receiver.status(), (1, 0, 0, 0, 2, 0, 0))
    reply = receiver.sent[0][2]
    if early:
        sender.replies[248] = receiver.slot, reply
        if len(slots) > 2:
            # A duplicate cannot stand in for a missing slot.
            touches.update((15, 243))
            sender.replies[249] = receiver.slot, reply
            for tick, peer in enumerate(slots[2:], 250):
                sender.replies[tick] = peer, reply
        sender.close(rows, touches)
        expect("local polls", sender.polls, 248 + len(touches))
    else:
        sender.delivery = reply
        sender.receive()
        expect("acknowledged", sender.status(), (1, 0, 1, 0, 0, 0, 2))
        expect("sender release", sender.dispatch(), 0)
    expect("sender completion", sender.status(), (1, 0, 1, 0, 0, 0, 0))
    expect("no second broadcast", sender.sent, [sent])
    return sender.polls + receiver.polls


def count_change(root, cards, files, count):
    """Contrast the outer receive gate with the inner command wait after closing."""
    sender = Sender(root, cards, files, 1, SLOTS)
    rows = sender.open(1, 5, 398, queued_side=1)
    # Use the direct dispatcher to reach step two with no incoming message.
    sender.close(rows, set())
    waiting = (2, 0, 0, 1, 0, 0, 2)
    expect("no acknowledgement", sender.status(), waiting)
    sender.turn_step([("receive", 1), ("dispatch", 1)])
    expect("initial connection", sender.word(sender.duel + 0x68), 0)
    for reported in (count, len(SLOTS)):
        sender.player_count = reported
        sender.turn_step([("receive", 0)], result=1)
        expect("empty receive", sender.probes, list(range(4)))
        expect("connection latch", sender.word(sender.duel + 0x68), 1)
        expect("skipped command dispatch", sender.status(), waiting)
    expect("matching count still waits", sender.dispatch(), 1)
    sender.player_count = count
    expect("mismatch releases dispatcher", sender.dispatch(), 0)
    expect("released without acknowledgement", sender.status(), (2, 0, 0, 1, 0, 0, 0))
    expect("no second broadcast", len(sender.sent), 1)
    return sender.polls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="dialogue and graphic source, defaults to the first link")
    args = parser.parse_args()
    cards, _, files = read_notices(args.rom or args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        polls = 0
        for key in (397, 398):
            for slot, side, local, remote in ((1, 1, 1, 4), (3, 0, 2, 5)):
                for early in (False, True):
                    polls += exchange(root, cards, files, key, slot, side, local, remote, early=early)
        for slots in ((1, 3, 0), (1, 3, 2, 0)):
            polls += exchange(root, cards, files, 398, 1, 1, 1, 4, early=True, slots=slots)
        for count in (1, 3):
            polls += count_change(root, cards, files, count)
        print(f"{root} notice link OK: 10 exchanges, 2 count changes, 22 windows, {polls} command polls")


if __name__ == "__main__":
    main()
