"""Replay the peer list input dispatcher and capture its sound requests."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import ARGS, expect
from check_download_results import cartridge
from check_peer_import import load_overlay
from check_shift import overlays
from check_story_save import ARGUMENT
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

VIEW = ARGUMENT + 0x8000
EVENT = ARGUMENT + 0x4000
CONTEXT = ARGUMENT + 0x4100
SIZE = 0x2100


def check_start(save):
    cpu = save.cpu
    exchange = ARGUMENT + 0x1000
    cpu.mem_write(VIEW, bytes(SIZE))
    save.store(VIEW + 0x2078, exchange)
    save.store(exchange + 4, 1)
    payload = struct.pack("<I", 1) + bytes(range(4, 48))
    cpu.mem_write(save.addr["gPeerProfiles"], payload)
    save.call("PeerList_Init", VIEW, thumb=False)
    cpu.mem_write(VIEW + 0x2088, b"\xa5" * 16)
    expect("begin", save.call("PeerList_BeginEvents", VIEW, thumb=False), 1)
    expect("count", save.word(VIEW + 0x1904), 1)
    expect("head", save.word(VIEW + 0x190C), VIEW + 0x1914)
    expect("profile", cpu.mem_read(VIEW + 0x1914, 48), payload)
    steps = struct.pack("<4I", save.addr["func_ov006_0215f46c"], 0, 0, 0)
    expect("callbacks", cpu.mem_read(VIEW + 0x2088, 16), steps)


def check(root, cue):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        load_overlay(root, table, save, "ov006")
        check_start(save)
        cpu = save.cpu
        calls = []
        routes = {2: "02162fe8", 3: "02162318", 5: "02164664", 6: "02160e7c", 12: "021651d8"}

        def record(cpu, pc, size, name):
            registers = ARGS[:2] if name == "0215f85c" else ARGS
            calls.append((name, *(cpu.reg_read(reg) for reg in registers)))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        for name in ("sound", "0215f85c", *routes.values()):
            target = save.addr["func_02034b80" if name == "sound" else f"func_ov006_{name}"]
            hook = cpu.hook_add(UC_HOOK_CODE, record, name, begin=target, end=target)
            hooks.callback(cpu.hook_del, hook)

        def dispatch(event, phase, writes, expected=(), *, state=1, initial=None, y=0, armed=0):
            label = f"state {state}, event {event}, phase {phase}, y {y}, armed {armed}"
            # Fill unrelated fields with a sentinel except where real row helpers need zeroed inputs.
            view = bytearray(b"\x5a" * SIZE) if initial is None else bytearray(SIZE)
            struct.pack_into("<I", view, 0x1850, state)
            for offset, value in (initial or {}).items():
                struct.pack_into("<I", view, offset, value)
            view[0x2098] = armed
            cpu.mem_write(VIEW, bytes(view))
            save.store(save.addr["gTouch"] + 4, y)
            data = bytes([event, 0xA5, 0xA5, 0xA5])
            cpu.mem_write(EVENT, data)
            cpu.mem_write(CONTEXT, b"\xcc" * 16)
            calls.clear()
            save.call("PeerList_DispatchEvent", VIEW, phase, EVENT, CONTEXT, thumb=False)
            expect(label + " calls", calls, list(expected))
            expect(label + " input", cpu.mem_read(EVENT, 4), data)
            expect(label + " context", cpu.mem_read(CONTEXT, 16), b"\xcc" * 16)
            for offset, value in writes.items():
                if offset in (0x185C, 0x2098):
                    view[offset] = value
                else:
                    struct.pack_into("<I", view, offset, value)
            actual = cpu.mem_read(VIEW, SIZE)
            if actual != view:
                i = next(i for i in range(SIZE) if actual[i] != view[i])
                expect(f"{label} at +{i:#x}", actual[i], view[i])

        def sound(number):
            return [("sound", number, 0xFFFFFFFF, 0, 1)]

        for state, target in routes.items():
            dispatch(9, 1, {}, [(target, VIEW, 1, EVENT, CONTEXT)], state=state)
        for state in (0, 14):
            dispatch(9, 1, {}, state=state)
        dispatch(9, 1, {0x185C: 1, 0x1860: 0, 0x18F0: 9}, sound(cue))
        dispatch(9, 3, {0x1860: 0, 0x18F0: 9})
        dispatch(16, 1, {0x1850: 14, 0x18F0: 16}, sound(75))
        dispatch(16, 3, {0x18F0: 16})
        for event in (17, 255):
            dispatch(event, 1, {0x18F0: event})
        for event in (3, 4):
            dispatch(event, 1, {0x1860: 2, 0x18F0: event}, initial={})
        dispatch(5, 3, {}, initial={0x1904: 2})
        dispatch(5, 3, {0x1860: 2, 0x18F0: 5, 0xD14: 14}, initial={0x1904: 3})

        row = {0x1904: 1}
        tap = {0x2098: 1, 0x1860: 2, 0x18F0: 14}
        for y in (17, 82):
            dispatch(14, 1, {0x2098: 0}, initial=row, y=y, armed=1)
        for y in (18, 81):
            dispatch(14, 1, tap, initial=row, y=y)
        dispatch(14, 1, tap, [("0215f85c", VIEW, 0)], initial=row, y=81, armed=1)
        rows = {0x1904: 2, 0x1894: 2, 0x1898: 2}
        dispatch(14, 1, tap, initial=rows, y=81)
        changed = {**tap, 0x2098: 0, 0x1890: 1}
        dispatch(14, 1, changed, sound(73), initial=rows, y=82, armed=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--event-9-cue", type=int, choices=(73, 74), default=74)
    args = parser.parse_args()
    for root in args.links:
        check(root, args.event_9_cue)
        print(f"{root} OK: peer dispatch, event 9 cue {args.event_9_cue}, event 16, row edges and taps")
