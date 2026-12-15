#!/usr/bin/env python3
"""Edit fixed-width operands and data in BYYP RPG scripts.

Usage:
    python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_ws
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


def build_code(code: bytes, stream: TextIO) -> bytes:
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
    return bytes(result)


def export(source: Path, output: Path) -> None:
    tree = source.is_dir()
    tables = {}
    for path in sorted(source.rglob("*.lzws")) if tree else [source]:
        if not path.is_file():
            continue
        folder = output / path.relative_to(source) if tree else output
        for name in ("code.csv", "data.bin"):
            if (folder / name).exists():
                raise ValueError(f"refusing to overwrite {folder / name}")
        tables[folder] = parse(path.read_bytes())
    if not tables:
        raise ValueError(f"no scripts in {source}")
    for folder, script in tables.items():
        listing = instructions(script.code)
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "code.csv").open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(FIELDS)
            writer.writerows(ins.row() for ins in listing.values())
        with (folder / "data.bin").open("xb") as stream:
            stream.write(script.data)


def build(template: Path, folder: Path, output: Path) -> None:
    listing = folder / "code.csv"
    binary = folder / "data.bin"
    if output.exists() and any(output.samefile(p) for p in (template, listing, binary)):
        raise ValueError("output would overwrite an input")
    script = parse(template.read_bytes())
    data = binary.read_bytes()
    if len(data) != len(script.data):
        raise ValueError(f"expected {len(script.data)} bytes in {binary}")
    with listing.open(encoding="utf-8-sig", newline="") as stream:
        code = build_code(script.code, stream)
    blob = Script(script.source, script.unk_34, code, data).pack()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(blob)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="split one script or a directory tree")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    writer = commands.add_parser("build", help="rebuild one compressed script")
    writer.add_argument("template", type=Path)
    writer.add_argument("folder", type=Path)
    writer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        build(args.template, args.folder, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"rpg_ws: {error}")
