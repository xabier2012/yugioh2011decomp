"""Exercise overlay 3 field lists, mode 7 effects and movement after notification 26."""

import struct

import lz
import nanr
from check_effect_display import animation
from check_phase_display import display_uploads, phase_transfers
from check_shift import check
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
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


def check_field_poll(buttons, invoke):
    """Isolate all field records read by poll 24, including inactive entries."""
    cpu, addr, store = buttons.cpu, buttons.addresses, buttons.store
    field = addr["data_ov003_022963f8"]
    poll = addr["func_ov003_0214b490"]
    status = addr["func_ov003_0214f138"]
    check("empty field", invoke(poll, 24), 0)
    for side in range(2):
        hand = field + 0x610 + 0x144 * side
        slots = field + 0x1B8 * side
        piles = field + 0x370 + 0x150 * side
        records = [hand + 40 * i for i in range(7)]
        records.extend(slots + 40 * i for i in range(11))
        records.extend(piles + 84 * i + delta for i in range(4) for delta in (0, 40))
        for record in records:
            saved = bytes(cpu.mem_read(record, 20))
            cpu.mem_write(record, bytes(5) + b"\xFF")
            store(record + 16, 2)
            check("inactive record", invoke(poll, 24), 0)
            cpu.mem_write(record, b"\x01")
            check("record delay takes priority", invoke(status, record), 1)
            check("delayed record", invoke(poll, 24), 1)
            store(record + 16, 0)
            check("signed movement counter", invoke(status, record), 0xFFFFFFFF)
            check("moving record", invoke(poll, 24), 1)
            cpu.mem_write(record, saved)
        store(hand + 0x12C, 1)
        check("hand delay", invoke(poll, 24), 1)
        store(hand + 0x12C, 0)

    # The field gate precedes the scan. The adjacent status query bypasses it.
    for offset in (0x898, 0x8E8, 0x910):
        store(field + offset, 1)
        check("field gate", invoke(poll, 24), 1)
        check("record scan only", invoke(poll, 23), 0)
        store(field + offset, 0)
    for mode, ticks, busy in ((3, 255, 0), (4, 255, 1), (4, 256, 0)):
        store(field + 0x954, mode)
        store(field + 0x958, ticks)
        check("field mode 4 threshold", invoke(poll, 24), busy)


def check_selection(buttons, invoke):
    """Check slot selection, the selected card's side and the selection pulse."""
    addr, word, store = buttons.addresses, buttons.word, buttons.store
    field = addr["data_ov003_022963f8"]
    profile = addr["data_0212606c"] + 0x438
    flags = word(profile)
    check("field viewer", word(buttons.player) & 1, 0)
    try:
        for side in range(2):
            for shifted in (0, 1):
                store(profile, (flags & ~0x800) | shifted << 11)
                for x in range(256):
                    column = min(4, max(0, (x + 24 * shifted - 46) // 33))
                    slot = invoke(addr["func_ov003_0216b5ac"], field, side, x)
                    check("field touch slot", slot, 9 - column if side else 5 + column)
    finally:
        store(profile, flags)

    pulse = addr["func_ov003_0216b25c"]
    for side in range(2):
        invoke(addr["func_ov003_0216b2b4"], field, side, 2, 1)
        check("packed selection", word(field + 0x8B8) & 0xFFFF, 0x4044 | side)
        check("selection state", word(field + 0x898), 0x60)
        check("selection poll", invoke(addr["func_ov003_0214b490"], 24), 1)
        check("held pulse", invoke(pulse, field), 0)
        # Slot 2 plus subindex 1 selects the 20-byte record for slot 3.
        record = addr["data_ov003_0229ac94"] + 0xB3C * side + 0x34 + 20 * 3
        for flag in (0, 1):
            store(record + 8, flag)
            for card in (0, 0x1DA5, 0x5DA5):
                store(record, card)
                expected = side if not card or (side and not flag) else card >> 14
                check("selected side", invoke(addr["func_ov003_0216b170"], field), expected)

        # The three readers drop the subindex when the sum exceeds slot 10.
        row = addr["data_ov003_0229ac94"] + 0xB3C * side + 0x34
        for slot in (9, 10):
            entry = row + 20 * slot
            store(entry, 0xC000 | (0x1230 + slot))
            store(entry + 4, (0x2300 + slot) << 16)
            store(entry + 8, 0x3400 + slot)
        for subindex, expected in ((0, 9), (1, 10), (2, 9)):
            for name, value in (("0219cae4", 0x1230), ("0219ccbc", 0x2300), ("0219cd08", 0x3400)):
                result = invoke(addr["func_ov003_" + name] | 1, side, 9, subindex)
                check(f"record {name} subindex {subindex}", result, value + expected)
    store(field + 0x898, 4)
    check("disabled pulse", invoke(pulse, field), 0xFFFFFFFF)
    store(field + 0x898, 0)
    for counter in range(64):
        store(field + 0x8A4, counter)
        check("selection pulse", invoke(pulse, field), max(0, 256 - 32 * abs((counter & 31) - 8)))
    store(field + 0x8B8, 0)
    check("no selection", invoke(pulse, field), 0xFFFFFFFF)


def check_field_lists(buttons, files, releases, overlay):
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
                # A timer or a pending move holds poll 24 at step 1.
                invoke(dispatch)
                step(1, 1)
                expect()
                update()
                poll(0)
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

    def poll(busy):
        check("no list timer", word(field + 0x8E8), 0)
        check("field movement poll", invoke(addr["func_ov003_0214b490"], 24), busy)

    def update():
        invoke(addr["func_ov003_0216d624"], field)

    def place(index, cid):
        side, slot, position = CARDS[index]
        selection = side | slot << 1
        entry = field + 0x1B8 * side + 40 * slot
        store(addr["data_ov003_0229c33c"] + 8 * position, 0xDEAD0000 | cid)
        invoke(notify | 1, 29, selection, 0, position)
        expect((29, selection, 0, position), 1)
        check("placement counter", cpu.mem_read(entry + 5, 1)[0], 255)
        check("placement selection", word(entry + 10) & 0xFFFF, selection)
        check("placement card", word(entry + 12), cid)
        poll(1)
        return entry

    def movement(index, records):
        side, slot, position = CARDS[index]
        # The command writes the card back to game slot zero. If the source
        # was already there, the display selection has subindex one.
        target = side | (0 if slot else 0x40)
        destination = field + 0x1B8 * side + (0 if slot else 40)
        row = addr["data_ov003_0229ac94"] + 0xB3C * side + 0x34
        source = place(index, 0x1DA5)
        update()
        poll(0)
        store(row + 20 * slot, records[index])
        submit(0x49, index)
        submit(0x45, index)
        finish(False, index)
        poll(0)
        check("source before step 3", word(row + 20 * slot), records[index])
        check("empty destination", cpu.mem_read(destination, 1)[0], 0)
        writes = []

        def observe_move(uc, access, address, size, value, data):
            if address in (source + 5, destination + 5, source):
                writes.append((address, size, value & 0xFF))

        hook = cpu.hook_add(UC_HOOK_MEM_WRITE, observe_move, begin=field, end=field + 0x36F)
        try:
            invoke(dispatch)
            step(1, 4)
            expect((26, 0x80000 | position, side | slot << 1, target),
                   ("sound", (0x62, 0xFFFFFFFF, 0, 1), 1), 1)
            check("slot zero after transfer", word(row), records[index])
            if slot:
                check("vacated source slot", word(row + 20 * slot), 0)
            check("inactive source", invoke(addr["func_ov003_0214f138"], source), 0)
            check("destination card", word(destination + 12), 0x1DA5)
            check("destination selection", word(destination + 10) & 0xFFFF, target)
            poll(1)
            invoke(dispatch)
            step(0, 4)
            expect()
            poll(1)

            # Start an indexed removal on the other side. The first dispatch
            # must stop at step 1 even though the previous command has ended.
            other = 0 if side else 1
            player, other_slot, _ = CARDS[other]
            other_row = addr["data_ov003_0229ac94"] + 0xB3C * player + 0x34
            store(other_row + 20 * other_slot, records[other])
            submit(0x4A, other)
            submit(0x4B, other, deferred=True)
        finally:
            cpu.hook_del(hook)
        expected = [(source + 5, 1, 8), (destination + 5, 1, 8), (source, 1, 0),
                    (destination + 5, 1, 255), (destination + 5, 1, 0)]
        if writes != expected:
            raise SystemExit(f"field move writes {writes}, expected {expected}")
        xy = ((62, 123), (194, 69), (95, 123))[index]
        if struct.unpack("<hh", cpu.mem_read(destination + 6, 4)) != xy:
            raise SystemExit(f"field move did not reach {xy}")
        check("destination marked", cpu.mem_read(destination + 4, 1)[0], 1)
        check("new list timer", word(field + 0x8E8), 32)
        finish(True, other)
        poll(0)

    def swap_and_turn():
        # Direct notifications isolate both moving records from the command queue.
        first, second = place(0, 0x1DA5), place(1, 0x1234)
        update()
        poll(0)
        invoke(notify | 1, 27, 0, 4, 9)
        expect((27, 0, 4, 9), 1)
        check("swapped card at 4", word(first + 12), 0x1234)
        check("swapped card at 9", word(second + 12), 0x1DA5)
        # Counter 8 holds the original coordinates. Seven interpolated
        # positions follow, then the signed -1 state snaps to the target.
        path = ((62, 69), (62, 69), (71, 76), (80, 83), (88, 90),
                (96, 97), (104, 104), (112, 111), (120, 117), (128, 123))
        counters = (8, 7, 6, 5, 4, 3, 2, 1, -1, 0)
        for tick, (counter, (x, y)) in enumerate(zip(counters, path, strict=True)):
            if tick:
                update()
            poll(int(counter != 0))
            # The cards trade (128, 123) and (62, 69) in opposite directions.
            for entry, dx, dy in ((first, x, y), (second, 190 - x, 192 - y)):
                state = struct.unpack("<bhh", cpu.mem_read(entry + 5, 5))
                if state != (counter, dx, dy):
                    raise SystemExit(f"field swap tick {tick} at {entry:#x}: {state}")
        invoke(notify | 1, 28, 0xC004, 0, 0)
        expect((28, 0xC004, 0, 0), ("sound", (0x63, 0xFFFFFFFF, 0, 1), 0), 1)
        for tick, counter in enumerate(counters):
            if tick:
                update()
            poll(int(counter != 0))
            progress = max(0, tick - 1)
            check("turn counter", cpu.mem_read(first + 5, 1)[0], counter & 255)
            check("turn angle", cpu.mem_read(first + 2, 1)[0], -2 * min(progress, 4) & 31)
            check("turn face", cpu.mem_read(first + 3, 1)[0], progress)

    def notification_controls():
        # A pending selection takes precedence over the supplied source.
        selected = place(0, 0x1DA5)
        source = place(1, 0x1234)
        update()
        pending = addr["data_ov003_02296df8"] + 0x84
        flag = addr["data_ov003_022943f8"] + 0x1CC
        store(pending, 1)
        store(flag, 1)
        store(field + 0x8B8, 0x4004)
        invoke(notify | 1, 26, 0x8000D, 9, 1)
        expect((26, 0x8000D, 9, 1), 1)
        check("cleared selection", cpu.mem_read(selected, 1)[0], 0)
        check("retained source", cpu.mem_read(source, 1)[0], 1)
        check("pending cleared", word(pending), 0)
        check("flag cleared", word(flag), 0)
        poll(0)

        # Without the high-halfword 8, notification 26 starts view 12.
        # Field motion can finish even when the view has not advanced.
        invoke(notify | 1, 26, 13, 9, 1)
        expect((26, 13, 9, 1), ("sound", (0x62, 0xFFFFFFFF, 0, 1), 0), 1)
        for tick, x in enumerate((62, 62, 79, 96, 113, 130, 146, 162, 178, 194)):
            if tick:
                update()
            check("view 12", word(view + 0xC0C), 12)
            check("moving card X", word(field + 0x1B8 + 6) & 0xFFFF, x)
            poll(int(tick < 9))
            check("view poll", invoke(addr["func_ov003_0214b490"], 26), 1)

    start, size, bss = overlay[1:4]
    initial = bytes(cpu.mem_read(start + size, bss))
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

        # Restore the registered file tables and a fresh field before each
        # replay. The absent-card control above leaves a different ID at 13.
        for index in range(len(CARDS)):
            cpu.mem_write(start + size, initial)
            movement(index, records)
        for replay in (swap_and_turn, notification_controls):
            cpu.mem_write(start + size, initial)
            replay()
        for control_case in (check_selection, check_field_poll):
            cpu.mem_write(start + size, initial)
            control_case(buttons, invoke)
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
        cpu.mem_write(start + size, initial)
