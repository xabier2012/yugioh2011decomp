"""Replay both overlay 6 download writers with supplied input and reload their records."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

import fw_font
import pac
from check_card_info_stats import TextRun
from check_display_cells import ARGS, expect
from check_download_results import (
    COUNTS,
    DATA,
    SIZE,
    TAG,
    cartridge,
    fixed_clock,
    record,
    reload_records,
    seed,
)
from check_peer_import import imported, load_overlay
from check_rpg_paths import STACK
from check_shift import overlays
from check_story_save import ARGUMENT
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R4, UC_ARM_REG_R8, UC_ARM_REG_SP

ROWS = ARGUMENT + 0x6000
CURSOR = ARGUMENT + 0x7000
ROW_SIZE = 0x34
QUEUE = ARGUMENT + 0x4568
LENGTH = ARGUMENT + 0x4668
PENDING = ARGUMENT + 0x57E4
OLD = (8, 9, 10)
OTHER = (98, 99, 254)
BACKGROUND = 0x06200000
COMMANDS = ARGUMENT + 0x448C
GUARDS = b"\xA5" * 0x20000


def setup_display(root, save, font):
    cpu = save.cpu
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_map(BACKGROUND, len(GUARDS))
    cpu.mem_map(0x01FF8000, 0x8000)
    cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
    # Sub BG2, 32 by 64 cells. Supply two distinct palette offsets.
    save.store(0x0400100C, 0x8206)
    save.store(COMMANDS + 0xD0, 3 * 32)
    save.store(COMMANDS + 0xD4, 4 * 32)
    # Preload the Latin 12 px sheet and its advance cache.
    cpu.mem_write(0x02350000, font)
    save.store(save.addr["gFontSheets"] + 0x10, 0x02350000)
    cpu.mem_write(save.addr["sFontLatinAdvances"], font[:128])
    save.store(save.addr["gTextState"] + 0x20, 12)


def consume(save):
    # Skip unrelated frame setup and stop after the queue length is reset.
    start = save.addr["func_ov006_02171658"]
    save.cpu.reg_write(UC_ARM_REG_R4, COMMANDS)
    save.cpu.reg_write(UC_ARM_REG_R8, 0)
    save.cpu.reg_write(UC_ARM_REG_SP, STACK)
    save.replay.run(start + 0x2C, start + 0xD4, limit=4000000)
    expect("queue consumed", save.word(LENGTH), 0)


def expected_row(image, index, font, name=None, palette=3):
    y = 31 * index + 45
    tile = 61 + 78 * (index % 5)
    base = 0x4000 + tile * 32
    image[base:base + 78 * 32] = bytes(78 * 32)
    # Only the starting line wraps. Row 31 also writes line 64 past the map.
    line = ((y + 7) // 8) % 64
    for k in range(78):
        offset = 0x1000 + (line + k // 26) * 64 + (2 + k % 26) * 2
        value = (palette << 12) | (tile + k) if name else 0
        struct.pack_into("<H", image, offset, value)
    if name:
        # With no advance override, spaces use half the font size instead of the sheet width.
        widths = fw_font.unpack(font[:128])
        x = 21
        for word in name.split():
            run = TextRun(word, base, x, y % 8 or 8, 12, 26, 3, (0, 0), 1)
            run.draw(image, {"font/fw_r1212l.bin": font})
            x += sum(widths[c] for c in word) + 6


def compare_display(save, expected, label):
    actual = save.cpu.mem_read(BACKGROUND, len(expected))
    if actual != expected:
        offset = next(i for i, pair in enumerate(zip(actual, expected)) if pair[0] != pair[1])
        expect(f"{label} at {BACKGROUND + offset:#x}", actual[offset], expected[offset])


def check_display(root, table, font, alias):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        setup_display(root, save, font)
        for index in range(32):
            setup_list(save, index, max(0, index - 4))
            row = ROWS + index * ROW_SIZE
            save.store(row + 8, 9)
            save.store(row + 0x12, index % 2)
            save.cpu.mem_write(row + 0x1A, b"\x01Example\0")
            save.cpu.mem_write(BACKGROUND, GUARDS)
            save.call("DownloadList_QueueClear", COMMANDS, index, thumb=False)
            consume(save)
            expected = bytearray(GUARDS)
            expected_row(expected, index, font)
            compare_display(save, expected, f"clear {index}")
            save.call("DownloadList_SetStatus", ARGUMENT, 1, thumb=False)
            consume(save)
            expected_row(expected, index, font, b"Rival 10" if alias else b"Example", 3 + index % 2)
            compare_display(save, expected, f"draw {index}")

        # The alias is specific to successful mode 2 updates of single-byte custom names.
        for mode, status, language, appearance in ((1, 1, 1, 0), (2, 5, 1, 0), (2, 1, 0, 0),
                                                   (2, 1, 6, 0), (2, 1, 1, 0x80000000)):
            setup_list(save, 0, 1)
            save.store(ARGUMENT + 0x4698, mode)
            save.store(ROWS + 12, appearance)
            save.cpu.mem_write(ROWS + 0x1A, bytes([language]) + b"Original\0")
            save.call("DownloadList_SetStatus", ARGUMENT, status, thumb=False)
            expect("original name", save.cpu.mem_read(ROWS + 0x1B, 9), b"Original\0")
            consume(save)
            compare_display(save, expected, "offscreen row")


def setup_list(save, pending, first):
    save.store(ARGUMENT + 0x4400, ROWS)
    save.store(ARGUMENT + 0x4404, CURSOR)
    save.store(ARGUMENT + 0x4698, 2)
    save.cpu.mem_write(PENDING, bytes([pending & 255]))
    save.store(CURSOR + 4, 2)
    save.store(CURSOR + 8, first)


def refresh(index):
    return struct.pack("<8I", index, 0, 0, 0, 2, index, 0, ROWS)


def check_status(root, table):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        for index, used, added in ((-1, 0, 0), (1, 0, 0), (2, 0, 2), (6, 0, 2), (7, 0, 0), (3, 15, 1), (3, 16, 0)):
            setup_list(save, index, 2)
            rows = bytearray([0xA5] * (9 * ROW_SIZE))
            save.cpu.mem_write(ROWS - ROW_SIZE, bytes(rows))
            queue = bytearray(16 * 16)
            queue[:16 * used] = b"\xAA" * (16 * used)
            save.cpu.mem_write(QUEUE, bytes(queue))
            save.store(LENGTH, used)
            save.call("DownloadList_SetStatus", ARGUMENT, 5, thumb=False)
            if index >= 0:
                struct.pack_into("<h", rows, ROW_SIZE * (index + 1) + 0x10, 5)
            if added:
                queue[16 * used:16 * (used + added)] = refresh(index)[:16 * added]
            expect("row status", save.cpu.mem_read(ROWS - ROW_SIZE, len(rows)), rows)
            expect("refresh count", save.word(LENGTH), used + added)
            expect("refresh commands", save.cpu.mem_read(QUEUE, len(queue)), queue)


def observe_writer(save, hooks):
    calls = []

    def observe(cpu, pc, size, user):
        source, tag, mode, preserve = (cpu.reg_read(reg) for reg in ARGS)
        calls.append((tag, mode, preserve, bytes(cpu.mem_read(source, TAG - DATA))))

    pc = save.addr["Save_WriteDownload"]
    hook = save.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)
    hooks.callback(save.cpu.hook_del, hook)
    return calls


def download_body():
    body = bytearray(0x154)
    struct.pack_into("<4IB21s", body, 0, 3 << 11, 789, 555, 901, 1, b"Example")
    body[0x3C:0x47] = bytes(range(1, 12))
    body[0x48:0x70] = bytes(range(40))
    body[0x76] = 0xBC
    struct.pack_into("<B21sHB3xIII40H", body, 0x78, 1, b"Deck", 4096, 0, 40, 0, 0, *range(4096, 4136))
    return body


def table_payload(body, code):
    payload = bytearray(TAG - DATA)
    payload[:0x27] = body[:0x27]
    struct.pack_into("<I", payload, 8, 0xFD + code)
    payload[0x28:0x33] = body[0x3C:0x47]
    payload[0x33] = code
    payload[0x34:0x5C] = body[0x48:0x70]
    payload[0x5C] = 1
    payload[0x62] = body[0x76]
    payload[0x64:] = body[0x78:]
    return payload


def check_table(root, table, code, reset, font, alias, valid=True):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        cpu = save.cpu
        records = [record(0, code, 123, OLD), record(1, 0, 456, OTHER)]
        seed(save, records)
        before = save.backup.copy()
        cpu.mem_write(ARGUMENT, bytes(0x6000))
        setup_list(save, 3, 1)
        rows = bytearray(5 * ROW_SIZE)
        selected = 2 * ROW_SIZE
        struct.pack_into("<3h", rows, selected + 16, 1, 7, 7)
        rows[selected + 26:selected + 32] = b"\x01Other"
        row = 3 * ROW_SIZE
        struct.pack_into("<I", rows, row + 8, code - 1)
        struct.pack_into("<H", rows, row + 0x12, 0x1234)
        cpu.mem_write(ROWS, bytes(rows))
        body = download_body()
        cpu.mem_write(ARGUMENT + 0x46AC, (b"BYYJDLDTDIMG" if valid else b"BYYJDLDTDIMZ") + bytes(body))
        calls = observe_writer(save, hooks)
        save.call("func_ov006_0216ffd8", ARGUMENT, thumb=False)
        save.check_io("table download")
        if valid:
            payload = table_payload(body, code)
            expect("table writer", calls, [(0x34, 3, 1, payload)])
            source = bytearray(SIZE)
            source[DATA:TAG] = payload
            records[0] = imported(0, source, (0, 0, 0) if code == reset else OLD, 0x34)
            rows[row + 12:row + 16] = body[0x48:0x4C]
            struct.pack_into("<3H", rows, row + 16, 1, 0x1234, 0x1234)
            rows[row + 0x1A:row + 0x30] = body[16:38]
            name = b"Rival 10" if alias and code == 10 else b"Example"
            rows[row + 0x1B:row + 0x30] = name.ljust(21, b"\0")
            expect("refresh pending then selected", cpu.mem_read(QUEUE, 64), refresh(3) + refresh(2))
            expect("cleared indices", cpu.mem_read(PENDING, 2), b"\xFF\xFF")
        else:
            expect("bad signature", calls, [])
            expect("unchanged save", save.backup == before, True)
            expect("pending", cpu.mem_read(PENDING, 1), b"\x03")
        expect("download rows", cpu.mem_read(ROWS, len(rows)), rows)
        expect("queue size", save.word(LENGTH), 4 if valid else 0)
        if valid:
            setup_display(root, save, font)
            save.cpu.mem_write(BACKGROUND, GUARDS)
            consume(save)
            expected = bytearray(GUARDS)
            expected_row(expected, 3, font, name)
            expected_row(expected, 2, font, b"Other")
            compare_display(save, expected, "two refreshed names")
        reload_records(root, save.backup, records, 4 if valid else 3)


def check_uncoded(root, table):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        cpu = save.cpu
        records = [record(0, 10, 123, OLD), record(1, 0, 456, OTHER)]
        seed(save, records)
        calls = observe_writer(save, hooks)
        rtc = save.addr["RTC_GetDateTime"]
        hook = cpu.hook_add(UC_HOOK_CODE, fixed_clock, begin=rtc, end=rtc)
        hooks.callback(cpu.hook_del, hook)
        # Supply state 4 and an empty packed deck. Stop immediately after the writer.
        cpu.mem_write(ARGUMENT, bytes(0x13400))
        save.store(ARGUMENT + 0x133DC, 4)
        identity = struct.pack("<3I", 3 << 11, 456, 111)
        cpu.mem_write(ARGUMENT + 0xA5C, identity)
        cpu.reg_write(UC_ARM_REG_R0, ARGUMENT)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        start = save.addr["func_ov006_021749d4"]
        save.replay.run(start, start + 0x368, limit=4000000)
        save.check_io("uncoded download")
        expect("write succeeded", cpu.reg_read(UC_ARM_REG_R0), 1)
        payload = bytearray(TAG - DATA)
        payload[:12] = identity
        payload[0x59:0x5D] = bytes((5, 5, 5, 1))
        expect("uncoded writer", calls, [(0, 1, 1, payload)])
        updated = bytearray(records[1])
        updated[DATA:TAG] = payload
        updated[COUNTS:COUNTS + 3] = bytes(OTHER)
        expiry = 2 | (29 << 4) | (12 << 9) | (34 << 14) | (56 << 20)
        struct.pack_into("<II", updated, 4, expiry, 24)
        reload_records(root, save.backup, [records[0], bytes(updated)], 4)


def check_preservation(root, reset, preserve, replace):
    """Distinguish clearing from simply copying the incoming counters."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        records = [record(0, 10, 123, OLD)] if replace else []
        seed(save, records)
        source = record(0, 10, 789, OTHER)
        save.cpu.mem_write(ARGUMENT, source[DATA:TAG])
        expect("direct write", save.call("Save_WriteDownload", ARGUMENT, 7, 3, int(preserve)), 1)
        counts = OTHER
        if preserve and replace:
            counts = (0, 0, 0) if reset == 10 else OLD
        reload_records(root, save.backup, [imported(0, source, counts, 7)], 3 if replace else 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--reset-code", type=int, choices=(0, 10), default=0)
    parser.add_argument("--alias", action="store_true", help="expect the temporary label Rival 10 for code 10")
    args = parser.parse_args()
    for root in args.links:
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        table = overlays(rom)
        font = dict(pac.parse_pac(pac.nitrofs_files(rom)["Data_arc_pac/font.pac"]))["fw_r1212l.bin"]
        check_display(root, table, font, args.alias)
        check_status(root, table)
        check_table(root, table, 10, args.reset_code, font, args.alias)
        check_table(root, table, 11, args.reset_code, font, args.alias)
        check_table(root, table, 10, args.reset_code, font, args.alias, valid=False)
        check_uncoded(root, table)
        for preserve, replace in ((True, True), (False, True), (True, False)):
            check_preservation(root, args.reset_code, preserve, replace)
        print(f"{root} OK: 32 rows, alias {args.alias}, codes 10/11, bad signature, mode 1, reloads, reset code {args.reset_code}")
