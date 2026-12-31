"""Follow a BYYP deck filename edit from two car01 encounters to the opening hands.

    python tools/check_deck_redirect.py build/eur
    python tools/check_deck_redirect.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds

Compare two independent edits to bin.pac: a deck redirect and a status change.
With --salida redirect row 23 alone and check Narumi as the control.
Each defaults to an in-memory edit. With --rom or --status-rom, require the
corresponding NitroFS edit and use that image for the check.
The story VM, deck lookup, recording and deal execute in linked ARM code.
The profile, menu replies, presentation, seed and starting player are controlled.
"""

import argparse
import struct
from pathlib import Path
from typing import NamedTuple

import card_prop
import deck_index
import opponents
import pac
from check_deck_index import expected_deck
from check_display_cells import ARGS, expect
from check_duel_opening import Opening
from check_replay_decks import Recorder, Slot, run_stage
from check_rpg_paths import RETURN, STACK, StoryReplay
from check_story_entry import ENTRY, LOADER
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_SP,
)

BIN = "Data_arc_pac/bin.pac"
DECK = "Data_arc_pac/deck.pac"
PLAYER = "rpg003_4_uryu.ydc"
REPLACEMENT = "WCS053_SinParadox"
ROSSI = "RPG023_4_Rossi"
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
SALIDA = Encounter(23, 1031, b"Salida Noula", "RPG026_8_Sarida", 770, 0x42E1, 0x246A, 0x2A40, 0x42CA, 5)


def redirect(files, stem, edited=None, *, target=NARUMI):
    """Build the expected archive independently of the CSV and Ninja invocation."""
    decks = deck_index.deck_names(files[DECK])
    tables = dict(pac.parse_pac(files[BIN]))
    names = deck_index.unpack(tables[deck_index.INDEX], tables[deck_index.NAMES], decks)
    for encounter in (NARUMI, SALIDA):
        expect(f"original row {encounter.row}", names[encounter.row], encounter.stem)
    if stem.lower() == target.stem.lower():
        raise ValueError("the replacement must select another deck")
    names[target.row] = stem
    tables[deck_index.INDEX], tables[deck_index.NAMES] = deck_index.pack(names, decks)
    expected = pac.pack_pac(list(tables.items()))
    if edited is None:
        return {**files, BIN: expected}
    changed = {key for key in files.keys() | edited.keys() if files.get(key) != edited.get(key)}
    expect("changed NitroFS files", changed, {BIN})
    expect(f"only row {target.row} redirected to {stem}", edited[BIN] == expected, True)
    return edited


def change_value(files, edited=None):
    """Require only the row 22 halfword change in the second, independent image."""
    tables = dict(pac.parse_pac(files[BIN]))
    status = bytearray(tables[opponents.STATUS])
    offset = NARUMI.row * opponents.RECORD.size + 2
    expect("Narumi status", struct.unpack_from("<H", status, offset)[0], 1330)
    struct.pack_into("<H", status, offset, 1333)
    tables[opponents.STATUS] = bytes(status)
    expected = {**files, BIN: pac.pack_pac(list(tables.items()))}
    if edited is not None:
        expect("only Narumi status value changed in NitroFS", edited == expected, True)
        return edited
    return expected


class StoryDuel(StoryReplay):
    """Run the two original scripts, including the 0xA81 handler and PAC lookups."""

    field_script = "car01"
    skip_window = True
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

    def menu_variables(self):
        return {0x27E0: 1, 3: 0}

    def menu(self, slots, cancel):
        """Enter the actor interaction and supply the menu reply, not the event ID."""
        e, b = self.encounter, self.branches
        if e.participant == NARUMI.participant:
            actor, gate, prompt, row, line = 3, 0x496E, 0x408A, 2, (31, 40)
            options = (301, 369, 358, 359, 391)
        else:
            actor, gate, prompt, row, line = 4, 0x497E, 0x426A, 1, (152, 50)
            options = (301, 358, 359, 370, 391)
        expect("interaction slots", (slots[12], slots[20]), (0x4933, 0x4933))
        b.expect(gate, 0x901, 0x27E0, start=slots[12], argument=actor)
        b.finish(1)
        b.expect(prompt, 0x886, 0, *options, 0xFFFFFFFF, 32)
        self.cpu.mem_write(b.data + 0x104, struct.pack("<I", 10 if cancel else row))
        self.cpu.reg_write(UC_ARM_REG_R0, 0)
        if cancel:
            before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
            self.until(b.returned, RETURN)
            expect("cancelled story unchanged", self.cpu.mem_read(b.story_save, 0x4AC) == before, True)
            expect("no map change", self.word(self.state + 0x77C), 0)
            return
        # Acknowledge the portrait, caption and waits before the event write.
        for command in (0x550, 0x552, 0x554, 0xA01, 0x882, 0x554, 0xA01, 0x888):
            self.until(b.returned, b.dispatch)
            actual, _ = self.command(b.label, b.script.code, b.vm, b.data)
            expect("invitation", actual, command)
            if command == 0x882:
                expect("speaker and line", (self.word(b.data + 4), self.word(b.data + 8)), line)
            self.cpu.mem_write(b.data + 0x104, bytes(4))
            self.cpu.reg_write(UC_ARM_REG_R0, 0)
        b.expect(e.write, 0x900, 3, e.event)
        b.finish()
        b.expect(e.write + 9, 0x280, e.path, 1)
        b.finish()
        self.story = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
        expect("requested script", self.story[4:19], b"data/duel01.ws\0")
        expect("map request", self.word(self.state + 0x77C), 1)

    def skip_input(self, target, key, touch, *, skip):
        """Run the skip test at the end of the field frame with a suspended VM."""
        b, cpu = self.branches, self.cpu
        frame = self.addr["func_ov031_0216bd60"]
        cpu.mem_write(self.addr["data_ov028_0215b928"], struct.pack("<H", key))
        cpu.mem_write(self.addr["gStoryTouch"] + 0x1C, bytes([touch]))
        cpu.reg_write(UC_ARM_REG_R4, self.state)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        b.ips, b.results = [], []
        if not skip:
            before = self.word(self.state + 0xE4)
            self.until(frame + 0x3C8, frame + 0x420)
            expect("no new entry", b.ips, [])
            expect("still waiting", self.word(b.vm + 0x14), 2)
            expect("wait state", self.word(self.state + 0xC8), 5)
            expect("unchanged countdown", self.word(self.state + 0xE4), before)
            return
        selector = self.word(self.state + 0x7A0)
        self.until(frame + 0x3C8, selector)
        expect("skip slot", cpu.reg_read(UC_ARM_REG_R0), 18)
        self.until(selector, self.addr[ENTRY])
        expect("skip target", cpu.reg_read(UC_ARM_REG_R0), target)
        expect("frame caller", cpu.reg_read(UC_ARM_REG_LR), frame + 0x420)
        self.until(self.addr[ENTRY], b.dispatch)
        b.pending(0x6516, 0x900, 0x2712, 0)
        b.finish()
        b.expect(0x3603, 0x900, 0x2728, 1)

    def intro(self, slots, skip):
        """Run loader case 8, including the timed window for the skip input."""
        b, cpu = self.branches, self.cpu
        cpu.mem_write(self.state + 0x48, struct.pack("<I", 8))
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        b.ips, b.results = [], []
        self.until(self.addr[LOADER], self.addr[ENTRY])
        expect("normal slot", cpu.reg_read(UC_ARM_REG_R0), slots[3])
        self.until(self.addr[ENTRY], b.dispatch)
        stop = self.addr[LOADER] + 0x310
        waits = []
        writes = []
        # duel01 enables the skip window only for selected event ranges.
        initial_writes = [(0x2712, 1)] if self.skip_window else []
        for _ in range(32):
            command, _ = self.command(b.label, b.script.code, b.vm, b.data)
            arg = self.word(b.data + 4)
            if command == 0xA01:
                self.until(b.dispatch, stop)
                waits.append(arg)
                if len(waits) == 1:
                    expect("before skip window", arg, 5)
                    self.skip_input(slots[18], 1, 2, skip=False)
                if len(waits) == 2:
                    expect("skip window", (arg, writes), (25, initial_writes))
                    self.skip_input(slots[18], 0, 0, skip=False)
                    self.skip_input(slots[18], 2, 1, skip=False)
                    if skip:
                        self.skip_input(slots[18], *skip, skip=True)
                        return
                self.maps.check_wait(b.vm, arg)
                stop = RETURN
                cpu.reg_write(UC_ARM_REG_SP, STACK)
                cpu.reg_write(UC_ARM_REG_LR, RETURN)
                b.ips, b.results = [], []
                self.until(self.addr["func_ov031_02162bcc"], b.dispatch)
                continue
            if command == 0x900:
                if arg == 0x2728:
                    b.pending(0x3603, 0x900, 0x2728, 1)
                    expect("intro waits", waits, [5, 25, 30, 30, 60, 30, 35, 5])
                    expect("skip window", writes, initial_writes + [(0x2712, 0)])
                    return
                writes.append((arg, self.word(b.data + 8)))
                b.finish()
            elif command == 0x901:
                expect("event variable", arg, 3)
                b.finish(self.encounter.event)
            elif command in (0x318, 0x980, 0x102, 0x31C):
                cpu.mem_write(b.data + 0x104, bytes(4))
                cpu.reg_write(UC_ARM_REG_R0, 0)
            else:
                raise SystemExit(f"unexpected intro command {command:#x}")
            b.ips, b.results = [], []
            self.until(b.returned, b.dispatch)
        raise SystemExit("duel intro did not finish")

    def check_entries(self, stem, script, rows):
        b = self.branches
        e = self.encounter
        b.bind(script)
        slots = {r.slot: r.target for r in rows}
        if stem == self.field_script:
            for cancel in (True, False):
                with self.maps.isolated(), b.case(stem, self.menu_variables()):
                    self.menu(slots, cancel)
            return

        # Stop both shortcuts at the same dispatch as the unskipped scene.
        # Execute the full handler once after comparing the requests.
        expect("duel slots", (slots[3], slots[18]), (0x64A9, 0x6511))
        cases = ((1, 0), (0, 2), None) if self.skip_window else (None,)
        for skip in cases:
            with self.maps.isolated(), b.case(stem, {}):
                self.cpu.mem_write(b.story_save, self.story)
                self.intro(slots, skip)
                b.finish()
                b.read(0x3609, 3, e.event)
                # The wrapper is reached by JMP, not the CALL checked by b.expect.
                b.results = []
                self.until(b.returned, b.dispatch)
                expect("duel command and IP", self.command(stem, script.code, b.vm, b.data), (0xA81, 0x2054))
                expect("record and return path", (self.word(b.data + 4), self.word(b.data + 8)),
                       (e.record, e.return_path))
                if not skip:
                    self.load_decks(b, e)

    def load_decks(self, b, e):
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
        path = f"data/{self.field_script}.ws\0".encode("ascii")
        expect("return script", self.cpu.mem_read(b.story_save + 4, len(path)), path)
        self.config = bytes(self.cpu.mem_read(self.addr["gDuelSetup"], SETUP_SIZE))

    def select(self, encounter, stem):
        player = bytes(expected_deck(self.archives.members["deck"][PLAYER]))
        profile = self.addr["gSaveProfile"]
        marker, = struct.unpack_from("<H", player, 12)
        self.cpu.mem_write(profile + 0xEC, struct.pack("<B21sHB3x", 1, b"My Deck", marker, 0) + player)
        self.cpu.mem_write(profile + 0x2438, struct.pack("<I", 1 << 8))  # English
        self.cpu.mem_write(profile + 0x2448, b"Test\0")
        return self.select_loaded(encounter, stem, player)

    def select_loaded(self, encounter, stem, player):
        """Use the current profile. The supplied deck is only an expectation."""
        self.encounter = encounter
        members = self.archives.members
        path = f"Deck/{stem}.ydc"
        enemy = members["deck"][stem.lower() + ".ydc"]
        decks = [player, bytes(expected_deck(enemy))]
        expect("required opponent main deck size", struct.unpack_from("<I", decks[1])[0], 40)
        self.story_requests(self.field_script, False)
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


def prepare_encounter(root, files, encounter, stem, first, *, seed=SEED):
    story = StoryDuel(root, files, extra_archives=("deck",))
    decks = story.select(encounter, stem)
    return record_encounter(root, story, decks, first, seed)


def record_encounter(root, story, decks, first, seed):
    recorder, ordered = record_setup(root, story.archives.members["bin2"], story.config, decks, first, seed)
    return story.config, recorder, ordered


def record_setup(root, cards, config, decks, first, seed, *, from_script=False):
    """Record the supplied two-player setup. Use the expected decks only for comparison."""
    indices = {cid: i for i, cid in enumerate(card_prop.cids_by_index(cards["card_intid.bin"]))}
    ordered = [sorted_deck(raw, indices) for raw in decks]
    recorder = Recorder(root, cards)
    recorder.cpu.mem_write(recorder.config, config)
    run_stage(recorder, 0)
    expect("packed decks", recorder.events, ["Save_PackDeck"] * 2)
    expect("released allocations", recorder.live, set())
    source = recorder.config + 0x460
    expect("setup block", source, recorder.addr["data_020b8bec"])
    expect("sorted decks", recorder.cpu.mem_read(source + 0x2C, 2 * DECK_SIZE) == b"".join(ordered), True)
    if from_script:
        expect("script seed and first turn", (recorder.word(source), recorder.word(source + 0x28)), (seed, first))
    else:
        # The intervening seed and first-turn selection are outside these slices.
        recorder.store(source, seed)
        recorder.store(source + 0x28, first)
    recorder.store(recorder.game + 0xF88, first)
    run_stage(recorder, 1)
    read = recorder.cpu.mem_read
    expect("overlay setup copy", read(source, 0x338) == read(recorder.setup, 0x338), True)
    return recorder, ordered


def encounter_hands(root, files, encounter, stem):
    config, recorder, ordered = prepare_encounter(root, files, encounter, stem, first=0)
    duel = StoryOpening(root, recorder.cards, recorder)
    duel.play(ordered, 0, first=0, seed=SEED, expired=False)
    hands = []
    for side in (0, 1):
        packed = duel.cpu.mem_read(duel.players + side * 0xB3C + 0x124, 20)
        hands.append(tuple(value & 0x3FFF for value, in struct.iter_unpack("<I", packed)))
    return config, hands


def check_redirect(root, files, changed, replacement, status, *, target=NARUMI):
    neighbor = SALIDA if target == NARUMI else NARUMI
    for encounter in (NARUMI, SALIDA):
        original, before = encounter_hands(root, files, encounter, encounter.stem)
        stem = replacement if encounter == target else encounter.stem
        updated, after = encounter_hands(root, changed, encounter, stem)
        value = 1330 if encounter == NARUMI else 1240
        expect("original values[1]", struct.unpack_from("<H", original, 0x2DE)[0], value)
        if status is not None:
            rated, hands = encounter_hands(root, status, encounter, encounter.stem)
            want = bytearray(original)
            if encounter == NARUMI:
                struct.pack_into("<H", want, 0x2DE, 1333)
            expect("status edit in setup", rated == want, True)
            expect("unchanged hands after status edit", hands, before)
        expect("profile hand", before[0], (8682, 8029, 8314, 6117, 8453))
        expect("same player hand", after[0], before[0])
        hand = (9139, 8563, 8398, 8397, 6822) if encounter == NARUMI else (7821, 6278, 6129, 5799, 5323)
        expect("original opponent hand", before[1], hand)
        if encounter == neighbor:
            expect("same neighboring setup", updated == original, True)
            expect("same neighboring hand", after[1], before[1])
            continue
        start = DECK_START + DECK_SIZE
        end = start + DECK_SIZE
        expect("only opponent deck changed", updated[:start] + updated[end:] == original[:start] + original[end:], True)
        expect("different opening hand", after[1] != before[1], True)
        if replacement == REPLACEMENT:
            expect("edited opponent hand", after[1], (9232, 9041, 9041, 9041, 4930))
        elif replacement == ROSSI:
            expect("Rossi opening hand", after[1], (8358, 6999, 6999, 6642, 4965))
        print(f"{root} row {target.row}, {stem}: {before[1]} -> {after[1]}")
    deals = 6 if status is not None else 4
    extra = ", value 1333 preserves hands" if status is not None else ""
    print(f"{root} OK: {deals} story deals, row {target.row} redirected, player and row {neighbor.row} unchanged, "
          f"shop cancellation, full intro, A and touch skips{extra}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="read the redirected PAC from this edited ROM")
    parser.add_argument("--salida", action="store_true", help="redirect Salida Noula (row 23) instead of Narumi")
    parser.add_argument("--stem", help="40-card replacement, default SinParadox for Narumi or Rossi for Salida")
    parser.add_argument("--status-rom", type=Path, help="separate image with only row 22 value_02 set to 1333")
    args = parser.parse_args()
    if args.salida and args.status_rom:
        parser.error("--status-rom applies only to the Narumi comparison")
    target = SALIDA if args.salida else NARUMI
    stem = args.stem if args.stem is not None else (ROSSI if args.salida else REPLACEMENT)
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    edited = pac.nitrofs_files(args.rom.read_bytes()) if args.rom else None
    try:
        changed = redirect(files, stem, edited, target=target)
    except ValueError as exc:
        parser.error(str(exc))
    status = None
    if not args.salida:
        status = change_value(files, pac.nitrofs_files(args.status_rom.read_bytes()) if args.status_rom else None)
    print("Reading", args.rom or "in-memory bin.pac")
    for root in args.links:
        check_redirect(root, files, changed, stem, status, target=target)


if __name__ == "__main__":
    main()
