"""Follow the opponent table from file metadata to the provider request boundary."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

import pac
from check_display_cells import ARGS, expect
from check_download_page import CURSOR, NAMES, ROWS, saved_rows, supply_files
from check_download_refresh import (
    BACKGROUND,
    GUARDS,
    LENGTH,
    PENDING,
    ROW_SIZE,
    compare_display,
    consume,
    expected_row,
    setup_display,
)
from check_download_results import cartridge, seed
from check_peer_import import load_overlay
from check_rpg_paths import RETURN, STACK
from check_shift import overlays
from check_story_save import ARGUMENT
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_R6,
    UC_ARM_REG_SP,
)

PROVIDER = ARGUMENT + 0x8000
REQUEST = ARGUMENT + 0x4696
MODE = ARGUMENT + 0x4698


def check_cursors(save):
    cpu = save.cpu
    for incoming, mode in ((-1, 3), (0, 0), (1, 1), (2, 2), (3, 3), (4, 0)):
        cursor = ARGUMENT + 0x43D0 + mode * 12
        save.store(MODE, incoming & 0xFFFFFFFF)
        save.store(MODE + 4, 7)
        cpu.mem_write(REQUEST - 1, b"\x01")
        cpu.mem_write(cursor, struct.pack("<3I", 8, 6, 3))
        save.call("DownloadList_SelectMode", ARGUMENT, thumb=False)
        expect("mode", save.word(MODE), mode)
        expect("table", save.word(ARGUMENT + 0x4400), ARGUMENT + (0x28, 0x1FC, 0x2B04, 0x3184)[mode])
        expect("cursor", save.word(ARGUMENT + 0x4404), cursor)
        save.call("DownloadList_CopyCursor", ARGUMENT, thumb=False)
        expect("input state", cpu.mem_read(ARGUMENT + 0x4408, 17), struct.pack("<4IB", mode, 7, 6, 3, 1))

    for delay in range(4):
        save.store(ARGUMENT + 0x20, delay)
        expect("tick", save.call("DownloadList_TickDelay", ARGUMENT, thumb=False), int(delay > 2))
        expect("delay", save.word(ARGUMENT + 0x20), delay - int(delay > 1))
        expect("reset", save.call("DownloadList_ResetDelay", ARGUMENT, thumb=False), int(delay > 0))
        expect("cleared", save.word(ARGUMENT + 0x20), 0)
    context = save.addr["data_020b4c0c"] + 0x18
    for pointer, value in ((0, 0), (PROVIDER, 0), (PROVIDER, 1)):
        save.store(context, pointer)
        save.store(PROVIDER + 0xF4, value)
        expect("waiting", save.call("DownloadList_IsWaiting", ARGUMENT, thumb=False), value)
    save.store(context, 0)


def build(save, codes, prioritize, guard=None, *, response_size=None):
    cpu = save.cpu
    supply_files(save, [code - 1 for code in codes], distinct_files=True)
    if response_size is not None:
        for i in range(len(codes)):
            save.store(PROVIDER + 0x100 + i * 0xB0 + 0xAC, response_size)
    # Run the list initializer after allocation. It sets both pending indices to -1.
    start = save.addr["func_ov006_0216bdc4"]
    cpu.reg_write(UC_ARM_REG_R4, ARGUMENT)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    save.replay.run(start + 0x30, start + 0xA8)
    if guard == "pending":
        cpu.mem_write(PENDING, b"\x01")
    if guard == "queue":
        save.store(LENGTH, 1)
    if guard == "existing":
        save.store(CURSOR, 1)
    save.store(save.addr["gGameState"] + 0xB68, 2)
    save.transfers.clear()
    cpu.reg_write(UC_ARM_REG_R0, ARGUMENT)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    cpu.reg_write(UC_ARM_REG_LR, RETURN)
    save.replay.run(save.addr["DownloadList_UpdateFiles"], RETURN, limit=8000000)
    save.check_io("finish directory")
    expect("read only", all(t[0] == "read" for t in save.transfers), True)
    expect("next stage", save.word(save.addr["gGameState"] + 0xB68), 3)
    expect("request set", cpu.mem_read(REQUEST, 1), b"\x01")
    order = list(range(len(codes)))
    if prioritize and not guard and 10 in codes:
        order.insert(0, order.pop(codes.index(10)))
    expected = bytearray(33 * ROW_SIZE)
    first = int(guard == "existing")
    expect("count", save.word(CURSOR), first + len(order))
    for position, file in enumerate(order, first):
        code = codes[file]
        row = position * ROW_SIZE
        struct.pack_into("<3I", expected, row, file, 50 + file, code - 1)
        struct.pack_into("<H", expected, row + 0x12, 7)
        struct.pack_into("<H", expected, row + 0x18, response_size or (0x154 + file))
        if 7 <= code <= 11:
            struct.pack_into("<I3H", expected, row + 12, 0x21212121, 1, 7, code)
            struct.pack_into("<B21s", expected, row + 26, 1, NAMES[code - 7])
        expect(f"row {position} file", save.word(ROWS + row), file)
    expect("all fields and guard", cpu.mem_read(ROWS, len(expected)) == expected, True)
    return order


def open_opponents(save, font, codes, order):
    cpu = save.cpu
    save.store(ARGUMENT + 0x455C, 3 * 32)
    save.store(ARGUMENT + 0x4560, 4 * 32)
    save.call("DownloadList_SelectMode", ARGUMENT, thumb=False)
    save.call("DownloadList_CopyCursor", ARGUMENT, thumb=False)
    keys = save.addr["gDuelSetup"] + 0x54
    frame = save.addr["func_ov006_0216c358"]
    for mode in (1, 2):
        save.store(keys, 0x10)  # Right
        save.call("func_ov006_0216de90", ARGUMENT, thumb=False)
        cpu.reg_write(UC_ARM_REG_R4, ARGUMENT)
        cpu.reg_write(UC_ARM_REG_R6, 1)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        save.replay.run(frame + 0x1D4, frame + 0x1F4)
        save.replay.run(frame + 0x208, frame + 0x46C)  # Skip the tab sound.
        expect("next tab", save.word(MODE), mode)
        consume(save)
    save.store(keys, 0)
    save.call("func_ov006_0216de90", ARGUMENT, thumb=False)
    cpu.mem_write(BACKGROUND, GUARDS)
    consume(save)
    expected = bytearray(GUARDS)
    expected[0x1000:0x2000] = bytes(0x1000)
    for position, file in enumerate(order):
        code = codes[file]
        expected_row(expected, position, font, NAMES[code - 7], 3 if code == 7 else 4)
    compare_display(save, expected, "ordered names")


def request(save, position, file, *, cancel=False):
    cpu, addr = save.cpu, save.addr
    save.store(CURSOR + 4, position)
    save.store(PROVIDER, 0)
    cpu.mem_write(REQUEST, b"\0")
    cpu.mem_write(PENDING, b"\xFF\xFF")
    ui = addr["data_ov006_02258f6c"]
    save.store(ui + 0x2C, 0)
    save.store(ui + 0x34, int(cancel))
    save.call("DownloadList_ConfirmDownload", ARGUMENT, thumb=False)
    expect("confirmation state", save.word(addr["gGameState"] + 0xB68), 4 if cancel else 6)
    if cancel:
        expect("no pending request", cpu.mem_read(PENDING, 1), b"\xFF")
        return
    start_transfer(save, position, file)


def start_transfer(save, position, file, response_size=None):
    cpu, addr = save.cpu, save.addr
    expect("pending position", cpu.mem_read(PENDING, 1)[0], position)
    cpu.reg_write(UC_ARM_REG_R0, ARGUMENT)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    save.replay.run(addr["func_ov006_0216c358"], addr["func_0205babc"])
    source, dest, length = (cpu.reg_read(reg) for reg in ARGS[:3])
    expect("provider record", source, PROVIDER + 0x100 + file * 0xB0)
    expect("requested name", cpu.mem_read(source, 6), f"di00{50 + file:02}".encode())
    expect("download buffer", (dest, length), (ARGUMENT + 0x46AC, response_size or (0x154 + file)))
    expect("request consumed", cpu.mem_read(REQUEST, 1), b"\0")
    return dest


def check_unavailable(save):
    # Reuse the confirmed first position with a busy provider or an empty directory.
    for busy, count in ((1, 5), (0, 0)):
        save.store(PROVIDER, busy)
        save.store(PROVIDER + 0x20, count)
        save.store(PROVIDER + 0x14, 17)
        save.cpu.mem_write(REQUEST, b"\x01")
        save.cpu.mem_write(PENDING, b"\x00")
        save.store(ARGUMENT + 0x46A8, 123)
        expect("unavailable", save.call("func_ov006_0216edd8", ARGUMENT, thumb=False), 0)
        expect("no file length", save.word(ARGUMENT + 0x46A8), 0)
        expect("provider state", save.word(PROVIDER), busy)
        expect("provider guard", save.word(PROVIDER + 0x14), 17)


def verify(root, prioritize):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    font = dict(pac.parse_pac(pac.nitrofs_files(rom)["Data_arc_pac/font.pac"]))["fw_r1212l.bin"]
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, overlays(rom), save, "ov006")
        setup_display(root, save, font)
        seed(save, saved_rows())
        before = save.backup.copy()
        check_cursors(save)
        for codes in ([], [10], [7, 11], [10, 7, 10], [7, 10, 8, 10], [*range(12, 43), 10]):
            build(save, codes, prioritize)
        for guard in ("pending", "queue", "existing"):
            build(save, [7, 10], prioritize, guard)
        codes = [7, 8, 9, 10, 11]
        order = build(save, codes, prioritize)
        open_opponents(save, font, codes, order)
        request(save, 0, order[0], cancel=True)
        for position, file in enumerate(order):
            request(save, position, file)
        check_unavailable(save)
        expect("unchanged cartridge", save.backup == before, True)
        print(f"{root} OK: displayed file indices {order}, five requests, cancel, guards, unchanged save")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--first-code", type=int, choices=(10,), help="expect code 10 first")
    args = parser.parse_args()
    for root in args.links:
        verify(root, args.first_code == 10)
