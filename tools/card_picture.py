#!/usr/bin/env python3
"""Edit card.pac's 24x32 and 64x64 pictures by internal ID.

    python tools/card_picture.py export extract/eur_pac/Data_arc_pac/card extract/eur_pac/pictures
    python tools/card_picture.py build extract/eur_pac/Data_arc_pac/card build/card --pictures extract/eur_pac/pictures
    python tools/card_picture.py export --large extract/eur_pac/Data_arc_pac/card extract/eur_pac/pictures64
    python tools/card_picture.py build --large extract/eur_pac/Data_arc_pac/card build/card --pictures extract/eur_pac/pictures64

See docs/formats/cards.md for the shared preview palette and cropped margins.
"""

import argparse
import csv
import itertools
import json
import struct
import sys
from pathlib import Path

import bgtiles
import card_picture64
import lz
import nclr
import ntbg
from card_prop import RECORD_COUNT
from PIL import Image

DATA = "card_5bg24x32.bin"
INDEX = "card_5bg24x32_idx.bin"
PALETTE = "palette.csv"
OFFSET = struct.Struct("<I")
HEADER = 16
PALETTE_SIZE = 524
FULL_SIZE = 1600
PIXELS = 32 * 32
CROP = (4, 0, 28, 32)


def filename(internal_id: int) -> str:
    return f"{internal_id:04d}.png"


def sources(folder: Path, *, large: bool = False) -> list[Path]:
    paths = sorted(
        p
        for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in (".png", ".csv")
    )
    if not paths:
        raise ValueError(f"no picture PNGs or palette CSVs in {folder}")
    inputs(paths, large=large)
    return paths


def input_names(large: bool) -> set[str]:
    palettes = {f"{i:04d}.csv" for i in range(RECORD_COUNT)} if large else {PALETTE}
    return {filename(i) for i in range(RECORD_COUNT)} | palettes


def inputs(paths: list[Path], *, large: bool = False) -> dict[str, Path]:
    valid = input_names(large)
    result = {}
    for path in paths:
        if path.name not in valid:
            raise ValueError(f"unknown picture input: {path}")
        if path.name in result:
            raise ValueError(f"duplicate picture input: {path}")
        result[path.name] = path
    return result


def offsets(index: bytes, length: int) -> list[int]:
    if len(index) != (RECORD_COUNT + 1) * OFFSET.size:
        raise ValueError("invalid picture index size")
    values = [value for (value,) in OFFSET.iter_unpack(index)]
    if (
        values[0] != 0
        or values[-1] != length
        or any(a >= b for a, b in itertools.pairwise(values))
    ):
        raise ValueError("invalid picture offsets or end position")
    return values


def records(data: bytes, index: bytes):
    """Supply the omitted PALT block in memory for the regular NTBG reader."""
    positions = offsets(index, len(data))
    for i, (start, end) in enumerate(itertools.pairwise(positions)):
        packed = data[start:end]
        size = FULL_SIZE if i == 0 else FULL_SIZE - PALETTE_SIZE
        if packed[:4] != bytes([lz.LZ10]) + size.to_bytes(3, "little"):
            raise ValueError(f"picture {i}: invalid LZ10 header")
        try:
            raw = lz.decompress(packed)
        except ValueError as error:
            raise ValueError(f"picture {i}: {error}") from error
        if i == 0:
            parts = ntbg.blocks(raw)
            if b"OBJD" not in parts or parts[b"OBJD"][0] != HEADER + PALETTE_SIZE + 8:
                raise ValueError("expected PALT followed by OBJD in picture 0")
            grid = bgtiles.layout(raw)
            if (
                grid is None
                or grid.colors != 256
                or grid.sheet != bgtiles.ObjectSheet(4, 4, 16, 8, 4, 4)
            ):
                raise ValueError("invalid picture 0 palette or object layout")
            palette = raw[HEADER : HEADER + PALETTE_SIZE]
            prefix = raw[:-PIXELS]
        else:
            raw = raw[:HEADER] + palette + raw[HEADER:]
            if raw[:-PIXELS] != prefix:
                raise ValueError(f"picture {i}: inconsistent NTBG or OBJD header")
        yield i, packed, raw


def to_image(raw: bytes) -> Image.Image:
    image = bgtiles.to_image(raw)
    if (
        image is None
        or image.crop((0, 0, 4, 32)).getbbox()
        or image.crop((28, 0, 32, 32)).getbbox()
    ):
        raise ValueError("picture margins must contain only index zero")
    return image.crop(CROP)


def replace_picture(raw: bytes, path: Path) -> bytes:
    try:
        with Image.open(path, formats=["PNG"]) as image:
            if image.mode != "P" or image.size != (24, 32):
                raise ValueError("expected a 24x32 indexed PNG")
            padded = bgtiles.to_image(raw)
            if padded is None:
                raise ValueError("invalid picture template")
            padded.paste(image, CROP)
            return bgtiles.build_tiles(raw, padded)
    except (ValueError, OSError) as error:
        raise ValueError(f"{path}: {error}") from error


def rebuild(data: bytes, index: bytes, paths: list[Path]) -> tuple[bytes, bytes]:
    edits = inputs(paths)
    output = bytearray()
    table = bytearray(OFFSET.pack(0))
    for i, packed, raw in records(data, index):
        change_palette = i == 0 and PALETTE in edits
        if change_palette:
            path = edits[PALETTE]
            try:
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    raw = nclr.build_palette(raw, stream)
            except (ValueError, csv.Error) as error:
                raise ValueError(f"{path}: {error}") from error
        source = edits.get(filename(i))
        if source is not None:
            raw = replace_picture(raw, source)
        if change_palette or source is not None:
            if i:
                raw = raw[:HEADER] + raw[HEADER + PALETTE_SIZE :]
            packed = lz.compress(raw, lz.LZ10)
        output.extend(packed)
        table.extend(OFFSET.pack(len(output)))
    return bytes(output), bytes(table)


def export(source: Path, output: Path, *, large: bool = False) -> None:
    for name in input_names(large):
        if (output / name).exists():
            raise ValueError(f"refusing to overwrite {output / name}")
    if large:
        pictures = list(
            card_picture64.records(
                (source / card_picture64.DATA).read_bytes(), RECORD_COUNT
            )
        )
    else:
        pictures = [
            (i, raw)
            for i, _, raw in records(
                (source / DATA).read_bytes(), (source / INDEX).read_bytes()
            )
        ]
    output.mkdir(parents=True, exist_ok=True)
    for i, raw in pictures:
        if large or i == 0:
            palette = f"{i:04d}.csv" if large else PALETTE
            with (output / palette).open("x", encoding="utf-8", newline="") as stream:
                stream.write(nclr.export_csv(raw))
        image = bgtiles.to_image(raw) if large else to_image(raw)
        with (output / filename(i)).open("xb") as stream:
            image.save(stream, format="PNG", bits=8)


def build(
    source: Path, output: Path, paths: list[Path], *, large: bool = False
) -> None:
    names = (card_picture64.DATA,) if large else (DATA, INDEX)
    for name in names:
        dest = output / name
        if dest.exists() and any(
            dest.samefile(path) for path in [*(source / item for item in names), *paths]
        ):
            raise ValueError(f"output would overwrite an input: {dest}")
    if large:
        files = (
            card_picture64.rebuild(
                (source / card_picture64.DATA).read_bytes(),
                inputs(paths, large=True),
                RECORD_COUNT,
            ),
        )
    else:
        files = rebuild(
            (source / DATA).read_bytes(), (source / INDEX).read_bytes(), paths
        )
    output.mkdir(parents=True, exist_ok=True)
    for name, data in zip(names, files, strict=True):
        (output / name).write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export indexed PNGs and palette CSVs")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    pack = commands.add_parser(
        "build", help="rebuild the picture data using the extracted originals"
    )
    pack.add_argument("source", type=Path)
    pack.add_argument("output", type=Path)
    group = pack.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--pictures", type=Path, help="directory of numbered PNGs or palette CSVs"
    )
    group.add_argument("--list", type=Path, help=argparse.SUPPRESS)
    for command in (dump, pack):
        command.add_argument(
            "--large", action="store_true", help="select the 64x64 pictures"
        )
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output, large=args.large)
    else:
        paths = (
            sources(args.pictures, large=args.large)
            if args.pictures
            else [Path(p) for p in json.loads(args.list.read_text(encoding="utf-8"))]
        )
        build(args.source, args.output, paths, large=args.large)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"card_picture: {error}")
