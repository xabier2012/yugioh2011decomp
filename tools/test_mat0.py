"""Synthetic MAT0 animations with inline colors and sampled channels."""

import csv
import struct
import sys
from io import StringIO

import lz
import mat0
import nsb
import pytest
from test_teximage import dictionary


def animation():
    # Seven frames. A dense RGB curve followed by alpha at frames 0, 4, 5, 6.
    base = 0x20070000
    tracks = {
        b"Face,L": struct.pack("<5I", 0x70068, base | 31, base, base, base | 20),
        b"Body": struct.pack("<5I", base | 0x7FFF, base, base, base, 0x80040076),
    }
    return (
        struct.pack("<4sHH", b"M\0AM", 7, 1)
        + dictionary(tracks, 20)
        + struct.pack("<7H", 0x7C1F, 2, 3, 4, 5, 6, 7)
        + bytes([0, 31, 12, 8, 0, 0])
    )


def rows(data):
    return list(csv.reader(StringIO(mat0.export_csv(data))))


def rebuild(data, table):
    stream = StringIO()
    csv.writer(stream).writerows(table)
    stream.seek(0)
    return mat0.build(data, stream)


def test_constants_and_sparse_tail():
    data = animation()
    header, *keys = rows(data)
    assert len(keys) == 19
    assert keys[0][:3] == ["Face,L", "diffuse", "0"]
    assert keys[0][4:] == ["31", "0", "31", ""]
    assert keys[10][2:] == ["constant", keys[0][3], "", "", "", "20"]
    assert [row[2] for row in keys[-4:]] == ["0", "4", "5", "6"]
    assert rebuild(data, [header, *reversed(keys)]) == data
    keys[0][4:7] = ["1", "2", "3"]
    keys[10][-1] = "13"
    keys[11][4:7] = ["0", "31", "0"]
    keys[-2][-1] = "27"
    want = bytearray(data)
    # First descriptor starts at 8 + 20 + 4. Only low halfwords change.
    struct.pack_into("<H", want, 48, 13)
    struct.pack_into("<H", want, 52, 31 << 5)
    struct.pack_into("<H", want, 104, 1 | (2 << 5) | (3 << 10))
    want[120] = 27
    assert rebuild(data, [header, *reversed(keys)]) == want


def test_dense_alpha_cli(tmp_path, monkeypatch):
    data = bytearray(animation()[:118])
    struct.pack_into("<I", data, 68, 0x70076)
    data.extend([1, 2, 3, 4, 5, 6, 7, 0, 0, 0])
    resource = nsb.Resource(".lznsbma", "Test", bytes(data))
    template = lz.compress(resource.encode(), lz.LZ11)
    source = tmp_path / "test.lznsbma"
    source.write_bytes(template)
    folder = tmp_path / "animation"
    nsb.export(source, folder)
    monkeypatch.setattr(sys, "argv", ["nsb.py", "material-keys", str(folder)])
    nsb.main()
    path = folder / mat0.TABLE
    assert nsb.rebuild(template, folder) == template
    with path.open(newline="") as stream:
        header, *keys = csv.reader(stream)
    assert [k[2] for k in keys[-7:]] == list("0123456")
    keys[-6][-1] = "0"
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows([header, *reversed(keys)])
    output = tmp_path / "out.lznsbma"
    monkeypatch.setattr(
        sys, "argv", ["nsb.py", "build", str(source), str(folder), str(output)]
    )
    nsb.main()
    assert nsb.parse(output.read_bytes()).payload == data[:119] + b"\0" + data[120:]
    assert (folder / "MAT0.bin").read_bytes() == data


@pytest.mark.parametrize(
    "offset,value,message",
    [
        (0, 1, "signature"),
        (4, 0, "frame count"),
        (6, 2, "flags"),
        (8, 2, "dictionary"),
        (32, 102, "sample range"),
        (35, 128, "sampling"),
        (37, 128, "constant"),
        (48, 32, "constant"),
        (68, 117, "sample range"),
        (70, 5, "sampling"),
        (71, 64, "sampling"),
        (72, 1, "name"),
        (105, 128, "value"),
        (118, 32, "value"),
        (123, 1, "padding"),
    ],
)
def test_invalid_layout(offset, value, message):
    data = bytearray(animation())
    data[offset] = value
    with pytest.raises(ValueError, match=message):
        mat0.export_csv(bytes(data))


@pytest.mark.parametrize("size", [0, 7, 8, 20, 100, 116, 121, 122, 123])
def test_truncated(size):
    with pytest.raises(ValueError):
        mat0.samples(animation()[:size])


@pytest.mark.parametrize(
    "row,column,value,message",
    [
        (1, 0, "Missing", "unknown"),
        (1, 1, "invalid", "unknown"),
        (-1, 2, "3", "unknown"),
        (1, 3, "stale", "stale"),
        (1, 4, "-1", "0..31"),
        (1, 6, "32", "0..31"),
        (1, 7, "0", "blank"),
        (-1, 4, "0", "blank"),
        (-1, 7, "32", "0..31"),
        (-1, 7, "", "invalid literal"),
    ],
)
def test_bad_keys(row, column, value, message):
    table = rows(animation())
    table[row][column] = value
    with pytest.raises(ValueError, match=message):
        rebuild(animation(), table)


def test_shape_and_stale_source():
    data = animation()
    table = rows(data)
    for bad, message in [
        (table[1:], "header"),
        (table[:-1], "missing"),
        (table + table[1:2], "duplicate"),
        (table + [table[1][:-1]], "columns"),
    ]:
        with pytest.raises(ValueError, match=message):
            rebuild(data, bad)
    with pytest.raises(ValueError, match="stale"):
        rebuild(data[:118] + b"\1" + data[119:], table)


def test_export_guards(tmp_path):
    with pytest.raises(ValueError, match="no material animations"):
        mat0.export(tmp_path)
    for folder in (tmp_path / "a", tmp_path / "b"):
        folder.mkdir()
        (folder / "MAT0.bin").write_bytes(animation())
    (tmp_path / "b" / mat0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="overwrite"):
        mat0.export(tmp_path)
    assert not (tmp_path / "a" / mat0.TABLE).exists()
    assert (tmp_path / "b" / mat0.TABLE).read_text() == "edited"
    (tmp_path / "MDL0.bin").write_bytes(bytes(64))
    (tmp_path / mat0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="require a MAT0 animation"):
        nsb.edited_blocks(tmp_path, "MDL0.bin", False)
