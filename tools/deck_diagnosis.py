#!/usr/bin/env python3
"""Export and rebuild BYYP deck diagnosis weights and scores by CID."""

import argparse
import csv
import struct
from pathlib import Path

import card_prop

ARCHIVE = "Data_arc_pac/bin.pac"
MEMBER = "deckdiagnosis.bin"
COUNT = card_prop.RECORD_COUNT - 1
ROW = struct.Struct("<H9B")
COLUMNS = ["cid", "a100", "a75", "a50", "a25", "b100", "b75", "b50", "b25", "score"]
STOP_CID = 9401


def decode(raw, cids=None):
    if len(raw) != COUNT * ROW.size:
        raise ValueError(f"{MEMBER}: expected {COUNT} rows of {ROW.size} bytes")
    rows = list(ROW.iter_unpack(raw))
    last = card_prop.CID_FIRST - 1
    for i, (cid, *values) in enumerate(rows):
        if not last < cid < card_prop.CID_END:
            raise ValueError(f"row {i + 1}: expected ascending card IDs, got {cid}")
        if cids is not None and cid != cids[i]:
            raise ValueError(f"row {i + 1}: expected CID {cids[i]} from card_intid.bin, got {cid}")
        last = cid
        for column, value in enumerate(values[:8], 1):
            low, high = (1, 95) if column <= 4 else (4, 111)
            if value != 255 and not low <= value <= high:
                raise ValueError(f"CID {cid}: {COLUMNS[column]} must be {low}..{high} or 255")
        if values[-1] not in range(0, 101, 5):
            raise ValueError(f"CID {cid}: score must be 0..100 in steps of five")
    if not any(row[0] == STOP_CID for row in rows):
        raise ValueError(f"missing search stop CID {STOP_CID}")
    return rows


def export(rows, stream):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(rows)


def build(stream, cids):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != COLUMNS:
        raise ValueError("expected CSV header " + ",".join(COLUMNS))
    raw = bytearray()
    for i, row in enumerate(reader):
        if i >= COUNT or len(row) != len(COLUMNS) or row[0] != str(cids[i]):
            raise ValueError(f"line {reader.line_num}: expected ten columns in ascending card ID order")
        values = []
        for name, field in zip(COLUMNS[1:], row[1:]):
            if not field.isascii() or not field.isdecimal() or len(field) > 3 or int(field) > 255:
                raise ValueError(f"line {reader.line_num}: expected a decimal byte in {name}")
            values.append(int(field))
        raw.extend(ROW.pack(cids[i], *values))
    decode(raw, cids)
    return bytes(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "build"))
    parser.add_argument("source", type=Path)
    parser.add_argument("ids", type=Path, help="card_intid.bin from bin2.pac")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.output.resolve() in (args.source.resolve(), args.ids.resolve()):
            raise ValueError("use a separate output file")
        cids = sorted(card_prop.cids_by_index(args.ids.read_bytes())[1:])
        if args.action == "export":
            rows = decode(args.source.read_bytes(), cids)
            with args.output.open("x", encoding="utf-8", newline="") as stream:
                export(rows, stream)
        else:
            with args.source.open(encoding="utf-8-sig", newline="") as stream:
                raw = build(stream, cids)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(raw)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
