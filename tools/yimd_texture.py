"""Read the BYYP YIMD texture and palette tables used by check_yimd.py."""

import struct
from typing import NamedTuple

import yimd

TEXTURE = struct.Struct("<IHH5I4x")
PALETTE = struct.Struct("<2I")
BITS = {1: 8, 2: 2, 3: 4, 4: 8, 5: 2, 6: 8}


class Texture(NamedTuple):
    format: int
    width: int
    height: int
    offset: int
    length: int
    auxiliary: int
    auxiliary_length: int
    flag: int


def decode(data: bytes) -> tuple[list[Texture], list[tuple[int, int]]]:
    """Check that the two payload regions end exactly at the following tables."""
    yimd.table(data)
    if len(data) < 96:
        raise ValueError("truncated YIMD texture header")
    header = struct.unpack_from("<24I", data)
    count, start, palettes, table = header[18:22]
    end = header[11]
    cursor = start + count * TEXTURE.size
    if (header[17] + header[16] * 4 != start or not cursor <= table <= end <= len(data)
            or table + palettes * PALETTE.size > end):
        raise ValueError("invalid YIMD texture or palette table")
    textures = []
    for i in range(count):
        tex = Texture(*TEXTURE.unpack_from(data, start + i * TEXTURE.size))
        if (tex.format not in BITS or tex.offset != cursor
                or any(n < 8 or n > 1024 or n & (n - 1) for n in (tex.width, tex.height))
                or tex.length * 8 != tex.width * tex.height * BITS[tex.format]):
            raise ValueError(f"invalid YIMD texture {i}")
        cursor += tex.length
        expected = (cursor, tex.length // 2) if tex.format == 5 else (0, 0)
        if (tex.auxiliary, tex.auxiliary_length) != expected:
            raise ValueError(f"invalid YIMD texture {i} auxiliary span")
        cursor += tex.auxiliary_length
        textures.append(tex)
    if cursor != table:
        raise ValueError("YIMD texture data does not end at palette table")
    cursor = table + palettes * PALETTE.size
    spans = []
    for i in range(palettes):
        offset, size = PALETTE.unpack_from(data, table + i * PALETTE.size)
        if offset != cursor or not size or size % 4:
            raise ValueError(f"invalid YIMD palette {i}")
        spans.append((offset, size))
        cursor += size
    if cursor != end:
        raise ValueError("YIMD palette data does not end at display lists")
    return textures, spans
