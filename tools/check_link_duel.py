"""Replay link setup, player ordering and the early duel exit in private RAM."""

import struct
from itertools import product

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

STOP = 0x023F8000
RESULT = 0x02360000
FLAGS = (0x2733, 0x2734, 0x2735)


def check_link_duel(root, addresses, table):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(table["ov003"][1], (root / "build/arm9_ov003.bin").read_bytes())
    setup = addresses["gDuelSetup"]
    link = addresses["data_020b4bf0"]
    state = addresses["gOverlayState"]
    previous = addresses["gOverlayContext"] + 4
    context = addresses["data_020b988c"]
    destinations = {
        1: addresses["func_ov006_02151fb8"],
        2: addresses["func_ov006_021a369c"],
        3: addresses["func_ov006_02152150"],
    }
    trace = []
    replies = {}
    enabled = None

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def intercept(uc, pc, size, data):
        if pc == addresses["Link_GetMode"]:
            trace.append("mode")
            return
        if pc == addresses["func_0201b36c"]:
            flag = uc.reg_read(UC_ARM_REG_R0)
            trace.append(flag)
            value = int(flag == enabled)
        elif pc in replies:
            name, value = replies[pc]
            trace.append(name)
        else:
            return
        uc.reg_write(UC_ARM_REG_R0, value)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    cpu.hook_add(UC_HOOK_CODE, intercept)

    def call(name, *args, arm=False, end=STOP):
        trace.clear()
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            cpu.reg_write(reg, value)
        cpu.emu_start(addresses[name] | int(not arm), end, count=1000)
        check(name + " exit", cpu.reg_read(UC_ARM_REG_PC), end)
        return cpu.reg_read(UC_ARM_REG_R0)

    def check_calls(label, expected):
        if trace != expected:
            raise SystemExit(f"{label} calls: {trace}, expected {expected}")

    # Compare every byte, including the three bytes following the byte store at +458.
    seed = bytes((i % 251) + 1 for i in range(0x7E8))

    def initialize(name, args, fields, reads_mode=False):
        cpu.mem_write(setup, seed)
        expected = bytearray(seed)
        reset = dict.fromkeys((0x84, 0xA8, 0xB4, 0xBC, 0xC0, 0x454, 0x460, 0x464, 0x468, 0x78C), 0)
        reset.update({0xB8: -1, 0x46C: 1})
        expected[0x458] = 0
        flags = list(FLAGS)
        if enabled is None:
            reset[0x488] = 2
        else:
            flags = flags[:flags.index(enabled) + 1]
        for offset, value in (reset | fields).items():
            struct.pack_into("<i", expected, offset, value)
        call(name, *args)
        label = f"{name}{args} flag={enabled}"
        check_calls(label, flags + (["mode"] if reads_mode else []))
        actual = cpu.mem_read(setup, len(seed))
        for i, (got, want) in enumerate(zip(actual, expected)):
            if got != want:
                check(f"{label} setup+{i:#x}", got, want)

    for enabled, option in product((None, *FLAGS), (0, 1, 0x80000000)):
        initialize("DuelSetup_InitMode0Slots", (option,),
                   {0x7C: 0, 0x80: 0, 0x454: int(bool(option)), 0x468: 1})

    enabled = None
    for count, mode, raw in product((2, 4), (1, 3, 4), range(5)):
        store(link, raw)
        for slot in range(count):
            args = (slot, mode, 4, 0x12345678)
            fields = {0x7C: args[2], 0x80: mode, 0xB4: 1, 0x460: args[3], 0x464: slot}
            for i in range(count):
                fields[0x468 + 4 * i] = 0 if i == slot else 2
            if count == 2:
                timed = mode in (1, 4)
                fields[0xB8] = 144000 if timed else (54000 if raw == 3 else -1)
                initialize("DuelSetup_InitLinkPair", args, fields, reads_mode=not timed)
            else:
                fields[0xBC] = 1
                initialize("DuelSetup_InitLinkFour", args, fields)

            for row in (0, 1, 2, 3, 4, 0xFFFFFFFF):
                actual = call("func_ov003_021457f4", row, arm=True)
                check(f"slot {slot} row {row}", actual, row ^ (slot & 1) if row < 4 else row)

    def request(raw, name, accepted):
        store(link, raw)
        sites = (state, state + 4, state + 0x20, state + 0x24, previous)
        before = (5, 9, 0, 0x12345678, 7)
        for site, value in zip(sites, before):
            store(site, value)
        if name == "func_02019358":
            # Stop bypasses just before the next, independent branch.
            result = call(name, end=STOP if accepted else addresses[name] + 0x42)
            if accepted:
                check("early return", result, 0)
            check("exit marker", struct.unpack("<I", cpu.mem_read(setup + 0xA8, 4))[0],
                  0 if accepted else 7)
        else:
            call(name)
        expected = (6, 1, 1, destinations[raw], 5) if accepted else before
        for site, value in zip(sites, expected):
            check(f"{name} link {raw} at {site:#x}", struct.unpack("<I", cpu.mem_read(site, 4))[0], value)

    for raw in range(5):
        request(raw, "DuelSetup_RequestLinkReturn", raw in destinations)
        check_calls("return", ["mode"])

    # Run the actual participant check, substituting only its external count and two predicates.
    for four, active, error, count in product(range(2), range(2), range(2), range(1, 6)):
        store(setup + 0xBC, four)
        replies = {
            addresses["func_0200ff68"]: ("active", active),
            addresses["func_02010170"]: ("error", error),
            addresses["func_0200ffdc"]: ("count", count),
        }
        leave = not active or error or count != (4 if four else 2)
        check("leave link duel", call("DuelSetup_ShouldLeaveLinkDuel"), int(leave))
        queries = ["active"]
        if active:
            queries.append("error")
            if not error:
                queries.append("count")
        check_calls("leave", queries)

    store(setup + 0xBC, 1)
    replies[addresses["func_02010170"]] = ("error", 0)
    replies[addresses["func_0200ffdc"]] = ("count", 4)
    cases = product((3, 8, 12), range(5), range(2), (17, 18), range(2), range(2))
    for mode, raw, busy, phase, result, active in cases:
        store(setup + 0x80, mode)
        store(setup + 0x84, phase)
        store(setup + 0xA8, 7)
        store(context + 0x78, busy)
        store(context + 0x74, RESULT)
        store(RESULT, result)
        replies[addresses["func_0200ff68"]] = ("active", active)
        eligible = mode not in (8, 12) and raw in destinations
        accepted = eligible and not active and not (busy and phase == 18 and result)
        request(raw, "func_02019358", accepted)
        calls = [] if mode in (8, 12) else ["mode"]
        if eligible:
            calls += ["active", "error", "count"] if active else ["active"]
        check_calls("early exit", calls + (["mode"] if accepted else []))
