"""Check overlay 6 type 3 record growth, close and cartridge reload on ARM."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_download_results import cartridge, seed
from check_peer_import import fill_to, load_overlay
from check_shift import overlays
from check_story_save import ARGUMENT

STATE = ARGUMENT
BUFFER = ARGUMENT + 0x3000
CONTEXT = ARGUMENT + 0x6000
SIZE = 128
SLOTS = 64
EMPTY = bytes(SLOTS * SIZE)


def record(generation):
    row = bytearray(SIZE)
    struct.pack_into("<I", row, 12, generation)
    row[0x5C] = 1
    row[0x5E:0x61] = bytes([generation, 4, 5])
    return bytes(row)


def no_writes(save, before):
    expect("no cartridge writes", all(kind == "read" for kind, _, _ in save.transfers), True)
    expect("unchanged cartridge", save.backup == before, True)


def reload_records(root, backup, image, free, generation):
    with ExitStack() as hooks:
        reader = cartridge(root, hooks)
        # An exact block payload has a zero-length tail before the CRC.
        reader.allow_empty_reads = True
        reader.backup[:] = backup
        expect("load", reader.call("Save_Load"), 1)
        no_writes(reader, backup)
        expect("directory generation", reader.word(reader.addr["gSaveDirectoryGeneration"]) & 0xFFFF, generation)
        expect("remaining blocks", reader.call("Save_CountAvailableBlocks"), free)
        count = sum(image[0x5C::SIZE])
        reader.call("Save_GetType3Usage", STATE, STATE + 4)
        expect("stored records", reader.word(STATE), count)
        expect("blocks including checksums", reader.word(STATE + 4), 2 * count)
        reader.cpu.mem_write(BUFFER, b"\xff" * len(EMPTY))
        expect("read records", reader.call("Save_ReadRecords3", BUFFER), int(count > 0))
        expect("all slots after reload", reader.cpu.mem_read(BUFFER, len(EMPTY)) == image, True)
        no_writes(reader, backup)


def check_save(root, table, margin, free, count, *, existing=False, connected=True):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        save.allow_empty_reads = True
        load_overlay(root, table, save, "ov006")
        seed(save, [])
        original = record(1) + EMPTY[SIZE:] if existing else EMPTY
        if existing:
            save.cpu.mem_write(BUFFER, original)
            expect("seed existing record", save.call("Save_WriteRecords3", BUFFER), 1)
        generation = fill_to(save, free)
        before = save.backup.copy()
        # A connection with no identity changes still compacts the last slot.
        save.store(save.addr["data_020ac1d0"] + 4, 0x80000001)
        save.store(save.addr["data_020b4c0c"] + 0x18, CONTEXT if connected else 0)
        save.store(save.addr["data_020b4d30"], 0)
        save.store(CONTEXT + 0x128, 0x1A5)
        save.cpu.mem_write(STATE, struct.pack("<II", 1, BUFFER) + b"\xff" * SLOTS)
        rows = b"".join(record(i + 2) for i in range(count))
        image = rows[:-SIZE] + bytes((SLOTS - count) * SIZE) + rows[-SIZE:]
        save.cpu.mem_write(BUFFER, image + bytes(SIZE))
        growth = count - int(existing)
        accepted = growth <= 0 or free >= 2 * growth + margin
        result = save.call("PeerRecords_Save", STATE, thumb=False)
        expect(f"{free} available, growth {growth}", result, int(accepted))
        if not accepted:
            no_writes(save, before)
        expect("pending", save.word(STATE), int(not accepted))
        expect("context flags", save.word(CONTEXT + 0x128), 0xA5 if accepted and connected else 0x1A5)
        if connected and count:
            image = rows + EMPTY[len(rows):]
            expect("last slot remap", save.cpu.mem_read(STATE + 8 + SLOTS - 1, 1)[0], count - 1)
        expect("in-memory slots", save.cpu.mem_read(BUFFER, len(EMPTY)) == image, True)
        reload_records(root, save.backup, image if accepted else original,
                       free - 2 * growth if accepted else free, generation + int(accepted))


def check_close(root, table, free):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        seed(save, [])
        generation = fill_to(save, free)
        save.store(save.addr["data_020ac1d0"] + 4, 0x80000001)
        before = save.backup.copy()
        save.cpu.mem_write(STATE, bytes(8 + SLOTS))
        expect("missing table", save.call("PeerRecords_Save", STATE, thumb=False), 0)
        no_writes(save, before)
        for pending in (0, 1):
            save.store(STATE, pending)
            save.call("PeerRecords_Reset", STATE, thumb=False)
            buffer = save.word(STATE + 4)
            expect("allocated", buffer != 0, True)
            save.cpu.mem_write(buffer, b"\xff" * len(EMPTY))
            save.call("PeerRecords_Reset", STATE, thumb=False)
            expect("reuse", save.word(STATE + 4), buffer)
            expect("reset all slots", save.cpu.mem_read(buffer, len(EMPTY)) == EMPTY, True)
            save.cpu.mem_write(buffer, record(7))
            save.call("PeerRecords_Close", STATE, thumb=False)
            if pending and free >= 3:
                reload_records(root, save.backup, record(7) + EMPTY[SIZE:], free - 2, generation + 1)
            else:
                no_writes(save, before)
            expect("pending after close", save.word(STATE), 0)
            expect("released table", save.word(STATE + 4), 0)
            save.call("PeerRecords_Free", STATE, thumb=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--margin", type=int, choices=(0, 1), default=0)
    args = parser.parse_args()
    for link in args.links:
        overlays_by_name = overlays((link / "yugioh2011_eur.nds").read_bytes())
        for available, new_count in ((1, 1), (2, 1), (3, 1), (3, 2), (4, 2), (5, 2)):
            check_save(link, overlays_by_name, args.margin, available, new_count)
        check_save(link, overlays_by_name, args.margin, 3, 1, connected=False)
        check_save(link, overlays_by_name, args.margin, 0, 1, existing=True)
        check_save(link, overlays_by_name, args.margin, 0, 0, existing=True)
        check_save(link, overlays_by_name, args.margin, 3, 2, existing=True)
        for free in (0, 3):
            check_close(link, overlays_by_name, free)
        print(f"{link} OK: type 3 growth, margin {args.margin}, update, removal, reload and close")
