"""Exercise overlay 7's two-player prompt, deadline and reply in linked ARM code."""

import argparse
import struct
from pathlib import Path

from check_adhoc import ARGS, Wireless, expect
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC


def check_menu(root, deadline):
    m = Wireless(root)
    m.cpu.mem_map(0x04001000, 0x1000)
    m.cpu.mem_write(m.addr["func_ov007_0214c840"], (root / "build/arm9_ov007.bin").read_bytes())
    work = m.addr["sDuelMenu"]
    dialog = m.addr["sDuelMenuDialog"]
    setup = m.addr["gDuelSetup"]
    state = m.addr["sDuelMessages"]
    sent = []
    incoming = None

    def stub(cpu, pc, size, name):
        nonlocal incoming
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        result = 0
        if name == "LinkDuel_HasExpectedPlayers":
            result = 1
        elif name == "LinkDuel_ReceiveAny" and incoming is not None:
            expect("receive", (a, c), (4, 32))
            cpu.mem_write(b, struct.pack("<4H", 4, incoming, 0, 0))
            incoming = None
            result = 1
        elif name == "LinkDuel_Broadcast":
            expect("send", (a, c), (4, 8))
            sent.append(struct.unpack("<2H", cpu.mem_read(b, 4)))
            result = 1
        elif name == "Touch_GetPosition":
            m.store(a, 0)
            m.store(b, 0)
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name in ("func_ov001_021436d4", "func_ov007_02154320", "func_ov007_021555d8", "func_02034b80",
                 "Touch_GetPosition", "Touch_WasReleased", "LinkDuel_HasExpectedPlayers",
                 "LinkDuel_ReceiveAny", "LinkDuel_Broadcast"):
        pc = m.addr[name]
        m.cpu.hook_add(UC_HOOK_CODE, stub, name, begin=pc, end=pc)

    def prepare(marker, timer, selection):
        nonlocal incoming
        sent.clear()
        incoming = None
        m.cpu.mem_write(work, bytes(0x9E8))
        m.cpu.mem_write(dialog, bytes(0x34))
        m.cpu.mem_write(state + 0x4C, bytes(0x38))
        m.cpu.mem_write(setup, bytes(0x7E8))
        m.store(m.selector, 2)
        m.cpu.mem_write(m.addr["gLinkRematchState"], bytes([marker]))
        m.store(work + 0x9DC, 1, 8)
        m.store(work + 0xA8, 1)
        m.store(work + 0x96C, 1, 1)
        m.store(work + 0x980, timer)
        # Start with the two-option prompt already open and interactive.
        m.store(dialog, 1, 1, 0, selection)
        m.store(dialog + 0x18, 8)
        m.store(dialog + 0x20, 2 << 16)

    def tick(buttons=0, reply=None):
        nonlocal incoming
        incoming = reply
        m.cpu.mem_write(setup + 0x54, struct.pack("<H", buttons))
        result = m.call("DuelMenu_Update", work, thumb=False)
        expect("reply consumed", incoming, None)
        expect("exit mode", m.words(work + 0x974, 1), (5,))
        return result

    def finish(selection, remaining=40):
        for _ in range(remaining):
            expect("closing animation", tick(), 0)
        expect("closed", m.words(dialog, 2), (0, 0))
        expect("no early reply", sent, [])
        expect("exit", tick(), selection)
        expect("broadcast", sent, [(4, 1 - selection)])
        expect("local answer", m.words(state + 0x4C, 1), (1 - selection,))

    for marker, limit, selection in ((0, 600, 0), (9, deadline, 1)):
        prepare(marker, 0, 1 - selection)
        for timer in range(1, limit):
            expect("waiting", tick(), 0)
            expect("timer", m.words(work + 0x980, 1), (timer,))
            expect("interactive", m.words(dialog + 0x18, 1), (8,))
        expect("deadline", tick(1, 1), 0)
        expect("timer reset", m.words(work + 0x980, 1), (0,))
        expect("override", m.words(dialog + 0x28, 3), (0, 1 - selection, selection))
        expect("deadline choice", m.words(dialog + 0xC, 1), (selection,))
        expect("closing", m.words(dialog + 0x18, 1), (40,))
        finish(selection)

    prepare(9, deadline - 2, 0)
    expect("early A", tick(1), 0)
    expect("closing at deadline", tick(), 0)
    expect("prior choice preserved", m.words(dialog + 0xC, 1), (0,))

    finish(0, 39)

    prepare(9, deadline - 1, 0)
    expect("remote decline", tick(1, 0), 0)
    expect("notice pending", m.words(work + 0x970, 1), (2,))
    expect("prompt inactive", m.words(work + 0xA8, 1), (0,))
    expect("closed without local input", m.words(dialog + 4, 1), (0,))
    expect("unconsumed override", m.words(dialog + 0x28, 3), (1, 0, 1))
    expect("no local reply", sent, [])

    # No buttons or packets. Expiration itself must start the decline.
    prepare(9, deadline - 1, 0)
    expect("idle timeout", tick(), 0)
    expect("auto-decline", m.words(dialog + 0xC, 1), (1,))
    finish(1)

    # After a local answer, the pulse shares the timer but has no deadline.
    prepare(9, deadline - 1, 0)
    m.store(work + 0xA8, 0)
    m.store(work + 0x96C, 0)
    m.store(dialog + 4, 0)
    expect("waiting for peer", tick(), 0)
    expect("pulse counter", m.words(work + 0x980, 1), (deadline,))
    expect("no auto-answer", m.words(dialog + 0x28, 3), (0, 0, 0))

    def brightness(layer, level):
        for display in (0x04000050, 0x04001050):
            expect("blend registers", struct.unpack("<H2xH", m.cpu.mem_read(display, 6)), (0x80 | layer, level))

    for layer in (1, 2):
        for timer in range(64):
            m.store(work + 0x980, timer)
            m.call("DuelMenu_PulseBrightness", work, 0, layer, thumb=False)
            expect("held timer", m.words(work + 0x980, 1), (timer,))
            brightness(1 << layer, 8 - abs(timer // 4 - 8))
    m.call("DuelMenu_ResetBrightness", work, thumb=False)
    brightness(4, 0)

    for offset, value in ((0x9DC, 0), (0x9E0, 7), (0x998, 1), (0x970, 2), (0x96C, 0), (0xA8, 0)):
        prepare(9, deadline - 1, 0)
        m.store(work + offset, value)
        m.call("DuelMenu_ResetExitMode", work, thumb=False)
        expect(f"timer guard at {offset:#x}", m.words(work + 0x980, 1), (deadline - 1,))
    prepare(9, deadline - 1, 0)
    m.store(setup + 0xBC, 1)
    m.call("DuelMenu_ResetExitMode", work, thumb=False)
    expect("four-player guard", m.words(work + 0x980, 1), (deadline - 1,))
    prepare(9, deadline - 1, 0)
    m.store(m.selector, 1)
    m.call("DuelMenu_ResetExitMode", work, thumb=False)
    expect("other link mode", m.words(work + 0x980, 1), (deadline - 1,))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rematch-ticks", type=int, default=600, help="expected open-marker deadline (60 to 600)")
    args = parser.parse_args()
    if not 60 <= args.rematch_ticks <= 600:
        parser.error("choose a deadline from 60 through 600")
    for root in args.links:
        check_menu(root, args.rematch_ticks)
        print(f"{root} OK: 600 ticks to accept, {args.rematch_ticks} ticks to decline with marker 9")


if __name__ == "__main__":
    main()
