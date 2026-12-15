#!/usr/bin/env python3
"""Export and rebuild BYYP's RPG minimap projection table."""

import argparse
import csv
import re
import struct
from pathlib import Path

ARCHIVE = "Data_arc_pac/bin.pac"
MEMBER = "rader_map.bin"
COUNT = 60
ROW = struct.Struct("<h8shhh")
COLUMNS = ["key", "divisor", "origin_x", "origin_z"]


def validate(index, key, divisor, x, z, seen):
    if not re.fullmatch(r"[a-z]{3}[0-9]{2}_r", key):
        raise ValueError(f"record {index}: invalid minimap key {key!r}")
    if key in seen:
        raise ValueError(f"record {index}: duplicate key {key}")
    seen.add(key)
    if not 1 <= divisor <= 32767:
        raise ValueError(f"{key}: divisor must be in 1..32767")
    if not all(-32768 <= n <= 32767 for n in (x, z)):
        raise ValueError(f"{key}: origins must fit signed 16-bit integers")


def decode(raw):
    if len(raw) != COUNT * ROW.size:
        raise ValueError(f"expected {COUNT} records of {ROW.size} bytes")
    result = []
    seen = set()
    for i, (prefix, name, divisor, x, z) in enumerate(ROW.iter_unpack(raw)):
        # Record zero holds the search bound in place of its index.
        if prefix != (i or COUNT):
            raise ValueError(f"record {i}: invalid count or index {prefix}")
        if name[-1]:
            raise ValueError(f"record {i}: unterminated key")
        key = name[:-1].decode("ascii")
        validate(i, key, divisor, x, z, seen)
        result.append((key, divisor, x, z))
    return result


def build(stream):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    output = bytearray()
    seen = set()
    for i, fields in enumerate(reader):
        if i >= COUNT:
            raise ValueError(f"expected only {COUNT} minimaps")
        if len(fields) != len(COLUMNS) or not all(
            re.fullmatch(r"-?[0-9]+", value) for value in fields[1:]
        ):
            raise ValueError(f"line {reader.line_num}: expected a key and three decimal integers")
        key = fields[0]
        divisor, x, z = map(int, fields[1:])
        validate(i, key, divisor, x, z, seen)
        output.extend(ROW.pack(i or COUNT, key.encode("ascii"), divisor, x, z))
    if len(seen) != COUNT:
        raise ValueError(f"expected {COUNT} minimaps, got {len(seen)}")
    return bytes(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "build"))
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "export":
            rows = decode(args.source.read_bytes())
            with args.output.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(COLUMNS)
                writer.writerows(rows)
        else:
            with args.source.open(encoding="utf-8-sig", newline="") as stream:
                raw = build(stream)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(raw)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
