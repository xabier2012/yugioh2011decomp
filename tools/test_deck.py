"""Synthetic .ydc records in a PAC with deliberately unsorted names."""

import json
import struct

import pytest
from deck import build_archive, decode, read_decks
from pac import pack_pac, parse_pac

CIDS = {"0x1010", "0x2020"}
FIRST = b"header01" + struct.pack("<7H", 2, 0x1010, 0x1010, 1, 0x2020, 1, 0x1010)
SECOND = b"header02" + struct.pack("<4H", 1, 0x2020, 0, 0)
ARCHIVE = pack_pac([("z.ydc", FIRST), ("a.ydc", SECOND)])


def test_round_trip_preserves_order_headers_and_duplicates():
    headers, rows = read_decks(ARCHIVE, CIDS)
    assert rows[0] == {
        "name": "z.ydc",
        "main": ["0x1010", "0x1010"],
        "extra": ["0x2020"],
        "side": ["0x1010"],
    }
    assert rows[1]["extra"] == rows[1]["side"] == []
    assert build_archive(headers, CIDS, map(json.dumps, reversed(rows))) == ARCHIVE


def test_resize_updates_counts_and_shifts_following_lists():
    headers, rows = read_decks(ARCHIVE, CIDS)
    rows[0]["main"].pop()
    rows[0]["extra"].append("0x1010")
    rows[0]["side"] = []
    edited = build_archive(headers, CIDS, map(json.dumps, rows))
    expected = b"header01" + struct.pack("<6H", 1, 0x1010, 2, 0x2020, 0x1010, 0)
    assert parse_pac(edited) == [("z.ydc", expected), ("a.ydc", SECOND)]


@pytest.mark.parametrize(
    "data",
    [
        FIRST[:9],
        FIRST[:-1],
        SECOND[:-2],
        SECOND + b"\0",
        bytes(8) + struct.pack("<H", 61) + bytes(126),
    ],
)
def test_invalid_layout(data):
    with pytest.raises(ValueError, match="bad.ydc"):
        decode("bad.ydc", data, CIDS)


@pytest.mark.parametrize(
    "field,value",
    [
        ("main", ["0x1010"] * 61),
        ("extra", ["0x1010"] * 16),
        ("side", ["0x1010"] * 16),
        ("side", "0x1010"),
        ("main", ["0x0000"]),
        ("extra", [True]),
        ("name", "absent.ydc"),
        ("mainCount", 1),
    ],
)
def test_reject_invalid_edits(field, value):
    headers, rows = read_decks(ARCHIVE, CIDS)
    rows[1][field] = value
    with pytest.raises(ValueError, match="line 2"):
        build_archive(headers, CIDS, map(json.dumps, rows))


def test_require_each_name_exactly_once():
    headers, rows = read_decks(ARCHIVE, CIDS)
    with pytest.raises(ValueError, match="missing deck"):
        build_archive(headers, CIDS, [json.dumps(rows[0])])
    with pytest.raises(ValueError, match="duplicate deck"):
        build_archive(headers, CIDS, [json.dumps(rows[0])] * 2)
    with pytest.raises(ValueError, match="duplicate deck"):
        read_decks(pack_pac([("z.ydc", FIRST)] * 2), CIDS)
