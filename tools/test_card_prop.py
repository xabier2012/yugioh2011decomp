"""Synthetic card table records. Run with python -m pytest tools/test_card_prop.py."""

import csv
import re
import struct
from io import StringIO
from pathlib import Path

import pytest
from card_prop import (
    CID_END,
    CID_FIRST,
    GENRES,
    LABELS,
    PACKS,
    PASSWORDS,
    PASSWORD_COSTS,
    PROPERTIES,
    RECORD_COUNT,
    build_table,
    export_csv,
)


@pytest.fixture(scope="module")
def table():
    # Exercise both flags in the CID lookup and all ten high bits in CardProp.
    ids = bytearray((CID_END - CID_FIRST) * 2)
    data = bytearray(8 * RECORD_COUNT)
    for i in range(1, RECORD_COUNT):
        struct.pack_into("<H", ids, (i - 1) * 2, i | 0xC000)
        first = (CID_FIRST + i - 1) | (511 << 14) | (510 << 23)
        second = (
            1 | (16 << 1) | (2 << 6) | (9 << 10) | (5 << 14) | (12 << 17) | (1023 << 22)
        )
        struct.pack_into("<II", data, 8 * i, first, second)
    out = StringIO()
    export_csv(data, out)
    return data, ids, out.getvalue().splitlines()


def test_sorted_csv_round_trip_and_one_stat_change(table):
    data, ids, lines = table
    assert (
        lines[1]
        == "1,0x0D48,?,5100,1,TUNER_EFFECT,DARK,9,QUICK_PLAY,BEAST_WARRIOR,1023"
    )
    reordered = "\n".join([lines[0], *reversed(lines[1:])])
    assert build_table(StringIO(reordered), ids) == data
    changed = reordered.replace("1,0x0D48,?,", "1,0x0D48,1000,")
    expected = data.copy()
    struct.pack_into("<I", expected, 8, CID_FIRST | (100 << 14) | (510 << 23))
    assert build_table(StringIO(changed), ids) == expected


@pytest.mark.parametrize(
    "field,value",
    [
        ("atk", "5110"),
        ("def", "-10"),
        ("atk", "123"),
        ("level", "16"),
        ("type", "UNKNOWN"),
        ("race", "32"),
        ("unk_04_0", "2"),
        ("unk_04_22", "1024"),
        ("cid", "0x0D49"),
        ("internal_id", "0"),
    ],
)
def test_invalid_edit_reports_line_and_column(table, field, value):
    _, ids, lines = table
    row = next(csv.reader([lines[1]]))
    row[PROPERTIES.columns.index(field)] = value
    with pytest.raises(ValueError, match=f"line 2, {field}:"):
        build_table(StringIO(lines[0] + "\n" + ",".join(row)), ids)


def test_incomplete_or_duplicate_table(table):
    _, ids, lines = table
    with pytest.raises(ValueError, match="found 1"):
        build_table(StringIO("\n".join(lines[:2])), ids)
    with pytest.raises(ValueError, match="duplicate ID"):
        build_table(StringIO("\n".join([*lines[:2], lines[1]])), ids)


def test_labels_match_card_header():
    header = (Path(__file__).resolve().parents[1] / "include/card.h").read_text(
        encoding="utf-8"
    )
    for field, names in LABELS.items():
        assert (
            re.findall(rf"^\s*CARD_{field.upper()}_(\w+),", header, re.MULTILINE)
            == names
        )


@pytest.mark.parametrize(
    "layout,record,fields",
    [
        (PACKS, bytes([2, 4, 17, 81, 32, 1, 2, 3]), "2,4,17,81,32,197121"),
        (PASSWORDS, struct.pack("<I", 1234), "00001234"),
        (PASSWORDS, bytes(4), "00000000"),
        (PASSWORD_COSTS, struct.pack("<H", 150), "150"),
        (PASSWORD_COSTS, struct.pack("<H", 65535), "65535"),
        (GENRES, bytes(8), ""),
        (GENRES, struct.pack("<II", 0x80000001, 0x80000001), "0 31 32 63"),
    ],
)
def test_tables_without_embedded_cids(table, layout, record, fields):
    ids = table[1].copy()
    # The first CID now names the second record and vice versa.
    struct.pack_into("<HH", ids, 0, 0x4002, 0x8001)
    data = bytes(len(record)) + record * (RECORD_COUNT - 1)
    out = StringIO()
    export_csv(data, out, layout, ids)
    lines = out.getvalue().splitlines()
    assert lines[1] == f"1,0x0D49,{fields}"
    assert lines[2] == f"2,0x0D48,{fields}"
    lines[1], lines[2] = lines[2], lines[1]
    assert build_table(StringIO("\n".join(lines)), ids, layout) == data


@pytest.mark.parametrize("value", ["-1", "65536", "1.5", ""])
def test_invalid_cost(table, value):
    rows = StringIO(f"internal_id,cid,cost\n1,0x0D48,{value}\n")
    with pytest.raises(ValueError, match="line 2, cost"):
        build_table(rows, table[1], PASSWORD_COSTS)


@pytest.mark.parametrize("value", ["-1", "123456789", "12.5", "0x12", ""])
def test_invalid_password(table, value):
    rows = StringIO(f"internal_id,cid,password\n1,0x0D48,{value}\n")
    with pytest.raises(ValueError, match="line 2, password"):
        build_table(rows, table[1], PASSWORDS)


def test_oversized_pack_id(table):
    header = ",".join(PACKS.columns)
    rows = StringIO(f"{header}\n1,0x0D48,0,0,0,256,32,0\n")
    with pytest.raises(ValueError, match="line 2, pack_0"):
        build_table(rows, table[1], PACKS)


@pytest.mark.parametrize("value", ["-1", "64", "1 5 1", "0x0F"])
def test_invalid_genre(table, value):
    rows = StringIO(f"internal_id,cid,genres\n1,0x0D48,{value}\n")
    with pytest.raises(ValueError, match="line 2, genres"):
        build_table(rows, table[1], GENRES)


@pytest.mark.parametrize("bad_index", [0, 2, RECORD_COUNT])
def test_ambiguous_or_incomplete_cid_map(table, bad_index):
    ids = table[1].copy()
    struct.pack_into("<H", ids, 0, bad_index)
    with pytest.raises(ValueError, match="card_intid.bin"):
        export_csv(bytes(RECORD_COUNT * 4), StringIO(), PASSWORDS, ids)
