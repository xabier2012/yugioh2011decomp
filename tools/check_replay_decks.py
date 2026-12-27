"""Check the replay deck stream and two phase changes with Unicorn 2.1.4.

    python tools/check_replay_decks.py build/eur build/eur/shift-ov003

Run the recording and playback sections of overlay 3, skipping display setup
and the actual duel. Transfer save data to a fresh CPU via a 64 KiB cartridge.
"""

import argparse
import struct
from contextlib import ExitStack
from functools import partial
from itertools import pairwise
from pathlib import Path

import card_prop
import deck
import pac
from check_display_cells import ARGS, STACK, Machine, expect
from check_duel_cleanup import Cleanup
from check_duel_return import ReturnPath
from check_duel_timeout import read_notices
from check_replay_choice import ReplayChoice
from check_replay_list import direct_list
from check_replay_prompt import show_prompt
from check_replay_start import StartReplay
from check_shift import overlays
from check_story_save import StorySave
from duel_state import query_state, turn_state
from message_text import LANGUAGES
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

HEAP = {0xDC: 0x02350000, 0x98: 0x02350400}
TABLES = {"card_prop.bin": 0x02310000, "card_intid.bin": 0x02320000}
SOURCE = 0x02360000
NAMES = ("rpg001_0_syoki.ydc", "rtlr009.ydc", "rtlr010.ydc", "rtlr014.ydc")
ACTIONS = ((0, 1), (1, 2))
# (offset in the log, offset in gDuelSetup, bytes)
FIELDS = ((0x10, 0xF8, 0xEC), (0xFC, 0x314, 0x76), (0x174, 0x38C, 0xA4))
STAGES = ("func_ov003_02142ac4", "func_ov003_02144d40")


class Slot:
    def __init__(self, slot, row, indices):
        self.name = f"player0{slot}".encode("ascii").ljust(20, b"\0")
        self.language = (0, 1, 6, 3)[slot]
        self.flag = slot % 2
        sections = [[int(c, 16) for c in row[k]] for k in ("main", "side", "extra")]
        main, side, extra = sections
        marker = main[1]
        self.source = struct.pack("<B21sHB3x", self.language, self.name, marker, self.flag) + self.deck(sections)
        self.sorted = self.deck([sorted(cards, key=indices.get) for cards in sections])
        self.marker = marker

        # Sorting by index alone is insufficient. A CID may occur in both
        # main and side, and the game's pairwise swaps are not stable.
        cards = [(indices[c], False) for c in main + extra] + [(indices[c], True) for c in side]
        for i in range(len(cards)):
            for j in range(i + 1, len(cards)):
                if cards[i][0] > cards[j][0]:
                    cards[i], cards[j] = cards[j], cards[i]
        ids = [index for index, _ in cards]
        pos = max(i for i, index in enumerate(ids) if index == indices[marker])
        self.decoded_marker = ids[pos - 1] if pos else 0
        header = (int(self.language != 0) | self.flag << 1 | pos << 2 | len(ids) << 9 |
                  ids[0] << 16 | int(self.language == 6) << 30)
        stream = bytearray(struct.pack("<I", header) + self.name)
        for previous, current in pairwise(ids):
            units, remainder = divmod(current - previous, 250)
            repeats, prefix = divmod(units, 6)
            stream.extend(b"\xff" * repeats)
            if prefix:
                stream.append(249 + prefix)
            stream.append(remainder)
        mask = sum(1 << i for i, (_, is_side) in enumerate(cards) if is_side)
        stream.extend(mask.to_bytes((mask.bit_length() + 7) // 8, "little"))
        self.packed = bytes(stream).ljust(128, b"\0") if 125 <= len(stream) <= 127 else bytes(stream)

    @staticmethod
    def deck(sections):
        raw = bytearray(192)
        for i, (values, start) in enumerate(zip(sections, (12, 0x84, 0xA2), strict=True)):
            struct.pack_into("<I", raw, 4 * i, len(values))
            struct.pack_into(f"<{len(values)}H", raw, start, *values)
        return bytes(raw)

    def verify(self, m, i, playback):
        read = m.cpu.mem_read
        language = 1 if playback and self.language == 3 else self.language
        expect("deck language", read(m.config + 0x1E4 + i, 1)[0], language)
        expect("deck name", read(m.config + 0x1E8 + 58 * i, 21), self.name + b"\0")
        expect("flag", read(m.config + 0x2D0 + i, 1)[0], self.flag)
        marker = self.decoded_marker if playback else self.marker
        expect("marker", m.word(m.config + 0x2D4 + 2 * i) & 65535, marker)
        expect("sorted deck", read(m.config + 0x48C + i * 192, 192), self.sorted)


def run_stage(m, stage):
    # Both slices start at basic blocks that reload their own inputs.
    table = m.addr["data_ov003_0228faa8"]
    start = m.addr[STAGES[stage]]
    expect("stage target", m.word(table + stage * 4), start)
    begin, end = ((0x234, 0x578), (0, 0x2F0))[stage]
    m.cpu.reg_write(UC_ARM_REG_SP, STACK)
    m.cpu.emu_start(start + begin, start + end, count=5000000)
    expect("stop before graphics", m.cpu.reg_read(UC_ARM_REG_PC), start + end)


def position(m, offset, count):
    expect("base", m.word(m.game + 0x1C74), m.log)
    expect("cursor", m.word(m.game + 0x1C78), m.log + offset)
    expect("actions", m.word(m.state + 0x1A0), count)


def check_log(m, expected):
    actual = m.cpu.mem_read(m.log, len(expected))
    if actual != expected:
        first = next(i for i, value in enumerate(actual) if expected[i] != value)
        raise SystemExit(f"log +{first:#x}: got {actual[first]:#04x}, expected {expected[first]:#04x}")


def restore(m, slots, record):
    expect("playback", m.word(m.config + 0x80), 13)
    # A missing entry must leave the entire deck untouched.
    read = m.cpu.mem_read
    before = read(m.config + 0x48C, 4 * 192)
    run_stage(m, 0)
    for i, slot in enumerate(slots):
        if slot:
            slot.verify(m, i, True)
        else:
            expect("unused deck", read(m.config + 0x48C + i * 192, 192), before[i * 192:(i + 1) * 192])
    expect("paired", m.word(m.config + 0xBC), int(sum(map(bool, slots)) > 2))
    check_log(m, record)
    run_stage(m, 1)
    for offset, field, size in FIELDS:
        expect("restored setup", read(m.config + field, size), record[offset:offset + size])
    mode, = struct.unpack_from("<I", record, 12)
    expect("original mode and phase", (m.word(m.config + 0x80), m.word(m.config + 0x84)), (mode, 17))
    expect("link byte", read(m.game + 0xF58, 1)[0], record[8])
    expect("turn", (m.word(m.game + 0xF88), m.word(m.setup + 0x28)), (record[9], record[9]))
    expect("setup halfword", read(m.game + 0x12AA, 2), record[10:12])
    expect("initial words", read(m.setup, 8), record[0x218:0x220])


def playback(m, slots, record):
    restore(m, slots, record)
    offset = len(record) - 2 * len(ACTIONS)
    position(m, offset, 0)
    # Enter the playback branch of the linked phase dispatcher.
    m.store(m.setup + 8, 4)
    query = query_state(m.addr)
    for i, (side, slot) in enumerate(ACTIONS):
        m.store(turn_state(m.addr) + 0x34, side)
        fields = (0x4C, 0x58, 0x6C, 0x74)
        pending = (2, 1, 0xFF, side ^ 1)
        for field, value in zip(fields, pending, strict=True):
            m.store(query + field, value)
        for player, mode, accepted in ((side ^ 1, 1, False), (side, 0, False), (side, 1, True)):
            expect("phase result", m.call("func_ov003_0219e684", player, mode), 0)
            position(m, offset + 2 * (i + accepted), i + accepted)
            expected = (0, 0, 13 + slot, side) if accepted else pending
            expect("phase fields", tuple(m.word(query + field) for field in fields), expected)
            check_log(m, record)


class Recorder(Machine):
    def __init__(self, root, cards, *, seed=0xABC123):
        super().__init__(root, hooks=["File_Load", "Heap_Free", "Heap_Alloc", "Save_PackDeck", "Save_UnpackDeck"])
        self.seed = seed
        self.cards = cards
        self.game = self.addr["gGameState"]
        self.config = self.addr["gDuelSetup"]
        self.setup = self.addr["data_ov003_02299114"]
        self.state = self.addr["data_ov003_022943f8"]
        self.log = self.addr["data_020b6d90"]
        self.live = set()

    def word(self, site):
        return struct.unpack("<I", self.cpu.mem_read(site, 4))[0]

    def store(self, site, value):
        self.cpu.mem_write(site, struct.pack("<I", value))

    def hook(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        result = 0
        if name == "Heap_Alloc":
            expect("heap args", (b, c), (4, 0))
            result = HEAP[a]
        elif name == "File_Load":
            path = bytes(cpu.mem_read(a, 40)).split(b"\0")[0].decode()
            stem = path.split("/")[-1].lower()
            expect("file args", (b, c), (4, 0))
            result = TABLES[stem]
            cpu.mem_write(result, self.cards[stem])
        elif name in ("Save_PackDeck", "Save_UnpackDeck"):
            self.events.append(name)
            return
        elif name == "Heap_Free":
            self.live.remove(a)
        if result:
            expect("double allocation", result in self.live, False)
            self.live.add(result)
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def header(self, slots, mode=1, flag=0, override=0, *, turn=27, profile=None):
        cpu = self.cpu
        self.store(self.config + 0x80, mode)
        self.store(self.config + 0xBC, int(len(slots) == 4))
        cpu.mem_write(self.game + 0x12AA, struct.pack("<H", override))
        cpu.mem_write(self.game + 0xF58, bytes([flag]))
        self.store(self.game + 0xF88, turn)
        if len(slots) == 2:
            # Even a populated third slot is ignored when the pair flag is off.
            self.store(self.config + 0x48C + 2 * 192, 1)
        cpu.mem_write(self.log, b"\xA5" * 0xEFC)
        for i, slot in enumerate(slots):
            if slot:
                cpu.mem_write(SOURCE, slot.source)
                self.call("DuelSetup_SetDeck", i, SOURCE)

        expected = bytearray(0xEFC)
        offset = 0x240
        for i, slot in enumerate(slots):
            if slot:
                size = len(slot.packed)
                struct.pack_into("<H", expected, 0x238 + i * 2, size)
                expected[offset:offset + size] = slot.packed
                offset += size
        # The stored offset is relative to the second word. The first
        # action starts three bytes after the last packed deck.
        struct.pack_into("<I", expected, 4, offset - 1)
        offset += 3
        run_stage(self, 0)
        check_log(self, expected)
        count = sum(map(bool, slots))
        expect("packed", self.events, ["Save_PackDeck"] * count)
        expect("live allocations", self.live, set())
        for i, slot in enumerate(slots):
            if slot:
                slot.verify(self, i, False)

        struct.pack_into("<BBHI", expected, 8, flag, turn, override, mode)
        for dest, field, size in FIELDS:
            data = bytes((n * 17 + dest) % 256 for n in range(size))
            if dest == 0x10:
                data = bytes([1] * 4) + b"".join(f"Guest{i}".encode("ascii").ljust(58, b"\0") for i in range(6, 10))
            elif dest == 0xFC:
                data = b"\x01\x01" + b"".join(f"Team{i}".encode("ascii").ljust(58, b"\0") for i in range(2))
            elif profile is not None:
                # The sentinel pattern tests restoration but is unsafe as a set of portrait IDs.
                expect("appearance and options size", len(profile), size)
                data = profile
            cpu.mem_write(self.config + field, data)
            expected[dest:dest + size] = data
        # A nonzero even second word distinguishes the paired name
        # selector (parity) from the two-player selector (zero test).
        expected[0x218:0x220] = struct.pack("<2I", self.seed, 2 if count == 4 else 1)
        cpu.mem_write(self.addr["data_020b8bec"], bytes(expected[0x218:0x220]))
        self.store(self.state + 0x1A0, 123)
        run_stage(self, 1)
        check_log(self, expected)
        position(self, offset, 0)
        return expected, offset

    def record(self, slots, mode=1, flag=0, override=0):
        expected, offset = self.header(slots, mode, flag, override)
        for n, (side, slot) in enumerate(ACTIONS, 1):
            self.store(turn_state(self.addr) + 0x34, side)
            self.call("func_ov003_0224c4cc", slot)
            expected[offset:offset + 2] = bytes([7 | side << 7, slot])
            offset += 2
            position(self, offset, n)
            check_log(self, expected)
        return bytes(self.cpu.mem_read(self.log, offset))

    def replay(self, slots, record):
        self.events.clear()
        self.store(self.config + 0x80, 13)
        self.store(self.config + 0xBC, 42)
        self.cpu.mem_write(self.game + 0xF58, b"\x05")
        self.cpu.mem_write(self.game + 0x12AA, b"\x45\x23")
        self.cpu.mem_write(self.game + 0x1C74, b"\xCC" * 8)
        self.cpu.mem_write(self.config + 0x1E4, b"\xA5" * 0xF8)
        self.cpu.mem_write(self.config + 0x48C, b"\xA5" * (4 * 192))
        for _, field, size in FIELDS:
            self.cpu.mem_write(self.config + field, b"\xCC" * size)
        self.cpu.mem_write(self.addr["data_020b8bec"], bytes(8))
        self.store(self.game + 0xF88, 0)
        playback(self, slots, record)
        expect("unpacked", self.events, ["Save_UnpackDeck"] * sum(map(bool, slots)))
        expect("live allocations", self.live, set())

    def skip(self, mode, flag):
        self.store(self.config + 0x80, mode)
        self.cpu.mem_write(self.game + 0x12AA, bytes(2))
        self.cpu.mem_write(self.game + 0xF58, bytes([flag]))
        self.store(self.state + 0x1A0, 123)
        self.cpu.mem_write(self.game + 0x1C74, b"\xCC" * 8)
        original = b"\xA5" * 0xEFC
        self.cpu.mem_write(self.log, original)
        run_stage(self, 0)
        expect("no early reset", self.cpu.mem_read(self.game + 0x1C74, 8), b"\xCC" * 8)
        run_stage(self, 1)
        expect("disabled pointers", self.cpu.mem_read(self.game + 0x1C74, 8), bytes(8))
        expect("retained action count", self.word(self.state + 0x1A0), 123)
        expect("no packed decks", self.events, [])
        check_log(self, original)


class RecordedReplay(StartReplay):
    def __init__(self, path, save, records, *, slots, play):
        super().__init__(path, save, records, index=6)
        self.slots = slots
        self.play = play

    def visible_name(self):
        return b"@xTeam1" if len(self.slots) == 4 else b"@xGuest6"

    def windows(self, end):
        # The selected row now shows the RTC stamp and turn from cleanup.
        turn, = struct.unpack_from("<I", self.records[self.index][0], 0x234)
        details = {(2, 4): 0x8A55E99A, (2, 99): 0x2E2BAA1D, (4, 99): 0x775F8ADF}[len(self.slots), turn]
        super().windows(end, expected=(details, 0x7A9B58AF))

    def setup(self):
        super().setup()
        m = self.m
        before = m.word(m.overlay + 0x28)
        self.play(m, self.slots, self.records[self.index][0])
        expect("released tables and decks", m.word(m.overlay + 0x28), before)
        expect("no cartridge I/O during playback", self.save.transfers, [])


def save_record(root, cards, files, archives, record, *, choice="append", turn=99):
    language = LANGUAGES.index("e" if choice == "save" else "s")
    m = Cleanup(root, cards, files, 1, 1, 0, cursor=len(record), turn=turn)
    m.store(m.addr["gSaveProfile"] + 0x2438, language << 8)
    m.cpu.mem_write(m.log, record)
    m.run_cleanup()
    m.resume(2)
    finished = bytearray(record)
    struct.pack_into("<I", finished, 0, len(record))
    struct.pack_into("<I", finished, 0x234, turn)
    check_log(m, finished)
    path = ReturnPath(m, archives, language)
    path.start_log()
    show_prompt(path, len(record))
    with ExitStack() as hooks:
        save = StorySave(m, hooks, cartridge_only=True)
        prompt = ReplayChoice(path, hooks, save)
        expect("initial story", m.call("Save_CommitStory", limit=5000000), 0)
        prompt.prepare(choice, record=bytes(finished))
        prompt.select(choice)
        # A separate CPU will reload the story and the newest directory.
        prompt.finish(choice, resumed=True)
        expect("cartridge signature", m.call("Save_WriteSignature"), 0)
        save.check_io("replay cartridge")
        return bytes(save.backup), prompt.records


def from_list(root, cards, files, archives, slots, record, *, play=playback, turn=99):
    cartridge = save_record(root, cards, files, archives, record, turn=turn)
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    language = LANGUAGES.index("s")
    m = Cleanup(root, cards, files, 1, 1, 19)
    m.store(m.addr["gSaveProfile"] + 0x2438, language << 8)
    m.run_cleanup()
    m.resume(2)
    path = ReturnPath(m, archives, language)
    direct_list(path, root, table, deletion=partial(RecordedReplay, slots=slots, play=play), cartridge=cartridge)


def read_slots(source):
    cards, _, files = read_notices(source)
    archives = pac.nitrofs_files(source.read_bytes())
    cids = card_prop.cids_by_index(cards["card_intid.bin"])
    _, rows = deck.read_decks(archives["Data_arc_pac/deck.pac"], {f"0x{x:04X}" for x in cids})
    indices = {value: i for i, value in enumerate(cids)}
    decks = {row["name"]: row for row in rows}
    slots = [Slot(i, decks[name], indices) for i, name in enumerate(NAMES)]
    return cards, files, archives, slots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    cards, files, archives, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    a, b, c, d = slots
    cases = (([a, b], 1, 0, 0), (slots, 1, 0, 0), ([a, None, c, d], 14, 3, 1), ([a, None, c, None], 7, 1, 1),
             ([a, b, None, None], 2, 2, 0))
    for root in args.links:
        disabled = Recorder(root, cards)
        for mode in range(8, 13):
            disabled.skip(mode, 0)
        for mode in (1, 13):
            for flag in (1, 3):
                disabled.skip(mode, flag)
        sizes = []
        for party, mode, flag, override in cases:
            m = Recorder(root, cards)
            record = m.record(party, mode, flag, override)
            m.replay(party, record)
            if all(party):
                from_list(root, cards, files, archives, party, record)
                sizes.append(len(record))
        print(f"{root} OK: 5 deck round trips, 9 bypasses, 2 cartridge loads {sizes}, 14 phase changes")


if __name__ == "__main__":
    main()
