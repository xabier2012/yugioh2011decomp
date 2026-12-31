"""Replay both byte readers and their overlay 31 callers via tools/check_transition.py."""

import struct

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

STOP = 0x023F8000
COMMAND = 0x02360000
BASE = 0x02361000


def check_byte_readers(root, addresses, table):
    """Use a private RAM image so duel setup cannot affect the title tests."""
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(table["ov031"][1], (root / "build/arm9_ov031.bin").read_bytes())

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def call(entry, first, second=0):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        cpu.reg_write(UC_ARM_REG_R0, first)
        cpu.reg_write(UC_ARM_REG_R1, second)
        cpu.emu_start(entry, STOP, count=20000)
        check("reader stop", cpu.reg_read(UC_ARM_REG_PC), STOP)
        return cpu.reg_read(UC_ARM_REG_R0)

    dispatcher = addresses["func_ov031_02165678"]
    state = addresses["data_020b910c"]
    story = addresses["gStorySave"]
    setup = addresses["gDuelSetup"]
    reads = []
    flags = []
    enabled = None
    stop_after_slots = False
    actions = []
    loads = []

    def trace(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        if name.startswith("Bytes_"):
            reads.append((name, arg))
            return
        result = 0
        if name == "Save_GetVariable":
            flags.append(arg)
            if stop_after_slots and arg == 0x29D0:
                uc.reg_write(UC_ARM_REG_PC, STOP)
                return
            result = int(arg == enabled)
        elif name in ("Card_LoadAll", "GameText_Load"):
            loads.append((name, arg))
        elif name == "Save_SetProfileMode":
            actions.append(("profile", arg))
            return
        elif name == "DuelSetup_SetPlayer":
            actions.append(("player", arg))
        elif name == "DuelSetup_SetOpponent":
            actions.append(("map", arg, uc.reg_read(UC_ARM_REG_R1)))
            return
        elif name == "DuelSetup_SetOpponentFromRow":
            actions.append(("deck", arg, uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2)))
        elif name in ("GameText_Get", "Card_GetName"):
            actions.append(("text" if name == "GameText_Get" else "card", arg))
            result = BASE + 0x200
        elif name in ("GameText_Free", "Card_FreeAll"):
            actions.append((name,))
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("Bytes_ReadLE16", "Bytes_ReadLE32", "func_02051aac", "Card_InitFiles",
                 "Card_LoadAll", "GameText_Load", "Save_GetVariable", "Save_SetProfileMode",
                 "DuelSetup_SetPlayer", "DuelSetup_SetOpponent", "DuelSetup_SetOpponentFromRow", "GameText_Get",
                 "Card_GetName", "GameText_Free", "Card_FreeAll"):
        pc = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, trace, name, begin=pc, end=pc)

    for offset in range(4):
        for value in (0, 0xFFFFFFFF, 0x80FF7F01, 0x1234ABCD):
            store(BASE + offset, value)
            for name, mask in (("Bytes_ReadLE16", 0xFFFF), ("Bytes_ReadLE32", 0xFFFFFFFF)):
                check(f"{name} +{offset}", call(addresses[name] | 1, BASE + offset), value & mask)
            check("unchanged input", word(BASE + offset), value)

    vm = addresses["gStoryVmBase"]
    store(vm + 0x28, BASE)
    store(vm + 0x2C, COMMAND)
    for offset in (0, 1, 2, 3):
        check("optional data", call(addresses["StoryVm_ResolveData"], offset), BASE + offset if offset else 0)
        cpu.mem_write(BASE + offset - 1, b"\xAA\x00\x00\xBB")
        call(addresses["StoryVm_WriteHalfword"], BASE + offset, 0xFFFF80FE)
        check("unaligned write and guards", word(BASE + offset - 1), 0xBB80FEAA)
        check("absolute halfword", call(addresses["StoryVm_ReadHalfword"], BASE + offset), 0x80FE)
        check("data halfword", call(addresses["StoryVm_ReadData16"], offset), 0x80FE)
    for pc in (0, 1, 0xFFFF):
        cpu.mem_write(COMMAND + pc, b"\xFE\x80")
        for name, count, value in (("StoryVm_FetchByte", 1, 0xFE), ("StoryVm_FetchHalfword", 2, 0x80FE)):
            store(vm + 0x48, 0xA5A50000 | pc)
            check(name, call(addresses[name], 0), value)
            check("16-bit code cursor", word(vm + 0x48), 0xA5A50000 | ((pc + count) & 0xFFFF))
    store(vm + 0x48, 0)
    store(vm + 0x2C, 0)
    cpu.mem_write(BASE + 0x100, b"Test\0")
    buffer = addresses["data_020b6d90"]
    # Exercise both ends of the table and every intermediate course.
    course_values = (0, 0, 1, 0, 2, 3, 0, 4)
    for index in range(-1, 7):
        name_offset = 0x100 if index & 1 else 0
        store(COMMAND, 4)
        store(COMMAND + 4, name_offset)
        cpu.mem_write(story + 4, b"Keep\0")
        cpu.mem_write(BASE + 4, struct.pack("<4I", index & 0xFFFFFFFF, 0xFEDCBA98, 0x87654321, 0xFEDCBA))
        reads.clear()
        call(dispatcher, 0xA82, COMMAND)
        if reads != [("Bytes_ReadLE32", BASE + n) for n in (8, 16, 12)]:
            raise SystemExit(f"0xA82 word reads {reads}")
        if cpu.mem_read(story + 4, 5) != (b"Test\0" if name_offset else b"Keep\0"):
            raise SystemExit("0xA82 optional name mismatch")
        check("command flags", word(state + 0x2C), 0x10001)
        check("table index", word(buffer), index + 1)
        check("first word", word(buffer + 4), 0xFEDCBA98)
        check("second word", word(buffer + 0x78), 0x87654321)
        scaled = ((0xFEDCBA * 1000 + 9) & 0xFFFFFFFF) * 0x82EA // 0xFA00
        check("scaled third word", word(buffer + 0x18), scaled)
        check("table entry", word(buffer + 0x2AC), course_values[index + 1])

    for mode in range(1, 14):
        for enabled in ([None, *range(0x2733, 0x2737)] if mode == 5 else [None]):
            for pointer in (0, BASE + 0x100):
                flags.clear()
                store(state + 0x2C, 0xFFFFFFFF)
                store(setup + 0xA8, 123)
                store(setup + 0xCC, 456)
                cpu.mem_write(story + 4, b"Keep\0")
                call(addresses[f"Story_SetPostDuelMode{mode}"] | 1, 0, pointer)
                if cpu.mem_read(story + 4, 5) != (b"Test\0" if pointer else b"Keep\0"):
                    raise SystemExit(f"post-duel mode {mode}: optional name mismatch")
                check("post-duel mode", word(state + 0x2C), 0x10000 | mode)
                check("mode reset", word(setup + 0xA8), 0 if mode == 5 else 123)
                value = 5 if enabled in (0x2733, 0x2734) else 8
                check("mode option", word(setup + 0xCC), value if mode == 5 else 456)
                queries = list(range(0x2733, (enabled or 0x2736) + 1)) if mode == 5 else []
                if flags != queries:
                    raise SystemExit(f"post-duel mode {mode}: flag queries {flags}")

    # Commands skip mode 9. Five request an in-memory actor snapshot on exit.
    actors = addresses["data_ov031_021bd348"]
    snapshot = bytearray(0x118)
    for i in range(20):
        xyz = struct.pack("<iii", -i - 1, i + 2, i << 12)
        angle = struct.pack("<H", 0x8001 + i)
        cpu.mem_write(actors + i * 0x3F4, xyz + angle)
        snapshot[12 * i:12 * i + 12] = xyz
        snapshot[0xF0 + 2 * i:0xF2 + 2 * i] = angle
    blank = b"\xCC" * len(snapshot)
    for opcode, mode in enumerate((2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13), 0xA83):
        for offset in (0, 0x100):
            store(COMMAND, 4)
            store(COMMAND + 4, offset)
            store(addresses["gStoryVmStatus"], 1)
            store(addresses["data_ov031_021bca0c"], 0)
            store(state + 0x2C, 0)
            store(setup + 0x7A8, 0x12345678)
            cpu.mem_write(story + 4, b"Keep\0")
            cpu.mem_write(story + 0x26, b"\x25\x00")
            cpu.mem_write(story + 0x390, blank)
            call(dispatcher, opcode, COMMAND)
            label = f"{opcode:#x} name offset {offset:#x}"
            check(label + " selector", word(state + 0x2C), 0x10000 | mode)
            check(label + " suspend", word(addresses["gStoryVmStatus"]), 2)
            check(label + " request", word(addresses["data_ov031_021bca0c"]), 1)
            check(label + " setup", word(setup + 0x7A8), 0x5678 if mode == 5 else 0x12345678)
            used = offset and mode not in (10, 11, 12)
            if cpu.mem_read(story + 4, 5) != (b"Test\0" if used else b"Keep\0"):
                raise SystemExit(label + " return path")
            copied = mode in (2, 3, 4, 6, 7)
            check(label + " variable 1", word(story + 0x26) & 0xFFFF, 2 if copied else 37)
            if cpu.mem_read(story + 0x390, len(blank)) != (snapshot if copied else blank):
                raise SystemExit(label + " actor snapshot")

    # Ordered pair lookups use both halves. Team name selection uses only the low one.
    for index in range(49):
        packed = call(addresses["DuelRecords_GetPackedPair"] | 1, index)
        first, second = packed & 0xFFFF, packed >> 16
        for suffix in ("", "Alt"):
            entry = addresses["DuelRecords_FindPair" + suffix] | 1
            check("ordered pair", call(entry, first, second), index)
            check("reversed pair", call(entry, second, first), 0xFFFFFFFF)
        for deck in (first, second):
            check("name pair", call(addresses["DuelRecords_FindPairByDeck"] | 1, 0xFFFF0000 | deck), index)
            participant = call(addresses["DeckList_GetParticipantId"] | 1, deck)
            check("participant", call(addresses["DuelRecords_GetParticipantId"] | 1, deck), participant)
            check("deck", call(addresses["DuelRecords_GetDeckIndex"] | 1, participant), deck)
    check("unknown pair", call(addresses["DuelRecords_FindPairByDeck"] | 1, 173 << 16), 0xFFFFFFFF)

    # Isolate all four participants before the kind-specific paths overwrite them.
    stop_after_slots = True
    record = BASE + 1
    store(COMMAND, 1)
    store(COMMAND + 4, 0x100)
    profile = addresses["gSaveProfile"]
    cases = ((1, 7, ()), (3, 0, (2,)), (1, 2, (2, 3)), (3, 6, (2, 3)))
    for pattern in range(16):
        mode, kind, slots = cases[pattern % len(cases)]
        language = pattern & 7
        store(profile + 0x2438, 0xA5A5F8FF | (language << 8))
        loads.clear()
        fields = [0x8100 + i for i in range(30)]
        fields[12], fields[19] = mode, 0xF000 | kind
        fields[15:19] = [0xFFFE | ((pattern >> i) & 1) for i in range(4)]
        cpu.mem_write(record, struct.pack("<30H", *fields))
        cpu.mem_write(story + 4, b"Keep\0")
        store(story + 0x36, 0xABCD)
        store(story + 0x54, 0x1234)
        store(setup + 0x798, 0xA5A5A5A5)
        reads.clear()
        check("first flag after participants", call(dispatcher, 0xA81, COMMAND), 0x29D0)
        if loads != [("Card_LoadAll", language), ("GameText_Load", language)]:
            raise SystemExit(f"0xA81 language {language}: loader calls {loads}")
        if cpu.mem_read(story + 4, 5) != b"Test\0":
            raise SystemExit("0xA81 story name mismatch")
        check("command flags", word(state + 0x2C), 0x10000)
        check("mode", word(setup + 0x80), mode)
        check("kind", cpu.mem_read(setup + 0x458, 1)[0], kind)
        check("option bits", word(setup + 0x798), (0xA5A5A5A5 & ~0x1E00) | (pattern << 9))
        for i, dest in ((9, 0x488), (10, 0xB4), (11, 0x460), (13, 0x7C), (14, 0x88),
                        (20, 0x45C), (21, 0xBC), (22, 0xCC)):
            check(f"duel field {i}", word(setup + dest), fields[i])
        for i, src in enumerate((0, *range(23, 30))):
            check(f"command field {src}", word(state + 0x40 + i * 4), fields[src])
        expected = [record + 2 * i for i in (9, 10, 11, 12, *range(14, 23), 13, 0, *range(23, 30))]
        for i in range(4):
            addr = record + 2 + 2 * i
            if i in slots:
                addr = story + (0x54 if mode == 3 else 0x36)
            expected.extend((addr, record + 10 + 2 * i))
            check(f"participant {i}", word(setup + 0xE8 + 4 * i), word(addr) & 0xFFFF)
            check(f"participant field {i}", word(setup + 0x468 + 4 * i), fields[5 + i])
        if reads != [("Bytes_ReadLE16", addr) for addr in expected]:
            raise SystemExit(f"0xA81 halfword reads {reads}")

    # Continue through deck selection and both team names, with deck loading stubbed.
    stop_after_slots = False
    cpu.mem_write(BASE + 0x200, b"Pair\0")
    cpu.mem_write(profile + 0x2448, b"Local\0")
    store(profile + 0x2438, 5 << 8)
    store(profile + 0x243C, 3 << 27)
    store(story + 0x36, 174)
    # Vary the timer flag independently of the two- or four-slot layout.
    for kind, selector, display, ids, text in (
        (0, 3, 1, (2, 21, 22, 300), None),
        (7, 4, 0, (0, 21, 22, 174), None),
        (7, 5, 1, (1, 173, 300, 91), 4763),
        (7, 6, 0, (0, 91, 301, 173), 4756),
        (2, 4, 1, (1, 174, 3, 4), 4763),
    ):
        actions.clear()
        fields[1:5] = ids
        fields[10] = display
        fields[12], fields[13], fields[19], fields[21] = 1, selector, kind, 0
        cpu.mem_write(record, struct.pack("<30H", *fields))
        cpu.mem_write(setup + 0x314, b"!" * 0x42)
        store(setup + 0xB4, 0xFFFFFFFF)
        call(dispatcher, 0xA81, COMMAND)
        check("mode 1 timer display", word(setup + 0xB4), display)
        check("mode 1 timer", word(setup + 0xB8), 144000)
        check("four slots", word(setup + 0xBC), int(kind != 0))
        decks = ids[:2] if not kind else (*ids[:2], 174 if kind == 2 else ids[2], ids[1])
        expected = []
        for slot, deck in enumerate(decks):
            check("selected index", word(setup + 0xE8 + 4 * slot), deck)
            expected.append(("profile", int(selector in (4, 5))))
            if deck <= 1:
                expected.append(("player", slot))
            elif deck < 301:
                participant = {2: 7, 21: 30, 22: 31, 91: 225, 173: 361, 174: 362, 300: 227}[deck]
                check("mapped participant", word(setup + 0xD8 + 4 * slot), participant)
                if deck > 21:
                    expected.append(("map", slot, participant))
                expected.append(("deck", slot, participant, 93 if deck == 300 else deck))
            if text is not None:
                expected.append(("text", text))
        expected.extend([("GameText_Free",), ("Card_FreeAll",)])
        if actions != expected:
            raise SystemExit(f"0xA81 {ids}: deck actions {actions}, expected {expected}")
        if kind:
            if cpu.mem_read(setup + 0x314, 8) != b"\x03\x05Local\0":
                raise SystemExit("0xA81 profile name or languages differ")
            other = b"Pair\0" if text is not None else b"\0"
            if cpu.mem_read(setup + 0x350, len(other)) != other:
                raise SystemExit("0xA81 opponent team name differs")
        elif cpu.mem_read(setup + 0x314, 0x42) != b"!" * 0x42:
            raise SystemExit("0xA81 wrote team names for a two-slot duel")

    def special(mode, kind, deck, flag, expected, selector=4, value=3200):
        nonlocal enabled
        enabled = flag
        flags.clear()
        actions.clear()
        fields[1:5] = 0, deck, 0, 0
        fields[12:15] = mode, selector, value
        fields[19], fields[21], fields[22] = kind, 0, 17
        cpu.mem_write(record, struct.pack("<30H", *fields))
        store(setup + 0x8C, 123)
        store(setup + 0xAC, 456)
        call(dispatcher, 0xA81, COMMAND)
        expected = [*expected, ("GameText_Free",), ("Card_FreeAll",)]
        if actions != expected:
            raise SystemExit(f"0xA81 mode {mode} kind {kind} deck {deck}: {actions}, expected {expected}")

    def opponent(profile_mode, deck, participant):
        return [("profile", profile_mode), ("player", 0), ("map", 1, participant),
                ("deck", 1, participant, deck)]

    # Kind 3 stops at the first set flag even when its deck comparison fails.
    for flag, cases in (
        (0x278B, [(88, 222, 0), (90, 224, 1)]),
        (0x278C, [(91, 225, 0), (92, 226, 1)]),
        (0x278D, [(79, 213, 1), (80, 214, 0)]),
        (0x278E, [(94, 231, 1), (95, 232, 0), (96, 233, 1)]),
        (0x278F, [(75, 208, 0), (76, 209, 1), (77, 210, 1)]),
        (None, [(90, 224, 0)]),
    ):
        for deck, participant, option in cases:
            special(1, 3, deck, flag, opponent(1, deck, participant))
            check("kind 3 option", word(setup + 0x488), option)
            if [f for f in flags if 0x278B <= f <= 0x278F] != list(range(0x278B, (flag or 0x278F) + 1)):
                raise SystemExit(f"0xA81 kind 3 flag order {flags}")

    for kind, flag in ((4, None), (5, None), (0, 0x29D0), (3, 0x29D4)):
        special(1, kind, 91, flag, opponent(int(kind != 5), 91, 225))
        check("effective kind", cpu.mem_read(setup + 0x458, 1)[0], 4 if flag else kind)
        check("kind 4/5 value", word(setup + 0x88), 8000)
        for offset in (0x8C, 0xAC):
            check("kind 4/5 reset", word(setup + offset), 0)

    for mode in (5, 6):
        special(mode, 0, 91, None, [])
        check("unchanged mode", word(setup + 0x80), mode)
        check("unchanged value", word(setup + 0x88), 3200)
    for selector in (3, 4, 5, 6):
        special(7, 0, 91, None, [("player", 0), ("deck", 1, 225, 91),
                                 ("profile", int(selector in (4, 5)))], selector)
        check("restored mode 7 selector", word(setup + 0x7C), selector)
        check("mode 7 value", word(setup + 0x88), 8000)
    for mode, flag in ((8, None), (5, 0x275C), (9, 0x275D), (9, None)):
        effective = 8 if flag else mode
        if effective == 8:
            expected = [("player", 0), ("text", 1420), ("text", 2502)]
        else:
            expected = [("player", 0), ("deck", 1, 300, 278)] + [("text", 2502)] * 4
        special(mode, 0, 91, flag, expected)
        check("special mode", word(setup + 0x80), effective)
        check("special value", word(setup + 0x88), 3200)
        check("special option", word(setup + 0xCC), 5)
        check("special selector", word(setup + 0x7C), 4 if effective == 8 else 1)

    def mode8(alternate, flag, value, expected):
        nonlocal enabled
        # Story_PrepareDuel clears +0x7AA. Exercise the other path at the setter.
        store(setup + 0x7A8, 1 << 16)
        if not alternate:
            special(8, 0, 91, flag, expected, value=value)
            check("story row override", word(setup + 0x7A8), 0)
            return
        enabled = flag
        flags.clear()
        actions.clear()
        call(addresses["DuelSetup_InitStoryMode8"] | 1, value, 37)
        if actions != expected:
            raise SystemExit(f"mode 8 argument {value}: {actions}, expected {expected}")

    # Mode 8 below 10 uses the row setter and remembers the opponent for later.
    for alternate, flag, row, participant in (
        (0, None, 280, 22), (1, None, 278, 300),
        (1, 0x275C, 281, 1220), (1, 0x275D, 280, 22),
    ):
        store(state + 0x18, 0xA5A5FFFF)
        mode8(alternate, flag, 9, [("player", 0), ("deck", 1, participant, row)])
        check("remembered opponent", word(state + 0x18), 0xA5A50000 | participant)
        check("next mode 8 value", word(setup + 0xAC), 10)
        queries = [0x275C] if flag == 0x275C else [0x275C, 0x275D]
        if [f for f in flags if f in (0x275C, 0x275D)] != queries:
            raise SystemExit(f"mode 8 row flags {flags}")

    # At 10 the opponent keeps the deck. Only labels longer than 56 bytes get dots.
    for alternate, row, participant, source in ((0, 280, 22, ("text", 1420)), (1, 278, 300, ("card", 4766))):
        for length in (56, 57):
            cpu.mem_write(BASE + 0x200, b"D" * length + b"\0")
            cpu.mem_write(setup + 0x222, b"!" * 58)
            cpu.mem_write(setup + 0x3C7, b"!" * 30)
            cpu.mem_write(setup + 0x54C, b"!" * 0xC0)
            store(state + 0x18, 0xA5A5FFFF)
            mode8(alternate, None, 10, [("player", 0), source, ("text", 2502)])
            check("mode 8 parameter", word(setup + 0xAC), 37 if alternate else 0)
            check("kept opponent", word(state + 0x18), 0xA5A5FFFF)
            check("mode 8 row", word(setup + 0xEC), row)
            check("mode 8 appearance", word(setup + 0x390), participant | 0x80000000)
            for offset in (0xF9, 0x1E5):
                check("mode 8 language", cpu.mem_read(setup + offset, 1)[0], 5)
            label = b"D" * 56 if length == 56 else b"D" * 54 + b".."
            if cpu.mem_read(setup + 0x222, 58) != label + b"\0!":
                raise SystemExit(f"mode 8 deck label length {length}")
            if cpu.mem_read(setup + 0x3C7, 30) != b"!" + b"\xAF" * 28 + b"!":
                raise SystemExit("mode 8 selector range")
            if cpu.mem_read(setup + 0x54C, 0xC0) != b"!" * 0xC0:
                raise SystemExit("mode 8 changed the opponent deck")

    cpu.mem_write(BASE + 0x200, b"Pair\0")
    for value in (14, 15, 16, 25, 26, 27):
        paired = value in (15, 26)
        expected = [("player", 0), ("deck", 1, 300, 278)]
        if paired:
            expected.extend([("deck", 2, 202, 64), ("deck", 3, 1388, 279)])
        for offset in (0x1E4, 0x314):
            cpu.mem_write(setup + offset, b"!!")
        for offset in (0x1E8, 0x222, 0x316, 0x350):
            cpu.mem_write(setup + offset, b"!" * 6)
        special(9, 0, 91, None, expected + [("text", 2502)] * 4, value=value)
        check("mode 9 extra slots", word(setup + 0xBC), int(paired))
        check("mode 9 argument", word(setup + 0x88), value)
        for offset in (0x1E4, 0x314):
            if cpu.mem_read(setup + offset, 2) != b"\x05\x05":
                raise SystemExit(f"mode 9 languages at +{offset:#x}")
        for offset in (0x1E8, 0x222, 0x316, 0x350):
            if cpu.mem_read(setup + offset, 6) != b"Pair\0!":
                raise SystemExit(f"mode 9 label at +{offset:#x}")
