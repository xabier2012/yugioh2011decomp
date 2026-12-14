#!/usr/bin/env python3
"""Convert the BYYP card property table to editable CSV and back.

Usage:
    python tools/card_prop.py export card_prop.bin card_prop.csv
    python tools/card_prop.py build card_prop.csv card_intid.bin build/card_prop.bin

See docs/formats/cards.md for the two packed words and the internal ID mapping.
"""

import argparse
import csv
import struct
import sys
from io import StringIO
from pathlib import Path
from typing import TextIO

RECORD = struct.Struct("<Q")
RECORD_COUNT = 4306
CID_FIRST = 0xD48
CID_END = 0x24E9
INDEX_MASK = 0x3FFF
STAT_UNKNOWN = 0x1FF

# Bit positions in the little-endian record. The second word starts at bit 32.
FIELDS = {
    "cid": (0, 14),
    "atk": (14, 9),
    "def": (23, 9),
    "unk_04_0": (32, 1),
    "type": (33, 5),
    "attribute": (38, 4),
    "level": (42, 4),
    "icon": (46, 3),
    "race": (49, 5),
    "unk_04_22": (54, 10),
}
COLUMNS = ["internal_id", *FIELDS]

# Enum suffixes from include/card.h. Keep unassigned codes numeric.
LABELS = {
    "type": [
        "NORMAL",
        "EFFECT",
        "FUSION",
        "FUSION_EFFECT",
        "RITUAL",
        "RITUAL_EFFECT",
        "TOON",
        "SPIRIT",
        "UNION",
        "GEMINI",
        "TOKEN",
        "11",
        "12",
        "SPELL",
        "TRAP",
        "TUNER",
        "TUNER_EFFECT",
        "SYNCHRO",
        "SYNCHRO_EFFECT",
        "SYNCHRO_TUNER",
        "DARK_TUNER",
        "DARK_SYNCHRO",
    ],
    "attribute": [
        "NONE",
        "LIGHT",
        "DARK",
        "WATER",
        "FIRE",
        "EARTH",
        "WIND",
        "DIVINE",
        "SPELL",
        "TRAP",
    ],
    "icon": [
        "NONE",
        "COUNTER",
        "FIELD",
        "EQUIP",
        "CONTINUOUS",
        "QUICK_PLAY",
        "RITUAL",
        "NORMAL",
    ],
    "race": [
        "NONE",
        "DRAGON",
        "ZOMBIE",
        "FIEND",
        "PYRO",
        "SEA_SERPENT",
        "ROCK",
        "MACHINE",
        "FISH",
        "DINOSAUR",
        "INSECT",
        "BEAST",
        "BEAST_WARRIOR",
        "PLANT",
        "AQUA",
        "WARRIOR",
        "WINGED_BEAST",
        "FAIRY",
        "SPELLCASTER",
        "THUNDER",
        "REPTILE",
        "PSYCHIC",
        "DIVINE_BEAST",
        "SPELL",
        "TRAP",
    ],
}


def display(field: str, value: int) -> str:
    if field in ("atk", "def"):
        return "?" if value == STAT_UNKNOWN else str(value * 10)
    if field == "cid":
        return f"0x{value:04X}"
    labels = LABELS.get(field, ())
    return labels[value] if value < len(labels) else str(value)


def parse_value(field: str, text: str) -> int:
    text = text.strip().upper()
    labels = LABELS.get(field, ())
    if text in labels:
        return labels.index(text)
    if field in ("atk", "def"):
        if text == "?":
            return STAT_UNKNOWN
        value = int(text)
        if value % 10 or not 0 <= value < STAT_UNKNOWN * 10:
            raise ValueError("expected ? or a multiple of 10 from 0 to 5100")
        return value // 10
    return int(text, 16 if text.startswith("0X") else 10)


def export_csv(data: bytes, stream: TextIO) -> None:
    if len(data) != RECORD_COUNT * RECORD.size or any(data[: RECORD.size]):
        raise ValueError("expected 4306 records including an empty record 0")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for index, (record,) in enumerate(RECORD.iter_unpack(data)):
        if index == 0:
            continue
        values = [
            display(field, (record >> shift) & ((1 << width) - 1))
            for field, (shift, width) in FIELDS.items()
        ]
        writer.writerow([index, *values])


def build_table(stream: TextIO, ids: bytes) -> bytes:
    """Place rows by internal ID, checking each CID against card_intid.bin."""
    if len(ids) != (CID_END - CID_FIRST) * 2:
        raise ValueError("wrong size for card_intid.bin")
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    data = bytearray(RECORD_COUNT * RECORD.size)
    seen = set()
    for row in rows:
        if len(row) != len(COLUMNS):
            raise ValueError(f"line {rows.line_num}: expected {len(COLUMNS)} columns")
        field = "internal_id"
        try:
            index = int(row[0])
            if not 1 <= index < RECORD_COUNT or index in seen:
                raise ValueError(f"invalid or duplicate ID {index}")
            seen.add(index)
            record = 0
            for (field, (shift, width)), text in zip(FIELDS.items(), row[1:]):
                value = parse_value(field, text)
                if not 0 <= value < 1 << width:
                    raise ValueError(f"{value} does not fit in {width} bits")
                if field == "cid":
                    if not CID_FIRST <= value < CID_END:
                        raise ValueError(f"CID {value:#x} out of range")
                    entry = struct.unpack_from("<H", ids, (value - CID_FIRST) * 2)[0]
                    if entry & INDEX_MASK != index:
                        raise ValueError(f"CID {value:#x} does not map to ID {index}")
                record |= value << shift
            RECORD.pack_into(data, index * RECORD.size, record)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}, {field}: {error}") from error
    if len(seen) != RECORD_COUNT - 1:
        raise ValueError(f"expected {RECORD_COUNT - 1} cards, found {len(seen)}")
    return bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser(
        "export", help="create a new CSV without overwriting edits"
    )
    export.add_argument("source", type=Path)
    export.add_argument("output", type=Path)
    build = commands.add_parser(
        "build", help="encode the CSV using the game's CID mapping"
    )
    build.add_argument("source", type=Path)
    build.add_argument("ids", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        buffer = StringIO()
        export_csv(args.source.read_bytes(), buffer)
        with args.output.open("x", encoding="utf-8", newline="") as out:
            out.write(buffer.getvalue())
    else:
        if args.output.exists() and any(
            args.output.samefile(path) for path in (args.source, args.ids)
        ):
            raise ValueError("output must be separate from both inputs")
        with args.source.open(encoding="utf-8-sig", newline="") as stream:
            data = build_table(stream, args.ids.read_bytes())
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"card_prop: {error}")
