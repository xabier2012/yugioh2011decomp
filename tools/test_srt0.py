"""Synthetic BYYP SRT0 animation keys and compressed resource edits."""

import csv
import struct
import sys
from io import StringIO

import lz
import nsb
import pytest
import srt0
from test_teximage import dictionary


def animation():
    # Six frames. Step two ends with frame 5, step four stores 0, 4 and 5.
    track = struct.pack(
        "<10I",
        0x30000006,
        4096,
        0x20000006,
        32768,
        0x20000006,
        0x10000000,
        0x40000004,
        96,
        0x90000004,
        112,
    )
    return (
        struct.pack("<4sHH", b"M\0AT", 6, 1)
        + dictionary({b"Face,L": track}, 40)
        + struct.pack("<3I", 4096, 32768, 0x10000000)
        + struct.pack("<4i", -2147483648, -4096, 0, 2147483647)
        + struct.pack("<3hxx", -32768, -1, 32767)
    )


def rows(data):
    return list(csv.reader(StringIO(srt0.export_csv(data))))


def rebuild(data, table):
    stream = StringIO()
    csv.writer(stream).writerows(table)
    stream.seek(0)
    return srt0.build(data, stream)


def test_constants_copies_and_subsampled_translations():
    data = animation()
    header, *keys = rows(data)
    assert len(keys) == 10
    assert keys[0][:4] == ["Face,L", "scale_s", "constant", "32"]
    assert keys[1][5:] == ["8", "", ""]
    assert keys[2][5:] == ["", "0", "1"]
    assert [row[2] for row in keys[3:7]] == ["0", "2", "4", "5"]
    assert [row[2] for row in keys[7:]] == ["0", "4", "5"]
    assert keys[3][5] == "-524288"
    assert keys[7][3] == "16" and keys[7][5] == "-8"
    assert keys[8][5] == "-0.000244140625"
    assert rebuild(data, [header, *reversed(keys)]) == data
    keys[0][5] = "-12"
    keys[2][6:] = ["1", "0"]
    keys[5][5] = "0.0003662109375"  # 1.5 units rounds to 2.
    keys[-1][5] = "-0.25"
    want = bytearray(data)
    for pos in (32, 84):
        struct.pack_into("<i", want, pos, -49152)
    for pos in (48, 92):
        struct.pack_into("<hh", want, pos, 4096, 0)
    struct.pack_into("<i", want, 104, 2)
    struct.pack_into("<h", want, 116, -1024)
    assert rebuild(data, [header, *reversed(keys)]) == want


def test_full_rate_cli(tmp_path, monkeypatch):
    data = bytearray(animation()[:112])
    struct.pack_into("<I", data, 60, 0x10000006)
    data.extend(struct.pack("<6h", 1, 2, 3, 4, 5, 6))
    resource = nsb.Resource(".lznsbta", "Test", bytes(data))
    template = lz.compress(resource.encode(), lz.LZ11)
    source = tmp_path / "test.lznsbta"
    source.write_bytes(template)
    folder = tmp_path / "edits"
    nsb.export(source, folder)
    monkeypatch.setattr(sys, "argv", ["nsb.py", "transform-keys", str(folder)])
    nsb.main()
    assert nsb.rebuild(template, folder) == template
    path = folder / srt0.TABLE
    with path.open(newline="") as stream:
        header, *keys = csv.reader(stream)
    assert [k[2] for k in keys[-6:]] == list("012345")
    keys[-2][5] = "-1"
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows([header, *reversed(keys)])
    output = tmp_path / "out.lznsbta"
    monkeypatch.setattr(
        sys, "argv", ["nsb.py", "build", str(source), str(folder), str(output)]
    )
    nsb.main()
    assert nsb.parse(output.read_bytes()).payload == data[:120] + b"\0\xf0" + data[122:]
    assert (folder / "SRT0.bin").read_bytes() == data


@pytest.mark.parametrize(
    "offset,value,message",
    [
        (0, 1, "signature"),
        (4, 0, "frame count"),
        (6, 2, "flags"),
        (8, 2, "dictionary"),
        (28, 5, "limit"),
        (32, 1, "copy"),
        (47, 48, "rotation"),
        (55, 192, "step"),
        (56, 95, "range"),
        (60, 5, "limit"),
        (64, 113, "range"),
        (68, 1, "name"),
        (92, 1, "copy"),
        (119, 1, "padding"),
    ],
)
def test_invalid_layout(offset, value, message):
    data = bytearray(animation())
    data[offset] = value
    with pytest.raises(ValueError, match=message):
        srt0.curves(bytes(data))


@pytest.mark.parametrize("size", [0, 7, 8, 20, 84, 95, 99, 118, 119])
def test_truncated(size):
    with pytest.raises(ValueError):
        srt0.curves(animation()[:size])


@pytest.mark.parametrize(
    "row,column,value,message",
    [
        (1, 0, "Missing", "unknown"),
        (1, 1, "invalid", "unknown"),
        (-1, 2, "3", "unknown"),
        (1, 3, "16", "width"),
        (1, 4, "stale", "stale"),
        (1, 5, "524288", "32-bit"),
        (1, 6, "0", "blank"),
        (3, 5, "0", "blank"),
        (3, 7, "8", "16-bit"),
        (-1, 5, "-9", "16-bit"),
        (-1, 5, "NaN", "decimal"),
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
        rebuild(data[:112] + b"\1" + data[113:], table)
    with pytest.raises(ValueError, match="size"):
        srt0.curves(data + bytes(4))


def test_export_guards(tmp_path):
    with pytest.raises(ValueError, match="no texture transform animations"):
        srt0.export(tmp_path)
    for folder in (tmp_path / "a", tmp_path / "b"):
        folder.mkdir()
        (folder / "SRT0.bin").write_bytes(animation())
    (tmp_path / "b" / srt0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="overwrite"):
        srt0.export(tmp_path)
    assert not (tmp_path / "a" / srt0.TABLE).exists()
    assert (tmp_path / "b" / srt0.TABLE).read_text() == "edited"
    (tmp_path / "MDL0.bin").write_bytes(bytes(64))
    (tmp_path / srt0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="require an SRT0 animation"):
        nsb.edited_blocks(tmp_path, "MDL0.bin", False)
