"""Check the bike shop's win route and the dialogue for all three results.

Run tools/check_bik01_return.py build/eur build/eur/pac/yugioh2011_eur.nds.
Only event 780 should use the direct return in the edited ROM. With --prizes,
keep all memory boards enabled and change only Richard's fourth prize.
"""

import argparse
import struct
from dataclasses import replace
from pathlib import Path

import pac
import rpg_ws
from check_bik01_duels import GLOBE, LAGOON, RICHARD, BikeDuel
from check_deck_redirect import SEED, record_encounter
from check_display_cells import expect
from check_memory_prizes import prize_files
from check_rpg_paths import RETURN
from check_shift import overlays
from check_shop_return import ARCHIVE, Counter, check_results

# Invitation, variable 3 read, return flag read, result read, speaker, message before the win line.
REPLIES = (
    (RICHARD, 0x48F0, 0x48FB, 0x3FF2, 108, 1),
    (GLOBE, 0x4918, 0x4923, 0x41D6, 32, 20),
    (LAGOON, 0x4940, 0x494B, 0x437D, 156, 30),
)


class BikeCounter(Counter):
    changed = False

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        slots = {r.slot: r.target for r in rows}
        expect("return entry", slots[3], 0x48D8)
        for result, save in self.outcomes.items():
            event = self.opponent.event
            with self.maps.isolated(), b.case(f"bik01 event {event} result {result}", {}):
                self.cpu.mem_write(b.story_save, save)
                b.expect(0x48DB, 0x901, 0x2756, start=slots[3])
                b.finish(0)
                for actor, test, gate, read, speaker, first in REPLIES:
                    b.read(test, 3, event)
                    if event == actor.event:
                        self.reply(b, result, gate, read, speaker, first)
                        event = 0
                b.read(0x4968, 0x2797, 0)
                self.until(b.returned, RETURN)
                expect("cleared event", self.call("Save_GetVariable", 3, thumb=True), 0)
                expect("cleared return flag", self.call("Save_GetVariable", 0x2728, thumb=True), 0)


def verify(link, files, invitation, selector, bonus, *, prizes=None):
    story = BikeDuel(link, files, extra_archives=("deck",))
    decks = story.select(invitation, invitation.stem)
    effects = story.addr["data_020b910c"]
    expect("memory selector", story.word(effects + 0x44), selector)
    _, recorder, ordered = record_encounter(link, story, decks, 0, SEED)
    counter = BikeCounter(link, files)
    counter.opponent = invitation
    check_results(link, story, recorder, ordered, counter, selector == 0, bonus, prizes)
    print(f"{invitation.event} selector {selector}: win, loss, draw and replies OK", flush=True)
    return story.config, counter.outcomes


def direct_files(base, edited):
    changed = pac.nitrofs_files(edited.read_bytes())
    members = dict(pac.parse_pac(base[ARCHIVE]))
    script = rpg_ws.parse(members["duel01.lzws"])
    data = bytearray(script.data)
    expect("original selector and first prize", struct.unpack_from("<HH", data, 0x2AA2), (12, 4866))
    struct.pack_into("<H", data, 0x2AA2, 0)
    members["duel01.lzws"] = replace(script, data=bytes(data)).pack()
    expected = pac.pack_pac(list(members.items()))
    expect("only Richard's selector changed", changed == {**base, ARCHIVE: expected}, True)

    return changed


def run(link, edited, *, prizes=False):
    rom = (link / "yugioh2011_eur.nds").read_bytes()
    base = pac.nitrofs_files(rom)
    changed = prize_files(base, edited, rom, event=780) if prizes else direct_files(base, edited)
    start, size, bss = overlays(rom)["ov042"][1:4]
    image = (link / "build/arm9_ov042.bin").read_bytes()
    expect("memory overlay size", len(image), size)
    bonus = start, image + bytes(bss)
    if prizes:
        original = verify(link, base, RICHARD, 12, bonus, prizes=False)
        updated = verify(link, changed, RICHARD, 12, bonus, prizes=True)
        expect("same setup and story outcomes", original == updated, True)
        verify(link, changed, GLOBE, 13, bonus, prizes=False)
        verify(link, changed, LAGOON, 14, bonus, prizes=False)
        print("ARM OK: Richard 6350 to 4007, other boards unchanged, discovery and inventory checked")
        return
    original = verify(link, base, RICHARD, 12, bonus)
    direct = verify(link, changed, RICHARD, 0, bonus)
    expect("same duel setup and return saves", original == direct, True)
    verify(link, changed, GLOBE, 13, bonus)
    verify(link, changed, LAGOON, 14, bonus)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("edited", type=Path)
    parser.add_argument("--prizes", action="store_true", help="check the Blue-Eyes prize instead of a direct return")
    args = parser.parse_args()
    run(args.link, args.edited, prizes=args.prizes)
