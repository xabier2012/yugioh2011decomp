"""Replay the card panel's description copy, marker searches and mask expansion."""

import struct
from itertools import pairwise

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
            yield "fixture", mask, b"XY", pieces
    for table in ("jr" if language == 0 else "jegfisk"[language]):
        index, _, data = card_text.filenames(table)
        offsets = [offset for _, offset in card_text.INDEX.iter_unpack(files[index])]
        blob = files[data]
        expect(f"{table} description end", offsets[-1], len(blob))
        for record, (start, end) in enumerate(pairwise(offsets[1:]), 1):
            text = blob[start:end].split(b"\0", 1)[0]
            if marker not in text:
                continue
            label = f"{table} record {record}"
            starts = []
            offset = text.find(marker)
            while offset >= 0:
                starts.append(offset)
                offset = text.find(marker, offset + 2)
            spans = pairwise([*starts, len(text)])
            yield label, 0x15555555, text[:starts[0]], [text[a:b] for a, b in spans]


class Fragments(Machine):
    def __init__(self, root):
        super().__init__(root, duel=False, hooks=["Heap_Alloc", "Heap_Free", "CardInfo_FindDescriptionMarker"])
        self.start = self.addr["func_02022380"]
        self.buffer = self.addr["data_02111c7c"]
        self.profile = self.addr["gSaveProfile"]
        self.panel = self.addr["sCardInfoPanel"] + 0x80

    def hook(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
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

    def case(self, language, marker, site, label, mask, prefix, pieces):
        self.label = f"{label} language {language} mask {mask:#x}"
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
        cpu.mem_write(SCRATCH, text.ljust(SIZE, b"\0"))
        cpu.mem_write(self.profile + 0x2438, struct.pack("<I", language << 8))
        cpu.mem_write(self.addr["sCardInfoDescription"] + 0x34, struct.pack("<i", mask))
        # Enter at MI_CpuCopy8 after the string lookup and stop before the tilemap update.
        for reg, value in ((ARGS[0], SCRATCH), (ARGS[1], self.buffer), (ARGS[2], SIZE),
                           (UC_ARM_REG_R4, self.buffer), (UC_ARM_REG_R6, self.profile),
                           (UC_ARM_REG_R7, self.panel), (UC_ARM_REG_SP, STACK)):
            cpu.reg_write(reg, value)
        end = self.start + 0x622
        cpu.emu_start((self.start + 0x42C) | 1, end, count=500000)
        expect(self.label + " stop", cpu.reg_read(UC_ARM_REG_PC), end)
        expect(self.label + " stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        expect(self.label + " searches", self.calls, calls)
        expect(self.label + " allocations", len(self.blocks), len(self.sizes))
        expect(self.label + " releases", self.released, self.blocks)
        expect(self.label + " pointer", cpu.mem_read(self.panel + 4, 4), struct.pack("<I", self.buffer))
        if cpu.mem_read(self.buffer, SIZE) != expected.ljust(SIZE, b"\0"):
            raise SystemExit(self.label + ": incorrect tagged description")


def check_fragments(root, archives):
    machine = Fragments(root)
    files = dict(pac.parse_pac(archives["Data_arc_pac/bin2.pac"]))
    count = 0
    for language in range(7):
        marker, site = MARKERS.get(language, WESTERN)
        for case in samples(files, language, marker):
            machine.case(language, marker, site, *case)
            count += 1
    return count
