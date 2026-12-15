#!/usr/bin/env python3
"""Edit both BYYP card name-order lookups by moving whole CSV rows.

    python tools/card_sort.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/sort
    python tools/card_sort.py build s card_sort_s.csv card_intid.bin build/sort
"""

import argparse
import csv
import struct
import sys
from pathlib import Path
from typing import TextIO

from card_prop import RECORD_COUNT, cids_by_index
from card_text import LANGUAGES

TABLE = struct.Struct(f"<{RECORD_COUNT}H")
HEADER = ["internal_id", "cid"]


def filenames(language: str) -> tuple[str, str]:
    return f"card_sort_{language}.bin", f"card_sort2_{language}.bin"


def unpack(ranks: bytes, order: bytes) -> tuple[int, ...]:
    """Return internal IDs in display order, excluding the reserved zero."""
    if len(ranks) != TABLE.size or len(order) != TABLE.size:
        raise ValueError(f"expected two {TABLE.size}-byte sort tables")
    positions = TABLE.unpack(ranks)
    cards = TABLE.unpack(order)
    if positions[0] or cards[0]:
        raise ValueError("sort position and internal ID zero must map to each other")
    for pos, index in enumerate(cards):
        if index >= RECORD_COUNT or positions[index] != pos:
            raise ValueError(f"sort tables disagree at position {pos}, internal ID {index}")
    return cards[1:]


def pack(stream: TextIO, cids: list[int]) -> tuple[bytes, bytes]:
    rows = csv.reader(stream, strict=True)
    if next(rows, []) != HEADER:
        raise ValueError("expected internal_id,cid header")
    positions = [0] * RECORD_COUNT
    cards = [0]
    for pos, row in enumerate(rows, 1):
        if len(row) != 2 or not row[0].isascii() or not row[0].isdecimal():
            raise ValueError(f"line {rows.line_num}: expected an internal ID and CID")
        index = int(row[0])
        if not 0 < index < RECORD_COUNT:
            raise ValueError(f"line {rows.line_num}: internal ID {index} out of range")
        if positions[index]:
            raise ValueError(f"line {rows.line_num}: duplicate internal ID {index}")
        if row[1] != str(cids[index]):
            raise ValueError(f"line {rows.line_num}: expected CID {cids[index]} for internal ID {index}")
        cards.append(index)
        positions[index] = pos
    if len(cards) != RECORD_COUNT:
        raise ValueError(f"missing internal ID {positions.index(0, 1)}")
    return TABLE.pack(*positions), TABLE.pack(*cards)


def export(source: Path, directory: Path, language: str | None = None) -> None:
    cids = cids_by_index((source / "card_intid.bin").read_bytes())
    outputs = {}
    for suffix in (language,) if language else LANGUAGES:
        path = directory / f"card_sort_{suffix}.csv"
        if path.exists():
            raise FileExistsError(f"refusing to overwrite {path}")
        try:
            outputs[path] = unpack(*[(source / name).read_bytes() for name in filenames(suffix)])
        except ValueError as error:
            raise ValueError(f"{suffix}: {error}") from error

    # Check every requested pair before creating the first CSV.
    directory.mkdir(parents=True, exist_ok=True)
    for path, cards in outputs.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(HEADER)
            writer.writerows((index, cids[index]) for index in cards)


def build(language: str, source: Path, ids: Path, directory: Path) -> None:
    cids = cids_by_index(ids.read_bytes())
    with source.open(encoding="utf-8-sig", newline="") as stream:
        blobs = pack(stream, cids)
    paths = [directory / name for name in filenames(language)]
    for path in paths:
        if path.exists() and (path.samefile(source) or path.samefile(ids)):
            raise ValueError(f"output would overwrite an input: {path}")
    if all(path.exists() for path in paths) and paths[0].samefile(paths[1]):
        raise ValueError("sort outputs point to the same file")
    directory.mkdir(parents=True, exist_ok=True)
    for path, data in zip(paths, blobs):
        path.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    read = commands.add_parser("export", help="write one CSV per language in name order")
    read.add_argument("bin2", type=Path)
    read.add_argument("directory", type=Path)
    read.add_argument("--language", choices=LANGUAGES)
    write = commands.add_parser("build", help="rebuild both sort tables for one language")
    write.add_argument("language", choices=LANGUAGES)
    write.add_argument("source", type=Path)
    write.add_argument("ids", type=Path)
    write.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.bin2, args.directory, args.language)
    else:
        build(args.language, args.source, args.ids, args.directory)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"card sort: {error}")
