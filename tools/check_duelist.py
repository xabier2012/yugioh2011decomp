"""Verify the linked duelist builders inside the deck filename replay."""

import struct

import opponents
from check_shift import check, destination, overlays
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_R8,
    UC_ARM_REG_SP,
)

OUTPUT = 0x02320000
NAME = 0x02321000
STATUS = 0x02322000
STOP = 0x023F8000
GUARD = b"\xA5" * 8
PLAYER_CALLS = (
    ("func_ov006_02158458", 0x24), ("func_ov006_02158500", 0x28),
    ("func_ov006_0215868c", 0x50), ("func_ov006_0215b744", 0x68),
    ("func_ov006_0215cdf4", 0x24), ("Duelist_PrepareLocalPeer", 0x3C),
)


def check_player_slots(cpu, addr, load, fixtures):
    """Call the two slot setters through Thumb BL and ARM BLX with controlled inputs."""
    setup, mode = addr["gDuelSetup"], addr["gSaveProfileMode"]
    profile = addr["gSaveProfile"]
    original = bytes(cpu.mem_read(setup, 0x7E8))
    old_mode = bytes(cpu.mem_read(mode, 4))
    calls = []

    def observe(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        if name == "memcpy":
            calls.append((name, arg, uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2)))
        elif name == "DuelSetup_SetDeck":
            calls.append((name, arg, uc.reg_read(UC_ARM_REG_R1)))
        else:
            calls.append((name, arg))
        if name == "GameText_Get":
            uc.reg_write(UC_ARM_REG_R0, NAME)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("memcpy", "DuelSetup_SetDeck", "Save_SetProfileMode", "DeckList_GetName", "GameText_Get"):
        pc = addr[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc))

    def replay(site, slot, fixture, duel_mode, option, participant, selected, length=0, explicit=None):
        data, player = fixture
        cpu.mem_write(profile, data)
        cpu.mem_write(mode, b"\xA5" * 4)
        expected = bytearray(b"\xCC" * len(original))
        struct.pack_into("<I4xI", expected, 0x80, duel_mode, option)
        struct.pack_into("<i", expected, 0xE8 + 4 * slot, participant)
        cpu.mem_write(setup, bytes(expected))

        def put(base, stride, value):
            offset = base + stride * slot
            expected[offset:offset + len(value)] = value

        put(0xF8, 1, player[16:17])
        put(0xFC, 58, player[17:38].split(b"\0")[0] + b"\0")
        put(0x38C, 4, player[0x34:0x38])
        put(0x39C, 2, player[0x38:0x3A])
        put(0x3A4, 2, player[0x3A:0x3C])
        put(0x3AC, 28, player[0x3C:0x58])
        for i, value in enumerate(player[0x58:0x5C] + player[0x62:0x63]):
            expected[0x41C + 4 * i + slot] = value
        put(0x2DC, 2, player[0x28:0x2A])
        put(0x430, 5, player[0x2A:0x2F])

        deck = explicit
        source = OUTPUT if explicit else 0
        trace = [("memcpy", setup + 0x3AC + 28 * slot, profile + 0x5C, 28)]
        active = 0xA5A5A5A5
        if explicit is None:
            put(0x2E4, 12, player[:12])
            active = selected
            start = 0xEC + 220 * selected
            deck = data[start:start + 220]
            row = participant + int(participant >= 2)
            source = profile + start
        elif deck:
            cpu.mem_write(OUTPUT, deck)
        trace.append(("DuelSetup_SetDeck", slot, source))
        if explicit is None:
            trace.extend([("Save_SetProfileMode", active), ("DeckList_GetName", row)])
        if deck:
            put(0x1E4, 1, deck[:1])
            put(0x2D0, 1, deck[24:25])
            put(0x2D4, 2, deck[22:24])
            put(0x48C, 192, deck[28:])
            label = deck[1:21].split(b"\0")[0]
            put(0x1E8, 58, label.ljust(21, b"\0"))
            if explicit is None:
                if row >= 2:
                    label = bytes(range(65, 65 + length))
                    cpu.mem_write(NAME, label + b"\0")
                    text_id = cpu.mem_read(addr["data_020aa5d8"] + 2 * (row - 1), 2)
                    trace.append(("GameText_Get", int.from_bytes(text_id, "little")))
                put(0x1E8, 58, (label[:54] + b".." if len(label) > 56 else label) + b"\0")

        calls.clear()
        cpu.reg_write(UC_ARM_REG_R0, slot)
        cpu.reg_write(UC_ARM_REG_R1, OUTPUT if explicit else 0)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        stop = (site & ~1) + 4
        cpu.emu_start(site, stop, count=50000)
        check("slot return", cpu.reg_read(UC_ARM_REG_PC), stop)
        check("active deck", int.from_bytes(cpu.mem_read(mode, 4), "little"), active)
        if calls != trace:
            raise SystemExit(f"slot call at {site:#x}: {calls}, expected {trace}")
        if cpu.mem_read(profile, len(data)) != data or (explicit and cpu.mem_read(OUTPUT, 220) != explicit):
            raise SystemExit(f"slot call at {site:#x} changed its source")
        actual = cpu.mem_read(setup, len(expected))
        if actual != expected:
            i = next(i for i, byte in enumerate(expected) if byte != actual[i])
            raise SystemExit(f"slot call at {site:#x}, setup +{i:#x}: "
                             f"got {actual[i]:#x}, expected {expected[i]:#x}")

    # Modes 3 and 4 always use the second deck. Mode 9 also checks setup +0x88.
    story = addr["Story_PrepareDuel"] | 1
    for i, case in enumerate((
        (0, 17, 0, 0), (3, 0, 1, 1), (4, 16, 2, 1, 55),
        (9, 16, 3, 0, 56), (9, 17, 4, 1, 57), (9, 18, 1, 0),
    )):
        replay(story + (0x28A, 0x380, 0x4B8)[i % 3], i % 4, fixtures[i], *case)

    for i, (module, caller, offset) in enumerate((
        ("ov006", "func_ov006_0219295c", 0xF4), ("ov006", "func_ov006_0219c110", 0x11C),
        ("ov008", "func_ov008_0214ea80", 0xB0), ("ov018", "func_ov018_0214d950", 0x3EC),
    )):
        load(module)
        deck = fixtures[i + 1][0][0xEC:0x1C8]
        replay(addr[caller] + offset, i, fixtures[i], 4, 17, 2, None, explicit=deck)
        if module == "ov018":
            replay(addr[caller] + offset, 3, fixtures[0], 3, 0, 1, None, explicit=b"")
    for handle in hooks:
        cpu.hook_del(handle)
    cpu.mem_write(setup, original)
    cpu.mem_write(mode, old_mode)


def check_partner_slots(cpu, addr, load, fixtures, files, stems, events, expected_deck):
    """Run the overlay 21 call and explicit opponent rows with controlled save and text inputs."""
    setup, profile = addr["gDuelSetup"], addr["gSaveProfile"]
    alternate = addr["data_020b910c"] + 0x2E
    original = bytes(cpu.mem_read(setup, 0x7E8))
    old_flag = bytes(cpu.mem_read(alternate, 2))
    load("ov021")
    site = addr["func_ov021_021571e8"] + 0x7CC
    writes, calls = [], []

    def store(uc, access, address, size, value, data):
        if address - setup in (0xBC, 0x7AC):
            writes.append((address - setup, size, value))

    def observe(uc, pc, size, name):
        x, y, z = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        if name == "Save_ReadDownload":
            calls.append((name, x, z))
            uc.mem_write(y, download)
            result = 1
        elif name == "Duelist_GetName":
            calls.append((name, x))
            result = NAME
        elif name == "DeckList_GetName":
            calls.append((name, x))
            result = NAME + 0x100
        elif name == "Save_GetVariable":
            calls.append((name, x))
            result = int(x == flag)
        elif name == "DuelProfile_ReadOpponentStatusByRow":
            calls.append((name, x, y))
            uc.mem_write(z, status)
        elif name == "DuelProfile_ReadOpponentStatus":
            calls.append((name, x))
            uc.mem_write(y, status)
        else:
            calls.append((name, x, y, z))
            return
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = [cpu.hook_add(UC_HOOK_MEM_WRITE, store, begin=setup, end=setup + 0x7E7)]
    for name in ("Save_ReadDownload", "Duelist_GetName", "DeckList_GetName", "Save_GetVariable",
                 "DuelProfile_ReadOpponentStatusByRow", "DuelProfile_ReadOpponentStatus",
                 "DuelSetup_SetOpponentFromRow"):
        pc = addr[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc))

    def replay(slot, selection, *, npc=False, row=None, participant=7, story=0):
        nonlocal flag, download, status

        def put(base, stride, value):
            offset = base + stride * target
            expected[offset:offset + len(value)] = value

        source, player = fixtures[slot]
        data = bytearray(source)
        struct.pack_into("<I", data, 0x2440, 0xABCD0000 | selection)
        cpu.mem_write(profile, bytes(data))
        flag = story
        cpu.mem_write(alternate, struct.pack("<H", bool(flag)))
        expected = bytearray(b"\xCC" * len(original))
        cpu.mem_write(setup, bytes(expected))
        cpu.mem_write(NAME, b"Opponent\0")
        target = slot if row is not None else 2 + (slot & 1)
        trace, changes, reads = [], [], []
        language = (data[0x2439] & 7).to_bytes(1, "little")
        named = b"Opponent".ljust(56, b"\0")
        if row is None:
            struct.pack_into("<I", expected, 0xBC, 1)
            put(0x468, 4, struct.pack("<I", 1))
            if selection & 0x8000:
                other, duelist = fixtures[slot + 1]
                record = bytearray(duelist)
                # The name lookup sees the low halfword. Keep the high bits in the slot.
                struct.pack_into("<I", record, 0x34, 0x92340007 if npc else 0x12340007)
                deck = other[0xEC:0x1C8]
                download = bytes(record) + deck
                trace.append(("Save_ReadDownload", selection & 0x7FFF, 0))
                if npc:
                    trace.append(("Duelist_GetName", 7))
                put(0xF8, 1, language if npc else record[16:17])
                put(0xFC, 58, named if npc else record[17:38].split(b"\0")[0] + b"\0")
                put(0x38C, 4, record[0x34:0x38])
                put(0x39C, 2, record[0x38:0x3A])
                put(0x3A4, 2, record[0x3A:0x3C])
                put(0x3AC, 28, record[0x3C:0x58])
                for i, value in enumerate(record[0x58:0x5C] + record[0x62:0x63]):
                    expected[0x41C + 4 * i + slot] = value
                put(0x2DC, 2, record[0x28:0x2A])
                put(0x430, 5, player[0x2A:0x2F])
                put(0x1E4, 1, deck[:1])
                put(0x1E8, 58, deck[1:21].split(b"\0")[0].ljust(21, b"\0"))
                put(0x2D0, 1, deck[24:25])
                put(0x2D4, 2, deck[22:24])
                put(0x48C, 192, deck[28:])
            else:
                changes.extend([(0x7AC, 4, 1), (0xBC, 4, 0), (0x7AC, 4, 0xCCCCCCCC), (0xBC, 4, 0xCCCCCCCC)])
                participant = {2: 7, 3: 8, 300: 227}[selection] | 0x80000000
                row = 93 if selection == 300 else selection
            changes.append((0xBC, 4, 1))
            start, stop = (site, site + 4) if slot >= 2 else (addr["DuelSetup_SetPartner"] | 1, STOP)
        else:
            start, stop = addr["DuelSetup_SetOpponentFromRow"] | 1, STOP

        if row is not None:
            trace.append(("DuelSetup_SetOpponentFromRow", target, participant, row))
            selector = 0xFF if slot & 1 else 19
            status = struct.pack("<HH6BH", row, 0x2345, selector, 7, 8, 9, 10, 11, 0x4567)
            if row >= 286:
                trace.append(("DuelProfile_ReadOpponentStatusByRow", participant, row))
            else:
                trace.append(("DuelProfile_ReadOpponentStatus", participant))
            trace.append(("Duelist_GetName", participant & 0x7FFFFFFF))
            put(0xF8, 1, language)
            put(0xFC, 58, named)
            if story:
                trace.extend(("Save_GetVariable", f) for f in range(0x2733, story + 1))
                npc_id = (0x4C3, 0x8AC, 0x13A7, 0x2E)[story - 0x2733]
                put(0x38C, 4, struct.pack("<I", npc_id | 0x80000000))
            elif row >= 286:
                put(0x38C, 4, data[0x54:0x58])
                put(0x3A4, 2, data[0x5A:0x5C])
            else:
                put(0x38C, 4, struct.pack("<I", participant | 0x80000000))
                put(0x3A4, 2, bytes(2))
            put(0x39C, 2, bytes(2))
            put(0x42C, 1, bytes(1))
            put(0x3AC, 28, data[0x5C:0x78] if selector == 255 else bytes([selector]) * 28)
            put(0x2DC, 2, status[2:4])
            put(0x430, 5, status[5:10])
            if row not in (280, 281):
                if row < 286:
                    reads.extend(["/bin/deck_fileidx.bin", "free", "/bin/deck_filename.bin", "free"])
                stem = stems[row] if row < 286 else f"RTL{row - 285:03}"
                path = f"deck/{stem}.ydc".lower()
                reads.extend(["exists", path, "free"])
                put(0x48C, 192, expected_deck(files[path]))
            trace.append(("DeckList_GetName", row + int(row >= 2)))
            label = b"T" * (57 if slot & 1 else 56)
            cpu.mem_write(NAME + 0x100, label + b"\0")
            put(0x1E8, 58, (label[:54] + b".." if len(label) > 56 else label) + b"\0")
            put(0x1E4, 1, language)
            put(0x2D4, 2, status[10:12])
            put(0xE8, 4, struct.pack("<I", row))

        events.clear()
        calls.clear()
        writes.clear()
        cpu.reg_write(UC_ARM_REG_R0, slot)
        cpu.reg_write(UC_ARM_REG_R1, participant)
        cpu.reg_write(UC_ARM_REG_R2, row or 0)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        cpu.emu_start(start, stop, count=50000)
        check("partner or opponent return", cpu.reg_read(UC_ARM_REG_PC), stop)
        if calls != trace or writes != changes or events != reads:
            raise SystemExit(f"slot {slot}, row {row}: {calls}, {writes}, {events}, expected {trace}, {changes}, {reads}")
        if cpu.mem_read(profile, len(data)) != data:
            raise SystemExit("partner setup changed the profile")
        actual = cpu.mem_read(setup, len(expected))
        if actual != expected:
            i = next(i for i, byte in enumerate(expected) if byte != actual[i])
            raise SystemExit(f"slot {slot}, row {row}, setup +{i:#x}: got {actual[i]:#x}, expected {expected[i]:#x}")

    flag = 0
    download = status = b""
    for slot in range(4):
        for npc in (False, True):
            replay(slot, 0x8000 | (0, 1, 0xBD, 0x7FFF)[slot], npc=npc)
    for slot, selection in ((2, 2), (3, 3), (2, 300)):
        replay(slot, selection)
    for slot, row in enumerate((0, 1, 280, 281)):
        replay(slot, 0, row=row)
    replay(1, 0, row=286)
    for slot in range(4):
        replay(slot, 0, row=286, story=0x2733 + slot)
    for handle in hooks:
        cpu.hook_del(handle)
    cpu.mem_write(setup, original)
    cpu.mem_write(alternate, old_flag)


def check_slot_transfers(cpu, addr, load, fixtures, copies):
    """Import through overlay 7, then export to the separate buffers in overlay 6."""
    setup, profile = addr["gDuelSetup"], addr["gSaveProfile"]
    generation = addr["sSaveGeneration"]
    saved = bytes(cpu.mem_read(setup, 0x7E8))
    record, deck = OUTPUT + 0x400, OUTPUT + 0x500
    lookups = []

    def npc_name(uc, pc, size, data):
        lookups.append(uc.reg_read(UC_ARM_REG_R0))
        uc.reg_write(UC_ARM_REG_R0, NAME)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def compare(label, address, expected):
        actual = cpu.mem_read(address, len(expected))
        if actual != expected:
            i = next(i for i, value in enumerate(expected) if value != actual[i])
            raise SystemExit(f"{label} +{i:#x}: got {actual[i]:#x}, expected {expected[i]:#x}")

    def run(start, end):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.emu_start(start, end, count=20000)
        check("record transfer return", cpu.reg_read(UC_ARM_REG_PC), end)
        check("record transfer stack", cpu.reg_read(UC_ARM_REG_SP), 0x023F0000)

    def transfer(slot, npc, keep_deck):
        data, player = fixtures[slot]
        cpu.mem_write(profile, data)
        source = bytearray(player + data[0xEC:0x1C8])
        # Distinguish ignored fields, including the record's deck language.
        source[0x0C:0x11] = b"\x76\x54\x32\x10\xFE"
        source[0x26:0x28] = b"\xF1\xF2"
        source[0x2F:0x34] = bytes(range(1, 6))
        source[0x5C:0x62] = b"\x77" * 6
        source[0x63] = 0x91
        struct.pack_into("<I", source, 0x34, 0x92340007 if npc else 0x12340007)
        source[0x64] = slot + 1
        cpu.mem_write(OUTPUT - len(GUARD), GUARD + bytes(source) + GUARD)
        cpu.mem_write(NAME, b"Opponent\0")
        counter = 0xFFFFFFFF if slot == 3 else 0x40506070 + slot
        cpu.mem_write(generation, struct.pack("<I", counter))
        expected = bytearray(b"\xCC" * len(saved))

        def put(base, stride, value):
            offset = base + slot * stride
            expected[offset:offset + len(value)] = value

        put(0x1E8, 58, b"Previous\0")
        cpu.mem_write(setup, bytes(expected))
        name = b"Opponent" if npc else source[17:38].split(b"\0")[0]
        put(0x2E4, 12, source[:12])
        put(0xF8, 1, bytes([data[0x2439] & 7]) if npc else source[16:17])
        put(0xFC, 58, name.ljust(56, b"\0") if npc else name + b"\0")
        put(0x38C, 4, source[0x34:0x38])
        put(0x39C, 2, source[0x38:0x3A])
        put(0x3A4, 2, source[0x3A:0x3C])
        put(0x2DC, 2, source[0x28:0x2A])
        put(0x430, 5, source[0x2A:0x2F])
        if not keep_deck:
            put(0x3AC, 28, source[0x3C:0x58])
            for i, value in enumerate(source[0x58:0x5C] + source[0x62:0x63]):
                expected[0x41C + 4 * i + slot] = value
            put(0x1E4, 1, source[0x64:0x65])
            put(0x1E8, 58, source[0x65:0x79].split(b"\0")[0].ljust(21, b"\0"))
            put(0x2D0, 1, source[0x7C:0x7D])
            put(0x2D4, 2, source[0x7A:0x7C])
            put(0x48C, 192, source[0x80:])

        # Run the branch that supplies either NULL or the deck at record + 0x64.
        load("ov007")
        caller = addr["DuelistList_ApplySelection"]
        cpu.mem_write(addr["data_ov007_02160a68"] + 0x14, struct.pack("<I", keep_deck))
        context = OUTPUT - 0x11C - 0x140
        cpu.mem_write(context + 0x54, struct.pack("<H", 2))
        cpu.mem_write(context + 0x5C, bytes((4, 7)))
        cpu.mem_write(context + 0xEE9E, struct.pack("<H", 1))
        cpu.mem_write(context + 0xEFB8, struct.pack("<H", 1))
        cpu.mem_write(context + 0xEFC0, bytes(4))
        cpu.reg_write(UC_ARM_REG_R0, context)
        cpu.reg_write(UC_ARM_REG_R1, slot)
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        lookups.clear()
        copies.clear()

        def before_label(uc, pc, size, data):
            if uc.reg_read(UC_ARM_REG_R0) == setup + 0x222:
                compare("slot before label", setup, expected)

        copy = addr["memcpy"]
        handle = cpu.hook_add(UC_HOOK_CODE, before_label, begin=copy, end=copy)
        try:
            run(caller, STOP)
        finally:
            cpu.hook_del(handle)
        if lookups != ([7] if npc else []):
            raise SystemExit(f"unexpected participant name lookups {lookups}")
        compare("duelist input", OUTPUT - len(GUARD), GUARD + source + GUARD)
        # The null-deck caller separately copies 57 bytes to the second deck label.
        labels = [args for args in copies if args[0] == setup + 0x222]
        if labels != ([(setup + 0x222, OUTPUT + 0x65, 57)] if keep_deck else []):
            raise SystemExit(f"unexpected deck label copies: {labels}")
        if keep_deck:
            expected[0x222:0x25B] = source[0x65:0x9E]
            expected[0x1E5] = source[0x64]
        compare("imported slot", setup, expected)
        compare("generation before export", generation, struct.pack("<I", counter))

        load("ov006")
        # Overlay 6 stores the two outputs in parallel arrays of four records.
        records = addr["data_ov006_02255978"]
        decks = addr["data_ov006_02255b08"]
        flags = addr["data_ov006_022558c1"]
        indices = addr["data_ov006_022558c8"]
        for base, stride in ((records, 0x64), (decks, 0xDC), (flags, 1), (indices, 4)):
            cpu.mem_write(base, b"\x7D" * (4 * stride))
        for dst, size in ((record, 0x64), (deck, 0xDC)):
            cpu.mem_write(dst - len(GUARD), GUARD + b"\xA3" * size + GUARD)
        cpu.reg_write(UC_ARM_REG_R8, slot)
        cpu.reg_write(UC_ARM_REG_R7, OUTPUT + 0x1000)
        cpu.reg_write(UC_ARM_REG_R6, 0)
        cpu.reg_write(UC_ARM_REG_R5, record)
        cpu.reg_write(UC_ARM_REG_R4, deck)
        caller = addr["func_ov006_02164d18"]
        copies.clear()
        run(caller + 0x64, caller + 0xA4)
        # A longer copy could overwrite option 0 and be hidden by its later assignment.
        selectors = [args for args in copies if args[0] == record + 0x3C]
        if selectors != [(record + 0x3C, setup + 0x3AC + slot * 28, 28)]:
            raise SystemExit(f"unexpected exported selector copies: {selectors}")
        out = bytearray(0x64)
        out[:12] = source[:12]
        struct.pack_into("<I", out, 12, (counter + 1) & 0xFFFFFFFF)
        out[16] = expected[0xF8 + slot]
        out[17:17 + len(name)] = name
        out[0x26] = expected[0x1E4 + slot]
        out[0x28:0x2F] = source[0x28:0x2F]
        out[0x34:0x3C] = source[0x34:0x3C]
        out[0x3C:0x5C] = bytes([0xCC]) * 32 if keep_deck else source[0x3C:0x5C]
        out[0x5C] = 1
        out[0x62] = expected[0x42C + slot]
        # NamedDeck padding belongs to the destination and survives the copy.
        label = 0x1E8 + 58 * slot
        cards = 0x48C + 192 * slot
        named = bytearray([out[0x26]])
        named += expected[label:label + 20].split(b"\0")[0].ljust(21, b"\0")
        named += expected[0x2D4 + 2 * slot:0x2D6 + 2 * slot]
        named += bytes([expected[0x2D0 + slot]]) + b"\xA3" * 3
        named += expected[cards:cards + 192]
        compare("exported duelist", record - len(GUARD), GUARD + out + GUARD)
        compare("exported deck", deck - len(GUARD), GUARD + named + GUARD)
        compare("export generation", generation, out[12:16])
        # The field-by-field record copy skips byte 0x27. The named deck
        # copy includes the three bytes before the card counts.
        out[0x27] = 0x7D
        for base, item in ((records, out), (decks, named), (flags, b"\x01"), (indices, bytes(4))):
            table = bytearray(b"\x7D" * (4 * len(item)))
            table[slot * len(item):(slot + 1) * len(item)] = item
            compare(f"overlay 6 table {base:#x}", base, table)
        compare("slot after export", setup, expected)
        compare("profile after transfers", profile, data)

    pc = addr["Duelist_GetName"]
    hook = cpu.hook_add(UC_HOOK_CODE, npc_name, begin=pc, end=pc)
    try:
        for slot in range(4):
            for npc in (False, True):
                for keep_deck in (False, True):
                    transfer(slot, npc, keep_deck)
    finally:
        cpu.hook_del(hook)
        cpu.mem_write(setup, saved)


def check_duelists(root, cpu, addr, files, stems, tables, events, expected_deck):
    """Supply controlled arguments at the ARM calls and compare the entire Thumb output."""
    profile, generation = addr["gSaveProfile"], addr["sSaveGeneration"]
    with (root / "yugioh2011_eur.nds").open("rb") as rom:
        table = overlays(rom.read(0x200000))

    def load(module):
        cpu.mem_write(table[module][1], (root / f"build/arm9_{module}.bin").read_bytes())
        cpu.ctl_flush_tb()

    def run(start, expected, first=OUTPUT, second=0, *, direct=False):
        # Enter at BLX with arguments already prepared, or call the Thumb builder directly.
        stop = STOP if direct else start + 4
        cpu.mem_write(OUTPUT - len(GUARD), GUARD + b"\xCC" * len(expected) + GUARD)
        cpu.reg_write(UC_ARM_REG_R0, first)
        cpu.reg_write(UC_ARM_REG_R1, second)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        before = cpu.mem_read(profile, 0x3338)
        cpu.emu_start(start, stop, count=50000)
        check("duelist return", cpu.reg_read(UC_ARM_REG_PC), stop)
        if cpu.mem_read(profile, len(before)) != before:
            raise SystemExit(f"duelist call at {start:#x} changed the save profile")
        record = GUARD + expected + GUARD
        actual = cpu.mem_read(OUTPUT - len(GUARD), len(record))
        if actual != record:
            i = next(i for i, byte in enumerate(record) if byte != actual[i])
            raise SystemExit(f"duelist call at {start:#x}, byte {i - len(GUARD):#x}: "
                             f"got {actual[i]:#x}, expected {record[i]:#x}")

    # A 29th selector would be overwritten by the first option before return.
    # Observe the copy length as well as the completed record.
    copies = []

    def observe_copy(uc, pc, size, data):
        copies.append(tuple(uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)))

    load("ov006")
    copy = addr["memcpy"]
    handle = cpu.hook_add(UC_HOOK_CODE, observe_copy, begin=copy, end=copy)
    saved = bytes(cpu.mem_read(profile, 0x3338))
    counter = bytes(cpu.mem_read(generation, 4))
    fixtures = []
    for i, (caller, offset) in enumerate(PLAYER_CALLS):
        data = bytearray((j * 17 + i) & 255 for j in range(0x3338))
        name = (b"", b"Player", b"01234567890123456789")[i % 3] + b"\0"
        data[13:13 + len(name)] = name
        data[0xED:0xF4] = f"Deck {i}\0".encode()
        data[0x1C9:0x1DE] = b"01234567890123456789\0"
        data[0x22:0x27] = bytes((0, 4, 5, 20, 255))
        kind = i % 4
        struct.pack_into("<I", data, 0x94, kind << 11)
        value = (0, 49, 50, 17499, 17500, 0xFFFFFFFF)[i]
        successes = (0, 1, 2, 499, 500, 65535)[i]
        struct.pack_into("<I", data, 0xC4, value)
        struct.pack_into("<H", data, 0x2A6, successes)
        cpu.mem_write(profile, bytes(data))
        cpu.mem_write(generation, struct.pack("<I", 0xFFFFFFFE))
        record = bytearray(100)
        record[:12] = b"\0\x18\0\0" + data[0xA0:0xA4] + bytes(4) if kind == 1 else data[0x88:0x94]
        record[12:16] = b"\xff" * 4
        record[16] = data[12] & 7
        record[17:17 + len(name)] = name
        record[0x26] = data[0xEC]
        record[0x28:0x2A] = data[0xC4:0xC6]
        factor = 150 + min(350, value // 50) + min(250, successes // 2)
        record[0x2A:0x2F] = bytes(max(5, w) * factor // 200 & 255 for w in data[0x22:0x27])
        record[0x2F:0x33] = data[0xDD:0xE1]
        record[0x34:0x58] = data[0x54:0x78]
        record[0x58:0x5C] = data[0x2E:0x2F] + data[0x35:0x38]
        record[0x5C] = 1
        record[0x62] = data[0x3318]
        fixtures.append((bytes(data), bytes(record)))
        copies.clear()
        run(addr[caller] + offset, record)
        record[12:16] = bytes(4)
        run(addr["Duelist_BuildPlayerWithDeck"] | 1, record + data[0xEC:0x1C8], direct=True)
        if copies != [(OUTPUT + 0x3C, profile + 0x5C, 28)] * 2:
            raise SystemExit(f"unexpected player selector copies: {copies}")
        check("generation wrap", int.from_bytes(cpu.mem_read(generation, 4), "little"), 0)

    check_slot_transfers(cpu, addr, load, fixtures, copies)
    cpu.hook_del(handle)
    check_player_slots(cpu, addr, load, fixtures)
    check_partner_slots(cpu, addr, load, fixtures, files, stems, events, expected_deck)
    load("ov007")
    rows = opponents.decode(opponents.STATUS, tables[opponents.STATUS])
    trace = []

    def hook(uc, pc, size, name):
        x, y, z, w = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3))
        trace.append(name)
        result = 0
        if name == "Heap_Alloc":
            check("status allocation", x, 12)
            result = STATUS
        elif name == "RomFile_ReadRange":
            if uc.mem_read(x, 21) != b"/Bin/EnemyStatus.bin\0" or (y, z, w) != (row * 12, 12, STATUS):
                raise SystemExit(f"wrong status read for row {row}")
            uc.mem_write(w, opponents.RECORD.pack(*rows[row]))
            result = 12
        elif name == "Heap_Free":
            check("status release", x, STATUS)
        elif name == "DeckList_GetName":
            check("deck name row", x, row)
            result = NAME
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("Heap_Alloc", "RomFile_ReadRange", "Heap_Free", "DeckList_GetName"):
        pc = addr[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, hook, name, begin=pc, end=pc))
    # The optional download edit moves both calls in the paired-opponent branch.
    sites = []
    for pc in range(addr["DuelistList_ApplySelection"], addr["func_ov007_0215af8c"], 4):
        op = struct.unpack("<I", cpu.mem_read(pc, 4))[0]
        if op & 0xFE000000 == 0xFA000000 and destination("arm_call_thumb", pc, op) == addr["Duelist_BuildOpponentWithDeck"]:
            sites.append(pc)
    check("paired opponent calls", len(sites), 2)
    # Test the original ID for the filename versus the mapped row for status and name.
    for i, (identifier, row, length) in enumerate(((0, 0, 0), (7, 2, 19), (8, 3, 20), (22, 280, 21))):
        cpu.mem_write(profile + 0x2438, struct.pack("<I", 0xFFFFF8FF | (i + 4) << 8))
        name = b"ABCDEFGHIJKLMNOPQRSTU"[:length]
        cpu.mem_write(NAME, name + b"\0")
        record = bytearray(320)
        struct.pack_into("<I", record, 8, identifier)
        struct.pack_into("<I", record, 0x34, identifier | 0x80000000)
        record[0x5C] = 1
        if row:
            status = opponents.RECORD.pack(*rows[row])
            record[0x28:0x2A] = status[2:4]
            record[0x2A:0x2F] = status[5:10]
            record[0x3C:0x58] = bytes([status[4] - 1]) * 28
            record[0x7A:0x7C] = status[10:12]
        record[0x64] = i + 4
        label = name if length <= 20 else name[:18] + b".."
        record[0x65:0x65 + len(label)] = label
        path = f"deck/{stems[identifier]}.ydc".lower()
        record[0x80:] = expected_deck(files[path])
        for site in sites:
            events.clear()
            trace.clear()
            run(site, record, identifier, OUTPUT)
            reads = ["Heap_Alloc", "RomFile_ReadRange", "Heap_Free"] if row else []
            if trace != [*reads, "DeckList_GetName"] or events[-2:] != [path, "free"]:
                raise SystemExit(f"opponent {identifier}, row {row}: {trace}, {events}")
    for handle in hooks:
        cpu.hook_del(handle)
    cpu.mem_write(profile, saved)
    cpu.mem_write(generation, counter)
    cpu.ctl_flush_tb()
