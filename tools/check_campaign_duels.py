"""Redirect West's kch01 duel to Nico while keeping both original invitations.

Run tools/check_campaign_duels.py build/eur build/eur/pac [--melonds C:/tools/melonDS.exe].
The linked VM runs actor interactions and duel setup with controlled menu replies.
The optional screen check starts at the transition into duel01.
"""

import argparse
import struct
from dataclasses import replace
from pathlib import Path

import pac
import rpg_ws
from check_deck_index import expected_deck
from check_deck_redirect import DECK, Encounter
from check_display_cells import expect
from check_melonds_shop import duel_session, start
from check_melonds_shop import play as play_scene
from check_rpg_paths import RETURN
from check_shop_return import Encounter as ReturningDuel
from check_starter_profile import NAMES, ROM
from unicorn.arm_const import UC_ARM_REG_R0

WEST = Encounter(85, 219, b"West", "RPG089_1_West", 10, 0x37CA, 0x225A, 0x2284, 0x3FD2, 8)
NICO = Encounter(86, 220, b"Nico", "RPG091_1_Nico", 20, 0x3BE3, 0x2346, 0x22C0, 0x3FE0, 8)


class Campaign(ReturningDuel):
    field_script = "kch01"
    skip_window = False

    def menu_variables(self):
        return {3: 0, 0x2976: 0, 0x27E9: int(self.encounter.event == 20), 0x27EB: 0, 0x2834: 0, 0x27EA: 0, 0x2C0F: 0}

    def menu(self, slots, cancel):
        e, b = self.encounter, self.branches
        west = e.event == 10
        actor = 3 if west else 2
        expect("interaction slots", (slots[12], slots[20]), (0x8EAE, 0x8EAE))
        b.expect(0x8ED9 if west else 0x8EF3, 0x901, 0x2976, start=slots[12], argument=actor)
        b.finish(0)
        if west:
            b.read(0x5267, 0x27E9, 0)
            b.read(0x373A, 0x27E9, 0)
        else:
            for ip, key, value in ((0x58D2, 0x27E9, 1), (0x5907, 0x27EB, 0), (0x5946, 0x2834, 0),
                                   (0x5985, 0x27EA, 0), (0x3B75, 0x27E9, 1), (0x3B7F, 0x27EA, 0)):
                b.read(ip, key, value)
        # Acknowledge the portrait, waits and caption. Only the menu gets a choice.
        commands = [0x550, 0x552, 0x554, 0xA01, 0x886]
        if not cancel:
            if west:
                commands.append(0x552)
            commands.append(0x882)
        commands.extend((0x554, 0xA01))
        if not cancel:
            commands.append(0x888)
        before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
        for command in commands:
            self.until(b.returned, b.dispatch)
            actual, _ = self.command(b.label, b.script.code, b.vm, b.data)
            args = struct.unpack("<8I", self.cpu.mem_read(b.data + 4, 32))
            if command == 0x886:
                options = (390, 356) if west else (356, 0xFFFFFFFF)
                expect("Duel menu", args, (0, 301, 359, *options, 0xFFFFFFFF, 0xFFFFFFFF, 32))
            if command == 0x882:
                expect("speaker and invitation", args[:2], (219, 14) if west else (220, 27))
            expect("scene", actual, command)
            answer = 10 if command == 0x886 and cancel else 0
            self.cpu.mem_write(b.data + 0x104, struct.pack("<I", answer))
            self.cpu.reg_write(UC_ARM_REG_R0, 0)
        if cancel:
            self.until(b.returned, RETURN)
            expect("cancelled story unchanged", self.cpu.mem_read(b.story_save, len(before)) == before, True)
            expect("no map change", self.word(self.state + 0x77C), 0)
            return
        if west:
            b.read(0x37B4, 0x2C0F, 0)
            b.expect(0x37C1, 0x900, 0x279B, 1)
            b.finish()
        b.expect(e.write, 0x900, 3, e.event)
        b.finish()
        b.expect(e.write + 9, 0x280, e.path, 1)
        b.finish()
        self.story = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
        expect("requested script", self.story[4:19], b"data/duel01.ws\0")
        expect("map request", self.word(self.state + 0x77C), 1)


def prepare(link, files, invitation, opponent):
    story = Campaign(link, files, extra_archives=("deck",))
    # Keep the original actor, event and return path even when changing the rival.
    encounter = invitation._replace(row=opponent.row, participant=opponent.participant,
                                    name=opponent.name, stem=opponent.stem)
    player = bytes(expected_deck(story.archives.members["deck"][NAMES[0]]))
    second = bytes(expected_deck(story.archives.members["deck"][NAMES[1]]))
    profile = story.addr["gSaveProfile"]
    saved = b"".join(struct.pack("<B21sHB3x", 1, b"My Deck", struct.unpack_from("<H", deck, 12)[0], i)
                     + deck for i, deck in enumerate((player, second)))
    story.cpu.mem_write(profile + 0xEC, saved)
    story.cpu.mem_write(profile + 0x2438, struct.pack("<I", 1 << 8))
    story.cpu.mem_write(profile + 0x2448, b"Test\0")
    decks = story.select_loaded(encounter, encounter.stem, player)
    expect("saved decks unchanged", story.cpu.mem_read(profile + 0xEC, len(saved)) == saved, True)
    expect("active mode", story.word(story.addr["gSaveProfileMode"]), 0)
    config = story.config
    name, value = (b"My Almighty Legend", 750) if opponent == WEST else (b"Pretty & Prettier", 780)
    expect("deck name", config[0x222:0x25C].split(b"\0")[0], name)
    expect("trophy value", struct.unpack_from("<H", config, 0x2DE)[0], value)
    return story, decks


def play(link, files, invitation, opponent):
    story, _ = prepare(link, files, invitation, opponent)
    return story.config


def check_screen(crc, opponent):
    # The lower panel shows Test / My Deck / 0. Wait for the turn contest.
    if crc((82, 231, 216, 281)) != 0x23576143:
        return None
    expected = {WEST: 0x1F7B7F48, NICO: 0x4AA385D3}
    expect("opponent, deck name and trophy value", crc((82, 39, 216, 89)), expected[opponent])
    return True


def run(link, edited, emulator):
    original = pac.nitrofs_files((link / ROM).read_bytes())
    changed = pac.nitrofs_files((edited / ROM).read_bytes())
    archive = "Data_arc_pac/RPG_SCRIPT_J.pac"
    members = dict(pac.parse_pac(original[archive]))
    script = rpg_ws.parse(members["duel01.lzws"])
    data = bytearray(script.data)
    expect("event 10 record", struct.unpack_from("<3H", data, 0x227C), (3, 0, 85))
    struct.pack_into("<H", data, 0x2280, 86)
    members["duel01.lzws"] = replace(script, data=bytes(data)).pack()
    expected = pac.pack_pac(list(members.items()))
    expect("only West's opponent changed", changed == {**original, archive: expected}, True)

    west = play(link, original, WEST, WEST)
    nico = play(link, original, NICO, NICO)
    expect("different opponents", west != nico, True)
    expect("event 10 uses Nico", play(link, changed, WEST, NICO) == nico, True)
    expect("event 20 unchanged", play(link, changed, NICO, NICO) == nico, True)
    print("ARM OK: West to Nico, event 20 unchanged, both cancellations and saved decks intact", flush=True)

    if emulator:
        player = bytes(expected_deck(dict(pac.parse_pac(original[DECK]))[NAMES[0]]))
        save = start(link, player, campaign_event=WEST.event)
        for folder, opponent in ((link, WEST), (edited, NICO)):
            with duel_session(emulator, folder / ROM, save) as root:
                play_scene(root, None, None, campaign=lambda crc, advance, rival=opponent: check_screen(crc, rival))
            print(f"{folder} melonDS OK: event 10, {opponent.name.decode()} in the turn contest", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("edited", type=Path)
    parser.add_argument("--melonds", type=Path)
    args = parser.parse_args()
    run(args.reference, args.edited, args.melonds)
