#!/usr/bin/env python3
"""Edit BYYP tutorial command streams as CSV.

Usage:
    python tools/tutorial_cmd.py export extract/eur_pac/Data_arc_pac/tutorial extract/eur_pac/tutorial_commands
    python tools/tutorial_cmd.py build tuto_cmd_00.csv card_intid.bin build/tuto_cmd_00.lzbin
"""

import argparse
import csv
import io
import struct
import sys
from pathlib import Path

from card_prop import cids_by_index
from lz import LZ10, compress, decompress
from tutorial_text import COUNT as TEXT_COUNT

RECORD = struct.Struct("<4H")
HEADER = ["command", "a", "b", "c"]
NAMES = {
    0: "end",
    0x4001: "text_1",
    0x4002: "text_2",
    0x4005: "label",
    0x4006: "jump",
    0x4007: "jump_if_equal",
    0x4008: "text_8",
    0x4009: "card",
    0x4010: "on_event",
    0x4011: "set_flag",
    0x4012: "clear_flag",
}
CODES = {name: op for op, name in NAMES.items()}
# Preserve the full command word on the non-tutorial dispatch path.
FORWARDED = {
    0x03,
    0x04,
    0x0A,
    0x0C,
    0x0D,
    0x0F,
    0x21,
    0x27,
    0x2C,
    0x2D,
    0x34,
    0x44,
    0x56,
    0x61,
    0x8027,
    0x8056,
}
COMMANDS = FORWARDED | set(range(0x4001, 0x4015)) - {0x400B} | {0}
Row = tuple[int, int, int, int]


def validate(rows: list[Row], cids: set[int] | None = None) -> None:
    if not rows or rows[-1] != (0, 0, 0, 0):
        raise ValueError("expected a final end,0,0,0")
    labels = set()
    targets = []
    for line, (op, a, b, c) in enumerate(rows[:-1], 2):
        if not op:
            raise ValueError(f"line {line}: early end")
        if op not in COMMANDS:
            raise ValueError(f"line {line}: unknown command {op:#06x}")
        if op in (0x4001, 0x4002, 0x4008) and a >= TEXT_COUNT:
            raise ValueError(f"line {line}: invalid text ID {a}")
        if op == 0x4005:
            if a in labels:
                raise ValueError(f"line {line}: duplicate label {a}")
            labels.add(a)
        elif op == 0x4006:
            targets.append((line, a))
        elif op == 0x4007 or (op == 0x4010 and a):
            targets.append((line, b))
        elif op == 0x4010 and (b or c):
            raise ValueError(f"line {line}: use on_event,0,0,0 to clear the event")
        elif op == 0x4009 and a > 2 and cids is not None and a not in cids:
            raise ValueError(f"line {line}: invalid CID {a}")
        elif op in (0x4011, 0x4012) and a >= 32:
            raise ValueError(f"line {line}: invalid flag bit {a}")
    for line, target in targets:
        if target not in labels:
            raise ValueError(f"line {line}: missing label {target}")


def export_csv(blob: bytes) -> str:
    if not blob.startswith(bytes([LZ10])):
        raise ValueError("expected LZ10 tutorial commands")
    data = decompress(blob)
    if len(data) % RECORD.size:
        raise ValueError("incomplete command record")
    rows = list(RECORD.iter_unpack(data))
    validate(rows)
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(HEADER)
    for op, a, b, c in rows:
        writer.writerow([NAMES.get(op, f"0x{op:04X}"), a, b, c])
    return stream.getvalue()


def number(token: str) -> int:
    value = int(token, 16 if token.lower().startswith("0x") else 10)
    if not 0 <= value <= 0xFFFF:
        raise ValueError(f"expected a 16-bit unsigned value, got {token!r}")
    return value


def build_csv(text: str, cids: set[int]) -> bytes:
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    if next(reader, None) != HEADER:
        raise ValueError("expected command,a,b,c")
    rows = []
    for line, row in enumerate(reader, 2):
        try:
            command, a, b, c = row
            op = CODES[command] if command in CODES else number(command)
            rows.append((op, number(a), number(b), number(c)))
        except ValueError as error:
            raise ValueError(f"line {line}: {error}") from error
    validate(rows, cids)
    return compress(b"".join(RECORD.pack(*row) for row in rows), LZ10)


def export(source: Path, output: Path) -> None:
    tables = {}
    tree = source.is_dir()
    for path in sorted(source.glob("tuto_cmd_*.lzbin")) if tree else [source]:
        dest = output / path.with_suffix(".csv").name if tree else output
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_csv(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no tutorial command files in {source}")
    for dest, text in tables.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)


def build(source: Path, ids: Path, output: Path) -> None:
    if output.exists() and (output.samefile(source) or output.samefile(ids)):
        raise ValueError("output would overwrite an input")
    cids = set(cids_by_index(ids.read_bytes()))
    try:
        data = build_csv(source.read_text(encoding="utf-8-sig"), cids)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{source}: {error}") from error
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export one command file or a directory")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    writer = commands.add_parser("build", help="build a compressed command file")
    writer.add_argument("source", type=Path)
    writer.add_argument("ids", type=Path)
    writer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        build(args.source, args.ids, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"tutorial_cmd: {error}")
