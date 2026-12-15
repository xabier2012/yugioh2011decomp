"""Synthetic MDL0 node sequences, translation tables and compressed edits."""

import csv
import struct
from io import StringIO

import lz
import nodes
import nsb
import pytest
from test_materials import dictionary


def model(*records):
    offsets = []
    data = b""
    for record in records:
        offsets.append(16 + 24 * len(records) + len(data))
        data += record
    names = [f"Part,{i}".encode() for i in range(len(records))]
    section = dictionary(names, offsets) + data
    commands = 64 + len(section)
    end = commands + 12
    return (
        struct.pack(
            "<5I3xB40x", end, commands, commands + 4, commands + 8, end, len(records)
        )
        + section
        + b"abcdefghijkl"
    )


EMPTY = struct.pack("<HH", 0xF807, 0)
VECTOR = struct.pack("<HH3i", 0xF806, 0x1234, -1, 0, 6144)
FULL = struct.pack("<Hh3i", 0xF800, -4096, 4096, 2, -3) + bytes(range(40))
DATA = model(VECTOR, EMPTY, FULL)


@pytest.mark.parametrize(
    "flags,length",
    [
        (6, 16),
        (7, 4),
        (4, 32),
        (12, 20),
        (2, 40),
        (13, 8),
        (5, 20),
        (8, 44),
        (3, 28),
        (9, 32),
        (0, 56),
    ],
)
def test_record_boundaries_and_round_trip(flags, length):
    middle = struct.pack("<H", 0xF800 | flags) + bytes(range(length - 2))
    data = model(VECTOR, middle, FULL)
    records = nodes.records(data)
    assert records[2].offset - records[1].offset == length
    table = nodes.export_csv(data)
    assert len(table.splitlines()) == (3 if flags & 1 else 4)
    assert nodes.build(data, StringIO(table)) == data


def test_reorder_bom_and_signed_limits(tmp_path):
    original = nsb.Resource(".lznsbmd", "Test", DATA)
    template = lz.compress(original.encode(), lz.LZ11)
    source = tmp_path / "test.lznsbmd"
    source.write_bytes(template)
    folder = tmp_path / "edit"
    nsb.export(source, folder)
    nodes.export(folder)
    path = folder / "translations.csv"
    assert nsb.rebuild(template, folder) == template
    header, first, last = csv.reader(path.read_text().splitlines())
    assert first == [
        "0",
        "Part,0",
        VECTOR[4:].hex().upper(),
        "-0.000244140625",
        "0",
        "1.5",
    ]
    assert last[:2] == ["2", "Part,2"]
    first[3:] = ["-524288", "524287.999755859375", "-0.0001220703125"]
    last[3:] = ["-0.0003662109375", ".5", "2"]
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows([header, last, first])
    expected = model(
        VECTOR[:4] + struct.pack("<3i", -(1 << 31), (1 << 31) - 1, 0),
        EMPTY,
        FULL[:4] + struct.pack("<3i", -2, 2048, 8192) + FULL[16:],
    )
    assert nsb.parse(nsb.rebuild(template, folder)).payload == expected
    assert (folder / "MDL0.bin").read_bytes() == DATA


def test_only_translation_bytes_are_guarded():
    text = nodes.export_csv(DATA)
    other = model(VECTOR, EMPTY, FULL[:-1] + b"!")
    assert nodes.build(other, StringIO(text)) == other
    changed = model(VECTOR, EMPTY, FULL[:4] + bytes(12) + FULL[16:])
    with pytest.raises(ValueError, match="line 3: stale"):
        nodes.build(changed, StringIO(text))


@pytest.mark.parametrize(
    "column,value,message",
    [
        (0, "1", "unknown"),
        (0, "2", "stale"),
        (1, "wrong", "stale"),
        (2, "0000", "stale"),
        (3, "", "decimal"),
        (4, "1e2", "decimal"),
        (5, "-524288.001", "range"),
        (3, "524288", "range"),
    ],
)
def test_reject_bad_fields(column, value, message):
    rows = list(csv.reader(nodes.export_csv(DATA).splitlines()))
    rows[1][column] = value
    stream = StringIO()
    csv.writer(stream).writerows(rows)
    stream.seek(0)
    with pytest.raises(ValueError, match=f"line 2: .*{message}"):
        nodes.build(DATA, stream)


def test_require_each_row_once():
    header, a, b = nodes.export_csv(DATA).splitlines(keepends=True)
    for text, message in [
        (a + b, "header"),
        (header + b, "missing node 0"),
        (header + a + a, "duplicate"),
        (header + "0\n", "6 columns"),
    ]:
        with pytest.raises(ValueError, match=message):
            nodes.build(DATA, StringIO(text))


@pytest.mark.parametrize(
    "offset,value,message",
    [
        (0, 0, "section offsets"),
        (4, 65, "section offsets"),
        (23, 2, "node count"),
        (64 + 28, 89, "node offset"),
        (64 + 32, 88, "node offset"),
        (64 + 40, 1, "node name"),
        (64 + 88, 7, "node offset"),
        (64 + 88 + 20, 7, "after nodes"),
    ],
)
def test_reject_invalid_layout(offset, value, message):
    data = bytearray(DATA)
    data[offset] = value
    with pytest.raises(ValueError, match=message):
        nodes.export_csv(bytes(data))


def test_export_preflight_and_omissions(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for folder in (a, b):
        folder.mkdir()
    (a / "MDL0.bin").write_bytes(DATA)
    (b / "MDL0.bin").write_bytes(model(FULL[:-4]))
    with pytest.raises(ValueError, match="truncated node"):
        nodes.export(tmp_path)
    assert not (a / "translations.csv").exists()
    (b / "MDL0.bin").write_bytes(model(EMPTY))
    nodes.export(tmp_path)
    assert not (b / "translations.csv").exists()
    with pytest.raises(ValueError, match="no stored translations"):
        nodes.build(model(EMPTY), StringIO(nodes.export_csv(DATA)))
    with pytest.raises(ValueError, match="no models"):
        nodes.export(b)
    (a / "translations.csv").write_text("edited")
    with pytest.raises(ValueError, match="overwrite"):
        nodes.export(tmp_path)
    assert (a / "translations.csv").read_text() == "edited"


def test_reject_animation_table(tmp_path):
    (tmp_path / "JNT0.bin").write_bytes(b"J\0AC")
    (tmp_path / "translations.csv").write_text(nodes.export_csv(DATA))
    with pytest.raises(ValueError, match="translations require a model"):
        nsb.edited_blocks(tmp_path, "JNT0.bin", False)


def compact(flags=0x200, a=2048, b=-1024):
    return struct.pack("<HHhh", 0xF80D | flags, 0xBEEF, a, b)


def rotation_table(data):
    return list(csv.reader(StringIO(nodes.export_csv(data, "rotations"))))


def rotation_build(data, rows):
    stream = StringIO()
    csv.writer(stream).writerows(rows)
    stream.seek(0)
    return nodes.build(data, stream, "rotations")


@pytest.mark.parametrize("pivot", range(9))
@pytest.mark.parametrize("signs", range(8))
def test_pivot_and_signs(pivot, signs):
    flags = (pivot << 4) | (signs << 8)
    data = model(EMPTY, compact(flags, -32768, 32767))
    header, row = rotation_table(data)
    assert row[0] == "1"
    matrix = list(map(float, row[4:]))
    assert matrix[pivot] == (-1 if signs & 1 else 1)
    # Row-major indices from the ARM9 pivot table.
    slots = ["4578", "3568", "3467", "1278", "0268", "0167", "1245", "0235", "0134"]
    indices = list(map(int, slots[pivot]))
    b = 32767 / 4096
    assert [matrix[i] for i in indices] == [
        -8,
        b,
        -b if signs & 2 else b,
        8 if signs & 4 else -8,
    ]
    assert matrix.count(0) == 4
    assert rotation_build(data, [header, row]) == data


def test_rotations_and_translations_in_same_member(tmp_path):
    data = model(EMPTY, compact(), FULL)
    source = tmp_path / "test.lznsbmd"
    template = lz.compress(nsb.Resource(".lznsbmd", "Test", data).encode(), lz.LZ11)
    source.write_bytes(template)
    folder = tmp_path / "edit"
    nsb.export(source, folder)
    nodes.export(folder)
    nodes.export(folder, "rotations")
    assert nsb.rebuild(template, folder) == template
    header, pair, matrix = rotation_table(data)
    assert pair[3:] == [
        "m00/-B/A",
        "1",
        "0",
        "0",
        "0",
        "0.5",
        "-0.25",
        "0",
        "0.25",
        "0.5",
    ]
    assert matrix[3:5] == ["full", "-1"]
    pair[4:] = ["1", "0", "0", "0", "0", "1", "0", "-1", "0"]
    matrix[4:] = ["1", "0", "0", "0", "-1", "0", "0", "0", "-1"]
    with (folder / "rotations.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        csv.writer(stream).writerows([header, matrix, pair])
    vector = list(csv.reader(StringIO(nodes.export_csv(data))))
    vector[1][3:] = ["-1", "0", "1"]
    with (folder / "translations.csv").open("w", newline="") as stream:
        csv.writer(stream).writerows(vector)
    full = struct.pack(
        "<Hh3i8h", 0xF800, 4096, -4096, 0, 4096, 0, 0, 0, -4096, 0, 0, 0, -4096
    )
    expected = model(EMPTY, compact(a=0, b=4096), full + FULL[-24:])
    assert nsb.parse(nsb.rebuild(template, folder)).payload == expected


@pytest.mark.parametrize(
    "index,cell,value,message",
    [
        (1, 3, "full", "layout"),
        (1, 4, "-1", "compact"),
        (1, 5, "1", "compact"),
        (1, 8, "8", "range"),
        (1, 11, "-0.25", "compact"),
        (1, 12, "0", "compact"),
        (2, 4, "-8.01", "range"),
        (2, 12, "8", "range"),
        (2, 5, "", "decimal"),
    ],
)
def test_invalid_rotation_edits(index, cell, value, message):
    data = model(compact(), FULL)
    rows = rotation_table(data)
    rows[index][cell] = value
    with pytest.raises(ValueError, match=message):
        rotation_build(data, rows)


def test_rotation_source_and_omissions():
    data = model(compact(), FULL)
    rows = rotation_table(data)
    for changed in (
        model(compact(0x300), FULL),
        model(compact(b=0), FULL),
        model(compact(), FULL[:2] + bytes(2) + FULL[4:]),
        model(compact(), FULL[:16] + bytes(16) + FULL[32:]),
    ):
        with pytest.raises(ValueError, match="stale"):
            rotation_build(changed, rows)
    assert not nodes.export_csv(model(VECTOR), "rotations")
    with pytest.raises(ValueError, match="no stored rotations"):
        rotation_build(model(VECTOR), rows)
    with pytest.raises(ValueError, match="invalid rotation pivot"):
        rotation_table(model(compact(0x90)))


# The stored inverse of 82 differs from the rounded reciprocal (204600).
SCALES = struct.pack("<6i", 82, 0, 2048, 204595, 0, 8192)


def scale_rows(data):
    return list(csv.reader(StringIO(nodes.export_csv(data, "scales"))))


def scale_build(data, rows):
    stream = StringIO()
    csv.writer(stream).writerows(rows)
    stream.seek(0)
    return nodes.build(data, stream, "scales")


@pytest.mark.parametrize(
    "flags,prefix_size", [(0, 32), (2, 16), (3, 4), (8, 20), (9, 8)]
)
def test_scale_offset_and_auto_inverse(flags, prefix_size):
    prefix = struct.pack("<HH", 0xF800 | flags, 0xABCD) + bytes(range(prefix_size - 4))
    data = model(EMPTY, prefix + SCALES, VECTOR)
    header, row = scale_rows(data)
    assert row[:3] == ["1", "Part,1", SCALES.hex().upper()]
    assert row[3:] == ["0.02001953125", "0", "0.5", "49.949951171875", "0", "2"]
    assert scale_build(data, [header, row]) == data
    row[6] = "auto"
    recalculated = struct.pack("<6i", 82, 0, 2048, 204600, 0, 8192)
    assert scale_build(data, [header, row]) == model(
        EMPTY, prefix + recalculated, VECTOR
    )
    row[3:] = ["-3", "0.0001220703125", "0.0003662109375", "auto", "auto", "auto"]
    expected = struct.pack("<6i", -12288, 0, 2, -1365, 0, 8388608)
    assert scale_build(data, [header, row]) == model(EMPTY, prefix + expected, VECTOR)


def test_scale_and_inverse_limits():
    data = model(FULL)
    header, row = scale_rows(data)
    row[3:] = [
        "-524288",
        "524287.999755859375",
        "-0.000244140625",
        "524287.999755859375",
        "-524288",
        "auto",
    ]
    low, high = -(1 << 31), (1 << 31) - 1
    expected = struct.pack("<6i", low, high, -1, high, low, -(1 << 24))
    assert scale_build(data, [header, row]) == model(FULL[:-24] + expected)


def test_scale_table_in_combined_build(tmp_path):
    data = model(FULL, EMPTY, struct.pack("<HH", 3, 0) + SCALES)
    source = tmp_path / "scales.lznsbmd"
    template = lz.compress(nsb.Resource(".lznsbmd", "Test", data).encode(), lz.LZ11)
    source.write_bytes(template)
    folder = tmp_path / "split"
    nsb.export(source, folder)
    for kind in ("scales", "rotations", "translations"):
        nodes.export(folder, kind)
    assert nsb.rebuild(template, folder) == template
    header, first, last = scale_rows(data)
    last[5] = "4"
    last[8] = "auto"
    with (folder / "scales.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows([header, last, first])
    tail = struct.pack("<6i", 82, 0, 16384, 204595, 0, 1024)
    expected = model(FULL, EMPTY, struct.pack("<HH", 3, 0) + tail)
    assert nsb.parse(nsb.rebuild(template, folder)).payload == expected
    assert (folder / "MDL0.bin").read_bytes() == data


@pytest.mark.parametrize(
    "index,value,message",
    [
        (3, "auto", "decimal"),
        (5, "-524289", "range"),
        (6, "524288", "range"),
        (7, "", "decimal"),
        (8, "NaN", "decimal"),
    ],
)
def test_invalid_scale_fields(index, value, message):
    data = model(FULL)
    rows = scale_rows(data)
    rows[1][index] = value
    with pytest.raises(ValueError, match=f"line 2: .*{message}"):
        scale_build(data, rows)


def test_scale_source_and_omissions():
    data = model(FULL)
    rows = scale_rows(data)
    assert not nodes.export_csv(model(EMPTY, VECTOR), "scales")
    with pytest.raises(ValueError, match="no stored scales"):
        scale_build(model(EMPTY), rows)
    for index in (-24, -1):
        changed = bytearray(FULL)
        changed[index] ^= 1
        with pytest.raises(ValueError, match="stale"):
            scale_build(model(bytes(changed)), rows)
    other = model(FULL[:4] + bytes(12) + FULL[16:])
    assert scale_build(other, rows) == other
