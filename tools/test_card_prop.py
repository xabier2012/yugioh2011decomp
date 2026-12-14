"""Synthetic property records. Run with python -m pytest tools/test_card_prop.py."""

import csv
import re
import struct
from io import StringIO
from pathlib import Path

import pytest
from card_prop import (
    CID_END,
    CID_FIRST,
    COLUMNS,
    LABELS,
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
    row[COLUMNS.index(field)] = value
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
