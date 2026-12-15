"""Synthetic card thumbnails with one full header and two shortened records."""

import struct

import card_picture as cp
import lz
import pytest
from PIL import Image


def pair(raw):
    packed = [lz.compress(data, lz.LZ10) for data in raw]
    offsets = [0]
    for item in packed:
        offsets.append(offsets[-1] + len(item))
    return b"".join(packed), struct.pack("<4I", *offsets)


@pytest.fixture
def pictures(monkeypatch):
    monkeypatch.setattr(cp, "RECORD_COUNT", 3)
    header = struct.pack("<4sHHIHH", b"NTBG", 0xFEFF, 256, 1600, 16, 2)
    palette = struct.pack("<4sIIHH", b"PALT", 524, 256, 0, 31) + bytes(508)
    obj = struct.pack(
        "<4sIBBHIHHIHHII", b"OBJD", 1060, 0x21, 0x82, 4, 4, 1, 1, 0, 1, 1, 1024, 0
    )
    # First and last visible pixels lie four columns inside the 32x32 sheet.
    pixels = bytes(4) + b"\x01" + bytes(1014) + b"\x02" + bytes(4)
    return [
        header + palette + obj + pixels,
        header + obj + pixels,
        header + obj + bytes(1024),
    ]


def test_directory_round_trip_and_reindex(tmp_path, pictures):
    source, edits, output = tmp_path / "card", tmp_path / "edits", tmp_path / "built"
    source.mkdir()
    data, index = pair(pictures)
    (source / cp.DATA).write_bytes(data)
    (source / cp.INDEX).write_bytes(index)
    cp.export(source, edits)
    assert sorted(p.name for p in cp.sources(edits)) == [
        "0000.png",
        "0001.png",
        "0002.png",
        "palette.csv",
    ]
    with pytest.raises(ValueError, match="overwrite"):
        cp.export(source, edits)
    cp.build(source, output, cp.sources(edits))
    assert (output / cp.DATA).read_bytes() == data
    assert (output / cp.INDEX).read_bytes() == index
    with pytest.raises(ValueError, match="overwrite"):
        cp.build(source, source, cp.sources(edits))
    png = edits / "0001.png"
    with Image.open(png) as picture:
        assert picture.mode == "P" and picture.size == (24, 32)
        assert picture.getpalette()[3:6] == [255, 0, 0]
        assert picture.getpixel((0, 0)) == 1
        assert picture.getpixel((23, 31)) == 2
        image = picture.copy()
    # Make the second record larger while keeping the third one intact.
    image.putdata(bytes(range(256)) * 3)
    image.save(png, bits=8)
    palette = edits / cp.PALETTE
    palette.write_text(palette.read_text().replace("\n1,31,0,0\n", "\n1,0,31,0\n"))
    modified, table = cp.rebuild(data, index, [png, palette])
    old = cp.offsets(index, len(data))
    new = cp.offsets(table, len(modified))
    assert new[2] > old[2]
    assert modified[new[2] :] == data[old[2] :]
    expected = bytearray(pictures[0])
    expected[30:32] = b"\xe0\x03"
    assert lz.decompress(modified[: new[1]]) == expected
    raw = lz.decompress(modified[new[1] : new[2]])
    assert raw[:52] == pictures[1][:52]
    assert raw[52:56] == raw[-4:] == bytes(4)
    assert raw[52 + 64] == 4 and raw[-5] == 255
    assert (
        cp.to_image(list(cp.records(modified, table))[1][2]).tobytes()
        == image.tobytes()
    )
    only_png, only_table = cp.rebuild(data, index, [png])
    first = cp.offsets(only_table, len(only_png))[1]
    assert only_png[:first] == data[: old[1]]


@pytest.mark.parametrize(
    "index",
    [
        b"",
        struct.pack("<4I", 1, 2, 3, 4),
        struct.pack("<4I", 0, 2, 2, 4),
        struct.pack("<4I", 0, 3, 2, 4),
        struct.pack("<4I", 0, 1, 2, 5),
    ],
)
def test_bad_offsets(pictures, index):
    with pytest.raises(ValueError, match="picture"):
        cp.offsets(index, 4)


def test_invalid_records(pictures):
    data, index = pair(pictures)
    with pytest.raises(ValueError, match="LZ10"):
        list(cp.records(b"\x11" + data[1:], index))
    pictures[1] = pictures[1].replace(b"OBJD", b"BGDT")
    with pytest.raises(ValueError, match="picture 1"):
        list(cp.records(*pair(pictures)))
    pictures[1] = pictures[0]
    with pytest.raises(ValueError, match="LZ10"):
        list(cp.records(*pair(pictures)))


@pytest.mark.parametrize("mode,size", [("RGB", (24, 32)), ("P", (32, 32))])
def test_bad_image(tmp_path, pictures, mode, size):
    png = tmp_path / "0001.png"
    Image.new(mode, size).save(png)
    with pytest.raises(ValueError, match="24x32 indexed"):
        cp.rebuild(*pair(pictures), [png])


def test_reject_bad_inputs(tmp_path, pictures):
    with pytest.raises(ValueError, match="no picture"):
        cp.sources(tmp_path)
    for name in ("0003.png", "1.png", "other.csv"):
        with pytest.raises(ValueError, match="unknown"):
            cp.inputs([tmp_path / name])
    with pytest.raises(ValueError, match="duplicate"):
        cp.inputs([tmp_path / "0000.png"] * 2)
    with pytest.raises(ValueError, match="margins"):
        cp.to_image(pictures[0][:-1] + b"\x01")
