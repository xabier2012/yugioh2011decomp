#!/usr/bin/env python3
"""Edit BYYP game messages and duel dialogue in bin2.pac.

Usage:
    python tools/game_text.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/game_text
    python tools/game_text.py build game_s.jsonl extract/eur_pac/Data_arc_pac/bin2 build/messages
"""

import argparse
import re
import sys
from collections.abc import Iterable
from itertools import pairwise
from pathlib import Path

from card_text import LANGUAGES, TEXT_BUFFER
from message_text import export_lines, offsets, pack_blocks, read_blocks

TABLES = ("game", "dlg")
COMPOSED_BUFFER = 0x200
# Match percent sequences in the original tables, including literal percent
# signs. Do not treat arbitrary prose as a printf format string.
PERCENT = re.compile(rb"%(?:%|[0-9]*[A-Za-z])?")


def filenames(source: Path) -> tuple[str, str]:
    table, _, language = source.stem.partition("_")
    if source.suffix != ".jsonl" or table not in TABLES or language not in LANGUAGES:
        raise ValueError(
            f"expected game_<language>.jsonl or dlg_<language>.jsonl, got {source}"
        )
    return f"{table}_indx_{language}.bin", f"{table}_text_{language}.bin"


def build_files(
    table: str, language: str, index: bytes, data: bytes, lines: Iterable[str]
) -> tuple[bytes, bytes]:
    starts = offsets(index)
    if starts[-1] != len(data):
        raise ValueError("final offset does not match the text file size")
    # Text_Get composes dialogue in smaller buffers. Three Japanese GAME
    # entries already exceed CardTextBuffer and can be loaded as a whole.
    limit = COMPOSED_BUFFER if table == "dlg" else TEXT_BUFFER
    limits = [max(limit, b - a) for a, b in pairwise(starts)]
    blocks = read_blocks(language, lines, limits, table)
    for i, (a, b) in enumerate(pairwise(starts)):
        expected = PERCENT.findall(data[a:b])
        if PERCENT.findall(blocks[i]) != expected:
            raise ValueError(
                f"ID {i}: preserve percent sequences in order, expected {expected}"
            )
    return pack_blocks(blocks)


def export(
    bin2: Path, output: Path, language: str | None = None, table: str | None = None
) -> None:
    tables = {}
    for kind in (table,) if table else TABLES:
        for lang in (language,) if language else LANGUAGES:
            dest = output / f"{kind}_{lang}.jsonl"
            if dest.exists():
                raise ValueError(f"refusing to overwrite {dest}")
            idx, txt = filenames(dest)
            try:
                tables[dest] = export_lines(
                    lang, (bin2 / idx).read_bytes(), (bin2 / txt).read_bytes()
                )
            except ValueError as error:
                raise ValueError(f"{idx}: {error}") from error
    output.mkdir(parents=True, exist_ok=True)
    for dest, lines in tables.items():
        with dest.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write("\n".join(lines) + "\n")


def build(source: Path, bin2: Path, output: Path) -> None:
    idx, txt = filenames(source)
    table, lang = source.stem.split("_")
    inputs = (source, bin2 / idx, bin2 / txt)
    paths = (output / idx, output / txt)
    for dest in paths:
        if dest.exists() and any(dest.samefile(path) for path in inputs):
            raise ValueError(f"output would overwrite an input: {dest}")
    try:
        with source.open(encoding="utf-8-sig") as stream:
            files = build_files(
                table,
                lang,
                (bin2 / idx).read_bytes(),
                (bin2 / txt).read_bytes(),
                stream,
            )
    except ValueError as error:
        raise ValueError(f"{source}: {error}") from error
    output.mkdir(parents=True, exist_ok=True)
    for dest, data in zip(paths, files):
        dest.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser(
        "export", help="create one UTF-8 JSON Lines file per pair"
    )
    dump.add_argument("bin2", type=Path)
    dump.add_argument("output", type=Path)
    dump.add_argument("--language", choices=LANGUAGES)
    dump.add_argument("--table", choices=TABLES)
    writer = commands.add_parser("build", help="rebuild one index and text pair")
    writer.add_argument("source", type=Path)
    writer.add_argument("bin2", type=Path)
    writer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.bin2, args.output, args.language, args.table)
    else:
        build(args.source, args.bin2, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"game_text: {error}")
