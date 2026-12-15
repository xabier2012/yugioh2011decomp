#!/usr/bin/env python3
"""Export and rebuild indexed dialogue from BYYP tutorial.pac.

Usage:
    python tools/tutorial_text.py export extract/eur_pac/Data_arc_pac/tutorial extract/eur_pac/tutorial_text
    python tools/tutorial_text.py build s tuto_text_s.jsonl build/tuto_text_s.bin
"""

import argparse
import json
import struct
import sys
from collections.abc import Iterable
from pathlib import Path

from card_text import unique_fields

LANGUAGES = tuple("jegfisk")
CODECS = {lang: "cp1252" for lang in "egfis"} | {"j": "cp932", "k": "cp949"}
COUNT = 730
ENTRY = struct.Struct("<II")
INDEX_SIZE = COUNT * ENTRY.size
# Distance from the read destination to the next referenced BSS object in ov003.
BUFFER_SIZE = 0x400


def encode_text(language: str, text: str) -> bytes:
    if not isinstance(text, str) or "\0" in text:
        raise ValueError("expected text without embedded NULs")
    codec = CODECS[language]
    raw = text.encode(codec)
    if raw.decode(codec) != text:
        raise ValueError(f"text does not round-trip in {codec}")
    block = raw + bytes(4 - len(raw) % 4)
    if len(block) > BUFFER_SIZE:
        raise ValueError(f"padded text exceeds {BUFFER_SIZE} bytes")
    return block


def export_lines(language: str, data: bytes) -> list[str]:
    if len(data) < INDEX_SIZE:
        raise ValueError("truncated tutorial text index")
    pos = INDEX_SIZE
    lines = []
    for i, (offset, size) in enumerate(ENTRY.iter_unpack(data[:INDEX_SIZE])):
        if offset != pos or not size or size % 4 or size > len(data) - pos:
            raise ValueError(f"invalid tutorial text range at ID {i}")
        block = data[pos : pos + size]
        try:
            text = block.rstrip(b"\0").decode(CODECS[language])
            if encode_text(language, text) != block:
                raise ValueError("invalid termination, padding or encoding")
        except ValueError as error:
            raise ValueError(f"{language}, ID {i}: {error}") from error
        lines.append(json.dumps({"id": i, "text": text}, ensure_ascii=False))
        pos += size
    if pos != len(data):
        raise ValueError("trailing bytes after tutorial text")
    return lines


def build_file(language: str, lines: Iterable[str]) -> bytes:
    records = {}
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(row, dict) or row.keys() != {"id", "text"}:
                raise ValueError("expected id and text")
            i = row["id"]
            if type(i) is not int or not 0 <= i < COUNT or i in records:
                raise ValueError(f"invalid or duplicate tutorial text ID {i!r}")
            records[i] = encode_text(language, row["text"])
        except ValueError as error:
            raise ValueError(f"{language}, line {number}: {error}") from error
    if len(records) != COUNT:
        raise ValueError(f"expected {COUNT} texts, found {len(records)}")

    data = bytearray(INDEX_SIZE)
    for i in range(COUNT):
        block = records[i]
        ENTRY.pack_into(data, i * ENTRY.size, len(data), len(block))
        data.extend(block)
    return bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="create UTF-8 JSON Lines files")
    export.add_argument("tutorial", type=Path)
    export.add_argument("directory", type=Path)
    export.add_argument("--language", choices=LANGUAGES)
    build = commands.add_parser("build", help="generate one binary text table")
    build.add_argument("language", choices=LANGUAGES)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        outputs = {}
        for lang in args.language or LANGUAGES:
            path = args.directory / f"tuto_text_{lang}.jsonl"
            if path.exists():
                raise ValueError(f"refusing to overwrite {path}")
            data = (args.tutorial / f"tuto_text_{lang}.bin").read_bytes()
            outputs[path] = export_lines(lang, data)
        args.directory.mkdir(parents=True, exist_ok=True)
        for path, lines in outputs.items():
            with path.open("x", encoding="utf-8", newline="\n") as out:
                out.write("\n".join(lines) + "\n")
    else:
        if args.output.exists() and args.output.samefile(args.source):
            raise ValueError(f"output would overwrite an input: {args.output}")
        with args.source.open(encoding="utf-8-sig") as stream:
            data = build_file(args.language, stream)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"tutorial_text: {error}")
