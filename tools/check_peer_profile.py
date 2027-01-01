"""Replay both profile publishers and feed the mode 2 message to the peer list."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_download_results import cartridge
from check_peer_import import load_overlay
from check_peer_records import (
    BUFFER,
    EMPTY,
    SIZE,
    SLOTS,
    read_list,
    record,
    setup_session,
)
from check_shift import overlays
from check_story_save import ARGUMENT
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1

OPTIONS = (0, 7, 8, 9)


def check_receiver(save, hooks, payload, keep):
    cpu = save.cpu
    state = save.call("PeerRecords_GetState", thumb=False)
    cpu.mem_write(state, bytes(8) + b"\xff" * SLOTS)
    _, status, message = setup_session(save, 1)
    cpu.mem_write(status, bytes([63, 1, 0, 0]))
    cpu.mem_write(message, payload)
    save.store(message + 0x100, len(payload))
    with ExitStack() as scan:
        node = read_list(save, scan)
    expect("unmapped list entry", cpu.mem_read(node, 48), payload)
    expect("unmapped message intact", cpu.mem_read(message, 48), payload)

    # Reuse the same payload with a saved identity and deliberately different options.
    row = bytearray(record(3))
    row[0x10] = payload[0x14]
    row[0x11:0x26] = payload[0x16:0x2B]
    row[0x34:0x3C] = payload[8:16]
    row[0x58:0x5C] = b"ABCD"
    row[0x62] = 9
    cpu.mem_write(BUFFER, bytes(row) + EMPTY[SIZE:])
    cpu.mem_write(state + 8 + 63, b"\x00")
    save.store(state + 4, BUFFER)
    node = read_list(save, hooks)
    options = payload[0x2B:0x2F] if keep else b"ABCD"
    expect("mapped list entry", cpu.mem_read(node, 48), payload[:0x2B] + options + b"\x09")
    expect("mapped message intact", cpu.mem_read(message, 48), payload)
    expect("saved identity unchanged", cpu.mem_read(BUFFER, SIZE), row)
    expect("no pending save", save.word(state), 0)


def check_publisher(root, table, clear, keep):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        cpu = save.cpu
        sent = []

        def capture(cpu, pc, size, data):
            expect("transport length", cpu.reg_read(UC_ARM_REG_R1), 48)
            sent.append(bytes(cpu.mem_read(cpu.reg_read(UC_ARM_REG_R0), 48)))
            cpu.reg_write(UC_ARM_REG_R0, 1)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        target = save.addr["func_0205dc6c"]
        hooks.callback(cpu.hook_del, cpu.hook_add(UC_HOOK_CODE, capture, begin=target, end=target))
        local = save.addr["gPeerProfiles"]
        advertisement = save.addr["sLinkAdHocParentData"]
        length = save.addr["sLinkAdHocParentParams"] + 4
        exchange = ARGUMENT
        save.store(exchange + 0x18, 0x56789ABC)
        cpu.mem_write(save.addr["gGameState"] + 0x12A8, b"\x7e")
        cpu.mem_write(save.profile + 0x0C, b"\xe5")
        cpu.mem_write(save.profile + 0x2E, bytes(range(1, 11)))
        cpu.mem_write(save.profile + 0x54, struct.pack("<IHH", 0x10203040, 0x1234, 0x4567))
        cpu.mem_write(save.profile + 0x3318, b"\x91")
        backup = save.backup.copy()

        for mode in (0, 1, 2):
            save.store(exchange + 0x14, mode)
            cpu.mem_write(local, b"." * 96)
            cpu.mem_write(advertisement, b"-" * 112)
            cpu.mem_write(length, b"\0\0")
            name = b"Peer\0".ljust(21, b"+") if mode == 1 else b"01234567890123456789\0"
            cpu.mem_write(save.profile + 0x0D, name)
            before = cpu.mem_read(save.profile, 0x3338)
            state, value = (6, 0) if mode == 2 else (1, 3)
            profile = struct.pack("<IIIHHIBB21s4sB", state, value, 0x10203040, 0x1234, 0x4567,
                                  0x56789ABC, 5, 0x7E, name, bytes([1, 8, 9, 10]), 0x91)
            options = bytes(0 if i in clear else i + 1 for i in OPTIONS)
            outgoing = profile[:0x2B] + options + profile[0x2F:]
            if mode == 2:
                # The state 6 caller sets an exchange flag and tail-calls the publisher.
                save.call("func_ov006_0215a284", exchange, thumb=False)
                expect("exchange flag", cpu.mem_read(exchange + 0x46, 1)[0], 1)
            else:
                save.call("Peer_PublishProfile", exchange, state, value, thumb=False)
            expect("local entry and neighbor", cpu.mem_read(local, 96), profile + b"." * 48)
            expect("player profile unchanged", cpu.mem_read(save.profile, 0x3338) == before, True)
            expect("no transfers", save.transfers, [])
            expect("cartridge unchanged", save.backup == backup, True)
            expect("advertisement length", cpu.mem_read(length, 2), struct.pack("<H", 48 if mode == 1 else 0))
            expected = outgoing.ljust(112, b"-") if mode == 1 else b"-" * 112
            expect("advertisement", cpu.mem_read(advertisement, 112), expected)
            expect("mode 2 transport", sent, [outgoing] if mode == 2 else [])

        check_receiver(save, hooks, sent[0], keep)
        expect("receiver cartridge unchanged", save.backup == backup, True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    sender = parser.add_mutually_exclusive_group()
    sender.add_argument("--clear-options", action="store_true", help="expect four zero option bytes on send")
    sender.add_argument("--clear-option", type=int, choices=OPTIONS, action="append", default=[],
                        help="expect a zero for this saved option index on send (repeatable)")
    parser.add_argument("--keep-options", action="store_true", help="expect the mapped list to keep received options")
    args = parser.parse_args()
    clear = OPTIONS if args.clear_options else args.clear_option
    for root in args.links:
        check_publisher(root, overlays((root / "yugioh2011_eur.nds").read_bytes()), clear, args.keep_options)
        print(f"{root} OK: local copy, modes 0/1/2, cleared {list(clear)}, unmapped and mapped lists")
