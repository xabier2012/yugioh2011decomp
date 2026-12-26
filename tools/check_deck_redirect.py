"""Follow a BYYP deck filename edit from two car01 encounters to the opening hands.

    python tools/check_deck_redirect.py build/eur
    python tools/check_deck_redirect.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds

Without --rom, rebuild bin.pac in memory. With --rom, require exactly the
same NitroFS edit in that image and use its files for the second run.
The story VM, deck lookup, recording and deal execute in linked ARM code.
The profile, entry points, transitions, seed and starting player are controlled.
"""

import argparse
import struct
from pathlib import Path
from typing import NamedTuple

import card_prop
import deck_index
import pac
from check_deck_index import expected_deck
from check_display_cells import ARGS, expect
from check_duel_opening import Opening
from check_replay_decks import Recorder, Slot, run_stage
from check_rpg_paths import StoryReplay
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

BIN = "Data_arc_pac/bin.pac"
DECK = "Data_arc_pac/deck.pac"
PLAYER = "rpg003_4_uryu.ydc"
REPLACEMENT = "WCS053_SinParadox"
SEED = 0x12345678
SETUP_SIZE = 0x7E8
DECK_START = 0x48C
DECK_SIZE = 192


class Encounter(NamedTuple):
    row: int
    participant: int
    name: bytes
    stem: str
    event: int
    write: int
    path: int
    record: int
    return_path: int
    turn_option: int


NARUMI = Encounter(22, 31, b"Narumi", "RPG024_8_Narumi", 760, 0x4142, 0x23D0, 0x2A04, 0x42BC, 7)
CONTROL = Encounter(23, 1031, b"Salida Noula", "RPG026_8_Sarida", 770, 0x42E1, 0x246A, 0x2A40, 0x42CA, 5)


def redirect(files, stem, edited=None):
    """Build the expected archive independently of the CSV and Ninja invocation."""
    decks = deck_index.deck_names(files[DECK])
    tables = dict(pac.parse_pac(files[BIN]))
    names = deck_index.unpack(tables[deck_index.INDEX], tables[deck_index.NAMES], decks)
    for encounter in (NARUMI, CONTROL):
        expect(f"original row {encounter.row}", names[encounter.row], encounter.stem)
    if stem.lower() == NARUMI.stem.lower():
        raise ValueError("the replacement must select another deck")
    names[NARUMI.row] = stem
    tables[deck_index.INDEX], tables[deck_index.NAMES] = deck_index.pack(names, decks)
    expected = pac.pack_pac(list(tables.items()))
    if edited is None:
        return {**files, BIN: expected}
    changed = {key for key in files.keys() | edited.keys() if files.get(key) != edited.get(key)}
    expect("changed NitroFS files", changed, {BIN})
    expect(f"only row {NARUMI.row} redirected to {stem}", edited[BIN] == expected, True)
    return edited


class StoryDuel(StoryReplay):
    """Run the two original scripts, including the 0xA81 handler and PAC lookups."""

    reading_decks = False

    def intercept(self, cpu, pc, size, name):
        if self.reading_decks:
            # Follow the path chosen by the game. PacArchives.read checks the
            # linked lookup's file offset and length before supplying any bytes.
            if name == "RomFile_Lookup":
                raw = bytes(cpu.mem_read(cpu.reg_read(ARGS[0]), 64))
                self.path = raw.split(b"\0", 1)[0].decode("ascii")
                folder, member = self.path.lstrip("/").lower().split("/")
                self.blob = self.archives.members[folder][member]
                self.paths.append(self.path)
                return
            if name in ("File_Load", "RomFile_Exists"):
                return
            if name == "RomFile_Read":
                self.transfers.append((self.path, self.word(cpu.reg_read(ARGS[0]) + 8), cpu.reg_read(ARGS[2])))
        super().intercept(cpu, pc, size, name)

    def trace_setup(self, cpu, pc, size, name):
        if name == "func_02051aac":
            # Skip only the CP15 data cache sweep here.
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
            return
        count = {"Story_PrepareDuel": 2, "DuelSetup_SetDeck": 2, "DuelSetup_SetOpponentFromRow": 3}[name]
        self.calls.append((name, *(cpu.reg_read(reg) for reg in ARGS[:count])))

    def check_entries(self, stem, script, rows):
        b = self.branches
        e = self.encounter
        b.bind(script)
        with self.maps.isolated(), b.case(stem, {}):
            if stem == "car01":
                # Start just after the menu choice, at the two argument loads.
                b.expect(e.write, 0x900, 3, e.event, start=e.write - 6)
                b.finish()
                b.expect(e.write + 9, 0x280, e.path, 1)
                b.finish()
                self.story = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
                expect("requested script", self.story[4:19], b"data/duel01.ws\0")
                expect("map request", self.word(self.state + 0x77C), 1)
                return

            self.cpu.mem_write(b.story_save, self.story)
            expect("duel entry", [r.target for r in rows if r.slot == 18], [0x6511])
            b.expect(0x6516, 0x900, 0x2712, 0, start=0x6511)
            b.finish()
            b.expect(0x3603, 0x900, 0x2728, 1)
            b.finish()
            b.read(0x3609, 3, e.event)
            # This wrapper is reached by JMP, not the CALL checked by b.expect.
            b.results = []
            self.until(b.returned, b.dispatch)
            expect("duel command and IP", self.command(stem, script.code, b.vm, b.data), (0xA81, 0x2054))
            expect("record and return path", (self.word(b.data + 4), self.word(b.data + 8)), (e.record, e.return_path))
            self.paths, self.transfers, self.calls = [], [], []
            for name in ("func_02051aac", "Story_PrepareDuel", "DuelSetup_SetDeck", "DuelSetup_SetOpponentFromRow"):
                pc = self.addr[name]
                self.cpu.hook_add(UC_HOOK_CODE, self.trace_setup, name, begin=pc, end=pc)
            self.reading_decks = True
            b.finish(limit=6000000)
            self.reading_decks = False
            expect("duel setup calls", self.calls, [
                ("Story_PrepareDuel", b.base + e.record, b.base + e.return_path),
                ("DuelSetup_SetDeck", 0, self.addr["gSaveProfile"] + 0xEC),
                ("DuelSetup_SetOpponentFromRow", 1, e.participant, e.row),
            ])
            expect("return script", self.cpu.mem_read(b.story_save + 4, 14), b"data/car01.ws\0")
            self.config = bytes(self.cpu.mem_read(self.addr["gDuelSetup"], SETUP_SIZE))

    def select(self, encounter, stem):
        self.encounter = encounter
        members = self.archives.members
        path = f"Deck/{stem}.ydc"
        enemy = members["deck"][stem.lower() + ".ydc"]
        decks = [bytes(expected_deck(data)) for data in (members["deck"][PLAYER], enemy)]
        expect("required opponent main deck size", struct.unpack_from("<I", decks[1])[0], 40)
        profile = self.addr["gSaveProfile"]
        marker, = struct.unpack_from("<H", decks[0], 12)
        self.cpu.mem_write(profile + 0xEC, struct.pack("<B21sHB3x", 1, b"My Deck", marker, 0) + decks[0])
        self.cpu.mem_write(profile + 0x2438, struct.pack("<I", 1 << 8))  # English
        self.cpu.mem_write(profile + 0x2448, b"Test\0")
        self.story_requests("car01", False)
        self.story_requests("duel01", False)

        status, index, names = "/Bin/EnemyStatus.bin", "/Bin/DECK_FileIdx.bin", "/Bin/DECK_FileName.bin"
        expect("status, index, names, existence and load", self.paths[-5:], [status, index, names, path, path])
        expect("deck reads", self.transfers[-4:], [
            (status, encounter.row * 12, 12),
            (index, 0, len(members["bin"][deck_index.INDEX])),
            (names, 0, len(members["bin"][deck_index.NAMES])),
            (path, 0, len(enemy)),
        ])
        config = self.config
        expect("participants", struct.unpack_from("<2I", config, 0xD8), (0, encounter.participant))
        expect("deck rows", struct.unpack_from("<2I", config, 0xE8), (0, encounter.row))
        expect("opponent name", config[0xFC + 58:0xFC + 116].split(b"\0")[0], encounter.name)
        expect("player and slot options", struct.unpack_from("<3I", config, 0x464), (0, 0, 1))
        expect("turn option", struct.unpack_from("<I", config, 0x488)[0], encounter.turn_option)
        expect("loaded decks", config[DECK_START:DECK_START + 2 * DECK_SIZE] == b"".join(decks), True)
        return decks


def sorted_deck(raw, indices):
    """Model the section sort before the shuffle. Keep all three count fields."""
    sections = []
    for count, start in zip(struct.unpack_from("<3I", raw), (12, 0x84, 0xA2), strict=True):
        cards = struct.unpack_from(f"<{count}H", raw, start)
        sections.append(sorted(cards, key=indices.__getitem__))
    return Slot.deck(sections)


class StoryOpening(Opening):
    def __init__(self, root, cards, recorder):
        super().__init__(root, cards)
        # Carry over both linked structures without directly seeding the piles.
        read = recorder.cpu.mem_read
        self.cpu.mem_write(self.addr["gDuelSetup"], bytes(read(recorder.config, SETUP_SIZE)))
        self.cpu.mem_write(self.setup, bytes(read(recorder.setup, 0x338)))

    def start_deal(self, decks, side, first, seed, expired, setup):
        expect("mode and pair", (self.word(self.game + 0xB80), self.word(self.game + 0xBBC)), (0, 0))
        expect("seed and sides", tuple(self.word(self.setup + i) for i in (0, 4, 0x28)), (seed, side, first))
        self.start_setup(side, first, setup._replace(mode=0), expire=expired, expected_limit=0xFFFFFFFF)


def encounter_hands(root, files, encounter, stem):
    story = StoryDuel(root, files, extra_archives=("deck",))
    decks = story.select(encounter, stem)
    cards = story.archives.members["bin2"]
    indices = {cid: i for i, cid in enumerate(card_prop.cids_by_index(cards["card_intid.bin"]))}
    ordered = [sorted_deck(raw, indices) for raw in decks]
    recorder = Recorder(root, cards)
    recorder.cpu.mem_write(recorder.config, story.config)
    run_stage(recorder, 0)
    expect("packed decks", recorder.events, ["Save_PackDeck"] * 2)
    expect("released allocations", recorder.live, set())
    source = recorder.config + 0x460
    expect("setup block", source, recorder.addr["data_020b8bec"])
    expect("sorted decks", recorder.cpu.mem_read(source + 0x2C, 2 * DECK_SIZE) == b"".join(ordered), True)
    # The intervening seed and first-turn selection are outside these slices.
    recorder.store(source, SEED)
    recorder.store(source + 0x28, 0)
    run_stage(recorder, 1)
    read = recorder.cpu.mem_read
    expect("overlay setup copy", read(source, 0x338) == read(recorder.setup, 0x338), True)
    duel = StoryOpening(root, cards, recorder)
    duel.play(ordered, 0, first=0, seed=SEED, expired=False)
    hands = []
    for side in (0, 1):
        packed = duel.cpu.mem_read(duel.players + side * 0xB3C + 0x124, 20)
        hands.append(tuple(value & 0x3FFF for value, in struct.iter_unpack("<I", packed)))
    return story.config, hands


def check_redirect(root, files, changed, replacement):
    for encounter in (NARUMI, CONTROL):
        original, before = encounter_hands(root, files, encounter, encounter.stem)
        stem = replacement if encounter == NARUMI else encounter.stem
        updated, after = encounter_hands(root, changed, encounter, stem)
        expect("profile hand", before[0], (8682, 8029, 8314, 6117, 8453))
        expect("same player hand", after[0], before[0])
        if encounter == CONTROL:
            expect("same neighboring setup", updated == original, True)
            expect("neighboring hand", before[1], (7821, 6278, 6129, 5799, 5323))
            expect("same neighboring hand", after[1], before[1])
            continue
        start = DECK_START + DECK_SIZE
        end = start + DECK_SIZE
        expect("only opponent deck changed", updated[:start] + updated[end:] == original[:start] + original[end:], True)
        expect("original opponent hand", before[1], (9139, 8563, 8398, 8397, 6822))
        expect("different opening hand", after[1] != before[1], True)
        if replacement == REPLACEMENT:
            expect("edited opponent hand", after[1], (9232, 9041, 9041, 9041, 4930))
        print(f"{root} row 22, {stem}: {before[1]} -> {after[1]}")
    print(f"{root} OK: 4 story deals, row 22 redirected, player and row 23 unchanged")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="read the redirected PAC from this edited ROM")
    parser.add_argument("--stem", default=REPLACEMENT, help="new row 22 stem with a 40-card main deck")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    edited = pac.nitrofs_files(args.rom.read_bytes()) if args.rom else None
    try:
        changed = redirect(files, args.stem, edited)
    except ValueError as exc:
        parser.error(str(exc))
    print("Reading", args.rom or "in-memory bin.pac")
    for root in args.links:
        check_redirect(root, files, changed, args.stem)


if __name__ == "__main__":
    main()
