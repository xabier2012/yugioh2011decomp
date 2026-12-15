#!/usr/bin/env python3
"""Edit NTBG background tiles as indexed PNG sheets.

    python tools/bgtiles.py export extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
    python tools/bgtiles.py export source.lz5bg source.lz5bg.png
    python tools/bgtiles.py build source.lz5bg source.lz5bg.png build/edited.lz5bg

See docs/formats/ntbg.md for DFPL bank selection and separate map and color edits.
"""

import argparse
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

import bgmap
import ncgr
import ntbg
from lz import compress, decompress
from PIL import Image

PIXELS = ncgr.TILE * ncgr.TILE


@dataclass(frozen=True)
class Background:
    sheet: ncgr.Sheet
    start: int
    banks: bytes
    colors: int


def layout(data: bytes) -> Background | None:
    grid = bgmap.layout(data)
    if grid is None:
        return None
    sheet = ncgr.Sheet(grid.tile_columns, grid.tile_rows, grid.tiles, grid.depth)
    slots = sheet.columns * sheet.rows
    if slots < sheet.count or (
        Image.MAX_IMAGE_PIXELS is not None and slots * PIXELS > Image.MAX_IMAGE_PIXELS
    ):
        raise ValueError("invalid BYYP tile sheet dimensions")
    colors = len(ntbg.color_offsets(data))
    if colors > 256:
        raise ValueError("more than 256 background colors")
    banks = b""
    if sheet.depth == 4:
        mapping = ntbg.blocks(data).get(b"DFPL")
        if mapping is None:
            raise ValueError("missing DFPL block")
        pos, size = mapping
        count = struct.unpack_from("<I", data, pos)[0]
        if count != slots or size != 4 + ((count + 3) & ~3):
            raise ValueError("invalid DFPL bank table size")
        banks = data[pos + 4 : pos + 4 + sheet.count]
        if max(banks) * 16 >= colors:
            raise ValueError("DFPL references a missing palette bank")
    return Background(sheet, grid.tile_start, banks, colors)


def to_image(data: bytes) -> Image.Image | None:
    bg = layout(data)
    if bg is None:
        return None
    sheet = bg.sheet
    indices = data[bg.start : bg.start + sheet.byte_count]
    if sheet.depth == 4:
        # Store the preview bank in the high nibble of each PNG index.
        expanded = bytearray(sheet.count * PIXELS)
        for tile, bank in enumerate(bg.banks):
            start = tile * PIXELS
            for i, value in enumerate(indices[start // 2 : (start + PIXELS) // 2]):
                expanded[start + 2 * i] = bank * 16 + (value & 15)
                expanded[start + 2 * i + 1] = bank * 16 + (value >> 4)
        indices = expanded
    if max(indices) >= bg.colors:
        raise ValueError("pixel references a missing PALT color")
    image = Image.frombytes("P", sheet.size, ncgr.rasterize(indices, sheet))
    rgb = bytearray(256 * 3)
    for (index,), offset in ntbg.color_offsets(data).items():
        color = struct.unpack_from("<H", data, offset)[0]
        for channel, shift in enumerate((0, 5, 10)):
            rgb[3 * index + channel] = ((color >> shift) & 31) * 255 // 31
    image.putpalette(bytes(rgb))
    return image


def build_tiles(data: bytes, image: Image.Image) -> bytes:
    bg = layout(data)
    if bg is None:
        raise ValueError("member has no mapped background")
    indices = ncgr.tile_indices(image, bg.sheet)
    if max(indices) >= bg.colors:
        raise ValueError("pixel references a missing PALT color")
    if bg.sheet.depth == 4:
        for tile, bank in enumerate(bg.banks):
            start = tile * PIXELS
            values = indices[start : start + PIXELS]
            if min(values) >> 4 != bank or max(values) >> 4 != bank:
                raise ValueError(
                    f"tile {tile} requires palette bank {bank} (indices {bank * 16} to {bank * 16 + 15})"
                )
        indices = bytes(
            (lo & 15) | ((hi & 15) << 4) for lo, hi in zip(indices[::2], indices[1::2])
        )
    return data[: bg.start] + indices + data[bg.start + bg.sheet.byte_count :]


def rebuild(
    template: bytes,
    source: Path,
    tile_map: Path | None = None,
    palette: Path | None = None,
) -> bytes:
    data = bgmap.apply_tables(decompress(template), tile_map, palette)
    try:
        with Image.open(source, formats=["PNG"]) as image:
            data = build_tiles(data, image)
    except (ValueError, OSError) as error:
        raise ValueError(f"{source}: {error}") from error
    return compress(data, template[0])


def export(source: Path, output: Path) -> None:
    tree = source.is_dir()
    files = {}
    for path in source.rglob("*.lz5bg") if tree else [source]:
        if tree and not path.is_file():
            continue
        dest = (
            output / path.relative_to(source).with_suffix(".lz5bg.png")
            if tree
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        files[dest] = path
    written = 0
    for dest, path in files.items():
        try:
            image = to_image(decompress(path.read_bytes()))
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if image is None:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            image.save(stream, format="PNG", bits=8)
        written += 1
    if not written:
        raise ValueError(f"no mapped backgrounds in {source}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser(
        "export", help="convert one background or a directory tree to PNG"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="recompress an edited background")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    build.add_argument("--map", type=Path, help="also apply this tile map CSV")
    build.add_argument("--palette", type=Path, help="also apply this PALT color CSV")
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        data = rebuild(args.template.read_bytes(), args.source, args.map, args.palette)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as out:
            out.write(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"bgtiles: {error}")
