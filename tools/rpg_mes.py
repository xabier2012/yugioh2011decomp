#!/usr/bin/env python3
"""Edit Japanese RPG script message lists in RPG_SCRIPT_J.pac.

python tools/rpg_mes.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_mes
python tools/rpg_mes.py build source.lzmes source.lzmes.jsonl build/source.lzmes
"""

import argparse
import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path

from card_text import unique_fields
from lz import LZ10, compress, decompress

RECORD = re.compile(rb'([0-9]{6}):"([^"\r\n\x00]*)"\r\n')


def encode_text(text: str) -> bytes:
    if not isinstance(text, str) or any(c in text for c in '"\0\r\n'):
        raise ValueError("expected text without quotes, NUL or line breaks")
    raw = text.encode("cp932")
    if raw.decode("cp932") != text:
        raise ValueError("text does not round-trip in CP932")
    return raw


def messages(blob: bytes) -> list[str]:
    if not blob.startswith(bytes([LZ10])):
        raise ValueError("expected LZ10 script messages")
    data = decompress(blob)
    result = []
    pos = 0
    while pos < len(data):
        match = RECORD.match(data, pos)
        i = len(result) + 1
        if not match or int(match[1]) != i:
            raise ValueError(f"expected quoted message {i:06d} with CRLF at byte {pos}")
        text = match[2].decode("cp932")
        if encode_text(text) != match[2]:
            raise ValueError(f"noncanonical CP932 at message {i}")
        result.append(text)
        pos = match.end()
    return result


def export_lines(blob: bytes) -> list[str]:
    return [
        json.dumps({"id": i, "text": text}, ensure_ascii=False)
        for i, text in enumerate(messages(blob), 1)
    ]


def build_messages(template: bytes, lines: Iterable[str]) -> bytes:
    count = len(messages(template))
    records = {}
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(row, dict) or row.keys() != {"id", "text"}:
                raise ValueError("expected id and text")
            i = row["id"]
            if type(i) is not int or not 1 <= i <= count or i in records:
                raise ValueError(f"invalid or duplicate message ID {i!r}")
            records[i] = encode_text(row["text"])
        except ValueError as error:
            raise ValueError(f"line {number}: {error}") from error
    if len(records) != count:
        raise ValueError(f"expected {count} messages, found {len(records)}")

    # Overlay 31 sizes a pointer table from the final ID and fills it backwards.
    data = b"".join(b'%06d:"%s"\r\n' % (i, records[i]) for i in range(1, count + 1))
    return compress(data, LZ10)


def rebuild(template: bytes, source: Path) -> bytes:
    with source.open(encoding="utf-8-sig") as stream:
        try:
            return build_messages(template, stream)
        except ValueError as error:
            raise ValueError(f"{source}: {error}") from error


def export(source: Path, output: Path) -> None:
    tables = {}
    paths = sorted(source.rglob("*.lzmes")) if source.is_dir() else [source]
    for path in paths:
        if not path.is_file() or path.suffix != ".lzmes":
            continue
        dest = (
            output / (str(path.relative_to(source)) + ".jsonl")
            if source.is_dir()
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_lines(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no .lzmes files in {source}")
    for dest, lines in tables.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8", newline="\n") as stream:
            for line in lines:
                stream.write(line + "\n")


def build(template: Path, source: Path, output: Path) -> None:
    if output.exists() and (output.samefile(template) or output.samefile(source)):
        raise ValueError(f"output would overwrite an input: {output}")
    data = rebuild(template.read_bytes(), source)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser(
        "export", help="export a file or directory as UTF-8 JSON Lines"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    writer = commands.add_parser("build", help="rebuild one compressed message list")
    writer.add_argument("template", type=Path)
    writer.add_argument("source", type=Path)
    writer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        build(args.template, args.source, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"rpg_mes: {error}")
