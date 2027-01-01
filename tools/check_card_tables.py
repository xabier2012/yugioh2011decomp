#!/usr/bin/env python3
"""Exercise ARM9 card IDs, order, password costs and search keys from a built ROM."""

import argparse
import re
import struct
import time
import zlib
from bisect import bisect_right
from pathlib import Path

import card_ids
import card_kana
import card_sort
import pac
from card_prop import CID_END, CID_FIRST, INDEX_MASK, cids_by_index
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_SP,
)

ARCHIVE = "Data_arc_pac/bin2.pac"
# Simulate a nonzero file base so the PAC index must relocate member offsets.
BASE = 0x1000000
FILES, IDS, PROPS, RANKS = 0x02300000, 0x02310000, 0x02320000, 0x02330000
KEY_BUFFERS = (0x02350000, 0x02360000)
RESULTS = 0x02380000
COLLECTION = (245, 246, 272, 334, 457)
RETURN = 0x023F8000


def check_ids(root, call, members, exhaustive):
    """Check raw and masked CIDs, then compare flags with the property records."""
    data = members["card_intid.bin"]
    props = members["card_prop.bin"]
    differences = card_ids.flag_differences(data, props)
    words = card_ids.TABLE.unpack(data)
    samples = range(CID_FIRST, CID_END) if exhaustive else (CID_FIRST, 0xD83, 0x131D, 0x1585, CID_END - 1)
    for cid in (CID_FIRST - 1, *samples, CID_END):
        word = words[cid - CID_FIRST] if CID_FIRST <= cid < CID_END else 0
        index = word & INDEX_MASK
        check(f"raw ID {cid:#x}", call("Card_GetInternalId", cid), word)
        check("raw tagged CID", call("Card_GetInternalId", cid | 0xC000), 0)
        check("masked property index", call("Card_GetPropIndex", cid | 0xC000), index)
        check("field spell flag", call("Card_GetInternalIdBit14", cid | 0xC000), word >> 14 & 1)
        check("monster flag", call("Card_GetInternalIdBit15", cid | 0xC000), word >> 15)
        check("reverse CID", call("Card_GetCid", index), cid if index else 0)

    # These two list entries have opposite monster flags in the original game.
    results = []
    for cid in (0x131D, 0x1585):
        check("Gravekeeper list", call("Archetype_IsGravekeepers", cid), 1)
        actual = call("Archetype_IsGravekeepersWithIdBit15", cid)
        check("Gravekeeper monster", actual, words[cid - CID_FIRST] >> 15)
        results.append(actual)
    print(f"{root} OK: {len(samples)} CIDs plus bounds, Gravekeeper monsters {results}, "
          f"{len(differences)} flag differences from properties: {differences[:5]}")


def check_search_keys(root, cpu, addresses, members, cids, allocations, exhaustive):
    """Run the two file loads and both CID-to-group readers in overlay 3."""
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    cpu.mem_write(table["ov003"][1], (root / "build/arm9_ov003.bin").read_bytes())
    readers = ("func_ov003_021745bc", "func_ov003_02174638")
    profile = addresses["gSaveProfile"] + 0x2438
    # Compare against a direct lookup instead of the ARM9 binary search.
    pointers = addresses["data_ov003_02292338"]
    keys, _, groups = struct.unpack("<III", cpu.mem_read(pointers, 12))
    double = dict(zip(struct.unpack(">178H", cpu.mem_read(keys, 356)), cpu.mem_read(groups, 178)))
    single = cpu.mem_read(addresses["data_ov003_0226c7b0"], 256)
    grid = cpu.mem_read(addresses["data_ov003_02292344"], 50)
    limits = struct.unpack(">16H", cpu.mem_read(addresses["data_ov003_0226c6ac"], 32))

    def group(value, suffix):
        if suffix == "k":
            return bisect_right(limits, value) - 1
        index = single[value] if value < 256 else double[value] - 1
        return grid[index] if suffix == "j" else index

    samples = range(1, len(cids)) if exhaustive else (1, 245, 246, 342, len(cids) - 1)
    spanish = []
    for language, suffix in enumerate(card_kana.LANGUAGES):
        cpu.mem_write(profile, struct.pack("<I", language << 8))
        allocations.extend(KEY_BUFFERS)
        cpu.reg_write(UC_ARM_REG_R0, 0x02370000)
        cpu.reg_write(UC_ARM_REG_R1, 0x51)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        stop = addresses["Card_ReloadProps"]
        cpu.emu_start(addresses["func_ov003_021751cc"], stop, count=100000)
        check("search table loader", cpu.reg_read(UC_ARM_REG_PC), stop)
        check("search allocations left", len(allocations), 0)
        for reader, name, address, reg in zip(
            readers, card_kana.filenames(suffix), KEY_BUFFERS, (UC_ARM_REG_R5, UC_ARM_REG_R6)
        ):
            check(name, cpu.reg_read(reg), address)
            if cpu.mem_read(address, card_kana.TABLE.size) != members[name]:
                raise SystemExit(f"unexpected contents for {name}")
            values = card_kana.TABLE.unpack(members[name])
            for i in samples:
                cpu.reg_write(UC_ARM_REG_R0, address)
                cpu.reg_write(UC_ARM_REG_R1, cids[i])
                cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
                cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
                cpu.emu_start(addresses[reader], RETURN, count=5000)
                check(reader, cpu.reg_read(UC_ARM_REG_PC), RETURN)
                actual = cpu.reg_read(UC_ARM_REG_R0)
                check(f"{name} group for ID {i}", actual, group(values[i], suffix) & 0xFFFFFFFF)
                if i == 245 and suffix == "s":
                    spanish.append(actual)
    print(f"{root} OK: {len(samples) * 16} search keys, Spanish ID 245 groups {spanish}")


def check_selection_rom(link, rom):
    """Allow only the four words changed by the English and Spanish Za example."""
    original = (link / "yugioh2011_eur.nds").read_bytes()
    archive = pac.nitrofs_files(original)[ARCHIVE]
    members = dict(pac.parse_pac(archive))
    for language, old in (("e", "Bl"), ("s", "Dr")):
        for name, before, after in zip(card_kana.filenames(language), old, "Za"):
            words = bytearray(members[name])
            check(name, struct.unpack_from("<H", words, 2 * 245)[0], ord(before))
            struct.pack_into("<H", words, 2 * 245, ord(after))
            members[name] = bytes(words)
    expected = pac.pack_pac(list(members.items()))
    if original.count(archive) != 1 or rom != original.replace(archive, expected, 1):
        raise SystemExit("expected only the English and Spanish search keys for ID 245 to change")


def check_selection(cpu, addresses, cids, allocations, edited):
    """Run the actual group counters and candidate builder on a five-card collection."""
    def expect(label, actual, expected):
        if actual != expected:
            raise SystemExit(f"{label}: got {actual}, expected {expected}")

    view, output = 0x02370000, RESULTS
    profile = addresses["gSaveProfile"]
    flags = profile + 0x116F
    cpu.mem_write(flags, bytes(len(cids)))
    # Blue-Eyes, Mystical Elf, Zombie Warrior (Fusion), Zanki and Zoa.
    for index in COLLECTION:
        cpu.mem_write(flags + index, b"\x01")
    expect("fixture CIDs", [cids[i] for i in COLLECTION], [4007, 4008, 4036, 4099, 4397])

    # Keep the linked property and ID tables resident across requests.
    def skip(uc, pc, size, data):
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("Card_ReloadProps", "Card_FreeProps", "File_Free", "OS_GetTick"):
        pc = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, skip, begin=pc, end=pc)

    def query(name, mode, first=0, second=0):
        cpu.mem_write(view, bytes(0x150))
        cpu.mem_write(view + 4, struct.pack("<i", -mode))
        cpu.mem_write(view + 0x148, bytes([first, second]))
        listing = name == "func_ov003_021749b4"
        if listing:
            allocations.append(output)
            cpu.mem_write(output, bytes(len(cids) * 4))
        allocations.extend(KEY_BUFFERS[:1] if name == "func_ov003_02175634" else KEY_BUFFERS)
        cpu.reg_write(UC_ARM_REG_R0, view)
        cpu.reg_write(UC_ARM_REG_R1, mode)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name], RETURN, count=10000000)
        expect(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        expect("no pending allocations", len(allocations), 0)
        if listing:
            expect("result buffer", cpu.mem_read(view + 0x80, 4), struct.pack("<I", output))
            count, = struct.unpack("<H", cpu.mem_read(addresses["gDuelTargetList"] + 6, 2))
            return struct.unpack(f"<{count}I", cpu.mem_read(output, count * 4)) if count else ()
        counts = struct.unpack("<50H", cpu.mem_read(view + 0xD4, 100))
        return {i: n for i, n in enumerate(counts) if n}

    cpu.mem_write(profile + 0x2438, struct.pack("<I", card_kana.LANGUAGES.index("s") << 8))
    expect("D second letters", query("func_ov003_021751cc", 0x51, 4), {21: 1} if edited else {18: 1, 21: 1})
    expect("Z second letters", query("func_ov003_021751cc", 0x51, 26), {1: 2 if edited else 1, 15: 1})
    za = (4007, 4099) if edited else (4099,)
    pairs = {"Dr": () if edited else (4007,), "Za": za, "Du": (4008,), "Zr": (), "Zo": (4397,)}
    for letters, expected in pairs.items():
        first, second = (ord(c) - ord("A") + 1 for c in letters.upper())
        expect(f"Spanish {letters}", query("func_ov003_021749b4", 0x51, first, second), expected)

    cpu.mem_write(profile + 0x2438, struct.pack("<I", 1 << 8))
    expect("English Za", query("func_ov003_021749b4", 0x51, 26, 1), za)
    initials = {13: 1, 26: 3} if edited else {2: 1, 13: 1, 26: 2}
    expect("English initials", query("func_ov003_02175634", 0x4D), initials)
    for initial in (2, 26):
        expected = (4007,) if initial == (26 if edited else 2) else ()
        if initial == 26:
            expected += (4099, 4397)
        expect(f"English {initial}", query("func_ov003_021749b4", 0x4D, initial), expected)
    print("ARM selection OK: Spanish Dr, Du, Za, Zo, Zr and English Za, B, M, Z")


def run(root: Path, archive: bytes, exhaustive: bool = False, *, selection=None) -> None:
    members = dict(pac.parse_pac(archive))
    cids = cids_by_index(members["card_intid.bin"])
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss|data|rodata)\s+(\w+)\s",
            symbols, re.MULTILINE,
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cursor = reads = 0
    cost_buffer = 0x02340000
    allocations = []
    cost_reads = frees = 0

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def hook(uc, pc, size, name):
        nonlocal cursor, reads, cost_reads, frees
        file, dest, length = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 1
        if name == "FS_OpenFile":
            path = bytes(uc.mem_read(dest, 80)).split(b"\0", 1)[0].decode("ascii")
            if path.lower().lstrip("/") != ARCHIVE.lower():
                raise SystemExit(f"unexpected archive path: {path}")
            cursor = 0
            store(file + 0x24, BASE)
        elif name == "FS_ReadFile":
            check("PAC index block size", length, pac.CHUNK)
            if cursor + length > len(archive):
                raise SystemExit("short PAC index block")
            uc.mem_write(dest, archive[cursor:cursor + length])
            cursor += length
            result = length
        elif name == "Heap_Alloc":
            expected = len(cids) * 4 if allocations and allocations[0] == RESULTS else card_sort.TABLE.size
            check("table allocation", file, expected)
            result = allocations.pop(0) if allocations else cost_buffer
        elif name == "Heap_Free":
            check("cost release", file, cost_buffer)
            frees += 1
        elif name == "RomFile_Read":
            offset, total, position = struct.unpack("<III", uc.mem_read(file, 12))
            check("card table size", total, card_sort.TABLE.size)
            if dest == cost_buffer or dest in KEY_BUFFERS:
                check("full table read", length, total)
                cost_reads += int(dest == cost_buffer)
            else:
                check("sort read size", length, 2)
                reads += 1
            start = offset - BASE + position
            if position % 2 or position + length > total or not 0 <= start <= len(archive) - length:
                raise SystemExit(f"invalid card table read at {offset:#x} + {position}")
            uc.mem_write(dest, archive[start:start + length])
            result = length
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("FS_InitFile", "FS_OpenFile", "FS_ReadFile", "FS_CloseFile",
                 "RomFile_Read", "DC_FlushRange", "Heap_Alloc", "Heap_Free"):
        cpu.hook_add(UC_HOOK_CODE, hook, name, begin=addresses[name], end=addresses[name])

    def call(name, arg=0):
        cpu.reg_write(UC_ARM_REG_R0, arg)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name] | 1, RETURN, count=50000)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    call("Pac_Init")
    call("Card_InitFiles", FILES)
    check("property table size", len(members["card_prop.bin"]), len(cids) * 8)
    cpu.mem_write(IDS, members["card_intid.bin"])
    cpu.mem_write(PROPS, members["card_prop.bin"])
    store(FILES + 0x38, PROPS)
    store(FILES + 0x3C, IDS)
    check_ids(root, call, members, exhaustive)
    first = {}
    for language, suffix in enumerate(card_sort.LANGUAGES):
        ranks, inverse = (members[name] for name in card_sort.filenames(suffix))
        order = (0, *card_sort.unpack(ranks, inverse))
        positions = range(len(order)) if exhaustive else (0, 1, 2, len(order) // 2, len(order) - 1)
        store(addresses["gSaveProfile"] + 0x2438, language << 8)
        store(FILES + 0x0C, 0)
        before = reads
        for pos in positions:
            cid = cids[order[pos]]
            actual = call("Card_GetSortedCid", pos)
            check(f"{suffix} CID at {pos}", actual, cid)
            if pos == 1:
                first[suffix] = actual
            check(f"{suffix} rank of {cid}", call("Card_GetSortIndex", cid), pos)
        check("uncached reads", reads - before, 2 * len(positions))
        cpu.mem_write(RANKS, ranks)
        store(FILES + 0x0C, RANKS)
        for pos in positions:
            cid = cids[order[pos]]
            check(f"{suffix} cached rank of {cid}", call("Card_GetSortIndex", cid), pos)
        check("no extra reads with cached ranks", reads - before, 2 * len(positions))
    costs = card_sort.TABLE.unpack(members["card_pwcost.bin"])
    samples = range(len(cids)) if exhaustive else (0, 1, 245, 246, len(cids) - 1)
    for index in samples:
        actual = call("Card_GetPasswordCost", cids[index])
        check(f"cost of {cids[index]}", actual, costs[index])
    check("password cost loads", cost_reads, len(samples))
    check("password cost releases", frees, len(samples))
    print(f"{root} OK: {reads} sort reads, first CIDs {first}, {cost_reads} costs, ID 245: {costs[245]}")
    check_search_keys(root, cpu, addresses, members, cids, allocations, exhaustive)
    if selection is not None:
        check_selection(cpu, addresses, cids, allocations, selection == "edited")


def play(root, edited, *, language="EN"):
    from check_melonds_exchange import STEPS, STORY, press
    from check_melonds_purchase import HELP, TITLE
    from check_melonds_shop import tap_screen
    from check_melonds_title import HEIGHT, WIDTH, run_window

    spanish = language == "SP"
    if edited:
        title = 0x5B668BD3 if spanish else 0x31025862
        labels = 0x7E0A7D38 if spanish else 0x21BF7478
        artwork = 0x4A4FC3CC
    else:
        title, labels, artwork = 0x9D4CDB1B, 0xDD2F180B, 0x81C59B8D
    prompt = (22, 242, 189, 259)
    selection = (96, 312, 166, 324)
    steps = [
        ("Continue", STEPS[0][1], 0x88E3EAAE if spanish else STEPS[0][2], "A"),
        ("structure deck", STEPS[2][1], 0x2A06D983 if spanish else STEPS[2][2], "A"),
        ("Story", STORY, STEPS[4][2], "Down"),
        ("Duelist Menu", (55, 197, 196, 211), 0x8538F903 if spanish else 0x738047C9, "A"),
        ("Deck Construction", HELP, 0xBE13D5E3 if spanish else 0x3B6241BA, "Up"),
        ("Forbidden/Limited", HELP, 0x002904D3 if spanish else 0xD57CE0B9, "Up"),
        ("Duel Puzzle", HELP, 0x72075BBE if spanish else 0x786304A8, "A"),
        ("New", HELP, 0x85B03CAE if spanish else 0x4338999C, "A"),
        ("empty hand", (1, 192, 24, 214), 0x0A933582, "A"),
        ("Select Card", selection, 0x1A297C75 if spanish else 0x5DB20923, "A"),
        ("first letter", prompt, 0xA343ED13 if spanish else 0x481662B0, (192, 116)),
        # Wait for the orange edge on the chosen letter before confirming.
        ("Z", (185, 304, 186, 312), 0x8B714500, "A"),
        ("second letter", prompt, 0x96D7FFA6 if spanish else 0x9746A84A, (80, 84)),
        ("A", (73, 272, 74, 280), 0x8B714500, "A"),
        ("results", TITLE, title, "A"),
        ("added", selection, 0x6127F998, None),
    ]
    moved = 0

    def inspect(user, hwnd, image):
        nonlocal moved
        if time.monotonic() - moved < 0.7:
            return
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        name, box, expected, action = steps[0]
        if crc(box) != expected:
            return
        if name in ("Continue", "Story", "Duelist Menu", "New", "empty hand"):
            time.sleep(1.3)
        if name == "results":
            if crc(selection) != labels:
                return
            # Zanki has the same title in both languages.
            if spanish and crc((22, 218, 162, 234)) != 0x8A773861:
                return
        if action is None:
            if crc(TITLE) == title and crc((102, 355, 124, 373)) == artwork:
                return True
            return
        if isinstance(action, tuple):
            # The letter prompt appears before the keyboard starts accepting taps.
            time.sleep(0.8)
            tap_screen(user, hwnd, *action)
        else:
            press(user, hwnd, action, 0.12)
        steps.pop(0)
        moved = time.monotonic()

    if not run_window(root, 125, inspect):
        raise SystemExit(f"timeout waiting for {steps[0][0]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="use this ROM's bin2.pac for every link")
    parser.add_argument("--all", action="store_true", help="check every CID and every position in all eight languages")
    parser.add_argument("--selection", choices=("original", "edited"), help="test ID 245 in English and Spanish menus")
    parser.add_argument("--melonds", type=Path, help="also check the Duel Puzzle menu in melonDS 1.1")
    parser.add_argument("--language", choices=("EN", "SP"), help="melonDS menu language (default EN)")
    args = parser.parse_args()
    if args.language and not args.melonds:
        parser.error("--language requires --melonds")
    if args.melonds and not args.selection:
        parser.error("--melonds requires --selection")
    if args.selection == "edited" and not args.rom:
        parser.error("--selection edited requires --rom with the edited PAC build")
    if args.selection == "original" and args.rom:
        parser.error("--selection original uses the linked ROM directly")
    for root in args.roots:
        rom = args.rom or root / "yugioh2011_eur.nds"
        data = rom.read_bytes()
        if args.selection == "edited":
            check_selection_rom(root, data)
        run(root, pac.nitrofs_files(data)[ARCHIVE], args.all, selection=args.selection)
        if args.melonds:
            from check_card_list import cartridge
            from check_melonds_exchange import field_session

            language = args.language or "EN"
            suffix = "s" if language == "SP" else "e"
            save = cartridge(root, COLLECTION, language=card_kana.LANGUAGES.index(suffix))
            with field_session(args.melonds, root, save, trade=True, resume=True,
                               rom=rom, language=language) as (_, directory, _):
                play(directory, args.selection == "edited", language=language)
            print(f"{root} melonDS OK: {language} {args.selection} Za results and card added to the puzzle hand")


if __name__ == "__main__":
    main()
