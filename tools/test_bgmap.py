"""Synthetic NTBG maps with padding, combined edits and immutable tile data."""

import struct
from io import StringIO

import bgmap
import nclr
import pytest
from lz import LZ10, LZ11, compress, decompress
from pac import group_sources, pack_directory, pack_pac, parse_pac


def block(tag, payload):
    return struct.pack("<4sI", tag, len(payload) + 8) + payload


def graphic(mode=0, mapped=True):
    colors = block(b"PALT", struct.pack("<I", 32) + bytes(64))
    tiles = bytes(4 * (32 if mode == 0 else 64))
    words = struct.pack("<3H", 1, 0x402, 0x1803 if mode == 0 else 0x803)
    header = struct.pack(
        "<BBHIHHHHI", mode, 255, 2, 6 if mapped else 0, 3, 1, 4, 1, len(tiles)
    )
    payload = colors + block(
        b"BGDT", header + (words + b"\xab\xcd" if mapped else b"") + tiles
    )
    return (
        struct.pack("<4sHHIHH", b"NTBG", 0xFEFF, 256, len(payload) + 16, 16, 2)
        + payload
    )


def test_reorder_and_repack_one_cell():
    data = graphic()
    lines = bgmap.export_csv(data).splitlines(keepends=True)
    assert lines == [
        "x,y,tile,hflip,vflip,bank\n",
        "0,0,1,0,0,0\n",
        "1,0,2,1,0,0\n",
        "2,0,3,0,1,1\n",
    ]
    text = lines[0] + "".join(reversed(lines[1:]))
    assert bgmap.build_map(data, StringIO(text)) == data
    text = text.replace("1,0,2,1,0,0", "1,0,0,1,1,1")
    expected = bytearray(data)
    struct.pack_into("<H", expected, 16 + 76 + 28 + 2, 0x1C00)
    assert bgmap.build_map(data, StringIO(text)) == expected


@pytest.mark.parametrize(
    "row,reason",
    [
        ("", "missing"),
        ("0,0,2,0,0,0\n", "duplicate"),
        ("3,0,0,0,0,0\n", "coordinates"),
        ("2,-1,0,0,0,0\n", "coordinates"),
        ("2,0,4,0,0,0\n", "tile"),
        ("2,0,1,2,0,0\n", "flip"),
        ("2,0,1,0,-1,0\n", "flip"),
        ("2,0,1,0,0,2\n", "bank"),
        ("2,0,1,0,0\n", "columns"),
    ],
)
def test_invalid_cells(row, reason):
    data = graphic()
    text = bgmap.export_csv(data).replace("2,0,3,0,1,1\n", row)
    with pytest.raises(ValueError, match=reason):
        bgmap.build_map(data, StringIO(text))


def test_eight_bit_map_only_uses_bank_zero():
    data = graphic(1)
    text = bgmap.export_csv(data)
    assert bgmap.build_map(data, StringIO(text)) == data
    with pytest.raises(ValueError, match="bank"):
        bgmap.build_map(data, StringIO(text.replace("2,0,3,0,1,0", "2,0,3,0,1,1")))


@pytest.mark.parametrize("offset", [8, 10, 12, 16, 18, 24, 29])
def test_malformed_header_or_tile_reference(offset):
    data = bytearray(graphic())
    data[16 + 76 + offset] ^= 0x80
    with pytest.raises(ValueError):
        bgmap.export_csv(data)


def test_directory_skips_objects_and_empty_maps(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    dest = tmp_path / "maps"
    for name, data in [
        ("mapped", graphic()),
        ("objects", graphic().replace(b"BGDT", b"OBJD")),
        ("empty", graphic(mapped=False)),
    ]:
        (root / f"{name}.lz5bg").write_bytes(compress(data, LZ10))
    bgmap.export(root, dest)
    assert list(dest.iterdir()) == [dest / "mapped.lz5bg.map.csv"]
    with pytest.raises(ValueError, match="overwrite"):
        bgmap.export(root, dest)
    with pytest.raises(ValueError, match="no background map"):
        bgmap.build_map(graphic(mapped=False), StringIO())


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_map_and_palette_compose_in_either_order(tmp_path, mode):
    data = graphic()
    template = tmp_path / "source.pac"
    output = tmp_path / "output.pac"
    template.write_bytes(pack_pac([("a.lz5bg", compress(data, mode))]))
    palette = tmp_path / "a.lz5bg.csv"
    cells = tmp_path / "a.lz5bg.map.csv"
    palette.write_text(nclr.export_csv(data).replace("\n0,0,0,0\n", "\n0,31,0,0\n"))
    cells.write_text(bgmap.export_csv(data).replace("0,0,1,0,0,0", "0,0,3,1,0,0"))
    expected = bytearray(data)
    expected[28] = 31
    struct.pack_into("<H", expected, 16 + 76 + 28, 0x403)
    for paths in [(palette, cells), (cells, palette)]:
        pack_directory(template, tmp_path, output, raw_members=paths)
        _, blob = parse_pac(output.read_bytes())[0]
        assert blob[0] == mode and decompress(blob) == expected
    for paths in [(cells, cells), (palette, cells, tmp_path / "a.lz5bg.raw")]:
        with pytest.raises(ValueError, match="conflicting"):
            group_sources(paths)
