#!/usr/bin/env python3
"""Edit BYYP's CID to internal ID map and the two independent lookup flags.

    python tools/card_ids.py export extract/eur_pac/Data_arc_pac/bin2/card_intid.bin card_ids.csv
    python tools/card_ids.py build card_ids.csv build/card_intid.bin --properties card_prop.bin
"""

import argparse
import csv
import struct
import sys
from pathlib import Path
from typing import TextIO

from card_prop import CID_END, CID_FIRST, CID_MASK, INDEX_MASK, LABELS, PROPERTIES, RECORD_COUNT, cids_by_index

COLUMNS = ["cid", "internal_id", "field_spell", "monster"]
TABLE = struct.Struct(f"<{CID_END - CID_FIRST}H")


def validate(data: bytes, properties: bytes | None = None) -> list[int]:
    cids = cids_by_index(data)
    for cid, word in enumerate(TABLE.unpack(data), CID_FIRST):
        if word and not word & INDEX_MASK:
            raise ValueError(f"CID {cid:#06x}: flags on an empty slot")
    if properties is not None:
        record = PROPERTIES.record
        if len(properties) != RECORD_COUNT * record.size:
            raise ValueError("wrong size for card_prop.bin")
        for index, (value,) in enumerate(record.iter_unpack(properties)):
            if value & CID_MASK != cids[index]:
                raise ValueError(f"ID {index}: CID {cids[index]:#06x} disagrees with card_prop.bin")
    return cids


def flag_differences(data: bytes, properties: bytes) -> list[str]:
    """Report differences from the BYYP convention without rewriting explicit edits."""
    cids = validate(data, properties)
    words = TABLE.unpack(data)
    differences = []
    spell = LABELS["type"].index("SPELL")
    trap = LABELS["type"].index("TRAP")
    field_icon = LABELS["icon"].index("FIELD")
    type_shift, type_width = PROPERTIES.fields["type"]
    icon_shift, icon_width = PROPERTIES.fields["icon"]
    for index, (value,) in enumerate(PROPERTIES.record.iter_unpack(properties)):
        if index == 0:
            continue
        cid = cids[index]
        card_type = (value >> type_shift) & ((1 << type_width) - 1)
        icon = (value >> icon_shift) & ((1 << icon_width) - 1)
        field = card_type == spell and icon == field_icon
        monster = card_type not in (spell, trap)
        if words[cid - CID_FIRST] >> 14 != (field | (monster << 1)):
            differences.append(f"0x{cid:04X}")
    return differences


def export(source: Path, output: Path) -> None:
    data = source.read_bytes()
    validate(data)
    with output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(COLUMNS)
        for cid, word in enumerate(TABLE.unpack(data), CID_FIRST):
            writer.writerow([f"0x{cid:04X}", word & INDEX_MASK, (word >> 14) & 1, word >> 15])


def build_table(stream: TextIO, properties: bytes | None = None) -> bytes:
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    words = {}
    for row in rows:
        try:
            if len(row) != len(COLUMNS):
                raise ValueError("expected four columns")
            raw_cid, raw_id, field_spell, monster = row
            cid = int(raw_cid, 0)
            if cid in words or not CID_FIRST <= cid < CID_END:
                raise ValueError(f"invalid or duplicate CID {cid:#06x}")
            index = int(raw_id)
            if not 0 <= index < RECORD_COUNT:
                raise ValueError(f"invalid internal ID {index}")
            if field_spell not in ("0", "1") or monster not in ("0", "1"):
                raise ValueError("flags must be 0 or 1")
            words[cid] = index | int(field_spell) << 14 | int(monster) << 15
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if len(words) != CID_END - CID_FIRST:
        raise ValueError(f"expected {CID_END - CID_FIRST} CIDs, found {len(words)}")
    data = TABLE.pack(*(words[cid] for cid in range(CID_FIRST, CID_END)))
    validate(data, properties)
    return data


def build(source: Path, output: Path, properties: Path | None = None) -> None:
    if output.exists() and any(output.samefile(p) for p in (source, properties) if p is not None):
        raise ValueError("output must be separate from inputs")
    with source.open(encoding="utf-8-sig", newline="") as stream:
        data = build_table(stream, properties.read_bytes() if properties else None)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    read = commands.add_parser("export", help="write all CIDs to a new CSV")
    write = commands.add_parser("build", help="encode the complete CSV without a binary template")
    for command in (read, write):
        command.add_argument("source", type=Path)
        command.add_argument("output", type=Path)
    write.add_argument("--properties", type=Path, help="check the reverse mapping in card_prop.bin")
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        build(args.source, args.output, args.properties)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"card IDs: {error}")
