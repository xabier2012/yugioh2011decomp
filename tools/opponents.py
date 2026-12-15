#!/usr/bin/env python3
"""Edit BYYP character offsets and enemy status as a shared row-indexed CSV."""

import argparse
import csv
import io
import re
import struct
from pathlib import Path

from card_prop import cids_by_index

ARCHIVE = "Data_arc_pac/bin.pac"
CHARACTER = "character.bin"
STATUS = "enemystatus.bin"
MEMBERS = (CHARACTER, STATUS)
COUNT = 301
RECORD = struct.Struct("<HH6BH")
COLUMNS = ["row", "offset_steps", "value_02", "selector_04",
           "value_05", "value_06", "value_07", "value_08", "value_09", "cid_0a"]


def decode(name, raw):
    if name == CHARACTER:
        if len(raw) != COUNT or max(raw) > 6:
            raise ValueError(f"{name}: expected {COUNT} offsets in 0..6")
        return list(raw)
    if name != STATUS or len(raw) != COUNT * RECORD.size:
        raise ValueError(f"expected {COUNT} twelve-byte records in {STATUS}")
    rows = list(RECORD.iter_unpack(raw))
    for i, row in enumerate(rows):
        if row[0] != i:
            raise ValueError(f"{name}: expected ID {i}, got {row[0]}")
        if (row[2] == 0) != (i in (0, 1, 277)) or row[2] > 176:
            raise ValueError(f"row {i}: invalid selector {row[2]}")
    return rows


def export(character, status, stream):
    offsets = decode(CHARACTER, character)
    rows = decode(STATUS, status)
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for offset, (index, *values) in zip(offsets, rows, strict=True):
        writer.writerow((index, offset, *values))


def build(stream, cids):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    character = bytearray()
    status = bytearray()
    for i, fields in enumerate(reader):
        if i >= COUNT or len(fields) != len(COLUMNS) or fields[0] != str(i):
            raise ValueError(f"line {reader.line_num}: expected ordered rows 0..{COUNT - 1} with ten columns")
        if not all(re.fullmatch(r"[0-9]{1,5}", s) for s in fields):
            raise ValueError(f"row {i}: expected unsigned decimal fields")
        row, offset, *values = map(int, fields)
        if offset > 6:
            raise ValueError(f"row {i}: expected offset in 0..6")
        if values[-1] and values[-1] not in cids:
            raise ValueError(f"row {i}: unknown CID {values[-1]}")
        try:
            status.extend(RECORD.pack(row, *values))
        except struct.error as exc:
            raise ValueError(f"row {i}: {exc}") from exc
        character.append(offset)
    decode(STATUS, status)
    return {CHARACTER: bytes(character), STATUS: bytes(status)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    dump = commands.add_parser("export", help="join both files from the extracted bin directory")
    dump.add_argument("directory", type=Path)
    dump.add_argument("csv", type=Path)
    pack = commands.add_parser("build", help="rebuild one member selected by the output filename")
    pack.add_argument("csv", type=Path)
    pack.add_argument("ids", type=Path)
    pack.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "export":
            character, status = ((args.directory / name).read_bytes() for name in MEMBERS)
            text = io.StringIO()
            export(character, status, text)
            with args.csv.open("x", encoding="utf-8", newline="") as stream:
                stream.write(text.getvalue())
        else:
            if args.output.name not in MEMBERS:
                raise ValueError(f"output must be named {CHARACTER} or {STATUS}")
            if args.output.exists() and any(args.output.samefile(p) for p in (args.csv, args.ids)):
                raise ValueError("output would overwrite an input")
            with args.csv.open(encoding="utf-8-sig", newline="") as stream:
                files = build(stream, set(cids_by_index(args.ids.read_bytes())))
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(files[args.output.name])
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
