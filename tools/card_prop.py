#!/usr/bin/env python3
"""Convert BYYP properties, packs, passwords, costs, genres and links to CSV and back.

Usage:
    python tools/card_prop.py export card_prop.bin card_prop.csv
    python tools/card_prop.py build card_prop.csv card_intid.bin build/card_prop.bin
    python tools/card_prop.py export --table pack card_pack.bin card_pack.csv
    python tools/card_prop.py build --table pass card_pass.csv card_intid.bin build/card_pass.bin
    python tools/card_prop.py export --table pwcost card_pwcost.bin card_pwcost.csv
    python tools/card_prop.py export --table genre card_genre.bin card_genre.csv
    python tools/card_prop.py export --table link card_link.bin card_link.csv
    python tools/card_prop.py add-link card_link.csv card_intid.bin linked.csv 7315 4007

Exports other than properties read card_intid.bin beside the input file.
See docs/formats/cards.md for the layouts and ID mapping.
"""

import argparse
import csv
import struct
import sys
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import TextIO

RECORD_COUNT = 4306
CID_FIRST = 0xD48
CID_END = 0x24E9
CID_MASK = 0x3FFF
INDEX_MASK = 0x3FFF
STAT_UNKNOWN = 0x1FF


@dataclass(frozen=True)
class Table:
    record: struct.Struct
    fields: dict[str, tuple[int, int]]
    stores_cid: bool = False

    @property
    def columns(self) -> list[str]:
        return ["internal_id", "cid", *self.fields]


# Bit positions in each little-endian record. Only CardProp stores the CID.
PROPERTIES = Table(
    struct.Struct("<Q"),
    {
        "atk": (14, 9),
        "def": (23, 9),
        "unk_04_0": (32, 1),
        "type": (33, 5),
        "attribute": (38, 4),
        "level": (42, 4),
        "icon": (46, 3),
        "race": (49, 5),
        "unk_04_22": (54, 10),
    },
    stores_cid=True,
)
PACKS = Table(
    struct.Struct("<Q"),
    {
        "rarity_0": (0, 8),
        "rarity_1": (8, 8),
        "unk_2": (16, 8),
        "pack_0": (24, 8),
        "pack_1": (32, 8),
        "unk_5": (40, 24),
    },
)
PASSWORDS = Table(struct.Struct("<I"), {"password": (0, 32)})
PASSWORD_COSTS = Table(struct.Struct("<H"), {"cost": (0, 16)})
GENRES = Table(struct.Struct("<Q"), {"genres": (0, 64)})
TABLES = {
    "prop": PROPERTIES, "pack": PACKS, "pass": PASSWORDS, "pwcost": PASSWORD_COSTS, "genre": GENRES,
}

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
    if field == "genres":
        return " ".join(str(bit) for bit in range(64) if value & (1 << bit))
    if field in ("atk", "def"):
        return "?" if value == STAT_UNKNOWN else str(value * 10)
    if field == "password":
        if value > 99_999_999:
            raise ValueError(f"password exceeds eight digits: {value}")
        return f"{value:08d}"
    labels = LABELS.get(field, ())
    return labels[value] if value < len(labels) else str(value)


def parse_value(field: str, text: str) -> int:
    text = text.strip().upper()
    if field == "genres":
        mask = 0
        for token in text.split():
            bit = int(token)
            if not 0 <= bit < 64 or mask & (1 << bit):
                raise ValueError(f"invalid or duplicate genre {bit}")
            mask |= 1 << bit
        return mask
    if field == "password":
        if not text.isascii() or not text.isdecimal() or len(text) > 8:
            raise ValueError("expected one to eight decimal digits")
        return int(text)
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


def cids_by_index(ids: bytes) -> list[int]:
    """Invert card_intid.bin, ignoring both flag bits and absent CIDs."""
    if len(ids) != (CID_END - CID_FIRST) * 2:
        raise ValueError("wrong size for card_intid.bin")
    cids = [0] * RECORD_COUNT
    for cid, (entry,) in enumerate(struct.iter_unpack("<H", ids), CID_FIRST):
        index = entry & INDEX_MASK
        if not index:
            continue
        if index >= RECORD_COUNT or cids[index]:
            raise ValueError(f"invalid or duplicate ID {index} in card_intid.bin")
        cids[index] = cid
    if 0 in cids[1:]:
        raise ValueError("missing internal ID in card_intid.bin")
    return cids


def export_csv(
    data: bytes, stream: TextIO, table: Table = PROPERTIES, ids: bytes | None = None
) -> None:
    if len(data) != RECORD_COUNT * table.record.size or any(data[: table.record.size]):
        raise ValueError("expected 4306 records including an empty record 0")
    cids = None
    if not table.stores_cid:
        if ids is None:
            raise ValueError("this table needs card_intid.bin")
        cids = cids_by_index(ids)
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(table.columns)
    for index, (record,) in enumerate(table.record.iter_unpack(data)):
        if index == 0:
            continue
        cid = record & CID_MASK if cids is None else cids[index]
        values = [
            display(field, (record >> shift) & ((1 << width) - 1))
            for field, (shift, width) in table.fields.items()
        ]
        writer.writerow([index, f"0x{cid:04X}", *values])


def build_table(stream: TextIO, ids: bytes, table: Table = PROPERTIES) -> bytes:
    """Place rows by internal ID, checking each CID against card_intid.bin."""
    cids = cids_by_index(ids)
    rows = csv.reader(stream, strict=True)
    columns = table.columns
    if next(rows, None) != columns:
        raise ValueError(f"expected CSV header {','.join(columns)}")
    data = bytearray(RECORD_COUNT * table.record.size)
    seen = set()
    for row in rows:
        if len(row) != len(columns):
            raise ValueError(f"line {rows.line_num}: expected {len(columns)} columns")
        field = "internal_id"
        try:
            index = int(row[0])
            if not 1 <= index < RECORD_COUNT or index in seen:
                raise ValueError(f"invalid or duplicate ID {index}")
            seen.add(index)
            field = "cid"
            cid = parse_value(field, row[1])
            if cids[index] != cid:
                raise ValueError(f"CID {cid:#x} does not map to ID {index}")
            record = cid if table.stores_cid else 0
            for (field, (shift, width)), text in zip(table.fields.items(), row[2:]):
                value = parse_value(field, text)
                if not 0 <= value < 1 << width:
                    raise ValueError(f"{value} does not fit in {width} bits")
                record |= value << shift
            table.record.pack_into(data, index * table.record.size, record)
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
    for command in (export, build):
        command.add_argument("--table", choices=[*TABLES, "link"], default="prop")
    add = commands.add_parser(
        "add-link", help="link two base CIDs in a new CSV using a single-member group"
    )
    add.add_argument("source", type=Path)
    add.add_argument("ids", type=Path, help="card_intid.bin")
    add.add_argument("output", type=Path)
    add.add_argument("first", help="first base CID, decimal or 0x-prefixed")
    add.add_argument("second", help="second base CID, decimal or 0x-prefixed")
    args = parser.parse_args()
    if args.command == "add-link":
        from card_link import add_direct_link, number

        text, index = add_direct_link(
            args.source.read_text(encoding="utf-8-sig"),
            set(cids_by_index(args.ids.read_bytes())[1:]),
            number(args.first),
            number(args.second),
        )
        with args.output.open("x", encoding="utf-8", newline="") as out:
            out.write(text)
        print(f"Added a direct link at index {index} in {args.output}")
    elif args.command == "export":
        buffer = StringIO()
        data = args.source.read_bytes()
        ids = (
            None
            if args.table == "prop"
            else args.source.with_name("card_intid.bin").read_bytes()
        )
        if args.table == "link":
            from card_link import export_links

            export_links(data, buffer, set(cids_by_index(ids)[1:]))
        else:
            export_csv(data, buffer, TABLES[args.table], ids)
        with args.output.open("x", encoding="utf-8", newline="") as out:
            out.write(buffer.getvalue())
    else:
        if args.output.exists() and any(
            args.output.samefile(path) for path in (args.source, args.ids)
        ):
            raise ValueError("output must be separate from both inputs")
        with args.source.open(encoding="utf-8-sig", newline="") as stream:
            ids = args.ids.read_bytes()
            if args.table == "link":
                from card_link import build_links

                data = build_links(stream, set(cids_by_index(ids)[1:]))
            else:
                data = build_table(stream, ids, TABLES[args.table])
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"card_prop: {error}")
