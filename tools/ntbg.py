"""Block layout of BYYP NTBG graphics, NTTX textures and NTPL palettes.

Use tools/nclr.py export --palt for the embedded palettes. All offsets are
relative to the start of the decompressed member. See docs/formats/ntbg.md.
"""

import struct
from pathlib import Path

import lz

HEADER = struct.Struct("<4sHHIHH")
BLOCK = struct.Struct("<4sI")
COUNT = struct.Struct("<I")
GRAPHICS = {b"NTBG": (b"BGDT", b"OBJD"), b"NTTX": (b"IMGE",), b"NTPL": ()}
BACKGROUND_SUFFIXES = (".lz5bg", ".5bg")
UNCOMPRESSED = (b"NTBG", b"NTPL")


def decode(member: bytes) -> bytes:
    """Unwrap LZ members while accepting BYYP's two plain graphics formats."""
    return member if member[:4] in UNCOMPRESSED else lz.decompress(member)


def encode(data: bytes, template: bytes) -> bytes:
    """Keep the original storage mode, including LZ10 versus LZ11."""
    return data if template[:4] in UNCOMPRESSED else lz.compress(data, template[0])


def backgrounds(source: Path):
    if source.is_dir():
        for path in source.rglob("*"):
            if path.suffix in BACKGROUND_SUFFIXES and path.is_file():
                yield path
    else:
        yield source


def blocks(data: bytes) -> dict[bytes, tuple[int, int]]:
    """Return each payload's offset and size, excluding the tag and block size."""
    if len(data) < HEADER.size:
        raise ValueError("truncated graphics header")
    magic, bom, version, size, pos, count = HEADER.unpack_from(data)
    if magic not in GRAPHICS or bom != 0xFEFF or version != 0x100:
        raise ValueError("unsupported NTBG, NTTX or NTPL header")
    if size != len(data) or pos != HEADER.size:
        raise ValueError("invalid graphics file size or header size")
    if count not in {b"NTPL": (1,), b"NTBG": (2, 3), b"NTTX": (2,)}[magic]:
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
    if data[:4] == b"NTPL" and count not in (16, 256):
        raise ValueError("expected 16 or 256 NTPL colors")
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
