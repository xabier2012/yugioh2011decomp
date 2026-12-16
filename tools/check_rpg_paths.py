#!/usr/bin/env python3
"""Replay RPG name conversion and file requests in linked overlays 31 and 28.

Usage:
    python tools/check_rpg_paths.py build/eur build/eur/shift-ov031
    python tools/check_rpg_paths.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import re
import struct
from pathlib import Path

import pac
import rpg_refs
import rpg_ws
from check_shift import check, overlays
from unicorn import UC_ARCH_ARM, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R4,
    UC_ARM_REG_R8,
    UC_ARM_REG_SP,
)

SOURCE = 0x02200000
OUTPUT = SOURCE + 0x200
STACK = 0x023F0000
# 0x02168DD8 saves eight registers, then reserves two 256-byte path buffers.
ANIMATION = STACK - 0x220
MODEL = ANIMATION + 0x100
SCRIPT_DATA = 0x02220000
# Dispatcher, 0x31C handler and the local path at SP + 8 in 0x02170304.
ACTOR_PATH = STACK - 0x1B8
RETURN = 0x023F8000
GUARD = b"\xa5" * 8
# Keep following the same call sites even if an edit resolves the ambiguity.
ANIMATION_OFFSETS = {
    "__kishida_test.lzws": (0x22D8, 0x22F0, 0x23EC, 0x2404, 0x24B0, 0x24C8, 0x259C, 0x25B4),
    "duel02.lzws": (0x2D6A, 0x2DBE),
}


def animation_cases(files, refs):
    """Find the immediate argument triples for the ambiguous BYYP animation names."""
    members = dict(pac.parse_pac(files[rpg_refs.ROOT + rpg_refs.SCRIPTS]))
    cases = {}
    for name, offsets in ANIMATION_OFFSETS.items():
        script = rpg_ws.parse(members[name])
        code = rpg_ws.instructions(script.code)
        # Both BYYP callers use an aligned data section and the same command stub.
        if (len(script.code) + len(script.code) % 2) % 16:
            raise ValueError(f"{name}: expected aligned data for the 0x31C probe")
        for offset, text, value in (
            (0xF37, "mov word ptr [4], ax", None),
            (0xF41, "mov word ptr [8], ax", None),
            (0xF4A, "mov word ptr [0xc], cx", None),
            (0xF51, "mov word ptr [0], imm16", 0x31C),
            (0xF57, "mov word ptr [2], imm16", 0),
        ):
            ins = code.get(offset)
            if not ins or (ins.text, ins.value) != (text, value):
                raise ValueError(f"{name}: unexpected command stub at {offset:#x}")
        for ins in code.values():
            if ins.text != "call target16" or ins.value != 0xF35:
                continue
            args = [code.get(ins.offset - delta) for delta in (9, 6, 3)]
            if any(not arg or arg.text != f"mov {reg}, imm16" for arg, reg in zip(args, ("ax", "bx", "cx"))):
                continue
            actor, slot, offset = (arg.value for arg in args)
            key = name, offset
            if offset in offsets:
                if key not in refs or not refs[key].path.endswith(".nsbca"):
                    raise ValueError(f"{name} {offset:#x}: missing animation name")
                if key in cases or actor not in (2, 3) or slot != 4:
                    raise ValueError(f"{name} {offset:#x}: unexpected 0x31C arguments")
                cases[key] = script.data, actor, slot
        missing = [offset for offset in offsets if (name, offset) not in cases]
        if missing:
            raise ValueError(f"{name}: no 0x31C call for offsets {missing}")
    return cases


class Replay:
    def __init__(self, root):
        symbols = (root / "arm9.o.xMAP").read_text()
        self.addr = {
            name: int(addr, 16)
            for addr, name in re.findall(
                r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss|data|rodata)\s+(\w+)\s", symbols, re.MULTILINE
            )
        }
        self.cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.cpu.mem_map(0x02000000, 0x400000)
        self.cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        for module in ("ov028", "ov031"):
            self.cpu.mem_write(table[module][1], (root / f"build/arm9_{module}.bin").read_bytes())
        self.overrides = {}
        base = self.addr["data_ov031_02180edc"]
        for row in range(15):
            pointers = struct.unpack("<III", self.cpu.mem_read(base + 12 * row, 12))
            names = [bytes(self.cpu.mem_read(p, 64)).split(b"\0", 1)[0].decode("ascii") for p in pointers]
            if names[0] in self.overrides or not all(n.startswith("data/") and n.endswith(".nsbca") for n in names):
                raise ValueError(f"invalid animation override row {row}: {names}")
            self.overrides[names[0]] = {12: names[1], 14: names[2]}

    def run(self, start, stop):
        self.cpu.emu_start(start, stop, count=20000)
        check(f"stop from {start:#x}", self.cpu.reg_read(UC_ARM_REG_PC), stop)

    def expect(self, register, buffer, expected):
        pointer = self.cpu.reg_read(register)
        check("path buffer", pointer, buffer)
        raw = expected.encode("ascii") + b"\0"
        actual = self.cpu.mem_read(pointer, len(raw))
        if actual != raw:
            raise SystemExit(f"path at {pointer:#x}: got {bytes(actual)!r}, expected {raw!r}")

    def request(self, start, direct, buffer, expected):
        """Stop at the filesystem boundary. No file data is returned."""
        if direct:
            self.run(start, self.addr["FS_OpenFile"])
            self.expect(UC_ARM_REG_R1, buffer, expected)
        else:
            self.run(start, self.addr["File_GetStoredSize"])
            self.expect(UC_ARM_REG_R0, buffer, expected)
            self.cpu.reg_write(UC_ARM_REG_R0, 0)
            self.run(self.cpu.reg_read(UC_ARM_REG_LR), self.addr["File_Load"])
            self.expect(UC_ARM_REG_R0, buffer, expected)
            check("file alignment", self.cpu.reg_read(UC_ARM_REG_R1), 4)
            check("file group", self.cpu.reg_read(UC_ARM_REG_R2), 0)

    def actor_request(self, case, offset, path, direct, profile):
        """Dispatch the script's 0x31C arguments with a present actor and empty slot."""
        data, actor, slot = case
        cpu = self.cpu
        addr = self.addr
        cpu.mem_write(SCRIPT_DATA, data)
        cpu.mem_write(SCRIPT_DATA + 4, struct.pack("<III", actor, slot, offset))
        cpu.mem_write(addr["data_ov031_02198304"] + 0x28, struct.pack("<I", SCRIPT_DATA))
        cpu.mem_write(addr["data_ov031_021bd348"] + actor * 0x3F4 + 0x98, struct.pack("<I", SOURCE))
        cpu.mem_write(addr["gSaveProfile"] + 0x2E, bytes([profile]))
        cpu.mem_write(addr["data_ov028_0215c64c"], struct.pack("<I", direct))
        cpu.mem_write(ACTOR_PATH, b"\xcc" * 256)
        cpu.reg_write(UC_ARM_REG_R0, 0x31C)
        cpu.reg_write(UC_ARM_REG_R1, SCRIPT_DATA + 4)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.run(addr["func_ov031_02165678"], addr["func_ov028_02150498"])
        name = self.overrides.get(path, {}).get(profile, path)
        expected = rpg_refs.converted_path(name, "/RPG3D/", direct)
        cpu.reg_write(UC_ARM_REG_R0, 0)
        self.request(cpu.reg_read(UC_ARM_REG_LR), direct, ACTOR_PATH, expected)
        return expected

    def replay(self, path, direct):
        cpu = self.cpu
        addr = self.addr
        raw = path.encode("ascii") + b"\0"
        # Leave space for the longest prefix, LZ and a terminator in the
        # caller's 256-byte buffer. The converter also copies the suffix to the stack.
        if len(raw) + 22 > 256 or len(path.partition(".")[2]) >= 20:
            raise ValueError(f"path outside the replay limits: {path!r}")
        cpu.mem_write(SOURCE, raw)
        cpu.mem_write(OUTPUT - len(GUARD), GUARD + b"\xcc" * 256 + GUARD)
        cpu.mem_write(addr["data_ov028_0215c64c"], struct.pack("<I", direct))
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        if path.endswith(".ws"):
            # Enter at 0x0216ADE0, after the separate message list load.
            prefix = "/Data/RPG_SCRIPT_J/" if direct else "/RPG_SCRIPT_J/"
            expected = rpg_refs.converted_path(path, prefix, direct)
            cpu.reg_write(UC_ARM_REG_R8, SOURCE)
            cpu.reg_write(UC_ARM_REG_R4, OUTPUT)
            self.request(addr["func_ov031_0216ad84"] + 0x5C, direct, OUTPUT, expected)
        elif path.endswith(".nsbca"):
            # Supply this name to the camera caller. Skip model creation and
            # animation allocation, keeping both path conversions and dispatch.
            expected = rpg_refs.converted_path(path, "/RPG3D_MAP_ANIM/", direct)
            cpu.mem_write(ANIMATION, b"\xcc" * 512)
            cpu.reg_write(UC_ARM_REG_R0, SOURCE)
            self.run(addr["func_ov031_02168dd8"], addr["func_ov028_021504f4"])
            model_path = rpg_refs.converted_path("data/cam_loop_ani.nsbmd", "/RPG3D/", direct)
            self.expect(UC_ARM_REG_R1, MODEL, model_path)
            cpu.reg_write(UC_ARM_REG_R0, 0)
            self.run(cpu.reg_read(UC_ARM_REG_LR), addr["func_ov028_02150498"])
            cpu.reg_write(UC_ARM_REG_R0, 0)
            self.request(cpu.reg_read(UC_ARM_REG_LR), direct, ANIMATION, expected)
        else:
            # Other names have multiple callers. Exercise a supplied prefix only.
            model = "." in path
            prefix = "/RPG3D/" if model else "/RPG2D/"
            expected = rpg_refs.converted_path(path, prefix, direct)
            cpu.reg_write(UC_ARM_REG_R0, addr["data_ov031_02186a98" if model else "data_ov031_02186720"])
            cpu.reg_write(UC_ARM_REG_R1, SOURCE)
            cpu.reg_write(UC_ARM_REG_R2, OUTPUT)
            self.run(addr["func_ov031_02166a44"], RETURN)
            self.expect(UC_ARM_REG_R0, OUTPUT, expected)
        if cpu.mem_read(SOURCE, len(raw)) != raw:
            raise SystemExit(f"modified source {path!r}")
        for limit in (OUTPUT - len(GUARD), OUTPUT + 256):
            if cpu.mem_read(limit, len(GUARD)) != GUARD:
                raise SystemExit(f"path buffer overrun for {path!r}")
        return expected


def verify(root, refs, cases):
    replay = Replay(root)
    paths = sorted({ref.path for ref in refs.values()})
    if not paths:
        raise ValueError("no RPG paths to replay")
    controls = (
        "/data/Example.nsbmd", "mapdata/Example.nsbmd", "/mapanimdata/Example.nsbmd",
        "/RPG2D_BU/Example.bin", "data/Example.a.b", "Example", "//data/Example.bin",
    )
    for direct in (False, True):
        for path in (*paths, *controls):
            replay.replay(path, direct)
        for (script, offset), case in cases.items():
            path = refs[script, offset].path
            camera = replay.replay(path, direct)
            actor = replay.actor_request(case, offset, path, direct, 0)
            print(f"{script} {offset:#06x} flag={int(direct)} 0x31C {actor} camera {camera}")
            for profile in (12, 14):
                variant = replay.actor_request(case, offset, path, direct, profile)
                if variant != actor:
                    print(f"  profile {profile}: {variant}")
        # Isolate all override rows using a synthetic argument block.
        for path in replay.overrides:
            data = bytes(0x100) + path.encode("ascii") + b"\0"
            for profile in (0, 12, 14):
                replay.actor_request((data, 2, 4), 0x100, path, direct, profile)
    print(f"{root} OK: {len(refs)} occurrences, {len(paths)} distinct paths and {len(controls)} controls per flag")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+", help="linked builds to check")
    parser.add_argument("--rom", type=Path, help="script source, defaults to the first build")
    args = parser.parse_args()
    rom = args.rom or args.roots[0] / "yugioh2011_eur.nds"
    files = pac.nitrofs_files(rom.read_bytes())
    refs = rpg_refs.analyze(files)
    cases = animation_cases(files, refs)
    for root in args.roots:
        verify(root, refs, cases)


if __name__ == "__main__":
    main()
