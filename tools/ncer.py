#!/usr/bin/env python3
"""Edit sprite objects in BYYP NCER cells.

    python tools/ncer.py export extract/eur_pac/Data_arc_pac extract/eur_pac/cells
    python tools/ncer.py export source.lzncer source.lzncer.csv
    python tools/ncer.py build source.lzncer source.lzncer.csv build/edited.lzncer

Keep the companion NCGR or NCBR beside the template. See docs/formats/ncer.md.
"""

import argparse
import csv
import struct
import sys
from io import StringIO
from pathlib import Path
from typing import TextIO

import ncgr
from lz import compress, decompress

HEADER = struct.Struct("<4sHHIHH")
BLOCK = struct.Struct("<4sI")
BANK = struct.Struct("<HHIIIII")
CELL = struct.Struct("<HHI")
OBJECT = struct.Struct("<HHH")
COLUMNS = [
    "cell",
    "object",
    "x",
    "y",
    "width",
    "height",
    "base",
    "hflip",
    "vflip",
    "priority",
    "bank",
]
DIMENSIONS = (
    ((8, 8), (16, 16), (32, 32), (64, 64)),
    ((16, 8), (32, 8), (32, 16), (64, 32)),
    ((8, 16), (8, 32), (16, 32), (32, 64)),
)
SIZES = {
    wh: (shape, size)
    for shape, row in enumerate(DIMENSIONS)
    for size, wh in enumerate(row)
}
MAPPINGS = {1: 0x100010, 2: 0x200010, 4: 0}
AFFINE = 0x100
COLOR_256 = 0x2000


def layout(data: bytes) -> tuple[int, dict[tuple[int, int], int]]:
    """Locate each six-byte object by cell and local object number."""
    if len(data) < HEADER.size:
        raise ValueError("truncated NCER header")
    magic, bom, version, size, pos, blocks = HEADER.unpack_from(data)
    if (magic, bom, version) != (b"RECN", 0xFEFF, 0x100):
        raise ValueError("unsupported NCER header")
    if size != len(data) or pos != HEADER.size or blocks != 3:
        raise ValueError("invalid NCER size or block layout")
    start = pos + BLOCK.size
    for expected in (b"KBEC", b"LBAL", b"TXEU"):
        if pos + BLOCK.size > size:
            raise ValueError("truncated NCER block")
        tag, length = BLOCK.unpack_from(data, pos)
        if tag != expected or length < BLOCK.size or pos + length > size:
            raise ValueError(f"invalid {expected!r} block")
        pos += length
        if tag == b"KBEC":
            end = pos
    if pos != size or start + BANK.size > end:
        raise ValueError("invalid NCER block sizes")
    count, flags, offset, mapping, transfer, reserved, extra = BANK.unpack_from(
        data, start
    )
    if (
        flags
        or transfer
        or reserved
        or extra
        or offset != BANK.size
        or mapping not in MAPPINGS
    ):
        raise ValueError("unsupported KBEC layout")
    table = start + offset
    base = table + count * CELL.size
    if not count or base > end:
        raise ValueError("invalid KBEC cell count")
    objects = {}
    pos = base
    for cell, (amount, _, relative) in enumerate(CELL.iter_unpack(data[table:base])):
        if base + relative != pos or pos + amount * OBJECT.size > end:
            raise ValueError(f"invalid object range for cell {cell}")
        for index in range(amount):
            objects[cell, index] = pos
            pos += OBJECT.size
    if data[pos:end] != bytes(-pos % 4):
        raise ValueError("invalid KBEC padding")
    return mapping, objects


def cell_count(data: bytes) -> int:
    """Include empty cells when checking animation references."""
    layout(data)
    return BANK.unpack_from(data, HEADER.size + BLOCK.size)[0]


def graphics(data: bytes, mapping: int, bitmap: bool) -> ncgr.Sheet:
    sheet = ncgr.layout(data, bitmap=bitmap)
    mode = ncgr.CHARACTER.unpack_from(data, ncgr.HEADER.size)[5]
    if MAPPINGS[mapping] != mode or (
        mapping == 4 and (sheet.depth != 4 or sheet.columns != 32)
    ):
        raise ValueError("NCER mapping disagrees with graphics")
    return sheet


def check_range(
    sheet: ncgr.Sheet, mapping: int, attr: int, base: int, width: int, height: int
) -> None:
    if sheet.depth != (8 if attr & COLOR_256 else 4):
        raise ValueError("object depth disagrees with graphics")
    if mapping == 4:
        row, column = divmod(base, sheet.columns)
        fits = column + width // 8 <= sheet.columns and row + height // 8 <= sheet.rows
    else:
        fits = (
            base * (32 << mapping) + width * height * sheet.depth // 8
            <= sheet.byte_count
        )
    if not fits:
        raise ValueError("object extends beyond graphics")


def export_csv(data: bytes, image: bytes, bitmap: bool = False) -> str:
    mapping, objects = layout(data)
    sheet = graphics(image, mapping, bitmap)
    text = StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(COLUMNS)
    for (cell, index), pos in objects.items():
        a, b, c = OBJECT.unpack_from(data, pos)
        if a >> 14 == 3:
            raise ValueError(f"invalid object shape in cell {cell}")
        width, height = DIMENSIONS[a >> 14][b >> 14]
        base = c & 1023
        check_range(sheet, mapping, a, base, width, height)
        x, y = ((b + 256) & 511) - 256, ((a + 128) & 255) - 128
        flips = 0 if a & AFFINE else (b >> 12) & 3
        writer.writerow(
            [
                cell,
                index,
                x,
                y,
                width,
                height,
                base,
                flips & 1,
                flips >> 1,
                (c >> 10) & 3,
                c >> 12,
            ]
        )
    return text.getvalue()


def build_cells(
    template: bytes, stream: TextIO, image: bytes, bitmap: bool = False
) -> bytes:
    mapping, objects = layout(template)
    sheet = graphics(image, mapping, bitmap)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    output = bytearray(template)
    for row in rows:
        try:
            cell, index, x, y, width, height, base, h, v, priority, bank = map(int, row)
            pos = objects.pop((cell, index), None)
            if pos is None:
                raise ValueError("unknown or duplicate object")
            a, b, _ = OBJECT.unpack_from(template, pos)
            if not (-256 <= x < 256 and -128 <= y < 128):
                raise ValueError("invalid object coordinates")
            if (width, height) not in SIZES:
                raise ValueError("invalid object dimensions")
            if not (0 <= base < 1024 and 0 <= priority < 4 and 0 <= bank < 16):
                raise ValueError("invalid base, priority or bank")
            if bank and a & COLOR_256:
                raise ValueError("expected bank zero for 8-bit graphics")
            if h not in (0, 1) or v not in (0, 1) or (a & AFFINE and (h or v)):
                raise ValueError("invalid flips for object mode")
            check_range(sheet, mapping, a, base, width, height)
            shape, size = SIZES[width, height]
            # In affine mode bits 9..13 select a matrix, including both flip bits.
            transform = b & 0x3E00 if a & AFFINE else (b & 0xE00) | h << 12 | v << 13
            a = (a & 0x3F00) | (y & 255) | shape << 14
            b = transform | (x & 511) | size << 14
            c = base | priority << 10 | bank << 12
            OBJECT.pack_into(output, pos, a, b, c)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if objects:
        raise ValueError(f"missing {len(objects)} objects")
    return bytes(output)


def companion(path: Path) -> tuple[bytes, bool]:
    image = path.with_suffix(".lzncgr")
    if not image.exists():
        image = path.with_suffix(".lzncbr")
    return image.read_bytes(), image.suffix == ".lzncbr"


def rebuild(template: bytes, source: Path, image: bytes, bitmap: bool = False) -> bytes:
    try:
        with source.open(encoding="utf-8-sig", newline="") as stream:
            raw = build_cells(decompress(template), stream, decompress(image), bitmap)
        return compress(raw, template[0])
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{source}: {error}") from error


def export(source: Path, output: Path) -> None:
    tree = source.is_dir()
    tables = {}
    for path in source.rglob("*.lzncer") if tree else [source]:
        if tree and not path.is_file():
            continue
        dest = (
            output / path.relative_to(source).with_suffix(".lzncer.csv")
            if tree
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            image, bitmap = companion(path)
            tables[dest] = export_csv(
                decompress(path.read_bytes()), decompress(image), bitmap
            )
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no NCER cells in {source}")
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
        "export", help="export one cell bank or a directory tree"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="recompress an edited NCER cell bank")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        data = rebuild(
            args.template.read_bytes(), args.source, *companion(args.template)
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"ncer: {error}")
