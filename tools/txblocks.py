"""Read and edit the two planes of a format 5 NTTX or TEX0 texture."""

import csv
import struct
from dataclasses import dataclass
from io import StringIO
from typing import TYPE_CHECKING, TextIO

import ntbg
from PIL import Image


@dataclass(frozen=True)
class ModelTexture:
    """A single TEX0 image with its descriptors appended after the pixels."""

    size: tuple[int, int]
    colors: int
    start: int = 0


if TYPE_CHECKING:
    from nttx import Texture as NttxTexture

    Texture = NttxTexture | ModelTexture

WORD = struct.Struct("<H")
COLUMNS = ["x", "y", "mode", "base"]
COLORS = (3, 2, 4, 2)


def table_start(texture: "Texture") -> int:
    width, height = texture.size
    return texture.start + width * height // 4


def row_offsets(size: tuple[int, int]):
    """Each packed byte holds four pixels from one row of a 4x4 block."""
    width, height = size
    for y in range(0, height, 4):
        for x in range(0, width, 4):
            for row in range(4):
                yield (y + row) * width + x


def indices(data: bytes, texture: "Texture") -> bytes:
    width, height = texture.size
    pixels = bytearray(width * height)
    for pos, byte in zip(
        row_offsets(texture.size),
        data[texture.start : table_start(texture)],
        strict=True,
    ):
        for i in range(4):
            pixels[pos + i] = (byte >> (2 * i)) & 3
    return bytes(pixels)


def build_indices(data: bytes, texture: "Texture", pixels: bytes) -> bytes:
    if max(pixels) > 3:
        raise ValueError("4x4 textures require PNG indices 0 to 3")
    result = bytearray(data)
    for offset, pos in enumerate(row_offsets(texture.size), texture.start):
        result[offset] = sum(pixels[pos + i] << (2 * i) for i in range(4))
    return bytes(result)


def descriptor(mode: int, base: int, colors: int, *, rows: bytes = b"") -> int:
    if not 0 <= mode <= 3:
        raise ValueError(f"invalid block mode {mode}")
    if not 0 <= base <= 0x7FFE or base % 2:
        raise ValueError(f"expected an even palette base in 0..32766, got {base}")
    required = COLORS[mode]
    # Ten BYYP model blocks use only indices 0 and 1 at the last color pair.
    # Check the final pixels as well as the descriptor before allowing this.
    if mode == 2 and len(rows) == 4 and not any(row & 0xAA for row in rows):
        required = 2
    if base + required > colors:
        raise ValueError(f"block mode {mode} at base {base} exceeds PALT")
    return (mode << 14) | (base // 2)


def checked_descriptor(
    data: bytes, texture: "Texture", index: int, mode: int, base: int
) -> int:
    rows = b""
    if isinstance(texture, ModelTexture) and mode == 2 and base + 2 == texture.colors:
        start = texture.start + 4 * index
        rows = data[start : start + 4]
    return descriptor(mode, base, texture.colors, rows=rows)


def descriptors(data: bytes, texture: "Texture"):
    for i, (word,) in enumerate(WORD.iter_unpack(data[table_start(texture) :])):
        mode, base = word >> 14, (word & 0x3FFF) * 2
        checked_descriptor(data, texture, i, mode, base)
        yield mode, base


def export_csv(data: bytes, texture: "Texture") -> str:
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    columns = texture.size[0] // 4
    for i, (mode, base) in enumerate(descriptors(data, texture)):
        writer.writerow([i % columns, i // columns, mode, base])
    return out.getvalue()


def build_table(data: bytes, texture: "Texture", stream: TextIO) -> bytes:
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    output = bytearray(data)
    columns, lines = (n // 4 for n in texture.size)
    seen = bytearray(columns * lines)
    start = table_start(texture)
    for row in rows:
        try:
            if len(row) != 4:
                raise ValueError("expected four columns")
            x, y, mode, base = map(int, row)
            if not (0 <= x < columns and 0 <= y < lines):
                raise ValueError(f"invalid block coordinates ({x}, {y})")
            index = y * columns + x
            if seen[index]:
                raise ValueError(f"duplicate block ({x}, {y})")
            seen[index] = 1
            word = checked_descriptor(data, texture, index, mode, base)
            WORD.pack_into(output, start + index * WORD.size, word)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if 0 in seen:
        y, x = divmod(seen.index(0), columns)
        raise ValueError(f"missing block ({x}, {y})")
    return bytes(output)


def preview(
    data: bytes, texture: "Texture", *, rpg_frame: bool = False
) -> Image.Image:
    """Approximate the four local colors per block without changing the editable PNG."""
    palette = []
    for offset in ntbg.color_offsets(data).values():
        color = WORD.unpack_from(data, offset)[0]
        palette.append(tuple((color >> shift) & 31 for shift in (0, 5, 10)))
    return render(data, texture, palette, rpg_frame=rpg_frame)


def render(
    data: bytes,
    texture: "Texture",
    palette: list[tuple[int, ...]],
    *,
    rpg_frame: bool = False,
) -> Image.Image:
    def mix(a, b, left, right):
        return tuple((x * left + y * right) // 8 for x, y in zip(a, b))

    image = Image.new("RGBA", texture.size)
    columns = texture.size[0] // 4
    for i, (mode, base) in enumerate(descriptors(data, texture)):
        colors = palette[base : base + COLORS[mode]]
        a, b = colors[:2]
        if mode == 1:
            colors.append(mix(a, b, 4, 4))
        elif mode == 3:
            # The software decoder at 0x02173980 uses 3*A + 4*B for index 3.
            colors.extend([mix(a, b, 5, 3), mix(a, b, 3, 4 if rpg_frame else 5)])
        rgba = [tuple(c * 255 // 31 for c in color) + (255,) for color in colors]
        if mode in (0, 1):
            rgba.append((0, 0, 0, 0))
        y, x = divmod(i, columns)
        for row in range(4):
            byte = data[texture.start + 4 * i + row]
            for col in range(4):
                image.putpixel(
                    (x * 4 + col, y * 4 + row), rgba[(byte >> (2 * col)) & 3]
                )
    return image
