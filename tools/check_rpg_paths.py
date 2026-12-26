#!/usr/bin/env python3
"""Replay story loading, RPG name conversion and file requests in linked overlays 31 and 28.

Usage:
    python tools/check_rpg_paths.py build/eur build/eur/shift-ov031
    python tools/check_rpg_paths.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
    python tools/check_rpg_paths.py build/eur --trace-story crs01 --trace-story s_0010
"""

import argparse
import re
import struct
from pathlib import Path

import lz
import multicell
import nanr
import pac
import rpg_mes
import rpg_refs
import rpg_ws
from check_map_models import REPLACEMENTS, MapModels
from check_pac_io import PacArchives
from check_shift import check, overlays
from check_story_branches import StoryBranches, background_payloads
from check_story_dialogue import check_name_ids
from check_story_rewards import check_reward_frames
from check_story_text import load_caption_fonts
from message_text import LANGUAGES
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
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
        _, start, size, bss, *_ = table["ov031"]
        self.story_bss = start + size, bss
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

    def run(self, start, stop, *, limit=20000):
        self.cpu.emu_start(start, stop, count=limit)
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


class StoryReplay(Replay):
    """Load both members through case 4, then dispatch the registered entries."""

    HEAP = 0x02280000
    HEAP_SIZE = 0x100000

    def __init__(self, root, files, *, trace=False, extra_archives=()):
        super().__init__(root)
        folders = ("RPG_SCRIPT_J", "RPG3D_MAP", "RPG3D_MAP_ANIM", "RPG2D", "bin", "RPG2D_RA",
                   "RPG_SCRIPT_MES_IDX", "RPG_SCRIPT_MES_TXT", "LCFont", "bin2", "card", "RPG2D_BU")
        self.archives = PacArchives(self, files, (*folders, *extra_archives))
        self.caption_fonts = load_caption_fonts(self)
        self.members = self.archives.members["RPG_SCRIPT_J"]
        self.local = self.addr["data_ov028_0215b920"]
        self.state = self.addr["data_ov031_021bcb24"]
        self.trace = trace
        self.entries = 0
        self.stops = 0
        self.labels = 0
        self.models = []
        self.animations = []
        self.references = 0
        self.setup_selector()
        self.rows = 0
        self.empty = 0
        self.registered = 0
        self.requests = []
        self.pending_lookup = False
        heap = self.call("NNS_FndCreateExpHeapEx", self.HEAP, self.HEAP_SIZE, 0, thumb=True)
        check("story heap", heap, self.HEAP)
        # Match the shared primary heap installed by overlay_heap.c.
        for site in (self.addr["gOverlayContext"], self.addr["gOverlayState"] + 0x2C):
            self.cpu.mem_write(site, struct.pack("<I", heap))
        self.call("func_ov028_0214c8bc")
        check("overlay 28 heap", self.word(self.local), heap)
        # The next instruction replaces the stored size on the stack with the expanded size.
        pc = self.addr["func_ov031_0216ac20"] + 0x28
        self.cpu.hook_add(UC_HOOK_CODE, self.sizes, begin=pc, end=pc)
        for name in (
            "RomFile_Lookup", "RomFile_Read", "DC_StoreRange", "DC_FlushRange", "File_Load", "RomFile_Exists",
            "File_GetStoredSize", "File_GetExpandedSize", "NNS_FndAllocFromExpHeapEx", "NNS_FndFreeToExpHeap",
        ):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.intercept, name, begin=pc, end=pc)
        self.allocations, self.releases = [], []
        self.maps = MapModels(self, STACK, RETURN)
        self.branches = StoryBranches(self)

    def word(self, site):
        return struct.unpack("<I", self.cpu.mem_read(site, 4))[0]

    def call(self, name, *args, thumb=False, limit=20000):
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2), args):
            self.cpu.reg_write(reg, value)
        self.run(self.addr[name] | int(thumb), RETURN, limit=limit)
        return self.cpu.reg_read(UC_ARM_REG_R0)

    def sizes(self, cpu, pc, size, data):
        check("stored list size", self.word(cpu.reg_read(UC_ARM_REG_SP)), len(self.blob))
        check("expanded list size", cpu.reg_read(UC_ARM_REG_R0), int.from_bytes(self.blob[1:4], "little"))

    def intercept(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        if name == "RomFile_Lookup":
            self.expect(UC_ARM_REG_R0, self.buffer, self.path)
            check("pending story lookup", self.pending_lookup, True)
            self.pending_lookup = False
            return
        elif name == "RomFile_Read":
            pos, data = self.archives.read(cpu, a, self.path, self.blob, c)
            self.reads.append((pos, c))
            cpu.mem_write(b, data)
            result = c
        elif name.startswith("File_") or name == "RomFile_Exists":
            check(f"pending lookup before {name}", self.pending_lookup, False)
            if not self.requests:
                raise SystemExit(f"unexpected story request {name}")
            expected, self.path, self.blob, self.buffer = self.requests.pop(0)
            if name != expected:
                raise SystemExit(f"{self.path}: got {name}, expected {expected}")
            self.expect(UC_ARM_REG_R0, self.buffer, self.path)
            if name == "File_Load":
                check("story file alignment", b, 4)
                check("story file group", c, 2 if self.path.startswith("/LCFont/") else 0)
                if "#" in self.path:
                    language = (self.word(self.addr["gSaveProfile"] + 0x2438) >> 8) & 7
                    self.path = self.path.replace("#", LANGUAGES[language])
                    self.buffer = cpu.reg_read(UC_ARM_REG_SP) - 0x114
            self.pending_lookup = True
            return
        elif name == "NNS_FndAllocFromExpHeapEx":
            check("allocation heap", a, self.HEAP)
            self.allocations.append((b, c))
            return
        elif name == "NNS_FndFreeToExpHeap":
            check("release heap", a, self.HEAP)
            self.releases.append(b)
            return
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def load_pair(self, stem, reader, message, script, *, retained=frozenset()):
        cpu = self.cpu
        mes = self.members[stem + ".lzmes"]
        ws = self.members[stem + ".lzws"]
        texts = rpg_mes.messages(mes)
        raw = lz.decompress(mes)
        parsed = rpg_ws.parse(ws)
        payload = lz.decompress(ws)
        buffer = STACK - 0x260
        self.requests = [
            ("File_GetStoredSize", message, mes, buffer), ("File_Load", message, mes, buffer),
            ("File_GetStoredSize", message, mes, buffer), ("File_GetExpandedSize", message, mes, buffer),
            ("File_GetStoredSize", script, ws, buffer), ("File_Load", script, ws, buffer),
        ]
        self.reads, self.allocations, self.releases = [], [], []
        # A previous pair ran this block. Stop here before executing the new script.
        entry = self.addr["func_ov031_02162b4c"]
        cpu.ctl_remove_cache(entry, entry + 4)
        self.run(reader, entry, limit=5000000)
        check("pending script file lookup", self.pending_lookup, False)
        if self.requests or self.reads != [
            (0, 4), (0, len(mes)), (0, 4), (0, 4), (0, len(ws)),
        ]:
            raise SystemExit(f"{stem}: story reads {self.reads}")
        expected = [(len(raw), 4), (len(mes), 4)]
        if texts:
            expected.append((4 * len(texts), 16))
        expected.extend(((len(payload), 4), (len(ws), 4)))
        if self.allocations != expected:
            raise SystemExit(f"{stem}: allocations {self.allocations}, expected {expected}")
        check("scratch releases", len(self.releases), 2)
        code, source, table = struct.unpack("<3I", cpu.mem_read(self.state + 0x6B0, 12))
        check("story allocation count", self.word(self.local + 4), 2 + bool(texts))
        self.check_script(stem, code, payload, parsed)
        # The standalone message lookups reuse the VM caller's stack and registers.
        self.check_startup(stem, parsed)
        self.check_messages(stem, source, table, raw, texts)

        self.call("func_ov031_0216aeb4")
        if self.releases[2:] != [p for p in (source, table, code) if p]:
            raise SystemExit(f"{stem}: unexpected releases {self.releases}")
        check("remaining story allocations", self.word(self.local + 4), 0)
        self.maps.check_heap(self.maps.blocks | retained)
        if cpu.mem_read(self.state + 0x6B0, 12) != bytes(12):
            raise SystemExit(f"{stem}: story pointers still set after cleanup")

    def check_messages(self, stem, source, table, raw, texts):
        cpu = self.cpu
        if not source or bool(table) != bool(texts):
            raise SystemExit(f"{stem}: message buffer {source:#x}, table {table:#x}")
        if raw and cpu.mem_read(source, len(raw)) != raw.replace(b'"\r\n', bytes(3)):
            raise SystemExit(f"{stem}: message terminators or text changed")
        offset = 0
        for i, text in enumerate(texts, 1):
            pointer = source + offset + 8
            check(f"{stem} slot {i}", self.word(table + 4 * (i - 1)), pointer)
            check(f"{stem} lookup {i}", self.call("func_ov031_0216ac08", i), pointer)
            offset += 11 + len(text.encode("cp932"))
        check("expanded message bytes", offset, len(raw))
        self.rows += len(texts)
        self.empty += not texts

    def check_script(self, stem, code, payload, parsed):
        cpu = self.cpu
        if cpu.mem_read(code, len(payload)) != payload:
            raise SystemExit(f"{stem}: script decompression mismatch")
        vm = self.addr["data_ov031_02198304"]
        work = self.addr["data_ov031_02198360"]
        data = len(parsed.code) + len(parsed.code) % 2
        aligned = work + (-data % 4)
        prefix = data % 16
        check("VM scratch", self.word(vm + 0x34), work)
        check("VM code", self.word(vm + 0x30), code + 0x200)
        check("VM entry", self.word(vm + 0x2C), code + 0x200)
        check("VM argument base", self.word(vm + 0x28), aligned)
        check("VM data", self.word(vm + 0x24), aligned + prefix)
        start = 0x200 + data
        copied = payload[start - prefix:start] + parsed.data
        if cpu.mem_read(aligned, len(copied)) != copied:
            raise SystemExit(f"{stem}: wrong VM data or alignment prefix")

    def check_startup(self, stem, parsed):
        cpu, addr = self.cpu, self.addr
        vm = addr["data_ov031_02198304"]
        data = self.word(vm + 0x24)
        slots = addr["data_ov031_021bcb78"]
        rows = rpg_ws.registrations(parsed.code)
        expected = bytearray(cpu.mem_read(slots, 28 * 4))
        writes = []
        commands = []

        def observe(uc, access, site, size, value, user):
            ip = self.word(vm + 0x48) & 0xFFFF
            writes.append((site, size, value, ip))

        def dispatch(uc, pc, size, user):
            index = len(commands)
            if index > len(rows):
                raise SystemExit(f"{stem}: unexpected extra startup command")
            command = uc.reg_read(UC_ARM_REG_R0)
            check(f"{stem} command", command, 4 if index < len(rows) else 1)
            check(f"{stem} arguments", uc.reg_read(UC_ARM_REG_R1), data + 4)
            check(f"{stem} running", self.word(vm + 0x14), 1)
            if command == 4:
                row = rows[index]
                check(f"{stem} slot", self.word(data + 4), row.slot)
                check(f"{stem} target", self.word(data + 8), row.target)
            else:
                check(f"{stem} exit argument", self.word(data + 4), 0)
            commands.append(command)

        pc = addr["func_ov031_02165678"]
        hooks = [
            cpu.hook_add(UC_HOOK_CODE, dispatch, begin=pc, end=pc),
            cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=data, end=data + 3),
            cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=slots, end=slots + len(expected) - 1),
        ]
        try:
            self.until(addr["func_ov031_02162b4c"], addr["func_ov031_0216ad84"] + 0x118)
        finally:
            for hook in hooks:
                cpu.hook_del(hook)

        check(f"{stem} startup commands", len(commands), len(rows) + 1)
        trace = []
        for row in rows:
            # The low halfword triggers dispatch before the high halfword store.
            trace.extend(((data, 2, 4, 0xFF), (slots + row.slot * 4, 4, row.target, 0xFF),
                          (data, 4, 0, 0xFF), (data + 2, 2, 0, 0x105)))
            struct.pack_into("<I", expected, row.slot * 4, row.target)
        trace.extend(((data, 2, 1, 0x19), (data, 4, 0, 0x19)))
        if writes != trace or cpu.mem_read(slots, len(expected)) != expected:
            raise SystemExit(f"{stem}: startup stores or registration table differ")
        check(f"{stem} stopped", self.word(vm + 0x14), 0)
        check(f"{stem} final IP", self.word(vm + 0x48) & 0xFFFF, 0x19)
        check(f"{stem} cleared command", self.word(data), 0)
        self.registered += len(rows)
        self.check_entries(stem, parsed, rows)

    def setup_selector(self):
        """Replay the cold and warm table copy, then the four isolated address updates."""
        cpu, addr = self.cpu, self.addr
        selector = addr["func_ov031_0216c328"]
        live = self.state + 0x7A0
        cache = addr["data_ov031_02186878"]
        writes = []

        def cache_write(uc, access, site, size, value, user):
            writes.append(site)

        for warm in (False, True):
            writes.clear()
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            hook = cpu.hook_add(UC_HOOK_MEM_WRITE, cache_write, begin=cache, end=cache + 23)
            try:
                self.run(addr["func_ov031_0216bb10"], addr["func_02036d28"])
            finally:
                cpu.hook_del(hook)
            if writes != ([] if warm else list(range(cache, cache + 24, 4))):
                raise SystemExit(f"story selector cache stores: {writes}")
            check("story overlay request", cpu.reg_read(UC_ARM_REG_R0), 47)
            check("story cached selector", self.word(cache), selector - 0x200)
            if cpu.mem_read(live, 24) != cpu.mem_read(cache, 24):
                raise SystemExit("story selector table copy differs")
            # Exercise the linked callbacks directly, outside the graphics setup.
            for index, name in enumerate((
                "func_ov031_02168898", "func_ov031_021688dc",
                "func_ov031_02168920", "func_ov031_02174294",
            )):
                self.call(name, 0x80, index)
                check("story selector update", self.word(live), selector - 0x180 + 0x80 * index)
            check("story selector ready", self.word(live), selector)

        for index in range(30):
            check("story slot", self.call("func_ov031_0216c328", index), index)
            check("alternative story slot", self.call("func_ov031_0216c36c", index), max(index, 1))

    def check_entries(self, stem, script, rows):
        """Keep each dispatcher case independent, including its VM data and command word."""
        cpu = self.cpu
        targets = {row.slot: row.target for row in rows}
        start, size = self.story_bss
        initial = bytes(cpu.mem_read(start, size))
        registers = cpu.context_save()
        try:
            self.branches.captions(stem, script)
            # Case, selector input, slot, return offsets from the selector and VM.
            for case, key, slot, selected, returned in (
                (3, 2, 2, 0xE8, 0x104),
                (5, 0, 0, 0x228, 0x24C),
                (8, 3, 3, 0x2EC, 0x310),
                (5, 0, 1, 0x228, 0x24C),
            ):
                if slot not in targets:
                    raise SystemExit(f"{stem}: missing registration for slot {slot}")
                cpu.mem_write(start, initial)
                cpu.context_restore(registers)
                if slot == 1:
                    # Explicit alternative selector fixture. No hardware choice assumed.
                    cpu.mem_write(self.state + 0x7A0, struct.pack("<I", self.addr["func_ov031_0216c36c"]))
                self.check_entry(stem, script, case, key, slot, targets[slot], selected, returned)
            loads = rpg_ws.map_loads(script.code, targets[0])
            if len(loads) > 1:
                cpu.mem_write(start, initial)
                cpu.context_restore(registers)
                with self.maps.isolated():
                    self.check_scene(stem, script, targets[0], loads)
            for row in rpg_ws.map_releases(script.code):
                cpu.mem_write(start, initial)
                cpu.context_restore(registers)
                with self.maps.isolated():
                    self.check_empty_release(stem, script, row)
            if stem in REPLACEMENTS:
                index, load, releases = REPLACEMENTS[stem]
                for release in releases or (None,):
                    cpu.mem_write(start, initial)
                    cpu.context_restore(registers)
                    with self.maps.isolated():
                        self.check_replacement(stem, script, index, load, release)
        finally:
            cpu.mem_write(start, initial)
            cpu.context_restore(registers)

    def until(self, pc, stop, *, limit=500000):
        # A stop may be inside a block translated by a previous case or pair.
        self.cpu.ctl_remove_cache(stop, stop + 4)
        self.run(pc, stop, limit=limit)

    def command(self, label, code, vm, data):
        ip = self.word(vm + 0x48) & 0xFFFF
        command = self.cpu.reg_read(UC_ARM_REG_R0)
        check(label + " command", self.word(data), command)
        check(label + " arguments", self.cpu.reg_read(UC_ARM_REG_R1), data + 4)
        store = (0x06C7, data - self.word(vm + 0x28), command)
        if not 6 <= ip <= len(code) or struct.unpack_from("<3H", code, ip - 6) != store:
            raise SystemExit(f"{label}: unexpected command store at IP {ip:#x}")
        return command, ip

    def check_entry(self, stem, script, case, key, slot, target, selected, returned):
        cpu, addr = self.cpu, self.addr
        code = script.code
        dispatch = addr["func_ov031_0216b0bc"]
        entry = addr["func_ov031_02162b4c"]
        handler = addr["func_ov031_02165678"]
        vm = addr["data_ov031_02198304"]
        data = self.word(vm + 0x24)
        label = f"{stem} case {case} slot {slot}"
        selector = self.word(self.state + 0x7A0)
        cpu.mem_write(self.state + 0x48, struct.pack("<I", case))
        cpu.mem_write(self.state + 0xCC, struct.pack("<II", 0x12345678, 0x5678ABCD))
        if case == 3:
            for offset in (0xEC, 0x218):
                cpu.mem_write(self.state + offset, b"\xA5" * 60)
        if case == 5:
            cpu.mem_write(self.state + 0x6E4, b"\xA5" * 4)
            cpu.mem_write(self.state + 0x710, b"\xA5" * 8)
        cpu.reg_write(UC_ARM_REG_SP, STACK)

        until = self.until
        until(dispatch, selector)
        check(label + " selector input", cpu.reg_read(UC_ARM_REG_R0), key)
        check(label + " selector caller", cpu.reg_read(UC_ARM_REG_LR), dispatch + selected)
        until(selector, dispatch + selected)
        check(label + " selected slot", cpu.reg_read(UC_ARM_REG_R0), slot)
        until(dispatch + selected, entry)
        check(label + " VM caller", cpu.reg_read(UC_ARM_REG_LR), dispatch + returned)
        check(label + " target", cpu.reg_read(UC_ARM_REG_R0), target)
        check(label + " argument", cpu.reg_read(UC_ARM_REG_R1), 0 if case == 3 else 0xABCD)
        check(label + " flag", cpu.reg_read(UC_ARM_REG_R2), 0)
        if case == 3:
            check(label + " copied state", self.word(self.state + 0xD0), 0x12345678)
            check(label + " reset state", self.word(self.state + 0x50), 0xFFFFFFFF)
            for offset in (0xEC, 0x218):
                if cpu.mem_read(self.state + offset, 60) != bytes(60):
                    raise SystemExit(f"{label}: uncleared array at +{offset:#x}")
        if case == 5:
            for offset in (0x6E4, 0x710, 0x714):
                check(label + " reset field", self.word(self.state + offset), 0)
            for offset in (0x6F8, 0x700, 0x704, 0x70C):
                bound = -0x3E8000 if offset < 0x704 else 0x3E8000
                check(label + " field bound", self.word(self.state + offset), bound & 0xFFFFFFFF)
        if case == 8:
            check(label + " cleared state", self.word(self.state + 0x48), 0)

        until(entry, entry + 0x14)
        check(label + " starting IP", self.word(vm + 0x48) & 0xFFFF, target)
        check(label + " running", self.word(vm + 0x14), 1)
        until(entry + 0x14, entry + 0x30)
        check(label + " first opcode", self.word(vm) & 0xFF, code[target])
        until(entry + 0x30, handler)
        command, ip = self.command(label, code, vm, data)
        if self.trace:
            print(f"{label} target={target:#06x} opcode={code[target]:#04x} command={command:#x} IP={ip:#06x}")
        if slot == 0:
            expected = rpg_ws.entry_label(script, target)
            if expected is not None:
                check(label + " label command", command, 3)
                self.check_label(stem, label, script, expected, handler, vm, data)
            elif stem == "duel02" and target == 0x4028:
                check(label + " initial command", command, 0x10A)
                check(label + " initial IP", ip, 0x558)
            elif command == 3:
                raise SystemExit(f"{label}: unrecognized command 3 entry")
        if command == 1:
            check(label + " exit argument", self.word(data + 4), 0)
            until(handler, dispatch + returned)
            check(label + " stopped", self.word(vm + 0x14), 0)
            check(label + " command cleared", self.word(data), 0)
            self.stops += 1
        self.entries += 1

    def check_label(self, stem, label, script, expected, handler, vm, data):
        """Check the stack-only copy and resume the VM up to its next command."""
        cpu = self.cpu
        offset, raw = expected
        base = self.word(vm + 0x28)
        copy = self.addr["func_ov031_02162c18"]
        check(label + " label pointer", base + self.word(data + 4), data + offset)
        self.until(handler, copy)
        check(label + " copy argument", cpu.reg_read(UC_ARM_REG_R0), data + 4)
        self.until(copy, copy + 0x18)
        sp = cpu.reg_read(UC_ARM_REG_SP)
        check(label + " copy source", cpu.reg_read(UC_ARM_REG_R1), data + offset)
        check(label + " copy destination", cpu.reg_read(UC_ARM_REG_R0), sp)
        if cpu.mem_read(data + offset, len(raw) + 1) != raw + b"\0":
            raise SystemExit(f"{label}: label changed before copy")
        cpu.mem_write(sp, b"\xA5" * 256)
        self.until(copy + 0x18, copy + 0x1C)
        if cpu.mem_read(sp, 256) != (raw + b"\0").ljust(256, b"\xA5"):
            raise SystemExit(f"{label}: unexpected command 3 copy")
        self.labels += 1
        self.until(copy + 0x1C, handler)
        command, ip = self.command(label, script.code, vm, data)
        next_command, next_ip = (0x901, 0x1D50) if stem == "debug_map_o" else (0x80, 0x1B7)
        check(label + " next command", command, next_command)
        check(label + " next IP", ip, next_ip)
        if self.trace:
            print(f"{label} label[{offset:#06x}]={raw.decode('shift_jis')!a} next={command:#x} IP={ip:#06x}")
        if command == 0x80:
            with self.maps.isolated():
                self.check_model(label, script, handler, base, data)

    def check_model(self, label, script, handler, base, data, *, expected_slot=None, kind="entry"):
        """Follow command 0x80 on an empty slot into the overlay 28 model loader."""
        cpu, addr = self.cpu, self.addr
        index, *arguments = struct.unpack("<10I", cpu.mem_read(data + 4, 40))
        paths = rpg_ws.resource_paths(script.data)
        names = []
        for arg in arguments:
            if not arg:
                names.append(None)
                continue
            raw = paths.get(base + arg - data)
            if not raw or len(raw) >= 256 or cpu.mem_read(base + arg, len(raw) + 1) != raw + b"\0":
                raise SystemExit(f"{label}: unexpected model argument {arg:#x}")
            names.append(raw.decode("ascii"))
        if expected_slot is not None:
            check(label + " map slot", index, expected_slot)
        if not names[0] or index >= 25 or (expected_slot is None and index not in (0, 7)):
            raise SystemExit(f"{label}: unsupported first model or slot {index}")
        slot = addr["data_ov031_021c7ac8"] + index * 0x130
        if cpu.mem_read(slot + 4, 16) != bytes(16):
            raise SystemExit(f"{label}: nonempty model slot {index}")
        prepare = addr["func_ov031_0217173c"]
        self.until(handler, prepare)
        regs = [cpu.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        stack = struct.unpack("<6I", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 24))
        if [*regs, *stack] != [index, *(base + arg if arg else 0 for arg in arguments)]:
            raise SystemExit(f"{label}: incorrect command 0x80 arguments")
        model = rpg_refs.converted_path(names[0], "/RPG3D_MAP/", False)
        companion = names[1] or names[2]
        animation = rpg_refs.converted_path(companion, "/RPG3D_MAP_ANIM/", False) if companion else None
        if len(model) >= 256 or (animation and len(animation) >= 256):
            raise SystemExit(f"{label}: converted path too long")
        self.until(prepare, addr["func_ov028_02150184"])
        sp = cpu.reg_read(UC_ARM_REG_SP)
        saved = names[0].encode("ascii") + b"\0"
        if cpu.mem_read(addr["data_ov031_021c69c8"], len(saved)) != saved:
            raise SystemExit(f"{label}: original model path differs")
        check(label + " model context", cpu.reg_read(UC_ARM_REG_R0), self.word(self.state))
        self.expect(UC_ARM_REG_R1, sp + 0x10C, model)
        if animation:
            self.expect(UC_ARM_REG_R2, sp + 0xC, animation)
            if expected_slot is None:
                self.animations.append(animation)
        else:
            check(label + " no animation", cpu.reg_read(UC_ARM_REG_R2), 0)
        check(label + " model flags", cpu.reg_read(UC_ARM_REG_R3), 0)
        if expected_slot is None:
            self.models.append(model)
            self.references += sum(n is not None for n in names)
        if self.trace:
            print(f"{label} model[{index}]={model} animation={animation}")
        return self.maps.load(label, index, slot, names, model, animation, kind=kind)

    def start_map_window(self, ip, data, argument=0):
        check("pending map command", self.word(data), 0)
        self.cpu.reg_write(UC_ARM_REG_R0, ip)
        self.cpu.reg_write(UC_ARM_REG_R1, argument)
        self.cpu.reg_write(UC_ARM_REG_R2, 0)
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.until(self.addr["func_ov031_02162b4c"], self.addr["func_ov031_02165678"])

    def check_scene(self, stem, script, target, loads):
        """Run the entire initial sequence without jumping between calls or resetting the pools."""
        vm = self.addr["data_ov031_02198304"]
        base, data = self.word(vm + 0x28), self.word(vm + 0x24)
        handler = self.addr["func_ov031_02165678"]
        copy = self.addr["func_ov031_02162c18"]
        returned = self.addr["func_ov031_02162b4c"] + 0x48
        self.start_map_window(target, data)
        command, ip = self.command(stem, script.code, vm, data)
        check("scene label command", command, 3)
        check("scene label IP", ip, 0xDD)
        self.until(handler, copy)
        resume = copy
        for row in loads:
            label = f"{stem} scene call {row.call:#06x}"
            self.until(resume, handler)
            command, ip = self.command(label, script.code, vm, data)
            check(label + " command", command, 0x80)
            check(label + " IP", ip, 0x1B7)
            if struct.unpack("<9I", self.cpu.mem_read(data + 8, 36)) != row.arguments:
                raise SystemExit(f"{label}: map arguments differ from bytecode")
            self.check_model(label, script, handler, base, data, expected_slot=row.slot, kind="scene")
            self.until(self.addr["func_ov031_02162c88"] + 0x10C, returned)
            resume = returned
        self.branches.check(stem, script)
        self.maps.check_scene(data + 4)
        if self.trace:
            print(f"{stem} scene OK, {len(loads)} independent slot releases and full reset")

    def check_empty_release(self, stem, script, row):
        """Verify the literal slot and the real release target of each direct call."""
        vm = self.addr["data_ov031_02198304"]
        data = self.word(vm + 0x24)
        self.start_map_window(row.start, data)
        command, ip = self.command(f"{stem} call {row.call:#x}", script.code, vm, data)
        check("empty map command", command, 0x81)
        check("empty map command IP", ip, 0x1D3)
        check("empty map argument", self.word(data + 4), row.slot)
        self.until(self.addr["func_ov031_02165678"], self.addr["func_ov031_02162b4c"] + 0x48)
        self.maps.check_single_release(row.slot)
        # Stop before the VM clears the command, then read the same two
        # words through its halfword reader, relative to the aligned base.
        offset = data - self.word(vm + 0x28)
        for i, half in enumerate((0x81, 0, row.slot, 0)):
            check("VM release data", self.call("func_ov031_0215f760", offset + 2 * i), half)
        self.maps.empty_calls += 1

    def check_replacement(self, stem, script, index, load, release):
        """Run stock command windows without restoring the heap between the load and release."""
        cpu, addr, word = self.cpu, self.addr, self.word
        vm = addr["data_ov031_02198304"]
        base, data = word(vm + 0x28), word(vm + 0x24)
        entry = addr["func_ov031_02162b4c"]
        handler = addr["func_ov031_02165678"]
        returned = entry + 0x48
        label = f"{stem} map window {release if release is not None else load:#06x}"

        def expect(command, ip, argument):
            actual, position = self.command(label, script.code, vm, data)
            check(label + " command", actual, command)
            check(label + " IP", position, ip)
            check(label + " argument", word(data + 4), argument)

        def load_slot():
            expect(0x80, 0x1B7, index)
            self.check_model(label, script, handler, base, data, expected_slot=index, kind="replacement")
            self.until(addr["func_ov031_02162c88"] + 0x10C, returned)

        def release_slot():
            expect(0x81, 0x1D3, index)
            self.until(handler, returned)
            self.maps.check_single_release(index)
            self.maps.cycles += 1

        def wait(ticks):
            self.until(returned, handler)
            expect(0xA01, 0x1F48, ticks)
            self.until(handler, RETURN)
            check("wait cleared command", word(data), 0)
            self.maps.check_wait(vm, ticks)
            self.maps.waits += 1
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            cpu.reg_write(UC_ARM_REG_LR, RETURN)
            self.until(addr["func_ov031_02162bcc"], handler)
            check("resumed VM", word(vm + 0x14), 1)

        self.start_map_window(load, data)
        if release is None:
            # These two scripts run the entire sequence without an IP change.
            for cycle in range(3):
                if cycle:
                    wait(15)
                    self.maps.replacements += 1
                load_slot()
                wait(15)
                release_slot()
        else:
            # Finish the VM's command clear before supplying the second IP.
            load_slot()
            self.until(returned, entry + 0x54)
            self.start_map_window(release, data)
            release_slot()
            wait(1)
            load_slot()
            self.maps.replacements += 1
            self.maps.release_all()
        if self.trace:
            print(f"{label} OK, slot {index}, " + ("three cycles" if release is None else "one replacement"))

    def story_requests(self, stem, direct):
        """Run case 4 with a synthetic story path and no previous script in memory."""
        cpu, addr = self.cpu, self.addr
        story = addr["gStorySave"] + 4
        raw = f"data/{stem}.ws".encode("ascii") + b"\0"
        if len(raw) > 32 or not re.fullmatch(r"[a-z0-9_]+", stem):
            raise ValueError(f"invalid story script name {stem!r}")
        cpu.mem_write(story, raw.ljust(32, b"\xa5"))
        cpu.mem_write(addr["data_ov028_0215c64c"], struct.pack("<I", direct))
        cpu.mem_write(addr["data_ov031_021bcb24"] + 0x48, struct.pack("<I", 4))
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        # The dispatcher uses 0x48 bytes and the loader reserves another 0x218.
        buffer = STACK - 0x260
        reader = addr["func_ov031_0216ac20"]
        # The previous case executed this block. Stop at its entry again before tracing the read.
        cpu.ctl_remove_cache(reader, reader + 4)
        self.run(addr["func_ov031_0216b0bc"], reader)
        prefix = "/Data/RPG_SCRIPT_J/" if direct else "/RPG_SCRIPT_J/"
        script = prefix + stem + (".ws" if direct else ".LZws")
        # 0x02166A7C removes six characters even when the suffix is only ".mes".
        message = (prefix + stem + (".mes" if direct else ".LZmes"))[:-6] + ".LZmes"
        if direct:
            # There are no direct-mode payloads in the PAC. Trace only the two requests.
            saved = cpu.context_save()
            opened = addr["FS_OpenFile"]
            cpu.ctl_remove_cache(opened, opened + 4)
            self.request(reader, direct, buffer, message)
            cpu.context_restore(saved)
            cpu.ctl_remove_cache(opened, opened + 4)
            self.request(cpu.reg_read(UC_ARM_REG_LR), direct, buffer, script)
        else:
            self.load_pair(stem, reader, message, script)
        if cpu.mem_read(story, 32) != raw.ljust(32, b"\xa5"):
            raise SystemExit(f"modified story path for {stem}")
        return message, script


def sprite_cases(files, refs):
    """Check two immediate arguments in debug_map_o, including the shared 0x550 stub."""
    name = "debug_map_o.lzws"
    members = dict(pac.parse_pac(files[rpg_refs.ROOT + rpg_refs.SCRIPTS]))
    script = rpg_ws.parse(members[name])
    code = rpg_ws.instructions(script.code)
    # The script engine addresses data relative to the preceding 16-byte boundary.
    pad = (len(script.code) + len(script.code) % 2) % 16
    for pc, text, value in (
        (0x2FD6, "xor ax, ax", None), (0x2FDA, "mov cx, imm16", pad + 0x204A),
        (0x2FDF, "call target16", 0x2DE1), (0x3135, "mov ax, imm16", pad + 0x205E),
        (0x313A, "xor cx, cx", None), (0x313E, "call target16", 0x2DE1),
        (0x2DE7, "mov di, cx", None), (0x2DEC, "test ax, ax", None),
        (0x2DEE, "je target8", 0x2E29), (0x2DF0, "xor bx, bx", None),
        (0x2DF2, "call target16", 0x1730), (0x2E29, "test di, di", None),
        (0x2E2E, "mov ax, di", None), (0x2E30, "mov bx, imm16", 1),
        (0x2E33, "call target16", 0x1730), (0x1734, "mov word ptr [0x12], ax", None),
        (0x173B, "mov ax, bx", None), (0x173E, "mov word ptr [0x16], ax", None),
        (0x1745, "mov word ptr [0xe], imm16", 0x550), (0x174B, "mov word ptr [0x10], imm16", 0),
    ):
        ins = code.get(pc)
        if not ins or (ins.text, ins.value) != (text, value):
            raise ValueError(f"{name}: unexpected 0x550 argument or stub at {pc:#x}")
    data = bytes(pad) + script.data
    return [(refs[name, offset].path, data, pad, offset, slot) for offset, slot in ((0x204A, 1), (0x205E, 0))]


class GraphicsReplay(Replay):
    """Provide decoded PAC members at the packed and direct file boundaries."""

    BUFFERS = (0x02300000, 0x02320000, 0x02340000, 0x02360000, 0x02380000, 0x023A0000)
    ALLOCATE = "func_ov028_0214c8e4"
    RELEASE = "func_ov028_0214c940"
    DIRECT = ("FS_OpenFile", "func_020812b4", ALLOCATE, "FS_ReadFile", "FS_CloseFile")
    PACKED = ("File_GetStoredSize", "File_Load")

    def __init__(self, root, members):
        super().__init__(root)
        self.members = members
        for name in (*self.DIRECT, *self.PACKED, self.RELEASE, "Sound_Update", "OS_WaitVBlankIntr", *self.HOOKS):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.intercept, name, begin=pc, end=pc)

    def begin(self, requests, buffers, direct, *, packed=None, first_only=False):
        self.first_only = first_only
        self.pending = list(zip(requests, buffers, self.BUFFERS[:len(requests)], packed or requests, strict=True))
        self.calls, self.transfers, self.released = [], [], []
        self.cpu.mem_write(self.addr["data_ov028_0215c64c"], struct.pack("<I", direct))
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)

    def allocate(self, size):
        check("direct graphics allocation", size, len(self.raw))
        return self.address

    def intercept(self, cpu, pc, size, name):
        x, y, z = (cpu.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        if name in ("File_GetStoredSize", "File_Load", "FS_OpenFile"):
            if not self.pending:
                raise SystemExit(f"extra graphics request at {pc:#x}")
            path, buffer, self.address, member = self.pending[0]
            self.expect(UC_ARM_REG_R1 if name == "FS_OpenFile" else UC_ARM_REG_R0, buffer, path)
            if name != "File_GetStoredSize":
                if self.first_only:
                    cpu.emu_stop()
                    return
                self.pending.pop(0)
                self.raw = self.members[member.lstrip("/").lower()]
                if name == "File_Load":
                    check("graphics alignment", y, 4)
                    check("graphics group", z, 0)
                    cpu.mem_write(self.address, self.raw)
                    result = self.address
                else:
                    result = 1
        elif name == "func_020812b4":
            result = len(self.raw)
        elif name == self.ALLOCATE:
            result = self.allocate(x)
        elif name == "FS_ReadFile":
            check("direct graphics buffer", y, self.address)
            check("direct graphics length", z, len(self.raw))
            cpu.mem_write(y, self.raw)
            result = z
        elif name == self.RELEASE:
            self.released.append(x)
        elif name in self.HOOKS:
            result = self.transfer(name, x, y, z, cpu.reg_read(UC_ARM_REG_R3))
        self.calls.append(name)
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))


class SpriteReplay(GraphicsReplay):
    ANIMATOR = 0x02390000
    CREATE = "func_ov028_0214cad0"
    TILES = "NNS_G2dLoadImage1DMapping"
    PALETTE = "func_02040068"
    HOOKS = (CREATE, TILES, PALETTE)

    def transfer(self, name, x, y, z, w):
        if name == self.CREATE:
            check("sprite animation count", x, 1)
            return self.ANIMATOR
        self.transfers.append((name, x, y, z) if name == self.TILES else (name, x, z, w))
        return 0

    def load(self, path, direct, *, data=None, pad=0, offset=0x100, slot=0, radar=False, first_only=False):
        cpu, addr = self.cpu, self.addr
        requests = rpg_refs.sprite_requests(path)
        if len(requests[0]) >= 256:
            raise ValueError(f"sprite path exceeds the stack buffer: {path!r}")
        if radar:
            start = addr["func_ov031_02169ec4"]
            stop = start + 0x54
            outputs = (0x021BCA9C, 0x021BCAA0, 0x021BCA4C, 0x021BCA54, 0x021BCA40)
            tile, palette = 0x1C300, 0x600
            self.buffer = STACK - 0x18C
        else:
            if data is None:
                data = bytes(offset) + path.encode("ascii") + b"\0"
            cpu.mem_write(SCRIPT_DATA, data)
            cpu.mem_write(SCRIPT_DATA + pad, struct.pack("<III", 0x550, pad + offset, slot))
            cpu.mem_write(addr["data_ov031_02198304"] + 0x28, struct.pack("<I", SCRIPT_DATA))
            cpu.reg_write(UC_ARM_REG_R0, 0x550)
            cpu.reg_write(UC_ARM_REG_R1, SCRIPT_DATA + pad + 4)
            start = addr["func_ov031_02165678"]
            stop = addr["func_ov031_02173664"] + 0xD8
            outputs = (0x021C9970, 0x021C9980, 0x021C9884, 0x021C988C, 0x021C989C)
            tile, palette = slot * 0xE000, slot * 0x200
            self.buffer = STACK - 0x26C
        self.begin(requests, [self.buffer] * 4, direct, first_only=first_only)
        pointers = [addr[f"data_ov031_{symbol:08x}"] + slot * 4 for symbol in outputs]
        for pointer in pointers:
            cpu.mem_write(pointer, bytes(4))
        cpu.mem_write(self.buffer, b"\xcc" * 256)
        if first_only:
            # A missing cell bank cannot be passed to the linked animation initializer.
            cpu.emu_start(start, stop, count=20000)
            check("first sprite request", cpu.reg_read(UC_ARM_REG_PC), addr["FS_OpenFile" if direct else "File_Load"])
            self.expect(UC_ARM_REG_R1 if direct else UC_ARM_REG_R0, self.buffer, requests[0])
            return requests[:1]
        self.run(start, stop)
        io = self.DIRECT if direct else self.PACKED
        sync = ("Sound_Update", "OS_WaitVBlankIntr")
        expected = [*io, *io, self.CREATE, *io, *sync, self.TILES, self.RELEASE, *io, *sync, self.PALETTE, self.RELEASE]
        cells, animation, tiles, colors = self.BUFFERS[:4]
        if self.calls != expected or self.pending or self.released != [tiles, colors]:
            raise SystemExit(f"{path}: sprite calls {self.calls}, pending {self.pending}, released {self.released}")
        if self.transfers != [(self.TILES, tiles + 0x18, tile, 2), (self.PALETTE, colors + 0x18, palette, 2)]:
            raise SystemExit(f"{path}: sprite transfers {self.transfers}")
        for pointer, value in zip(pointers, (cells, animation, cells + 0x18, animation + 0x18, self.ANIMATOR)):
            check(f"{path} sprite output", struct.unpack("<I", cpu.mem_read(pointer, 4))[0], value)
        return requests


def multicell_cases(files, refs):
    """Read the three runs of immediate AX arguments and check the matching unload calls."""
    scripts = dict(pac.parse_pac(files[rpg_refs.ROOT + rpg_refs.SCRIPTS]))
    cases = []
    for name, runs, clears in (
        ("black01.lzws", ((0x3FC3, 8),), (0x4031, 0x404A)),
        ("duel02.lzws", ((0x35A6, 7), (0x3DEE, 7)), (0x3625, 0x3E75)),
    ):
        cases.extend(multicell_arguments(name, rpg_ws.parse(scripts[name]), refs, runs, clears))
    return cases


def multicell_arguments(name, script, refs, runs, clears):
    code = rpg_ws.instructions(script.code)
    pad = (len(script.code) + len(script.code) % 2) % 16
    data = bytes(pad) + script.data

    def require(pc, text, value=None):
        ins = code.get(pc)
        if not ins or (ins.text, ins.value) != (text, value):
            raise ValueError(f"{name}: unexpected 0x380 instruction at {pc:#x}")

    require(0x1669, "xor bx, bx")
    require(0x166B, f"mov word ptr [{pad + 4}], ax")
    require(0x166E, "mov word ptr [0xa], bx" if pad == 4 else "mov word ptr [6], bx")
    require(0x1672, f"mov word ptr [{pad}], imm16", 0x380)
    require(0x1678, f"mov word ptr [{pad + 2}], imm16", 0)
    for pc in clears:
        require(pc, "xor ax, ax")
        require(pc + 2, "call target16", 0x1669)
    for first, count in runs:
        for pc in range(first, first + count * 8, 8):
            ins = code.get(pc)
            if not ins or ins.text != "mov ax, imm16" or not ins.value:
                raise ValueError(f"{name}: missing 0x380 argument at {pc:#x}")
            require(pc + 3, "call target16", 0x1669)
            ref = refs.get((name, ins.value - pad))
            if not ref:
                raise ValueError(f"{name}: invalid multicell pointer at {pc:#x}")
            yield name, pc, ref.path, data, pad, ins.value


class MulticellBuffers(GraphicsReplay):
    """Keep the per-node allocation separate from the six resource buffers."""

    WORK = 0x023C0000
    STRIDE = 0x5C
    BEGIN, END = "func_02041fa0", "func_020420c4"
    PUSH, POP = "func_020424d8", "func_020426e4"
    TRANSLATE, DRAW = "func_02042734", "func_02041c5c"
    DRAW_HOOKS = (BEGIN, END, PUSH, POP, TRANSLATE, DRAW)

    def word(self, address):
        return struct.unpack("<I", self.cpu.mem_read(address, 4))[0]

    def store(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value))

    def allocate(self, size):
        if self.cpu.reg_read(UC_ARM_REG_LR) == self.addr["func_ov031_02167304"] + 0x28:
            check("multicell animation bytes", size, self.slots * self.STRIDE)
            self.cpu.mem_write(self.WORK - len(GUARD), GUARD + bytes(size) + GUARD)
            return self.WORK
        return super().allocate(size)

    def transfer(self, name, x, y, z, w):
        if name == self.BEGIN:
            check("multicell renderer", x, self.addr["data_ov031_021b8534"])
            self.store(self.addr["data_0212a7e0"] + 8, x)
        elif name == self.TRANSLATE:
            self.transfers.append((name, x, y, z))
        elif name == self.DRAW:
            self.transfers.append((name, x, self.word(x + 0x1C)))
        return 0

    def expected_draw(self, nodes, animation, cells, work, origin):
        expected = [self.BEGIN, self.PUSH, self.TRANSLATE]
        draws = [(self.TRANSLATE, origin[0] << 12, origin[1] << 12, 0)]
        for sequence, x, y, flags in nodes:
            slot = work + (flags >> 8) * self.STRIDE
            check("multicell slot bank", self.word(slot + 0x34), cells + 0x18)
            expected.extend((self.PUSH, self.TRANSLATE, self.DRAW, self.POP))
            draws.append((self.TRANSLATE, (x << 12) & 0xFFFFFFFF, (y << 12) & 0xFFFFFFFF, 0))
            draws.append((self.DRAW, slot, animation + 0x30 + sequence * nanr.SEQUENCE.size))
        return [*expected, self.POP, self.END], draws


class MulticellReplay(MulticellBuffers):
    """Run the RPG loader, group selection and the draw branch of the field update."""

    TILES, PALETTE = SpriteReplay.TILES, SpriteReplay.PALETTE
    HOOKS = (TILES, PALETTE, *MulticellBuffers.DRAW_HOOKS)

    def transfer(self, name, x, y, z, w):
        if name == self.TILES:
            check("multicell tile proxy", w, self.addr["data_ov031_021b841c"])
            self.transfers.append((name, x, y, z))
        elif name == self.PALETTE:
            check("multicell palette proxy", self.word(self.cpu.reg_read(UC_ARM_REG_SP)),
                  self.addr["data_ov031_021b83d0"])
            self.transfers.append((name, x, z, w))
        else:
            return super().transfer(name, x, y, z, w)
        return 0

    def frame(self):
        # The surrounding field loop uses unrelated 3D and input state.
        base = self.addr["func_ov031_0216bd60"]
        self.run(base + 0x80, base + 0xAC)

    def command(self, pad, pointer):
        cpu = self.cpu
        cpu.mem_write(SCRIPT_DATA + pad, struct.pack("<II", 0x380, pointer))
        cpu.reg_write(UC_ARM_REG_R0, 0x380)
        cpu.reg_write(UC_ARM_REG_R1, SCRIPT_DATA + pad + 4)
        self.run(self.addr["func_ov031_02165678"], RETURN)

    def load(self, path, data, pad, pointer, direct):
        cpu, addr = self.cpu, self.addr
        requests = rpg_refs.multicell_requests(path)
        keys = [req.lstrip("/").lower() for req in requests]
        if len(requests[0]) >= 256 or not all(key in self.members for key in keys):
            raise ValueError(f"incomplete or oversized 0x380 set for {path!r}")
        groups, positions = multicell.layout(self.members[keys[2]], multicell.sequence_count(self.members[keys[1]]))
        sequences, _ = nanr.parse(self.members[keys[3]], groups, nanr.NMAR)
        if groups != 1 or len(sequences) != 1 or len(sequences[0].frames) != 1 or sequences[0].playback != 1:
            raise ValueError(f"{path}: expected a single non-looping multicell frame")
        duration, _ = sequences[0].frames[0]
        nodes = [multicell.NODE.unpack_from(self.members[keys[2]], pos) for pos in positions.values()]
        self.slots = len({flags >> 8 for _, _, _, flags in nodes})
        owner = addr["data_ov031_021bca08"]
        animator = addr["data_ov031_021bcac0"]
        # Exercise both ends of the ten-entry work table.
        index = 9 if direct else 0
        work = addr["data_ov031_021b8440"] + 4 * index
        self.begin(requests, [STACK - 0x164] * 6, direct)
        cpu.mem_write(addr["data_ov031_021b8440"], b"\xCC" * 40)
        self.run(addr["func_ov031_021672a4"], RETURN)
        if cpu.mem_read(addr["data_ov031_021b8440"], 40) != bytes(40):
            raise SystemExit("multicell work table not cleared")
        cpu.reg_write(UC_ARM_REG_R0, index)
        self.run(addr["func_ov031_021672c8"], RETURN)
        cpu.mem_write(SCRIPT_DATA, data)
        self.store(addr["data_ov031_02198304"] + 0x28, SCRIPT_DATA)
        self.command(pad, pointer)
        io = self.DIRECT if direct else self.PACKED
        sync = ("Sound_Update", "OS_WaitVBlankIntr")
        expected = [*io * 4, self.ALLOCATE, *io, *sync, self.TILES, self.RELEASE,
                    *io, *sync, self.PALETTE, self.RELEASE]
        cells, animation, group, timeline, tiles, colors = self.BUFFERS
        if self.pending or self.calls != expected or self.released != [tiles, colors]:
            raise SystemExit(f"{path}: multicell calls {self.calls}, pending {self.pending}, released {self.released}")
        if self.transfers != [(self.TILES, tiles + 0x18, 0, 2), (self.PALETTE, colors + 0x18, 0, 2)]:
            raise SystemExit(f"{path}: multicell transfers {self.transfers}")
        check("multicell path", self.word(owner + 8), SCRIPT_DATA + pointer)
        for offset, bank in zip((0x2C, 0x0C, 0x3C, 0x40), self.BUFFERS[:4]):
            check("retained multicell bank", self.word(owner + offset), bank)
        check("multicell work table", self.word(work), self.WORK)
        for offset, value in ((0x1C, timeline + 0x30), (0x34, group + 0x2C),
                              (0x38, animation + 0x18), (0x40, self.WORK), (0x44, group + 0x18)):
            check(f"multicell animator +{offset:#x}", self.word(animator + offset), value)

        self.check_draw(nodes, animation, cells, path)
        self.check_duration(animator, duration)
        for edge in (self.WORK - len(GUARD), self.WORK + self.slots * self.STRIDE):
            if cpu.mem_read(edge, len(GUARD)) != GUARD:
                raise SystemExit(f"{path}: multicell allocation overrun")
        self.clear(pad, direct, owner, index, work, path)
        return duration, nodes

    def check_draw(self, nodes, animation, cells, path):
        self.calls.clear()
        self.transfers.clear()
        self.frame()
        expected, draws = self.expected_draw(nodes, animation, cells, self.WORK, (128, 96))
        if self.calls != expected or self.transfers != draws:
            raise SystemExit(f"{path}: multicell draw {self.calls}, submissions {self.transfers}")

    def clear(self, pad, direct, owner, index, work, path):
        self.begin([], [], direct)
        self.command(pad, 0)
        self.frame()
        check("cleared multicell path", self.word(owner + 8), 0)
        if self.calls != [self.RELEASE] * 4 or self.released != list(self.BUFFERS[:4]):
            raise SystemExit(f"{path}: multicell unload {self.calls}, released {self.released}")
        # Command 0x380 leaves the slot allocation to a separate cleanup helper.
        check("retained multicell work", self.word(work), self.WORK)
        self.begin([], [], direct)
        self.cpu.reg_write(UC_ARM_REG_R0, index)
        self.run(self.addr["func_ov031_021672d8"], RETURN)
        check("released multicell work", self.word(work), 0)
        if self.released != [self.WORK]:
            raise SystemExit(f"{path}: multicell work release {self.released}")

    def check_duration(self, animator, duration):
        # The draw branch already advanced one tick. Skip to the last active tick.
        if duration > 1:
            check("first multicell tick", self.word(animator + 0x10), 0x1000)
            for delta, elapsed in ((duration - 2, 1), (1, duration - 1)):
                if not delta:
                    continue
                check("multicell still active", self.word(animator + 12), 1)
                check("multicell time before advance", self.word(animator + 0x10), elapsed << 12)
                self.cpu.reg_write(UC_ARM_REG_R0, animator)
                self.cpu.reg_write(UC_ARM_REG_R1, delta << 12)
                self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
                self.run(self.addr["func_02040e24"], RETURN, limit=400000)
        check("multicell stopped", self.word(animator + 12), 0)
        check("multicell elapsed ticks", self.word(animator + 0x30) & 0xFFFF, duration)


def background_cases(files, refs):
    """Resolve the four entries indexed by the std04 caller of command 0x400."""
    name = "std04.lzws"
    script = rpg_ws.parse(dict(pac.parse_pac(files[rpg_refs.ROOT + rpg_refs.SCRIPTS]))[name])
    code = rpg_ws.instructions(script.code)
    pad = (len(script.code) + len(script.code) % 2) % 16
    for pc, text, value in (
        (0x6813, "mov bx, word ptr [0x3606]", None), (0x6817, "shl bx, 1", None),
        (0x6819, "mov ax, word ptr [bx + 0x22d0]", None), (0x681D, "call target16", 0x1686),
        (0x1687, "cdq", None), (0x1688, "mov word ptr [0x10], ax", None),
        (0x168B, "mov word ptr [0x12], dx", None), (0x168F, "mov word ptr [0xc], imm16", 0x400),
        (0x1695, "mov word ptr [0xe], imm16", 0),
    ):
        ins = code.get(pc)
        if pad != 12 or not ins or (ins.text, ins.value) != (text, value):
            raise ValueError(f"{name}: unexpected 0x400 argument or stub at {pc:#x}")
    data = bytes(pad) + script.data
    cases = []
    for row, pointer in enumerate(struct.unpack_from("<4H", data, 0x22D0)):
        ref = refs.get((name, pointer - pad))
        if pointer >= 0x8000 or not ref:
            raise ValueError(f"{name}: invalid background pointer {pointer:#x} in row {row}")
        cases.append((ref.path, data, pointer))
    return cases


def literal_backgrounds(files):
    """Collect direct 0x400 arguments once per ROM, keeping their original DS offsets."""
    cases = []
    for name, blob in pac.parse_pac(files[rpg_refs.ROOT + rpg_refs.SCRIPTS]):
        if not name.endswith(".lzws"):
            continue
        script = rpg_ws.parse(blob)
        prefix = (len(script.code) + 1) & 14
        data = bytes(prefix) + script.data
        for row in rpg_ws.background_calls(script):
            cases.append((row.stem.decode("ascii"), data, row.offset + prefix))
    return cases


class BackgroundReplay(GraphicsReplay):
    """Trace the sub BG3 setup through both DMA requests and the screen map copy."""

    FLUSH = "DC_FlushRange"
    COPY = "func_02088f58"
    HOOKS = (FLUSH, COPY)
    SCREEN = 0x0620F800
    CONTROL = 0x0400100E
    CONTEXT = 0x02260000

    def __init__(self, root, members):
        super().__init__(root, members)
        self.cpu.mem_map(0x04000000, 0x2000)
        self.cpu.mem_map(0x06200000, 0x20000)
        self.cpu.mem_write(self.addr["data_ov028_0215c650"], struct.pack("<I", self.CONTEXT))

    def transfer(self, name, x, y, z, w):
        self.transfers.append((x, y) if name == self.FLUSH else (x, y, z, w))
        if name == self.COPY:
            payload = self.payloads.get(z)
            if payload is None or w != len(payload) or self.cpu.mem_read(y, w) != payload:
                raise SystemExit(f"unexpected background data for {z:#x} from {y:#x}, size {w:#x}")
        return 0

    def load(self, path, data, pointer, direct):
        cpu, addr = self.cpu, self.addr
        requests = rpg_refs.background_requests(path, direct)
        packed = rpg_refs.background_requests(path, False)
        if any(len(req) >= 256 for req in packed):
            raise ValueError(f"background path exceeds the stack buffer: {path!r}")
        colors, tiles, screen = background_payloads(path, self.members)
        self.payloads = {0x05000400: colors, 0x06214000: tiles}

        # Palette and tile wrappers use one more stack frame than the map loader.
        buffers = (STACK - 0x198, STACK - 0x198, STACK - 0x188)
        self.begin(requests, buffers, direct, packed=packed)
        cpu.mem_write(SCRIPT_DATA, data)
        cpu.mem_write(SCRIPT_DATA + 12, struct.pack("<II", 0x400, pointer))
        cpu.mem_write(addr["data_ov031_02198304"] + 0x28, struct.pack("<I", SCRIPT_DATA))
        cpu.mem_write(self.CONTEXT, bytes(16))
        cpu.mem_write(self.CONTROL, bytes(2))
        # A previous row can use exactly the same map. Force every byte to change.
        inverse = bytes(value ^ 0xFF for value in screen)
        cpu.mem_write(self.SCREEN - len(GUARD), GUARD + inverse + GUARD)
        cpu.reg_write(UC_ARM_REG_R0, 0x400)
        cpu.reg_write(UC_ARM_REG_R1, SCRIPT_DATA + 16)
        self.run(addr["func_ov031_02165678"], RETURN, limit=150000)
        check("background return", cpu.reg_read(UC_ARM_REG_R0), 0)
        check("sub BG3 control", struct.unpack("<H", cpu.mem_read(self.CONTROL, 2))[0], 0x1F94)
        io = self.DIRECT if direct else self.PACKED
        expected = [*(io * 3), "Sound_Update", "OS_WaitVBlankIntr", self.FLUSH, self.COPY,
                    self.FLUSH, self.COPY, self.FLUSH, *([self.RELEASE] * 3)]
        if self.calls != expected or self.pending or self.released != list(self.BUFFERS[:3]):
            raise SystemExit(f"{path}: background calls {self.calls}, pending {self.pending}, released {self.released}")
        palette, graphics, cells = self.BUFFERS[:3]
        if self.transfers != [
            (palette + 0x28, 0x200), (3, palette + 0x28, 0x05000400, 0x200),
            (graphics + 0x30, len(tiles)), (3, graphics + 0x30, 0x06214000, len(tiles)),
            (cells + 0x24, 0x600),
        ]:
            raise SystemExit(f"{path}: background transfers {self.transfers}")
        expected_map = GUARD + screen + GUARD
        if cpu.mem_read(self.SCREEN - len(GUARD), len(expected_map)) != expected_map:
            raise SystemExit(f"{path}: unexpected sub BG3 map or guard bytes")
        return requests


def graphics_members(files, folders=("RPG2D", "RPG2D_BU")):
    members = {}
    for folder in folders:
        for name, blob in pac.parse_pac(files[rpg_refs.ROOT + folder + ".pac"]):
            if name.lower().endswith((".lzncer", ".lznanr", ".lzncgr", ".lznclr", ".lznscr", ".lznmcr", ".lznmar")):
                raw = lz.decompress(blob)
                if len(raw) > 0x20000:
                    raise ValueError(f"{folder}/{name} exceeds the graphics test buffer")
                members[f"{folder}/{name}".lower()] = raw
    return members


def verify_sprites(root, refs, members, cases):
    replay = SpriteReplay(root, members)
    paths = sorted({ref.path for ref in refs.values() if "." not in ref.path})
    complete = {p for p in paths if all(req.lstrip("/").lower() in members for req in rpg_refs.sprite_requests(p))}
    for direct in (False, True):
        replay.load("data/rader_pc", direct, radar=True)
        for path in paths:
            replay.load(path, direct, first_only=path not in complete)
        for path, data, pad, offset, slot in cases:
            if path not in complete:
                raise ValueError(f"debug_map_o {offset:#06x}: incomplete 0x550 sprite set for {path!r}")
            requests = replay.load(path, direct, data=data, pad=pad, offset=offset, slot=slot)
            print(f"debug_map_o {offset:#06x} flag={int(direct)} 0x550 slot {slot}: {', '.join(requests)}")
    print(f"{root} sprites OK: {len(complete)} complete sets, {len(paths) - len(complete)} first requests only per flag")


def verify_story(root, files, trace=()):
    replay = StoryReplay(root, files, trace=bool(trace))
    names = set(replay.members)
    stems = sorted(name[:-5] for name in names if name.endswith(".lzws"))
    if not stems or names != {stem + suffix for stem in stems for suffix in (".lzws", ".lzmes")}:
        raise ValueError("expected paired story scripts and message lists")
    if trace:
        missing = sorted(set(trace) - set(stems))
        if missing:
            raise ValueError(f"unknown story scripts: {', '.join(missing)}")
        stems = sorted(set(trace))
    for direct in (False, True):
        pairs = [replay.story_requests(stem, direct) for stem in stems]
        messages = {message for message, _ in pairs}
        print(f"{root} flag={int(direct)}: {len(pairs)} story scripts, {len(messages)} distinct message paths")
    print(f"{root} story loads OK: {replay.rows} messages, {replay.empty} empty lists, "
          f"{len(stems)} VM setups, {replay.registered} registrations, "
          f"{replay.entries} entries, {replay.stops} immediate stops, {replay.labels} labels, "
          f"{len(replay.models)} model requests, {len(replay.animations)} animations, "
          f"{replay.references} path arguments")
    maps = replay.maps
    print(f"{root} map loads: {maps.loaded} models, {maps.animated} animations, "
          f"{maps.completed} released slots, {len(maps.missing)} missing paths")
    if maps.empty_calls:
        print(f"{root} command 0x81: {maps.empty_calls} direct calls on empty slots")
    if maps.cycles:
        print(f"{root} map windows: {maps.extra_models} models, {maps.cycles} command 0x81 releases, "
              f"{maps.waits} waits, {maps.replacements} replacements")
    if maps.scenes:
        print(f"{root} map scenes: {maps.scenes} scripts, {maps.scene_slots} slot releases, "
              f"{maps.scene_models} models, {maps.scene_nodes} layer nodes")
    replay.branches.report(root)
    if replay.branches.displays:
        count = check_reward_frames(replay, SOURCE, SCRIPT_DATA)
        print(f"{root} reward bitmaps: {count} frame textures OK")
    for path in sorted(set(maps.missing)):
        print(f"  lookup failed before decompression: {path}")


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
    parser.add_argument("--trace-story", metavar="STEM", action="append",
                        help="only replay these story scripts and show each first command (repeatable)")
    args = parser.parse_args()
    rom = args.rom or args.roots[0] / "yugioh2011_eur.nds"
    files = pac.nitrofs_files(rom.read_bytes())
    if args.trace_story:
        for root in args.roots:
            print(root)
            verify_story(root, files, args.trace_story)
        return
    check_name_ids(files)
    refs = rpg_refs.analyze(files)
    cases = animation_cases(files, refs)
    sprites = sprite_cases(files, refs)
    multicells = multicell_cases(files, refs)
    backgrounds = background_cases(files, refs)
    literals = literal_backgrounds(files)
    members = graphics_members(files)
    for root in args.roots:
        verify_story(root, files)
        verify(root, refs, cases)
        verify_sprites(root, refs, members, sprites)
        groups = MulticellReplay(root, members)
        for direct in (False, True):
            for name, pc, path, data, pad, pointer in multicells:
                duration, nodes = groups.load(path, data, pad, pointer, direct)
                print(f"{root} {name} {pc:#06x} flag={int(direct)} 0x380: {path}, {duration} ticks, {nodes}")
        replay = BackgroundReplay(root, members)
        for direct in (False, True):
            for case in literals:
                replay.load(*case, direct)
            print(f"{root} flag={int(direct)}: {len(literals)} literal backgrounds, "
                  f"{len({case[0] for case in literals})} distinct names")
            for row, case in enumerate(backgrounds):
                requests = replay.load(*case, direct)
                print(f"{root} std04 row {row} flag={int(direct)} 0x400: {', '.join(requests)}")


if __name__ == "__main__":
    main()
