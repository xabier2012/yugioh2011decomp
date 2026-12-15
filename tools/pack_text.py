#!/usr/bin/env python3
"""Edit BYYP pack names and descriptions in bin.pac.

Usage:
    python tools/pack_text.py export extract/eur_pac/Data_arc_pac/bin extract/eur_pac/pack_text
    python tools/pack_text.py build s pack_text_s.jsonl build/packs
"""

import argparse
import json
import struct
import sys
from collections.abc import Iterable
from itertools import pairwise
from pathlib import Path

from card_text import unique_fields
from message_text import decode_block, encode_block

SUFFIXES = {
    "j": "jpn",
    "e": "eng",
    "g": "ger",
    "f": "fra",
    "i": "ita",
    "s": "spa",
    "k": "kor",
}
COUNT = 97
ENTRY = struct.Struct("<II")


def filenames(language: str) -> tuple[str, str, str]:
    suffix = SUFFIXES[language]
    return f"pack_indx{suffix}.bin", f"pack_name{suffix}.bin", f"pack_desc{suffix}.bin"


def export_lines(
    language: str, index: bytes, names: bytes, descriptions: bytes
) -> list[str]:
    if len(index) != COUNT * ENTRY.size:
        raise ValueError(f"expected {COUNT} pack index records")
    offsets = list(ENTRY.iter_unpack(index))
    if offsets[0] != (0, 0):
        raise ValueError("pack names and descriptions must start at zero")
    # The last pair points to pack 96. Only the file lengths bound its strings.
    offsets.append((len(names), len(descriptions)))
    lines = []
    for i, ((a, b), (end_a, end_b)) in enumerate(pairwise(offsets)):
        if not (a < end_a <= len(names) and b < end_b <= len(descriptions)):
            raise ValueError(f"invalid pack offsets at ID {i}")
        try:
            row = {
                "id": i,
                "name": decode_block(language, names[a:end_a]),
                "description": decode_block(language, descriptions[b:end_b]),
            }
        except ValueError as error:
            raise ValueError(f"{language}, ID {i}: {error}") from error
        lines.append(json.dumps(row, ensure_ascii=False))
    return lines


def build_files(language: str, lines: Iterable[str]) -> tuple[bytes, bytes, bytes]:
    records = {}
    for number, line in enumerate(lines, 1):
        field = "record"
        try:
            row = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(row, dict) or row.keys() != {"id", "name", "description"}:
                raise ValueError("expected id, name and description")
            i = row["id"]
            if type(i) is not int or not 0 <= i < COUNT or i in records:
                raise ValueError(f"invalid or duplicate pack ID {i!r}")
            field = "name"
            name = encode_block(language, row[field])
            field = "description"
            records[i] = name, encode_block(language, row[field])
        except ValueError as error:
            raise ValueError(f"{language}, line {number}, {field}: {error}") from error
    if len(records) != COUNT:
        raise ValueError(f"expected {COUNT} packs, found {len(records)}")

    index = bytearray()
    names = bytearray()
    descriptions = bytearray()
    for i in range(COUNT):
        index.extend(ENTRY.pack(len(names), len(descriptions)))
        name, description = records[i]
        names.extend(name)
        descriptions.extend(description)
    return bytes(index), bytes(names), bytes(descriptions)


def export(source: Path, output: Path, language: str | None = None) -> None:
    tables = {}
    for lang in (language,) if language else SUFFIXES:
        path = output / f"pack_text_{lang}.jsonl"
        if path.exists():
            raise ValueError(f"refusing to overwrite {path}")
        files = [(source / name).read_bytes() for name in filenames(lang)]
        tables[path] = export_lines(lang, *files)
    output.mkdir(parents=True, exist_ok=True)
    for path, lines in tables.items():
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write("\n".join(lines) + "\n")


def build(language: str, source: Path, output: Path) -> None:
    paths = [output / name for name in filenames(language)]
    for path in paths:
        if path.exists() and path.samefile(source):
            raise ValueError(f"output would overwrite an input: {path}")
    with source.open(encoding="utf-8-sig") as stream:
        files = build_files(language, stream)
    output.mkdir(parents=True, exist_ok=True)
    for path, data in zip(paths, files):
        path.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser(
        "export", help="create one UTF-8 JSON Lines file per language"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    dump.add_argument("--language", choices=SUFFIXES)
    writer = commands.add_parser("build", help="rebuild one index and both text files")
    writer.add_argument("language", choices=SUFFIXES)
    writer.add_argument("source", type=Path)
    writer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output, args.language)
    else:
        build(args.language, args.source, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"pack_text: {error}")
