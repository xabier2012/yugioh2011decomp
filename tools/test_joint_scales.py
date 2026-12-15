"""Synthetic JNT0 scale pairs, shared arrays and combined channel edits."""

import csv
import struct
import sys
from io import StringIO

import jnt0
import lz
import nsb
import pytest


def animation(mode=0xA0040000, samples=None):
    # Three inline translations, no rotation, shared X/Y scale and constant Z.
    if samples is None:
        samples = struct.pack("<6h", 0, 0, 4096, 4096, 8192, 2048)
    return (
        struct.pack("<4sHHIIIHxx", b"J\0AC", 6, 1, 0, 64, 64, 24)
        + struct.pack("<I3i", 0x2078, 4096, 0, -1)
        + struct.pack("<4I", mode, 64, mode, 64)
        + struct.pack("<ii", -4096, -4095)
        + samples
    )


def rows(data):
    return list(csv.reader(StringIO(jnt0.export_csv(data, "scale"))))


def rebuild(data, table):
    stream = StringIO()
    csv.writer(stream).writerows(table)
    stream.seek(0)
    return jnt0.build(data, stream, "scale")


def test_shared_pairs_and_independent_inverse():
    data = animation()
    header, *keys = rows(data)
    assert header == ["targets", "frame", "bits", "source_sha256", "scale", "inverse"]
    assert [row[1] for row in keys] == ["0", "4", "5", "constant"]
    assert keys[0][:3] == ["0.x|0.y", "0", "16"]
    assert keys[0][-2:] == ["0", "0"]
    assert keys[2][-2:] == ["2", "0.5"]
    assert keys[3][-2:] == ["-1", "-0.999755859375"]
    assert rebuild(data, [header, *reversed(keys)]) == data
    keys[1][-1] = "-8"
    keys[3][-2] = "2"
    want = bytearray(data)
    struct.pack_into("<h", want, 70, -32768)
    struct.pack_into("<i", want, 56, 8192)
    assert rebuild(data, [header, *reversed(keys)]) == want


def test_word_pairs():
    data = animation(0x60000, struct.pack("<ii", -2147483648, 2147483647) + bytes(40))
    table = rows(data)
    assert [r[1] for r in table[1:-1]] == list("012345")
    assert table[1][-2:] == ["-524288", "524287.999755859375"]
    assert rebuild(data, table) == data
    table[6][-2:] = ["-1.5", "0.5"]
    assert rebuild(data, table) == data[:-8] + struct.pack("<ii", -6144, 2048)


@pytest.mark.parametrize(
    "row,column,value,message",
    [
        (1, 0, "0.x", "unknown"),
        (1, 1, "1", "unknown"),
        (1, 2, "32", "width"),
        (1, 3, "bad", "stale"),
        (1, 4, "8", "16-bit"),
        (1, 5, "-8.01", "16-bit"),
        (4, 4, "-524289", "32-bit"),
        (4, 5, "524288", "32-bit"),
        (4, 5, "NaN", "decimal"),
    ],
)
def test_invalid_key(row, column, value, message):
    table = rows(animation())
    table[row][column] = value
    with pytest.raises(ValueError, match=message):
        rebuild(animation(), table)


def test_invalid_table():
    data = animation()
    table = rows(data)
    for bad, message in [
        (table[1:], "header"),
        (table[:-1], "missing"),
        (table + table[1:2], "duplicate"),
        (table[:1] + [table[1][:-1]], "columns"),
    ]:
        with pytest.raises(ValueError, match=message):
            rebuild(data, bad)
    with pytest.raises(ValueError, match="stale"):
        rebuild(data[:28] + b"\1" + data[29:], table)


def test_cli_combines_edits_from_one_source(tmp_path, monkeypatch):
    folder = tmp_path / "edit"
    resource = nsb.Resource(".lznsbca", "Test", animation())
    template = lz.compress(resource.encode(), lz.LZ11)
    source = tmp_path / "test.lznsbca"
    source.write_bytes(template)
    nsb.export(source, folder)
    for command in ("joint-translations", "joint-scales"):
        monkeypatch.setattr(sys, "argv", ["nsb.py", command, str(folder)])
        nsb.main()
    assert nsb.rebuild(template, folder) == template
    for name in (jnt0.TABLE, jnt0.SCALE_TABLE):
        path = folder / name
        with path.open(newline="") as stream:
            header, *keys = csv.reader(stream)
        keys[0][-1] = "-0.5"
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            csv.writer(stream).writerows([header, *reversed(keys)])
    want = bytearray(animation())
    struct.pack_into("<i", want, 28, -2048)
    struct.pack_into("<h", want, 66, -2048)
    assert nsb.parse(nsb.rebuild(template, folder)).payload == want
    assert (folder / "JNT0.bin").read_bytes() == animation()
    with pytest.raises(ValueError, match="overwrite"):
        jnt0.export(folder, "scale")
    (folder / jnt0.TABLE).unlink()
    want[28:32] = animation()[28:32]
    assert nsb.parse(nsb.rebuild(template, folder)).payload == want


def test_require_scale_data(tmp_path):
    identity = struct.pack("<4sHHIIIHxxI", b"J\0AC", 1, 1, 0, 28, 28, 24, 1)
    (tmp_path / "JNT0.bin").write_bytes(identity)
    with pytest.raises(ValueError, match="no stored"):
        jnt0.export(tmp_path, "scale")
    (tmp_path / jnt0.SCALE_TABLE).write_text("edited")
    with pytest.raises(ValueError, match="no stored"):
        nsb.edited_blocks(tmp_path, "JNT0.bin", False)
    (tmp_path / "JNT0.bin").rename(tmp_path / "MDL0.bin")
    with pytest.raises(ValueError, match="require a JNT0 animation"):
        nsb.edited_blocks(tmp_path, "MDL0.bin", False)
