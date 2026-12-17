#!/usr/bin/env python3
"""Exercise the BYYP deck filename lookup and YDC loader in Unicorn."""

import argparse
import re
import struct
from pathlib import Path

import deck_index
import pac
from check_duelist import check_duelists
from check_shift import check
from check_starter_decks import check_names, check_starters
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

RETURN = 0x023F8000
FILE = 0x02300000
DECK = 0x02310000


def expected_deck(data):
    """Compare every count and card, including the zeroed tails of the arrays."""
    expected = bytearray(0xC0)
    pos = 8
    for count_offset, array_offset, capacity in ((0, 12, 60), (8, 0xA2, 15), (4, 0x84, 15)):
        count = struct.unpack_from("<H", data, pos)[0]
        if count > capacity:
            raise SystemExit(f"oversized deck section at {pos}")
        pos += 2
        struct.pack_into("<I", expected, count_offset, count)
        expected[array_offset:array_offset + 2 * count] = data[pos:pos + 2 * count]
        pos += 2 * count
    check("YDC size", pos, len(data))
    return expected


def run(root: Path, image: Path):
    archives = pac.nitrofs_files(image.read_bytes())
    decks = dict(pac.parse_pac(archives["Data_arc_pac/deck.pac"]))
    tables = dict(pac.parse_pac(archives["Data_arc_pac/bin.pac"]))
    stems = deck_index.unpack(
        tables[deck_index.INDEX], tables[deck_index.NAMES], set(decks)
    )
    files = {f"/bin/{name}": tables[name] for name in (deck_index.INDEX, deck_index.NAMES)}
    files.update({f"deck/{name}": data for name, data in decks.items()})
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|data|bss)\s+(\w+)\s", symbols, re.MULTILINE
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    events = []
    missing = False

    def string(ptr):
        raw = bytes(cpu.mem_read(ptr, 32))
        if b"\0" not in raw:
            raise SystemExit("unterminated deck path")
        return raw.split(b"\0", 1)[0].decode("ascii")

    def hook(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        result = 0
        if name == "File_Load":
            path = string(arg).lower()
            check("load alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            events.append(path)
            uc.mem_write(FILE, files[path])
            result = FILE
        elif name == "File_Free":
            check("released buffer", arg, FILE)
            events.append("free")
        elif name == "RomFile_Exists":
            path = string(arg).lower()
            events.append("exists")
            result = int(not missing and path in files)
        elif name in ("DeckList_GetFilePath", "DeckList_GetName"):
            # Stop the synthetic caller before it can read past the tables.
            events.append((name, arg))
            uc.emu_stop()
            return
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def intercept(*names):
        for name in names:
            address = addresses[name]
            cpu.hook_add(UC_HOOK_CODE, hook, name, begin=address, end=address)

    def call(name, first, second=0, stop=False):
        cpu.reg_write(UC_ARM_REG_R0, first)
        cpu.reg_write(UC_ARM_REG_R1, second)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.emu_start(addresses[name] | 1, RETURN, count=20000)
        if not stop:
            check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    intercept("File_Load", "File_Free", "RomFile_Exists")
    reads = ["/bin/deck_fileidx.bin", "free", "/bin/deck_filename.bin", "free"]
    for i, stem in enumerate(stems):
        events.clear()
        ptr = call("DeckList_GetFilePath", i)
        path = f"Deck/{stem}.ydc"
        if string(ptr) != path or events != reads + ["exists"]:
            raise SystemExit(f"deck {i}: expected {path}, got {string(ptr)}, {events}")
        cpu.mem_write(DECK, b"\xa5" * 0xC0)
        check("deck loaded", call("Deck_Load", DECK, ptr), 1)
        if events[-2:] != [path.lower(), "free"]:
            raise SystemExit(f"deck {i}: bad load sequence {events}")
        if cpu.mem_read(DECK, 0xC0) != expected_deck(files[path.lower()]):
            raise SystemExit(f"Deck_Load produced an unexpected deck for {i}")

    check_starters(cpu, addresses, files, events, expected_deck)
    check_names(cpu, addresses, call)
    check_duelists(root, cpu, addresses, files, stems, tables, events, expected_deck)

    for i in range(286, 301):
        events.clear()
        path = string(call("DeckList_GetFilePath", i))
        if events != ["exists"] or path != f"Deck/RTL{i - 285:03}.ydc":
            raise SystemExit(f"fixed deck {i}: {path}, {events}")
    missing = True
    events.clear()
    if string(call("DeckList_GetFilePath", 1)) != "Deck/RPG001_0_Syoki.ydc":
        raise SystemExit("missing deck did not use the fallback")
    if events != reads + ["exists"]:
        raise SystemExit(f"unexpected fallback path: {events}")

    # Supply synthetic IDs with the unrelated name and appearance setup stubbed.
    intercept(
        "DuelSetup_SetName", "DuelProfile_ReadOpponentStatusByRow", "DuelProfile_ReadOpponentStatus",
        "DeckList_GetFilePath", "DeckList_GetName",
    )
    # Overlay 7 splits the word returned by 0x02017778 into two deck indices.
    # A mapped ID with bit 15 set would use the other caller at 0x02017FF8.
    for pair in range(49):
        packed = call("DuelRecords_GetPackedPair", pair)
        check("reverse deck pair", call("DuelRecords_FindPackedPair", packed), pair)
        for i in (packed & 0xFFFF, packed >> 16):
            identifier = call("DeckList_MapIndexToParticipant", i)
            if i >= len(stems) or identifier & 0x8000:
                raise SystemExit(f"unexpected deck pair {pair}: {i}, {identifier}")
            events.clear()
            call("DuelSetup_SetOpponent", 1, identifier, stop=True)
            if events != [("DeckList_GetFilePath", i)]:
                raise SystemExit(f"deck pair {pair}, index {i}: {events}")

    for i in range(253, 286):
        events.clear()
        identifier = call("DeckList_MapIndexToParticipant", i)
        call("DuelSetup_SetOpponent", 1, identifier, stop=True)
        if i in (280, 281):
            expected = ("DeckList_GetName", i + 1)
        else:
            expected = ("DeckList_GetFilePath", 0 if i == 277 else i)
        if events != [expected]:
            raise SystemExit(f"caller probe {i}: {events}, expected {expected}")
    print(
        f"{root} with {image} OK: {len(stems)} decks, 15 fixed paths, fallback, "
        "49 pairs, 33 caller probes, duelist records, 11 player and 20 partner/opponent slot calls, "
        "16 record transfers, 8 starter languages, 301 participant names, 49 team names, "
        "duplicate grants and name bank boundaries"
    )
    return stems


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="linked build directory")
    parser.add_argument("--rom", type=Path, help="read PACs from an edited ROM")
    args = parser.parse_args()
    run(args.root, args.rom or args.root / "yugioh2011_eur.nds")
