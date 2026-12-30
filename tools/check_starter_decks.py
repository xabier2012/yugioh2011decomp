"""Check starter card grants and display names in the linked BYYP code."""

import struct
from collections import Counter

from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

TEXT = 0x02320000
STARTERS = ("deck/rpg001_0_syoki.ydc", "deck/rpg002_0_rd.ydc")


def check_starters(cpu, addr, files, events, expected_deck):
    check_profiles(cpu, addr, files, events, expected_deck, range(8))

    # The original decks share the first card of the second deck. Give it
    # a unique first card and vary duplicate counts across all three sections.
    original = {path: files[path] for path in STARTERS}
    sections = (((4001, 4001, 4002), (), (4001, 4003)), ((4004,), (4001, 4001), (4002, 4002)))
    try:
        for path, groups in zip(STARTERS, sections, strict=True):
            files[path] = original[path][:8] + b"".join(
                struct.pack(f"<{len(cards) + 1}H", len(cards), *cards) for cards in groups
            )
        check_profiles(cpu, addr, files, events, expected_deck, (1,))
    finally:
        files.update(original)


def check_profiles(cpu, addr, files, events, expected_deck, languages):
    """Run Save_InitProfile up to the return from the two starter loads."""
    profile = addr["gSaveProfile"]
    saved = bytes(cpu.mem_read(profile, 0x3338))
    mode = bytes(cpu.mem_read(addr["gSaveMode"], 4))
    database = bytes(cpu.mem_read(addr["sCardDb"], 4))
    cpu.mem_write(addr["gSaveMode"], struct.pack("<I", 1))
    label = b"Starter\0"
    cpu.mem_write(TEXT, label)
    grants = []
    decks = [expected_deck(files[path]) for path in STARTERS]
    counts = [Counter(cid for cid in struct.unpack_from("<90H", deck, 12) if cid) for deck in decks]
    expected = counts[0] | counts[1]

    def observe(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        if name == "Card_FreeAll":
            events.append(name)
            return
        if name == "Card_LoadAll":
            events.append((name, arg))
        elif name == "GameText_Get":
            events.append((name, arg))
            uc.reg_write(UC_ARM_REG_R0, TEXT)
        else:
            check("starter copies", uc.reg_read(UC_ARM_REG_R1), 1)
            grants.append(arg)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("Card_LoadAll", "GameText_Get", "Card_AddCopies", "Card_FreeAll"):
        hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=addr[name], end=addr[name]))
    try:
        for language in languages:
            events.clear()
            grants.clear()
            cpu.mem_write(profile, b"\xA5" * 0x3338)
            cpu.mem_write(profile + 0x2438, struct.pack("<I", language << 8))
            cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
            start = addr["Save_InitProfile"]
            # The initial DP constant can change the length of the caller.
            entry = addr["Save_InitStarterDecks"]
            # Drop the previous translation so Unicorn stops at the entry again.
            cpu.ctl_remove_cache(entry, entry + 2)
            cpu.emu_start(start | 1, entry, count=200000)
            check("starter entry", cpu.reg_read(UC_ARM_REG_PC), entry)
            resume = cpu.reg_read(UC_ARM_REG_LR) & ~1
            cpu.emu_start(entry | 1, resume, count=200000)
            check("starter return", cpu.reg_read(UC_ARM_REG_PC), resume)
            selected = 1 if language == 6 else language
            trace = [("Card_LoadAll", selected)]
            for index, (path, deck) in enumerate(zip(STARTERS, decks, strict=True)):
                trace.extend([path, "free", ("GameText_Get", 41)])
                named = bytearray(0xDC)
                named[0] = selected
                named[1:1 + len(label)] = label
                named[0x18] = index
                named[0x1C:] = deck
                if cpu.mem_read(profile + 0xEC + index * 0xDC, 0xDC) != named:
                    raise SystemExit(f"unexpected starter deck {index} for language {language}")
            if events != trace + ["Card_FreeAll"] or Counter(grants) != expected:
                raise SystemExit(f"starter calls for language {language}: {events}, {len(grants)} grants")
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
        cpu.mem_write(profile, saved)
        cpu.mem_write(addr["gSaveMode"], mode)
        cpu.mem_write(addr["sCardDb"], database)


def check_names(cpu, addr, call):
    """Observe which text bank supplies each participant and team name."""
    trace = []

    def observe(uc, pc, size, name):
        trace.append((name, uc.reg_read(UC_ARM_REG_R0)))
        result = flag if name == "Save_GetVariable" else TEXT
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("GameText_Get", "Card_GetName", "Save_GetVariable"):
        hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=addr[name], end=addr[name]))
    try:
        for index in range(301):
            # Two indices map to participant zero. Fixed RTL decks share row 93.
            row = 0 if index in (1, 277) else 93 if index >= 286 else index
            for flag in (0, 1):
                selected = 70 if flag and row == 108 else row
                text = struct.unpack("<H", cpu.mem_read(addr["gParticipantNameIds"] + 2 * selected, 2))[0]
                card = 113 <= row <= 252 or row in (278, 279) or (253 <= row <= 277 and text >= 1000)
                expected = [("Save_GetVariable", 0x2798)] if row == 108 else []
                expected.append(("Card_GetName" if card else "GameText_Get", text))
                for key in (index, index | 0x80000000):
                    trace.clear()
                    check("participant name", call("DeckList_GetParticipantName", key), TEXT)
                    if trace != expected:
                        raise SystemExit(f"deck {key:#x}, flag {flag}: {trace}, expected {expected}")
        # The original card names all exceed the mixed range's threshold.
        # Low IDs distinguish a fixed card bank from a threshold comparison.
        # Rows 70 and 71 also share a name, so distinguish the flag substitution.
        flag = 1
        for row, selected, text, bank in (
            (113, 113, 999, "Card_GetName"),
            (252, 252, 999, "Card_GetName"),
            (253, 253, 999, "GameText_Get"),
            (253, 253, 1000, "Card_GetName"),
            (108, 70, 1403, "GameText_Get"),
        ):
            pointer = addr["gParticipantNameIds"] + 2 * selected
            original = bytes(cpu.mem_read(pointer, 2))
            try:
                cpu.mem_write(pointer, struct.pack("<H", text))
                trace.clear()
                check("controlled name", call("DeckList_GetParticipantName", row), TEXT)
                expected = [("Save_GetVariable", 0x2798)] if row == 108 else []
                if trace != expected + [(bank, text)]:
                    raise SystemExit(f"controlled row {row}, text {text}: {trace}")
            finally:
                cpu.mem_write(pointer, original)
        for pair in range(49):
            trace.clear()
            check("team name", call("Duelist_GetTeamName", pair), TEXT)
            text = 0x129B + pair
            if pair >= 30:
                text = struct.unpack("<H", cpu.mem_read(addr["gTeamNameIds"] + 2 * (pair - 30), 2))[0]
            if trace != [("GameText_Get", text)]:
                raise SystemExit(f"team {pair}: {trace}, expected text {text}")
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
