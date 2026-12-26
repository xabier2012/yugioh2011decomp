"""Check BYYP's linked formatter and its bounded output helpers under Unicorn."""

import argparse
import struct
from pathlib import Path

from check_display_cells import (
    ARGS,
    BUFFER,
    DEST,
    SCRATCH,
    SOURCE,
    STACK,
    Machine,
    expect,
)
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_R7,
    UC_ARM_REG_R12,
    UC_ARM_REG_SP,
)

# Byte offsets of Thumb calls within OS_VSNPrintf.
CALLS = {
    "Format_WriteByte": {0x038, 0x048, 0x224, 0x258, 0x624, 0x646},
    "Format_Pad": {0x230, 0x24E, 0x2AE, 0x2CE, 0x60A, 0x636, 0x65A},
    "Format_WriteString": {0x2A4, 0x2D8, 0x33E},
}

GUARD = b"\xA5" * 64
COUNTS = SCRATCH + 0x100

WORD_MASK = (1 << 32) - 1
LONG_MASK = (1 << 64) - 1

# Include decimal conversion, seconds per day and both sides of the 32-bit cutoffs.
OPERANDS = (
    0, 1, 2, 10, 86400, 0x7FFFFFFF, 0x80000000, WORD_MASK, 1 << 32, (1 << 32) + 1,
    0x0123456789ABCDEF, (1 << 63) - 1, 1 << 63, -(1 << 31) - 1, -(1 << 31),
    -(1 << 31) + 1, -10, -1,
)


def words(value):
    return value & WORD_MASK, (value >> 32) & WORD_MASK


def as_signed64(value):
    return value - (1 << 64) if value >= (1 << 63) else value


def signed_divmod(a, b):
    """Truncate toward zero, then account for the narrow division path in BYYP."""
    if not b:
        # Both entry points return with the dividend still in r0 and r1.
        return a, a
    quotient = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        quotient = -quotient
    remainder = a - quotient * b
    if a == -(1 << 31) and b == -1:
        # _s32_div_f returns 0x80000000 and the caller sign-extends it.
        quotient = a
    return quotient, remainder


def check_runtime(m):
    """Execute the five ARM entries, including the two alternate entry points."""
    narrow_calls = []

    def record(cpu, pc, size, name):
        narrow_calls.append((name, cpu.reg_read(ARGS[0]), cpu.reg_read(ARGS[1])))

    hooks = []
    # The unsigned path skips the helper's two-instruction zero check.
    for name, offset in (("_s32_div_f", 0), ("_u32_div_f", 8)):
        pc = m.addr[name] + offset
        hooks.append(m.cpu.hook_add(UC_HOOK_CODE, record, name, begin=pc, end=pc))
    m.cpu.ctl_flush_tb()
    cases = 0
    for left in OPERANDS:
        for right in OPERANDS:
            a, b = left & LONG_MASK, right & LONG_MASK
            quotient, remainder = divmod(a, b) if b else (a, a)
            x, y = as_signed64(a), as_signed64(b)
            signed_q, signed_r = signed_divmod(x, y)
            narrow_signed = -(1 << 31) <= x < (1 << 31) and -(1 << 31) <= y < (1 << 31)
            narrow_unsigned = max(a, b) <= WORD_MASK
            for name, result in (
                ("_ll_udiv", quotient),
                ("_ull_mod", remainder),
                ("_ll_sdiv", signed_q),
                ("_ll_mod", signed_r),
                ("_ull_mul", a * b),
            ):
                narrow_calls.clear()
                lo = m.call(name, *words(a), *words(b), thumb=False)
                hi = m.cpu.reg_read(ARGS[1])
                label = f"{name}({a:#x}, {b:#x})"
                expect(label, (lo, hi), words(result))
                expected = []
                if b and narrow_signed and name in ("_ll_sdiv", "_ll_mod"):
                    expected.append(("_s32_div_f", a & WORD_MASK, b & WORD_MASK))
                if b and narrow_unsigned and name in ("_ll_udiv", "_ull_mod"):
                    expected.append(("_u32_div_f", a, b))
                expect(label + " 32-bit calls", narrow_calls, expected)
                cases += 1
    for hook in hooks:
        m.cpu.hook_del(hook)
    return cases


def check_decimal(m):
    """Trace the formatter's choice of arithmetic and each quotient passed to multiply."""
    cpu = m.cpu
    calls = []

    def record(cpu, pc, size, name):
        site = (cpu.reg_read(UC_ARM_REG_LR) & ~1) - 4
        args = ARGS[:2] if name == "_u32_div_f" else ARGS
        calls.append((site - m.addr["OS_VSNPrintf"], name, *(cpu.reg_read(r) for r in args)))

    hooks = []
    for name in ("_u32_div_f", "_ll_udiv", "_ull_mul"):
        pc = m.addr[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, record, name, begin=pc, end=pc))
    cpu.ctl_flush_tb()
    values = (0, 1, WORD_MASK, 1 << 32, (1 << 32) + 1, 1 << 63, LONG_MASK)
    for value in values:
        calls.clear()
        cpu.mem_write(SOURCE, b"%llu\0")
        cpu.mem_write(BUFFER, struct.pack("<Q", value))
        cpu.mem_write(DEST, GUARD)
        length = m.call("OS_VSNPrintf", DEST, len(GUARD), SOURCE, BUFFER)
        text = str(value).encode()
        expect(f"{value} length", length, len(text))
        expect(f"{value} output", cpu.mem_read(DEST, length + 1), text + b"\0")
        expected = []
        number = value
        while number:
            quotient = number // 10
            # A wide input stays on the wide path through its last digit.
            if value > WORD_MASK:
                expected.append((0x548, "_ll_udiv", *words(number), 10, 0))
                expected.append((0x554, "_ull_mul", *words(quotient), 10, 0))
            else:
                expected.append((0x51C, "_u32_div_f", number, 10))
            number = quotient
        expect(f"{value} decimal calls", calls, expected)
    for hook in hooks:
        cpu.hook_del(hook)
    return len(values)


def check_arguments(m):
    """Trace each argument slot through the Thumb parser and all three ARM wrappers."""
    cpu = m.cpu
    entries = []
    reads = []
    stores = []

    def record_entry(cpu, pc, size, data):
        entries.append(tuple(cpu.reg_read(reg) for reg in ARGS))

    def record_read(cpu, access, address, size, value, data):
        if entries and base <= address < base + len(GUARD):
            reads.append((address - base, size))

    def record_count(cpu, access, address, size, value, data):
        stores.append((address - COUNTS, size, value))

    # The widths below describe individual loads. Both halves of a long long
    # occupy consecutive words, even at an odd word index.
    cases = (
        (b"%hhd:%hd:%hhu:%hu:%u", (0xAAAAAA80, 0xFACE8001, 0xA5A50080, 0xFACE8001, 17),
         (1, 2, 1, 2, 4), b"-128:-32767:128:32769:17"),
        (b"%i:%lld:%llu:%d", (0xFFFFFFFB, 0, 0x80000000, WORD_MASK, 1, 7),
         (4, 4, 4, 4, 4, 4), b"-5:-9223372036854775808:8589934591:7"),
        (b"%*.*s%c%x%ld", (0xFFFFFFFA, 2, SCRATCH, 65, 123, 245),
         (4, 4, 4, 4, 4, 4), b"AB    A7b245"),
        # Both stars consume words, even when the conversion stays literal.
        (b"%.*c/%*q:%x", (1, 2, 1234), (4, 4, 4), b"%.*c/%*q:4d2"),
        # %hhn consumes no pointer. %ln writes the same width as %n.
        (b"a%hhnX%hnYZ%n.%lln:AB%lnZ%u", (COUNTS, COUNTS + 4, COUNTS + 8, COUNTS + 16, 321),
         (4, 4, 4, 4, 4), b"aXYZ.:ABZ321"),
    )
    count_stores = [(0, 2, 2), (4, 4, 4), (8, 4, 5), (12, 4, 0), (16, 4, 8)]
    cpu.mem_write(SCRATCH, b"ABC\0")
    checks = 0
    pc = m.addr["OS_VSNPrintf"]
    hooks = [
        cpu.hook_add(UC_HOOK_CODE, record_entry, begin=pc, end=pc),
        cpu.hook_add(UC_HOOK_MEM_WRITE, record_count, begin=COUNTS - 1, end=COUNTS + len(GUARD) - 1),
    ]
    for start in (BUFFER, STACK - 8):
        hooks.append(cpu.hook_add(UC_HOOK_MEM_READ, record_read, begin=start, end=start + len(GUARD) + 7))
    cpu.ctl_flush_tb()
    for fmt, args, widths, expected in cases:
        cpu.mem_write(SOURCE, fmt + b"\0")
        cpu.mem_write(BUFFER, struct.pack(f"<{len(args)}I", *args) + GUARD)
        # SPrintf spills r2 and r3 before the stack arguments. SNPrintf spills r3.
        for name, base, tail in (
            ("OS_VSNPrintf", BUFFER, (BUFFER,)),
            ("OS_VSPrintf", BUFFER, (BUFFER,)),
            ("OS_SNPrintf", STACK - 4, args),
            ("OS_SPrintf", STACK - 8, args),
        ):
            bounded = name in ("OS_VSNPrintf", "OS_SNPrintf")
            for capacity in ((0, 3, len(GUARD) - 1) if bounded else (0x7FFFFFFF,)):
                cpu.mem_write(DEST - 1, GUARD)
                cpu.mem_write(COUNTS, GUARD)
                entries.clear()
                reads.clear()
                stores.clear()
                params = (DEST, capacity, SOURCE) if bounded else (DEST, SOURCE)
                result = m.call(name, *params, *tail, thumb=name == "OS_VSNPrintf")
                label = f"{name} {fmt!r} capacity {capacity}"
                expect(label + " parser entry", entries, [(DEST, capacity, SOURCE, base)])
                expect(label + " argument reads", reads, [(4 * i, width) for i, width in enumerate(widths)])
                expect(label + " length", result, len(expected))
                out = expected[:capacity - 1] + b"\0" if capacity else b""
                expect(label + " output", cpu.mem_read(DEST - 1, len(GUARD)), GUARD[:1] + out + GUARD[1 + len(out):])
                expect(label + " count stores", stores, count_stores if b"%hn" in fmt else [])
                checks += 1
    for hook in hooks:
        cpu.hook_del(hook)
    return checks


def check_dispatch(m):
    """Trace the two shared flag updates and all ten slots of the conversion switch."""
    cpu = m.cpu
    start = m.addr["OS_VSNPrintf"]
    # Offsets from the parser entry. 'q', 'r', 't', 'v' and 'w' take the literal path.
    targets = (0x1E0, 0x1F4, 0x336, 0x336, 0x25E, 0x336, 0x1E8, 0x336, 0x336, 0x344)
    events = []

    def step(cpu, pc, size, data):
        offset = pc - start
        if offset in (0x180, 0x34A):
            # r1 holds the selected length mask or the unsigned bit.
            events.append((offset, cpu.reg_read(ARGS[1])))
        elif offset in (0x186, 0x350):
            precision, width, flags = struct.unpack("<iiI", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP) + 0x18, 12))
            events.append((offset, cpu.reg_read(UC_ARM_REG_R7) - SOURCE, precision, width, flags,
                           cpu.reg_read(UC_ARM_REG_R12)))
        else:
            events.append(offset)

    def read(cpu, access, address, size, value, data):
        events.append(("read", address - start, size))

    hooks = [cpu.hook_add(UC_HOOK_CODE, step, begin=start + offset, end=start + offset)
             for offset in {*targets, 0x180, 0x186, 0x34A, 0x350}]
    hooks.append(cpu.hook_add(UC_HOOK_MEM_READ, read, begin=start + 0x1CC, end=start + 0x1DF))
    cpu.ctl_flush_tb()
    cpu.mem_write(SCRATCH, b"ABC\0")
    checks = 0

    def run(fmt, args, expected, trace):
        nonlocal checks
        events.clear()
        cpu.mem_write(SOURCE, fmt + b"\0")
        cpu.mem_write(BUFFER, struct.pack(f"<{len(args)}I", *args) + GUARD)
        cpu.mem_write(DEST - 1, GUARD)
        size = m.call("OS_VSNPrintf", DEST, len(GUARD) - 1, SOURCE, BUFFER)
        expect(f"{fmt!r} dispatch", events, trace)
        expect(f"{fmt!r} length", size, len(expected))
        expect(f"{fmt!r} output", cpu.mem_read(DEST - 1, len(GUARD)),
               GUARD[:1] + expected + b"\0" + GUARD[size + 2:])
        checks += 1

    def unsigned(cursor, precision, width, flags, base):
        return [(0x34A, 0x1000), (0x350, cursor, precision, width, flags | 0x1000, base)]

    plain = [(0x186, 1, -1, 0, 0, 10)]
    cpu.mem_write(COUNTS, GUARD)
    run(b"%n", (COUNTS,), b"", plain)
    expect("lower neighbor count", cpu.mem_read(COUNTS, len(GUARD)), bytes(4) + GUARD[4:])
    expected = {b"%o": b"52", b"%p": b"0x0000002a", b"%s": b"ABC", b"%u": b"42", b"%x": b"2a"}
    for index, target in enumerate(targets):
        fmt = bytes((ord("%"), ord("o") + index))
        trace = [*plain, ("read", 0x1CC + 2 * index, 2), target]
        if fmt == b"%p":
            trace += [0x344, *unsigned(1, 8, 0, 4, 16)]
        elif fmt in (b"%o", b"%u", b"%x"):
            trace += unsigned(1, -1, 0, 0, {b"%o": 8, b"%u": 10, b"%x": 16}[fmt])
        run(fmt, (SCRATCH if fmt == b"%s" else 42,), expected.get(fmt, fmt), trace)
    run(b"%y", (42,), b"%y", [*plain, 0x336])

    # The modifiers combine with the existing space, plus and zero flags.
    # A third h or l starts an unsupported conversion and leaves the text intact.
    args = (7, 3, 0xABCD01A5, 1)
    for modifier, mask, result in (
        (b"", 0, b"abcd01a5"), (b"h", 0x40, b"    1a5"), (b"hh", 0x100, b"    0a5"),
        (b"l", 0x20, b"abcd01a5"), (b"ll", 0x80, b"1abcd01a5"),
    ):
        prefix = b"% +0*.*" + modifier
        cursor, flags = len(prefix), 0x13 | mask
        trace = [(0x180, mask)] if mask else []
        trace.append((0x186, cursor, 3, 7, flags, 10))
        run(prefix + b"x", args, result,
            [*trace, ("read", 0x1DE, 2), 0x344, *unsigned(cursor, 3, 7, flags, 16)])
        if len(modifier) == 2:
            for tail in (b"", modifier[:1] + b"x"):
                run(prefix + tail, args, prefix + tail, [*trace, 0x336])
    run(b"%X", (42,), b"2A", [*plain, 0x344, *unsigned(1, -1, 0, 0, 16)])
    run(b"%d", (42,), b"42", [*plain, (0x350, 1, -1, 0, 0, 10)])
    for hook in hooks:
        cpu.hook_del(hook)
    return checks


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
        arithmetic = check_runtime(m)
        decimals = check_decimal(m)
        arguments = check_arguments(m)
        dispatches = check_dispatch(m)
        helpers = check_helpers(m)
        checks = check_parser(m)
        check_paths(m)
        print(f"{root} OK: {helpers} helper cases, {checks} format calls, "
              f"{sum(map(len, CALLS.values()))} output sites, 7 languages, 8 font paths, "
              f"{arithmetic} arithmetic cases, {decimals} decimal traces, {arguments} argument traces, "
              f"{dispatches} dispatch traces")


if __name__ == "__main__":
    main()
