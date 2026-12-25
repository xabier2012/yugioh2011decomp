"""Follow the overlay 3 frame dispatcher across player-count changes and notice replies."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, expect
from check_duel_notice_link import SLOTS, Sender
from check_duel_timeout import read_notices
from check_lesson import DRAWS, UPDATES, overlay
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

TABLE = 0x02374000
DISPATCH = overlay(0x0214651C)
WAITING = (2, 0, 0, 1, 0, 0, 2)
RECEIVED = (1, 0, 1, 0, 0, 0, 0)
# The clock, script, command, session and exit tests run in the linked code.
VISUALS = tuple(map(overlay, UPDATES[1:] + DRAWS))
OAM = ("func_0203fa64", "func_0203f5fc", "NNS_G2dResetOamManagerBuffer")


class NoticeFrame(Sender):
    def __init__(self, root, cards, files, fast):
        super().__init__(root, cards, files, 1, SLOTS)
        rows = self.open(1, 5, 398, queued_side=1)
        self.close(rows, set())
        expect("closed window", self.polls, 248)
        expect("awaiting reply", self.status(), WAITING)
        expect("initial connection", self.word(self.duel + 0x68), 0)
        expect("model state", self.call("Overlay_GetModelState"), 0)
        self.store(self.state, 2)
        self.store(self.state + 4, 123)  # Distinguish a reset from an unchanged stage timer.
        self.store(self.game + 0xF54, int(fast))
        self.store(self.game + 0xBA4, 1)  # Keep the early result path at 0x02145884 inactive.
        self.updates_per_frame = 5 if fast else 1
        self.frames = 0
        self.acknowledged = False
        self.frame_hooks = []
        for name in (*VISUALS, *OAM):
            pc = self.addr[name]
            self.frame_hooks.append(self.cpu.hook_add(UC_HOOK_CODE, self.skip, name, begin=pc, end=pc))
        for pc, label in (
            (self.frame + 0x100, "extra"),
            (self.frame + 0x110, "last"),
            (self.frame + 0x21C, "record"),
            (self.frame + 0x22C, "kind"),
            (self.addr[DISPATCH] + 0x20, "stage"),
        ):
            self.frame_hooks.append(self.cpu.hook_add(UC_HOOK_CODE, self.observe_step, label, begin=pc, end=pc))

    def remove_frame_hooks(self):
        # The overlay 3 update at 0x0214EFC4 overlaps the overlay 43 cursor callback.
        for handle in self.frame_hooks:
            self.cpu.hook_del(handle)
        self.frame_hooks.clear()
        self.cpu.ctl_flush_tb()

    def skip(self, cpu, pc, size, name):
        self.skipped.append(name)
        cpu.reg_write(ARGS[0], 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def install_record(self):
        """Give the two tests at the end of stage 2 a controlled, nonnegative lookup."""
        context = self.addr["data_021273e8"]
        slot = self.addr["data_0212746c"]
        entry = self.addr["data_021278a0"]
        expect("first slot", self.word(context + 12), 0)
        expect("empty slot", self.word(slot), 0)
        expect("record index", self.cpu.mem_read(entry + 0x5A, 1), bytes(1))
        expect("record tag", self.cpu.mem_read(entry + 0x66, 2), bytes(2))
        self.store(slot, entry)
        self.store(entry + 0x28, 5)
        # ID 5 indexes a three-byte row pointing to ten-byte record 3.
        self.store(context + 0x28, TABLE)
        self.store(context + 0x6C, TABLE + 0x100)
        self.cpu.mem_write(TABLE + 5 * 3, bytes((3, 0, 0)))

    def advance(self, count, *, reply=False, latched=False, kind=None):
        expect("active stage", self.word(self.state), 2)
        expect("previous latch", self.word(self.duel + 0x68), int(latched))
        self.player_count = count
        if kind is not None:
            self.cpu.mem_write(TABLE + 0x100 + 3 * 10 + 1, bytes((0x30 | kind,)))
        if reply:
            # Replay the type 6 reply verified in check_duel_notice_link.
            self.delivery = struct.pack("<4H", 6, 0, 0, 0)
            self.acknowledged = True
        self.probes.clear()
        self.steps.clear()
        self.skipped = []
        expect("dispatcher", self.call(DISPATCH, thumb=False, limit=3000000), 0)
        self.frames += 1
        expected = []
        for i in range(self.updates_per_frame):
            if reply and i == 0:
                expected.extend([("receive", 1), ("dispatch", 0), ("turn", self.stage | 1)])
                result = 0
            elif latched or count != len(SLOTS):
                latched = True
                expected.append(("receive", 0))
                result = 1
            else:
                expected.extend([("receive", 1), ("dispatch", 1)])
                result = 0
            expected.append(("last" if i == self.updates_per_frame - 1 else "extra", result))

        # Only the last update controls the exit tests.
        if result:
            expected.append(("record", 0xFFFFFFFF if kind is None else 5))
            if kind is not None:
                expected.append(("kind", kind))
        leave = result == 1 and kind in (None, 1)
        expected.append(("stage", int(leave)))
        expect("receive through frame return", self.steps, expected)
        expect("stage and timer", (self.word(self.state), self.word(self.state + 4)),
               (3, 0) if leave else (2, 123))
        expect("frame counter", self.word(self.state + 0x13C), 1 - result)
        expect("held connection flag", self.word(self.duel + 0x68), int(latched))
        expect("turn step", self.word(self.duel + 0x78), int(self.acknowledged))
        expect("command status", self.status(), RECEIVED if self.acknowledged else WAITING)
        expect("slot scans", self.probes, list(range(4)) * self.updates_per_frame)
        expect("delivery consumed", self.delivery, None)
        expect("single broadcast", len(self.sent), 1)
        uploads = [name for name in OAM for _ in range(2)]
        expect("skipped frame services", self.skipped, [*VISUALS, *uploads])


def scenarios(root, cards, files, count, fast):
    missing = NoticeFrame(root, cards, files, fast)
    missing.advance(2)
    missing.advance(count)

    simultaneous = NoticeFrame(root, cards, files, fast)
    simultaneous.advance(count, reply=True)
    if not fast:
        simultaneous.advance(count)

    late = NoticeFrame(root, cards, files, fast)
    late.install_record()
    late.advance(count, kind=0)
    late.advance(2, reply=True, latched=True, kind=0)
    late.advance(2, latched=True, kind=2)
    late.advance(2, latched=True, kind=1)
    return missing.frames + simultaneous.frames + late.frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path)
    args = parser.parse_args()
    cards, _, files = read_notices(args.rom or args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        frames = sum(scenarios(root, cards, files, count, fast) for count in (1, 3) for fast in (False, True))
        print(f"{root} OK: 12 notice sessions, {frames} frames, 12 transitions to stage 3")


if __name__ == "__main__":
    main()
