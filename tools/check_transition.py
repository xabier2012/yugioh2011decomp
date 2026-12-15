#!/usr/bin/env python3
"""Exercise the startup dispatcher, callback setters and overlay 16 in Unicorn."""

import argparse
import re
import struct
from pathlib import Path

from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

RETURN = 0x023F8000
STAGES = ("Startup_InitDisplays", "Startup_ShowLogos", "Startup_UpdateLogos")
STUBS = (
    "Heap_Free",
    "func_020165ac",
    "func_02036d28",
    "func_02081610",
    "func_020824e0",
    "func_02051a80",
    "Heap_FreeTransitionGroups",
)


def run(root: Path) -> None:
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss)\s+(\w+)\s",
            symbols,
            re.MULTILINE,
        )
    }
    state = addresses["gOverlayState"]
    current = addresses["gGameState"]
    check("duel setup offset", addresses["gDuelSetup"] - current, 0xB00)
    stage = addresses["gDuelSetup"] + 0x64
    stubs = {addresses[name]: name for name in STUBS}
    events = []
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_map(0x04000000, 0x1000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())

    def load(module: str) -> None:
        start = table[module][1]
        data = (root / f"build/arm9_{module}.bin").read_bytes()
        check(module + " size", len(data), table[module][2])
        cpu.mem_write(start, data)
        # Both modules occupy the same memory. Discard translated blocks too.
        cpu.ctl_remove_cache(start, start + len(data))

    def word(address: int) -> int:
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address: int, value: int) -> None:
        cpu.mem_write(address, struct.pack("<I", value))

    def hook(uc, pc, size, user_data):
        name = stubs.get(pc)
        if name is None:
            return
        result = 1
        if name in STAGES:
            events.append((name,))
            result = advance
        elif name == "Heap_Free":
            events.append(("buffer", uc.reg_read(UC_ARM_REG_R0)))
        elif name == "func_02036d28":
            events.append(("load", uc.reg_read(UC_ARM_REG_R0)))
        elif name == "func_02081610":
            events.append(("unload", uc.reg_read(UC_ARM_REG_R1)))
        elif name == "Heap_FreeTransitionGroups":
            events.append(("free",))
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def call(entry: int) -> None:
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(entry, RETURN, count=20000)
        check(f"return from {entry:#x}", cpu.reg_read(UC_ARM_REG_PC), RETURN)

    def consume(first, second, callback, expected_events):
        check("request", word(state), first)
        check("second request", word(state + 4), second)
        check("pending", word(state + 32), 1)
        check("callback", word(state + 36), addresses[callback])
        call(addresses["Overlay_ApplyTransition"] | 1)
        if events != expected_events:
            raise SystemExit(f"loader events {events}, expected {expected_events}")
        events.clear()
        check("installed callback", word(current), addresses[callback])
        check("stage after callback change", word(stage), 0)
        check("first VBlank callback", word(current + 4), 0)
        check("pending after load", word(state + 32), 0)
        check("callback after load", word(state + 36), 0)
        call(addresses["Overlay_ApplyTransition"] | 1)
        if events:
            raise SystemExit(f"idle transition triggered {events}")

    cpu.hook_add(UC_HOOK_CODE, hook)
    load("ov002")
    entry = word(0x02015FC8)
    check("main callback", entry, addresses["Startup_RunStages"])

    # Test the real IRQ mask writes against memory-backed IE and IME registers.
    setters = (
        "Overlay_SetVBlankCallback",
        "Overlay_SetSecondVBlankCallback",
        "Overlay_SetThirdVBlankCallback",
    )
    store(0x04000208, 1)
    store(0x04000210, 0xA0)
    for i, setter in enumerate(setters, 1):
        cpu.reg_write(UC_ARM_REG_R0, entry + 4 * i)
        call(addresses[setter] | 1)
        check(setter, word(current + 4 * i), entry + 4 * i)
        check("interrupt enable", word(0x04000210), 0xA1)
        check("master interrupt enable", word(0x04000208), 1)

    # Supply stage results without running graphics, file or save operations.
    for i, name in enumerate(STAGES):
        stubs[addresses[name]] = name
        for advance in (0, 1):
            store(current + 0x18, 123)
            call(entry)
            check("dispatcher result", cpu.reg_read(UC_ARM_REG_R0), 0)
            check("startup clear", word(current + 0x18), 0)
            check("stage index", word(stage), i + advance)
            if events != [(name,)]:
                raise SystemExit(f"stage {i} called {events}")
            events.clear()
        del stubs[addresses[name]]

    # Stage 3 releases both display buffers before the null entry at index 4.
    buffers = addresses["data_020b6a28"]
    store(buffers, 0x02380000)
    store(buffers + 4, 0x02381000)
    call(entry)
    if events != [("buffer", 0x02380000), ("buffer", 0x02381000), ("free",)]:
        raise SystemExit(f"unexpected startup cleanup {events}")
    events.clear()
    check("terminal index", word(stage), 4)
    check("pending before terminator", word(state + 32), 0)
    call(entry)
    consume(16, 0xFFFFFFFF, "Overlay16_RequestOverlay31", [("free",), ("load", 16)])
    for i in (2, 3):
        check("remaining VBlank callback", word(current + 4 * i), entry + 4 * i)
    load("ov016")
    call(word(current))
    consume(
        31,
        28,
        "Overlay31_RunThreeStages",
        [("free",), ("unload", 16), ("load", 31), ("load", 28)],
    )
    print(f"{root} OK: 2 -> 16 -> (31, 28), final callback {word(current):#010x}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+", help="BYYP build directories")
    for link in parser.parse_args().links:
        run(link)
