"""Block layout of BYYP NTBG backgrounds and objects and NTTX textures.

Use tools/nclr.py export --palt for the embedded palettes. All offsets are
relative to the start of the decompressed member. See docs/formats/ntbg.md.
"""

import struct

HEADER = struct.Struct("<4sHHIHH")
BLOCK = struct.Struct("<4sI")
COUNT = struct.Struct("<I")
GRAPHICS = {b"NTBG": (b"BGDT", b"OBJD"), b"NTTX": (b"IMGE",)}


def blocks(data: bytes) -> dict[bytes, tuple[int, int]]:
    """Return each payload's offset and size, excluding the tag and block size."""
    if len(data) < HEADER.size:
        raise ValueError("truncated graphics header")
    magic, bom, version, size, pos, count = HEADER.unpack_from(data)
    if magic not in GRAPHICS or bom != 0xFEFF or version != 0x100:
        raise ValueError("unsupported NTBG or NTTX header")
    if size != len(data) or pos != HEADER.size:
        raise ValueError("invalid graphics file size or header size")
    if count != 2 and not (magic == b"NTBG" and count == 3):
        raise ValueError("invalid graphics block count")

    expected = ((b"PALT",), GRAPHICS[magic], (b"DFPL",))
    result = {}
    for tags in expected[:count]:
        if pos + BLOCK.size > size:
            raise ValueError("truncated graphics block")
        tag, length = BLOCK.unpack_from(data, pos)
        if tag not in tags:
            raise ValueError(f"unexpected block {tag!r} at {pos:#x}")
        if length <= BLOCK.size or length % 4 or pos + length > size:
            raise ValueError(f"invalid {tag!r} block size")
        result[tag] = (pos + BLOCK.size, length - BLOCK.size)
        pos += length
    if pos != size:
        raise ValueError("trailing bytes after graphics blocks")
    return result


def color_offsets(data: bytes) -> dict[tuple[int], int]:
    """PALT stores a flat array, including palettes shorter than a full bank."""
    pos, length = blocks(data)[b"PALT"]
    count = COUNT.unpack_from(data, pos)[0]
    color_bytes = count * 2
    if not count or length != COUNT.size + ((color_bytes + 3) & ~3):
        raise ValueError("invalid PALT color count")
    first = pos + COUNT.size
    return {(index,): first + 2 * index for index in range(count)}


def preview_palette(data: bytes) -> bytes:
    """Expand PALT's BGR555 words to RGB triples for PNG previews."""
    rgb = bytearray()
    for offset in color_offsets(data).values():
        color = struct.unpack_from("<H", data, offset)[0]
        rgb.extend(((color >> shift) & 31) * 255 // 31 for shift in (0, 5, 10))
    return bytes(rgb)
