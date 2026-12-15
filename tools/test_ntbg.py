"""Synthetic NTBG and NTTX palettes, padding and block boundaries."""

import struct
from io import StringIO

import pytest
from lz import LZ10, LZ11, compress, decompress
from nclr import build_palette, export, export_csv
from ntbg import blocks, color_offsets
from pac import pack_directory, pack_pac, parse_pac


def block(tag, payload):
    return struct.pack("<4sI", tag, len(payload) + 8) + payload


def standalone(count):
    payload = block(b"PALT", struct.pack("<I", count) + b"\x1f\x80" * count)
    return (
        struct.pack("<4sHHIHH", b"NTPL", 0xFEFF, 256, 16 + len(payload), 16, 1)
        + payload
    )


@pytest.mark.parametrize("count", [16, 256])
def test_standalone_palette(tmp_path, count):
    source = tmp_path / "source"
    dest = tmp_path / "tables"
    data = standalone(count)
    for folder in ("first", "second"):
        (source / folder).mkdir(parents=True)
        (source / folder / "same.5pl").write_bytes(data)
    export(source, dest, palt=True)
    template = tmp_path / "template.pac"
    template.write_bytes(pack_pac([("same.5pl", data)]))
    first = dest / "first/same.5pl.csv"
    first.write_text(first.read_text().replace("\n0,31,0,0\n", "\n0,0,0,0\n"))
    for folder in ("first", "second"):
        output = tmp_path / (folder + ".pac")
        table = dest / folder / "same.5pl.csv"
        pack_directory(template, source / folder, output, raw_members=(table,))
        expected = data[:28] + b"\0" + data[29:] if folder == "first" else data
        assert parse_pac(output.read_bytes()) == [("same.5pl", expected)]


@pytest.mark.parametrize("count", [0, 2, 14, 18, 258])
def test_unsupported_standalone_size(count):
    with pytest.raises(ValueError, match="NTPL colors"):
        color_offsets(standalone(count))


def test_standalone_palette_requires_a_single_palt():
    with pytest.raises(ValueError, match="block count"):
        blocks(graphic().replace(b"NTBG", b"NTPL"))
    with pytest.raises(ValueError, match="unexpected"):
        blocks(standalone(16).replace(b"PALT", b"BGDT"))


def graphic(tag=b"BGDT", dfpl=False, odd=False):
    magic = b"NTTX" if tag == b"IMGE" else b"NTBG"
    # Set bit 15 and the padding to nonzero values to detect unwanted edits.
    colors = struct.pack("<I4H", 3 if odd else 4, 31, 31 << 5, 0xFC00, 0xCAFE)
    payload = block(b"PALT", colors) + block(tag, bytes(24))
    if dfpl:
        payload += block(b"DFPL", struct.pack("<II", 4, 1))
    return (
        struct.pack("<4sHHIHH", magic, 0xFEFF, 256, 16 + len(payload), 16, 2 + dfpl)
        + payload
    )


@pytest.mark.parametrize(
    "tag,dfpl",
    [
        (b"BGDT", False),
        (b"BGDT", True),
        (b"OBJD", False),
        (b"OBJD", True),
        (b"IMGE", False),
    ],
)
def test_preserve_non_palette_blocks_and_reordered_rows(tag, dfpl):
    data = graphic(tag, dfpl)
    assert blocks(data)[tag] == (44, 24)
    assert color_offsets(data) == {(0,): 28, (1,): 30, (2,): 32, (3,): 34}
    lines = export_csv(data).splitlines(keepends=True)
    assert lines[:4] == [
        "index,red,green,blue\n",
        "0,31,0,0\n",
        "1,0,31,0\n",
        "2,0,0,31\n",
    ]
    assert (
        build_palette(data, StringIO(lines[0] + "".join(reversed(lines[1:])))) == data
    )


def test_odd_count_excludes_padding_and_preserves_high_bit():
    data = graphic(odd=True)
    text = export_csv(data)
    assert len(text.splitlines()) == 4
    result = build_palette(data, StringIO(text.replace("2,0,0,31", "2,1,2,3")))
    assert result == data[:32] + struct.pack("<H", 0x8000 + 1 + 64 + 3072) + data[34:]
    with pytest.raises(ValueError, match="unknown"):
        build_palette(data, StringIO(text + "3,0,0,0\n"))


@pytest.mark.parametrize("offset", [0, 4, 6, 8, 12, 14, 16, 20, 24, 36, 40, 68, 72])
def test_bad_structure(offset):
    data = bytearray(graphic(dfpl=True))
    data[offset] ^= 0x80
    with pytest.raises(ValueError):
        color_offsets(data)


def test_wrong_graphics_tag_and_extra_bytes():
    with pytest.raises(ValueError, match="unexpected"):
        blocks(graphic().replace(b"BGDT", b"IMGE"))
    with pytest.raises(ValueError, match="block count"):
        blocks(graphic(b"IMGE", True))
    data = bytearray(graphic() + bytes(4))
    struct.pack_into("<I", data, 8, len(data))
    with pytest.raises(ValueError, match="trailing"):
        blocks(data)
    with pytest.raises(ValueError, match="truncated"):
        blocks(b"NTBG")


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_directory_export_and_pack_separate_formats(tmp_path, mode):
    source = tmp_path / "source"
    dest = tmp_path / "csv"
    folder = source / "game/sub"
    folder.mkdir(parents=True)
    bg = compress(graphic(b"OBJD", True, True), mode)
    tx = compress(graphic(b"IMGE"), mode)
    (folder / "a.lz5bg").write_bytes(bg)
    (folder / "b.lz5tx").write_bytes(tx)
    (folder / "c.lznclr").write_bytes(b"untouched")
    export(source, dest, palt=True)
    a = dest / "game/sub/a.lz5bg.csv"
    b = dest / "game/sub/b.lz5tx.csv"
    assert set(dest.rglob("*.csv")) == {a, b}
    with pytest.raises(ValueError, match="overwrite"):
        export(source, dest, palt=True)
    template = tmp_path / "template.pac"
    template.write_bytes(pack_pac([("a.lz5bg", bg), ("b.lz5tx", tx)]))
    output = tmp_path / "out.pac"
    pack_directory(template, folder, output, raw_members=(b, a))
    assert output.read_bytes() == template.read_bytes()
    b.write_text(b.read_text().replace("0,31,0,0", "0,0,0,0"))
    pack_directory(template, folder, output, raw_members=(b,))
    members = dict(parse_pac(output.read_bytes()))
    assert members["a.lz5bg"] == bg
    assert decompress(members["b.lz5tx"])[28:30] == bytes(2)
