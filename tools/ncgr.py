#!/usr/bin/env python3
"""Edit BYYP NCGR tiles and the NCBR bitmap as indexed PNG sheets.

    python tools/ncgr.py export extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
    python tools/ncgr.py export source.lzncgr source.lzncgr.png
    python tools/ncgr.py build source.lzncgr source.lzncgr.png build/edited.lzncgr

PNG colors are a preview. Edit the corresponding NCLR separately for color changes.
"""

import argparse
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

from lz import compress, decompress
from nclr import color_offsets
from PIL import Image

HEADER = struct.Struct("<4sHHIHH")
CHARACTER = struct.Struct("<4sIHHIIIII")
POSITION = struct.Struct("<4sIIHH")
TILE = 8
DATA_START = HEADER.size + CHARACTER.size
UNSPECIFIED = 0xFFFF
BITMAP_SIZE = (64, 128)  # Two 64x64 cells stacked in storage order.


@dataclass(frozen=True)
class Sheet:
    columns: int
    rows: int
    count: int
    depth: int

    @property
    def size(self) -> tuple[int, int]:
        return self.columns * TILE, self.rows * TILE

    @property
    def byte_count(self) -> int:
        return self.count * TILE * TILE * self.depth // 8

    def tile_position(self, tile: int) -> tuple[int, int]:
        """Return the sheet row and column of a tile in storage order."""
        return divmod(tile, self.columns)


def layout(data: bytes, *, bitmap: bool = False) -> Sheet:
    if len(data) < DATA_START:
        raise ValueError("truncated NCGR")
    magic, bom, version, size, start, blocks = HEADER.unpack_from(data)
    if (magic, bom, version) != (b"RGCN", 0xFEFF, 0x101):
        raise ValueError("unsupported NCGR header")
    if size != len(data) or start != HEADER.size or blocks not in (1, 2):
        raise ValueError("invalid NCGR size or block layout")
    tag, length, height, width, fmt, mapping, kind, nbytes, offset = (
        CHARACTER.unpack_from(data, start)
    )
    if tag != b"RAHC" or fmt not in (3, 4) or kind != int(bitmap):
        raise ValueError("unsupported RAHC format")
    end = start + length
    if start + 8 + offset != DATA_START or DATA_START + nbytes != end or end > size:
        raise ValueError("invalid RAHC data range")
    depth = 4 if fmt == 3 else 8
    count, partial = divmod(nbytes, TILE * TILE * depth // 8)
    if partial or not count:
        raise ValueError("expected complete 8x8 tiles")
    if blocks == 2:
        if size - end != POSITION.size or POSITION.unpack_from(data, end) != (
            b"SOPC",
            POSITION.size,
            0,
            width,
            height,
        ):
            raise ValueError("invalid SOPC position or dimensions")
    elif end != size:
        raise ValueError("unexpected bytes after RAHC")
    if width == height == UNSPECIFIED:
        if mapping not in (0x100010, 0x200010):
            raise ValueError("unsupported tile mapping")
        # A display convention for a linear tile stream, independent of sprite layout.
        width = min(count, 16)
        height = (count + width - 1) // width
    elif UNSPECIFIED in (width, height) or mapping or width * height != count:
        raise ValueError("invalid RAHC dimensions")
    return Sheet(width, height, count, depth)


def bitmap_pixels(data: bytes) -> bytes:
    """Read the two consecutive 8-bit rasters used by BYYP's activation icon."""
    sheet = layout(data, bitmap=True)
    mapping = CHARACTER.unpack_from(data, HEADER.size)[5]
    width, height = BITMAP_SIZE
    if mapping != 0x200010 or sheet.depth != 8 or sheet.byte_count != width * height:
        raise ValueError(
            "expected two 64x64 8-bit NCBR images with 128-byte addressing"
        )
    return data[DATA_START : DATA_START + sheet.byte_count]


def row_offsets(sheet: Sheet):
    """Yield the position of each eight-pixel tile row in the PNG raster."""
    stride = sheet.columns * TILE
    for tile in range(sheet.columns * sheet.rows):
        y, x = sheet.tile_position(tile)
        start = y * TILE * stride + x * TILE
        yield from range(start, start + TILE * stride, stride)


def to_pixels(data: bytes, sheet: Sheet) -> bytes:
    indices = data[DATA_START : DATA_START + sheet.byte_count]
    if sheet.depth == 4:
        expanded = bytearray(len(indices) * 2)
        expanded[::2] = indices.translate(bytes(i & 15 for i in range(256)))
        expanded[1::2] = indices.translate(bytes(i >> 4 for i in range(256)))
        indices = expanded
    return rasterize(indices, sheet)


def rasterize(indices: bytes | bytearray, sheet: Sheet) -> bytes:
    """Convert one byte per pixel in tile order to a padded sheet."""
    width, height = sheet.size
    pixels = bytearray(width * height)
    for pos, start in zip(range(0, len(indices), TILE), row_offsets(sheet)):
        pixels[start : start + TILE] = indices[pos : pos + TILE]
    return bytes(pixels)


def indexed_pixels(image: Image.Image, size: tuple[int, int]) -> bytes:
    if image.mode != "P" or image.size != size:
        raise ValueError(f"expected an indexed PNG of size {size}")
    return image.tobytes()


def tile_indices(image: Image.Image, sheet: Sheet) -> bytearray:
    """Read an indexed sheet in tile order and discard unused slots."""
    pixels = indexed_pixels(image, sheet.size)
    indices = bytearray()
    for start in row_offsets(sheet):
        indices.extend(pixels[start : start + TILE])
    used = sheet.count * TILE * TILE
    if any(indices[used:]):
        raise ValueError("unused tiles must keep palette index zero")
    del indices[used:]
    return indices


def build_tiles(template: bytes, image: Image.Image) -> bytes:
    sheet = layout(template)
    indices = tile_indices(image, sheet)
    if sheet.depth == 4:
        if max(indices) > 15:
            raise ValueError("4-bit tiles require palette indices 0 to 15")
        indices = bytes(lo | (hi << 4) for lo, hi in zip(indices[::2], indices[1::2]))
    return template[:DATA_START] + indices + template[DATA_START + sheet.byte_count :]


def preview_palette(path: Path, depth: int) -> bytes:
    """Use the first stored bank if the companion palette matches the tile depth."""
    count = 1 << depth
    if path.is_file():
        data = decompress(path.read_bytes())
        offsets = color_offsets(data)
        bank = next(iter(offsets))[0]
        if sum(key[0] == bank for key in offsets) == count:
            rgb = bytearray()
            for index in range(count):
                color = struct.unpack_from("<H", data, offsets[bank, index])[0]
                rgb.extend(((color >> shift) & 31) * 255 // 31 for shift in (0, 5, 10))
            return bytes(rgb)
    return bytes(i * 255 // (count - 1) for i in range(count) for _ in range(3))


def export(source: Path, output: Path) -> None:
    if source.is_dir():
        files = {
            output / path.relative_to(source).with_suffix(path.suffix + ".png"): path
            for suffix in (".lzncgr", ".lzncbr")
            for path in source.rglob("*" + suffix)
            if path.is_file()
        }
        if not files:
            raise ValueError(f"no .lzncgr or .lzncbr files under {source}")
    else:
        files = {output: source}
    for dest in files:
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
    for dest, path in files.items():
        try:
            data = decompress(path.read_bytes())
            if path.suffix == ".lzncbr":
                image = Image.frombytes("P", BITMAP_SIZE, bitmap_pixels(data))
                depth = 8
            else:
                sheet = layout(data)
                image = Image.frombytes("P", sheet.size, to_pixels(data, sheet))
                depth = sheet.depth
            image.putpalette(preview_palette(path.with_suffix(".lznclr"), depth))
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                image.save(stream, format="PNG", bits=depth)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error


def rebuild(template: bytes, source: Path, *, bitmap: bool = False) -> bytes:
    try:
        raw = decompress(template)
        with Image.open(source, formats=["PNG"]) as image:
            if bitmap:
                original = bitmap_pixels(raw)
                pixels = indexed_pixels(image, BITMAP_SIZE)
                data = raw[:DATA_START] + pixels + raw[DATA_START + len(original) :]
            else:
                data = build_tiles(raw, image)
        return compress(data, template[0])
    except (OSError, ValueError) as error:
        raise ValueError(f"{source}: {error}") from error


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser(
        "export", help="convert one NCGR, NCBR or a directory tree to indexed PNG"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="recompress one edited sheet")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        data = rebuild(
            args.template.read_bytes(),
            args.source,
            bitmap=args.template.suffix == ".lzncbr",
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as out:
            out.write(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"ncgr: {error}")
