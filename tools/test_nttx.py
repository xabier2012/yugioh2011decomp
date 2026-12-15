"""Synthetic NTTX textures and combined PAC replacements."""

import struct

import nclr
import nttx
import pytest
from lz import LZ10, LZ11, compress, decompress
from pac import group_sources, pack_directory, pack_pac
from PIL import Image


def block(tag, payload):
    return struct.pack("<4sI", tag, len(payload) + 8) + payload


def texture(mode, colors=None):
    if colors is None:
        colors = 32 if mode == 1 else 16
    palette = struct.pack("<I", colors) + b"\x00\x00\x1f\x00" + bytes(2 * (colors - 2))
    if mode == 1:
        pixels = bytes(range(256))
    elif mode == 3:
        pixels = b"\x21\x43" * 64
    elif mode == 4:
        pixels = bytes(range(16)) * 16
    else:
        pixels = bytes(96)
    header = struct.pack("<BBBBHHI", mode, 1, 1, 0xFF, 16, 16, len(pixels))
    payload = block(b"PALT", palette) + block(b"IMGE", header + pixels)
    return (
        struct.pack("<4sHHIHH", b"NTTX", 0xFEFF, 256, len(payload) + 16, 16, 2)
        + payload
    )


@pytest.mark.parametrize("mode", [1, 3, 4])
def test_pixel_order_and_exact_edits(mode):
    data = texture(mode)
    image = nttx.to_image(data)
    assert image.mode == "P" and image.size == (16, 16)
    assert nttx.build_pixels(data, image) == data
    expected = bytearray(data)
    if mode == 1:
        assert image.tobytes() == bytes(range(256))
        assert image.getpalette()[3:6] == image.getpalette()[99:102] == [255, 0, 0]
        assert image.info["transparency"][1::32] == bytes(
            [0, 36, 72, 109, 145, 182, 218, 255]
        )
        image.putpixel((1, 0), 225)
        expected[-255] = 225
    elif mode == 3:
        assert image.tobytes()[:4] == bytes([1, 2, 3, 4])
        image.putpixel((3, 1), 15)
        expected[-128 + 9] = 0xF3
    else:
        image.putpixel((3, 1), 15)
        expected[-256 + 19] = 15
    assert nttx.build_pixels(data, image) == expected


@pytest.mark.parametrize("mode", [3, 4])
def test_indices_require_existing_palette_entries(mode):
    data = texture(mode)
    image = nttx.to_image(data)
    image.putpixel((0, 0), 16)
    with pytest.raises(ValueError, match="missing PALT"):
        nttx.build_pixels(data, image)
    with pytest.raises(ValueError, match="indexed"):
        nttx.build_pixels(data, image.convert("RGB"))
    with pytest.raises(ValueError, match="indexed"):
        nttx.build_pixels(data, Image.new("P", (8, 32)))


@pytest.mark.parametrize("mode,colors", [(1, 16), (3, 32), (4, 258)])
def test_wrong_color_count(mode, colors):
    with pytest.raises(ValueError, match="PALT size"):
        nttx.to_image(texture(mode, colors))


@pytest.mark.parametrize(
    "field,value,reason",
    [(0, 6, "format"), (1, 8, "dimensions"), (6, 8, "dimensions"), (8, 4, "size")],
)
def test_bad_header(field, value, reason):
    data = bytearray(texture(3))
    data[16 + 44 + 8 + field] = value
    with pytest.raises(ValueError, match=reason):
        nttx.to_image(bytes(data))


@pytest.mark.parametrize("compression", [LZ10, LZ11])
def test_png_alpha_palette_and_pac(tmp_path, compression):
    source, dest = tmp_path / "source", tmp_path / "tiles"
    source.mkdir()
    data = texture(1)
    member = compress(data, compression)
    (source / "digit.lz5tx").write_bytes(member)
    other = source / "block.lz5tx"
    other.write_bytes(compress(texture(5), compression))
    nttx.export(source, dest)
    png = dest / "digit.lz5tx.png"
    assert list(dest.iterdir()) == [png]
    with pytest.raises(ValueError, match="overwrite"):
        nttx.export(source, dest)
    with pytest.raises(ValueError, match="4x4"):
        nttx.export(other, dest / "block.png")
    assert nttx.rebuild(member, png) == member
    with Image.open(png) as picture:
        assert picture.info["transparency"] == nttx.to_image(data).info["transparency"]
        edited = picture.copy()
    edited.putpixel((1, 0), 225)
    edited.save(png, bits=8)
    palette = dest / "digit.lz5tx.csv"
    palette.write_text(nclr.export_csv(data).replace("\n1,31,0,0\n", "\n1,0,31,0\n"))
    expected = bytearray(data)
    expected[30:32] = b"\xe0\x03"
    expected[-255] = 225
    template = tmp_path / "template.pac"
    template.write_bytes(pack_pac([("digit.lz5tx", member)]))
    output = tmp_path / "out.pac"
    for paths in ((png, palette), (palette, png)):
        pack_directory(template, source, output, raw_members=paths)
        assert output.read_bytes() == pack_pac(
            [("digit.lz5tx", compress(bytes(expected), compression))]
        )
    assert decompress(member) == data
    for conflict in (png, dest / "digit.lz5tx.raw"):
        with pytest.raises(ValueError, match="conflicting"):
            group_sources([png, conflict])
