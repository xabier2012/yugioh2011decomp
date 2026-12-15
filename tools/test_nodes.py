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
