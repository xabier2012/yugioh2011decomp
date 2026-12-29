"""Replay the download prompt, a supplied provider reply and a fresh save load."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

import pac
from check_display_cells import ARGS, expect
from check_download_order import REQUEST, build, open_opponents, start_transfer
from check_download_page import CURSOR, ROWS, saved_rows
from check_download_refresh import (
    LENGTH,
    OLD,
    PENDING,
    ROW_SIZE,
    download_body,
    observe_writer,
    setup_display,
    table_payload,
)
from check_download_results import DATA, SIZE, TAG, cartridge, reload_records, seed
from check_peer_import import imported, load_overlay
from check_rpg_paths import STACK
from check_shift import overlays
from check_story_save import ARGUMENT
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

DELAY = ARGUMENT + 0x454C
CODES = [7, 8, 9, 10, 11]


def intercept_ui(save, hooks, strings):
    cpu, addr = save.cpu, save.addr
    db, index, text = 0x02260000, 0x02261000, 0x02270000
    cpu.mem_write(index, strings["game_indx_s.bin"])
    cpu.mem_write(text, strings["game_text_s.bin"])
    save.call("Card_InitFiles", db)
    save.store(db + 0x1C, index)
    save.store(db + 0x20, text)
    ui = addr["data_ov006_02258f6c"]
    messages, sounds = [], []
    ids = {text + struct.unpack_from("<I", strings["game_indx_s.bin"], 4 * i)[0]: i
           for i in (0x1199, 0x119A, 0x1CB5, 0x1CB6)}

    def display(cpu, pc, size, user):
        dialog, string, mode = (cpu.reg_read(reg) for reg in ARGS[:3])
        expect("dialog", dialog, ui)
        messages.append((ids[string], mode))
        save.store(ui + 0x2C, 1)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def sound(cpu, pc, size, user):
        sounds.append(cpu.reg_read(UC_ARM_REG_R0))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name, handler in (("func_ov006_02191f94", display), ("func_02034b80", sound)):
        pc = addr[name]
        hook = cpu.hook_add(UC_HOOK_CODE, handler, begin=pc, end=pc)
        hooks.callback(cpu.hook_del, hook)
    return ui, messages, sounds


def check_delete_prompt(save, ui, messages):
    # Stop at the transition to stage 16, before deletion.
    stage = save.addr["gGameState"] + 0xB68
    save.store(save.addr["data_020b4c0c"] + 0x18, 0)
    for choice in (1, 0, 2):
        save.call("DownloadList_ShowDeleteNotice", ARGUMENT, thumb=False)
        expect("notice", messages.pop(), (0x1CB5, 3))
        save.call("DownloadList_ShowDeletePrompt", ARGUMENT, thumb=False)
        expect("busy notice", save.word(stage), 14)
        save.store(ui + 0x2C, 0)
        save.call("DownloadList_ShowDeletePrompt", ARGUMENT, thumb=False)
        expect("prompt", messages.pop(), (0x1CB6, 5))
        save.call("DownloadList_ConfirmDelete", ARGUMENT, thumb=False)
        expect("busy prompt", save.word(stage), 15)
        save.store(ui + 0x2C, 0)
        save.store(ui + 0x34, choice)
        save.cpu.mem_write(ARGUMENT + 0x24, b"\0")
        save.call("DownloadList_ConfirmDelete", ARGUMENT, thumb=False)
        expect("delete stage", save.word(stage), 4 if choice == 1 else 16)
        for flag in (ARGUMENT + 0x24, REQUEST):
            expect("delete flag", save.cpu.mem_read(flag, 1)[0], int(choice != 1))
    save.store(ui + 0x2C, 1)
    save.call("DownloadList_WaitForMessage", ARGUMENT, thumb=False)
    expect("still waiting", save.word(stage), 16)
    save.store(ui + 0x2C, 0)
    save.call("DownloadList_WaitForMessage", ARGUMENT, thumb=False)
    expect("return to list", save.word(stage), 4)


def select(save, position, sounds, eligible=True):
    stage = save.addr["gGameState"] + 0xB68
    keys = save.addr["gDuelSetup"] + 0x54
    save.store(CURSOR + 4, position)
    save.cpu.mem_write(REQUEST - 1, b"\0\0")
    save.store(ARGUMENT + 0x46A4, 0xFFFFFFFF)
    save.call("DownloadList_CopyCursor", ARGUMENT, thumb=False)
    save.store(stage, 4)
    save.store(keys, 1)  # A
    save.call("func_ov006_0216de90", ARGUMENT, thumb=False)
    save.store(keys, 0)
    expect("selection sound", sounds.pop(), 0x4A if eligible else 0x4C)
    expect("selection stage", save.word(stage), 5 if eligible else 4)
    expect("selection request", save.cpu.mem_read(REQUEST, 1)[0], int(eligible))


def confirm(save, ui, messages, cancel, blocked):
    stage = save.addr["gGameState"] + 0xB68
    expect("initial delay", save.word(DELAY), 32)
    save.cpu.mem_write(PENDING, b"\x44\x55")
    for remaining in reversed(range(32)):
        expect("no early prompt", messages, [])
        save.call("DownloadList_ConfirmDownload", ARGUMENT, thumb=False)
        expect("delay", save.word(DELAY), remaining)
    expect("download prompt", messages.pop(), (0x1199, 5))
    save.store(ui + 0x34, int(cancel))
    save.call("DownloadList_ConfirmDownload", ARGUMENT, thumb=False)
    expect("busy", save.word(stage), 5)
    expect("still pending", save.cpu.mem_read(PENDING, 2), b"\x44\x55")
    save.store(ui + 0x2C, 0)
    save.call("DownloadList_ConfirmDownload", ARGUMENT, thumb=False)
    expect("confirmation stage", save.word(stage), 4 if cancel or blocked else 6)
    expect("request flag", save.cpu.mem_read(REQUEST, 1)[0], int(not (cancel or blocked)))
    if cancel or blocked:
        expect("unchanged pending", save.cpu.mem_read(PENDING, 2), b"\x44\x55")
    else:
        expect("secondary index", save.cpu.mem_read(PENDING + 1, 1), b"\xFF")


def receive(save, dest, ui, messages, reply):
    cpu = save.cpu
    frame = save.addr["func_ov006_0216c358"]
    cpu.reg_write(UC_ARM_REG_R0, 1)
    save.replay.run(cpu.reg_read(UC_ARM_REG_LR), frame + 0xF8)
    expect("receiving", messages.pop(), (0x119A, 4))
    cpu.mem_write(dest, reply)
    save.call("func_0200e978", 3, 0, 0)  # Synthetic provider event.
    save.store(ui + 0x2C, 0)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    cpu.reg_write(UC_ARM_REG_R0, ARGUMENT)
    save.replay.run(frame, frame + 0xF8, limit=8000000)
    save.check_io("response")
    expect("return to list", save.word(save.addr["gGameState"] + 0xB68), 4)
    expect("request consumed", cpu.mem_read(REQUEST, 1), b"\0")


def verify(root, prioritize, protect):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    files = pac.nitrofs_files(rom)
    font = dict(pac.parse_pac(files["Data_arc_pac/font.pac"]))["fw_r1212l.bin"]
    strings = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    table = overlays(rom)
    body = download_body()
    for code, valid in ((10, True), (11, True), (11, False)):
        with ExitStack() as hooks:
            reply = (b"BYYJDLDTDIMG" if valid else b"BYYJDLDTDIMZ") + bytes(body)
            save = cartridge(root, hooks)
            load_overlay(root, table, save, "ov006")
            setup_display(root, save, font)
            records = saved_rows()
            seed(save, records)
            before = save.backup.copy()
            calls = observe_writer(save, hooks)
            ui, messages, sounds = intercept_ui(save, hooks, strings)
            check_delete_prompt(save, ui, messages)
            order = build(save, CODES, prioritize, response_size=len(reply))
            open_opponents(save, font, CODES, order)
            select(save, order.index(0), sounds, eligible=False)  # Same tag.
            slot = CODES.index(code)
            position = order.index(slot)
            blocked = code == protect
            for cancel in (True, False):
                select(save, position, sounds)
                confirm(save, ui, messages, cancel, blocked)
                expect("before transfer", calls, [])
                expect("no early writes", save.backup == before, True)
            if not blocked:
                dest = start_transfer(save, position, slot, len(reply))
                receive(save, dest, ui, messages, reply)
                pending = b"\xFF\xFF" if valid else bytes([position, 0xFF])
                expect("after reply", save.cpu.mem_read(PENDING, 2), pending)
            if valid and not blocked:
                payload = table_payload(body, code)
                expect("one replacement", calls, [(7, 3, 1, payload)])
                source = bytearray(SIZE)
                source[DATA:TAG] = payload
                records[slot] = imported(slot, source, OLD, 7)
                expect("refresh entries", save.word(LENGTH), 4)
                reload_records(root, save.backup, records, 7)
            else:
                expect("no replacement", calls, [])
                expect("no refresh", save.word(LENGTH), 0)
                expect("unchanged save", save.backup == before, True)
                reload_records(root, save.backup, records, 6)
            if blocked:
                # A row without saved status must still reach the provider.
                save.cpu.mem_write(ROWS + position * ROW_SIZE + 0x10, bytes(2))
                save.call("DownloadList_ConfirmDownload", ARGUMENT, thumb=False)
                start_transfer(save, position, slot, len(reply))
    print(f"{root} OK: order {order}, protect {protect}, prompts, cancel, replies, save reloads")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--first-code", type=int, choices=(10,))
    parser.add_argument("--protect-code", type=int, choices=(10,), default=0)
    args = parser.parse_args()
    for root in args.links:
        verify(root, args.first_code == 10, args.protect_code)
