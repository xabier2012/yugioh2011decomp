#!/usr/bin/env python3
"""Export BYYP battle effects by card ID or rebuild battleeffect.bin from CSV."""

import argparse
import csv
from pathlib import Path

ARCHIVE = "Data_arc_pac/bin.pac"
MEMBER = "battleeffect.bin"
FIRST_CID = 0x0ED9
LAST_CID = 0x24E8
COUNT = LAST_CID - FIRST_CID + 1
# Each code selects both a row in overlay 3 and a complete se10xx resource group.
EFFECTS = (1, 2, 4, 5, 6, 7, 9, 11, 13, 14, 15, 16, 18, 19, 27, 28, 29, 30, 31)
COLUMNS = ["cid", "effect"]


def decode(raw):
    if len(raw) != COUNT:
        raise ValueError(f"expected {COUNT} bytes in {MEMBER}, got {len(raw)}")
    for cid, effect in enumerate(raw, FIRST_CID):
        if effect not in EFFECTS:
            raise ValueError(f"CID {cid}: no battle graphics for effect {effect}")
    return raw


def export(raw, stream):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(enumerate(raw, FIRST_CID))


def build(stream):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != COLUMNS:
        raise ValueError("expected CSV header cid,effect")
    raw = bytearray()
    for cid, row in enumerate(reader, FIRST_CID):
        if cid > LAST_CID or len(row) != 2 or row[0] != str(cid):
            raise ValueError(f"line {reader.line_num}: expected ordered CIDs {FIRST_CID}..{LAST_CID}")
        value = row[1]
        if not value.isascii() or not value.isdecimal() or len(value) > 2:
            raise ValueError(f"CID {cid}: expected a one- or two-digit effect")
        raw.append(int(value))
    return decode(bytes(raw))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "build"))
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.source.resolve() == args.output.resolve():
            raise ValueError("use a separate output file")
        if args.action == "export":
            raw = decode(args.source.read_bytes())
            with args.output.open("x", encoding="utf-8", newline="") as stream:
                export(raw, stream)
        else:
            with args.source.open(encoding="utf-8-sig", newline="") as stream:
                raw = build(stream)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(raw)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
