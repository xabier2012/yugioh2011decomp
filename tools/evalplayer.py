#!/usr/bin/env python3
"""Edit the five profile adjustments per EvalPlayer row in BYYP."""

import argparse
import csv
import re
from pathlib import Path

ARCHIVE = "Data_arc_pac/bin.pac"
MEMBER = "evalplayer.bin"
COUNT = 160
COLUMNS = ["row", *(f"delta_{offset:02x}" for offset in range(0x22, 0x27))]


def row_index(selector):
    """Match the unsigned halfword input used by overlay 3, rejecting invalid reads."""
    block, item = divmod(selector, 40)
    index = block * 32 + item - 1
    if not 0 <= selector <= 0xFFFF or not 0 <= index < COUNT:
        raise ValueError(f"selector {selector} points outside {MEMBER}")
    return index


def apply(values, deltas):
    if len(values) != 5 or any(not 0 <= v <= 255 for v in values):
        raise ValueError("expected five profile bytes")
    adjusted = tuple(v + d for v, d in zip(values, deltas, strict=True))
    return adjusted if all(5 <= v <= 40 for v in adjusted) else tuple(values)


def validate(index, deltas):
    # Preserve the retail alphabet and balance, even though the reader only
    # checks the resulting profile values.
    if len(deltas) != 5 or any(abs(d) > 5 for d in deltas):
        raise ValueError(f"row {index}: expected five deltas in -5..5")
    if sum(deltas):
        raise ValueError(f"row {index}: deltas must sum to zero")


def decode(raw):
    if len(raw) != COUNT * 7:
        raise ValueError(f"expected {COUNT} seven-byte records")
    rows = []
    for i in range(COUNT):
        record = raw[i * 7:i * 7 + 7]
        if record[5:] != b"\r\n":
            raise ValueError(f"row {i}: expected CRLF")
        deltas = tuple(c - ord("F") for c in record[:5])
        validate(i, deltas)
        rows.append(deltas)
    return rows


def read_csv(stream):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    rows = []
    for i, fields in enumerate(reader):
        if len(fields) != len(COLUMNS) or fields[0] != str(i) or i >= COUNT:
            raise ValueError(f"line {reader.line_num}: expected {COUNT} ordered rows numbered 0..{COUNT - 1} with five deltas")
        if not all(re.fullmatch(r"[+-]?[0-9]+", s) for s in fields[1:]):
            raise ValueError(f"row {i}: expected decimal deltas")
        deltas = tuple(map(int, fields[1:]))
        validate(i, deltas)
        rows.append(deltas)
    if len(rows) != COUNT:
        raise ValueError(f"expected {COUNT} rows, got {len(rows)}")
    return rows


def build(stream):
    return b"".join(bytes(ord("F") + d for d in row) + b"\r\n" for row in read_csv(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("export", "build"):
        command = commands.add_parser(name)
        command.add_argument("source", type=Path)
        command.add_argument("output", type=Path)
    preview = commands.add_parser("preview", help="apply a selector to five profile bytes")
    preview.add_argument("source", type=Path, help="editable CSV")
    preview.add_argument("selector", type=int)
    preview.add_argument("values", nargs=5, type=int)
    args = parser.parse_args()
    try:
        if args.action == "export":
            rows = decode(args.source.read_bytes())
            with args.output.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(COLUMNS)
                for i, row in enumerate(rows):
                    writer.writerow((i, *row))
        else:
            with args.source.open(encoding="utf-8-sig", newline="") as stream:
                if args.action == "preview":
                    i = row_index(args.selector)
                    deltas = read_csv(stream)[i]
                    print(f"row {i}, deltas {deltas}, result {apply(args.values, deltas)}")
                    return
                raw = build(stream)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(raw)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
