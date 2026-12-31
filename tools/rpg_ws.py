#!/usr/bin/env python3
"""Edit operands, story variables, conditional dialogue and data in BYYP RPG scripts.

Usage:
    python tools/rpg_ws.py map-loads extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/crs01.lzws
    python tools/rpg_ws.py map-releases extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/dae05.lzws
    python tools/rpg_ws.py variables extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J
    python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_ws
    python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_ws --backgrounds-only
    python tools/rpg_ws.py build source.lzws edits/source.lzws build/source.lzws
"""

import argparse
import csv
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from capstone import CS_ARCH_X86, CS_GRP_BRANCH_RELATIVE, CS_MODE_16, Cs
from lz import LZ10, compress, decompress

SIGNATURE = b"(C)2005 WILL CO.LTD. SCRIPT DATA"
HEADER = struct.Struct("<32s6I456s")
ALIGNMENT = 64
FIELDS = ["offset", "instruction", "value"]
COURSE_FIELDS = ["call", "record", "original", "course"]
LIMIT_FIELDS = ["call", "record", "original", "seconds"]
MAX_RACE_SECONDS = 59 * 60 + 59  # The elapsed clock saturates before one hour.
WRITE_FIELDS = ["call", "variable", "value"]
MESSAGE_FIELDS = ["call", "speaker", "message", "variable", "value"]
CONDITION_FIELDS = MESSAGE_FIELDS[:4] + ["equals", "replacement"]
BALANCE_FIELDS = MESSAGE_FIELDS[:3] + ["minimum_dp", "replacement"]
CHOICE_FIELDS = MESSAGE_FIELDS[:3] + ["prompt", "yes"]
PATH_FIELDS = ["offset", "capacity", "original", "replacement"]
BACKGROUND = re.compile(rb"([A-Za-z0-9_]{1,240})\x00")
RESOURCE = re.compile(rb"(data/[A-Za-z0-9_]+(?:\.[a-z0-9]+)?)\x00")


@dataclass(frozen=True)
class Script:
    source: bytes
    unk_34: int
    code: bytes
    data: bytes

    def pack(self) -> bytes:
        code = self.code + bytes(len(self.code) % 2)
        size = HEADER.size + len(code) + len(self.data)
        padding = ALIGNMENT - size % ALIGNMENT
        header = HEADER.pack(
            SIGNATURE,
            0,
            len(code),
            len(self.code),
            len(self.data),
            size + padding,
            self.unk_34,
            self.source,
        )
        return compress(header + code + self.data + bytes(padding), LZ10)


def parse(blob: bytes) -> Script:
    if not blob or blob[0] != LZ10:
        raise ValueError("expected an LZ10 script")
    raw = decompress(blob)
    if len(raw) < HEADER.size:
        raise ValueError("truncated script header")
    magic, entry, offset, length, size, total, unknown, path = HEADER.unpack_from(raw)
    if magic != SIGNATURE or entry or not 0 < length <= 0x10000:
        raise ValueError("unsupported script header")
    source = path.rstrip(b"\0")
    if not re.fullmatch(rb"src\\[a-z0-9_]+\.ws", source):
        raise ValueError("invalid script source path")
    start = HEADER.size + offset
    end = start + size
    if (
        offset != length + length % 2
        or total != len(raw)
        or total != end + ALIGNMENT - end % ALIGNMENT
    ):
        raise ValueError("invalid script section sizes")
    if any(raw[HEADER.size + length : start]) or any(raw[end:]):
        raise ValueError("nonzero script padding")
    return Script(
        source, unknown, raw[HEADER.size : HEADER.size + length], raw[start:end]
    )


@dataclass(frozen=True)
class Registration:
    slot: int
    operand: int
    target: int


def registrations(code: bytes) -> list[Registration]:
    """Decode BYYP's startup calls to the command 4 helper, without running the script."""
    if len(code) < 0x10A or code[:3] != b"\x33\xc0\xe8":
        raise ValueError("expected the BYYP startup call")
    # The command word's displacement varies with the script's data alignment.
    low, offset, command, high, upper, zero = struct.unpack_from("<6H", code, 0xF9)
    if (low, command, high, upper, zero) != (0x06C7, 4, 0x06C7, offset + 2, 0):
        raise ValueError("expected the command 4 stores in the registration helper")
    decoder = Cs(CS_ARCH_X86, CS_MODE_16)
    starts = {pc for pc, *_ in decoder.disasm_lite(code, 0)}
    # Relative near calls wrap in the VM's 16-bit address space.
    entry = (5 + struct.unpack_from("<H", code, 3)[0]) & 0xFFFF
    if entry not in starts or code[entry:entry + 2] != b"\x33\xc0":
        raise ValueError("expected xor ax, ax at the registration entry")
    pos = entry + 2
    slot = 0
    slots = set()
    rows = []
    while True:
        if pos + 6 > len(code):
            raise ValueError("truncated registration call")
        # BX holds the target offset. The following call enters the shared wrapper.
        mov, target, call, relative = struct.unpack_from("<BHBH", code, pos)
        if mov != 0xBB or call != 0xE8 or (pos + 6 + relative) & 0xFFFF != 0xE7:
            raise ValueError(f"expected a registration call at {pos:#x}")
        if slot > 27 or slot in slots:
            raise ValueError(f"unsupported or duplicate registration slot {slot}")
        if target not in starts or target >= entry:
            raise ValueError(f"invalid registration target {target:#x} for slot {slot}")
        slots.add(slot)
        rows.append(Registration(slot, pos, target))
        pos += 6
        if code[pos:pos + 3] == b"\x33\xc0\xc3":
            return rows
        if pos + 3 > len(code) or code[pos] != 0xB8:
            raise ValueError(f"expected a slot or the end of registrations at {pos:#x}")
        slot = struct.unpack_from("<H", code, pos + 1)[0]
        pos += 3


def list_registrations(source: Path, stream: TextIO) -> None:
    rows = registrations(parse(source.read_bytes()).code)
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["slot", "code_csv_offset", "target"])
    for row in rows:
        writer.writerow([row.slot, f"0x{row.operand:04x}", f"0x{row.target:04x}"])


def ax_wrapper(prefix: int, command: int, *, bx=False) -> bytes:
    """Save DX, sign-extend AX and optional BX, issue the command and return its low result."""
    setup = struct.pack("<3sHHH", b"\x52\x99\xa3", prefix + 4, 0x1689, prefix + 6)
    if bx:
        setup += struct.pack("<4sHHH", b"\x8b\xc3\x99\xa3", prefix + 8, 0x1689, prefix + 10)
    return setup + struct.pack(
        "<6HBH2s", 0x06C7, prefix, command, 0x06C7, prefix + 2, 0, 0xA1, prefix + 0x104, b"\x5a\xc3",
    )


@dataclass(frozen=True)
class VariableCall:
    call: int
    write: bool
    key: int
    key_offset: int | None
    value: int | None = None
    value_offset: int | None = None
    milestone: bool = False

    @property
    def access(self) -> str:
        if self.milestone:
            return "milestone"
        return "write" if self.write else "read"

    @property
    def group(self) -> str:
        if 0 <= self.key < 80:
            return "variable"
        if 10000 <= self.key < 11280:
            return "story_flag"
        if 20000 <= self.key < 20250:
            return "profile_flag"
        return "out_of_range"


def variable_calls(code: bytes) -> list[VariableCall]:
    """List direct accesses, following literal IDs across the observed BX calculations."""
    prefix = (len(code) + 1) & 14
    setter = ax_wrapper(prefix, 0x900, bx=True)
    pair = setter + ax_wrapper(prefix, 0x901)
    signature = pair + ax_wrapper(prefix, 0x902, bx=True)
    write = code.find(signature)
    if write < 0 or code.find(signature, write + 1) >= 0:
        raise ValueError("expected one set of save variable wrappers")
    read = write + len(setter)
    milestone = write + len(pair)
    targets = {write, read, milestone}
    wrappers = set()
    rows = []
    end = 0
    ax = bx = saved = None
    for pc, size, mnemonic, operands in Cs(CS_ARCH_X86, CS_MODE_16).disasm_lite(code, 0):
        end = pc + size
        ins = code[pc:end]
        if pc in targets:
            wrappers.add(pc)
        if size == 3 and ins[0] == 0xE8:
            target = (end + int.from_bytes(ins[1:], "little")) & 0xFFFF
            if target in targets:
                if ax is None:
                    raise ValueError(f"unknown variable ID before call at {pc:#x}")
                value = bx if target != read and bx is not None else (None, None)
                rows.append(VariableCall(pc, target != read, *ax, *value, milestone=target == milestone))
            # A caller can save the destination ID across a call, move its
            # result to BX, optionally increment BX and pop AX.
            ax = bx = None
        elif size == 3 and ins[0] == 0xB8:
            ax = int.from_bytes(ins[1:], "little", signed=True), pc
            bx = None
        elif ins == b"\x33\xc0":
            ax, bx = (0, None), None
        elif size == 3 and ins[0] == 0xBB:
            bx = int.from_bytes(ins[1:], "little", signed=True), pc
        elif ins == b"\x33\xdb":
            bx = (0, None)
        elif ins == b"\x50":
            saved = ax
        elif ins == b"\x58":
            ax, saved = saved, None
        elif mnemonic in ("mov", "inc", "add", "shl") and operands.split(",")[0] in ("ax", "bx", "cx", "dx"):
            # Register copies, increments and indexed table reads produce
            # computed values. Do not treat earlier literals as the result.
            if operands.startswith("ax"):
                ax = None
            elif operands.startswith("bx"):
                bx = None
        elif mnemonic == "mul":
            ax = None
        else:
            ax = bx = saved = None
    if end != len(code) or wrappers != targets:
        raise ValueError("invalid instruction boundaries for save variable calls")
    return rows


def list_variables(source: Path, stream: TextIO) -> None:
    def offset(pos):
        return "" if pos is None else f"0x{pos:04x}"

    paths = sorted(source.rglob("*.lzws")) if source.is_dir() else [source]
    if not paths:
        raise ValueError(f"no scripts in {source}")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["script", "call_offset", "access", "id", "group", "id_offset", "value", "value_offset"])
    for path in paths:
        for row in variable_calls(parse(path.read_bytes()).code):
            value = "computed" if row.write and row.value is None else row.value
            writer.writerow([path.stem, offset(row.call), row.access, hex(row.key),
                             row.group, offset(row.key_offset), value, offset(row.value_offset)])


@dataclass(frozen=True)
class MapRelease:
    start: int
    call: int
    slot: int


def map_releases(code: bytes) -> list[MapRelease]:
    """Find direct calls to BYYP's command 0x81 wrapper with a literal slot in AX."""
    wrapper = 0x1C4
    prefix = (len(code) + 1) & 14
    expected = ax_wrapper(prefix, 0x81)
    if code[wrapper:wrapper + len(expected)] != expected:
        raise ValueError("unexpected command 0x81 wrapper")
    previous = b""
    end = 0
    rows = []
    for pc, size, _, _ in Cs(CS_ARCH_X86, CS_MODE_16).disasm_lite(code, 0):
        end = pc + size
        if size == 3 and code[pc] == 0xE8:
            target = (end + struct.unpack_from("<h", code, pc + 1)[0]) & 0xFFFF
            if target == wrapper:
                if previous == b"\x33\xc0":
                    slot = 0
                elif len(previous) == 3 and previous[0] == 0xB8:
                    slot = int.from_bytes(previous[1:], "little")
                else:
                    raise ValueError(f"unknown map slot before call at {pc:#x}")
                if slot >= 25:
                    raise ValueError(f"invalid map slot {slot} before call at {pc:#x}")
                rows.append(MapRelease(pc - len(previous), pc, slot))
        previous = code[pc:end]
    if end != len(code):
        raise ValueError(f"incomplete instruction at {end:#x}")
    return rows


def list_map_releases(source: Path, stream: TextIO) -> None:
    rows = map_releases(parse(source.read_bytes()).code)
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["slot", "setup_offset", "call_offset"])
    for row in rows:
        writer.writerow([row.slot, f"0x{row.start:04x}", f"0x{row.call:04x}"])


@dataclass(frozen=True)
class Instruction:
    offset: int
    text: str
    end: int
    width: int
    relative: bool
    value: int | None

    def row(self) -> list[str]:
        value = "" if self.value is None else hex(self.value)
        return [f"0x{self.offset:04x}", self.text, value]


def instructions(code: bytes) -> dict[int, Instruction]:
    decoder = Cs(CS_ARCH_X86, CS_MODE_16)
    decoder.detail = True
    result = {}
    end = 0
    for ins in decoder.disasm(code, 0):
        end = ins.address + ins.size
        width = ins.imm_size
        relative = ins.group(CS_GRP_BRANCH_RELATIVE)
        operands = ins.op_str
        value = None
        if width:
            if width not in (1, 2) or ins.imm_offset + width != ins.size:
                raise ValueError(f"unsupported operand at {ins.address:#x}")
            value = int.from_bytes(code[end - width : end], "little", signed=relative)
            if relative:
                value = (end + value) & 0xFFFF
            prefix, separator, _ = operands.rpartition(", ")
            kind = "target" if relative else "imm"
            operands = f"{prefix}{separator}{kind}{8 * width}"
        text = f"{ins.mnemonic} {operands}".rstrip()
        result[ins.address] = Instruction(
            ins.address, text, end, width, relative, value
        )
    if end != len(code):
        raise ValueError(f"incomplete instruction at {end:#x}")
    for ins in result.values():
        if ins.relative and ins.value not in result:
            raise ValueError(f"invalid original branch target at {ins.offset:#x}")
    return result


def race_calls(code: bytes, data: bytes) -> dict[int, tuple[int, int]]:
    """Map literal 0xA82 calls to data.bin offsets and one-based road numbers."""
    prefix = (len(code) + 1) & 14
    signature = (
        struct.pack("<3sHHH", b"\x52\x99\xa3", prefix + 4, 0x1689, prefix + 6)
        + struct.pack("<4sHBH", b"\x33\xc0\x89\x1e", prefix + 8, 0xA3, prefix + 10)
        + struct.pack("<6HBH2sH2s", 0x06C7, prefix, 0xA82, 0x06C7, prefix + 2, 0, 0xA1,
                      prefix + 0x104, b"\x8b\x1e", prefix + 0x106, b"\x5a\xc3")
    )
    wrapper = code.find(signature)
    if wrapper < 0:
        return {}
    if code.find(signature, wrapper + 1) >= 0:
        raise ValueError("ambiguous race command wrapper")
    result = {}
    starts = set()
    for pc, size, _, _ in Cs(CS_ARCH_X86, CS_MODE_16).disasm_lite(code, 0):
        starts.add(pc)
        if size != 3 or code[pc] != 0xE8:
            continue
        target = (pc + 3 + struct.unpack_from("<H", code, pc + 1)[0]) & 0xFFFF
        if target != wrapper:
            continue
        if pc - 6 not in starts or pc - 3 not in starts or code[pc - 6] != 0xB8 or code[pc - 3] != 0xBB:
            raise ValueError(f"expected literal race arguments at {pc:#x}")
        offset = struct.unpack_from("<H", code, pc - 5)[0] - prefix
        if not 0 <= offset <= len(data) - 16:
            raise ValueError(f"invalid race record at {pc:#x}")
        course = struct.unpack_from("<I", data, offset)[0] + 1
        if not 1 <= course <= 6 or any(abs(offset - other) < 16 for other, _ in result.values()):
            raise ValueError(f"invalid or overlapping race record at {pc:#x}")
        result[pc] = offset, course
    if wrapper not in starts:
        raise ValueError("race wrapper is not an instruction")
    return result


def race_limits(data: bytes, calls: dict[int, tuple[int, int]]) -> dict[int, tuple[int, int]]:
    """Expose the fourth word only for time trials (mode and third word both zero)."""
    limits = {}
    for call, (offset, course) in calls.items():
        mode, extra, seconds = struct.unpack_from("<3I", data, offset + 4)
        # Courses 5 and 6 override the requested mode during setup.
        if course <= 4 and mode == extra == 0:
            limits[call] = offset, seconds
    return limits


def build_race_table(script: Script, code: bytes, data: bytes, stream: TextIO, *, limits: bool) -> bytes:
    name = "race_limits.csv" if limits else "race_courses.csv"
    fields = LIMIT_FIELDS if limits else COURSE_FIELDS
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != fields:
        raise ValueError(f"expected CSV header {','.join(fields)}")
    calls = race_calls(script.code, script.data)
    if not calls or (code != script.code and race_calls(code, script.data) != calls):
        raise ValueError("race calls differ from the template")
    if limits:
        calls = race_limits(script.data, calls)
        if not calls:
            raise ValueError("no timed race calls")
    result = bytearray(data)
    for line, row in enumerate(reader, 2):
        try:
            if len(row) != 4:
                raise ValueError("expected four columns")
            call, record, original, value = (int(cell, 0) for cell in row)
            if calls.pop(call, None) != (record, original):
                raise ValueError("unknown, duplicate or changed race reference")
            if limits:
                if not 1 <= value <= MAX_RACE_SECONDS:
                    raise ValueError(f"expected seconds 1..{MAX_RACE_SECONDS}")
                course, mode, extra = struct.unpack_from("<3I", data, record)
                if value != original and (course >= 4 or mode or extra):
                    raise ValueError("conflicting race parameters in data.bin")
                offset = record + 12
            else:
                if not 1 <= value <= 6:
                    raise ValueError("expected course 1..6")
                offset = record
                original -= 1
                value -= 1
            if value != original:
                current = struct.unpack_from("<I", data, offset)[0]
                if current not in (original, value):
                    raise ValueError(f"conflicting {fields[-1]} in data.bin")
                struct.pack_into("<I", result, offset, value)
        except ValueError as error:
            raise ValueError(f"{name} line {line}: {error}") from error
    if calls:
        raise ValueError("missing race call")
    return bytes(result)


def build_courses(script: Script, code: bytes, data: bytes, stream: TextIO) -> bytes:
    return build_race_table(script, code, data, stream, limits=False)


def dialog_wrapper(prefix: int, command: int, stack_words: int) -> bytes:
    """Build the full wrapper signature for dialogue or menu commands."""
    # Push BP, DX and SI. Store signed AX, BX, CX, saved DX and the stack arguments.
    full = bytearray.fromhex("55 8b ec 52 56 8b f2")
    loads = ["", "8b c3", "8b c1", "8b c6"] + [f"8b 46 {4 + 2 * i:02x}" for i in range(stack_words)]
    for index, load in enumerate(loads, 1):
        offset = prefix + 4 * index
        full.extend(bytes.fromhex(load))
        full.extend(struct.pack("<2sHHH", b"\x99\xa3", offset, 0x1689, offset + 2))
    result = prefix + 0x104
    full.extend(struct.pack("<6HBH4s", 0x06C7, prefix, command, 0x06C7, prefix + 2, 0,
                            0xA1, result, b"\x5e\x5a\x5d\xc3"))
    return bytes(full)


def message_wrappers(prefix: int) -> tuple[bytes, bytes]:
    """The five-argument 0x882 command and its four-register shorthand."""
    full = dialog_wrapper(prefix, 0x882, 1)
    result = prefix + 0x104
    # Insert -1 between the line number and CX, pass DX on the stack, then call full.
    short = bytes.fromhex("51 52 56 8b f1 52 b9 ff ff 8b d6 e8")
    short += struct.pack("<h4sH4s", -len(full) - len(short) - 2, b"\x83\xc4\x02\xa1", result, b"\x5e\x5a\x59\xc3")
    return bytes(full), short


def write_sites(code: bytes, *, messages: bool) -> tuple[int, int, dict[int, tuple[int, ...]]]:
    """Map eligible calls to the argument checks required in the insertion table."""
    listing = instructions(code)
    prefix = (len(code) + 1) & 14

    def wrapper(signature, command):
        pc = code.find(signature)
        if pc not in listing or code.find(signature, pc + 1) >= 0:
            raise ValueError(f"expected a unique command {command:#x} wrapper")
        return pc

    setter = wrapper(ax_wrapper(prefix, 0x900, bx=True), 0x900)
    if messages:
        full, short = message_wrappers(prefix)
        target = wrapper(full + short, 0x882) + len(full)
        entries = {row.target for row in registrations(code)}
        entries.update(ins.value for ins in listing.values() if ins.relative)
        previous = {ins.end: ins.offset for ins in listing.values()}
    else:
        target = wrapper(ax_wrapper(prefix, 0xA01), 0xA01)
    if listing[next(reversed(listing))].text not in ("jmp target16", "jmp target8", "ret"):
        raise ValueError("script could fall through into appended code")
    sites = {}
    for pc, ins in listing.items():
        if ins.text != "call target16" or ins.value != target or ins.end != pc + 3 or code[pc] != 0xE8:
            continue
        if not messages:
            sites[pc] = ()
            continue
        # A jump into the argument setup could use a different speaker or line.
        pos = pc
        for reg in ("dx", "cx", "bx", "ax"):
            if pos in entries or pos not in previous:
                break
            pos = previous[pos]
            if listing[pos].text == f"mov {reg}, imm16":
                continue
            if reg in ("ax", "bx") or listing[pos].text != f"xor {reg}, {reg}":
                break
        else:
            sites[pc] = (listing[pos].value, listing[listing[pos].end].value)
    return setter, target, sites


def wait_sites(code: bytes) -> tuple[int, int, set[int]]:
    setter, wait, sites = write_sites(code, messages=False)
    return setter, wait, set(sites)


def insert_writes(template: bytes, code: bytes, stream: TextIO, *, messages=False) -> bytes:
    """Append one 16-byte stub per call. Preserve the data prefix and original return IP."""
    fields = MESSAGE_FIELDS if messages else WRITE_FIELDS
    kind = "message" if messages else "wait"
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != fields:
        raise ValueError(f"expected CSV header {','.join(fields)}")
    rows = list(reader)
    if not rows:
        return code
    if len(code) + 16 * len(rows) > 0x10000:
        raise ValueError(f"before_{kind}.csv exceeds the 16-bit code segment")
    setter, target, sites = write_sites(template, messages=messages)
    if code != template:
        new_setter, new_target, edited = write_sites(code, messages=messages)
        if (setter, target) != (new_setter, new_target):
            raise ValueError("command wrappers moved in code.csv")
        sites = {pc: args for pc, args in sites.items() if edited.get(pc) == args}

    result = bytearray(code)
    for line, row in enumerate(rows, 2):
        try:
            if len(row) != len(fields):
                raise ValueError("expected five columns" if messages else "expected three columns")
            call, *args, key, value = (int(cell, 0) for cell in row)
            if sites.pop(call, None) != tuple(args):
                raise ValueError(f"expected an unchanged, non-duplicate {kind} call at {call:#x}")
            if not 0 <= key < 80 or not -32767 <= value <= 32767:
                raise ValueError("expected variable 0..79 and value -32767..32767")
        except ValueError as error:
            raise ValueError(f"before_{kind}.csv line {line}: {error}") from error

        # The setter preserves DX and leaves CX alone. Save AX/BX, then tail
        # jump to the original wrapper so its RET still resumes after the CALL.
        start = len(result)
        struct.pack_into("<H", result, call + 1, (start - call - 3) & 0xFFFF)
        result.extend(struct.pack(
            "<3sHBhBH3sH", b"\x50\x53\xb8", key, 0xBB, value, 0xE8,
            (setter - start - 11) & 0xFFFF, b"\x5b\x58\xe9", (target - start - 16) & 0xFFFF,
        ))
    return bytes(result)


def balance_wrapper(prefix: int) -> bytes:
    """Match the 0x603 wrapper that compares DP with a 32-bit AX:BX argument."""
    # The low word arrives in AX. Both halves are copied to the first argument.
    setup = bytes.fromhex("55 8b ec 83 ec 04 89 46 fc 89 5e fe 8b 5e fc 8b 46 fe 89 1e")
    return setup + struct.pack(
        "<HBH6HBH2sH4s", prefix + 4, 0xA3, prefix + 6, 0x06C7, prefix, 0x603, 0x06C7, prefix + 2, 0,
        0xA1, prefix + 0x104, b"\x8b\x1e", prefix + 0x106, b"\x8b\xe5\x5d\xc3",
    )


def balance_branch(start: int, compare: int, target: int, minimum: int, replacement: int, *, append=False) -> bytes:
    """Keep both DP modes in one 32-byte slot with the original return address."""
    # The verified 0x603 wrapper only clobbers AX/BX. Keep the legacy four
    # pushes for replacement so existing tables produce identical scripts.
    save = b"\x50\x53" if append else b"\x50\x53\x51\x52"
    block = save + struct.pack("<BHBHBH", 0xB8, minimum & 0xFFFF, 0xBB, minimum >> 16,
                               0xE8, (compare - start - len(save) - 9) & 0xFFFF)
    if append:
        # POP preserves TEST flags. Below the threshold jump straight to
        # the wrapper at +29. Otherwise save AX/CX/DX across the first line.
        block += b"\x85\xc0\x5b\x58\x74\x0c\x50\x51\x52"
        block += struct.pack("<BH", 0xE8, (target - start - 23) & 0xFFFF)
        block += b"\x5a\x59\x58"
        return block + struct.pack("<BHBH", 0xBB, replacement, 0xE9, (target - start - 32) & 0xFFFF)

    # Restore DX/CX. A zero result selects the original arguments at +27.
    block += b"\x5a\x59\x85\xc0\x74\x08"
    block += struct.pack("<2sBHBH", b"\x5b\x58", 0xBB, replacement, 0xE9, (target - start - 27) & 0xFFFF)
    return block + struct.pack("<2sBH", b"\x5b\x58", 0xE9, (target - start - 32) & 0xFFFF)


def insert_conditions(template: bytes, code: bytes, stream: TextIO, *, added=()) -> bytes:
    """Replace a line or add a follow-up based on a balance or variable."""
    reader = csv.reader(stream, strict=True)
    header = next(reader, [])
    has_mode = header[-1:] == ["mode"]
    fields = header[:-1] if has_mode else header
    by_balance = fields == BALANCE_FIELDS
    if not by_balance and fields != CONDITION_FIELDS:
        raise ValueError(f"expected CSV header {','.join(CONDITION_FIELDS)} or "
                         f"{','.join(BALANCE_FIELDS)}, each with optional mode")
    rows = list(reader)
    if not rows:
        return code
    if len(code) + 32 * len(rows) > 0x10000:
        raise ValueError("message_if.csv exceeds the 16-bit code segment")

    def calls(blob):
        _, target, sites = write_sites(blob, messages=True)
        prefix = (len(blob) + 1) & 14
        signature = balance_wrapper(prefix) if by_balance else ax_wrapper(prefix, 0x901)
        getter = blob.find(signature)
        if getter < 0 or blob.find(signature, getter + 1) >= 0 or getter not in instructions(blob):
            command = 0x603 if by_balance else 0x901
            raise ValueError(f"expected a unique command {command:#x} wrapper")
        return getter, target, sites

    getter, target, sites = calls(template)
    if code != template:
        new_getter, new_target, edited = calls(code)
        if (getter, target) != (new_getter, new_target):
            raise ValueError("command wrappers moved in code.csv")
        sites = {pc: args for pc, args in sites.items() if edited.get(pc) == args}
    available = set(sites.values())
    result = bytearray(code)
    for line, row in enumerate(rows, 2):
        try:
            if len(row) != len(header):
                count = {5: "five", 6: "six", 7: "seven"}[len(header)]
                raise ValueError(f"expected {count} columns")
            mode = row.pop() if has_mode else "replace"
            if mode not in ("replace", "append"):
                raise ValueError("expected mode replace or append")
            if by_balance:
                call, speaker, message, minimum, replacement = (int(cell, 0) for cell in row)
                if not 1 <= minimum <= 9_999_999:
                    raise ValueError("expected minimum_dp from 1 to 9999999")
            else:
                call, speaker, message, key, value, replacement = (int(cell, 0) for cell in row)
                if not 0 <= key < 80 or not -32767 <= value <= 32767:
                    raise ValueError("expected variable 0..79 and value -32767..32767")
            if sites.pop(call, None) != (speaker, message):
                raise ValueError(f"expected an unchanged, non-duplicate message call at {call:#x}")
            new_line = replacement in added and speaker != 1 and (speaker & 0x8000) == 0
            if replacement == message or ((speaker, replacement) not in available and not new_line):
                raise ValueError("expected another listed message for the same speaker")
        except ValueError as error:
            raise ValueError(f"message_if.csv line {line}: {error}") from error

        start = len(result)
        struct.pack_into("<H", result, call + 1, (start - call - 3) & 0xFFFF)
        if by_balance:
            result.extend(balance_branch(start, getter, target, minimum, replacement, append=mode == "append"))
            continue
        if mode == "append":
            # The getter only changes AX. On equality, call the original line
            # with AX/CX/DX saved for the second line. Only BX changes.
            result.extend(struct.pack("<2sHBHBh", b"\x50\xb8", key, 0xE8,
                                      (getter - start - 7) & 0xFFFF, 0x3D, value))
            result.extend(b"\x75\x10\x58\x50\x51\x52")  # JNE to +28, or restore AX and save arguments.
            result.extend(struct.pack("<BH", 0xE8, (target - start - 19) & 0xFFFF))
            result.extend(b"\x5a\x59\x58")
            result.extend(struct.pack("<BHBH", 0xBB, replacement, 0xE9, (target - start - 28) & 0xFFFF))
            result.extend(struct.pack("<2sH", b"\x58\xe9", (target - start - 32) & 0xFFFF))
            continue

        # Preserve AX/BX/CX/DX around the getter. Both paths jump to the
        # original wrapper with the caller's return address still on the stack.
        result.extend(struct.pack("<5sHBHBh", b"\x50\x53\x51\x52\xb8", key, 0xE8,
                                  (getter - start - 10) & 0xFFFF, 0x3D, value))
        result.extend(b"\x75\x0a")  # JNE to the original arguments.
        restore = b"\x5a\x59\x5b\x58"
        result.extend(restore + struct.pack("<BHBH", 0xBB, replacement, 0xE9, (target - start - 25) & 0xFFFF))
        result.extend(restore + struct.pack("<BH", 0xE9, (target - start - 32) & 0xFFFF))
    return bytes(result)


def insert_choices(template: bytes, code: bytes, stream: TextIO, *, added=()) -> bytes:
    """Ask a yes/no question. No and Cancel keep the original message."""
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != CHOICE_FIELDS:
        raise ValueError(f"expected CSV header {','.join(CHOICE_FIELDS)}")
    rows = list(reader)
    if not rows:
        return code
    if len(code) + 48 * len(rows) > 0x10000:
        raise ValueError("message_choice.csv exceeds the 16-bit code segment")

    def calls(blob):
        _, target, sites = write_sites(blob, messages=True)
        signature = dialog_wrapper((len(blob) + 1) & 14, 0x886, 4)
        menu = blob.find(signature)
        if menu < 0 or blob.find(signature, menu + 1) >= 0 or menu not in instructions(blob):
            raise ValueError("expected a unique command 0x886 wrapper")
        return menu, target, sites

    menu, target, sites = calls(template)
    if code != template:
        new_menu, new_target, edited = calls(code)
        if (menu, target) != (new_menu, new_target):
            raise ValueError("command wrappers moved in code.csv")
        sites = {pc: args for pc, args in sites.items() if edited.get(pc) == args}
    available = set(sites.values())
    result = bytearray(code)
    for line, row in enumerate(rows, 2):
        try:
            if len(row) != len(CHOICE_FIELDS):
                raise ValueError("expected five columns")
            call, speaker, message, prompt, yes = (int(cell, 0) for cell in row)
            if sites.pop(call, None) != (speaker, message):
                raise ValueError(f"expected an unchanged, non-duplicate message call at {call:#x}")
            if prompt not in (313, 317):
                raise ValueError("expected system prompt 313 or 317")
            new_line = yes in added and speaker != 1 and (speaker & 0x8000) == 0
            if yes == message or ((speaker, yes) not in available and not new_line):
                raise ValueError("expected another listed message for the same speaker")
        except ValueError as error:
            raise ValueError(f"message_choice.csv line {line}: {error}") from error

        start = len(result)
        struct.pack_into("<H", result, call + 1, (start - call - 3) & 0xFFFF)
        # Save AX/CX/DX. Push flags 32 and three unused row IDs, then pass
        # speaker 0, the system prompt and the two option IDs in registers.
        result.extend(b"\x50\x51\x52\xb8\x20\x00\x50\xb8\xff\xff\x50\x50\x50")
        result.extend(struct.pack("<BHBHBHBH", 0xB8, 0, 0xBB, prompt, 0xB9, 350, 0xBA, 351))
        result.extend(struct.pack("<BH", 0xE8, (menu - start - 28) & 0xFFFF))
        result.extend(b"\x83\xc4\x08\x5a\x59")  # Drop four words and recover DX/CX.
        # Only result zero selects the new BX. Restore AX and tail-call the dialogue.
        result.extend(struct.pack("<BH", 0xBB, message))
        result.extend(b"\x3d\x00\x00\x75\x03")
        result.extend(struct.pack("<BHBBH", 0xBB, yes, 0x58, 0xE9, (target - start - 48) & 0xFFFF))
    return bytes(result)


def build_code(code: bytes, stream: TextIO, *, pickup: Path | None = None,
               unlock: Path | None = None) -> bytes:
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != FIELDS:
        raise ValueError(f"expected CSV header {','.join(FIELDS)}")
    original = instructions(code)
    seen = set()
    result = bytearray(code)
    for line, row in enumerate(reader, 2):
        try:
            if len(row) != len(FIELDS):
                raise ValueError("expected three columns")
            offset, text, value = row
            address = int(offset, 0)
            if address not in original or address in seen:
                raise ValueError(f"unknown or duplicate instruction {offset}")
            ins = original[address]
            seen.add(address)
            if text != ins.text:
                raise ValueError(f"expected instruction {ins.text!r} at {offset}")
            if not ins.width:
                if value:
                    raise ValueError("instruction has no editable operand")
                continue
            number = int(value, 0)
            if ins.relative:
                if number not in original:
                    raise ValueError("target must be an instruction start")
                # Wrap the relative displacement in the 16-bit address space.
                number = (number - ins.end + 0x8000) % 0x10000 - 0x8000
            try:
                encoded = number.to_bytes(ins.width, "little", signed=ins.relative)
            except OverflowError as error:
                raise ValueError(f"value out of range for {ins.text}") from error
            result[ins.end - ins.width : ins.end] = encoded
        except ValueError as error:
            raise ValueError(f"line {line}: {error}") from error
    if len(seen) != len(original):
        raise ValueError(f"missing instruction at {min(original.keys() - seen):#x}")
    if unlock is not None:
        if not has_pickup_unlock(original):
            raise ValueError("no recognized DP update for pickup_unlock.csv")
        if result[0x34E3:0x3504] != code[0x34E3:0x3504]:
            raise ValueError("conflicting DP unlock edits in code.csv")
        with unlock.open(encoding="utf-8-sig", newline="") as table:
            struct.pack_into("<H", result, 0x34EC, pickup_requirement(table))
    if pickup is not None:
        if not has_pickup_dp(original):
            raise ValueError("no recognized DP pickup for pickup_dp.csv")
        if result[0x3486:0x34CC] != code[0x3486:0x34CC]:
            raise ValueError("conflicting DP pickup edits in code.csv")
        with pickup.open(encoding="utf-8-sig", newline="") as table:
            return build_pickup_dp(bytes(result), table)
    return bytes(result)


@dataclass(frozen=True)
class BackgroundCall:
    call: int
    offset: int
    stem: bytes


def background_calls(script: Script) -> list[BackgroundCall]:
    """Resolve literal AX arguments to command 0x400. Table lookups such as std04 are separate."""
    code = script.code
    prefix = (len(code) + 1) & 14
    wrapper = 0x1686
    if not code.startswith(ax_wrapper(prefix, 0x400), wrapper):
        return []
    rows = []
    end = 0
    pointer = None
    for pc, size, _, _ in Cs(CS_ARCH_X86, CS_MODE_16).disasm_lite(code, 0):
        end = pc + size
        ins = code[pc:end]
        if pointer is not None and size == 3 and ins[0] == 0xE8:
            target = (end + int.from_bytes(ins[1:], "little")) & 0xFFFF
            if target == wrapper:
                offset = pointer - prefix
                if not prefix <= pointer < 0x8000 or offset >= len(script.data):
                    raise ValueError(f"invalid background pointer {pointer:#x} at {pc:#x}")
                # Reserve room for the extension and the terminating NUL.
                match = BACKGROUND.match(script.data, offset)
                if not match:
                    raise ValueError(f"invalid background stem at {offset:#x}")
                rows.append(BackgroundCall(pc, offset, match[1]))
        pointer = int.from_bytes(ins[1:], "little") if size == 3 and ins[0] == 0xB8 else None
    if end != len(code):
        raise ValueError(f"incomplete instruction at {end:#x}")
    return rows


def background_stems(script: Script) -> dict[int, bytes]:
    """One edit per string, even when several calls share it."""
    stems = {row.offset: row.stem for row in background_calls(script)}
    end = 0
    for offset in sorted(stems):
        if offset < end:
            raise ValueError(f"overlapping background stem at {offset:#x}")
        end = offset + len(stems[offset]) + 1
    return stems


def resource_paths(data: bytes) -> dict[int, bytes]:
    # Some strings immediately follow binary tables without a preceding NUL.
    return {match.start(): match[1] for match in RESOURCE.finditer(data)}


def export_paths(data: bytes, stream: TextIO) -> None:
    write_paths(resource_paths(data), stream)


def write_paths(paths: dict[int, bytes], stream: TextIO) -> None:
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(PATH_FIELDS)
    for offset, path in paths.items():
        writer.writerow([f"0x{offset:04x}", len(path), path.decode("ascii"), ""])


def build_paths(template: bytes, data: bytes, stream: TextIO, *, backgrounds: Script | None = None) -> bytes:
    """Apply explicit path edits without displacing references or hiding binary edits."""
    if len(data) != len(template):
        raise ValueError(f"expected {len(template)} bytes of script data")
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != PATH_FIELDS:
        raise ValueError(f"expected CSV header {','.join(PATH_FIELDS)}")
    filename = "backgrounds.csv" if backgrounds else "paths.csv"
    remaining = background_stems(backgrounds) if backgrounds else resource_paths(template)
    result = bytearray(data)
    for line, row in enumerate(reader, 2):
        try:
            if len(row) != len(PATH_FIELDS):
                raise ValueError("expected four columns")
            offset, capacity, original, replacement = row
            pos = int(offset, 0)
            if pos not in remaining:
                raise ValueError(f"unknown or duplicate path offset {offset}")
            path = remaining.pop(pos)
            if int(capacity) != len(path) or original != path.decode("ascii"):
                raise ValueError(f"capacity or original path differs at {offset}")
            if not replacement:
                continue
            raw = replacement.encode("ascii")
            if backgrounds:
                if not BACKGROUND.fullmatch(raw + b"\0"):
                    raise ValueError("expected a bare background stem")
            elif (
                not RESOURCE.fullmatch(raw + b"\0")
                or raw.partition(b".")[2] != path.partition(b".")[2]
            ):
                raise ValueError("expected a data/ path with the original extension")
            if len(raw) > len(path):
                raise ValueError(f"path exceeds {len(path)} bytes at {offset}")
            end = pos + len(path) + 1
            updated = raw.ljust(end - pos, b"\0")
            if data[pos:end] not in (path + b"\0", updated):
                raise ValueError(f"conflicting data.bin edit at {offset}")
            result[pos:end] = updated
        except ValueError as error:
            raise ValueError(f"{filename} line {line}: {error}") from error
    if remaining:
        raise ValueError(f"missing path at {min(remaining):#x}")
    return bytes(result)


def label_call(code: bytes, target: int) -> tuple[int, int] | None:
    """Return the command 3 argument and the IP immediately following the call."""
    for prologue in (b"\x51\x52\x56\x57\x33\xf6\x33\xff", b"\x51\x52\x56", b"\x51\x52"):
        if code.startswith(prologue, target):
            pos = target + len(prologue)
            break
    else:
        return None
    if pos + 6 > len(code):
        return None
    mov, argument, call, relative = struct.unpack_from("<BHBH", code, pos)
    if mov != 0xB8 or call != 0xE8 or (pos + 6 + relative) & 0xFFFF != 0xCE:
        return None
    # DS starts on the preceding paragraph, before the even-aligned data.
    prefix = (len(code) + 1) & 0xE
    helper = struct.pack("<3sH2sH3H", b"\x33\xdb\xa3", prefix + 4, b"\x89\x1e",
                         prefix + 6, 0x06C7, prefix, 3)
    if code[0xCE:0xDD] != helper:
        raise ValueError("unexpected command 3 helper")
    return argument, pos + 6


def entry_label(script: Script, target: int) -> tuple[int, bytes] | None:
    """Resolve the string passed to command 3 at a known slot-zero entry."""
    call = label_call(script.code, target)
    if call is None:
        return None
    argument, _ = call
    prefix = (len(script.code) + 1) & 0xE
    offset = argument - prefix
    if not argument or not 0 <= offset < len(script.data):
        raise ValueError("invalid command 3 label pointer")
    end = script.data.find(b"\0", offset, offset + 256)
    if end <= offset:
        raise ValueError("expected a nonempty label terminated within 256 bytes")
    raw = script.data[offset:end]
    if raw.decode("shift_jis").encode("shift_jis") != raw:
        raise ValueError("label does not round-trip through Shift JIS")
    return offset, raw


@dataclass(frozen=True)
class MapLoad:
    start: int
    call: int
    slot: int
    arguments: tuple[int, ...]


# The script pushes seven words in reverse order, then sets AX and BX
# (slot low and high), CX (model) and DX (optional animation).
MAP_PUSH = re.compile(rb"(?:\x33\xc0|\xb8(..))\x50", re.DOTALL)
MAP_CALL = re.compile(rb"\xb8(..)\xbb(..)\xb9(..)(?:\x33\xd2|\xba(..))\xe8(..)", re.DOTALL)


def map_loads(code: bytes, target: int) -> list[MapLoad]:
    """Decode consecutive literal calls to 0x132 immediately after the entry label."""
    label = label_call(code, target)
    if label is None:
        return []
    _, pos = label
    prefix = (len(code) + 1) & 14
    stores = struct.pack("<6H", 0x06C7, prefix, 0x80, 0x06C7, prefix + 2, 0)
    rows = []
    while True:
        start = pos
        stack = []
        for _ in range(7):
            push = MAP_PUSH.match(code, pos)
            if not push:
                return rows
            stack.append(int.from_bytes(push[1] or b"", "little"))
            pos = push.end()
        setup = MAP_CALL.match(code, pos)
        if not setup:
            return rows
        low, high, model, animation, relative = (int.from_bytes(v, "little") for v in setup.groups(b""))
        end = setup.end()
        if (end + relative) & 0xFFFF != 0x132:
            return rows
        if code[0x1B1:0x1BD] != stores:
            raise ValueError("unexpected command 0x80 stores")
        if high or low >= 25:
            raise ValueError(f"invalid map slot before call at {end - 3:#x}")
        if code[end:end + 3] != b"\x83\xc4\x0e":
            raise ValueError(f"expected seven-word stack cleanup at {end:#x}")
        rows.append(MapLoad(start, end - 3, low, (model, animation, *reversed(stack))))
        pos = end + 3


def list_map_loads(source: Path, stream: TextIO) -> None:
    script = parse(source.read_bytes())
    rows = map_loads(script.code, registrations(script.code)[0].target)
    paths = resource_paths(script.data)
    prefix = (len(script.code) + 1) & 14
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["slot", "setup_offset", "call_offset", "model_offset", "model"])
    for row in rows:
        offset = row.arguments[0] - prefix
        if not row.arguments[0] or offset not in paths:
            raise ValueError(f"invalid model argument before call at {row.call:#x}")
        writer.writerow([row.slot, f"0x{row.start:04x}", f"0x{row.call:04x}", f"0x{offset:04x}",
                         paths[offset].decode("ascii")])


def startup_label(script: Script) -> tuple[int, bytes] | None:
    if not script.code.startswith(b"\x33\xc0\xe8"):
        return None
    return entry_label(script, registrations(script.code)[0].target)


def build_label(script: Script, data: bytes, stream: TextIO) -> bytes:
    label = startup_label(script)
    if label is None:
        raise ValueError("no slot-zero label for label.csv")
    pos, raw = label
    reader = csv.reader(stream, strict=True)
    row = next(reader, None)
    fields = next(reader, [])
    if row != PATH_FIELDS or len(fields) != 4 or next(reader, None) is not None:
        raise ValueError("expected a label.csv header and one four-column row")
    offset, capacity, original, replacement = fields
    if (int(offset, 0), int(capacity), original) != (pos, len(raw), raw.decode("shift_jis")):
        raise ValueError("label.csv offset, capacity or original differs")
    if not replacement:
        return data
    encoded = replacement.encode("shift_jis")
    if encoded.decode("shift_jis") != replacement or any(c in replacement for c in "\0\r\n"):
        raise ValueError("expected a single line of reversible Shift JIS text")
    if len(encoded) > len(raw):
        raise ValueError(f"label exceeds {len(raw)} bytes")
    end = pos + len(raw) + 1
    updated = encoded.ljust(end - pos, b"\0")
    if data[pos:end] not in (raw + b"\0", updated):
        raise ValueError(f"conflicting binary or path edit at {offset}")
    return data[:pos] + updated + data[end:]


@dataclass(frozen=True)
class DuelGroup:
    """Keep the original event and return path when switching opponents within a map."""

    filename: str
    # Event, instruction, record address, return path address, record ID.
    events: tuple[tuple[int, int, int, int, int], ...]
    opponents: dict[str, int]
    memory_selectors: dict[int, int] | None = None


CAMPAIGN = DuelGroup(
    "campaign_duels.csv",
    ((10, 0x3A34, 0x2284, 0x3FD2, 3), (20, 0x3A3D, 0x22C0, 0x3FE0, 4)),
    {"West": 85, "Nico": 86},
)
BIK01 = DuelGroup(
    "bik01_duels.csv",
    ((780, 0x3C1A, 0x2A7C, 0x42D8, 37), (790, 0x3C23, 0x2AB8, 0x42E6, 38), (800, 0x3C2C, 0x2AF4, 0x42F4, 39)),
    {"Richard": 47, "Globe": 27, "Lagoon Noula": 28},
    {780: 12, 790: 13, 800: 14},
)
DUEL_GROUPS = (CAMPAIGN, BIK01)
CAMPAIGN_FIELDS = ["event", "opponent"]
SHOP_ROUTES = [*CAMPAIGN_FIELDS, "after_win"]


def campaign_duels(script: Script, group: DuelGroup = CAMPAIGN) -> dict[int, tuple[int, str]]:
    if script.source != b"src\\duel01.ws":
        return {}
    prefix = (len(script.code) + len(script.code) % 2) % 16
    names = {row: name for name, row in group.opponents.items()}
    rows = {}
    for event, ip, address, path, key in group.events:
        call = struct.pack("<BHBHBh", 0xB8, address, 0xBB, path, 0xE9, 0x203C - ip - 9)
        offset = address - prefix
        if script.code[ip:ip + 9] != call or offset + 0x3C > len(script.data):
            return {}
        record, player, opponent = struct.unpack_from("<3H", script.data, offset)
        if (record, player) != (key, 0) or opponent not in names:
            return {}
        rows[event] = offset, names[opponent]
    return rows


def set_win_route(output: bytearray, offset: int, selector: int, route: str) -> None:
    """The memory board belongs to the event, even when the opponent changes."""
    if route not in ("memory", "shop"):
        raise ValueError("expected memory or shop")
    if struct.unpack_from("<H", output, offset + 0x2E)[0] != selector:
        raise ValueError("conflicting memory game selector in data.bin")
    if route == "memory" and output[offset + 0x30:offset + 0x32] == b"\xff\xff":
        raise ValueError("disabled memory game key in data.bin")
    if route == "shop":
        struct.pack_into("<H", output, offset + 0x2E, 0)


def build_campaign_duels(script: Script, code: bytes, data: bytes, stream: TextIO, group: DuelGroup = CAMPAIGN) -> bytes:
    rows = campaign_duels(script, group)
    if not rows or any(code[ip:ip + 9] != script.code[ip:ip + 9] for _, ip, *_ in group.events):
        raise ValueError(f"{group.filename}: campaign duel calls differ from the template")
    reader = csv.reader(stream, strict=True)
    header = next(reader, None)
    if header != CAMPAIGN_FIELDS and not (group.memory_selectors and header == SHOP_ROUTES):
        optional = " with optional after_win" if group.memory_selectors else ""
        raise ValueError(f"{group.filename}: expected CSV header event,opponent{optional}")
    output = bytearray(data)
    for line, row in enumerate(reader, 2):
        try:
            if len(row) != len(header):
                raise ValueError(f"expected {len(header)} fields")
            event, opponent = int(row[0]), row[1]
            entry = rows.pop(event, None)
            if entry is None:
                raise ValueError("unknown or duplicate campaign event")
            if opponent not in group.opponents:
                raise ValueError(f"expected one of {', '.join(group.opponents)}")
            offset, _ = entry
            if data[offset:offset + 6] != script.data[offset:offset + 6]:
                raise ValueError("conflicting campaign duel in data.bin")
            if header == SHOP_ROUTES:
                selector = group.memory_selectors[event]
                if struct.unpack_from("<H", script.data, offset + 0x2E)[0] != selector:
                    raise ValueError("unexpected memory game selector in template")
                set_win_route(output, offset, selector, row[2])
            struct.pack_into("<H", output, offset + 4, group.opponents[opponent])
        except ValueError as error:
            raise ValueError(f"{group.filename} line {line}: {error}") from error
    if rows:
        raise ValueError(f"missing event in {group.filename}")
    return bytes(output)


# Event, opponent, duel01 instruction, VM record address and memory game selector.
SHOP_DUELS = (
    (760, "Narumi", 0x3C08, 0x2A04, 10),
    (770, "Salida Noula", 0x3C11, 0x2A40, 11),
)
SHOP_FIELDS = [*SHOP_ROUTES, "first_turn", "shuffle_seed"]
SHOP_STARTERS = {"player": 0, "opponent": 1}


def shop_duels(script: Script) -> dict[int, tuple[str, int, int]]:
    """Recognize the two BYYP shop records without treating arbitrary data as a duel."""
    if script.source != b"src\\duel01.ws":
        return {}
    rows = {}
    prefix = (len(script.code) + len(script.code) % 2) % 16
    for event, name, ip, address, selector in SHOP_DUELS:
        offset = address - prefix
        if (script.code[ip:ip + 3] != struct.pack("<BH", 0xB8, address)
                or offset + 0x3C > len(script.data)
                or struct.unpack_from("<H", script.data, offset + 0x2E)[0] != selector):
            return {}
        rows[event] = name, offset, selector
    return rows


def build_shop_duels(script: Script, code: bytes, data: bytes, stream: TextIO) -> bytes:
    rows = shop_duels(script)
    if not rows or any(code[ip:ip + 9] != script.code[ip:ip + 9] for _, _, ip, _, _ in SHOP_DUELS):
        raise ValueError("shop duel calls differ from the template")
    reader = csv.reader(stream, strict=True)
    header = next(reader, None)
    if header not in (SHOP_ROUTES, SHOP_FIELDS):
        raise ValueError(f"expected CSV header {','.join(SHOP_FIELDS)}")
    output = bytearray(data)
    for line, row in enumerate(reader, 2):
        try:
            if len(row) != len(header):
                raise ValueError(f"expected {len(header)} fields")
            event, name, route = row[:3]
            entry = rows.pop(int(event), None)
            if entry is None or entry[0] != name:
                raise ValueError("unknown, duplicate or changed shop opponent")
            _, offset, selector = entry
            set_win_route(output, offset, selector, route)
            if header == SHOP_FIELDS:
                first, seed = row[3:]
                if first not in ("default", *SHOP_STARTERS):
                    raise ValueError("expected default, player or opponent")
                if not seed.isascii() or not seed.isdecimal() or int(seed) > 65535:
                    raise ValueError("expected shuffle seed from 0 to 65535")
                # The two original turn options differ. Keep the script's own
                # value for default and leave the intervening halfword alone.
                turn = struct.unpack_from("<H", script.data, offset + 0x12)[0]
                for field, value in ((0x12, SHOP_STARTERS.get(first, turn)), (0x16, int(seed))):
                    pos = offset + field
                    if data[pos:pos + 2] != script.data[pos:pos + 2]:
                        raise ValueError("conflicting opening in data.bin")
                    struct.pack_into("<H", output, pos, value)
        except ValueError as error:
            raise ValueError(f"shop_duels.csv line {line}: {error}") from error
    if rows:
        raise ValueError("missing shop opponent")
    return bytes(output)


# Six discovery bits per opponent. Duplicate CIDs alias the first matching bit.
PRIZE_FIELDS = ["event", "opponent", "first", "middle_1", "middle_2", "pool_1", "pool_2", "pool_3"]
PRIZES = struct.Struct("<6H")
# Card_AddCopies skips Speed World, Speed World 2 and the tokens in sUncollectibleCids.
UNCOLLECTIBLE = {0xD48, 0xDAC, *range(0xF3C, 0xF58), 0xF59, 0xF5B, *range(0xF5D, 0xF80), *range(0xF81, 0xF88)}


def bike_prizes(script: Script) -> dict[int, tuple[str, int, int]]:
    """Identify the three original boards by invitation, independent of opponent edits."""
    rows = {}
    for event, (offset, name) in campaign_duels(script, BIK01).items():
        selector = BIK01.memory_selectors[event]
        if struct.unpack_from("<H", script.data, offset + 0x2E)[0] != selector:
            return {}
        rows[event] = name, offset, selector
    return rows


def build_memory_prizes(script: Script, code: bytes, data: bytes, stream: TextIO, ids: Path | None) -> bytes:
    rows = shop_duels(script)
    if not rows or any(code[ip:ip + 9] != script.code[ip:ip + 9] for _, _, ip, _, _ in SHOP_DUELS):
        raise ValueError("shop duel calls differ from the template")
    bike = bike_prizes(script)
    rows.update(bike)
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != PRIZE_FIELDS:
        raise ValueError(f"expected CSV header {','.join(PRIZE_FIELDS)}")
    allowed = None
    if ids is not None:
        from card_prop import cids_by_index

        allowed = set(cids_by_index(ids.read_bytes())[1:]) - UNCOLLECTIBLE
    output = bytearray(data)
    for line, row in enumerate(reader, 2):
        try:
            key, name, *values = row
            event = int(key)
            entry = rows.pop(event, None)
            if entry is None or entry[0] != name:
                raise ValueError("unknown, duplicate or changed shop opponent")
            if event in bike and any(code[ip:ip + 9] != script.code[ip:ip + 9] for _, ip, *_ in BIK01.events):
                raise ValueError("bike shop duel calls differ from the template")
            offset = entry[1] + 0x30
            original = PRIZES.unpack_from(script.data, offset)
            if PRIZES.unpack_from(data, offset) != original:
                raise ValueError("conflicting memory prizes in data.bin")
            prizes = tuple(map(int, values))
            if len(prizes) != 6 or len(set(prizes)) != 6:
                raise ValueError("expected six distinct prize CIDs")
            if allowed is None:
                if prizes != original:
                    raise ValueError("edited prizes require --card-ids pointing to card_intid.bin")
            elif not allowed.issuperset(prizes):
                raise ValueError("unknown or uncollectible prize CID")
            PRIZES.pack_into(output, offset, *prizes)
        except ValueError as error:
            raise ValueError(f"memory_prizes.csv line {line}: {error}") from error
    # The original two-row format leaves all three bike shop boards untouched.
    if rows and rows != bike:
        raise ValueError("missing shop opponent in memory_prizes.csv")
    return bytes(output)


# The seven routes in black01 share one conditional write to the pickup flag.
UNLOCK_FLAGS = {"flag_2c0f": 0x2C0F, "flag_27e0": 0x27E0}
UNLOCK_FIELDS = ["require_flag", "set_flag"]


def has_pickup_unlock(listing: dict[int, Instruction]) -> bool:
    block = (
        (0x34E5, "mov ax, imm16", 90), (0x34E8, "call target16", 0x1F39),
        (0x34EB, "mov ax, imm16", 0x2C0F), (0x34EE, "call target16", 0x1D65),
        (0x34F1, "test ax, ax", None), (0x34F3, "je target8", 0x34FE),
        (0x34F5, "mov ax, imm16", 0x29E8), (0x34F8, "mov bx, imm16", 1),
        (0x34FB, "call target16", 0x1D41), (0x34FE, "mov ax, imm16", 0x27D8),
        (0x3501, "call target16", 0x1D65),
    )
    for offset, text, value in block:
        ins = listing.get(offset)
        if ins is None or (ins.text, ins.value) != (text, value):
            return False
    return all((ins := listing.get(site)) is not None and (ins.text, ins.value) == ("call target16", 0x34E3)
               for site in (0x4821, 0x483B, 0x4854, 0x486D, 0x4886, 0x489F, 0x48B8))


def pickup_requirement(stream: TextIO) -> int:
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != UNLOCK_FIELDS:
        raise ValueError("expected require_flag,set_flag in pickup_unlock.csv")
    row = next(reader, [])
    if len(row) != 2 or next(reader, None) is not None:
        raise ValueError("expected one pair of flags in pickup_unlock.csv")
    if row[0] not in UNLOCK_FLAGS or row[1] != "flag_29e8":
        raise ValueError("pickup_unlock.csv requires flag_2c0f or flag_27e0 and must set flag_29e8")
    return UNLOCK_FLAGS[row[0]]


# Sparkling item, DP branch. Each path adds the same minimum to the
# 32-bit payment and to the caption register (a sign-extended byte).
PICKUP_FLAGS = {"flag_29e8": 0x29E8, "flag_27e0": 0x27E0}
PICKUP_FIELDS = ["flag_29e8", "minimum_dp", "maximum_dp"]
PICKUP_ROWS = ((0x3490, 30, 50), (0x34AF, 50, 100))


def has_pickup_dp(listing: dict[int, Instruction]) -> bool:
    def matches(offset, text, value):
        ins = listing.get(offset)
        return ins is not None and (ins.text, ins.value) == (text, value)

    if not (matches(0x3486, "mov ax, imm16", 0x29E8) and matches(0x3489, "call target16", 0x1D65)
            and matches(0x348E, "jne target8", 0x34AF) and matches(0x34AD, "jmp target8", 0x34CC)):
        return False
    for pos, low, high in PICKUP_ROWS:
        if not (matches(pos, "mov ax, imm16", high - low + 1)
                and matches(pos + 3, "call target16", 0x33DA)
                and matches(pos + 12, "add ax, imm16", low)
                and matches(pos + 18, "call target16", 0x18CF)
                and matches(pos + 21, "add cx, imm8", low)
                and matches(pos + 26, "call target16", 0x1B15)):
            return False
    return any(ins.text == "call target16" and ins.value == 0x33E6 for ins in listing.values())


def build_pickup_dp(code: bytes, stream: TextIO) -> bytes:
    reader = csv.reader(stream, strict=True)
    header = next(reader, [])
    if not header or header[1:] != PICKUP_FIELDS[1:] or header[0] not in PICKUP_FLAGS:
        raise ValueError("invalid pickup_dp.csv header (use flag_29e8 or flag_27e0, minimum_dp, maximum_dp)")
    remaining = dict(enumerate(PICKUP_ROWS))
    output = bytearray(code)
    struct.pack_into("<H", output, 0x3487, PICKUP_FLAGS[header[0]])
    for line, row in enumerate(reader, 2):
        try:
            flag, low, high = map(int, row)
            if flag not in remaining:
                raise ValueError("unknown or duplicate flag state")
            pos, _, _ = remaining.pop(flag)
            span = high - low + 1
            # The four-digit caption skips every leading zero, including zero itself.
            if not 1 <= low <= 127 or not low <= high <= 9999:
                raise ValueError("expected minimum 1..127 and maximum from the minimum to 9999")
            struct.pack_into("<H", output, pos + 1, span)
            struct.pack_into("<H", output, pos + 13, low)
            output[pos + 23] = low
        except ValueError as error:
            raise ValueError(f"pickup_dp.csv line {line}: {error}") from error
    if remaining:
        raise ValueError("missing flag state in pickup_dp.csv")
    return bytes(output)


def export(source: Path, output: Path, *, paths_only: bool = False, labels_only: bool = False,
           backgrounds_only: bool = False) -> None:
    tree = source.is_dir()
    supplemental = paths_only or labels_only or backgrounds_only
    files = ("code.csv", "data.bin", "paths.csv", "label.csv", "backgrounds.csv", "before_wait.csv",
             "before_message.csv", "message_if.csv", "message_choice.csv", "race_courses.csv", "race_limits.csv",
             "shop_duels.csv", "memory_prizes.csv", "pickup_dp.csv", "pickup_unlock.csv",
             *(group.filename for group in DUEL_GROUPS))
    if paths_only:
        files = ("paths.csv",)
    elif labels_only:
        files = ("label.csv",)
    elif backgrounds_only:
        files = ("backgrounds.csv",)
    tables = {}
    for path in sorted(source.rglob("*.lzws")) if tree else [source]:
        if not path.is_file():
            continue
        folder = output / path.relative_to(source) if tree else output
        if supplemental and not folder.is_dir():
            continue
        if supplemental and not all(
            (folder / name).is_file() for name in ("code.csv", "data.bin")
        ):
            raise ValueError(f"missing code.csv or data.bin in {folder}")
        for name in files:
            if (folder / name).exists():
                raise ValueError(f"refusing to overwrite {folder / name}")
        script = parse(path.read_bytes())
        label = startup_label(script) if "label.csv" in files else None
        stems = background_stems(script) if "backgrounds.csv" in files else {}
        races = race_calls(script.code, script.data) if "race_courses.csv" in files else {}
        tables[folder] = script, label, stems, races
    if not tables:
        raise ValueError(f"no matching scripts in {source} for {output}")
    for folder, (script, label, stems, races) in tables.items():
        folder.mkdir(parents=True, exist_ok=True)
        if "code.csv" in files:
            listing = instructions(script.code)
            with (folder / "code.csv").open(
                "x", encoding="utf-8", newline=""
            ) as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(FIELDS)
                writer.writerows(ins.row() for ins in listing.values())
            for name, header in (("before_wait.csv", WRITE_FIELDS), ("before_message.csv", MESSAGE_FIELDS),
                                 ("message_if.csv", CONDITION_FIELDS), ("message_choice.csv", CHOICE_FIELDS)):
                with (folder / name).open("x", encoding="utf-8", newline="") as stream:
                    csv.writer(stream, lineterminator="\n").writerow(header)
            if has_pickup_unlock(listing):
                with (folder / "pickup_unlock.csv").open("x", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(UNLOCK_FIELDS)
                    writer.writerow(("flag_2c0f", "flag_29e8"))
            if has_pickup_dp(listing):
                with (folder / "pickup_dp.csv").open("x", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(PICKUP_FIELDS)
                    writer.writerows((flag, low, high) for flag, (_, low, high) in enumerate(PICKUP_ROWS))
            for group in DUEL_GROUPS:
                campaign = campaign_duels(script, group)
                if not campaign:
                    continue
                with (folder / group.filename).open("x", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    # Keep a two-column export for layouts with nonstandard or disabled boards.
                    routes = group.memory_selectors and all(
                        struct.unpack_from("<H", script.data, offset + 0x2E)[0] == group.memory_selectors[event]
                        and script.data[offset + 0x30:offset + 0x32] != b"\xff\xff"
                        for event, (offset, _) in campaign.items()
                    )
                    writer.writerow(SHOP_ROUTES if routes else CAMPAIGN_FIELDS)
                    for event, (_, name) in campaign.items():
                        writer.writerow((event, name, "memory") if routes else (event, name))
            shop = shop_duels(script)
            if shop:
                with (folder / "shop_duels.csv").open("x", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(SHOP_FIELDS)
                    for event, (name, offset, _) in shop.items():
                        seed, = struct.unpack_from("<H", script.data, offset + 0x16)
                        writer.writerow((event, name, "memory", "default", seed))
                with (folder / "memory_prizes.csv").open("x", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(PRIZE_FIELDS)
                    for event, (name, offset, _) in (shop | bike_prizes(script)).items():
                        writer.writerow((event, name, *PRIZES.unpack_from(script.data, offset + 0x30)))
            with (folder / "data.bin").open("xb") as stream:
                stream.write(script.data)
        for name, fields, rows in (
            ("race_courses.csv", COURSE_FIELDS, races),
            ("race_limits.csv", LIMIT_FIELDS, race_limits(script.data, races)),
        ):
            if rows:
                with (folder / name).open("x", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(fields)
                    for call, (offset, value) in rows.items():
                        writer.writerow([f"0x{call:04x}", f"0x{offset:04x}", value, value])
        if "paths.csv" in files:
            with (folder / "paths.csv").open("x", encoding="utf-8", newline="") as stream:
                export_paths(script.data, stream)
        if stems:
            with (folder / "backgrounds.csv").open("x", encoding="utf-8", newline="") as stream:
                write_paths(stems, stream)
        if label is not None:
            offset, raw = label
            with (folder / "label.csv").open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(PATH_FIELDS)
                writer.writerow([f"0x{offset:04x}", len(raw), raw.decode("shift_jis"), ""])


def build(template: Path, folder: Path, output: Path, *, extra: Path | None = None,
          card_ids: Path | None = None, price: Path | None = None) -> None:
    listing = folder / "code.csv"
    binary = folder / "data.bin"
    paths = folder / "paths.csv"
    label = folder / "label.csv"
    backgrounds = folder / "backgrounds.csv"
    writes = folder / "before_wait.csv"
    messages = folder / "before_message.csv"
    conditions = folder / "message_if.csv"
    choices = folder / "message_choice.csv"
    courses = folder / "race_courses.csv"
    limits = folder / "race_limits.csv"
    campaigns = {group.filename: folder / group.filename for group in DUEL_GROUPS}
    shop = folder / "shop_duels.csv"
    prizes = folder / "memory_prizes.csv"
    pickup = folder / "pickup_dp.csv"
    unlock = folder / "pickup_unlock.csv"
    inputs = (template, listing, binary, paths, label, backgrounds, writes, messages, conditions, choices, courses, limits,
              *campaigns.values(), shop, prizes, pickup, unlock)
    if price is not None:
        inputs += (price,)
    if card_ids is not None:
        inputs += (card_ids,)
    added = ()
    if extra is not None:
        from rpg_text import EXTRA_START, extra_lines

        if template.suffix != ".lzws" or template.stem not in EXTRA_START:
            groups = ", ".join(f"{group}.lzws" for group in EXTRA_START)
            raise ValueError(f"extra dialogue requires {groups}")
        inputs += (extra,)
        added = extra_lines(extra, template.stem).keys()
    if output.exists() and any(output.samefile(p) for p in inputs if p.exists()):
        raise ValueError("output would overwrite an input")
    script = parse(template.read_bytes())
    data = binary.read_bytes()
    if len(data) != len(script.data):
        raise ValueError(f"expected {len(script.data)} bytes in {binary}")
    if paths.exists():
        with paths.open(encoding="utf-8-sig", newline="") as stream:
            data = build_paths(script.data, data, stream)
    if backgrounds.exists():
        with backgrounds.open(encoding="utf-8-sig", newline="") as stream:
            data = build_paths(script.data, data, stream, backgrounds=script)
    if label.exists():
        with label.open(encoding="utf-8-sig", newline="") as stream:
            data = build_label(script, data, stream)
    with listing.open(encoding="utf-8-sig", newline="") as stream:
        code = build_code(script.code, stream, pickup=pickup if pickup.exists() else None,
                          unlock=unlock if unlock.exists() else None)
    for group in DUEL_GROUPS:
        campaign = campaigns[group.filename]
        if campaign.exists():
            with campaign.open(encoding="utf-8-sig", newline="") as stream:
                data = build_campaign_duels(script, code, data, stream, group)
    if shop.exists():
        with shop.open(encoding="utf-8-sig", newline="") as stream:
            data = build_shop_duels(script, code, data, stream)
    if prizes.exists():
        with prizes.open(encoding="utf-8-sig", newline="") as stream:
            data = build_memory_prizes(script, code, data, stream, card_ids)
    if courses.exists():
        with courses.open(encoding="utf-8-sig", newline="") as stream:
            data = build_courses(script, code, data, stream)
    if limits.exists():
        with limits.open(encoding="utf-8-sig", newline="") as stream:
            data = build_race_table(script, code, data, stream, limits=True)
    if writes.exists():
        with writes.open(encoding="utf-8-sig", newline="") as stream:
            code = insert_writes(script.code, code, stream)
    if messages.exists():
        with messages.open(encoding="utf-8-sig", newline="") as stream:
            code = insert_writes(script.code, code, stream, messages=True)
    if conditions.exists():
        with conditions.open(encoding="utf-8-sig", newline="") as stream:
            code = insert_conditions(script.code, code, stream, added=added)
    if choices.exists():
        with choices.open(encoding="utf-8-sig", newline="") as stream:
            code = insert_choices(script.code, code, stream, added=added)
    if price is not None:
        import rpg_price

        amount = rpg_price.read_price(price, template.stem)
        if amount is not None:
            code = rpg_price.set_price(code, template.stem, amount)
    blob = Script(script.source, script.unk_34, code, data).pack()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(blob)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    slots = commands.add_parser("registrations", help="list startup slots and their editable code.csv rows")
    slots.add_argument("source", type=Path)
    loads = commands.add_parser("map-loads", help="list consecutive map loads after the slot-zero label")
    loads.add_argument("source", type=Path)
    releases = commands.add_parser("map-releases", help="list direct calls to release a map slot")
    releases.add_argument("source", type=Path)
    variables = commands.add_parser("variables", help="index save variable reads and writes in a script or tree")
    variables.add_argument("source", type=Path)
    waits = commands.add_parser("waits", help="list direct wait calls for before_wait.csv")
    waits.add_argument("source", type=Path)
    messages = commands.add_parser("messages", help="list literal dialogue calls for before_message.csv")
    messages.add_argument("source", type=Path)
    dump = commands.add_parser("export", help="split one script or a directory tree")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    extra = dump.add_mutually_exclusive_group()
    extra.add_argument(
        "--paths-only",
        action="store_true",
        help="add paths.csv to existing script directories",
    )
    extra.add_argument(
        "--labels-only",
        action="store_true",
        help="add label.csv to existing script directories with a slot-zero label",
    )
    extra.add_argument(
        "--backgrounds-only",
        action="store_true",
        help="add backgrounds.csv for literal command 0x400 names in existing script directories",
    )
    writer = commands.add_parser("build", help="rebuild one compressed script")
    writer.add_argument("template", type=Path)
    writer.add_argument("folder", type=Path)
    writer.add_argument("output", type=Path)
    writer.add_argument("--extra-lines", "--home-lines", type=Path, help="allow new messages for a supported story group")
    writer.add_argument("--price", type=Path, help="price.csv shared with the localized offer")
    writer.add_argument("--card-ids", type=Path, help="card_intid.bin for validating memory prizes")
    args = parser.parse_args()
    if args.command == "registrations":
        list_registrations(args.source, sys.stdout)
    elif args.command == "map-loads":
        list_map_loads(args.source, sys.stdout)
    elif args.command == "map-releases":
        list_map_releases(args.source, sys.stdout)
    elif args.command == "variables":
        list_variables(args.source, sys.stdout)
    elif args.command == "messages":
        _, _, calls = write_sites(parse(args.source.read_bytes()).code, messages=True)
        print("call,speaker,message")
        for call, (speaker, message) in calls.items():
            print(f"0x{call:04x},{speaker:#x},{message}")
    elif args.command == "waits":
        _, _, calls = wait_sites(parse(args.source.read_bytes()).code)
        print("call")
        for call in sorted(calls):
            print(f"0x{call:04x}")
    elif args.command == "export":
        export(args.source, args.output, paths_only=args.paths_only, labels_only=args.labels_only,
               backgrounds_only=args.backgrounds_only)
    else:
        build(args.template, args.folder, args.output, extra=args.extra_lines, card_ids=args.card_ids,
              price=args.price)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"rpg_ws: {error}")
