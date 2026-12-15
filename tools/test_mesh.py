"""Synthetic display lists for the local-space OBJ preview."""

import csv
import struct
import sys

import geometry
import mesh
import nsb
import pytest


@pytest.mark.parametrize(
    "mode,count,expected",
    [
        (0, 6, [(0, 1, 2), (3, 4, 5)]),
        (1, 8, [(0, 1, 2, 3), (4, 5, 6, 7)]),
        (2, 5, [(0, 1, 2), (2, 1, 3), (2, 3, 4)]),
        (3, 6, [(0, 1, 3, 2), (2, 3, 5, 4)]),
    ],
)
def test_face_order(mode, count, expected):
    assert list(mesh.faces(mode, count)) == expected


@pytest.mark.parametrize(
    "mode,count", [(0, 0), (0, 4), (1, 3), (2, 2), (3, 2), (3, 5), (4, 6)]
)
def test_bad_primitives(mode, count):
    with pytest.raises(ValueError):
        list(mesh.faces(mode, count))


def model():
    first = (
        bytes([0x40, 0x21, 0x23, 0x25])
        + struct.pack("<IIhhh2xhh", 0, 512, 0, 0, 4096, 4096, 0)
        + bytes([0x26, 0x41, 0x40, 0x27])
        + struct.pack("<hhIhh", 0, 8192, 0, 4096, -4096)
        + bytes([0x28, 0x24, 0x41, 0])
        + struct.pack("<II", 1023 | (256 << 10), 64 | (960 << 10) | (32 << 20))
    )
    second = (
        bytes([0x40, 0x14, 0x24, 0x25])
        + struct.pack("<IIIhh", 3, 1, 0, 4096, 0)
        + bytes([0x25, 0x25, 0x41, 0])
        + struct.pack("<hhhh", 0, 4096, 4096, 4096)
    )
    size = 44 + 64 + 32 + len(first) + len(second)
    return (
        struct.pack("<5I5xB10x4H", size, 44, 44, 44, size, 2, 10, 3, 2, 1)
        + struct.pack(
            "<BBHHH12xHHII16s16s", 0, 2, 64, 8, 20, 4, 12, 64, 80, b"Face #1", b"Back"
        )
        + struct.pack("<HHIII", 0, 16, 1, 32, len(first))
        + struct.pack("<HHIII", 0, 16, 0, 16 + len(first), len(second))
        + first
        + second
    )


def test_local_coordinates_and_shape_boundaries():
    text = mesh.wavefront(model())
    assert mesh.MATRIX_WARNING in text
    assert [s for s in text.splitlines() if not s.startswith("#")] == [
        "o shape_000_Face__1",
        "vn -1 0 0",
        "v 0 0 1",
        "v 1 0 1",
        "v 0 0 2",
        "f 1//1 2//1 3//1",
        "v 0 1 -1",
        "v -0.000244140625 1.0625 -1",
        "v 1 -1 0.5",
        "f 4//1 5//1 6//1",
        "o shape_001_Back",
        "v 0 0 0",
        "v 1 0 0",
        "v 0 1 0",
        "v 1 1 0",
        "f 7 8 10 9",
    ]


def test_zero_normal():
    data = bytearray(model())
    struct.pack_into("<I", data, 148, 0)
    text = mesh.wavefront(bytes(data))
    assert "vn " not in text
    assert "f 1 2 3\n" in text


@pytest.mark.parametrize("offset", [36, 38, 40, 42])
def test_bad_counts(offset):
    data = bytearray(model())
    data[offset] ^= 1
    with pytest.raises(ValueError, match="count"):
        mesh.wavefront(bytes(data))


def test_position_overflow():
    data = bytearray(model())
    struct.pack_into("<h", data, 176, 32767)
    with pytest.raises(ValueError, match="overflow"):
        mesh.wavefront(bytes(data))


def test_missing_face_counts():
    with pytest.raises(ValueError, match="missing model face counts"):
        mesh.wavefront(b"")


def test_no_initial_position():
    data = bytearray(model())
    data[142] = 0x25
    with pytest.raises(ValueError, match="initial vertex"):
        mesh.wavefront(bytes(data))


def test_preview_cli_uses_current_tables(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "mesh"
    folder.mkdir()
    binary = folder / "MDL0.bin"
    binary.write_bytes(model())
    geometry.export(folder, kind="vertices")
    geometry.export(folder, kind="normals")
    for name in ("vertices.csv", "normals.csv"):
        table = folder / name
        rows = list(csv.reader(table.read_text().splitlines()))
        rows[1][-3:] = ["0", "0", "-1"]
        with table.open("w", newline="") as stream:
            csv.writer(stream).writerows(rows)
    output = tmp_path / "out" / "new mesh.obj"
    monkeypatch.setattr(
        sys, "argv", ["nsb.py", "preview-obj", str(folder), str(output)]
    )
    nsb.main()
    assert mesh.MATRIX_WARNING in capsys.readouterr().err
    text = output.read_text()
    assert "vn 0 0 -1\nv 0 0 -1\nv 1 0 -1\n" in text
    assert binary.read_bytes() == model()
    with pytest.raises(FileExistsError):
        nsb.main()
    assert output.read_text() == text
    with pytest.raises(ValueError, match="output file"):
        mesh.preview_obj(folder, binary)
    (folder / "vertices.csv").write_text("bad")
    with pytest.raises(ValueError, match="vertices.csv"):
        mesh.preview_obj(folder, tmp_path / "invalid.obj")
    assert not (tmp_path / "invalid.obj").exists()
