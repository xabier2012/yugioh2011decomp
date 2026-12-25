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
    def __init__(self, root, cards, files, slot):
        super().__init__(root, cards, files)
        self.slot = slot
        self.other = SLOTS[1 - SLOTS.index(slot)]
        self.link = self.addr["data_ov003_022949f8"]
        self.stage_word = self.addr["data_ov003_0229de14"] + 0x14
        self.sent = []
        self.delivery = None
        self.probes = []
        for name in ("Link_Send", "Link_Receive", "Link_GetPlayerCount", "func_02010170", "func_02010064"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.hook, name, begin=pc, end=pc)
        # Nonadjacent slots distinguish indices, local slots and the broadcast destination.
        self.call("OverlaySession_SetField14", 2)
        for i, peer in enumerate(SLOTS):
            self.call("OverlaySession_SetSlot", i, peer)
        self.call("func_ov003_0214cbbc", thumb=False)
        expect("session setup", [self.word(self.link + i) for i in (0, 4, 8, 0x1C, 0x20)], [1, 2, 0, 1, 3])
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
            result = 2
        elif name == "func_02010170":
            result = 0
        elif name == "func_02010064":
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


def exchange(root, cards, files, key, slot, side, local, remote):
    sender = Peer(root, cards, files, slot)
    receiver = Peer(root, cards, files, sender.other)
    rows = sender.open(local, 5, key, queued_side=side)
    sent = (4, 5, struct.pack("<5H", 5, 9 | side << 15, key - 396, 0, 0))
    expect("command broadcast", sender.sent, [sent])
    receiver.delivery = sender.sent[0][2]
    remote_rows = receiver.open(remote, 18, key, queued_side=side)
    expect("same guard", receiver.word(receiver.guard), sender.word(sender.guard))
    polls = sender.close(rows, set())
    expect("local polls", polls, 248)
    # Hold the reply while the local window is already gone.
    for _ in range(3):
        expect("missing acknowledgement", sender.dispatch(), 1)
        expect("sender blocked", sender.status(), (2, 0, 0, 1, 0, 0, 2))
    polls += receiver.close(remote_rows, {10, 11, 242})
    expect("remote polls", receiver.polls, 251)
    expect("reply", receiver.sent, [(slot, 5, struct.pack("<4H", 6, 0, 0, 0))])
    expect("remote completion", receiver.status(), (1, 0, 0, 0, 2, 0, 0))
    sender.delivery = receiver.sent[0][2]
    sender.receive()
    expect("acknowledged", sender.status(), (1, 0, 1, 0, 0, 0, 2))
    expect("sender release", sender.dispatch(), 0)
    expect("sender completion", sender.status(), (1, 0, 1, 0, 0, 0, 0))
    expect("no second broadcast", sender.sent, [sent])
    return polls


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
                polls += exchange(root, cards, files, key, slot, side, local, remote)
        print(f"{root} notice link OK: 4 broadcasts, 4 replies, 8 windows, {polls} command polls")


if __name__ == "__main__":
    main()
