"""Check BYYP's linked formatter and its bounded output helpers under Unicorn."""

import argparse
import struct
from pathlib import Path

from check_display_cells import BUFFER, DEST, SCRATCH, SOURCE, Machine, expect
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_LR

# Byte offsets of Thumb calls within OS_VSNPrintf.
CALLS = {
    "Format_WriteByte": {0x038, 0x048, 0x224, 0x258, 0x624, 0x646},
    "Format_Pad": {0x230, 0x24E, 0x2AE, 0x2CE, 0x60A, 0x636, 0x65A},
    "Format_WriteString": {0x2A4, 0x2D8, 0x33E},
}

GUARD = b"\xA5" * 64
COUNTS = SCRATCH + 0x100


def check_helpers(m):
    """Check the cursor, remaining space, reads and writes before any terminator."""
    cpu = m.cpu
    payload = b"A\0\x81\x80B"
    cpu.mem_write(SOURCE, payload)
    reads = []

    def record_read(cpu, access, address, size, value, data):
        reads.append((address - SOURCE, size))

    hook = cpu.hook_add(UC_HOOK_MEM_READ, record_read, begin=SOURCE, end=SOURCE + len(GUARD) - 1)
    cases = 0
    for capacity in (0, 1, 3, 5, 6, 0xFFFFFFFF):
        for name, value, counts in (
            ("Format_WriteByte", 0xFFFFFF81, (1,)),
            ("Format_Pad", 0x30, (-1, 0, 1, 5)),
            ("Format_WriteString", SOURCE, (-1, 0, 1, 5)),
        ):
            for count in counts:
                cpu.mem_write(DEST - 1, GUARD)
                cpu.mem_write(BUFFER, struct.pack("<II", capacity, DEST))
                reads.clear()
                m.call(name, BUFFER, value, count & 0xFFFFFFFF)
                length = max(0, count)
                used = min(length, capacity)
                expected = payload if value == SOURCE else bytes([value & 255]) * length
                label = f"{name}({capacity}, {count})"
                expect(label + " state", struct.unpack("<II", cpu.mem_read(BUFFER, 8)),
                       (capacity - used, DEST + length))
                expect(label + " bytes", cpu.mem_read(DEST - 1, len(GUARD)),
                       GUARD[:1] + expected[:used] + GUARD[1 + used:])
                expect(label + " reads", reads, [(i, 1) for i in range(used)] if value == SOURCE else [])
                cases += 1
    cpu.hook_del(hook)
    return cases


def formats():
    """Expected bytes come from the game rules, including its nonstandard flags."""
    yield b"", (), b""
    yield b"%%:%c", (0x81,), b"%:\x81"
    yield b"%05c|%-3c", (65, 66), b"0000A|B  "
    yield b"%.0c|%c", (65,), b"%.0c|A"
    yield b"%4s|%-05s|%04.2s", (SCRATCH,) * 3, b" ABC|ABC  |00AB"
    yield b"%*.*s", (0xFFFFFFFA, 2, SCRATCH), b"AB    "
    yield b"%.*s", (0xFFFFFFFF, SCRATCH), b"ABC"
    yield b"%.0d|%.0s", (0, SCRATCH), b"|"
    yield b"%+d|% +d|%#x|%x", (12, 31), b"%+d|+12|%#x|1f"
    yield b"%07d|%-04i|%lo", (0xFFFFFFF3, 28, 63), b"-000013|28  |77"
    yield b"%hu/%hhd/%hho", (0xFFFFFFFF, 0xFE, 255), b"65535/-2/377"
    yield b"%hd/%hhu/%hx", (0x8001, 0x1FF, 0xABCDE), b"-32767/255/bcde"
    yield b"%08X|%05.3d", (0xABC, 2), b"00000ABC|  002"
    yield b"%p|%p", (0, 5), b"00000000|0x00000005"
    yield b"%lld:%u", (0, 0x80000000, 50), b"-9223372036854775808:50"
    yield b"%llu", (0xFFFFFFFF, 0xFFFFFFFF), b"18446744073709551615"
    yield b"%llx/%llo", (0, 1, 0, 1), b"100000000/40000000000"
    yield b"%q%02d%", (3,), b"%q03%"
    yield b"\x81", (), b"\x81"


def check_parser(m):
    cpu = m.cpu
    writes = []
    calls = {name: set() for name in CALLS}

    def record_call(cpu, pc, size, name):
        # A Thumb BL returns to the instruction four bytes after the call.
        site = (cpu.reg_read(UC_ARM_REG_LR) & ~1) - 4
        calls[name].add(site - m.addr["OS_VSNPrintf"])

    for name in CALLS:
        pc = m.addr[name]
        cpu.hook_add(UC_HOOK_CODE, record_call, name, begin=pc, end=pc)

    # Direct helper calls above may already have translated all three entries.
    cpu.ctl_flush_tb()

    def record_write(cpu, access, address, size, value, data):
        writes.append((address - DEST, size, value))

    hook = cpu.hook_add(UC_HOOK_MEM_WRITE, record_write, begin=DEST - 1, end=DEST + len(GUARD) - 2)
    cpu.mem_write(SCRATCH, b"ABC\0")
    checks = 0

    def run(fmt, args, expected, size, *, wrapper=False):
        nonlocal checks
        cpu.mem_write(DEST - 1, GUARD)
        cpu.mem_write(SOURCE, fmt + b"\0")
        cpu.mem_write(BUFFER, struct.pack(f"<{len(args)}I", *args) + GUARD)
        writes.clear()
        if wrapper:
            result = m.call("OS_SNPrintf", DEST, size, SOURCE, *args, thumb=False)
        else:
            result = m.call("OS_VSNPrintf", DEST, size, SOURCE, BUFFER)
        label = f"{fmt!r} size {size} wrapper {wrapper}"
        expect(label + " length", result, len(expected))
        data = expected[:size]
        stores = [(i, 1, b) for i, b in enumerate(data)]
        if size:
            # With no remaining space the game replaces the last byte it wrote.
            stores.append((min(len(expected), size - 1), 1, 0))
            data = expected[:size - 1] + b"\0"
        expect(label + " stores", writes, stores)
        expect(label + " guards", cpu.mem_read(DEST - 1, len(GUARD)), GUARD[:1] + data + GUARD[1 + len(data):])
        checks += 1

    for fmt, args, expected in formats():
        for size in range(len(expected) + 3):
            run(fmt, args, expected, size)
            run(fmt, args, expected, size, wrapper=True)

    # %hhn skips the store and does not advance the argument list.
    for size in (0, 1, 3, 8):
        cpu.mem_write(COUNTS, GUARD)
        run(b"ab%hhn%hncd%nEF%lln", (COUNTS, COUNTS + 4, COUNTS + 8), b"abcdEF", size)
        expect("logical counts", cpu.mem_read(COUNTS, 20), struct.pack("<H", 2) + GUARD[:2]
               + struct.pack("<IQ", 4, 6) + GUARD[:4])

    for language in range(7):
        m.call("Font_SetLanguage", language)
        single = language not in (0, 6)
        expect("single byte", cpu.mem_read(m.addr["gTextState"] + 8, 4), struct.pack("<I", single))
        # A synthetic percent after a lead byte distinguishes copying from parsing.
        for first in range(1, 256):
            if first == ord("%"):
                continue
            lead = 0x81 <= first <= 0x9F or 0xE0 <= first <= 0xFC
            prefix = bytes([first])
            expected = prefix + (b"%s" if lead and not single else b"ABC")
            for size in (2, 5):
                run(prefix + b"%s", (SCRATCH,), expected, size)
    cpu.hook_del(hook)
    expect("formatter calls", calls, CALLS)
    return checks


def check_paths(m):
    """Use the linked Latin path and the four font names used by Font_GetFWLatinGlyph."""
    for slot, height in enumerate((8, 10, 12, 14)):
        name, = struct.unpack("<I", m.cpu.mem_read(m.addr["gFontNames"] + slot * 8, 4))
        expected = f"font/fw_r{height:02}{height:02}l.bin".encode()
        for wrapper, arg in (("OS_SPrintf", name), ("OS_VSPrintf", BUFFER)):
            m.cpu.mem_write(BUFFER, struct.pack("<I", name))
            m.cpu.mem_write(DEST, GUARD)
            result = m.call(wrapper, DEST, m.addr["sFontLatinPath"], arg, thumb=False)
            expect(wrapper + " length", result, len(expected))
            expect(wrapper + " path", m.cpu.mem_read(DEST, len(GUARD)),
                   expected + b"\0" + GUARD[len(expected) + 1:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    for root in parser.parse_args().roots:
        m = Machine(root, duel=False, hooks=[])
        expect("initial single-byte flag", m.cpu.mem_read(m.addr["gTextState"] + 8, 4), bytes(4))
        helpers = check_helpers(m)
        checks = check_parser(m)
        check_paths(m)
        print(f"{root} OK: {helpers} helper cases, {checks} format calls, "
              f"{sum(map(len, CALLS.values()))} call sites, 7 languages, 8 font paths")


if __name__ == "__main__":
    main()
