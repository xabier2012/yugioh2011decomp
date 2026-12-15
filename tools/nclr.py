#!/usr/bin/env python3
"""Edit BYYP NCLR colors in CSV while retaining the palette layout.

    python tools/nclr.py export extract/eur_pac/Data_arc_pac extract/eur_pac/palettes
    python tools/nclr.py export source.lznclr source.lznclr.csv
    python tools/nclr.py build source.lznclr source.lznclr.csv build/edited.lznclr

See docs/formats/nclr.md for verification and the optional PMCP index table.
"""

import argparse
import csv
import struct
import sys
from io import StringIO
from pathlib import Path
from typing import TextIO

from lz import compress, decompress

HEADER = struct.Struct("<4sHHIHH")
PALETTE = struct.Struct("<4sIIIII")
MAPPING = struct.Struct("<4sIHHI")
WORD = struct.Struct("<H")
BANK_SIZE = {3: 16, 4: 256}
COLUMNS = ["bank", "index", "red", "green", "blue"]


def color_offsets(data: bytes) -> dict[tuple[int, int], int]:
    """Map each (bank, color index) to its byte offset in a decompressed NCLR."""
    if len(data) < HEADER.size + PALETTE.size:
        raise ValueError("truncated NCLR")
    magic, bom, version, size, start, blocks = HEADER.unpack_from(data)
    if (magic, bom, version) != (b"RLCN", 0xFEFF, 0x100):
        raise ValueError("unsupported NCLR header")
    if size != len(data) or start != HEADER.size or blocks not in (1, 2):
        raise ValueError("invalid NCLR size or block layout")

    tag, length, fmt, _, byte_count, offset = PALETTE.unpack_from(data, start)
    end = start + length
    if tag != b"TTLP" or fmt not in BANK_SIZE:
        raise ValueError("unsupported TTLP palette format")
    colors = start + 8 + offset
    width = BANK_SIZE[fmt]
    stride = width * WORD.size
    if colors != start + PALETTE.size or colors + byte_count != end or end > size:
        raise ValueError("invalid TTLP data range")
    if not byte_count or byte_count % stride:
        raise ValueError("expected complete palette banks")
    count = byte_count // stride
    banks = list(range(count))
    if blocks == 2:
        if size - end < MAPPING.size:
            raise ValueError("truncated PMCP")
        tag, length, entries, _, offset = MAPPING.unpack_from(data, end)
        table = end + 8 + offset
        if tag != b"PMCP" or end + length != size or entries != count:
            raise ValueError("invalid PMCP size or bank count")
        if table != end + MAPPING.size or table + entries * WORD.size != size:
            raise ValueError("invalid PMCP index range")
        banks = [bank for (bank,) in WORD.iter_unpack(data[table:])]
        if len(set(banks)) != count:
            raise ValueError("duplicate PMCP bank")
    elif end != size:
        raise ValueError("unexpected bytes after TTLP")

    return {
        (bank, index): colors + slot * stride + index * WORD.size
        for slot, bank in enumerate(banks)
        for index in range(width)
    }


def export_csv(data: bytes) -> str:
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for (bank, index), offset in color_offsets(data).items():
        color = WORD.unpack_from(data, offset)[0]
        writer.writerow(
            [bank, index, color & 31, (color >> 5) & 31, (color >> 10) & 31]
        )
    return out.getvalue()


def build_palette(template: bytes, stream: TextIO) -> bytes:
    """Replace only the low 15 bits of each color in a decompressed template."""
    offsets = color_offsets(template)
    output = bytearray(template)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    for row in rows:
        try:
            if len(row) != len(COLUMNS):
                raise ValueError("expected five columns")
            bank, index, red, green, blue = map(int, row)
            offset = offsets.pop((bank, index), None)
            if offset is None:
                raise ValueError(f"unknown or duplicate bank {bank}, index {index}")
            if not all(0 <= channel <= 31 for channel in (red, green, blue)):
                raise ValueError("color channels must be in 0..31")
            high = WORD.unpack_from(template, offset)[0] & 0x8000
            WORD.pack_into(output, offset, high | red | (green << 5) | (blue << 10))
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if offsets:
        bank, index = next(iter(offsets))
        raise ValueError(f"missing bank {bank}, index {index}")
    return bytes(output)


def rebuild(template: bytes, source: Path) -> bytes:
    try:
        with source.open(encoding="utf-8-sig", newline="") as stream:
            raw = build_palette(decompress(template), stream)
        return compress(raw, template[0])
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{source}: {error}") from error


def export(source: Path, output: Path) -> None:
    if source.is_dir():
        files = {
            output / path.relative_to(source).with_suffix(".lznclr.csv"): path
            for path in source.rglob("*.lznclr")
            if path.is_file()
        }
        if not files:
            raise ValueError(f"no .lznclr files under {source}")
    else:
        files = {output: source}
    # Validate all inputs before creating any editable files.
    tables = {}
    for dest, path in files.items():
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_csv(decompress(path.read_bytes()))
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    for dest, text in tables.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser(
        "export", help="convert one palette or a directory tree to CSV"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="recompress one edited palette")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        data = rebuild(args.template.read_bytes(), args.source)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as out:
            out.write(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"nclr: {error}")
