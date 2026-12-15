"""Synthetic JNT0 rotation references and shared sample arrays."""

import csv
import struct
import sys
from io import StringIO

import jnt0
import lz
import nsb
import pytest


def animation():
    # One constant, two nodes sharing three samples, one record per bank.
    return (
        struct.pack("<4sHHIII3Hxx", b"J\0AC", 6, 3, 0, 60, 68, 28, 36, 48)
        + struct.pack("<II", 0x302, 0x8000)
        + struct.pack("<III", 0x1000202, 0x80040000, 80)
        + struct.pack("<III", 0x2000202, 0x80040000, 80)
        + struct.pack("<3Hxx", 0x20, 4096, 0)
        + struct.pack("<5hxx", 0, 32760, 0, -32768, 0)
        + struct.pack("<3Hxx", 0, 0x8000, 0)
    )


def rows(data):
    return list(csv.reader(StringIO(jnt0.export_csv(data, "rotation"))))


def rebuild(data, table):
    stream = StringIO()
    csv.writer(stream).writerows(table)
    stream.seek(0)
    return jnt0.build(data, stream, "rotation")


def test_constants_and_shared_keys():
    data = animation()
    header, constant, *keys = rows(data)
    assert header == ["targets", "frame", "bits", "source_sha256", "bank", "index"]
    assert constant[:3] == ["0.r", "constant", "32"]
    assert constant[-2:] == ["pivot", "0"]
    assert [r[:3] for r in keys] == [["1.r|2.r", f, "16"] for f in "045"]
    assert [r[-2] for r in keys] == ["matrix", "pivot", "matrix"]
    assert rebuild(data, [header, *reversed(keys), constant]) == data
    keys[0][-2] = "pivot"
    constant[-2] = "matrix"
    want = bytearray(data)
    struct.pack_into("<I", want, 32, 0)
    struct.pack_into("<H", want, 80, 0x8000)
    assert rebuild(data, [header, *keys, constant]) == want


@pytest.mark.parametrize("bank", ["pivot", "matrix"])
def test_unused_records_remain_addressable(bank):
    data = animation()
    table = rows(data)
    for row in table[1:]:
        row[-2] = bank
    changed = rebuild(data, table)
    assert changed[60:80] == data[60:80]
    assert jnt0.rotation_counts(changed, jnt0.tracks(changed)) == (1, 1)
    restored = rows(changed)
    for row, original in zip(restored[1:], rows(data)[1:], strict=True):
        row[-2:] = original[-2:]
    assert rebuild(changed, restored) == data


@pytest.mark.parametrize(
    "offset,value,message",
    [
        (32, 0x8001, "out of range"),
        (34, 1, "out of range"),
        (42, 0xA004, "descriptor"),
        (60, 9, "pivot flags"),
        (60, 0x80, "pivot flags"),
        (66, 1, "padding"),
        (78, 1, "padding"),
        (80, 1, "out of range"),
        (82, 0xFFFF, "out of range"),
        (86, 1, "padding"),
    ],
)
def test_invalid_layout(offset, value, message):
    data = bytearray(animation())
    struct.pack_into("<H", data, offset, value)
    with pytest.raises(ValueError, match=message):
        jnt0.tracks(data)


@pytest.mark.parametrize(
    "row,column,value,message",
    [
        (2, 0, "1.r", "unknown"),
        (3, 1, "2", "unknown"),
        (1, 2, "16", "width"),
        (1, 3, "bad", "stale"),
        (1, 4, "other", "bank"),
        (1, 5, "-1", "decimal"),
        (1, 5, "1.0", "decimal"),
        (1, 5, "", "decimal"),
        (1, 5, "1", "pivot rotation index out of range"),
        (2, 5, "1", "matrix rotation index out of range"),
        (2, 5, "32768", "out of range"),
    ],
)
def test_invalid_key(row, column, value, message):
    table = rows(animation())
    table[row][column] = value
    with pytest.raises(ValueError, match=message):
        rebuild(animation(), table)


def test_missing_bank_and_nonzero_index():
    data = (
        struct.pack("<4sHHIIIHxx", b"J\0AC", 1, 1, 0, 32, 32, 24)
        + struct.pack("<II", 0x302, 0)
        + bytes(20)
    )
    table = rows(data)
    table[1][-1] = "1"
    assert rebuild(data, table) == data[:28] + struct.pack("<I", 1) + data[32:]
    table[1][-2:] = ["pivot", "0"]
    with pytest.raises(ValueError, match="out of range"):
        rebuild(data, table)


def test_cli_combines_all_three_channels(tmp_path, monkeypatch):
    data = (
        struct.pack("<4sHHIIIHxx", b"J\0AC", 1, 1, 0, 68, 76, 24)
        + struct.pack("<I3iI", 0x3938, 0, 4096, -1, 0x8000)
        + struct.pack("<6i", *([4096] * 6))
        + struct.pack("<3Hxx", 0, 4096, 0)
        + struct.pack("<5hxx", 0, 32760, 0, -32768, 0)
    )
    folder = tmp_path / "edit"
    resource = nsb.Resource(".lznsbca", "Test", data)
    template = lz.compress(resource.encode(), lz.LZ11)
    source = tmp_path / "test.lznsbca"
    source.write_bytes(template)
    nsb.export(source, folder)
    for command in (
        "joint-translations",
        "joint-scales",
        "joint-rotation-keys",
        "joint-rotation-matrices",
    ):
        monkeypatch.setattr(sys, "argv", ["nsb.py", command, str(folder)])
        nsb.main()
    assert nsb.rebuild(template, folder) == template
    for name in jnt0.TABLES.values():
        path = folder / name
        with path.open(newline="") as stream:
            header, *keys = csv.reader(stream)
        if name == jnt0.ROTATION_TABLE:
            keys[0][-2] = "matrix"
        elif name == jnt0.MATRIX_TABLE:
            keys[0][9] = "-1"
        else:
            keys[0][-1] = "2"
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            csv.writer(stream).writerows([header, *reversed(keys)])
    want = bytearray(data)
    struct.pack_into("<i", want, 28, 8192)
    struct.pack_into("<I", want, 40, 0)
    struct.pack_into("<i", want, 48, 8192)
    want[84] = 1
    assert nsb.parse(nsb.rebuild(template, folder)).payload == want
    assert (folder / "JNT0.bin").read_bytes() == data
    with pytest.raises(ValueError, match="overwrite"):
        jnt0.export(folder, "rotation")
