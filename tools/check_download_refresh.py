"""Replay both overlay 6 download writers with supplied input and reload their records."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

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
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP

ROWS = ARGUMENT + 0x6000
CURSOR = ARGUMENT + 0x7000
ROW_SIZE = 0x34
QUEUE = ARGUMENT + 0x4568
LENGTH = ARGUMENT + 0x4668
PENDING = ARGUMENT + 0x57E4
OLD = (8, 9, 10)
OTHER = (98, 99, 254)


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


def check_table(root, table, code, reset, valid=True):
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
        row = 3 * ROW_SIZE
        struct.pack_into("<I", rows, row + 8, code - 1)
        struct.pack_into("<H", rows, row + 0x12, 0x1234)
        cpu.mem_write(ROWS, bytes(rows))
        body = bytearray(0x154)
        struct.pack_into("<4IB21s", body, 0, 3 << 11, 789, 555, 901, 1, b"Example")
        body[0x3C:0x47] = bytes(range(1, 12))
        body[0x48:0x70] = bytes(range(40))
        body[0x76] = 0xBC
        struct.pack_into("<B21sHB3xIII40H", body, 0x78, 1, b"Deck", 4096, 0, 40, 0, 0, *range(4096, 4136))
        cpu.mem_write(ARGUMENT + 0x46AC, (b"BYYJDLDTDIMG" if valid else b"BYYJDLDTDIMZ") + bytes(body))
        calls = observe_writer(save, hooks)
        save.call("func_ov006_0216ffd8", ARGUMENT, thumb=False)
        save.check_io("table download")
        if valid:
            payload = bytearray(TAG - DATA)
            payload[:0x27] = body[:0x27]
            struct.pack_into("<I", payload, 8, 0xFD + code)
            payload[0x28:0x33] = body[0x3C:0x47]
            payload[0x33] = code
            payload[0x34:0x5C] = body[0x48:0x70]
            payload[0x5C] = 1
            payload[0x62] = body[0x76]
            payload[0x64:] = body[0x78:]
            expect("table writer", calls, [(0x34, 3, 1, payload)])
            source = bytearray(SIZE)
            source[DATA:TAG] = payload
            records[0] = imported(0, source, (0, 0, 0) if code == reset else OLD, 0x34)
            rows[row + 12:row + 16] = body[0x48:0x4C]
            struct.pack_into("<3H", rows, row + 16, 1, 0x1234, 0x1234)
            rows[row + 0x1A:row + 0x30] = body[16:38]
            expect("refresh pending then selected", cpu.mem_read(QUEUE, 64), refresh(3) + refresh(2))
            expect("cleared indices", cpu.mem_read(PENDING, 2), b"\xFF\xFF")
        else:
            expect("bad signature", calls, [])
            expect("unchanged save", save.backup == before, True)
            expect("pending", cpu.mem_read(PENDING, 1), b"\x03")
        expect("download rows", cpu.mem_read(ROWS, len(rows)), rows)
        expect("queue size", save.word(LENGTH), 4 if valid else 0)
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
    args = parser.parse_args()
    for root in args.links:
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        check_status(root, table)
        check_table(root, table, 10, args.reset_code)
        check_table(root, table, 11, args.reset_code)
        check_table(root, table, 10, args.reset_code, valid=False)
        check_uncoded(root, table)
        for preserve, replace in ((True, True), (False, True), (True, False)):
            check_preservation(root, args.reset_code, preserve, replace)
        print(f"{root} OK: row queue, codes 10/11, bad signature, mode 1, reloads, reset code {args.reset_code}")
