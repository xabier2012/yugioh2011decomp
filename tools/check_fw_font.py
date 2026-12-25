#!/usr/bin/env python3
"""Check the linked ARM9 font readers and ITCM glyph drawing routines."""

import argparse
import struct
from pathlib import Path

import fw_font
import lcfont
import pac
from check_display_cells import ARGS, Machine, expect
from check_shift import check
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

BASE = 0x02200000


class FontCache(Machine):
    """Run the linked file-backed readers with only the final file read intercepted."""

    def __init__(self, root, members, korean):
        super().__init__(root, duel=False, hooks=["File_ReadPart"])
        self.files = {f"font/{name}": raw for name, raw in members.items()}
        self.files.update({f"lcfont/{name}": raw for name, raw in korean.items()})
        self.state = self.addr["gTextState"]
        self.next = {"Latin": 0, "Wide": 0}
        self.slots = {"Latin": [None] * 32, "Wide": [None] * 32}
        self.reads = self.hits = 0

    def hook(self, cpu, pc, size, name):
        path, dest, offset, length = (cpu.reg_read(reg) for reg in ARGS)
        path = bytes(cpu.mem_read(path, 32)).split(b"\0")[0].decode("ascii")
        raw = self.files[path.lower()]
        expect(path + " read in bounds", 0 < length <= len(raw) - offset, True)
        self.events.append((path, dest, offset, length))
        cpu.mem_write(dest, raw[offset:offset + length])
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def advances(self):
        for height in (8, 10, 12, 14, 8):
            path = f"font/fw_r{height:02}{height:02}l.bin"
            prefix = self.files[path][:128]
            self.events.clear()
            for code in (0, 1, 254, 255):
                value = self.call("Font_GetFWLatinAdvance", code, height)
                check(path + " advance", value, fw_font.unpack(prefix)[code])
            expect(path + " prefix", self.events, [(path, self.addr["sFontLatinAdvances"], 0, 128)])
            check(path + " height", int.from_bytes(self.cpu.mem_read(self.state + 32, 4), "little"), height)

    def clear_wide(self):
        # The overlay 31 caller clears codes only. Check both rings, including the next slots.
        start = self.addr["sFontWideTags"]
        end = self.addr["sFontLatinGlyphs"] + 32 * 128
        before = self.cpu.mem_read(start, end - start)
        codes = self.addr["sFontWideCodes"] - start
        before[codes:codes + 64] = bytes(64)
        self.call("Font_ClearWideCodes")
        expect("wide code invalidation", self.cpu.mem_read(start, end - start) == before, True)
        self.slots["Wide"] = [None] * 32
        self.check_cursors()

    def check_cursors(self):
        expect("independent cursors", struct.unpack("<II", self.cpu.mem_read(self.state + 16, 8)),
               (self.next["Latin"], self.next["Wide"]))

    def glyph(self, code, height, language, *, korean_slot=None, shift=0):
        self.call("Font_SetLanguage", language)
        latin = language not in (0, 6) or code < 128
        side = "Latin" if latin else "Wide"
        key = code & 0xFFFF
        tag = language << 4 | height
        slots = self.slots[side]
        if (key, tag) in slots:
            index = slots.index((key, tag))
            miss = False
        else:
            index = self.next[side]
            self.next[side] = (index + 1) % 32
            slots[index] = (key, tag)
            miss = True
        dest = self.addr[f"sFont{side}Glyphs"] + index * 128
        if korean_slot is None:
            name = f"fw_r{height:02}{height:02}{'l' if latin else 'a'}.bin"
            path = "font/" + name
            font = fw_font.FONTS[name]
            start = font.offset(code if latin else fw_font.WIDE_CODES[code])
            length = height * height // 2
        else:
            path = f"lcfont/LC_KOR{height}.bin"
            length = height * 2
            start = korean_slot * length
        label = f"{path} {code:#x} language {language}"
        raw = self.files[path.lower()][start:start + length]
        if korean_slot is None:
            # Partial reads preserve the stale tail of a reused slot.
            expected = raw + self.cpu.mem_read(dest + length, 128 - length)
        else:
            expected = expand_korean(raw, height, shift)
        self.events.clear()
        check(label + " pointer", self.call("Font_GetFWGlyph", code, height), dest)
        expect(label + " reads", self.events, [(path, dest, start, length)] if miss else [])
        expect(label + " pixels", bytes(self.cpu.mem_read(dest, 128)), bytes(expected))
        self.reads += int(miss)
        self.hits += int(not miss)
        self.check_cursors()
        width = 1 if latin else 2
        address = self.addr[f"sFont{side}Codes"] + index * width
        check(label + " key", int.from_bytes(self.cpu.mem_read(address, width), "little"), key)
        check(label + " tag", self.cpu.mem_read(self.addr[f"sFont{side}Tags"] + index, 1)[0], tag)

    def verify(self):
        expect("initial reader state", any(self.cpu.mem_read(self.state, 40)), False)
        self.advances()
        for code in range(33):
            self.glyph(code + 32, 14, 1)
            self.glyph(code + 0x8140, 14, 0)
        # Revisit the newest, second-oldest and evicted code. Hits never change the cursor.
        for code in (32, 2, 0):
            self.glyph(code + 32, 14, 1)
            self.glyph(code + 0x8140, 14, 0)
        for height in (8, 10, 12, 14):
            for language in (0, 1, 2, 6):
                self.glyph(65, height, language)
            self.glyph(255, height, 1)
            for code in (0x8140, 0x817E, 0x8180, 0x83D6, 0x8754, 0x875D, 0x889F):
                self.glyph(code, height, 0)
            if height != 8:
                for code in (0x9FFC, 0xE040, 0xEAA4):
                    self.glyph(code, height, 0)
        self.clear_wide()
        self.glyph(255, 14, 1)
        self.glyph(0xEAA4, 14, 0)
        self.korean()
        return self.reads, self.hits

    def korean(self):
        for height in (10, 12):
            # A resident non-Korean FW sheet cannot satisfy a Korean request.
            self.cpu.mem_write(self.addr["gFontSheets"] + (height // 2 - 4) * 8 + 4, struct.pack("<I", BASE))
            for alternate in (False, True):
                self.cpu.mem_write(self.state + 12, struct.pack("<I", alternate))
                self.clear_wide()
                for code in lcfont.KOREAN_SYMBOLS:
                    shift = (3 if height == 10 else 4) if code == 0xA1A4 else 0
                    self.glyph(code, height, 6, korean_slot=lcfont.korean_slot(code, alternate), shift=shift)
                for first, last, _ in lcfont.KOREAN_WIDE_RANGES:
                    for code in (first, last):
                        self.glyph(code, height, 6, korean_slot=lcfont.korean_slot(code, alternate))
                for code, slot in ((0xB0A1, 959), (0xB0FE, 1052), (0xB1A1, 1053), (0xC8FE, 3308),
                                   (0x1007E, 384), (0x2026, 387), (0xA1A3, 360)):
                    self.glyph(code, height, 6, korean_slot=slot)
                self.glyph(0x1002E, height, 6, korean_slot=78, shift=4 if height == 10 else 5)
                self.glyph(0x1B0A1, height, 6, korean_slot=959)
                self.glyph(0xA3B0, height, 6, korean_slot=499 if alternate else 80)
                # The alternate flag is absent from the key. It takes invalidation to refresh a digit.
                self.cpu.mem_write(self.state + 12, struct.pack("<I", not alternate))
                self.glyph(0xA3B0, height, 6, korean_slot=499 if alternate else 80)
                self.clear_wide()
                self.glyph(0xA3B0, height, 6, korean_slot=80 if alternate else 499)


def expand_korean(raw, height, shift):
    """Expand big-endian monochrome rows to the reader's four-bit pixel buffer."""
    result = bytearray(128)
    for y, (row,) in enumerate(struct.iter_unpack(">H", raw)):
        for x in range(16):
            if (row << shift) & (0x8000 >> x):
                pixel = y * height + x
                result[pixel // 2] |= 15 << (4 * (pixel % 2))
    return result


def check_expansion(machine):
    """Cover both halves of each row, including word crossings and set padding bits."""
    glyph = BASE + 4
    cpu = machine.cpu
    guard = b"\x75\xE3\x91\xD4"
    cases = 0
    for height in (10, 12, 14):
        for bit in range(16):
            rows = b"".join((0x8000 >> ((bit + y) % 16)).to_bytes(2, "big") for y in range(height))
            cpu.mem_write(glyph - 4, guard + rows.ljust(128, b"\xA5") + guard)
            machine.call("Font_ExpandKoreanGlyph", height, glyph)
            expected = guard + expand_korean(rows, height, 0) + guard
            if cpu.mem_read(glyph - 4, len(expected)) != expected:
                raise SystemExit(f"Korean expansion or guard mismatch at height {height}, starting bit {bit}")
            cases += 1
    return cases


BLITTERS = (
    ("Font_BlitFW4bpp", False, None, False, 1),
    ("Font_BlitFWMask", False, None, True, 1),
    ("Font_BlitFWWideMask", False, None, True, 3),
    ("Font_BlitFW8bpp", False, 7, False, 1),
    ("Font_BlitFW8bppWideMask", False, 7, True, 3),
    ("Font_BlitFWLinear", True, None, False, 1),
    ("Font_BlitFWLinearMask", True, None, True, 1),
)


def glyph_image(background, ramp, size, x, y, columns, linear, bank, threshold, span):
    """Expand pixels separately, preserving the destination under transparent pixels."""
    expected = fw_font.unpack(background) if bank is None else bytearray(background)
    for i, nibble in enumerate(ramp):
        value = int(nibble >= 4) if threshold else nibble
        if not value:
            continue
        py = y + i // size
        for dx in range(span):
            px = x + i % size + dx
            if linear:
                index = py * columns * 8 + px
            else:
                index = (py // 8 * columns + px // 8) * 64 + py % 8 * 8 + px % 8
            expected[index] = value if bank is None else bank * 16 + value
    return fw_font.pack(expected) if bank is None else bytes(expected)


def check_glyph_draws(machine):
    """Compare blank tiles with unaligned, padded input on patterned tiles."""
    dest = BASE + 0x1000
    cpu = machine.cpu
    columns = 8
    buf_size = columns * 8 * 32
    guard = b"ZZZZ"
    pattern = bytes(range(256)) * (buf_size // 256)
    draws = padded = 0
    for name, linear, default_bank, threshold, span in BLITTERS:
        for size in (8, 10, 12, 14):
            ramp = bytes((x + 3 * y) % 16 for y in range(size) for x in range(size))
            glyph = fw_font.pack(ramp)
            for offset in range(5):
                # The first case reproduces the aligned ramp with tight rows.
                # Exercise every source alignment and a changing alignment across rows.
                src = BASE + offset
                pad = 1 if offset else 0
                row = size // 2
                stride = row + pad
                raw = b"\xFF" * offset + b"".join(glyph[i:i + row] + b"\xFF" * pad
                                                   for i in range(0, len(glyph), row)) + b"\xFF" * 8
                cpu.mem_write(BASE, raw)
                bank = (default_bank, 0, 1, 8, 15)[offset] if default_bank is not None else None
                background = pattern if offset else bytes(buf_size)
                y = 7
                for shift in range(8):
                    x = 8 + shift if offset else shift
                    image = glyph_image(background, ramp, size, x, y, columns, linear, bank, threshold, span)
                    cpu.mem_write(dest - 4, guard + background + guard)
                    args = (columns, dest, stride)
                    if bank is not None:
                        args = (bank, *args)
                    machine.call(name, src, x, y, size, *args, limit=20000)
                    actual = cpu.mem_read(dest - 4, buf_size + 8)
                    label = f"{name} size {size} x={x} alignment={src % 4} bank={bank}"
                    check(label, actual == guard + image + guard, True)
                    if offset:
                        padded += 1
                    else:
                        draws += 1
                check(name + " unchanged source", cpu.mem_read(BASE, len(raw)) == raw, True)
    return draws, padded


def check_glyph_accesses(machine):
    """Check all aligned reads and destination writes, including transparent words."""
    cpu = machine.cpu
    dest = BASE + 0x1000
    reads, writes = [], []

    def observe(uc, access, address, size, value, data):
        (reads if access == UC_MEM_READ else writes).append((address, size))

    handle = cpu.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, observe, begin=BASE - 4, end=dest + 0x800)
    count = 0
    try:
        cpu.mem_write(BASE, bytes(160))
        pattern = bytes(range(256)) * 8
        cpu.mem_write(dest, pattern)
        for name, linear, bank, _, span in BLITTERS:
            step = 8 if bank is not None else 4
            for size in (-1, 0, 8, 10, 12, 14):
                stride = size // 2 if size > 0 else 4
                for x in range(8):
                    src = BASE + x % 4
                    tiles = 3 if x + size + span - 1 > 16 else 2
                    expected_reads, expected_writes = [], []
                    for row in range(size):
                        aligned = (src + row * stride) & ~3
                        expected_reads.extend((aligned + i, 4) for i in (0, 4, 4, 8))
                        y = row + 7
                        for tile in range(tiles):
                            index = y * 8 + tile if linear else (y // 8 * 8 + tile) * 8 + y % 8
                            for byte in range(0, step, 4):
                                word = (dest + index * step + byte, 4)
                                expected_reads.append(word)
                                expected_writes.append(word)
                    reads.clear()
                    writes.clear()
                    args = (8, dest, stride)
                    if bank is not None:
                        args = (bank, *args)
                    machine.call(name, src, x, 7, size, *args, limit=20000)
                    label = f"{name} size {size} x={x}"
                    expect(label + " reads", reads, expected_reads)
                    expect(label + " writes", writes, expected_writes)
                    expect(label + " transparency", cpu.mem_read(dest, len(pattern)) == pattern, True)
                    count += 1
        return count
    finally:
        cpu.hook_del(handle)


def check_glyph_copy(machine, raw, font, codes):
    """Distinguish a fixed-size copy from a copy of the visible glyph alone."""
    cpu = machine.cpu
    buffer = machine.addr["sFontFWGlyph"]
    state = machine.addr["gTextState"]
    check("initial FW mode", bytes(cpu.mem_read(state, 4)), bytes(4))
    # Supply a known tail for reads beyond the final glyph in a sheet.
    padded = raw + bytes(range(128))
    cpu.mem_write(BASE + len(raw), padded[len(raw):])
    saved = bytes(cpu.mem_read(buffer - 4, 136))
    copies = 0
    try:
        for slot in (0, font.count // 2, font.count - 1):
            start = font.offset(slot)
            source = padded[start:start + 128]
            for mode in (0, 1, 2):
                cpu.mem_write(state, struct.pack("<I", mode))
                cpu.mem_write(buffer, b"\xA5" * 128)
                result = machine.call("Font_CopyFWGlyph", codes[slot], font.size)
                label = f"FW {font.size} Latin={font.latin} slot {slot} mode {mode}"
                check(label + " copy address", result, buffer)
                expected = bytes((value >> 1) & 0x77 for value in source) if mode else source
                check(label + " copy and guards", cpu.mem_read(buffer - 4, 136) == saved[:4] + expected + saved[-4:], True)
                check(label + " source unchanged", cpu.mem_read(BASE + start, 128) == source, True)
                copies += 1
    finally:
        cpu.mem_write(state, bytes(4))
        cpu.mem_write(buffer - 4, saved)
    return copies


def verify(root, members, korean):
    reads, hits = FontCache(root, members, korean).verify()
    machine = Machine(root, duel=False, hooks=[])
    addresses = machine.addr
    cpu = machine.cpu
    cpu.mem_map(0x01FF8000, 0x8000)
    cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())

    def word(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    state = addresses["gTextState"]
    word(state + 0x24, 0)
    pointers = widths = copies = 0
    for name in fw_font.FONTS:
        raw = members[name]
        font = fw_font.layout(name, raw)
        cpu.mem_write(BASE, raw)
        word(state + 8, int(font.latin))
        table = addresses["gFontSheets"] + (0 if font.latin else 4)
        word(table + (font.size // 2 - 4) * 8, BASE)
        if font.latin:
            word(state + 0x20, font.size)
            cpu.mem_write(addresses["sFontLatinAdvances"], raw[:font.prefix])
            advances = fw_font.unpack(raw[:font.prefix])
        codes = range(256) if font.latin else list(fw_font.WIDE_CODES)[:font.count]
        check(name, len(codes), font.count)
        copies += check_glyph_copy(machine, raw, font, codes)
        for slot, code in enumerate(codes):
            label = f"{name} {code:#x}"
            check(label, fw_font.locate(font, code)[0], slot)
            pointer = machine.call("Font_GetFWGlyph", code, font.size, limit=500)
            check(label, pointer, BASE + font.offset(slot))
            pointers += 1
            if font.latin:
                check(label, machine.call("Font_GetFWLatinAdvance", code, font.size, limit=500), advances[slot])
                widths += 1
    expansions = check_expansion(machine)
    accesses = check_glyph_accesses(machine)
    draws, padded = check_glyph_draws(machine)
    print(f"{root} OK: {pointers} FW glyph pointers, {widths} Latin advances, {draws} ITCM glyph draws, "
          f"{copies} FW copies, {reads} glyph reads, {hits} cache hits, {expansions} Korean expansions, "
          f"{padded} padded draws, {accesses} row access checks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="link directory, e.g. build/eur")
    parser.add_argument("--rom", type=Path, help="read font.pac and LCFont.pac from this ROM")
    args = parser.parse_args()
    rom = args.rom or args.root / "yugioh2011_eur.nds"
    files = pac.nitrofs_files(rom.read_bytes())
    verify(args.root, dict(pac.parse_pac(files[fw_font.ARCHIVE])), dict(pac.parse_pac(files[lcfont.ARCHIVE])))


if __name__ == "__main__":
    main()
