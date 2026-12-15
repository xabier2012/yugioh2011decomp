"""Synthetic NCGR records and indexed PNGs in both tile depths."""

import struct

import pytest
from lz import LZ10, LZ11, compress, decompress
from ncgr import build_tiles, export, layout, preview_palette, rebuild, to_pixels
from pac import pack_directory, pack_pac, parse_pac
from PIL import Image


def character(pixels, fmt=3, width=2, height=1, mapping=0, position=False):
    data = (
        struct.pack(
            "<4sIHHIIIII",
            b"RAHC",
            len(pixels) + 32,
            height,
            width,
            fmt,
            mapping,
            0,
            len(pixels),
            24,
        )
        + pixels
    )
    if position:
        data += struct.pack("<4sIIHH", b"SOPC", 16, 0, width, height)
    return (
        struct.pack("<4sHHIHH", b"RGCN", 0xFEFF, 257, 16 + len(data), 16, 1 + position)
        + data
    )


def test_low_nibble_first_and_tile_order():
    data = character(bytes.fromhex("21436587") * 8 + bytes([0xA9]) * 32, position=True)
    sheet = layout(data)
    assert sheet.size == (16, 8)
    pixels = to_pixels(data, sheet)
    assert pixels == (bytes(range(1, 9)) + bytes([9, 10]) * 4) * 8
    image = Image.frombytes("P", sheet.size, pixels)
    image.putpixel((11, 6), 15)
    expected = bytearray(data)
    expected[48 + 32 + 6 * 4 + 1] = 0xF9
    assert build_tiles(data, image) == expected
    image.putpixel((0, 0), 16)
    with pytest.raises(ValueError, match="0 to 15"):
        build_tiles(data, image)


def test_preview_preserves_duplicate_colors_and_checks_depth(tmp_path):
    palette = tmp_path / "test.lznclr"
    colors = struct.pack("<4H", 0x001F, 0x001F, 0x03E0, 0x7C00) + bytes(24)
    header = struct.pack("<4sHHIHH", b"RLCN", 0xFEFF, 256, 72, 16, 1)
    block = struct.pack("<4sIIIII", b"TTLP", 56, 3, 0, 32, 16)
    palette.write_bytes(compress(header + block + colors, LZ11))
    red = bytes([255, 0, 0])
    assert preview_palette(palette, 4) == red * 2 + bytes(
        [0, 255, 0, 0, 0, 255]
    ) + bytes(36)
    assert preview_palette(palette, 8) == bytes(i for i in range(256) for _ in range(3))


def test_eight_bit_raster_order():
    data = character(bytes(range(256)), fmt=4, height=2)
    sheet = layout(data)
    pixels = to_pixels(data, sheet)
    assert pixels[:16] == bytes(range(8)) + bytes(range(64, 72))
    assert pixels[128:136] == bytes(range(128, 136))
    assert build_tiles(data, Image.frombytes("P", sheet.size, pixels)) == data


@pytest.mark.parametrize("mapping", [0x100010, 0x200010])
def test_linear_layout_and_unused_tiles(mapping):
    data = character(
        bytes([0xAB]) * (17 * 32), width=65535, height=65535, mapping=mapping
    )
    sheet = layout(data)
    assert sheet.size == (128, 16)
    image = Image.frombytes("P", sheet.size, to_pixels(data, sheet))
    assert image.getpixel((7, 15)) == 10
    assert image.getpixel((8, 8)) == 0
    assert build_tiles(data, image) == data
    image.putpixel((8, 8), 3)
    with pytest.raises(ValueError, match="unused"):
        build_tiles(data, image)


@pytest.mark.parametrize("mode,size", [("RGB", (16, 8)), ("P", (8, 8)), ("L", (16, 8))])
def test_require_original_size_and_indexed_mode(mode, size):
    with pytest.raises(ValueError, match="indexed"):
        build_tiles(character(bytes(64)), Image.new(mode, size))


@pytest.mark.parametrize(
    "offset", [0, 4, 6, 8, 12, 14, 16, 20, 24, 26, 28, 32, 36, 40, 44, -16, -4]
)
def test_invalid_headers(offset):
    data = bytearray(character(bytes(64), position=True))
    data[offset] ^= 0x80
    with pytest.raises(ValueError):
        layout(data)


@pytest.mark.parametrize("size", [0, 1, 63, 65])
def test_reject_incomplete_tile_data(size):
    with pytest.raises(ValueError):
        layout(character(bytes(size)))


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_nested_export_and_compressed_replacement(tmp_path, mode):
    source = tmp_path / "source"
    dest = tmp_path / "tiles"
    folder = source / "game/sub"
    folder.mkdir(parents=True)
    binary = folder / "a%3F.lzncgr"
    data = character(bytes(range(64)))
    binary.write_bytes(compress(data, mode))
    export(source, dest)
    png = dest / "game/sub/a%3F.lzncgr.png"
    with pytest.raises(ValueError, match="overwrite"):
        export(source, dest)
    assert rebuild(binary.read_bytes(), png) == binary.read_bytes()

    with Image.open(png) as image:
        assert image.mode == "P"
        assert image.getpalette()[:6] == [0, 0, 0, 17, 17, 17]
        edited = image.copy()
    edited.putpixel((0, 0), 5)
    edited.save(png, bits=4)
    template = tmp_path / "sub.pac"
    template.write_bytes(pack_pac([("a?.lzncgr", binary.read_bytes())]))
    output = tmp_path / "out.pac"
    pack_directory(template, folder, output, raw_members=(png,))
    name, result = parse_pac(output.read_bytes())[0]
    assert name == "a?.lzncgr" and result[0] == mode
    assert decompress(result) == data[:48] + b"\x05" + data[49:]
