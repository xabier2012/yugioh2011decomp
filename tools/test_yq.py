"""Synthetic YQ puzzles with all five card lists and both action source layouts."""

import json
import struct

import pytest
import ydq
import yq
from card_prop import CID_END, CID_FIRST, RECORD_COUNT

CIDS = {3500, 3510, 3520, 3530}
EMPTY = struct.pack("<2sHHHHB", b"YQ", 100, 200, 0, 0, 0)


def example():
    return (
        struct.pack("<2sHHH", b"YQ", 8000, 3000, 0xF881)
        + struct.pack("<HBI", 3500, 0x7F, 0x1234ABCD)
        + struct.pack("<HB", 3510, 0x20)
        + struct.pack("<BHH", 2, 3500, 3500)
        + struct.pack("<BH", 1, 3520)
        + struct.pack("<BH", 1, 3510)
        + struct.pack("<BH", 1, 3500)
        + struct.pack("<BH", 1, 3530)
        + struct.pack("<HHB", 0x400, 3510, 0x11)
        + bytes([3])
        + struct.pack("<BHBBH", 3, 3520, 1, 11, 0x1234)
        + struct.pack("<BHBBH", 10, 0, 0, 0, 0)
        + struct.pack("<BHBBH", 12, 0x701, 1, 2, 0)
    )


def test_known_layout():
    raw = example()
    text = yq.export_json(raw)
    assert yq.build_json(text, CIDS) == raw
    puzzle = json.loads(text)
    first, second = puzzle["players"]
    assert first["lp"] == 8000 and second["lp"] == 3000
    assert first["field"][0] == {
        "slot": 0,
        "cid": 3500,
        "face": 1,
        "turn": 1,
        "owner": 1,
        "flags": ["PARTICULAR", "SPECIALSUMMONED", "TRAPMONSTER"],
        "param": 0x1234ABCD,
    }
    assert first["field"][1]["slot"] == 7
    assert first["field"][1]["flags"] == ["CAPTURED"]
    assert first["hand"] == [3500, 3500]
    assert first["extra"] == [3520]
    assert first["deck"] == [3510]
    assert first["graveyard"] == [3500]
    assert first["banished"] == [3530]
    assert second["field"][0]["owner"] == 1
    assert second["field"][0]["param"] is None
    only_face, equipment, captured = puzzle["actions"]
    assert only_face == {
        "type": "ONLYFACE",
        "src_cid": 3520,
        "dst_player": 1,
        "dst_location": 11,
        "param": 0x1234,
    }
    assert equipment["type"] == "EQUIPMENT"
    assert captured["src_player"] == 1 and captured["src_location"] == 7
    first["field"].reverse()
    assert yq.pack(puzzle, CIDS) == raw


def test_resize_updates_both_masks_and_counts():
    puzzle = yq.parse(EMPTY)
    first, second = puzzle["players"]
    first["deck"] = [3510, 3500]
    second["hand"] = [3530]
    second["field"] = [
        {
            "slot": 2,
            "cid": 3520,
            "face": 1,
            "turn": 0,
            "owner": 0,
            "flags": [],
            "param": 0,
        }
    ]
    expected = (
        EMPTY[:6]
        + struct.pack("<HBHH", 0x2000, 2, 3510, 3500)
        + struct.pack("<HHBIBHB", 0x804, 3520, 0x45, 0, 1, 3530, 0)
    )
    assert yq.pack(puzzle, CIDS) == expected
    assert yq.parse(expected) == puzzle
    first["deck"].clear()
    second["field"].clear()
    second["hand"].clear()
    assert yq.pack(puzzle, CIDS) == EMPTY


def test_invalid_records():
    raw = example()
    for end in range(len(raw)):
        with pytest.raises(ValueError, match="truncated"):
            yq.parse(raw[:end])
    with pytest.raises(ValueError, match="trailing"):
        yq.parse(raw + b"\0")
    with pytest.raises(ValueError, match="header"):
        yq.parse(bytes(len(raw)))
    with pytest.raises(ValueError, match="attribute"):
        yq.parse(raw[:10] + b"\x80" + raw[11:])
    with pytest.raises(ValueError, match="action"):
        yq.parse(raw[:-7] + bytes(7))
    with pytest.raises(ValueError, match="noncanonical"):
        yq.export_json(EMPTY[:6] + b"\0\x08\0" + EMPTY[8:])


@pytest.mark.parametrize(
    "key,value,reason",
    [
        ("cid", 3501, "unknown card"),
        ("slot", 11, "slot"),
        ("face", True, "face"),
        ("turn", 1.0, "turn"),
        ("owner", 2, "owner"),
        ("flags", ["CAPTURED"], "flags"),
        ("flags", ["PARTICULAR"] * 2, "flags"),
        ("flags", [{}], "flags"),
        ("param", 1 << 32, "param"),
        ("extra_key", 0, "fields"),
    ],
)
def test_invalid_card(key, value, reason):
    puzzle = yq.parse(example())
    puzzle["players"][0]["field"][0][key] = value
    with pytest.raises(ValueError, match=reason):
        yq.pack(puzzle, CIDS)


@pytest.mark.parametrize(
    "key,value,reason",
    [
        ("lp", 0, "LP"),
        ("lp", 65536, "LP"),
        ("deck", [3500] * 59, "hand and deck"),
        ("hand", [0], "CID"),
        ("extra", [3510] * 16, "extra"),
        ("banished", {}, "array"),
        ("field", None, "field"),
        ("graveyard", [3501], "unknown card"),
    ],
)
def test_invalid_player(key, value, reason):
    puzzle = yq.parse(example())
    puzzle["players"][0][key] = value
    with pytest.raises(ValueError, match=reason):
        yq.pack(puzzle, CIDS)


@pytest.mark.parametrize(
    "index,key,value,reason",
    [
        (0, "type", "UNKNOWN", "action type"),
        (0, "src_cid", 3501, "unknown card"),
        (0, "dst_player", 2, "destination"),
        (0, "dst_location", 12, "destination"),
        (1, "src_location", -1, "source"),
        (2, "param", 65536, "param"),
        (2, "src_cid", 3500, "fields"),
    ],
)
def test_invalid_action(index, key, value, reason):
    puzzle = yq.parse(example())
    puzzle["actions"][index][key] = value
    with pytest.raises(ValueError, match=reason):
        yq.pack(puzzle, CIDS)


def test_duplicate_slot():
    puzzle = yq.parse(example())
    field = puzzle["players"][0]["field"]
    field.append(field[0].copy())
    with pytest.raises(ValueError, match="duplicate"):
        yq.pack(puzzle, CIDS)


def test_invalid_structure():
    puzzle = yq.parse(example())
    puzzle["actions"] *= 2
    with pytest.raises(ValueError, match="three actions"):
        yq.pack(puzzle)
    puzzle["players"].pop()
    with pytest.raises(ValueError, match="two players"):
        yq.pack(puzzle)
    with pytest.raises(ValueError, match="duplicate JSON key"):
        yq.build_json('{"players":[],"players":[]}', CIDS)


def test_tree_export_and_build(tmp_path):
    source = tmp_path / "source"
    folder = source / "puzzle"
    folder.mkdir(parents=True)
    (folder / "text.ydq").write_bytes(b"[DUEL QUESTION]\r\n[END]\r\n")
    template = folder / "test.ydq"
    template.write_bytes(example())
    dest = tmp_path / "questions"
    ydq.export(source, dest)
    ydq.export(source, dest, binary=True)
    assert (dest / "puzzle/text.ydq.txt").is_file()
    assert not (dest / "puzzle/text.ydq.json").exists()
    with pytest.raises(ValueError, match="overwrite"):
        ydq.export(source, dest, binary=True)
    ids = tmp_path / "ids.bin"
    table = bytearray((CID_END - CID_FIRST) * 2)
    for index in range(1, RECORD_COUNT):
        struct.pack_into("<H", table, index * 2, index)
    ids.write_bytes(table)
    output = tmp_path / "built.ydq"
    edited = dest / "puzzle/test.ydq.json"
    ydq.build(template, edited, ids, output)
    assert output.read_bytes() == example()
    edited.write_text(yq.export_json(EMPTY), encoding="utf-8-sig")
    ydq.build(template, edited, ids, output)
    assert output.read_bytes() == EMPTY
    assert template.read_bytes() == example()
