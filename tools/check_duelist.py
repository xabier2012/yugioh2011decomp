"""Verify the linked duelist builders inside the deck filename replay."""

import struct

import opponents
from check_shift import check, overlays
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

OUTPUT = 0x02320000
NAME = 0x02321000
STATUS = 0x02322000
STOP = 0x023F8000
GUARD = b"\xA5" * 8
PLAYER_CALLS = (
    ("func_ov006_02158458", 0x24), ("func_ov006_02158500", 0x28),
    ("func_ov006_0215868c", 0x50), ("func_ov006_0215b744", 0x68),
    ("func_ov006_0215cdf4", 0x24), ("func_ov006_0215cfe0", 0x3C),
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

    cpu.hook_del(handle)
    check_player_slots(cpu, addr, load, fixtures)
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
        for offset in (0xF8, 0x154):
            events.clear()
            trace.clear()
            run(addr["func_ov007_0215ad70"] + offset, record, identifier, OUTPUT)
            reads = ["Heap_Alloc", "RomFile_ReadRange", "Heap_Free"] if row else []
            if trace != [*reads, "DeckList_GetName"] or events[-2:] != [path, "free"]:
                raise SystemExit(f"opponent {identifier}, row {row}: {trace}, {events}")
    for handle in hooks:
        cpu.hook_del(handle)
    cpu.mem_write(profile, saved)
    cpu.mem_write(generation, counter)
    cpu.ctl_flush_tb()
