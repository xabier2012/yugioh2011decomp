"""Synthetic MDL0 shape dictionaries, packed commands and geometry edits."""

import csv
import struct
from io import StringIO

import geometry
import lz
import nsb
import pytest


def model():
    data = struct.pack("<5I5xB6x", 192, 28, 32, 32, 192, 2)
    data += struct.pack(
        "<BBHHH12xHHII16s16s", 0, 2, 64, 8, 20, 4, 12, 64, 80, b"A,B", b"C"
    )
    data += struct.pack("<HHIII", 0, 16, 7, 32, 48)
    data += struct.pack("<HHIII", 0, 16, 4, 64, 16)
    data += bytes([0x40, 0x20, 0x22, 0x23])
    data += struct.pack("<IIhhII", 3, 0xABCD801F, -1, 16, 0x20222341, 5)
    data += bytes([0x14, 0x1B, 0x21, 0x41])
    data += struct.pack("<5I", 1, 4096, 4096, 4096, 0)
    data += bytes([0x40, 0x22, 0x24, 0x41])
    data += struct.pack("<IhhI", 0, 32767, -32768, 0)
    return data


def test_shape_tables():
    data = model()
    tables = geometry.export_csv(data)
    assert tables["vertex_colors.csv"] == (
        'shape,name,offset,source,r,g,b\n0,"A,B",8,ABCD801F,31,0,0\n'
    )
    assert tables["texcoords.csv"] == (
        "shape,name,offset,source,s,t\n"
        '0,"A,B",12,0010FFFF,-0.0625,1\n'
        "1,C,8,80007FFF,2047.9375,-2048\n"
    )
    for op in (geometry.COLOR, geometry.TEXCOORD):
        name = geometry.TABLES[op]
        assert geometry.build(data, StringIO(tables[name]), op) == data


def test_split_model(tmp_path):
    original = nsb.Resource(".lznsbmd", "Test", model())
    path = tmp_path / "model.lznsbmd"
    path.write_bytes(lz.compress(original.encode(), lz.LZ11))
    folder = tmp_path / "model"
    nsb.export(path, folder)
    geometry.export(folder)
    assert nsb.rebuild(path.read_bytes(), folder) == path.read_bytes()
    colors = folder / "vertex_colors.csv"
    colors.write_text(colors.read_text().replace(",31,0,0", ",0,1,31"))
    coords = folder / "texcoords.csv"
    header, a, b = csv.reader(StringIO(coords.read_text()))
    a[4:] = ["-.09375", "0.03125"]
    b[4:] = ["1.25", "-2"]
    with coords.open("w", encoding="utf-8-sig", newline="") as out:
        csv.writer(out).writerows([header, b, a])
    binary = folder / "MDL0.bin"
    data = bytearray(model())
    data[144] ^= 1
    binary.write_bytes(data)
    expected = data.copy()
    struct.pack_into("<hh", expected, 140, -2, 0)
    struct.pack_into("<hh", expected, 184, 20, -32)
    struct.pack_into("<I", expected, 136, 0xABCDFC20)
    assert nsb.parse(nsb.rebuild(path.read_bytes(), folder)).payload == expected
    assert binary.read_bytes() == data
    colors.unlink()
    expected[136:140] = data[136:140]
    assert nsb.parse(nsb.rebuild(path.read_bytes(), folder)).payload == expected
    data[184] ^= 1
    binary.write_bytes(data)
    with pytest.raises(ValueError, match="texcoords.csv.*stale"):
        nsb.rebuild(path.read_bytes(), folder)


@pytest.mark.parametrize(
    "offset,value",
    [
        (0, 0),
        (12, 31),
        (16, 188),
        (25, 1),
        (34, 20),
        (56, 68),
        (64, 1),
        (96, 1),
        (98, 12),
        (100, 6),
        (104, 0),
        (108, 44),
        (108, 47),
        (120, 60),
        (124, 20),
        (128, 0),
        (129, 0x40),
        (130, 0xFF),
        (132, 4),
        (155, 0),
        (177, 0x23),
    ],
)
def test_malformed_shape_or_commands(offset, value):
    data = bytearray(model())
    data[offset] = value
    with pytest.raises(ValueError):
        geometry.export_csv(bytes(data))


@pytest.mark.parametrize(
    "op,column,value",
    [
        (0x20, 0, "1"),
        (0x20, 1, "wrong"),
        (0x20, 2, "12"),
        (0x20, 3, "0000001F"),
        (0x20, 4, "-1"),
        (0x20, 5, "32"),
        (0x20, 6, "1.5"),
        (0x22, 4, "-2048.1"),
        (0x22, 5, "2048"),
        (0x22, 4, "1e2"),
        (0x22, 5, "NaN"),
        (0x22, 4, ""),
    ],
)
def test_invalid_cell(op, column, value):
    text = geometry.export_csv(model())[geometry.TABLES[op]]
    rows = list(csv.reader(StringIO(text)))
    rows[1][column] = value
    stream = StringIO()
    csv.writer(stream).writerows(rows)
    stream.seek(0)
    with pytest.raises(ValueError, match="line 2"):
        geometry.build(model(), stream, op)


@pytest.mark.parametrize("change", ["header", "duplicate", "missing", "extra"])
def test_invalid_rows(change):
    rows = geometry.export_csv(model())["texcoords.csv"].splitlines()
    if change == "header":
        rows[0] = "bad"
    elif change == "duplicate":
        rows.append(rows[1])
    elif change == "missing":
        rows.pop()
    else:
        rows[1] += ","
    with pytest.raises(ValueError):
        geometry.build(model(), StringIO("\n".join(rows)), geometry.TEXCOORD)


def test_empty_and_trailing_data(tmp_path):
    with pytest.raises(ValueError, match="truncated"):
        geometry.export_csv(b"")
    data = bytearray(model() + bytes(4))
    data[0] = data[16] = len(data)
    with pytest.raises(ValueError, match="trailing"):
        geometry.export_csv(bytes(data))
    data = bytearray(model())
    data[129] = data[130] = data[177] = 0x25
    data[100] = 1
    data[116] = 0
    assert geometry.export_csv(bytes(data)) == {}
    (tmp_path / "MDL0.bin").write_bytes(data)
    with pytest.raises(ValueError, match="no editable"):
        geometry.export(tmp_path)
    with pytest.raises(ValueError, match="no commands"):
        geometry.build(bytes(data), StringIO(), geometry.COLOR)


def test_preflight_and_animation(tmp_path):
    for name in ("a", "b"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "MDL0.bin").write_bytes(model())
    (folder / "texcoords.csv").write_text("keep")
    with pytest.raises(ValueError, match="overwrite"):
        geometry.export(tmp_path)
    assert not list(tmp_path.rglob("vertex_colors.csv"))
    assert (folder / "texcoords.csv").read_text() == "keep"
    path = tmp_path / "animation.lznsbca"
    item = nsb.Resource(".lznsbca", "A", b"J\0AC")
    path.write_bytes(lz.compress(item.encode(), lz.LZ11))
    nsb.export(path, tmp_path / "anim")
    (tmp_path / "anim" / "texcoords.csv").touch()
    with pytest.raises(ValueError, match="require a model"):
        nsb.rebuild(path.read_bytes(), tmp_path / "anim")


def vertex_model():
    data = struct.pack("<5I5xB10xH6x", 140, 40, 44, 44, 140, 1, 6)
    data += struct.pack("<BBHHH8xHHI16s", 0, 1, 40, 8, 16, 4, 8, 40, b"A")
    data += struct.pack("<HHIII", 0, 16, 0, 16, 40)
    data += bytes([0x40, 0x23, 0x25, 0x26])
    data += struct.pack("<IhhhHhhhh", 0, -32768, 32767, 1, 0xDEAD, -1, 2, 4096, -4096)
    data += bytes([0x27, 0x24, 0x28, 0x41])
    data += struct.pack(
        "<hhII",
        -8192,
        0,
        0x80000000 | 512 | (511 << 10) | (1023 << 20),
        0x40000000 | 511 | (512 << 10) | (1 << 20),
    )
    return data


def vertex_rows():
    text = geometry.export_csv(vertex_model(), kind="vertices")["vertices.csv"]
    return list(csv.reader(StringIO(text)))


def build_vertices(rows):
    stream = StringIO()
    csv.writer(stream).writerows(rows)
    stream.seek(0)
    return geometry.build(vertex_model(), stream, geometry.VERTICES)


def test_vertex_encodings():
    header, xyz, xy, xz, yz, packed, delta = vertex_rows()
    assert header == ["shape", "name", "offset", "source", "command", "x", "y", "z"]
    assert xyz == [
        "0",
        "A",
        "8",
        "7FFF8000-DEAD0001",
        "XYZ16",
        "-8",
        "7.999755859375",
        "0.000244140625",
    ]
    assert xy[4:] == ["XY", "-0.000244140625", "0.00048828125", ""]
    assert xz[4:] == ["XZ", "1", "", "-1"]
    assert yz[4:] == ["YZ", "", "-2", "0"]
    assert packed[4:] == ["XYZ10", "-8", "7.984375", "-0.015625"]
    assert delta[4:] == ["DELTA", "0.124755859375", "-0.125", "0.000244140625"]
    assert build_vertices([header, delta, packed, xy, xz, yz, xyz]) == vertex_model()


def test_vertex_fields_and_padding():
    rows = vertex_rows()
    rows[1][5:] = ["1", "-0.5", "0.25"]
    rows[2][5:] = ["-1", "2", ""]
    rows[3][5:] = ["0", "", "3"]
    rows[4][5:] = ["", "4", "-5"]
    rows[5][5:] = ["-0.0078125", "0.0234375", "-0.015625"]
    rows[6][5:] = ["-0.125", "0.000244140625", "-0.00048828125"]
    expected = bytearray(vertex_model())
    struct.pack_into("<hhh", expected, 108, 4096, -2048, 1024)
    struct.pack_into("<hhhh", expected, 116, -4096, 8192, 0, 12288)
    struct.pack_into("<hh", expected, 128, 16384, -20480)
    struct.pack_into(
        "<II",
        expected,
        132,
        0x80000000 | (2 << 10) | (1023 << 20),
        0x40000000 | 512 | (1 << 10) | (1022 << 20),
    )
    assert build_vertices(rows) == expected


@pytest.mark.parametrize(
    "row,column,value",
    [
        (1, 3, "7FFF8000-00000001"),
        (1, 5, "8"),
        (1, 7, ""),
        (2, 4, "XZ"),
        (2, 7, "0"),
        (3, 6, "1"),
        (4, 5, "-2"),
        (5, 6, "8"),
        (5, 7, "-8.015625"),
        (6, 5, "0.125"),
        (6, 6, "-0.125244140625"),
        (6, 7, "nan"),
    ],
)
def test_invalid_vertex_field(row, column, value):
    rows = vertex_rows()
    rows[row][column] = value
    with pytest.raises(ValueError, match=f"line {row + 1}"):
        build_vertices(rows)


@pytest.mark.parametrize("offset,value", [(36, 5), (36, 7), (101, 0x28), (101, 0x25)])
def test_bad_vertex_sequence(offset, value):
    data = bytearray(vertex_model())
    data[offset] = value
    with pytest.raises(ValueError, match="vertex"):
        geometry.export_csv(bytes(data), kind="vertices")


def test_split_vertex_edits(tmp_path):
    source = tmp_path / "mesh.lznsbmd"
    source.write_bytes(
        lz.compress(nsb.Resource(".lznsbmd", "Mesh", vertex_model()).encode(), lz.LZ11)
    )
    folder = tmp_path / "mesh"
    nsb.export(source, folder)
    geometry.export(folder, kind="vertices")
    table = folder / "vertices.csv"
    assert nsb.rebuild(source.read_bytes(), folder) == source.read_bytes()
    with pytest.raises(ValueError, match="overwrite"):
        geometry.export(folder, kind="vertices")
    rows = vertex_rows()
    rows[3][7] = "2"
    with table.open("w", encoding="utf-8-sig", newline="") as out:
        csv.writer(out).writerows(rows)
    expected = bytearray(vertex_model())
    struct.pack_into("<h", expected, 122, 8192)
    assert nsb.parse(nsb.rebuild(source.read_bytes(), folder)).payload == expected
    assert (folder / "MDL0.bin").read_bytes() == vertex_model()
    (folder / "MDL0.bin").write_bytes(expected)
    with pytest.raises(ValueError, match="vertices.csv.*stale"):
        nsb.rebuild(source.read_bytes(), folder)


def normal_model():
    data = bytearray(model())
    data[116] = 1
    data[177] = 0x21
    struct.pack_into("<I", data, 184, 0xC0000000 | 512 | (511 << 10) | (1023 << 20))
    return bytes(data)


def test_normal_vectors():
    tables = geometry.export_csv(normal_model(), kind="normals")
    assert set(tables) == {"normals.csv"}
    text = tables["normals.csv"]
    header, zero, packed = csv.reader(StringIO(text))
    assert header == ["shape", "name", "offset", "source", "x", "y", "z"]
    assert zero == ["0", "A,B", "44", "00000000", "0", "0", "0"]
    assert packed == ["1", "C", "8", "FFF7FE00", "-1", "0.998046875", "-0.001953125"]
    assert (
        geometry.build(normal_model(), StringIO(text), geometry.NORMAL)
        == normal_model()
    )
    assert "normals.csv" not in geometry.export_csv(normal_model())


def test_split_normals(tmp_path):
    source = tmp_path / "test.lznsbmd"
    source.write_bytes(
        lz.compress(nsb.Resource(".lznsbmd", "Mesh", normal_model()).encode(), lz.LZ11)
    )
    folder = tmp_path / "mesh"
    nsb.export(source, folder)
    geometry.export(folder)
    geometry.export(folder, kind="normals")
    assert nsb.rebuild(source.read_bytes(), folder) == source.read_bytes()
    with pytest.raises(ValueError, match="overwrite"):
        geometry.export(folder, kind="normals")
    table = folder / "normals.csv"
    header, a, b = csv.reader(StringIO(table.read_text()))
    a[4:] = ["-.5", "0.25", "0.125"]
    b[4:] = ["0.0009765625", "-0.0029296875", "0.1"]
    with table.open("w", encoding="utf-8-sig", newline="") as out:
        csv.writer(out).writerows([header, b, a])
    colors = folder / "vertex_colors.csv"
    colors.write_text(colors.read_text().replace(",31,0,0", ",0,31,0"))
    binary = folder / "MDL0.bin"
    data = bytearray(normal_model())
    data[144] ^= 1
    binary.write_bytes(data)
    expected = data.copy()
    struct.pack_into("<I", expected, 136, 0xABCD83E0)
    struct.pack_into("<I", expected, 172, 768 | (128 << 10) | (64 << 20))
    struct.pack_into("<I", expected, 184, 0xC0000000 | (1022 << 10) | (51 << 20))
    assert nsb.parse(nsb.rebuild(source.read_bytes(), folder)).payload == expected
    assert binary.read_bytes() == data
    data[184] ^= 1
    binary.write_bytes(data)
    with pytest.raises(ValueError, match="normals.csv.*stale"):
        nsb.rebuild(source.read_bytes(), folder)


@pytest.mark.parametrize(
    "column,value",
    [
        (0, "4"),
        (1, "wrong"),
        (2, "12"),
        (3, "00000001"),
        (4, "1"),
        (5, "-1.002"),
        (6, "0.9990234375"),
        (4, "NaN"),
        (5, ""),
        (6, "1/2"),
    ],
)
def test_invalid_normal_cells(column, value):
    text = geometry.export_csv(normal_model(), kind="normals")["normals.csv"]
    rows = list(csv.reader(StringIO(text)))
    rows[1][column] = value
    stream = StringIO()
    csv.writer(stream).writerows(rows)
    stream.seek(0)
    with pytest.raises(ValueError, match="line 2"):
        geometry.build(normal_model(), stream, geometry.NORMAL)


def test_normal_free_model(tmp_path):
    (tmp_path / "MDL0.bin").write_bytes(vertex_model())
    assert geometry.export_csv(vertex_model(), kind="normals") == {}
    with pytest.raises(ValueError, match="no editable"):
        geometry.export(tmp_path, kind="normals")
    with pytest.raises(ValueError, match="no commands for normals.csv"):
        geometry.build(vertex_model(), StringIO(), geometry.NORMAL)
