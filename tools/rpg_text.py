#!/usr/bin/env python3
"""Edit paired BYYP RPG message indexes and strings as UTF-8 JSON Lines.

Usage:
    python tools/rpg_text.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_text
    python tools/rpg_text.py build bad01_s.jsonl bad01_idx_s.bin build/messages
"""

import argparse
import re
import sys
from collections.abc import Iterable
from itertools import pairwise
from pathlib import Path

from message_text import LANGUAGES, export_lines, offsets, pack_blocks, read_blocks

INDEX = "RPG_SCRIPT_MES_IDX"
TEXT = "RPG_SCRIPT_MES_TXT"
BUFFER_SIZE = 0x100
# System IDs passed as names to 0x882 and 0x883 in the BYYP scripts.
# Both handlers use the 31-byte area cleared at 0x02176018 before strcpy.
NAME_SIZE = 31
SYSTEM_NAMES = {
    0, *range(7, 12), *range(15, 35), 40, 41, 43, 46, 47, 56, 57, 58, 62, 67, 68, 69,
    103, 104, 105, 107, 108, 110, 111, 120, 123, 124, 125, 128, 129, 132, 134, 138,
    143, 144, 148, *range(151, 162), *range(163, 172), *range(187, 196),
    *range(201, 228), *range(231, 243), *range(245, 250), 300,
    4011, 4019, *range(5007, 5011), *range(5015, 5022), *range(5023, 5035),
    5040, 5041, 5047, 5056, 5057, 5058, 5062, 5067, 5068, 5069, 5103, 5104, 5105,
    5108, 5110, 5111, 5120, 5128, 5129, 5132, 5134, 5138, 5143, 5144, 5148,
    *range(5151, 5161), 5162, 5201, 5202, 5203, 5205, 5206, 5207,
    5211, *range(5213, 5228), *range(5231, 5243), 5245, 5246, 5248, 5249,
}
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


def build_files(
    language: str, template: bytes, lines: Iterable[str], *, system: bool = False
) -> tuple[bytes, bytes]:
    # The ordinary reader clears 256 bytes. Some system strings already
    # exceed that size, so preserve those slots without permitting growth.
    sizes = [b - a for a, b in pairwise(offsets(template))]
    limits = [max(BUFFER_SIZE, size) for size in sizes]
    if system:
        for i in SYSTEM_LABELS:
            if i < len(limits):
                limits[i] = 64
    blocks = read_blocks(language, lines, limits, "RPG")
    if system:
        for i in sorted(SYSTEM_NAMES):
            if i >= len(blocks):
                break
            # Two debug_map_o calls already copy long strings in six languages.
            # Preserve their original storage budget but allow no larger block.
            limit = max(NAME_SIZE, sizes[i]) if i in (4011, 4019) else NAME_SIZE
            if len(blocks[i].rstrip(b"\0")) + 1 > limit:
                raise ValueError(f"{language}, system name {i} exceeds {limit - 1} encoded bytes")
    return pack_blocks(blocks)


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
