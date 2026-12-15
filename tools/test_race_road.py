"""Synthetic road members for the RACE CSV editor."""

import csv
import struct

import lz
import pac
import pac_inventory
import pytest
import race_road as road

NAME = "raceroaddatatbl01_00.lzbin"
OTHER = "racegimmickdata1.lzbin"
RAW = struct.pack("<36i", -(1 << 31), *range(-17, 17), (1 << 31) - 1)


@pytest.fixture
def files(tmp_path):
    source = tmp_path / "RACE"
    source.mkdir()
    template = source / NAME
    template.write_bytes(lz.compress(RAW, lz.LZ11))
    (source / OTHER).write_bytes(lz.compress(bytes(76), lz.LZ11))
    output = tmp_path / "roads"
    road.export(source, output)
    table = output / (NAME + ".csv")
    assert list(output.iterdir()) == [table]
    return template, table, tmp_path / "result" / NAME


def test_round_trip_and_signed_edit(files):
    template, table, output = files
    road.rebuild(template, table, output)
    assert output.read_bytes() == template.read_bytes()
    with table.open() as stream:
        header, first, last = csv.reader(stream)
    assert first[:3] == [NAME, "0", "-2147483648"]
    assert last[-1] == "2147483647"
    last[header.index("edge_b_z")] = "-123456"
    with table.open("w", newline="") as stream:
        csv.writer(stream).writerows([header, first, last])
    road.rebuild(template, table, output)
    expected = bytearray(RAW)
    struct.pack_into("<i", expected, 72 + 0x38, -123456)
    assert lz.decompress(output.read_bytes()) == expected


@pytest.mark.parametrize(
    "change,error",
    [
        (lambda rows: rows[0].reverse(), "header"),
        (lambda rows: rows.pop(), "expected 2 records"),
        (lambda rows: rows.append(rows[1]), "expected only 2"),
        (lambda rows: rows[1].pop(), "columns"),
        (lambda rows: rows[1].__setitem__(0, OTHER), "record 0"),
        (lambda rows: rows[2].__setitem__(1, "0"), "record 1"),
        (lambda rows: rows[1].__setitem__(2, "2147483648"), "axis0_x"),
        (lambda rows: rows[2].__setitem__(3, "-2147483649"), "axis0_y"),
        (lambda rows: rows[1].__setitem__(-1, "1.5"), "center_z"),
    ],
)
def test_invalid_edits_preserve_output(files, change, error):
    template, table, output = files
    with table.open() as stream:
        rows = list(csv.reader(stream))
    change(rows)
    with table.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    output.parent.mkdir()
    output.write_bytes(b"previous")
    with pytest.raises(ValueError, match=error):
        road.rebuild(template, table, output)
    assert output.read_bytes() == b"previous"


def test_protect_sources(files):
    template, table, _ = files
    for path in (table, template):
        with pytest.raises(ValueError, match="separate"):
            road.rebuild(template, table, path)
    with pytest.raises(ValueError, match="overwrite"):
        road.export(template, table)
    with pytest.raises(ValueError, match="road table name"):
        road.export(template.with_name(OTHER), table.with_suffix(".other"))


@pytest.mark.parametrize("size", [0, 71, 73])
def test_bad_record_size(size):
    with pytest.raises(ValueError, match="72-byte"):
        road.row_count(bytes(size))


def test_inventory_uses_archive_and_member_name():
    blob = lz.compress(RAW, lz.LZ11)
    rows = pac_inventory.inventory(
        {
            road.ARCHIVE: pac.pack_pac(
                [(NAME, blob), (OTHER, lz.compress(bytes(76), lz.LZ11))]
            ),
            "Data_arc_pac/Other.pac": pac.pack_pac([(NAME, blob)]),
        }
    )
    assert {(r.archive, r.member, r.access, r.options) for r in rows} == {
        (road.ARCHIVE, NAME, "editor", "race-roads"),
        (road.ARCHIVE, OTHER, "editor", "race-gimmicks"),
        ("Data_arc_pac/Other.pac", NAME, "raw", "lz"),
    }
