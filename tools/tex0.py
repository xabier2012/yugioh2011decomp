"""Read the TEX0 blocks in BYYP models and edit the palette via nsb.py palettes."""

import csv
import struct
from pathlib import Path

import nclr

HEADER = struct.Struct("<4sI4xHH4xI4xHH4xII4xHHH2xI")
DICTIONARY = struct.Struct("<BBHHH")
TABLE = struct.Struct("<HH")
PALETTE = struct.Struct("<HH")
COLUMNS = ["index", "source_rgb555", *nclr.CHANNELS]


def records(data: bytes, start: int, end: int, stride: int) -> bytes:
    """Check a dictionary's tree, entry and name ranges and return its records."""
    if not 0 <= start <= end <= len(data) or end - start < DICTIONARY.size:
        raise ValueError("invalid TEX0 dictionary range")
    revision, count, size, tree, table = DICTIONARY.unpack_from(data, start)
    names = TABLE.size + count * stride
    if (
        revision != 0
        or tree != DICTIONARY.size
        or table != tree + 4 * (count + 1)
        or size != end - start
        or size != table + names + 16 * count
        or TABLE.unpack_from(data, start + table) != (stride, names)
    ):
        raise ValueError("invalid TEX0 dictionary layout")
    return data[start + table + TABLE.size : start + table + names]


def palette_start(data: bytes) -> int:
    """Return the first palette byte, or the end of a block without palettes."""
    if len(data) < HEADER.size:
        raise ValueError("truncated TEX0 header")
    (
        tag,
        size,
        image_units,
        textures,
        images,
        block_units,
        block_textures,
        blocks,
        indices,
        color_units,
        flags,
        palettes,
        colors,
    ) = HEADER.unpack_from(data)
    if tag != b"TEX0" or size != len(data):
        raise ValueError("invalid TEX0 block header")
    if (
        textures != HEADER.size
        or block_textures != textures
        or blocks != images + 8 * image_units
        or indices != blocks + 8 * block_units
        or colors != indices + 4 * block_units
        or size != colors + 8 * color_units
    ):
        raise ValueError("invalid TEX0 payload ranges")
    if not records(data, textures, palettes, 8):
        raise ValueError("missing TEX0 textures")
    entries = records(data, palettes, images, PALETTE.size)
    if bool(entries) != bool(color_units):
        raise ValueError("inconsistent TEX0 palette count")
    # Multiple names can point to the same colors. Validate the references
    # but edit the backing array once, including any alignment padding.
    has_small_palette = False
    for offset, kind in PALETTE.iter_unpack(entries):
        if offset >= color_units or kind not in (0, 1) or (kind == 0 and offset % 2):
            raise ValueError("invalid TEX0 palette reference")
        has_small_palette |= kind == 1
    if flags != (0x8000 if has_small_palette else 0):
        raise ValueError("inconsistent TEX0 palette flags")
    return colors


def color_offsets(data: bytes) -> dict[tuple[int, ...], int]:
    start = palette_start(data)
    return {
        (i, nclr.WORD.unpack_from(data, pos)[0] & 0x7FFF): pos
        for i, pos in enumerate(range(start, len(data), nclr.WORD.size))
    }


def export_palettes(root: Path) -> None:
    """Add editable palettes to existing split models without replacing files."""
    tables = {}
    for path in sorted(root.rglob("TEX0.bin")):
        dest = path.with_name("palette.csv")
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        data = path.read_bytes()
        try:
            offsets = color_offsets(data)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if offsets:
            tables[dest] = nclr.export_colors(data, COLUMNS, offsets)
    if not tables:
        raise ValueError(f"no TEX0 palettes in {root}")
    for dest, text in tables.items():
        with dest.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply_palette(data: bytes, source: Path) -> bytes:
    try:
        offsets = color_offsets(data)
        if not offsets:
            raise ValueError("TEX0 has no palette")
        with source.open(encoding="utf-8-sig", newline="") as stream:
            return nclr.build_colors(data, stream, COLUMNS, offsets)
    except (csv.Error, ValueError) as error:
        raise ValueError(f"{source}: {error}") from error
