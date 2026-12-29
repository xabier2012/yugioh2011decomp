"""Build the download table from supplied file records and draw the last page."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

import pac
from check_display_cells import expect
from check_download_refresh import (
    BACKGROUND,
    COMMANDS,
    GUARDS,
    LENGTH,
    QUEUE,
    ROW_SIZE,
    compare_display,
    consume,
    expected_row,
    setup_display,
)
from check_download_results import DATA, TAG, cartridge, record, seed
from check_peer_import import load_overlay
from check_rpg_paths import RETURN, STACK
from check_shift import overlays
from check_story_save import ARGUMENT
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_SP,
)

ROWS = ARGUMENT + 0x2B04
CURSOR = ARGUMENT + 0x43E8
NAMES = (b"Alpha", b"Beta", b"Gamma", b"Example", b"Other")


def saved_rows():
    records = []
    for slot, name in enumerate(NAMES):
        image = bytearray(record(0, 7 + slot, 123 + slot, (8, 9, 10)))
        image[0] = slot
        image[TAG] = 7 + slot
        struct.pack_into("<B21s", image, DATA + 16, 1, name)
        records.append(bytes(image))
    return records


def supply_files(save, indices, *, distinct_files=False):
    """Populate the provider's records before the game reads the directory."""
    context = ARGUMENT + 0x8000
    files = ARGUMENT + 0x8100
    save.cpu.mem_write(ARGUMENT, bytes(0xA000))
    save.store(save.addr["data_020b4c28"], context)
    save.store(context + 0x0C, len(indices))
    save.store(context + 0x18, files)
    save.store(context + 0x20, len(indices))
    for i, index in enumerate(indices):
        entry = files + 0xB0 * i
        number = i + 50 if distinct_files else i
        save.cpu.mem_write(entry, f"di00{number:02}".encode())
        save.cpu.mem_write(entry + 0x22, str(index).encode("utf-16le"))
        save.cpu.mem_write(entry + 0x9E, b"007")
        save.store(entry + 0xAC, 0x154 + (i if distinct_files else 0))


def build_table(save, supplied):
    """Use distinct file indices. Only the last five accepted rows have saved names."""
    cpu = save.cpu
    indices = []
    count = min(supplied, 32)
    first = count - 5
    expected = bytearray(33 * ROW_SIZE)
    for i in range(supplied):
        index = i if i < 6 else i + 5
        if i >= first:
            index = 6 + i - first if i < count else 32
        indices.append(index)
        if i >= count:
            continue
        row = i * ROW_SIZE
        struct.pack_into("<3I", expected, row, i, i, index)
        struct.pack_into("<H", expected, row + 0x12, 7)
        struct.pack_into("<H", expected, row + 0x18, 0x154)
        if i >= first:
            slot = i - first
            struct.pack_into("<I3H", expected, row + 12, 0x21212121, 1, 7, 7 + slot)
            struct.pack_into("<B21s", expected, row + 26, 1, NAMES[slot])

    supply_files(save, indices)
    save.transfers.clear()
    cpu.reg_write(UC_ARM_REG_R0, ARGUMENT)
    cpu.reg_write(UC_ARM_REG_LR, RETURN)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    save.replay.run(save.addr["func_ov006_0216f9e4"], RETURN, limit=8000000)
    save.check_io("build download table")
    expect("read existing names", bool(save.transfers) and all(t[0] == "read" for t in save.transfers), True)
    expect("accepted rows", save.word(CURSOR), count)
    expect("table and guard", cpu.mem_read(ROWS, len(expected)) == expected, True)
    return expected


def scroll_to_end(save, count):
    cpu = save.cpu
    save.store(ARGUMENT + 0x4698, 2)
    save.store(CURSOR + 4, 0xFFFFFFFF)
    save.call("DownloadList_SelectMode", ARGUMENT, thumb=False)
    expect("mode 2 table", save.word(ARGUMENT + 0x4400), ROWS)
    expect("mode 2 cursor", save.word(ARGUMENT + 0x4404), CURSOR)
    cpu.mem_write(ARGUMENT + 0x4695, b"\x01")
    save.call("DownloadList_CopyCursor", ARGUMENT, thumb=False)
    save.store(ARGUMENT + 0x46A4, 0xFFFFFFFF)
    keys = save.addr["gDuelSetup"] + 0x54
    save.store(keys, 0x40)  # Up from the initial selection.
    save.call("func_ov006_0216de90", ARGUMENT, thumb=False)
    save.store(keys, 0)
    expect("no page request", save.word(LENGTH), 0)
    # Enter the scroll update after the sound request, through the cursor copy.
    cpu.reg_write(UC_ARM_REG_R4, ARGUMENT)
    cpu.reg_write(UC_ARM_REG_R5, 0)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    start = save.addr["func_ov006_0216c358"]
    save.replay.run(start + 0x1D4, start + 0x444)
    first = count - 5
    expect("last selection", cpu.mem_read(CURSOR, 12), struct.pack("<3I", count, count - 1, first))
    clear = b"".join(struct.pack("<4I", i, 0, 0, 0) for i in range(5))
    draw = b"".join(struct.pack("<4I", 2, i, 0, ROWS) for i in range(first, count))
    expect("scroll count", save.word(LENGTH), 10)
    expect("scroll commands", cpu.mem_read(QUEUE, 160), clear + draw)


def check_last_page(save, supplied, font, alias):
    cpu = save.cpu
    original = build_table(save, supplied)
    count = min(supplied, 32)
    first = count - 5
    save.store(COMMANDS + 0xD0, 3 * 32)
    save.store(COMMANDS + 0xD4, 4 * 32)
    scroll_to_end(save, count)
    for page in (False, True):
        expected = bytearray(GUARDS)
        if page:
            # Restore the table so the page command must reapply the alias independently.
            cpu.mem_write(ROWS, bytes(original))
            cpu.mem_write(ARGUMENT + 0x4696, b"\x01")
            save.call("func_ov006_0216de90", ARGUMENT, thumb=False)
            expect("request consumed", cpu.mem_read(ARGUMENT + 0x4696, 1), b"\0")
            expect("page count", save.word(LENGTH), 1)
            expect("page command", cpu.mem_read(QUEUE, 16), struct.pack("<4I", 2, first, count + 1, ROWS))
            expect("page table", save.word(COMMANDS + 0x1E0), ROWS)
            expected[0x1000:0x2000] = bytes(0x1000)
            expected[0x47A0:0x7860] = bytes(5 * 78 * 32)
        else:
            for index in range(5):
                expected_row(expected, index, font)
        cpu.mem_write(BACKGROUND, GUARDS)
        consume(save)
        rows = original.copy()
        for slot, name in enumerate(NAMES):
            index = first + slot
            if alias and slot == 3:
                name = b"Rival 10"
                struct.pack_into("<21s", rows, index * ROW_SIZE + 0x1B, name)
            expected_row(expected, index, font, name, 4 if slot else 3)
        expect("visible names and guard", cpu.mem_read(ROWS, len(rows)) == rows, True)
        compare_display(save, expected, f"{supplied} files, page={page}")


def check_queue(save):
    cpu = save.cpu
    # A page expands to at most five rows, including a partial or empty final page.
    for count in (0, 3, 5, 6):
        save.store(LENGTH, 0)
        save.store(STACK, ROWS)
        save.call("DownloadList_DrawPage", COMMANDS, 2, 0, count, thumb=False)
        expect("visible range", save.word(LENGTH), min(count, 5))

    # Exercise the draw entry directly, including rows that must keep their name.
    for mode, status, language, appearance in ((1, 1, 1, 0), (2, 0, 1, 0), (2, 1, 0, 0),
                                               (2, 1, 6, 0), (2, 1, 1, 0x80000000)):
        row = bytearray(ROW_SIZE)
        struct.pack_into("<IIh", row, 8, 9, appearance, status)
        struct.pack_into("<B21s", row, 26, language, b"Original")
        cpu.mem_write(ROWS, bytes(row))
        save.store(LENGTH, 0)
        save.call("DownloadList_QueueDraw", COMMANDS, mode, 0, ROWS, thumb=False)
        expect("guarded row", cpu.mem_read(ROWS, ROW_SIZE), row)

    for used in (15, 16):
        save.store(LENGTH, used)
        save.store(COMMANDS + 0x1E0, 0)
        cpu.mem_write(QUEUE, bytes(256))
        save.store(STACK, ROWS)
        save.call("DownloadList_QueuePage", COMMANDS, 2, 0, 0, thumb=False)
        expect("bounded length", save.word(LENGTH), 16)
        expect("empty page", cpu.mem_read(QUEUE + 240, 16),
               struct.pack("<4I", 2, 0, 1, ROWS) if used == 15 else bytes(16))
        expect("full queue leaves pointer alone", save.word(COMMANDS + 0x1E0), ROWS if used == 15 else 0)


def verify(root, alias):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    font = dict(pac.parse_pac(pac.nitrofs_files(rom)["Data_arc_pac/font.pac"]))["fw_r1212l.bin"]
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, overlays(rom), save, "ov006")
        setup_display(root, save, font)
        seed(save, saved_rows())
        before = save.backup.copy()
        for supplied in (31, 32, 33):
            check_last_page(save, supplied, font, alias)
        check_queue(save)
        expect("unchanged cartridge", save.backup == before, True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--alias", action="store_true", help="expect Rival 10 when queuing a draw")
    args = parser.parse_args()
    for root in args.links:
        verify(root, args.alias)
        print(f"{root} OK: 31/32/33 files, Up and page redraw, alias {args.alias}, unchanged cartridge")
