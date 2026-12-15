"""Synthetic NCLR blocks, including noncontiguous palette banks."""

import struct
from io import StringIO

import pytest
from lz import LZ10, LZ11, compress, decompress
from nclr import build_palette, color_offsets, export, export_csv
from pac import pack_directory, pack_pac, parse_pac


def palette(banks=(0, 8), fmt=3):
    width = 16 if fmt == 3 else 256
    colors = struct.pack("<4H", 31, 31 << 5, 31 << 10, 0x8000)
    colors += bytes(2 * width * (len(banks) if banks else 1) - len(colors))
    data = (
        struct.pack("<4sIIIII", b"TTLP", 24 + len(colors), fmt, 0, len(colors), 16)
        + colors
    )
    if banks:
        data += struct.pack(
            "<4sIHHI", b"PMCP", 16 + 2 * len(banks), len(banks), 0xBEEF, 8
        )
        data += struct.pack(f"<{len(banks)}H", *banks)
    return (
        struct.pack(
            "<4sHHIHH", b"RLCN", 0xFEFF, 256, 16 + len(data), 16, 2 if banks else 1
        )
        + data
    )


@pytest.mark.parametrize("banks,fmt", [(None, 4), ((0, 8), 3), ((3, 0), 4)])
def test_color_channels_and_unordered_rows(banks, fmt):
    data = palette(banks, fmt)
    lines = export_csv(data).splitlines(keepends=True)
    first = banks[0] if banks else 0
    assert lines[1:5] == [
        f"{first},0,31,0,0\n",
        f"{first},1,0,31,0\n",
        f"{first},2,0,0,31\n",
        f"{first},3,0,0,0\n",
    ]
    edited = lines[0] + "".join(reversed(lines[1:]))
    assert build_palette(data, StringIO(edited)) == data


def test_sparse_bank_edit_preserves_mapping_and_reserved_bit():
    data = palette()
    text = export_csv(data).replace("8,1,0,0,0\n", "8,1,1,2,3\n")
    text = text.replace("0,3,0,0,0\n", "0,3,31,31,31\n")
    expected = bytearray(data)
    struct.pack_into("<H", expected, 40 + 2 * 17, 1 + (2 << 5) + (3 << 10))
    struct.pack_into("<H", expected, 40 + 2 * 3, 0xFFFF)
    assert build_palette(data, StringIO(text)) == expected


@pytest.mark.parametrize(
    "change,reason",
    [
        ("", "missing"),
        ("0,0,1,2,3\n0,0,1,2,3\n", "duplicate"),
        ("4,0,1,2,3\n", "unknown"),
        ("0,16,1,2,3\n", "unknown"),
        ("0,0,-1,2,3\n", "channels"),
        ("0,0,1,32,3\n", "channels"),
        ("0,0,1,2,3.0\n", "line 2"),
        ("0,0,1\n", "columns"),
    ],
)
def test_invalid_csv(change, reason):
    data = palette()
    text = export_csv(data).replace("0,0,31,0,0\n", change)
    with pytest.raises(ValueError, match=reason):
        build_palette(data, StringIO(text))


@pytest.mark.parametrize(
    "offset", [0, 4, 6, 8, 12, 14, 16, 20, 24, 32, 36, 104, 108, 112, 116]
)
def test_bad_structure(offset):
    data = bytearray(palette())
    data[offset] ^= 0x80
    with pytest.raises(ValueError):
        color_offsets(data)


def test_duplicate_banks_and_truncation():
    with pytest.raises(ValueError, match="duplicate"):
        color_offsets(palette((0, 0)))
    for size in (0, 39, 103, 105, 121):
        truncated = bytearray(palette()[:size])
        if size >= 16:
            struct.pack_into("<I", truncated, 8, size)
        with pytest.raises(ValueError):
            color_offsets(truncated)


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_bulk_export_and_pac_rebuild(tmp_path, mode):
    source = tmp_path / "source"
    dest = tmp_path / "csv"
    folder = source / "game/sub"
    folder.mkdir(parents=True)
    binary = folder / "a%3F.lznclr"
    binary.write_bytes(compress(palette(), mode))
    export(source, dest)
    table = dest / "game/sub/a%3F.lznclr.csv"
    assert table.read_text() == export_csv(palette())
    with pytest.raises(ValueError, match="overwrite"):
        export(source, dest)

    template = tmp_path / "sub.pac"
    template.write_bytes(pack_pac([("a?.lznclr", binary.read_bytes())]))
    output = tmp_path / "out.pac"
    pack_directory(template, folder, output, raw_members=(table,))
    assert output.read_bytes() == template.read_bytes()
    table.write_text(table.read_text().replace("8,0,0,0,0\n", "8,0,31,0,0\n"))
    pack_directory(template, folder, output, raw_members=(table,))
    name, edited = parse_pac(output.read_bytes())[0]
    assert name == "a?.lznclr"
    assert edited[0] == mode
    assert decompress(edited)[72:74] == b"\x1f\0"
    with pytest.raises(ValueError, match="duplicate"):
        pack_directory(
            template, folder, output, raw_members=(table, table.with_suffix(".raw"))
        )
