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
    assert bgtiles.to_image(graphic().replace(b"BGDT", b"OBJD")) is None


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_combined_edits_in_any_order(tmp_path, mode):
    source = tmp_path / "source"
    source.mkdir()
    dest = tmp_path / "tiles"
    original = graphic()
    member = compress(original, mode)
    (source / "demo.lz5bg").write_bytes(member)
    bgtiles.export(source, dest)
    with pytest.raises(ValueError, match="overwrite"):
        bgtiles.export(source, dest)
    png = dest / "demo.lz5bg.png"
    assert bgtiles.rebuild(member, png) == member
    with Image.open(png) as picture:
        image = picture.copy()
    image.putpixel((0, 0), 19)
    image.save(png)
    palette = dest / "demo.lz5bg.csv"
    cells = dest / "demo.lz5bg.map.csv"
    palette.write_text(nclr.export_csv(original).replace("\n0,0,0,0\n", "\n0,31,0,0\n"))
    cells.write_text(
        bgmap.export_csv(original).replace("\n0,0,0,0,0,0\n", "\n0,0,1,1,0,1\n")
    )
    template = tmp_path / "template.pac"
    template.write_bytes(pack_pac([("demo.lz5bg", member)]))
    output = tmp_path / "out.pac"
    expected = bytearray(original)
    expected[28] = 31
    struct.pack_into("<H", expected, 16 + 76 + 28, 0x1401)
    expected[16 + 76 + 28 + 4] = 0x23
    for paths in itertools.permutations([png, palette, cells]):
        pack_directory(template, source, output, raw_members=paths)
        assert output.read_bytes() == pack_pac(
            [("demo.lz5bg", compress(bytes(expected), mode))]
        )
    assert decompress(member) == original
    with pytest.raises(ValueError, match="conflicting"):
        group_sources([png, dest / "demo.lz5bg.raw"])
