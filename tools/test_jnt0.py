"""Synthetic Nitro joint translation tracks and shared sample storage."""

import csv
import struct
import sys
from io import StringIO

import jnt0
import lz
import nsb
import pytest


def animation():
    # Two nodes share the X samples at frames 0, 4 and 5.
    return (
        struct.pack("<4sHHIIIHH", b"J\0AC", 6, 2, 0, 64, 64, 24, 44)
        + struct.pack("<IIIii", 0x3B70, 0xA0040000, 64, 4096, -4096)
        + struct.pack("<IIIii", 0x1003B70, 0xA0040000, 64, 123, 456)
        + struct.pack("<3hxx", -32768, 0, 32767)
    )


def rows(data):
    return list(csv.reader(StringIO(jnt0.export_csv(data))))


def rebuild(data, table):
    stream = StringIO()
    csv.writer(stream).writerows(table)
    stream.seek(0)
    return jnt0.build(data, stream)


def test_shared_samples_and_constants():
    data = animation()
    header, *keys = rows(data)
    assert len(keys) == 7
    assert keys[0][:3] == ["0.x|1.x", "0", "16"]
    assert keys[0][-1] == "-8"
    assert [row[1] for row in keys[:3]] == ["0", "4", "5"]
    assert keys[3][:3] == ["0.y", "constant", "32"]
    assert keys[3][-1] == "1"
    assert rebuild(data, [header, *reversed(keys)]) == data
    keys[1][-1] = "-0.25"
    keys[4][-1] = "0.0003662109375"
    want = bytearray(data)
    struct.pack_into("<h", want, 66, -1024)
    struct.pack_into("<i", want, 40, 2)
    assert rebuild(data, [header, *reversed(keys)]) == want


@pytest.mark.parametrize(
    "step,mode,frames", [(1, 0x60000, "012345"), (2, 0x40040000, "0245")]
)
def test_word_arrays(step, mode, frames):
    data = bytearray(animation()[:64])
    for offset in (28, 48):
        struct.pack_into("<I", data, offset, mode)
    data.extend(
        struct.pack("<ii", -2147483648, 2147483647) + bytes(4 * (len(frames) - 2))
    )
    assert next(iter(jnt0.translations(data))).step == step
    table = rows(data)
    assert [r[1] for r in table[1 : 1 + len(frames)]] == list(frames)
    assert table[1][-1] == "-524288"
    assert rebuild(data, table) == data


def test_protect_rotation_and_scale_storage():
    # One node with constant translation, pivot rotation and scale/inverse pairs.
    data = (
        struct.pack("<4sHHIIIHxx", b"J\0AC", 1, 1, 0, 68, 76, 24)
        + struct.pack("<I3iI", 0x3938, 0, 4096, -1, 0x8000)
        + struct.pack("<6i", *([4096] * 6))
        + struct.pack("<3Hxx", 0, 4096, 0)
    )
    table = rows(data)
    assert len(table) == 4
    table[1][-1] = "2"
    assert rebuild(data, table) == data[:28] + struct.pack("<i", 8192) + data[32:]
    with pytest.raises(ValueError, match="range"):
        jnt0.tracks(data[:40] + struct.pack("<I", 0x8001) + data[44:])


def test_cli_and_binary_round_trip(tmp_path, monkeypatch):
    folder = tmp_path / "edit"
    resource = nsb.Resource(".lznsbca", "Test", animation())
    template = lz.compress(resource.encode(), lz.LZ11)
    source = tmp_path / "test.lznsbca"
    source.write_bytes(template)
    nsb.export(source, folder)
    monkeypatch.setattr(sys, "argv", ["nsb.py", "joint-translations", str(folder)])
    nsb.main()
    assert nsb.rebuild(template, folder) == template
    path = folder / jnt0.TABLE
    with path.open(newline="") as stream:
        header, *keys = csv.reader(stream)
    keys[2][-1] = "0.5"
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows([header, *reversed(keys)])
    output = tmp_path / "edited.lznsbca"
    monkeypatch.setattr(
        sys, "argv", ["nsb.py", "build", str(source), str(folder), str(output)]
    )
    nsb.main()
    assert nsb.parse(output.read_bytes()).payload == animation()[:68] + b"\0\x08\0\0"
    assert (folder / "JNT0.bin").read_bytes() == animation()


@pytest.mark.parametrize(
    "offset,value,message",
    [
        (0, 1, "signature"),
        (4, 0, "counts"),
        (6, 0, "counts"),
        (8, 2, "flags"),
        (12, 72, "offsets"),
        (16, 68, "offset"),
        (20, 20, "padding"),
        (22, 40, "truncated"),
        (24, 1, "identity"),
        (24, 4, "flags"),
        (27, 1, "index"),
        (30, 5, "limit"),
        (31, 224, "step"),
        (32, 63, "offset"),
        (51, 128, "shared"),
        (52, 66, "range"),
        (71, 1, "padding"),
    ],
)
def test_invalid_layout(offset, value, message):
    data = bytearray(animation())
    data[offset] = value
    with pytest.raises(ValueError, match=message):
        jnt0.tracks(data)


@pytest.mark.parametrize("size", [0, 19, 20, 23, 45, 64, 69, 71])
def test_truncated(size):
    with pytest.raises(ValueError):
        jnt0.tracks(animation()[:size])


@pytest.mark.parametrize(
    "row,column,value,message",
    [
        (1, 0, "0.x", "unknown"),
        (1, 1, "2", "unknown"),
        (1, 2, "32", "width"),
        (1, 3, "bad", "stale"),
        (1, 4, "8", "16-bit"),
        (4, 4, "524288", "32-bit"),
        (4, 4, "NaN", "decimal"),
    ],
)
def test_invalid_key(row, column, value, message):
    table = rows(animation())
    table[row][column] = value
    with pytest.raises(ValueError, match=message):
        rebuild(animation(), table)


def test_bad_table_and_stale_source():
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
        rebuild(data[:64] + b"\1" + data[65:], table)


def test_export_guards_and_skipped_tracks(tmp_path):
    identity = struct.pack("<4sHHIIIHxxI", b"J\0AC", 1, 1, 0, 28, 28, 24, 0x3B7B)
    (tmp_path / "JNT0.bin").write_bytes(identity)
    with pytest.raises(ValueError, match="no stored"):
        jnt0.export(tmp_path)
    for folder in (tmp_path / "a", tmp_path / "b"):
        folder.mkdir()
        (folder / "JNT0.bin").write_bytes(animation())
    (tmp_path / "b" / jnt0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="overwrite"):
        jnt0.export(tmp_path)
    assert not (tmp_path / "a" / jnt0.TABLE).exists()
    assert (tmp_path / "b" / jnt0.TABLE).read_text() == "edited"
    (tmp_path / jnt0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="no stored"):
        nsb.edited_blocks(tmp_path, "JNT0.bin", False)
    (tmp_path / "a" / "MDL0.bin").write_bytes(bytes(64))
    (tmp_path / "a" / "JNT0.bin").unlink()
    (tmp_path / "a" / jnt0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="require a JNT0 animation"):
        nsb.edited_blocks(tmp_path / "a", "MDL0.bin", False)
