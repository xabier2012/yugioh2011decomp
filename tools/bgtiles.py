#!/usr/bin/env python3
"""Edit NTBG backgrounds and objects as indexed PNGs.

    python tools/bgtiles.py export extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
    python tools/bgtiles.py export --objects extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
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
OBJECT_HEADER = struct.Struct("<BBHIHHIHHI")
# Width and height in tiles, indexed by the low nibble at OBJD +9.
OBJECT_SIZES = (
    (1, 1),
    (2, 2),
    (4, 4),
    (8, 8),
    (2, 1),
    (4, 1),
    (4, 2),
    (8, 4),
    (1, 2),
    (1, 4),
    (2, 4),
    (4, 8),
)


@dataclass(frozen=True)
class ObjectSheet(ncgr.Sheet):
    object_width: int
    object_height: int

    def tile_position(self, tile: int) -> tuple[int, int]:
        # Each object occupies a contiguous run of tiles in the file.
        w, h = self.object_width, self.object_height
        obj, local = divmod(tile, w * h)
        row, column = divmod(obj, self.columns // w)
        y, x = divmod(local, w)
        return row * h + y, column * w + x


def object_layout(data: bytes, pos: int, length: int) -> tuple[ObjectSheet, int]:
    if length < OBJECT_HEADER.size:
        raise ValueError("truncated OBJD header")
    mode, shape, stride, size, w, h, _, columns, rows, tile_bytes = (
        OBJECT_HEADER.unpack_from(data, pos)
    )
    if mode not in (0x20, 0x21) or not 0x80 <= shape < 0x80 + len(OBJECT_SIZES):
        raise ValueError("unsupported OBJD mode or shape")
    if stride != 4 or not size or size != w * h * stride:
        raise ValueError("invalid OBJD table size")
    width, height = OBJECT_SIZES[shape & 15]
    cols, lines = columns * width, rows * height
    depth = 4 if mode == 0x20 else 8
    sheet = ObjectSheet(cols, lines, cols * lines, depth, width, height)
    offset = OBJECT_HEADER.size + size
    if (
        not tile_bytes
        or tile_bytes != sheet.byte_count
        or offset + tile_bytes != length
    ):
        raise ValueError("invalid OBJD tile data size")
    return sheet, pos + offset


@dataclass(frozen=True)
class TileData:
    sheet: ncgr.Sheet
    start: int
    banks: bytes
    colors: int
    linear: bool = False


def bitmap_layout(data: bytes, pos: int) -> tuple[ncgr.Sheet, int]:
    # battlebgext is the only mapless BGDT in BYYP. Its two size pairs
    # measure the bitmap in 8-pixel units even though it uses scanlines.
    sheet = ncgr.Sheet(32, 32, 32 * 32, 8)
    header = bgmap.HEADER.unpack_from(data, pos)
    if header != (0x10, 1, 0, 0, 32, 32, 32, 32, sheet.byte_count):
        raise ValueError("unsupported mapless BGDT format or dimensions")
    return sheet, pos + bgmap.HEADER.size


def layout(data: bytes) -> TileData | None:
    parts = ntbg.blocks(data)
    linear = False
    if b"OBJD" in parts:
        sheet, start = object_layout(data, *parts[b"OBJD"])
    elif b"BGDT" in parts:
        grid = bgmap.layout(data)
        if grid is None:
            sheet, start = bitmap_layout(data, parts[b"BGDT"][0])
            linear = True
        else:
            sheet = ncgr.Sheet(
                grid.tile_columns, grid.tile_rows, grid.tiles, grid.depth
            )
            start = grid.tile_start
    else:
        return None
    slots = sheet.columns * sheet.rows
    if slots < sheet.count or (
        Image.MAX_IMAGE_PIXELS is not None and slots * PIXELS > Image.MAX_IMAGE_PIXELS
    ):
        raise ValueError("invalid BYYP tile sheet dimensions")
    colors = len(ntbg.color_offsets(data))
    if colors > 256:
        raise ValueError("more than 256 NTBG colors")
    banks = b""
    if sheet.depth == 4:
        mapping = parts.get(b"DFPL")
        if mapping is None:
            raise ValueError("missing DFPL block")
        pos, size = mapping
        count = struct.unpack_from("<I", data, pos)[0]
        if count != slots or size != 4 + ((count + 3) & ~3):
            raise ValueError("invalid DFPL bank table size")
        banks = data[pos + 4 : pos + 4 + sheet.count]
        if max(banks) * 16 >= colors:
            raise ValueError("DFPL references a missing palette bank")
    return TileData(sheet, start, banks, colors, linear)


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
    pixels = indices if bg.linear else ncgr.rasterize(indices, sheet)
    image = Image.frombytes("P", sheet.size, pixels)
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
        raise ValueError("member has no supported NTBG tiles")
    indices = (
        ncgr.indexed_pixels(image, bg.sheet.size)
        if bg.linear
        else ncgr.tile_indices(image, bg.sheet)
    )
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


def export(source: Path, output: Path, *, objects: bool = False) -> None:
    tree = source.is_dir()
    files = {}
    for path in source.rglob("*.lz5bg") if tree else [source]:
        if tree and not path.is_file():
            continue
        try:
            data = decompress(path.read_bytes())
            if tree and (b"OBJD" in ntbg.blocks(data)) != objects:
                continue
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        dest = (
            output / path.relative_to(source).with_suffix(".lz5bg.png")
            if tree
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        files[dest] = path, data
    written = 0
    for dest, (path, data) in files.items():
        try:
            image = to_image(data)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if image is None:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            image.save(stream, format="PNG", bits=8)
        written += 1
    if not written:
        raise ValueError(f"no matching NTBG tiles in {source}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser(
        "export", help="convert one NTBG member or a directory tree to PNG"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    dump.add_argument(
        "--objects",
        action="store_true",
        help="select objects instead of backgrounds in directory mode",
    )
    build = commands.add_parser("build", help="recompress an edited NTBG member")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    build.add_argument("--map", type=Path, help="also apply this tile map CSV")
    build.add_argument("--palette", type=Path, help="also apply this PALT color CSV")
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output, objects=args.objects)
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
