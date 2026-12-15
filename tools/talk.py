#!/usr/bin/env python3
"""Edit BYYP Talk messages and regenerate the category and duplicate tables.

Usage:
    python tools/talk.py export extract/eur_pac/Data_arc_pac/bin extract/eur_pac/talk
    python tools/talk.py build s talk_s.jsonl talkost_s.bin talkmsg_s.bin build/talk
"""

import argparse
import json
import struct
import sys
from collections.abc import Iterable
from pathlib import Path

from card_text import TEXT_BUFFER
from message_text import CODECS, LANGUAGES, WORD, pack_blocks, read_blocks

ENTRIES = 28
GROUPS = 177
FIRST = 2 * ENTRIES
COUNT = FIRST + GROUPS * ENTRIES
KOREAN_SHIFT = 2080


def filenames(language: str) -> tuple[str, ...]:
    return tuple(f"talk{kind}_{language}.bin" for kind in ("ost", "msg", "cat", "same"))


def group_tables(language: str, blocks: list[bytes]) -> tuple[bytes, bytes]:
    active = [g for g in range(99) if g not in (7, 22)]
    if language == "e":
        active.append(115)
    cat = bytearray(struct.pack("<3H", 6, ENTRIES, GROUPS))
    same = bytearray()
    for entry in range(ENTRIES):
        messages = blocks[FIRST + entry :: ENTRIES]
        # The highest participating group represents all copies, even empty ones.
        last = {messages[g]: g for g in active}
        row = bytearray(b"\xff" * GROUPS)
        for g in active:
            row[g] = last[messages[g]]
        same.extend(row)
        cat.extend(sorted(last.values()))
        cat.extend(b"\xff" * (GROUPS - len(last)))
    cat.extend(b"\xff" * GROUPS)
    return bytes(cat), bytes(same)


def original_blocks(language: str, index: bytes, data: bytes) -> list[bytes]:
    strings = data.split(b"\0")
    if len(strings) != COUNT + 1 or strings[-1]:
        raise ValueError(f"expected {COUNT} NUL-terminated Talk messages")
    blocks = [raw + b"\0" for raw in strings[:-1]]
    # The Korean BYYP table runs one byte ahead from ID 2080 through EOF.
    # Split the text at actual terminators so no multibyte characters are lost.
    shifted = language == "k" and index.endswith(WORD.pack(len(data) + 1))
    offsets = bytearray(WORD.size)
    pos = 0
    for i, block in enumerate(blocks, 1):
        pos += len(block)
        offsets.extend(WORD.pack(pos + int(shifted and i >= KOREAN_SHIFT)))
    if offsets != index:
        raise ValueError(f"{language}: invalid Talk offsets")
    return blocks


def build_files(
    language: str, lines: Iterable[str], index: bytes, data: bytes
) -> tuple[bytes, ...]:
    original_blocks(language, index, data)
    blocks = read_blocks(language, lines, [TEXT_BUFFER] * COUNT, "Talk", alignment=1)
    offsets, messages = pack_blocks(blocks)
    if language == "k" and messages == data:
        offsets = index
    return offsets, messages, *group_tables(language, blocks)


def export_lines(
    language: str, index: bytes, data: bytes, cat: bytes, same: bytes
) -> list[str]:
    blocks = original_blocks(language, index, data)
    if group_tables(language, blocks) != (cat, same):
        raise ValueError(f"{language}: inconsistent Talk category or duplicate table")
    lines = []
    for i, block in enumerate(blocks):
        try:
            text = block[:-1].decode(CODECS[language])
            if len(block) > TEXT_BUFFER or text.encode(CODECS[language]) != block[:-1]:
                raise ValueError("invalid length or encoding")
        except ValueError as error:
            raise ValueError(f"{language}, ID {i}: {error}") from error
        lines.append(json.dumps({"id": i, "text": text}, ensure_ascii=False))
    return lines


def export(source: Path, output: Path, language: str | None = None) -> None:
    tables = {}
    for lang in (language,) if language else LANGUAGES:
        path = output / f"talk_{lang}.jsonl"
        if path.exists():
            raise ValueError(f"refusing to overwrite {path}")
        files = [(source / name).read_bytes() for name in filenames(lang)]
        tables[path] = export_lines(lang, *files)
    output.mkdir(parents=True, exist_ok=True)
    for path, lines in tables.items():
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write("\n".join(lines) + "\n")


def build(language: str, source: Path, index: Path, data: Path, output: Path) -> None:
    paths = [output / name for name in filenames(language)]
    for path in paths:
        if path.exists() and any(path.samefile(p) for p in (source, index, data)):
            raise ValueError(f"output would overwrite an input: {path}")
    with source.open(encoding="utf-8-sig") as stream:
        files = build_files(language, stream, index.read_bytes(), data.read_bytes())
    output.mkdir(parents=True, exist_ok=True)
    for path, blob in zip(paths, files):
        path.write_bytes(blob)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="create UTF-8 JSON Lines files")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    dump.add_argument("--language", choices=LANGUAGES)
    writer = commands.add_parser("build", help="rebuild one set of four Talk files")
    writer.add_argument("language", choices=LANGUAGES)
    writer.add_argument("source", type=Path)
    writer.add_argument("index", type=Path, help="original talkost file")
    writer.add_argument("data", type=Path, help="original talkmsg file")
    writer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output, args.language)
    else:
        build(args.language, args.source, args.index, args.data, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"talk: {error}")
