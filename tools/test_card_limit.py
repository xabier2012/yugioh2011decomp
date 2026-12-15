"""Synthetic Forbidden and Limited Lists with explicit little-endian fields."""

import json
import struct
import sys

import card_limit
import pytest
from card_limit import decode, encode

CIDS = {"0x2020", "0x1010", "0x1111", "0x2222"}
DATA = struct.pack("<7H", 3, 12, 0x1234, 2, 0x6020, 0x1010, 0x9111)


def test_round_trip_preserves_order_header_and_two_bit_limits():
    record = decode(DATA)
    assert record == {
        "textIndex": 12,
        "code": 0x1234,
        "flags": 2,
        "entries": [
            {"cid": "0x2020", "limit": 1},
            {"cid": "0x1010", "limit": 0},
            {"cid": "0x1111", "limit": 2},
        ],
    }
    assert encode(json.loads(json.dumps(record)), CIDS) == DATA
    record["entries"].append({"cid": "0x2222", "limit": 3})
    assert encode(record, CIDS) == b"\x04\x00" + DATA[2:] + b"\x22\xe2"
    record["entries"].clear()
    assert encode(record, CIDS) == b"\0\0" + DATA[2:8]


def test_maximum_entry_count():
    data = struct.pack("<4H", 248, 0, 0, 0) + b"".join(
        struct.pack("<H", cid) for cid in range(0x2000, 0x2000 + 248)
    )
    record = decode(data)
    cids = {entry["cid"] for entry in record["entries"]}
    assert encode(record, cids) == data
    record["entries"].append({"cid": "0x2222", "limit": 1})
    with pytest.raises(ValueError, match="248"):
        encode(record, cids | {"0x2222"})


@pytest.mark.parametrize(
    "raw",
    [DATA[:7], DATA[:-1], DATA + b"\0", struct.pack("<H", 249) + bytes(6 + 249 * 2)],
)
def test_invalid_record_size(raw):
    with pytest.raises(ValueError):
        decode(raw)


@pytest.mark.parametrize(
    "field, value",
    [
        ("textIndex", -1),
        ("flags", 65536),
        ("code", True),
        ("count", 3),
        ("entries", None),
    ],
)
def test_invalid_header(field, value):
    with pytest.raises(ValueError):
        encode({**decode(DATA), field: value}, CIDS)


@pytest.mark.parametrize(
    "field, value",
    [
        ("cid", "0x0000"),
        ("cid", "0x1010"),
        ("cid", []),
        ("limit", -1),
        ("limit", 4),
        ("limit", False),
        ("limit", 1.0),
        ("extra", 0),
    ],
)
def test_invalid_entry(field, value):
    record = decode(DATA)
    record["entries"][2][field] = value
    with pytest.raises(ValueError, match="entry 2"):
        encode(record, CIDS)


@pytest.mark.parametrize("art", ["0x0ED8", "0x0F13", "0x1303", "0x142D"])
def test_reject_unreachable_artwork_cids(art):
    record = decode(DATA)
    record["entries"][0]["cid"] = art
    with pytest.raises(ValueError, match="base CID"):
        encode(record, CIDS | {art})


def test_export_checks_all_files_before_writing(tmp_path, monkeypatch):
    monkeypatch.setattr(
        card_limit, "cids_by_index", lambda _: [0, 0x1010, 0x2020, 0x1111]
    )
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin2").mkdir()
    (tmp_path / "bin2" / "card_intid.bin").write_bytes(b"")
    for stem in card_limit.LISTS:
        (tmp_path / "bin" / f"{stem}.bin").write_bytes(DATA)
    target = tmp_path / "limits"
    target.mkdir()
    existing = target / "limit201009.json"
    existing.write_text("custom", encoding="utf-8")
    with pytest.raises(ValueError, match="overwrite"):
        card_limit.export_lists(tmp_path, target)
    assert list(target.iterdir()) == [existing]
    assert existing.read_text(encoding="utf-8") == "custom"


def test_build_protects_input(tmp_path, monkeypatch):
    monkeypatch.setattr(
        card_limit, "cids_by_index", lambda _: [0, 0x1010, 0x2020, 0x1111]
    )
    source = tmp_path / "limit.json"
    ids = tmp_path / "ids.bin"
    ids.write_bytes(b"ids")
    source.write_text(json.dumps(decode(DATA)), encoding="utf-8")
    monkeypatch.setattr(
        sys, "argv", ["card_limit", "build", str(source), str(ids), str(ids)]
    )
    with pytest.raises(ValueError, match="overwrite"):
        card_limit.main()
    assert ids.read_bytes() == b"ids"
