#!/usr/bin/env python3
"""Check BYYP's battle effect and monster graphics paths in linked ARM9 code."""

import argparse
import re
import struct
from pathlib import Path

import battle_effect as effects
import card_prop
import monbattle_index
import pac
from check_shift import check, overlays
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

STATE = 0x023A0000
FILES = 0x023A1000
IDS = 0x023A2000
STACK = 0x023F0000
RETURN = 0x023F8000
PATH = b"/bin/BattleEffect.bin\0"
GRAPHICS = "Data_arc_pac/duel2d/BattleEffect.pac"


def verify(root, image):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    base = overlays(rom)["ov003"][1]
    archives = pac.nitrofs_files(image.read_bytes() if image else rom)
    raw = effects.decode(dict(pac.parse_pac(archives[effects.ARCHIVE]))[effects.MEMBER])
    ids = dict(pac.parse_pac(archives["Data_arc_pac/bin2.pac"]))["card_intid.bin"]
    graphics = dict(pac.parse_pac(archives[GRAPHICS]))
    monsters = {
        f"Duel2D/BattleMonster{group}/{name}".lower(): len(data)
        for group in range(1, 4)
        for name, data in pac.parse_pac(archives[monbattle_index.GRAPHICS.format(group)])
    }
    del rom, archives
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    address = {
        name: int(addr, 16)
        for addr, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss|data)\s+(\w+)\s", symbols, re.MULTILINE
        )
    }
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(base, (root / "build/arm9_ov003.bin").read_bytes())

    def word(ptr):
        return struct.unpack("<I", cpu.mem_read(ptr, 4))[0]

    def store(ptr, value):
        cpu.mem_write(ptr, struct.pack("<I", value & 0xFFFFFFFF))

    def call(entry, *args, end=RETURN):
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            cpu.reg_write(reg, value & 0xFFFFFFFF)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(entry, end, count=10000)
        check(f"return from {entry:#x}", cpu.reg_read(UC_ARM_REG_PC), end)
        return cpu.reg_read(UC_ARM_REG_R0)

    events = []
    probing = False

    def hook(uc, pc, size, name):
        first = uc.reg_read(UC_ARM_REG_R0)
        second = uc.reg_read(UC_ARM_REG_R1)
        result = 1
        if name == "RomFile_Lookup" and probing:
            path = bytes(uc.mem_read(first, 80)).split(b"\0", 1)[0].decode("ascii")
            events.append(path)
            length = monsters.get(path.lower(), 0)
            result = int(length > 0)
            if result:
                uc.mem_write(second, struct.pack("<III", 0, length, 0))
        elif name == "RomFile_Lookup":
            if uc.mem_read(first, len(PATH)) != PATH:
                raise SystemExit("unexpected battle effect path")
            uc.mem_write(second, struct.pack("<III", 0, len(raw), 0))
            events.append("open")
        elif name == "DC_FlushRange":
            check("flush length", second, 1)
            events.append(("flush", first))
        elif name == "RomFile_Read":
            offset = word(first + 8)
            check("read length", uc.reg_read(UC_ARM_REG_R2), 1)
            if offset >= len(raw) or events != ["open", ("flush", second)]:
                raise SystemExit(f"bad battle effect read at {offset}: {events}")
            uc.mem_write(second, raw[offset:offset + 1])
            events[:] = [offset]
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("RomFile_Lookup", "DC_FlushRange", "RomFile_Read"):
        cpu.hook_add(UC_HOOK_CODE, hook, name, begin=address[name], end=address[name])

    reader = address["func_ov003_0218bf24"]
    for cid in (-1, 0, effects.FIRST_CID - 1, effects.LAST_CID + 1, 0x7FFFFFFF):
        check("out-of-range effect", call(reader, STATE, cid), 1)
        if events:
            raise SystemExit(f"out-of-range CID {cid} touched the archive")
    for offset, effect in enumerate(raw):
        events.clear()
        check("battle effect", call(reader, STATE, effects.FIRST_CID + offset), effect)
        if events != [offset]:
            raise SystemExit(f"expected byte {offset}, got {events}")

    # The caller resolves the input CID, stores the code and returns a compact index.
    cpu.mem_write(IDS, ids)
    store(address["sCardDb"] + 0x10, FILES)
    store(FILES + 0x3C, IDS)
    select = address["func_ov003_0218bfc8"]
    table = address["data_ov003_022937a4"]
    for slot, effect in enumerate(effects.EFFECTS):
        check("effect index", word(table + (effect - 1) * 4), slot)

    def selection(side, cid, resolved, player=-1, position=-1):
        events.clear()
        store(STACK, position)
        expected = raw[resolved - effects.FIRST_CID] if resolved else 1
        index = call(select, STATE, side, cid, player)
        check("stored effect", word(STATE + 0x2C4 + 4 * side), expected)
        check("selected index", index, effects.EFFECTS.index(expected) if cid else 18)
        if events != ([resolved - effects.FIRST_CID] if resolved else []):
            raise SystemExit(f"unexpected selection read for {cid}: {events}")

    for side in range(2):
        for cid in (0, effects.FIRST_CID, effects.LAST_CID):
            selection(side, cid, cid)
        # A synthetic field slot points to an eight-byte record. Three CIDs
        # use its low 14 bits, even when the upper bits are set.
        position = 2
        slot = address["gDuelState"] + 0x40 + side * 0xB3C + position * 20
        store(slot, 3)
        store(address["data_ov003_0229c33c"] + 3 * 8, 0xC000 | effects.FIRST_CID)
        store(slot + 4, 1 << 10)
        for cid in (0x0F47, 0x0F49, 0x0F82):
            selection(side, cid, effects.FIRST_CID, side, position)
        # Exercise the fallback independently of edits to card_intid.bin.
        cid = effects.FIRST_CID + 1
        flag = IDS + 2 * (cid - card_prop.CID_FIRST) + 1
        original = ids[flag - IDS]
        cpu.mem_write(flag, bytes([original & 0x7F]))
        selection(side, cid, cid, side, position)
        store(slot + 4, 0)
        selection(side, cid, 0x1362, side, position)
        cpu.mem_write(flag, bytes([original | 0x80]))
        selection(side, cid, cid, side, position)
        cpu.mem_write(flag, bytes([original]))

    # Stop before the first filename. Run all six formatting sites separately
    # with the same stack and registers, skipping graphics allocation.
    loader = address["func_ov003_0218b994"]
    for effect in effects.EFFECTS:
        store(STATE + 0x2AC, effects.FIRST_CID)
        store(STATE + 0x2C4, effect)
        store(STACK, 0)
        call(loader, STATE, 0, 0, 0, end=loader + 0xF0)
        for start, end, suffix in (
            (0xF0, 0x100, "ncer"), (0x110, 0x120, "nanr"), (0x130, 0x140, "nmcr"),
            (0x150, 0x160, "nmar"), (0x1CC, 0x1DC, "ncgr"), (0x248, 0x25C, "nclr"),
        ):
            cpu.emu_start(loader + start, loader + end, count=10000)
            check("path format return", cpu.reg_read(UC_ARM_REG_PC), loader + end)
            filename = f"se{1000 + effect}.LZ{suffix}"
            path = f"Duel2D/BattleEffect/{filename}\0".encode()
            ptr = cpu.reg_read(UC_ARM_REG_SP) + 0x4C
            if cpu.mem_read(ptr, len(path)) != path or filename.lower() not in graphics:
                raise SystemExit(f"battle graphics path mismatch for {filename}")
    # The caller supplies the CID. This exercises the path selector independently
    # of whether any code reads monbattle_index.bin.
    probing = True
    target = STATE + 0x800
    cids = card_prop.cids_by_index(ids)[1:]
    for cid in cids:
        # These tokens resolve through the field slot prepared above.
        token = cid in (3911, 3913, 3970)
        store(STACK, 0 if token else -1)
        store(STACK + 4, 2 if token else -1)
        resolved = effects.FIRST_CID if token else cid
        group = 1 if resolved < 6400 else 2 if resolved < 8000 else 3
        prefix = f"Duel2D/BattleMonster{group}/{resolved}"
        for side, suffix in enumerate(("L", "R")):
            events.clear()
            result = call(address["func_ov003_0218c448"], STATE, target, cid, side)
            path = f"{prefix}_{suffix}.LZ5bg"
            expected = [path]
            single = False
            if path.lower() not in monsters:
                path = f"{prefix}.LZ5bg"
                expected.append(path)
                single = path.lower() in monsters
                if not single:
                    path = f"Duel2D/BattleMonster1/0000_{suffix}.LZ5bg"
            actual = cpu.mem_read(target, len(path) + 1)
            if events != expected or path.lower() not in monsters or actual != path.encode() + b"\0":
                raise SystemExit(f"battle monster {cid} side {side}: probes {events}, expected {expected} -> {path}")
            check("single monster image", result, int(single and side == 0))
    print(f"{root} OK: {len(raw)} effects, {len(cids)} battle monster CIDs, both sides, 19 graphics groups, "
          f"CID {effects.FIRST_CID} selects se{1000 + raw[0]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="read the PAC data from this ROM")
    args = parser.parse_args()
    for root in args.links:
        verify(root, args.rom)


if __name__ == "__main__":
    main()
