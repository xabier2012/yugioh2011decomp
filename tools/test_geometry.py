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
    for op, name in geometry.TABLES.items():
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
