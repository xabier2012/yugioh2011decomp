#!/usr/bin/env python3
"""Edit paired BYYP RPG message indexes and strings as UTF-8 JSON Lines.

Usage:
    python tools/rpg_text.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_text
    python tools/rpg_text.py build bad01_s.jsonl bad01_idx_s.bin build/messages
"""

import argparse
import re
import struct
import sys
from collections.abc import Iterable
from itertools import pairwise
from pathlib import Path

from message_text import LANGUAGES, export_line, read_blocks

INDEX = "RPG_SCRIPT_MES_IDX"
TEXT = "RPG_SCRIPT_MES_TXT"
WORD = struct.Struct("<I")
BUFFER_SIZE = 0x100
# System IDs read into 64-byte slots at 0x0214ECB0 in overlay 37.
SYSTEM_LABELS = (
    573,
    575,
    577,
    579,
    581,
    583,
    585,
    587,
    590,
    592,
    595,
    596,
    597,
    599,
    601,
    603,
    605,
    607,
)


def filenames(source: Path) -> tuple[str, str, str]:
    match = re.fullmatch(r"([a-z0-9]+)_([a-z])\.jsonl", source.name)
    if not match or match[2] not in LANGUAGES:
        raise ValueError(f"expected <group>_<language>.jsonl, got {source}")
    group, lang = match.groups()
    return f"{group}_idx_{lang}.bin", f"{group}_txt_{lang}.bin", lang


def offsets(index: bytes) -> list[int]:
    if len(index) < 8 or len(index) % WORD.size:
        raise ValueError("invalid RPG index size")
    values = [value for (value,) in WORD.iter_unpack(index)]
    if values[0] or any(a >= b or b % 4 for a, b in pairwise(values)):
        raise ValueError("expected increasing word-aligned offsets starting at zero")
    return values


def export_lines(language: str, index: bytes, data: bytes) -> list[str]:
    starts = offsets(index)
    if starts[-1] != len(data):
        raise ValueError("final offset does not match the text file size")
    return [
        export_line(language, i, data[a:b], b - a)
        for i, (a, b) in enumerate(pairwise(starts))
    ]


def build_files(
    language: str, template: bytes, lines: Iterable[str], *, system: bool = False
) -> tuple[bytes, bytes]:
    # The ordinary reader clears 256 bytes. Some system strings already
    # exceed that size, so preserve those slots without permitting growth.
    limits = [max(BUFFER_SIZE, b - a) for a, b in pairwise(offsets(template))]
    if system:
        for i in SYSTEM_LABELS:
            if i < len(limits):
                limits[i] = 64
    blocks = read_blocks(language, lines, limits, "RPG")
    data = bytearray()
    index = bytearray(WORD.size)
    for block in blocks:
        data.extend(block)
        index.extend(WORD.pack(len(data)))
    return bytes(index), bytes(data)


def export(source: Path, output: Path, language: str | None = None) -> None:
    tables = {}
    pattern = f"*_idx_{language or '?'}.bin"
    for path in sorted((source / INDEX).glob(pattern)):
        dest = output / path.with_suffix(".jsonl").name.replace("_idx_", "_")
        idx, txt, lang = filenames(dest)
        if path.name != idx or dest in tables:
            raise ValueError(f"unexpected RPG index name {path}")
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_lines(
                lang, path.read_bytes(), (source / TEXT / txt).read_bytes()
            )
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no matching RPG indexes in {source / INDEX}")
    output.mkdir(parents=True, exist_ok=True)
    for dest, lines in tables.items():
        with dest.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write("\n".join(lines) + "\n")


def build(source: Path, template: Path, output: Path) -> None:
    idx, txt, lang = filenames(source)
    if template.name != idx:
        raise ValueError(f"expected template {idx} for {source}")
    paths = [output / idx, output / txt]
    for path in paths:
        if path.exists() and (path.samefile(source) or path.samefile(template)):
            raise ValueError(f"output would overwrite an input: {path}")
    try:
        with source.open(encoding="utf-8-sig") as stream:
            files = build_files(
                lang, template.read_bytes(), stream, system=idx.startswith("system_")
            )
    except ValueError as error:
        raise ValueError(f"{source}: {error}") from error
    output.mkdir(parents=True, exist_ok=True)
    for path, data in zip(paths, files):
        path.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="create one JSON Lines file per pair")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    dump.add_argument("--language", choices=LANGUAGES)
    writer = commands.add_parser("build", help="rebuild one index and text pair")
    writer.add_argument("source", type=Path)
    writer.add_argument("template", type=Path)
    writer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output, args.language)
    else:
        build(args.source, args.template, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"rpg_text: {error}")
