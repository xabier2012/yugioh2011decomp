"""Replay both profile publishers and feed the mode 2 message to the peer list."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_download_results import cartridge
from check_peer_import import load_overlay
from check_peer_records import read_list, setup_session
from check_shift import overlays
from check_story_save import ARGUMENT
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1


def check_publisher(root, table, clear):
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
            outgoing = profile[:0x2B] + bytes(4) + profile[0x2F:] if clear else profile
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

        # No saved record can override the four options on this receiver.
        save.store(save.call("PeerRecords_GetState", thumb=False) + 4, 0)
        _, status, message = setup_session(save, 1)
        cpu.mem_write(status, bytes([63, 1, 0, 0]))
        cpu.mem_write(message, sent[0])
        save.store(message + 0x100, len(sent[0]))
        node = read_list(save, hooks)
        expect("received list entry", cpu.mem_read(node, 48), sent[0])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--clear-options", action="store_true", help="expect four zero option bytes on send")
    args = parser.parse_args()
    for root in args.links:
        check_publisher(root, overlays((root / "yugioh2011_eur.nds").read_bytes()), args.clear_options)
        print(f"{root} OK: local copy, modes 0/1/2, clear sent options {args.clear_options}, peer list")
