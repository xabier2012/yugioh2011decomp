#!/usr/bin/env python3
"""Edit NTBG background tile maps as CSV.

    python tools/bgmap.py export extract/eur_pac/Data_arc_pac extract/eur_pac/maps
    python tools/bgmap.py export source.lz5bg source.lz5bg.map.csv
    python tools/bgmap.py build source.lz5bg source.lz5bg.map.csv build/edited.lz5bg

See docs/formats/ntbg.md. Object graphics and backgrounds without a map are skipped
in directory mode.
"""

import argparse
import csv
import struct
import sys
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import TextIO

from lz import compress, decompress
from nclr import build_palette
from ntbg import blocks, color_offsets

HEADER = struct.Struct("<BBHIHHHHI")
ENTRY = struct.Struct("<H")
COLUMNS = ["x", "y", "tile", "hflip", "vflip", "bank"]


@dataclass(frozen=True)
class CellGrid:
    start: int
    width: int
    height: int
    tiles: int
    banks: frozenset[int]

    def offset(self, index: int) -> int:
        return self.start + index * ENTRY.size

    def accepts_bank(self, index: int, bank: int) -> bool:
        return bank in self.banks and 0 <= bank < 16


@dataclass(frozen=True)
class TileMap(CellGrid):
    tile_start: int
    tile_columns: int
    tile_rows: int
    depth: int


def layout(data: bytes) -> TileMap | None:
    parts = blocks(data)
    if b"BGDT" not in parts:
        return None
    pos, length = parts[b"BGDT"]
    if length < HEADER.size:
        raise ValueError("truncated BGDT header")
    mode, _, stride, size, width, height, columns, rows, tile_bytes = (
        HEADER.unpack_from(data, pos)
    )
    if HEADER.size + ((size + 3) & ~3) + tile_bytes != length:
        raise ValueError("invalid BGDT map or tile data size")
    if size == 0:
        return None
    if (
        mode not in (0, 1)
        or stride != ENTRY.size
        or size != width * height * ENTRY.size
    ):
        raise ValueError("unsupported BGDT map format or dimensions")
    tiles, partial = divmod(tile_bytes, 32 if mode == 0 else 64)
    if not tiles or partial:
        raise ValueError("invalid BGDT tile count")
    colors = len(color_offsets(data))
    banks = (colors + 15) // 16 if mode == 0 else 1
    start = pos + HEADER.size
    return TileMap(
        start,
        width,
        height,
        tiles,
        frozenset(range(banks)),
        start + ((size + 3) & ~3),
        columns,
        rows,
        4 if mode == 0 else 8,
    )


def export_csv(data: bytes) -> str | None:
    grid = layout(data)
    if grid is None:
        return None
    return export_cells(data, grid)


def export_cells(data: bytes, grid: CellGrid) -> str:
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for i in range(grid.width * grid.height):
        word = ENTRY.unpack_from(data, grid.offset(i))[0]
        tile, bank = word & 0x3FF, word >> 12
        if tile >= grid.tiles or not grid.accepts_bank(i, bank):
            raise ValueError(f"entry {i} references a missing tile or bank")
        writer.writerow(
            [
                i % grid.width,
                i // grid.width,
                tile,
                (word >> 10) & 1,
                (word >> 11) & 1,
                bank,
            ]
        )
    return out.getvalue()


def build_map(template: bytes, stream: TextIO) -> bytes:
    grid = layout(template)
    if grid is None:
        raise ValueError("member has no background map")
    return build_cells(template, stream, grid)


def build_cells(template: bytes, stream: TextIO, grid: CellGrid) -> bytes:
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    output = bytearray(template)
    seen = bytearray(grid.width * grid.height)
    for row in rows:
        try:
            if len(row) != len(COLUMNS):
                raise ValueError("expected six columns")
            x, y, tile, hflip, vflip, bank = map(int, row)
            if not (0 <= x < grid.width and 0 <= y < grid.height):
                raise ValueError(f"invalid coordinates ({x}, {y})")
            index = y * grid.width + x
            if seen[index]:
                raise ValueError(f"duplicate coordinates ({x}, {y})")
            seen[index] = 1
            if not 0 <= tile < min(grid.tiles, 1024):
                raise ValueError(f"invalid tile {tile}")
            if not grid.accepts_bank(index, bank):
                raise ValueError(f"invalid bank {bank}")
            if hflip not in (0, 1) or vflip not in (0, 1):
                raise ValueError("flip flags must be 0 or 1")
            word = tile | (hflip << 10) | (vflip << 11) | (bank << 12)
            ENTRY.pack_into(output, grid.offset(index), word)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if 0 in seen:
        y, x = divmod(seen.index(0), grid.width)
        raise ValueError(f"missing coordinates ({x}, {y})")
    return bytes(output)


def apply_tables(data: bytes, source: Path | None, palette: Path | None) -> bytes:
    """Apply optional tables to an uncompressed NTBG member."""
    for path, writer in ((palette, build_palette), (source, build_map)):
        if path is None:
            continue
        try:
            with path.open(encoding="utf-8-sig", newline="") as stream:
                data = writer(data, stream)
        except (ValueError, csv.Error) as error:
            raise ValueError(f"{path}: {error}") from error
    return data


def rebuild(template: bytes, source: Path, palette: Path | None = None) -> bytes:
    data = apply_tables(decompress(template), source, palette)
    return compress(data, template[0])


def export(source: Path, output: Path) -> None:
    tree = source.is_dir()
    tables = {}
    for path in source.rglob("*.lz5bg") if tree else [source]:
        if tree and not path.is_file():
            continue
        try:
            text = export_csv(decompress(path.read_bytes()))
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if text is None:
            continue
        dest = (
            output / path.relative_to(source).with_suffix(".lz5bg.map.csv")
            if tree
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        tables[dest] = text
    if not tables:
        raise ValueError(f"no background maps in {source}")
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
        "export", help="convert one map or a directory tree to CSV"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="recompress one edited background")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    build.add_argument("--palette", type=Path, help="also apply this PALT color CSV")
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        data = rebuild(args.template.read_bytes(), args.source, args.palette)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as out:
            out.write(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"bgmap: {error}")
