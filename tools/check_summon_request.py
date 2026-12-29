"""Check summon state transitions and outgoing packet contents in linked ARM code.

    python tools/check_summon_request.py build/eur build/eur/shift-ov003
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, Machine, expect
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC


def check_request_state(root):
    """Test local and received summons in isolation. Intercept the outgoing transport only."""
    m = Machine(root, hooks=[])
    cpu = m.cpu
    current = m.addr["data_ov003_02298a28"]
    saved = m.addr["data_ov003_02298a80"]
    modes = m.addr["gDuelControlModes"]
    peer = m.addr["data_ov003_02298e58"]
    sent = []

    def send(uc, pc, size, data):
        kind, player, src, length = (uc.reg_read(reg) for reg in ARGS)
        sent.append((kind, player, bytes(uc.mem_read(src, length))))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    pc = m.addr["func_ov003_0219ea84"]
    cpu.hook_add(UC_HOOK_CODE, send, begin=pc, end=pc)
    cpu.mem_write(current, bytes(0x58))
    cpu.mem_write(saved, bytes(0x58))
    expect("idle poll", m.call("Duel_PollEffectSummon"), 0)
    cpu.mem_write(current + 0x24, b"\xFF" * 8)
    cpu.mem_write(modes, struct.pack("<I", 1))
    m.call("Duel_StartSummon")
    expect("local reset", struct.unpack("<7H", cpu.mem_read(current + 30, 14)), (1, 0, 0, 0, 0, 0, 0))
    expect("ignore other kinds", m.call("Duel_PollEffectSummon"), 0)
    expect("other request still active", bytes(cpu.mem_read(current + 30, 2)), b"\x01\x00")
    cpu.mem_write(current + 0x24, b"\xFF" * 8)
    m.call("Duel_StartReceivedSummon")
    expect("received reset", struct.unpack("<7H", cpu.mem_read(current + 30, 14)), (1, 1, 0, 0, 0, 0, 0))
    expect("no echo", sent, [])
    cpu.mem_write(modes, struct.pack("<I", 2))
    cpu.mem_write(current + 0x30, struct.pack("<2H", 1, 2))
    cpu.mem_write(current + 0x44, struct.pack("<2H", 3, 4))
    for count in (0, 2):
        cpu.mem_write(current + 0x2C, struct.pack("<H", count))
        cpu.mem_write(peer + 4, b"\xFF" * 4)
        m.call("Duel_StartSummon")
        kind, player, packet = sent[-1]
        expect("transport", (kind, player, len(packet)), (19, 0xFFFFFFFF, 18 + 4 * count))
        expect("payload", packet[18:], struct.pack("<4H", 1, 2, 3, 4) if count else b"")
        expect("reset after send", bytes(cpu.mem_read(peer + 4, 4)), bytes(4))
    expect("outgoing requests", len(sent), 2)
    backup = bytearray(range(0x58))
    struct.pack_into("<H", backup, 30, 1)
    cpu.mem_write(saved, bytes(backup))
    cpu.mem_write(current + 0x1E, struct.pack("<4H", 1, 0, 4, 23))
    expect("finished request", m.call("Duel_PollEffectSummon"), 0)
    expect("restored request", bytes(cpu.mem_read(current, 0x58)), bytes(backup))
    print(f"{root} OK: summon start, packet lengths, received state and saved request")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    for root in parser.parse_args().links:
        check_request_state(root)


if __name__ == "__main__":
    main()
