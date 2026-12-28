"""Replay link setup, player ordering and the duel callback in private RAM."""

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
    boundaries = {}
    enabled = None

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def intercept(uc, pc, size, data):
        if pc == addresses["Link_GetMode"]:
            trace.append("mode")
            return
        if pc == addresses["Save_GetVariable"]:
            flag = uc.reg_read(UC_ARM_REG_R0)
            trace.append(flag)
            value = int(flag == enabled)
        elif pc in boundaries:
            name, count = boundaries[pc]
            args = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
            values = [uc.reg_read(reg) for reg in args[:count]]
            if count > 4:
                values.extend(struct.unpack("<II", uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 8)))
            trace.append((name, *values))
            value = {"receive": 8, "send": 1}.get(name, 0)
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
        if end == STOP:
            check(name + " stack", cpu.reg_read(UC_ARM_REG_SP), 0x023F0000)
        return cpu.reg_read(UC_ARM_REG_R0)

    def check_calls(label, expected):
        if trace != expected:
            raise SystemExit(f"{label} calls: {trace}, expected {expected}")

    # Session order need not match transport IDs. Keep both main dispatchers live
    # until the transport-specific send and receive calls.
    slots = (2, 0, 3, 1)
    session = addresses["sOverlaySession"] + 4
    transport = addresses["data_020b69b0"]
    for i, peer in enumerate(slots):
        store(session + 4 * i, peer)
    for slot in (-0x80000000, -1, 0, 1, 2, 3, 0x7FFFFFFF):
        store(setup + 0x464, slot & 0xFFFFFFFF)
        check("first pair", call("LinkDuel_IsFirstPair"), int(slot <= 1))

    for raw, mask, four in product((1, 2), range(16), (0, 1, 2)):
        store(link, raw)
        store(setup + 0xBC, four)
        for i in range(4):
            store(transport + 4 + 4 * i, mask & (1 << i))
        expected_count = 4 if four else 2
        check("participant mask", call("LinkDuel_HasExpectedPlayers"), int(mask.bit_count() == expected_count))

    # Mode 3 treats a missing remote as a one-player session.
    store(link, 3)
    for remote, four in product(range(2), range(2)):
        replies = {addresses["func_02011b38"]: ("remote", remote)}
        store(setup + 0xBC, four)
        check("two-peer session", call("LinkDuel_HasExpectedPlayers"), int(remote and not four))
        check_calls("remote", ["remote"])

    for raw in range(5):
        store(link, raw)
        replies = {addresses["func_0200cef8"]: ("local", 3)}
        boundaries = {
            addresses["Link_SendData"]: ("send", 6),
            addresses["Link_ReceiveData"]: ("receive", 6),
            addresses["func_02011b70"]: ("send", 3),
            addresses["func_02011b78"]: ("receive", 3),
        }
        for player, peer in enumerate((*slots, 4)):
            if player == 4:
                result = call("LinkDuel_ReceiveAny", 4, RESULT, 32)
            else:
                result = call("LinkDuel_ReceiveFromPlayer", player, 4, RESULT, 32)
            expected = []
            if raw in (1, 2):
                expected = ["local", ("receive", transport, 3, peer, 4, RESULT, 32)]
            elif raw == 3:
                expected = [("receive", 4, RESULT, 32)]
            check_calls("receive", expected)
            check("received bytes", result, 8 if expected else 0)

        result = call("LinkDuel_Broadcast", 0x10004, RESULT, 8)
        expected = []
        if raw in (1, 2):
            expected = ["local", ("send", transport, 4, 4, RESULT, 8, 3)]
        elif raw == 3:
            expected = [("send", 0x10004, RESULT, 8)]
        check_calls("broadcast", expected)
        check("send result", result, int(bool(expected)))
    boundaries = {}
    replies = {}

    # Overlay 3 compares card names only on the active side in mode 5.
    targets = {
        0: 0x17EF, 1: 0x18E8, 2: 0x19F0, 3: 0x1954, 4: 0x1C10, 5: 0x1C03,
        6: 0x1CE0, 7: 0x1C6B, 8: 0x1CAE, 9: 0xFA7, 35: 0x184E, 37: 0x157E,
        42: 0x1957, 43: 0x16EC, 45: 0x1905, 46: 0x1AB1, 53: 0x19A3, 54: 0x19A4,
        55: 0x19A5, 56: 0x19EF, 60: 0x162D, 68: 0x188D, 69: 0x17A8,
    }
    for index in (-0x80000000, -1, *range(256), 0x7FFFFFFF):
        check("mode 5 target", call("Duel_GetMode5TargetCid", index), targets.get(index, 0))
    game = addresses["gGameState"]
    counter = addresses["data_ov003_022943f8"] + 0xF8
    handler = "func_ov003_0214c71c"
    store(addresses["data_ov003_02299114"] + 4, 3)
    for mode, index, card, side, hit in (
        (5, 0, 0x17EF, 1, True),
        (5, 9, 0xF09, 1, True),  # Alternate Blue-Eyes artwork.
        (5, 9, 0x17EF, 1, False),
        (5, 10, 0x17EF, 1, False),
        (4, 0, 0x17EF, 1, False),
        (5, 0, 0x17EF, 0, False),
    ):
        store(game + 0xB80, mode)
        store(game + 0xB88, index)
        store(counter, 17)
        # Stop before the unrelated race and attribute counters.
        end = addresses[handler] + 0xD0 if side else STOP
        call(handler, side, card, arm=True, end=end)
        check("mode 5 counter", struct.unpack("<I", cpu.mem_read(counter, 4))[0], 17 + hit)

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
        if name == "DuelSetup_Update":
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
            addresses["Link_GetPlayerCount"]: ("count", count),
        }
        leave = not active or error or count != (4 if four else 2)
        check("leave link duel", call("DuelSetup_ShouldLeaveLinkDuel"), int(leave))
        queries = ["active"]
        if active:
            queries.append("error")
            if not error:
                queries.append("count")
        check_calls("leave", queries)
        check("leave wrapper", call("LinkDuel_ShouldLeave"), int(leave))
        check_calls("leave wrapper", queries)

    store(setup + 0xBC, 1)
    replies[addresses["func_02010170"]] = ("error", 0)
    replies[addresses["Link_GetPlayerCount"]] = ("count", 4)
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
        request(raw, "DuelSetup_Update", accepted)
        calls = [] if mode in (8, 12) else ["mode"]
        if eligible:
            calls += ["active", "error", "count"] if active else ["active"]
        check_calls("early exit", calls + (["mode"] if accepted else []))

    # Keep both row/participant lookups live. Stop at the deck loaders and story handoff.
    boundaries = {
        addresses["DuelSetup_SetPlayer"]: ("player", 1),
        addresses["DuelSetup_SetOpponentFromRow"]: ("opponent", 3),
        addresses["Game_RequestPostDuelTransition"]: ("story", 0),
    }
    replies[addresses["func_0200ff68"]] = ("active", 1)
    replies[addresses["Link_GetPlayerCount"]] = ("count", 2)
    game = addresses["gGameState"]
    effects = addresses["data_020b910c"]
    override = addresses["data_020b4c1c"]
    retry = addresses["gLinkRematchState"]
    options = addresses["data_020b6d90"] + 0x44
    menu = addresses["func_ov007_0214cf58"]
    duel = addresses["func_ov003_0214651c"]
    finish = addresses["func_ov040_0214dc9c"]
    enabled = None

    def prepare(stage, mode=3, phase=0, raw=0):
        cpu.mem_write(setup, bytes(0x7E8))
        cpu.mem_write(context + 0x10, bytes(0x70))
        store(context + 0x74, RESULT)
        store(RESULT, 0x13572468)
        store(setup + 0x80, mode)
        store(setup + 0x84, phase)
        store(setup + 0xA8, stage)
        store(link, raw)
        store(game, 0)
        store(override, 1)
        store(effects + 0x44, 0)
        cpu.mem_write(effects + 0x2E, bytes(2))
        store(retry, 0)
        store(state + 0x20, 0)
        store(state + 0x24, 0)

    def word(address, expected):
        check(f"duel update at {address:#x}", struct.unpack("<I", cpu.mem_read(address, 4))[0],
              expected & 0xFFFFFFFF)

    def update(stage, transition=None, callback=0, result=0, calls=()):
        check("duel update", call("DuelSetup_Update"), result)
        word(setup + 0xA8, stage)
        word(override, 0)
        word(game, callback)
        word(state + 0x20, int(transition is not None))
        word(state + 0x24, transition[2] if transition else 0)
        if transition:
            word(state, transition[0])
            word(state + 4, transition[1])
        actual = [entry for entry in trace if isinstance(entry, tuple)]
        if actual != list(calls):
            raise SystemExit(f"duel handoff: {actual}, expected {calls}")

    prepare(3)
    store(override, 2)
    update(0, (6, 1, destinations[2]))

    for mode, raw, saved, profile in product((3, 8, 9, 10, 11, 12, 13), (0, 1), (0, 17), (0, 1)):
        prepare(0, mode, raw=raw)
        store(game + 0x38, 0x12345678)
        store(setup + 0x460, saved)
        cpu.mem_write(setup + 0x8C, b"\xFF" * 28)
        cpu.mem_write(addresses["gSaveProfile"] + 0xD8, bytes([profile]))
        update(3, (2, -1 if raw or 10 <= mode <= 12 else 4, duel))
        word(setup + 0x460, saved if saved or raw or 8 <= mode <= 12 else 0x5678)
        for offset in range(0x8C, 0xA8, 4):
            word(setup + offset, 0)
        check("profile flag", cpu.mem_read(context + 0x10, 1)[0], 2 * profile)

    for mode, count, selector, special in product((3, 13), (1, 2), (2, 3), (0, 1)):
        prepare(1, mode)
        store(setup + 0x488, count)
        cpu.mem_write(setup + 0x458, bytes([selector]))
        cpu.mem_write(setup + 0x7AA, bytes([special, 0]))
        if mode == 3 and count == 2 and (selector == 2 or special):
            update(2, (7, 5, menu))
        else:
            update(3, (2, 4, duel))

    record = addresses["func_ov003_02148628"]
    for length, mode, raw, timed in product((4, 0xEFB, 0xEFC, 0xEFD), range(1, 6), (0, 1), (0, 1)):
        prepare(3, mode, raw=raw)
        store(context + 0x78, RESULT + length)
        store(setup + 0xB4, timed)
        store(context + 0x68, 0xFFFFFFFF)
        store(context + 0x6C, 0xA5A40001 if raw or timed else 0xA5A50001)
        update(3, callback=record)
        word(setup + 0x84, 18)
        word(RESULT, length if length < 0xEFC else 0)
        timeout = 10800 if mode in (1, 2, 4) else 3600
        word(context + 0x68, timeout if raw or timed else 0)
        word(context + 0x6C, 0xA5A50001 if raw or timed else 0xA5A40001)

    for pending in (0, 1):
        prepare(3, 9, 18)
        store(context + 0x78, RESULT + 8)
        store(RESULT, pending)
        update(3, callback=record if pending else 0, result=1 - pending)
        word(setup + 0x84, 18 if pending else 0)

    for phase in (17, 19):
        prepare(3, phase=phase)
        store(context + 0x78, RESULT + 8)
        store(addresses["data_020b990c"], 0)
        update(3, (7, 46, addresses["ReplayList_Update"]))
        word(setup + 0x84, 0)
        word(addresses["data_020b990c"], 1)
        word(RESULT, 0x13572468)

    for mode, phase in product((10, 11), (4, 9, 11, 6, 7, 12, 13)):
        prepare(3, mode, phase)
        store(options, 0xA05A0001)
        if phase in (4, 9, 11):
            update(0, callback=addresses["DuelSetup_Update"] | 1, calls=(("player", 0), ("player", 1)))
            word(setup + 0x80, 10 if phase == 11 else 11)
            word(setup + 0x84, int(phase == 11))
        else:
            update(0, (7, 40, finish))
        word(options, 0xA15A0001 if phase == 13 else 0xA05A0001)

    # Each pair comes from a ROM row table and its forward lookup at 0x02019CA4.
    for selector, enabled, pairs in (
        (5, None, ((51, 123), (52, 124), (46, 107))),
        (4, None, ((71, 10206), (69, 10205))),
        (4, 0x29D0, ((71, 10206), (69, 10205))),
        (4, 0x29D4, ((76, 209), (77, 210))),
    ):
        for index in range(len(pairs) + 1):
            prepare(3)
            store(setup + 0x8C, index)
            cpu.mem_write(setup + 0x458, bytes([selector]))
            if index < len(pairs):
                row, participant = pairs[index]
                update(1, calls=(("opponent", 1, participant, row),))
                word(setup + 0xDC, participant)
                word(setup + 0xEC, row)
            else:
                update(1, calls=(("story",),))
            word(setup + 0x8C, index + 1)
            word(setup + 0x488, 2)
    enabled = None
    prepare(3, 7)
    cpu.mem_write(setup + 0x7AA, b"\x01\x00")
    store(setup + 0x390, 0xABCD007B)
    update(1, calls=(("opponent", 1, 123, 51),))

    for result in (1, 2):
        prepare(3)
        store(setup + 0xA4, result)
        store(effects + 0x44, 1)
        if result == 1:
            update(0, (7, 42, addresses["func_ov042_0215cfbc"]))
        else:
            update(0, result=1)
        word(effects + 0x44, int(result == 1))

    for mode in (3, 9):
        prepare(3, mode)
        store(setup + 0xA4, 1)
        cpu.mem_write(effects + 0x2E, b"\x01\x00")
        update(0 if mode == 3 else 3, calls=(("story",),))

    prepare(3)
    store(setup + 0xA4, 1)
    store(retry, 1)
    cpu.mem_write(context + 0x11, b"\x02")
    update(10)
    word(retry, 2)
    update(2, (7, 5, menu))

    for index, remaining in product((1, 2), (-1, 0, 1)):
        prepare(3)
        store(setup + 0x8C, index)
        store(setup + 0xB4, 1)
        store(setup + 0xB8, remaining & 0xFFFFFFFF)
        update(4)
        word(setup + 0x8C, index + 1)
        word(setup + 0x80, 2 if index == 2 or remaining <= 0 else 3)
        store(addresses["data_02122994"], 99)
        update(5, (7, 8, addresses["func_ov008_0214d860"]))
        word(addresses["data_02122994"], 0)
    for raw in range(4):
        prepare(5, raw=raw)
        store(setup + 0xB0, 1)
        store(addresses["sOverlaySession"], 99)
        update(1, (6, 1, destinations[raw]) if raw else None)
        word(addresses["sOverlaySession"], 2 if raw == 2 else 99)
    for stage in (6, 7, 8, 9, 11, 0xFFFFFFFF):
        prepare(stage)
        update(stage, result=1)
