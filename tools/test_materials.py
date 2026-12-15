"""Synthetic MDL0 material tables and edits to compressed model members."""

import csv
import struct
from io import StringIO

import lz
import materials
import nsb
import pytest


def dictionary(names, offsets):
    count = len(names)
    size = 16 + 24 * count
    table = 12 + count * 4
    return (
        struct.pack("<BBHHH", 0, count, size, 8, table)
        + bytes(table - 8)
        + struct.pack("<HH", 4, 4 + 4 * count)
        + b"".join(struct.pack("<I", pos) for pos in offsets)
        + b"".join(name.ljust(16, b"\0") for name in names)
    )


def material(flags, length):
    data = bytearray(length)
    struct.pack_into(
        "<HH4HII",
        data,
        0,
        0,
        length,
        0x801F,
        0x03E0,
        0xFC00,
        0x7FFF,
        0x2119F8C1,
        0x3F1FF8FF,
    )
    struct.pack_into("<H", data, 30, flags)
    data[44:] = bytes(range(length - 44))
    return bytes(data)


def model(flags=0x1FCE, length=44, *, textured=False):
    first = 152 if textured else 100
    section = struct.pack("<HH", 68, 108 if textured else 84)
    section += dictionary([b"Face", b"Eye,L"], [first, first + length])
    if textured:
        section += dictionary([b"Img"], [148 | (2 << 16)])
        section += dictionary([b"Pal"], [150 | (1 << 16)])
        section += bytes([0, 1, 1, 0])
    else:
        section += dictionary([], []) * 2
    assert len(section) == first
    section += material(flags, length) + material(0x1FC1, 64)
    end = 32 + len(section)
    return struct.pack("<5I4xB7x", end + 4, 28, 32, end, end + 4, 2) + section + b"tail"


@pytest.mark.parametrize(
    "flags,length",
    [
        (0x1FCE, 44),
        (0x1FCD, 52),
        (0x1FC5, 60),
        (0x1FC7, 52),
        (0x1FCB, 48),
        (0x1FC1, 64),
    ],
)
@pytest.mark.parametrize("textured", [False, True])
def test_record_sizes_and_round_trip(flags, length, textured):
    data = model(flags, length, textured=textured)
    text = materials.export_csv(data)
    header, face, eye = csv.reader(StringIO(text))
    assert header == materials.FIELDS
    assert face[:3] == ["0", "Face", "001F-03E0-7C00-7FFF-19"]
    assert eye[1] == "Eye,L"
    assert list(map(int, face[3:])) == [31, 0, 0, 0, 31, 0, 0, 0, 31, 31, 31, 31, 25]
    assert materials.build(data, StringIO(text)) == data


def test_independent_edits_and_reordered_rows(tmp_path):
    payload = model()
    resource = nsb.Resource(".lznsbmd", "Test", payload)
    source = tmp_path / "model.lznsbmd"
    source.write_bytes(lz.compress(resource.encode(), lz.LZ11))
    folder = tmp_path / "edits"
    nsb.export(source, folder)
    materials.export(folder)
    table = folder / "materials.csv"
    assert nsb.rebuild(source.read_bytes(), folder) == source.read_bytes()
    header, face, eye = csv.reader(StringIO(table.read_text()))
    face[3:] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 0]
    eye[-1] = 31
    with table.open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows([header, eye, face])
    data = bytearray(payload)
    start = 32 + 100
    data[start + 7] ^= 0x80
    data[start + 12] ^= 1
    data[start + 44 + 54] ^= 0x55
    binary = folder / "MDL0.bin"
    binary.write_bytes(data)
    expected = bytearray(data)
    struct.pack_into(
        "<4H",
        expected,
        start + 4,
        0x8000 | 1 | 2 << 5 | 3 << 10,
        0x8000 | 4 | 5 << 5 | 6 << 10,
        0x8000 | 7 | 8 << 5 | 9 << 10,
        10 | 11 << 5 | 12 << 10,
    )
    expected[start + 14] = 0
    expected[start + 44 + 14] = 31
    rebuilt = nsb.rebuild(source.read_bytes(), folder)
    assert nsb.parse(rebuilt).payload == expected
    assert binary.read_bytes() == data
    with pytest.raises(ValueError, match="overwrite"):
        nsb.build(source, folder, table)
    output = tmp_path / "built"
    output.write_bytes(rebuilt)
    data[start + 4] ^= 1
    binary.write_bytes(data)
    with pytest.raises(ValueError, match="materials.csv.*stale"):
        nsb.build(source, folder, output)
    assert output.read_bytes() == rebuilt


@pytest.mark.parametrize(
    "column,value",
    [
        (0, "1"),
        (0, "-1"),
        (1, "bad"),
        (2, "wrong"),
        (3, "-1"),
        (7, "32"),
        (12, "0.5"),
        (-1, "32"),
        (-1, "-1"),
    ],
)
def test_bad_row(column, value):
    data = model()
    rows = list(csv.reader(StringIO(materials.export_csv(data))))
    rows[1][column] = value
    text = StringIO()
    csv.writer(text).writerows(rows)
    text.seek(0)
    with pytest.raises(ValueError):
        materials.build(data, text)


def test_missing_columns_and_materials():
    data = model()
    header, first, _ = materials.export_csv(data).splitlines()
    for text in ("", header + "\n" + first, header + "\n" + first + ",0"):
        with pytest.raises(ValueError):
            materials.build(data, StringIO(text))


@pytest.mark.parametrize(
    "pos", [0, 4, 8, 12, 16, 24, 32, 34, 37, 38, 60, 64, 132, 134, 150, 163, 206]
)
def test_bad_header_dictionary_or_record(pos):
    data = bytearray(model())
    data[pos] ^= 1
    with pytest.raises(ValueError):
        materials.records(bytes(data))


@pytest.mark.parametrize("pos", [32 + 68 + 20, 32 + 108 + 22, 32 + 148])
def test_bad_material_list(pos):
    data = bytearray(model(textured=True))
    data[pos] ^= 2
    with pytest.raises(ValueError):
        materials.records(bytes(data))


def test_tree_preflight_and_wrong_member(tmp_path):
    for name in ("a", "b"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "MDL0.bin").write_bytes(model())
    table = folder / "materials.csv"
    table.write_text("keep")
    with pytest.raises(ValueError, match="overwrite"):
        materials.export(tmp_path)
    assert table.read_text() == "keep"
    assert not (tmp_path / "a" / "materials.csv").exists()
    animation = nsb.Resource(".lznsbca", "Test", b"J\0AC")
    source = tmp_path / "a.lznsbca"
    source.write_bytes(lz.compress(animation.encode(), lz.LZ11))
    split = tmp_path / "animation"
    nsb.export(source, split)
    (split / "materials.csv").touch()
    with pytest.raises(ValueError, match="require a model"):
        nsb.rebuild(source.read_bytes(), split)


@pytest.mark.parametrize(
    "text,bits,raw",
    [
        ("-524288", 32, -2147483648),
        ("524287.999755859375", 32, 2147483647),
        ("-8", 16, -32768),
        ("7.999755859375", 16, 32767),
        ("1", 32, 4096),
        ("-.125", 32, -512),
        ("0.1", 32, 410),
        ("0.0001220703125", 16, 0),
        ("-0.0003662109375", 16, -2),
    ],
)
def test_fixed_point(text, bits, raw):
    assert materials.fixed(text, bits) == raw


@pytest.mark.parametrize(
    "text,bits",
    [
        ("8", 16),
        ("-8.001", 16),
        ("524288", 32),
        ("-524289", 32),
        ("1/2", 32),
        ("nan", 16),
        ("1e3", 32),
        ("", 32),
        ("1,25", 16),
        ("Inf", 16),
    ],
)
def test_bad_fixed_point(text, bits):
    with pytest.raises(ValueError):
        materials.fixed(text, bits)


@pytest.mark.parametrize(
    "flags,length,stored",
    [
        (0x1FCE, 44, []),
        (0x1FCD, 52, [0, 1]),
        (0x1FC5, 60, [0, 1, 4, 5]),
        (0x1FC7, 52, [4, 5]),
        (0x1FCB, 48, [2, 3]),
        (0x1FC1, 64, [0, 1, 2, 3, 4, 5]),
    ],
)
def test_transform_layout(flags, length, stored):
    data = model(flags, length)
    text = materials.export_csv(data, transform=True)
    header, *rows = csv.reader(StringIO(text))
    assert header == materials.TRANSFORM_FIELDS
    assert len(rows) == 1 + bool(stored)
    if stored:
        assert rows[0][0] == "0"
        assert [i for i, v in enumerate(rows[0][3:]) if v] == stored
    assert rows[-1][:2] == ["1", "Eye,L"]
    assert materials.build(data, StringIO(text), transform=True) == data


def test_transform_and_color_edits(tmp_path):
    payload = bytearray(model(0x1FCD, 52))
    first = 32 + 100
    second = first + 52
    struct.pack_into("<ii", payload, first + 44, -8192, 4096)
    struct.pack_into("<iihhii", payload, second + 44, 6144, 4096, 71, 4095, 0, -410)
    source = tmp_path / "model.lznsbmd"
    source.write_bytes(
        lz.compress(nsb.Resource(".lznsbmd", "Test", bytes(payload)).encode(), lz.LZ11)
    )
    folder = tmp_path / "edits"
    nsb.export(source, folder)
    materials.export(folder, transform=True)
    table = folder / "transforms.csv"
    assert nsb.rebuild(source.read_bytes(), folder) == source.read_bytes()
    with pytest.raises(ValueError, match="overwrite"):
        materials.export(folder, transform=True)
    materials.export(folder)
    header, face, eye = csv.reader(StringIO(table.read_text()))
    assert face[3:] == ["-2", "1", "", "", "", ""]
    assert eye[3:] == [
        "1.5",
        "1",
        "0.017333984375",
        "0.999755859375",
        "0",
        "-0.10009765625",
    ]
    face[3:5] = [".125", "-.5"]
    eye[3:] = ["1", "-3", "1", "0", "0.1", "-.25"]
    with table.open("w", encoding="utf-8-sig", newline="") as out:
        csv.writer(out).writerows([header, eye, face])
    colors = folder / "materials.csv"
    rows = list(csv.reader(StringIO(colors.read_text())))
    rows[1][-1] = "17"
    with colors.open("w", newline="") as out:
        csv.writer(out).writerows(rows)
    binary = folder / "MDL0.bin"
    payload[second + 12] ^= 1
    binary.write_bytes(payload)
    expected = bytearray(payload)
    expected[first + 14] = 17
    struct.pack_into("<ii", expected, first + 44, 512, -2048)
    struct.pack_into(
        "<iihhii", expected, second + 44, 4096, -12288, 4096, 0, 410, -1024
    )
    assert nsb.parse(nsb.rebuild(source.read_bytes(), folder)).payload == expected
    assert binary.read_bytes() == payload
    payload[first + 44] ^= 1
    binary.write_bytes(payload)
    with pytest.raises(ValueError, match="transforms.csv.*stale"):
        nsb.rebuild(source.read_bytes(), folder)


@pytest.mark.parametrize(
    "column,value",
    [(0, "1"), (1, "bad"), (2, "wrong"), (3, ""), (4, "NaN"), (5, "0"), (8, "1")],
)
def test_bad_transform_cells(column, value):
    data = model(0x1FCD, 52)
    rows = list(csv.reader(StringIO(materials.export_csv(data, transform=True))))
    rows[1][column] = value
    text = StringIO()
    csv.writer(text).writerows(rows)
    text.seek(0)
    with pytest.raises(ValueError):
        materials.build(data, text, transform=True)


def test_empty_transform_set_and_matrix_mode(tmp_path):
    data = bytearray(model())
    second = 32 + 100 + 44
    del data[second + 44 : second + 64]
    struct.pack_into("<H", data, second + 2, 44)
    struct.pack_into("<H", data, second + 30, 0x1FCE)
    struct.pack_into("<5I", data, 0, len(data), 28, 32, len(data) - 4, len(data))
    path = tmp_path / "MDL0.bin"
    path.write_bytes(data)
    assert materials.export_csv(bytes(data), transform=True) == ""
    with pytest.raises(ValueError, match="no matching"):
        materials.export(tmp_path, transform=True)
    assert not (tmp_path / "transforms.csv").exists()
    with pytest.raises(ValueError, match="no stored"):
        materials.build(bytes(data), StringIO(""), transform=True)
    data[0x16] = 1
    with pytest.raises(ValueError, match="matrix mode"):
        materials.transforms(bytes(data))
