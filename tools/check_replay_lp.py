"""Compare the LP sent to the display with those restored in the duel engine.

    python tools/check_replay_lp.py build/eur build/eur/shift-ov003

Stop just after the setup code reads or writes the LP halfwords. No action
stream, frame updates or graphics initialization are needed for this check.
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, expect
from check_duel_expiry import NOTIFY
from check_replay_actions import START, Duel
from check_replay_decks import Recorder, read_slots, restore
from check_replay_turns import PROFILE


class LifePoints(Duel):
    def __init__(self, root, cards, source, life, *, replay):
        self.lp_events = []
        super().__init__(root, cards, source, replay=replay, life=life)
        self.display = self.addr["data_ov003_022972d4"]
        initial = [(0, 8000), (1, 8000)]
        changes = [(side, lp) for side, lp in enumerate(life) if lp != 8000]
        expect("LP messages", self.lp_events, initial if replay else initial + changes)
        expect("engine LP", (self.word(self.players), self.word(self.players + 0xB3C)), life)
        expect("recorded LP", self.cpu.mem_read(self.log + 0x220, 4), struct.pack("<HH", *life))
        self.check_display((0, 0), (8000, 8000) if replay else life)

    def hook(self, cpu, pc, size, name):
        if name == NOTIFY and cpu.reg_read(ARGS[0]) == 15:
            # Keep the linked Thumb wrapper, ARM dispatcher and LP handler.
            # The other setup notifications still stop at the wrapper.
            event = tuple(cpu.reg_read(reg) for reg in ARGS)
            self.events.append(event)
            self.lp_events.append(event[1:3])
            return
        super().hook(cpu, pc, size, name)

    def check_display(self, current, target):
        read = self.cpu.mem_read
        expect("display LP", read(self.display + 0x24, 8), struct.pack("<2i", *current))
        delta = tuple(new - old for old, new in zip(current, target))
        expect("pending changes", read(self.display + 0x64, 8), struct.pack("<2i", *delta))
        expect("display state", read(self.display + 0x74, 8), struct.pack("<2I", 128, 5))

    def test_delta(self):
        # A separate control with nonzero current values distinguishes a
        # signed difference from an absolute assignment to the pending words.
        current, target = (3500, 7500), (4300, 1000)
        for side, lp in enumerate(current):
            self.call("func_ov003_02184c94", self.display, side, lp, thumb=False)
        for side, lp in enumerate(target):
            expect("notification 15 result", self.call(NOTIFY, 15, side, lp, 0), 1)
        self.check_display(current, target)


def run(root, cards, slots, life):
    source = Recorder(root, cards)
    _, offset = source.header(slots, turn=1, profile=PROFILE)
    expect("first action", offset, START)
    live = LifePoints(root, cards, source, life, replay=False)
    header = bytes(live.cpu.mem_read(live.log, START))
    source.cpu.mem_write(source.log, header)
    source.store(source.config + 0x80, 13)
    restore(source, slots, header)
    playback = LifePoints(root, cards, source, life, replay=True)
    expect("unchanged header", playback.cpu.mem_read(playback.log, START), header)
    playback.test_delta()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    cards, _, _, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        for life in ((8000, 8000), (8000, 1000), (1000, 8000), (4300, 7500)):
            run(root, cards, slots[:2], life)
        print(f"{root} OK: 4 LP headers, replay display starts at 8000 on both sides, signed changes")


if __name__ == "__main__":
    main()
