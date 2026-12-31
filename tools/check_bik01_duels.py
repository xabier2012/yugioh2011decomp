"""Check Richard's invitation with Globe as the opponent.

Run tools/check_bik01_duels.py build/eur/mod build/eur/pac/yugioh2011_eur.nds.
The field menu reply and presentation are controlled. The two linked scripts
select the actual opponent and deck. The opening uses a fixed seed and side.
"""

import argparse
import struct
from dataclasses import replace
from pathlib import Path

import pac
import rpg_ws
from check_deck_redirect import (
    SEED,
    Encounter,
    StoryOpening,
    record_encounter,
)
from check_display_cells import expect
from check_rpg_paths import RETURN
from check_shop_return import Encounter as ReturningDuel
from check_story_rewards import presentation
from unicorn.arm_const import UC_ARM_REG_R0

RICHARD = Encounter(47, 108, b"Richard", "RPG051_4_Richard", 780, 0x3FCB, 0x2338, 0x2A7C, 0x42D8, 2)
GLOBE = Encounter(27, 32, b"Globe", "RPG030_8_Globe", 790, 0x41AF, 0x23FC, 0x2AB8, 0x42E6, 2)
LAGOON = Encounter(28, 1032, b"Lagoon Noula", "RPG031_8_Lagoon", 800, 0x4351, 0x249A, 0x2AF4, 0x42F4, 2)
PANELS = {
    RICHARD: (b"Richard's Gishki", 840),
    GLOBE: (b"Growing Up!", 1310),
    LAGOON: (b"Arcana Presence", 1260),
}


class BikeDuel(ReturningDuel):
    field_script = "bik01"

    def menu(self, slots, cancel):
        e, b = self.encounter, self.branches
        expect("interaction slots", (slots[12], slots[20]), (0x49F7, 0x49F7))
        if e.event == RICHARD.event:
            prompt, row, line = 0x3F15, 1, (108, 1)
            options = (358, 359, 391, 0xFFFFFFFF)
            b.expect(prompt, 0x886, 0, 301, *options, 0xFFFFFFFF, 32, start=slots[12], argument=3)
        else:
            if e.event == GLOBE.event:
                actor, gate, prompt, row, line = 4, 0x4A23, 0x40F6, 2, (32, 20)
                options = (369, 358, 359, 391)
            else:
                actor, gate, prompt, row, line = 5, 0x4A33, 0x42DA, 1, (156, 30)
                options = (358, 359, 370, 391)
            b.expect(gate, 0x901, 0x27E0, start=slots[12], argument=actor)
            b.finish(1)
            b.expect(prompt, 0x886, 0, 301, *options, 0xFFFFFFFF, 32)
        before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
        self.cpu.mem_write(b.data + 0x104, struct.pack("<I", 10 if cancel else row))
        self.cpu.reg_write(UC_ARM_REG_R0, 0)
        if cancel:
            self.until(b.returned, RETURN)
            expect("cancelled story unchanged", self.cpu.mem_read(b.story_save, len(before)) == before, True)
            expect("no map change", self.word(self.state + 0x77C), 0)
            return
        presentation(b, (0x550,))
        self.cpu.mem_write(b.data + 0x104, bytes(4))
        presentation(b, (0x552,), (0x554,), (0xA01,), (0x882, *line), (0x554,), (0xA01,), (0x888,))
        b.expect(e.write, 0x900, 3, e.event)
        b.finish()
        b.expect(e.write + 9, 0x280, e.path, 1)
        b.finish()
        self.story = bytes(self.cpu.mem_read(b.story_save, len(before)))
        expect("requested script", self.story[4:19], b"data/duel01.ws\0")
        expect("map request", self.word(self.state + 0x77C), 1)


def play(link, files, invitation, opponent):
    story = BikeDuel(link, files, extra_archives=("deck",))
    encounter = invitation._replace(row=opponent.row, participant=opponent.participant,
                                    name=opponent.name, stem=opponent.stem)
    decks = story.select(encounter, opponent.stem)
    panel = story.config[0x222:0x25C].split(b"\0")[0], struct.unpack_from("<H", story.config, 0x2DE)[0]
    expect("deck name and trophy value", panel, PANELS[opponent])
    selector = story.word(story.addr["data_020b910c"] + 0x44)
    expect("memory game selector", selector, {780: 12, 790: 13, 800: 14}[invitation.event])
    _, recorder, ordered = record_encounter(link, story, decks, 0, SEED)
    duel = StoryOpening(link, recorder.cards, recorder)
    duel.play(ordered, 0, first=0, seed=SEED, expired=False)
    packed = duel.cpu.mem_read(duel.players + 0xB3C + 0x124, 20)
    hand = tuple(value & 0x3FFF for value, in struct.iter_unpack("<I", packed))
    print(f"{invitation.event} {opponent.name.decode()} {panel} opening {hand}", flush=True)
    return story.config, hand


def run(link, rom):
    original = pac.nitrofs_files((link / "yugioh2011_eur.nds").read_bytes())
    changed = pac.nitrofs_files(rom.read_bytes())
    archive = "Data_arc_pac/RPG_SCRIPT_J.pac"
    members = dict(pac.parse_pac(original[archive]))
    script = rpg_ws.parse(members["duel01.lzws"])
    data = bytearray(script.data)
    expect("event 780 record", struct.unpack_from("<3H", data, 0x2A74), (37, 0, 47))
    struct.pack_into("<H", data, 0x2A78, 27)
    members["duel01.lzws"] = replace(script, data=bytes(data)).pack()
    expected = pac.pack_pac(list(members.items()))
    expect("only Richard's opponent changed", changed == {**original, archive: expected}, True)

    baseline = {actor: play(link, original, actor, actor) for actor in PANELS}
    redirect = play(link, changed, RICHARD, GLOBE)
    expect("different opening", redirect[1] != baseline[RICHARD][1], True)
    expect("Globe setup and opening", redirect == baseline[GLOBE], True)
    for actor in (GLOBE, LAGOON):
        expect("other duel unchanged", play(link, changed, actor, actor) == baseline[actor], True)
    print("ARM OK: Richard to Globe, both neighbors unchanged")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("rom", type=Path)
    args = parser.parse_args()
    run(args.link, args.rom)
