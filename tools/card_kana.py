#!/usr/bin/env python3
"""Edit paired BYYP card name search keys without changing names or display order.

    python tools/card_kana.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/kana
    python tools/card_kana.py build s card_kana_s.jsonl card_intid.bin build/kana
"""

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Iterable

from card_prop import RECORD_COUNT, cids_by_index
from card_text import LANGUAGES, unique_fields

PAIRS = (*LANGUAGES, "base")
TABLE = struct.Struct(f"<{RECORD_COUNT}H")
FIELDS = {"internal_id", "cid", "first", "second"}

# The Japanese search keys are stored as numbers, high byte first in CP932
# but low byte first in the files. Keep the two opaque Korean words literal.
ASCII = {i: chr(i) for i in range(32, 127)}
JAPANESE = {i: i.to_bytes(2, "big").decode("cp932") for i in range(0x829F, 0x82F2)}
JAPANESE[0x815B] = "ー"
KOREAN = {**ASCII, 0x8145: "0x8145", 0x83B6: "0x83B6"}


def filenames(language: str) -> tuple[str, str]:
    if language == "base":
        return "card_kana.bin", "card_kana2.bin"
    if language not in LANGUAGES:
        raise ValueError(f"unknown search key pair {language}")
    return f"card_kana1_{language}.bin", f"card_kana2_{language}.bin"


def alphabet(language: str) -> dict[int, str]:
    if language in ("j", "r", "base"):
        return {0: "", **JAPANESE}
    return {0: "", **(KOREAN if language == "k" else ASCII)}


def export_lines(language: str, cids: list[int], first: bytes, second: bytes) -> list[str]:
    if len(first) != TABLE.size or len(second) != TABLE.size:
        raise ValueError(f"{language}: expected two {TABLE.size}-byte search tables")
    chars = alphabet(language)
    lines = []
    for i, (a, b) in enumerate(zip(TABLE.unpack(first), TABLE.unpack(second))):
        if i == 0:
            if a or b:
                raise ValueError(f"{language}: internal ID zero must have two zero keys")
            continue
        try:
            row = {"internal_id": i, "cid": f"0x{cids[i]:04X}", "first": chars[a], "second": chars[b]}
        except KeyError as error:
            raise ValueError(f"{language}, ID {i}: unsupported key {error.args[0]:#06x}") from error
        lines.append(json.dumps(row, ensure_ascii=False))
    return lines


def build_files(language: str, cids: list[int], lines: Iterable[str]) -> tuple[bytes, bytes]:
    codes = {char: value for value, char in alphabet(language).items()}
    first, second = [0], [0]
    for i, line in enumerate(lines, 1):
        try:
            row = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(row, dict) or row.keys() != FIELDS:
                raise ValueError("expected internal_id, cid, first and second")
            if i >= RECORD_COUNT or type(row["internal_id"]) is not int or row["internal_id"] != i:
                raise ValueError("expected consecutive internal IDs starting at 1")
            if row["cid"] != f"0x{cids[i]:04X}":
                raise ValueError(f"CID does not match internal ID {i}")
            for field, column in (("first", first), ("second", second)):
                key = row[field]
                if not isinstance(key, str) or key not in codes:
                    raise ValueError(f"unsupported {field} key {key!r}")
                column.append(codes[key])
        except ValueError as error:
            raise ValueError(f"{language}, line {i}: {error}") from error
    if len(first) != RECORD_COUNT:
        raise ValueError(f"expected {RECORD_COUNT - 1} cards, found {len(first) - 1}")
    return TABLE.pack(*first), TABLE.pack(*second)


def export(source: Path, directory: Path, language: str | None = None) -> None:
    cids = cids_by_index((source / "card_intid.bin").read_bytes())
    outputs = {}
    for pair in (language,) if language else PAIRS:
        path = directory / f"card_kana_{pair}.jsonl"
        if path.exists():
            raise FileExistsError(f"refusing to overwrite {path}")
        blobs = [(source / name).read_bytes() for name in filenames(pair)]
        outputs[path] = export_lines(pair, cids, *blobs)
    directory.mkdir(parents=True, exist_ok=True)
    for path, lines in outputs.items():
        with path.open("x", encoding="utf-8", newline="\n") as out:
            out.write("\n".join(lines) + "\n")


def build(language: str, source: Path, ids: Path, directory: Path) -> None:
    cids = cids_by_index(ids.read_bytes())
    with source.open(encoding="utf-8-sig") as stream:
        blobs = build_files(language, cids, stream)
    paths = [directory / name for name in filenames(language)]
    for path in paths:
        if path.exists() and (path.samefile(source) or path.samefile(ids)):
            raise ValueError(f"output would overwrite an input: {path}")
    if all(path.exists() for path in paths) and paths[0].samefile(paths[1]):
        raise ValueError("search outputs point to the same file")
    directory.mkdir(parents=True, exist_ok=True)
    for path, data in zip(paths, blobs):
        path.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    read = commands.add_parser("export", help="write one JSON Lines file per pair")
    read.add_argument("bin2", type=Path)
    read.add_argument("directory", type=Path)
    read.add_argument("--language", choices=PAIRS)
    write = commands.add_parser("build", help="make two search tables for one pair")
    write.add_argument("language", choices=PAIRS)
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
    except (OSError, ValueError) as error:
        sys.exit(f"card kana: {error}")
