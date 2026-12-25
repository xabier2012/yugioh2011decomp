"""Replay the card panel's description lookup, marker searches and mask expansion."""

import struct
from itertools import pairwise

import card_prop
import card_text
import pac
from check_display_cells import ARGS, SCRATCH, STACK, Machine, expect
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

SIZE = card_text.TEXT_BUFFER
INDEX = 0x02320000
HEAP = 0x02360000
MARKERS = {
    # Two-byte Japanese and Korean keys, then the single-byte Western key.
    0: (b"\x81\x9c", 0x4B4),
    6: (b"\xa1\xdc", 0x4EE),
}
WESTERN = (b"\x9d", 0x524)


def samples(files, language, marker):
    """Use known boundaries for fixtures and split actual records on the localized key."""
    part = marker + b"A"
    for mask in (-1, 0, 1, 2, 3):
        for pieces in ((), (part,), (part, part), (marker, part) if len(marker) == 2 else (marker + part,)):
            # After a hit the caller advances two bytes even for the Western key.
            yield None, 0, mask, b"XY", pieces
    for table in ("jr" if language == 0 else "jegfisk"[language]):
        index, _, data = card_text.filenames(table)
        offsets = [offset for _, offset in card_text.INDEX.iter_unpack(files[index])]
        blob = files[data]
        expect(f"{table} description end", offsets[-1], len(blob))
        first_marked = True
        first_plain = True
        for record, (start, end) in enumerate(pairwise(offsets[1:]), 1):
            text = blob[start:end].split(b"\0", 1)[0]
            if marker not in text:
                if first_plain:
                    yield table, record, 0, text, ()
                    first_plain = False
                continue
            if first_marked:
                yield table, record, -1, text, ()
                first_marked = False
            starts = []
            offset = text.find(marker)
            while offset >= 0:
                starts.append(offset)
                offset = text.find(marker, offset + 2)
            spans = pairwise([*starts, len(text)])
            yield table, record, 0x15555555, text[:starts[0]], [text[a:b] for a, b in spans]


class Fragments(Machine):
    def __init__(self, root, files):
        super().__init__(root, duel=False, hooks=[
            "Heap_Alloc", "Heap_Free", "CardInfo_FindDescriptionMarker", "File_ReadPart",
            "Card_GetDesc", "Card_GetRubyDesc",
        ])
        self.files = files
        ids = files["card_intid.bin"]
        self.cids = card_prop.cids_by_index(ids)
        self.call("Card_InitFiles", SCRATCH)
        self.cpu.mem_write(SCRATCH + 0x100, ids)
        self.cpu.mem_write(SCRATCH + 0x3C, struct.pack("<I", SCRATCH + 0x100))
        self.source = self.addr["sCardTextBuffer"]
        self.start = self.addr["CardInfo_DrawPanel"]
        self.buffer = self.addr["sCardInfoDescriptionText"]
        self.profile = self.addr["gSaveProfile"]
        self.panel = self.addr["sCardInfoPanel"]
        self.mask = self.addr["sCardInfoDescription"] + 0x34
        expect("description window", self.mask - self.buffer, SIZE)

    def hook(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        if name in ("Card_GetDesc", "Card_GetRubyDesc"):
            self.lookups.append((name, a))
            return
        if name == "File_ReadPart":
            path = bytes(cpu.mem_read(a, 32)).split(b"\0")[0].decode("ascii").lower().lstrip("/")
            path = path.replace("#", self.language)
            self.reads.append((path, b, c, d))
            expect(self.label + " read", self.reads, self.requests[:len(self.reads)])
            cpu.mem_write(b, self.files[path.removeprefix("bin2/")][c:c + d])
            cpu.reg_write(UC_ARM_REG_R0, 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
            return
        if name == "CardInfo_FindDescriptionMarker":
            key = bytes(cpu.mem_read(a, 2)).rstrip(b"\0")
            call = (cpu.reg_read(UC_ARM_REG_LR) & ~1) - 4
            self.calls.append((call - self.start, key, b - self.buffer))
            return
        if name == "Heap_Alloc":
            slot = len(self.blocks)
            if slot >= len(self.sizes):
                raise SystemExit(f"{self.label}: unexpected fragment allocation")
            expect(self.label + " allocation", (a, b, c), (self.sizes[slot], 4, 0))
            result = HEAP + slot * SIZE
            self.blocks.append(result)
            cpu.reg_write(UC_ARM_REG_R0, result)
        else:
            self.released.append(a)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def lookup(self, table, record, cached):
        index, _, data = card_text.filenames(table)
        position = record * 8 + 4
        entry = self.files[index][position:position + 12]
        start, _, end = struct.unpack("<3I", entry)
        self.cpu.mem_write(self.panel + 4, struct.pack("<I", self.cids[record]))
        self.cpu.mem_write(SCRATCH + 8, struct.pack("<I", INDEX if cached else 0))
        if cached:
            # Even with the normal Japanese table in memory, ruby reads its own index.
            ordinary, _, _ = card_text.filenames(self.language)
            self.cpu.mem_write(INDEX, self.files[ordinary])
        source = bytearray(b"\xCC" * SIZE)
        self.cpu.mem_write(self.source, bytes(source))
        if not cached or table == "r":
            self.requests.append(("bin2/" + index, self.source, position, 12))
            source[:12] = entry
        self.requests.append(("bin2/" + data, self.source, start, end - start))
        source[:end - start] = self.files[data][start:end]
        return bytes(source)

    def case(self, language, marker, site, table, record, mask, prefix, pieces, cached):
        self.language = "jegfisk"[language]
        self.label = f"{table or self.language} record {record} cached {cached} mask {mask:#x}"
        text = prefix + b"".join(pieces)
        expected = text
        calls = []
        self.sizes = []
        if mask >= 0:
            calls.append((site, marker, 0))
            expected = prefix
            pos = len(prefix)
            if pieces:
                self.sizes.append(len(prefix) + 1)
            for i, piece in enumerate(pieces):
                calls.append((site, marker, pos + 2))
                self.sizes.append(len(piece) + 1)
                expected += (b"@T0" if mask & (1 << i) else b"@T1") + piece
                pos += len(piece)
        if len(pieces) > 30 or len(expected) >= SIZE:
            raise SystemExit(f"{self.label}: exceeds the description window")
        self.blocks, self.released, self.calls = [], [], []
        cpu = self.cpu
        self.requests, self.reads, self.lookups = [], [], []
        # Set the ruby bit for non-Japanese languages too. They must use Card_GetDesc.
        settings = (language << 8) | (0 if table == "j" else 1 << 14)
        cpu.mem_write(self.profile + 0x2438, struct.pack("<I", settings))
        guard = struct.pack("<iII", mask, 0x12345678, 0x87654321)
        cpu.mem_write(self.buffer, b"\xA5" * SIZE)
        cpu.mem_write(self.mask, guard)
        lookups = []
        if table:
            entry = 0x3F8
            source = self.lookup(table, record, cached)
            lookups.append(("Card_GetRubyDesc" if table == "r" else "Card_GetDesc", self.cids[record]))
            cpu.reg_write(UC_ARM_REG_R4, self.panel)
        else:
            # Synthetic inputs enter at MI_CpuCopy8, just after the lookup.
            entry = 0x42C
            source = text.ljust(SIZE, b"\0")
            cpu.mem_write(self.source, source)
            cpu.reg_write(ARGS[0], self.source)
            cpu.reg_write(ARGS[1], self.buffer)
            cpu.reg_write(ARGS[2], SIZE)
            cpu.reg_write(UC_ARM_REG_R4, self.buffer)
            cpu.reg_write(UC_ARM_REG_R6, self.profile)
        cpu.reg_write(UC_ARM_REG_R7, self.panel + 0x80)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        end = self.start + 0x622
        cpu.emu_start((self.start + entry) | 1, end, count=500000)
        expect(self.label + " lookup", self.lookups, lookups)
        expect(self.label + " reads", self.reads, self.requests)
        expect(self.label + " mask and state", cpu.mem_read(self.mask, 12), guard)
        expect(self.label + " stop", cpu.reg_read(UC_ARM_REG_PC), end)
        expect(self.label + " stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        expect(self.label + " searches", self.calls, calls)
        expect(self.label + " allocations", len(self.blocks), len(self.sizes))
        expect(self.label + " releases", self.released, self.blocks)
        expect(self.label + " pointer", cpu.mem_read(self.panel + 0x84, 4), struct.pack("<I", self.buffer))
        # Without expansion the copy includes the untouched tail of the shared read buffer.
        output = expected.ljust(SIZE, b"\0") if self.sizes else source
        if cpu.mem_read(self.buffer, SIZE) != output:
            raise SystemExit(self.label + ": incorrect tagged description")


def check_fragments(root, archives):
    files = dict(pac.parse_pac(archives["Data_arc_pac/bin2.pac"]))
    machine = Fragments(root, files)
    count = 0
    for language in range(7):
        marker, site = MARKERS.get(language, WESTERN)
        for case in samples(files, language, marker):
            for cached in ((False, True) if case[0] else (False,)):
                machine.case(language, marker, site, *case, cached)
                count += 1
    return count
