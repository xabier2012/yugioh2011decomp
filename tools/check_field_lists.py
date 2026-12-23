"""Exercise overlay 3 field position lists and their mode 7 animations."""

import struct

import lz
import nanr
from check_effect_display import animation
from check_phase_display import display_uploads, phase_transfers
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

REGISTERS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
# Side, field slot and encoded position. Keep the last distinct from side | slot << 1.
CARDS = ((0, 2, 8), (1, 4, 13), (0, 0, 2))


def check_field_lists(buttons, files, releases):
    """Submit individual commands with an otherwise empty duel and the registered file tables."""
    cpu, addr, word, store = buttons.cpu, buttons.addresses, buttons.word, buttons.store
    command = addr["data_ov003_02299b60"]
    control = addr["data_ov003_0229a360"]
    field = addr["data_ov003_022963f8"]
    view = addr["data_ov003_0229777c"]
    ring = addr["data_ov003_0229aa58"]
    effect = addr["data_ov003_022956c4"]
    notify = addr["func_ov003_0219c99c"]
    dispatch = addr["func_ov003_021c3c3c"] | 1
    events = []

    def invoke(pc, *args):
        for register, value in zip(REGISTERS, args):
            cpu.reg_write(register, value)
        buttons.call(pc, limit=100000)
        return cpu.reg_read(UC_ARM_REG_R0)

    def observe(uc, pc, size, name):
        args = tuple(uc.reg_read(reg) for reg in REGISTERS)
        if name == "notify":
            events.append(args)
            return
        if name == "return":
            events.append(args[0])
            return
        if name == "complete":
            events.append((name, args[0], word(effect + 0xCF0)))
            return
        if name == "asset":
            sp = uc.reg_read(UC_ARM_REG_SP)
            path = bytes(uc.mem_read(word(sp), 40)).split(b"\0")[0].decode("ascii")
            events.append((name, args, path, word(sp + 4)))
            return
        else:
            events.append((name, args, word(view + 0xC1C)))
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def expect(*expected):
        if events != list(expected):
            raise SystemExit(f"field list events {events}, expected {expected}")
        events.clear()

    def counts(active, extent, cursor):
        check("field active count", word(field + 0x8DC), active)
        check("field extent", word(field + 0x8E0), extent)
        check("field cursor", word(field + 0x8E4), cursor)

    def step(active, index):
        check("field command active", word(control + 12), active)
        check("field command step", word(control + 16), index)

    def submit(opcode, index, *, deferred=False):
        side, slot, position = CARDS[index]
        indexed = opcode in (0x4A, 0x4B)
        key = index if indexed else 0
        # 0x49 derives its position from the field record.
        payload = 0 if opcode == 0x49 else position
        cpu.mem_write(command, struct.pack("<4H", opcode | side << 15, slot, key, payload))
        store(control + 12, 1)
        store(control + 16, 0)
        invoke(dispatch)
        if opcode == 0x45 or deferred:
            expect()
            step(1, 1)
            if deferred:
                # Poll 24 holds step 1 until the previous timer expires.
                invoke(addr["func_ov003_0216d624"], field)
                check("field previous timer", word(field + 0x8E8), 0)
            invoke(dispatch)
        kind = {0x49: 42, 0x45: 44, 0x4A: 45, 0x4B: 47}[opcode]
        expect((kind, side, slot, position | key << 16), 1)
        if kind in (42, 45):
            step(0, 0)
        else:
            step(1, 2)
            selection = side | slot << 1
            pair = selection << 16 | selection | 0x4000
            check("field selection", word(field + 0x8B8), pair)
            check("field destination", word(field + 0x8BC) & 0xFFFF, selection | 0x4000)
            check("field view mode", word(view + 0xC0C), 7)
            check("field view variant", word(view + 0xC10), int(indexed))
            check("field view selection", word(view + 0xC20), pair)
            check("field view destination", word(view + 0xC24) & 0xFFFF, 0)
            invoke(dispatch)
            step(1, 2)
            expect()

    def finish(indexed, index, *, extend=False):
        name = "Effect028" if indexed else "Effect027"
        path = "/Duel2D/effect2d/" + name
        trigger = 25 if indexed else 45
        # Both originals end after 33 animation advances. Extend a private copy
        # of Effect027 so that one update per draw also reaches counter 45.
        duration = 45 if extend else 33
        assets = files
        if extend:
            key = path.lower() + ".lznmar"
            sequences, tail = nanr.parse(lz.decompress(files[key]), 1, nanr.NMAR)
            (sequence,) = sequences
            ((ticks, group),) = sequence.frames
            check("field NMAR duration", ticks, 33)
            sequence.frames[0] = (duration, group)
            edited = nanr.pack(sequences, tail, nanr.NMAR)
            assets = {**files, key: lz.compress(edited, files[key][0])}

        base = 0x023B0000
        transfers = list(animation(assets, name, base, 0x15D80, 0x1000))
        transfers.extend(("release", base + delta) for delta in (0, 0x200, 0xA00, 0xC00, 0x2800))
        transfers.extend(phase_transfers(0, files, False, restore_only=True))
        x, y = ((128, 123), (62, 69), (62, 123))[index]
        draws = []

        def draw(uc, pc, size, data):
            renderer, xy, instance = (uc.reg_read(reg) for reg in REGISTERS[:3])
            check("field renderer", renderer, effect + 0xBC4)
            check("field animation", instance, effect + 0xCC)
            check("field effect X", word(xy), x << 12)
            check("field effect Y", word(xy + 4), y << 12)
            draws.append(tick)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        pc = addr["func_ov003_0215f9b8"]
        hook = cpu.hook_add(UC_HOOK_CODE, draw, begin=pc, end=pc)
        try:
            with display_uploads(buttons, releases, transfers, "func_ov003_02164514", []):
                for tick in range(duration + 4):
                    # The normal update visits display, field and view before
                    # the command poll. Only the subsequent draw advances NMAR.
                    remaining = max(32 - tick, 0)
                    check("field list timer", word(field + 0x8E8), remaining)
                    check("field poll 24", invoke(addr["func_ov003_0214b490"], 24), int(remaining > 0))
                    invoke(addr["func_ov003_02168820"], effect)
                    invoke(addr["func_ov003_0216d624"], field)
                    invoke(addr["func_ov003_0218d324"], view)
                    invoke(dispatch)
                    if tick == duration + 3:
                        break
                    step(1, 2)
                    check("field view mode", word(view + 0xC0C), 7)
                    check("field view flag", word(view + 0xCEC), int(tick >= trigger))
                    cleanup = tick == duration + 2
                    check("field view stage", word(view + 0xC18), 2 if cleanup else 1)
                    check("field view counter", word(view + 0xC1C), 1 if cleanup else tick + 1)
                    check("field effect variant", word(buttons.start_state + 4), int(indexed))
                    check("field effect before draw", word(buttons.start_state), 0 if cleanup else 22)
                    invoke(addr["func_ov003_021688dc"], effect)
                    check("field animation active", word(effect + 0xA0), int(tick < duration - 1))
                    check("field effect after draw", word(buttons.start_state), 22 if tick <= duration else 0)
        finally:
            cpu.hook_del(hook)
        if draws != list(range(duration)):
            raise SystemExit(f"{name} unexpected draw ticks {draws}")
        expect(("asset", (effect, effect + 0xA0, 0x15D80, 12), path, 0),
               ("sound", (0x190, 0xFFFFFFFF, 0, 1), 3),
               ("complete", effect + 0xA0, duration - 1))
        check("field view released", word(view + 0xC0C), 0)
        check("field view flag cleared", word(view + 0xCEC), 0)
        if indexed:
            step(0, 2)
        else:
            step(1, 3)

    hooks = []
    try:
        for name, pc in (
            ("notify", notify), ("return", notify + 0x84),
            ("complete", addr["func_ov003_0215f900"]),
            ("asset", addr["func_ov003_02168254"]), ("sound", addr["func_02034b80"]),
        ):
            hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc))
        records = []
        for side, slot, position in CARDS:
            record = 0x1DA5 | (position & 1) << 14 | (position >> 1) << 23
            store(addr["data_ov003_0229ac94"] + 0xB3C * side + 0x34 + 20 * slot, record)
            records.append(record)

        for index in range(3):
            submit(0x49, index)
            counts(index + 1, index + 1, 0xFFFFFFFF)
        submit(0x49, 1)
        counts(3, 3, 0xFFFFFFFF)
        if cpu.mem_read(field + 0x8C8, 6) != struct.pack("<3H", 8, 13, 2):
            raise SystemExit("field duplicate changed the list")
        # Remove the middle entry, then request the absent position with
        # the original and extended animations. Stop at step 3 to reuse the card.
        for extend in (False, False, True):
            submit(0x45, 1)
            counts(2, 2, 0xFFFFFFFF)
            if cpu.mem_read(field + 0x8C8, 6) != struct.pack("<3H", 8, 2, 13):
                raise SystemExit("field swap with the last position failed")
            finish(False, 1, extend=extend)

        state = addr["data_ov003_0229de14"] + 0x78
        store(state, 2)
        check("field reset result", invoke(addr["func_ov003_0225b160"] | 1, 0, 0, 0, 0), 0)
        expect((43, 0, 0, 0), 1)
        check("field reset state", word(state), 0)
        counts(0, 2, 0xFFFFFFFF)

        head = addr["data_ov003_0229a37c"] + 0x6D8
        store(head, 127)
        expected = bytearray(b"\xda" * 256)
        cpu.mem_write(ring, bytes(expected))

        def verify_ring():
            check("field ring head", word(head), 127)
            if cpu.mem_read(ring, 256) != expected:
                raise SystemExit("field ring mismatch")
            if cpu.mem_read(field + 0x8C8, 6) != struct.pack("<3H", 8, 2, 13):
                raise SystemExit("indexed command overwrote the flat list")

        # Start at the highest index, then fill the wrapped range out of order.
        offsets = (254, 0, 2)
        for index in (2, 0, 1):
            submit(0x4A, index)
            check("field saved record", word(addr["data_ov003_02299458"] + 4 * index), records[index])
            struct.pack_into("<H", expected, offsets[index], CARDS[index][2])
            counts(3, 3, 0)
            verify_ring()
        # Direct control for the second reset entry. No producer assumed.
        invoke(notify | 1, 46, 0, 0, 0)
        expect((46, 0, 0, 0), 1)
        counts(0, 3, 0)
        verify_ring()
        submit(0x4A, 2)
        counts(3, 3, 0)
        # Position 13 has left the field since the insert. The command rebuilds
        # its record from the low 14 ID bits in the eight-byte lookup table.
        store(addr["data_ov003_0229ac94"] + 0xB3C + 0x34 + 20 * 4, 0)
        store(addr["data_ov003_0229c33c"] + 8 * 13, 0xDEAD1234)
        records[1] = 0x03005234
        store(field + 0x8E8, 1)
        for index, remaining in ((1, 2), (0, 1), (2, 0)):
            store(addr["data_ov003_02299458"] + 4 * index, 0)
            submit(0x4B, index, deferred=index == 1)
            check("field resolved record", word(addr["data_ov003_02299458"] + 4 * index), records[index])
            counts(remaining, 3 if remaining else 0, index + 1)
            if remaining:
                expected[offsets[index] + 1] |= 0x80
            else:
                for offset in offsets:
                    expected[offset + 1] &= 0x7F
            verify_ring()
            finish(True, index)

        # Continue a stock flat removal through the record change and notification 26.
        record = addr["data_ov003_0229ac94"] + 0xB3C + 0x34 + 20 * 4
        store(record, 0x03005DA5)
        submit(0x49, 1)
        submit(0x45, 1)
        finish(False, 1)
        check("field record before step 3", word(record), 0x03005DA5)
        invoke(dispatch)
        step(1, 4)
        expect((26, 0x8000D, 9, 1), ("sound", (0x62, 0xFFFFFFFF, 0, 1), 1), 1)
        check("field record after step 3", word(record), 0)
        invoke(dispatch)
        step(0, 4)
        expect()
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
