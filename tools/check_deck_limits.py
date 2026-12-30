"""Run the deck checks and their overlay 6 callers with BYYP card records."""

import struct

import pac
from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_R8,
    UC_ARM_REG_R9,
    UC_ARM_REG_SP,
)

FILES, IDS, PROPS = 0x02300000, 0x02310000, 0x02320000
LIST, DECK, STOP = 0x02340000, 0x02350000, 0x023F8000
FORBIDDEN, LIMITED, SEMI, TOKEN = 0x1DB1, 0x1A80, 0x19D5, 0x0F3C


def bind_default_limits(save, archives, cards):
    """Supply card records and the cached September 2010 list to linked deck checks."""
    limits = dict(pac.parse_pac(archives["Data_arc_pac/bin.pac"]))["limit201009.bin"]
    files, ids, props = 0x02300000, 0x02310000, 0x02340000
    save.store(save.addr["sCardDb"] + 0x10, files)
    save.store(files + 0x38, props)
    save.store(files + 0x3C, ids)
    save.cpu.mem_write(ids, cards["card_intid.bin"])
    save.cpu.mem_write(props, cards["card_prop.bin"])
    # The default list has cache key (0, 0) and code 0x100 after loading.
    cache = bytearray(0x284)
    cache[:len(limits)] = limits
    struct.pack_into("<H", cache, 4, 0x100)
    save.cpu.mem_write(save.addr["sLimitCache"], bytes(cache))


def deck(size=40, main=(), extra=(), side=()):
    """Fill unused main slots with distinct, unrestricted CIDs."""
    data = bytearray(0xC0)
    struct.pack_into("<III", data, 0, size, len(side), len(extra))
    filler = tuple(range(0x1000, 0x1000 + min(size, 60) - len(main)))
    for offset, entries in ((12, main + filler), (0x84, side[:15]), (0xA2, extra[:15])):
        struct.pack_into(f"<{len(entries)}H", data, offset, *entries)
    return bytes(data)


def check_deck_limits(root, addresses, table, cards, limits):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(table["ov006"][1], (root / "build/arm9_ov006.bin").read_bytes())
    profile = addresses["gSaveProfile"]
    cache = addresses["sLimitCache"]
    calls = []

    def store(site, value):
        cpu.mem_write(site, struct.pack("<I", value))

    store(addresses["sCardDb"] + 0x10, FILES)
    store(FILES + 0x38, PROPS)
    store(FILES + 0x3C, IDS)
    cpu.mem_write(IDS, cards["card_intid.bin"])
    cpu.mem_write(PROPS, cards["card_prop.bin"])
    # The loader copies 0x88 bytes past the last entry. Pad only the private buffer.
    cpu.mem_write(LIST, limits + bytes(0x88))

    def observe(uc, pc, size, name):
        a, b = uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)
        if name == "Deck_CheckLimits":
            calls.append((a, b))
            return
        if name == "File_Load":
            path = b"Bin/limit201009.bin\0"
            if uc.mem_read(a, len(path)) != path or (b, uc.reg_read(UC_ARM_REG_R2)) != (4, 0):
                raise SystemExit("unexpected deck limit file request")
            uc.reg_write(UC_ARM_REG_R0, LIST)
        else:
            check("release limit list", a, LIST)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("File_Load", "Heap_Free", "Deck_CheckLimits"):
        pc = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)

    def run(start, end):
        calls.clear()
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        cpu.emu_start(start, end, count=5000000)
        check("deck check exit", cpu.reg_read(UC_ARM_REG_PC), end)
        check("deck check stack", cpu.reg_read(UC_ARM_REG_SP), 0x023F0000)

    def verify(label, valid, data, selection=0):
        cpu.mem_write(DECK, data)
        cpu.reg_write(UC_ARM_REG_R0, DECK)
        cpu.reg_write(UC_ARM_REG_R1, selection)
        run(addresses["Deck_CheckLimits"] | 1, STOP)
        check(label, cpu.reg_read(UC_ARM_REG_R0), valid)
        if cpu.mem_read(DECK, len(data)) != data:
            raise SystemExit(f"{label} changed the deck")

    run(addresses["LimitList_ResetCache"] | 1, STOP)
    for count in (39, 40, 60, 61):
        verify(f"main count {count}", count in (40, 60), deck(count))
    for section in ("main", "extra", "side"):
        def sample(*cids, section=section):
            return deck(**{section: cids})

        if section != "main":
            for count in (15, 16):
                verify(f"{section} count {count}", count == 15, sample(*range(0x1040, 0x1040 + count)))
        verify(f"{section} token", False, sample(TOKEN), 4)
        verify(f"{section} forbidden", False, sample(FORBIDDEN))
        verify(f"{section} exception", True, sample(FORBIDDEN), 4)
        verify(f"{section} twice", False, sample(FORBIDDEN, FORBIDDEN), 4)
        verify(f"{section} listed", False, sample(LIMITED), 2)
        for cid, copies in ((LIMITED, 1), (SEMI, 2), (0x0FA7, 3)):
            verify(f"{section} at limit", True, sample(*([cid] * copies)))
            verify(f"{section} over limit", False, sample(*([cid] * (copies + 1))))
    verify("separate main and extra", True, deck(main=(LIMITED,), extra=(LIMITED,)))
    verify("side includes main", False, deck(main=(LIMITED,), side=(LIMITED,)))
    verify("side includes extra", False, deck(extra=(LIMITED,), side=(LIMITED,)))
    verify("all three sections", False, deck(main=(SEMI,), extra=(SEMI,), side=(SEMI,)))
    verify("alternate artwork", False, deck(main=(0xFA7, 0xED8, 0xED9), side=(0xEDA,)))
    verify("same-name ring", False, deck(extra=(0xFE4, 0x1477), side=(0x182A, 0x182B)))
    verify("shared exception", False, deck(main=(FORBIDDEN,), extra=(0x16EC,)), 4)
    verify("exception spent before side", False, deck(extra=(FORBIDDEN,), side=(0x16EC,)), 4)

    # A saved slot already in the cache can be checked without cartridge access.
    def cache_saved_list():
        store(profile + 0x23B8, 1 << 2)
        cpu.mem_write(cache, struct.pack("<5H", 1, 0, 0, 0, LIMITED))
        cpu.mem_write(cache + 0x280, struct.pack("<HH", 1, 2))

    cache_saved_list()
    valid, invalid = deck(), deck(39)
    listed = deck(main=(LIMITED,))
    verify("saved prohibition", False, listed, 5)
    verify("built-in limit", True, listed, 0)

    # The profile path sets bit 3 on failure and preserves earlier error bits.
    # Set the high bit of the index to check truncation of the packed byte.
    caller = addresses["func_ov006_021883c4"]
    for index, selection, data, valid_deck in (
        (0, 0, listed, True), (1, 2, listed, False),
        (0, 4, deck(main=(FORBIDDEN,)), True), (1, 5, listed, False),
    ):
        if selection == 5:
            cache_saved_list()
        store(profile + 0x23F4, selection & 1)
        cpu.mem_write(addresses["gLimitSelection"] + 0x19, bytes([(selection >> 1) | 0x80]))
        site = profile + 0x108 + index * 0xDC
        cpu.mem_write(site, data)
        cpu.reg_write(UC_ARM_REG_R0, index)
        cpu.reg_write(UC_ARM_REG_R5, 0x10)
        run(caller + 0x118, caller + 0x140)
        if calls != [(site, selection)]:
            raise SystemExit(f"profile deck {index}, selection {selection}: {calls}")
        check("profile deck flags", cpu.reg_read(UC_ARM_REG_R5), 0x10 if valid_deck else 0x18)

    # Enter the paired checks after the preceding deck tests. Both paths use
    # the selection byte at player index zero and skip missing saved lists.
    choice = addresses["gGameState"] + 0x1C0C
    for name, start, fail, passed, registers in (
        ("func_ov006_021574e4", 0x790, 0x7B4, 0x828, (UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8)),
        ("func_ov006_0215a350", 0x56C, 0x04C, 0x5FC, (UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R9)),
    ):
        base = addresses[name]
        for selection, first, second, count, ok in (
            (0, valid, valid, 2, True), (0, invalid, valid, 1, False), (2, valid, listed, 2, False),
            (3, invalid, invalid, 0, True), (5, valid, valid, 2, True),
            (5, listed, valid, 1, False), (5, valid, listed, 2, False),
        ):
            if selection == 5:
                cache_saved_list()
            cpu.mem_write(choice, bytes([selection]))
            cpu.mem_write(DECK + 0x1C, first)
            cpu.mem_write(DECK + 0xF8, second)
            for reg, value in zip(registers, (DECK, DECK + 0xDC, choice, 0)):
                cpu.reg_write(reg, value)
            run(base + start, base + (passed if ok else fail))
            expected = [(DECK + offset, selection) for offset in (0x1C, 0xF8)][:count]
            if calls != expected:
                raise SystemExit(f"{name}, selection {selection}: {calls}, expected {expected}")
