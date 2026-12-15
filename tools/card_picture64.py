"""Fixed-size NTBG records in card.pac. See card_picture.py for the CLI."""

from pathlib import Path

import bgmap
import bgtiles
import ncgr
import ntbg
from PIL import Image

DATA = "card_5bg64x64.bin"
SIZE = 0xB04
SHEET = ncgr.Sheet(8, 8, 64, 4)


def layout(raw: bytes) -> tuple[int, int]:
    """Only these pictures have a one-to-one mapping between cells and tiles."""
    grid = bgmap.layout(raw)
    if (
        grid is None
        or (grid.width, grid.height) != (8, 8)
        or (grid.tile_columns, grid.tile_rows) != (8, 8)
        or grid.tiles != 64
        or grid.depth != 4
        or len(ntbg.color_offsets(raw)) != 256
    ):
        raise ValueError("expected a 64x64 picture with 64 tiles and 256 colors")
    mapping = ntbg.blocks(raw).get(b"DFPL")
    if (
        mapping is None
        or mapping[1] != 68
        or ntbg.COUNT.unpack_from(raw, mapping[0])[0] != 64
    ):
        raise ValueError("expected 64 DFPL banks")
    banks = mapping[0] + ntbg.COUNT.size
    for i, bank in enumerate(raw[banks : banks + 64]):
        word = bgmap.ENTRY.unpack_from(raw, grid.start + 2 * i)[0]
        if word != i | (bank << 12):
            raise ValueError(
                f"cell {i} must select its own unflipped tile and DFPL bank"
            )
    return grid.start, banks


def records(data: bytes, count: int):
    if len(data) != count * SIZE:
        raise ValueError(f"expected {count} pictures of {SIZE} bytes")
    for i in range(count):
        raw = data[i * SIZE : (i + 1) * SIZE]
        try:
            layout(raw)
        except ValueError as error:
            raise ValueError(f"picture {i}: {error}") from error
        yield i, raw


def replace_picture(raw: bytes, path: Path) -> bytes:
    cells, banks = layout(raw)
    try:
        with Image.open(path, formats=["PNG"]) as image:
            indices = ncgr.tile_indices(image, SHEET)
            result = bytearray(raw)
            for i in range(SHEET.count):
                tile = indices[i * 64 : (i + 1) * 64]
                bank = tile[0] >> 4
                if min(tile) >> 4 != bank or max(tile) >> 4 != bank:
                    raise ValueError(
                        f"tile ({i % 8}, {i // 8}) uses multiple palette banks"
                    )
                result[banks + i] = bank
                bgmap.ENTRY.pack_into(result, cells + 2 * i, i | (bank << 12))
            return bgtiles.build_tiles(bytes(result), image)
    except (ValueError, OSError) as error:
        raise ValueError(f"{path}: {error}") from error


def rebuild(data: bytes, edits: dict[str, Path], count: int) -> bytes:
    result = bytearray()
    for i, raw in records(data, count):
        palette = edits.get(f"{i:04d}.csv")
        if palette is not None:
            raw = bgmap.apply_tables(raw, None, palette)
        picture = edits.get(f"{i:04d}.png")
        if picture is not None:
            raw = replace_picture(raw, picture)
        result.extend(raw)
    return bytes(result)
