#!/usr/bin/env python3
"""Edit the 253 BYYP deck filename references in bin.pac.

    python tools/deck_index.py export bin deck.pac deck_index.csv
    python tools/deck_index.py build deck_index.csv deck.pac output
"""

import argparse
import csv
import re
import struct
import sys
from pathlib import Path

from pac import parse_pac

COUNT = 253
INDEX = "deck_fileidx.bin"
NAMES = "deck_filename.bin"
HEADER = ["index", "stem"]


def pack(stems: list[str], decks: set[str]) -> tuple[bytes, bytes]:
    if len(stems) != COUNT:
        raise ValueError(f"expected {COUNT} filenames, got {len(stems)}")
    offsets = [0]
    names = bytearray()
    for i, stem in enumerate(stems):
        if not re.fullmatch(r"[a-zA-Z0-9_]+", stem):
            raise ValueError(f"index {i}: invalid deck stem {stem!r}")
        if len(f"Deck/{stem}.ydc") + 1 > 32:
            raise ValueError(f"index {i}: path exceeds the 32-byte buffer")
        if f"{stem.lower()}.ydc" not in decks:
            raise ValueError(f"index {i}: {stem}.ydc is absent from deck.pac")
        names.extend(stem.encode("ascii") + b"\0")
        offsets.append(len(names))
    return struct.pack(f"<{COUNT + 1}H", *offsets), bytes(names)


def unpack(index: bytes, names: bytes, decks: set[str]) -> list[str]:
    if len(index) != 2 * (COUNT + 1):
        raise ValueError("invalid deck index size")
    offsets = struct.unpack(f"<{COUNT + 1}H", index)
    if offsets[0] or offsets[-1] != len(names):
        raise ValueError("invalid first or final deck offset")
    stems = []
    for i, (start, end) in enumerate(zip(offsets, offsets[1:])):
        record = names[start:end]
        if not record.endswith(b"\0") or b"\0" in record[:-1]:
            raise ValueError(f"index {i}: expected one terminated filename")
        stems.append(record[:-1].decode("ascii"))
    if pack(stems, decks) != (index, names):
        raise ValueError("deck filenames do not round-trip")
    return stems


def export(source: Path, decks: set[str], output: Path) -> None:
    stems = unpack((source / INDEX).read_bytes(), (source / NAMES).read_bytes(), decks)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(enumerate(stems))


def build(source: Path, archive: Path, output: Path) -> None:
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, []) != HEADER:
            raise ValueError("expected index,stem header")
        stems = []
        for i, row in enumerate(rows):
            if len(row) != 2 or row[0] != str(i):
                raise ValueError(f"expected index {i} and one stem in order")
            stems.append(row[1])
    data = pack(stems, deck_names(archive.read_bytes()))
    paths = (output / INDEX, output / NAMES)
    for path in paths:
        if path.exists() and any(path.samefile(p) for p in (source, archive)):
            raise ValueError(f"output would overwrite an input: {path}")
    if all(p.exists() for p in paths) and paths[0].samefile(paths[1]):
        raise ValueError("deck outputs point to the same file")
    output.mkdir(parents=True, exist_ok=True)
    for path, content in zip(paths, data):
        path.write_bytes(content)


def deck_names(archive: bytes) -> set[str]:
    return {name.lower() for name, _ in parse_pac(archive)}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("export", "build"))
    parser.add_argument("source", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, deck_names(args.archive.read_bytes()), args.output)
    else:
        build(args.source, args.archive, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"deck index: {error}")
