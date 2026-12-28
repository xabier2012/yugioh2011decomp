"""Exercise overlay 7's two-player prompt, deadline and reply in linked ARM code."""

import argparse
import struct
from pathlib import Path

from check_adhoc import ARGS, Wireless, expect
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC


def check_menu(root, deadline, blink):
    closing = 8 + blink
    m = Wireless(root)
    m.cpu.mem_map(0x04001000, 0x1000)
    m.cpu.mem_write(m.addr["func_ov007_0214c840"], (root / "build/arm9_ov007.bin").read_bytes())
    work = m.addr["sDuelMenu"]
    dialog = m.addr["sDuelMenuDialog"]
    setup = m.addr["gDuelSetup"]
    state = m.addr["sDuelMessages"]
    sent = []
    touch = None
    saves = []
    record = bytearray([0xA5] * 0x140)
    record[0x5E:0x61] = bytes([254, 255, 1])
    readable = True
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
            sent.append(struct.unpack("<3H", cpu.mem_read(b, 6)))
            result = 1
        elif name in ("Touch_GetPosition", "Touch_GetReleasePosition"):
            x, y = touch or (0, 0)
            m.store(a, x)
            m.store(b, y)
        elif name == "Touch_WasReleased":
            result = int(touch is not None)
        elif name == "Save_CommitProfile":
            saves.append("commit")
        elif name == "Save_ReadDownload":
            expect("read slot", (a, c), (3, 1))
            saves.append("read")
            cpu.mem_write(b, bytes(record))
            result = int(readable)
        elif name == "Save_StoreDownload":
            expect("store slot", (a, c, cpu.reg_read(ARGS[3])), (3, 0, 2))
            saves.append(bytes(cpu.mem_read(b, len(record))))
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name in ("func_ov001_021436d4", "func_ov007_02154320", "DuelDialog_UpdateButtonPalette", "func_02034b80",
                 "Save_CommitProfile", "Save_ReadDownload", "Save_StoreDownload", "Touch_GetReleasePosition",
                 "Touch_GetPosition", "Touch_WasReleased", "LinkDuel_HasExpectedPlayers",
                 "LinkDuel_ReceiveAny", "LinkDuel_Broadcast"):
        pc = m.addr[name]
        m.cpu.hook_add(UC_HOOK_CODE, stub, name, begin=pc, end=pc)

    def prepare(marker, timer, selection):
        nonlocal incoming, touch
        touch = None
        saves.clear()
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
        m.store(dialog, 1, 1, 0, selection, 64)
        m.store(0x04001000, 0xA5A51F00)
        m.store(0x04001010, 0, 0)
        m.store(m.addr["gSaveProfile"] + 0xC4, 0xABCD7654)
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

    def finish(selection, remaining=closing, reply=None):
        for left in range(remaining, 0, -1):
            expect("closing animation", tick(), 0)
            expect("ticks left", m.words(dialog + 0x18, 1), (left - 1,))
            if left > 8:
                expect("blink phase", m.words(dialog, 1), (2 if left == 9 else 1,))
                expect("blink bit", m.words(dialog + 0x20, 1)[0] & 0xFFFF, (left >> 2) & 1)
            elif left > 1:
                scroll = ((64 - 120 * (left - 1) // 8) & 511) << 16
                expect("both layers slide", m.words(0x04001010, 2), (scroll, scroll))
        expect("closed", m.words(dialog, 2), (0, 0))
        expect("hide only BG0 and BG1", m.words(0x04001000, 1), (0xA5A51C00,))
        expect("reset scroll", m.words(0x04001010, 2), (0, 0))
        expect("no early reply", sent, [])
        expect("exit", tick(reply=reply), selection)
        if reply == 0:
            expect("remote veto", m.words(work + 0x970, 1), (2,))
            expect("no broadcast", sent, [])
            return
        expect("broadcast", sent, [(4, 1 - selection, 0x7654)])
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
        expect("closing", m.words(dialog + 0x18, 1), (closing,))
        finish(selection)

    prepare(9, deadline - 2, 0)
    expect("early A", tick(1), 0)
    expect("closing at deadline", tick(), 0)
    expect("prior choice preserved", m.words(dialog + 0xC, 1), (0,))

    finish(0, closing - 1)

    for peer in (0, 1):
        prepare(9, 0, 0)
        expect("local yes", tick(1), 0)
        finish(0, reply=peer)

    prepare(9, 0, 0)
    expect("right", tick(0x10), 0)
    expect("choose no", tick(1), 0)
    finish(1)
    prepare(9, 0, 0)
    expect("cancel", tick(2), 0)
    finish(1, 8)

    for x, y, choice in ((43, 58, 0), (84, 81, 0), (171, 58, 1), (212, 81, 1)):
        prepare(9, 0, 1 - choice)
        touch = (x, y)
        expect("tap", tick(), 0)
        touch = None
        finish(choice)
    for touch_point in ((42, 58), (85, 81), (171, 57), (212, 82), (170, 58), (213, 81)):
        prepare(9, 0, 0)
        touch = touch_point
        expect("miss", tick(), 0)
        expect("still waiting", m.words(dialog + 0x18, 1), (8,))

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

    def update():
        expect("dialog still visible", m.call("DuelDialog_Update", dialog, thumb=False), 0)

    # Single-button notices keep their own timing. Only the release position matters.
    for disabled in (0, 1):
        prepare(9, 0, 0)
        m.store(m.addr["data_020b6a88"], disabled)
        m.store(dialog + 0x20, 1 << 16)
        touch = (107, 58)
        update()
        expect("notice", m.words(dialog + 0x18, 1), (8 if disabled else 40,))

    prepare(9, 0, 0)
    m.store(dialog + 0x1C, 2, 0)
    for phase in (1, 2):
        update()
        expect("timed notice", m.words(dialog, 1), (phase,))

    # Intercept storage and compare the entire record passed back to main.
    for pending, outcome, readable in ((0, 1, True), (4, 0, True), (4, 1, False),
                                       (4, 1, True), (4, 2, True), (4, 3, True)):
        prepare(9, 0, 0)
        m.store(dialog + 0x20, 3 << 16)
        m.store(setup + 0x7E0, pending)
        m.store(setup + 0x790, outcome)
        update()
        expect("save closing", m.words(dialog, 1), (2,))
        expect("request consumed", m.words(setup + 0x7E0, 1), (0,))
        expected = ["commit"]
        if pending and outcome:
            expected.append("read")
            if readable:
                after = record.copy()
                index = 0x5E + outcome - 1
                after[index] = min(after[index] + 1, 255)
                expected.append(bytes(after))
        expect("save calls", saves, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rematch-ticks", type=int, default=600, help="expected open-marker deadline (60 to 600)")
    parser.add_argument("--choice-blink", type=int, default=32, help="expected blink ticks for two-way prompts")
    args = parser.parse_args()
    if not 1 <= args.choice_blink <= 64:
        parser.error("choose a blink duration from 1 through 64")
    if not 60 <= args.rematch_ticks <= 600:
        parser.error("choose a deadline from 60 through 600")
    for root in args.links:
        check_menu(root, args.rematch_ticks, args.choice_blink)
        print(f"{root} OK: 600 ticks to accept, {args.rematch_ticks} ticks to decline with marker 9, "
              f"{args.choice_blink} blink ticks, slide, notices and download counters")


if __name__ == "__main__":
    main()
