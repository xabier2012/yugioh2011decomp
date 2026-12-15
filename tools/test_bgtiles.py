"""Synthetic indexed sheets and independent edits within one NTBG member."""

import itertools
import struct

import bgmap
import bgtiles
import nclr
import pytest
from lz import LZ10, LZ11, compress, decompress
from pac import group_sources, pack_directory, pack_pac
from PIL import Image


def block(tag, payload):
    return struct.pack("<4sI", tag, len(payload) + 8) + payload


def graphic(depth=4, banks=b"\x01\x00\x01\x00", columns=2, rows=2):
    colors = struct.pack("<I", 32) + bytes(34) + b"\x1f\x00" + bytes(28)
    # Three stored tiles, four slots, one map cell plus alignment.
    tiles = bytes([0x21] * 96) if depth == 4 else bytes(range(32)) * 6
    header = struct.pack(
        "<BBHIHHHHI", int(depth == 8), 255, 2, 2, 1, 1, columns, rows, len(tiles)
    )
    payload = block(b"PALT", colors) + block(b"BGDT", header + b"\0\0\xaa\xbb" + tiles)
    if depth == 4 and banks is not None:
        payload += block(b"DFPL", struct.pack("<I", len(banks)) + banks)
    return (
        struct.pack(
            "<4sHHIHH",
            b"NTBG",
            0xFEFF,
            256,
            len(payload) + 16,
            16,
            2 + int(depth == 4 and banks is not None),
        )
        + payload
    )


def test_dfpl_selects_bank_per_stored_tile():
    data = graphic()
    image = bgtiles.to_image(data)
    assert image.mode == "P" and image.size == (16, 16)
    assert image.getpalette()[51:54] == [255, 0, 0]
    assert [image.getpixel(p) for p in [(0, 0), (1, 0), (8, 0), (1, 8), (8, 8)]] == [
        17,
        18,
        1,
        18,
        0,
    ]
    assert bgtiles.build_tiles(data, image) == data
    image.putpixel((1, 8), 31)
    expected = bytearray(data)
    expected[16 + 76 + 28 + 4 + 64] = 0xF1
    assert bgtiles.build_tiles(data, image) == expected


def test_direct_indices_and_trailing_rows():
    data = graphic(8, rows=4)
    image = bgtiles.to_image(data)
    assert image.size == (16, 32)
    assert image.getpixel((7, 11)) == 31
    assert bgtiles.build_tiles(data, image) == data
    image.putpixel((7, 11), 0)
    expected = bytearray(data)
    expected[16 + 76 + 28 + 4 + 128 + 31] = 0
    assert bgtiles.build_tiles(data, image) == expected
    image.putpixel((1, 31), 1)
    with pytest.raises(ValueError, match="unused"):
        bgtiles.build_tiles(data, image)


@pytest.mark.parametrize(
    "depth,index,reason", [(4, 0, "bank"), (4, 32, "color"), (8, 32, "color")]
)
def test_reject_out_of_range_indices(depth, index, reason):
    data = graphic(depth)
    image = bgtiles.to_image(data)
    image.putpixel((1, 1), index)
    with pytest.raises(ValueError, match=reason):
        bgtiles.build_tiles(data, image)


@pytest.mark.parametrize("banks", [None, bytes(8), b"\x02\0\0\0"])
def test_missing_or_invalid_bank_table(banks):
    with pytest.raises(ValueError, match="DFPL"):
        bgtiles.to_image(graphic(banks=banks))


def test_require_matching_dimensions_and_indexed_mode():
    with pytest.raises(ValueError, match="dimensions"):
        bgtiles.to_image(graphic(columns=1))
    with pytest.raises(ValueError, match="indexed"):
        bgtiles.build_tiles(graphic(), Image.new("RGB", (16, 16)))
    with pytest.raises(ValueError, match="OBJD"):
        bgtiles.to_image(graphic().replace(b"BGDT", b"OBJD"))


def bitmap(mode=0x10, columns=32, size=65536):
    # Odd color count followed by two bytes of alignment.
    palette = block(b"PALT", struct.pack("<I", 233) + bytes(466) + b"\xab\xcd")
    header = struct.pack("<BBHIHHHHI", mode, 1, 0, 0, 32, 32, columns, 32, size)
    pixels = bytes(i % 233 for i in range(size))
    payload = palette + block(b"BGDT", header + pixels)
    return (
        struct.pack("<4sHHIHH", b"NTBG", 0xFEFF, 256, len(payload) + 16, 16, 2)
        + payload
    )


def test_bitmap_scanlines_and_palette_bounds():
    data = bitmap()
    image = bgtiles.to_image(data)
    assert image.mode == "P" and image.size == (256, 256)
    assert image.tobytes() == data[524:]
    assert bgmap.export_csv(data) is None
    assert bgtiles.build_tiles(data, image) == data
    expected = bytearray(data)
    for x, y in ((8, 0), (0, 1), (255, 255)):
        image.putpixel((x, y), 232)
        expected[524 + y * 256 + x] = 232
    assert bgtiles.build_tiles(data, image) == expected
    image.putpixel((255, 255), 233)
    with pytest.raises(ValueError, match="PALT"):
        bgtiles.build_tiles(data, image)
    with pytest.raises(ValueError, match="indexed"):
        bgtiles.build_tiles(data, Image.new("P", (128, 512)))
    with pytest.raises(ValueError, match="indexed"):
        bgtiles.build_tiles(data, image.convert("RGB"))


@pytest.mark.parametrize("fields", [{"mode": 1}, {"columns": 16}, {"size": 32768}])
def test_reject_unknown_mapless_formats(fields):
    with pytest.raises(ValueError, match="mapless"):
        bgtiles.to_image(bitmap(**fields))


def test_bitmap_directory_export_and_palette_edit(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    data = bitmap()
    member = compress(data, LZ10)
    (source / "screen.lz5bg").write_bytes(member)
    dest = tmp_path / "png"
    bgtiles.export(source, dest)
    png = dest / "screen.lz5bg.png"
    assert bgtiles.rebuild(member, png) == member
    palette = dest / "screen.lz5bg.csv"
    palette.write_text(nclr.export_csv(data).replace("\n232,0,0,0\n", "\n232,0,0,1\n"))
    expected = bytearray(data)
    expected[28 + 232 * 2 + 1] = 4
    assert decompress(bgtiles.rebuild(member, png, palette=palette)) == expected
    with pytest.raises(ValueError, match="no background map"):
        bgtiles.rebuild(member, png, tile_map=palette)


def objects(depth=4):
    # Three references to two stored 16x16 objects. Keep the repeated offset.
    table = struct.pack("<III", 0, 0, depth)
    colors = block(b"PALT", struct.pack("<I", 32) + bytes(64))
    tiles = b"".join(
        bytes([i * 17 if depth == 4 else i]) * (8 * depth) for i in range(8)
    )
    header = struct.pack(
        "<BBHIHHIHHI",
        0x20 + (depth == 8),
        0x81,
        4,
        len(table),
        1,
        3,
        0,
        2,
        1,
        len(tiles),
    )
    payload = colors + block(b"OBJD", header + table + tiles)
    if depth == 4:
        payload += block(b"DFPL", struct.pack("<I", 8) + bytes(8))
    return (
        struct.pack(
            "<4sHHIHH", b"NTBG", 0xFEFF, 256, len(payload) + 16, 16, 2 + (depth == 4)
        )
        + payload
    )


@pytest.mark.parametrize("depth", [4, 8])
def test_object_tile_order_and_exact_pixel_edit(depth):
    data = objects(depth)
    image = bgtiles.to_image(data)
    assert image.size == (32, 16)
    assert [image.getpixel((x, y)) for y in (0, 8) for x in range(0, 32, 8)] == [
        0,
        1,
        4,
        5,
        2,
        3,
        6,
        7,
    ]
    assert bgtiles.build_tiles(data, image) == data
    image.putpixel((17, 9), 13)
    expected = bytearray(data)
    start = 16 + 76 + 32 + 12
    if depth == 4:
        expected[start + 6 * 32 + 4] = 0xD6
    else:
        expected[start + 6 * 64 + 9] = 13
    assert bgtiles.build_tiles(data, image) == expected


@pytest.mark.parametrize(
    "offset,value,reason",
    [
        (8, 0x22, "mode"),
        (9, 0x8C, "shape"),
        (10, 2, "table"),
        (12, 4, "table"),
        (24, 1, "tile"),
        (28, 1, "tile"),
    ],
)
def test_reject_bad_object_headers(offset, value, reason):
    data = bytearray(objects())
    data[16 + 76 + offset] = value
    with pytest.raises(ValueError, match=reason):
        bgtiles.to_image(bytes(data))


def test_export_objects_alongside_backgrounds(tmp_path):
    source, dest = tmp_path / "source", tmp_path / "tiles"
    source.mkdir()
    (source / "bg.lz5bg").write_bytes(compress(graphic(), LZ10))
    member = compress(objects(), LZ11)
    (source / "obj.lz5bg").write_bytes(member)
    bgtiles.export(source, dest)
    png = dest / "obj.lz5bg.png"
    assert (dest / "bg.lz5bg.png").exists() and not png.exists()
    bgtiles.export(source, dest, objects=True)
    assert bgtiles.rebuild(member, png) == member
    with pytest.raises(ValueError, match="overwrite"):
        bgtiles.export(source, dest, objects=True)
    palette = dest / "obj.lz5bg.csv"
    palette.write_text(
        nclr.export_csv(objects()).replace("\n0,0,0,0\n", "\n0,31,0,0\n")
    )
    expected = bytearray(objects())
    expected[28] = 31
    assert decompress(bgtiles.rebuild(member, png, palette=palette)) == expected
    with pytest.raises(ValueError, match="no background map"):
        bgtiles.rebuild(member, png, tile_map=palette)


@pytest.mark.parametrize("mode", [LZ10, LZ11, None])
def test_combined_edits_in_any_order(tmp_path, mode):
    source = tmp_path / "source"
    source.mkdir()
    dest = tmp_path / "tiles"
    original = graphic()
    name = "demo.lz5bg" if mode else "demo.5bg"
    member = compress(original, mode) if mode else original
    (source / name).write_bytes(member)
    bgtiles.export(source, dest)
    bgmap.export(source, dest)
    nclr.export(source, dest, palt=True)
    with pytest.raises(ValueError, match="overwrite"):
        bgtiles.export(source, dest)
    png = dest / (name + ".png")
    assert bgtiles.rebuild(member, png) == member
    with Image.open(png) as picture:
        image = picture.copy()
    image.putpixel((0, 0), 19)
    image.save(png)
    palette = dest / (name + ".csv")
    cells = dest / (name + ".map.csv")
    assert bgmap.rebuild(member, cells, palette) == member
    assert nclr.rebuild(member, palette) == member
    palette.write_text(nclr.export_csv(original).replace("\n0,0,0,0\n", "\n0,31,0,0\n"))
    cells.write_text(
        bgmap.export_csv(original).replace("\n0,0,0,0,0,0\n", "\n0,0,1,1,0,1\n")
    )
    template = tmp_path / "template.pac"
    template.write_bytes(pack_pac([(name, member)]))
    output = tmp_path / "out.pac"
    expected = bytearray(original)
    expected[28] = 31
    struct.pack_into("<H", expected, 16 + 76 + 28, 0x1401)
    expected[16 + 76 + 28 + 4] = 0x23
    for paths in itertools.permutations([png, palette, cells]):
        pack_directory(template, source, output, raw_members=paths)
        assert output.read_bytes() == pack_pac(
            [(name, compress(bytes(expected), mode) if mode else bytes(expected))]
        )
    assert (source / name).read_bytes() == member
    with pytest.raises(ValueError, match="conflicting" if mode else "requires an LZ"):
        group_sources([png, dest / (name + ".raw")])
