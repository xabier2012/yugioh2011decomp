"""Synthetic tests for the two groups of weighted deck diagnosis slots."""

import csv
import io
import struct
import sys

import card_prop
import deck_diagnosis as dd
import pac_inventory
import pytest


CIDS = [*range(3400, 7703), 9401, 9448]
VALUES = (1, 255, 95, 1, 255, 4, 111, 4, 65)
RAW = b"".join(struct.pack("<H9B", cid, *VALUES) for cid in CIDS)


def source():
    stream = io.StringIO()
    dd.export(dd.decode(RAW, CIDS), stream)
    return stream.getvalue()


def test_round_trip_holes_repeats_and_tail():
    assert len(RAW) == 47355
    text = source()
    assert text.splitlines()[1] == "3400,1,255,95,1,255,4,111,4,65"
    assert text.splitlines()[-1].startswith("9448,")
    assert dd.build(io.StringIO(text), CIDS) == RAW
    assert pac_inventory.editor("bin", dd.MEMBER, ".bin", RAW) == "deck-diagnosis"


def test_changes_only_requested_slots():
    lines = source().splitlines()
    lines[1] = "3400,255,255,95,1,255,4,111,4,100"
    lines[-1] = "9448,1,255,95,1,255,4,111,255,0"
    expected = bytearray(RAW)
    expected[2], expected[10] = 255, 100
    expected[-2:] = b"\xff\0"
    assert dd.build(io.StringIO("\n".join(lines)), CIDS) == expected


@pytest.mark.parametrize("pos,value", [
    (2, 0), (3, 96), (4, 254), (5, 97), (6, 3), (7, 112), (8, 0), (9, 254),
    (10, 1), (10, 101), (10, 255),
])
def test_bad_value(pos, value):
    raw = bytearray(RAW)
    raw[pos] = value
    with pytest.raises(ValueError, match="CID 3400"):
        dd.decode(raw)


@pytest.mark.parametrize("raw", [
    RAW[1:], RAW + b"\0", RAW[11:], RAW + RAW[-11:], RAW[:11] + RAW[:-11],
    RAW[:-22] + struct.pack("<H", 9402) + RAW[-20:],
])
def test_bad_layout(raw):
    with pytest.raises(ValueError):
        dd.decode(raw)


@pytest.mark.parametrize("field", ["", "-1", "256", "0x1", "１", " 1", "5.0", "1,2", "1" * 5000])
def test_reject_invalid_fields(field):
    with pytest.raises(ValueError):
        dd.build(io.StringIO(source().replace("3400,1,", f"3400,{field},", 1)), CIDS)


@pytest.mark.parametrize("text", [
    "", "CID,a,b", "3400,0", "3400,1,255,95,1,255,4,111,4,65", '"3400',
])
def test_bad_or_short_csv(text):
    with pytest.raises((csv.Error, ValueError)):
        dd.build(io.StringIO(",".join(dd.COLUMNS) + "\n" + text), CIDS)


def test_card_set_must_match():
    wrong = CIDS.copy()
    wrong[-1] -= 1
    with pytest.raises(ValueError, match="card_intid"):
        dd.decode(RAW, wrong)
    with pytest.raises(ValueError, match="order"):
        dd.build(io.StringIO(source()), wrong)


def test_cli_validates_ids_before_writing(monkeypatch, tmp_path):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["deck_diagnosis", *map(str, args)])
        dd.main()

    ids = tmp_path / "card_intid.bin"
    mapping = bytearray((card_prop.CID_END - card_prop.CID_FIRST) * 2)
    for index, cid in enumerate(reversed(CIDS), 1):
        struct.pack_into("<H", mapping, 2 * (cid - card_prop.CID_FIRST), index | 0x8000)
    ids.write_bytes(mapping)
    raw = tmp_path / dd.MEMBER
    raw.write_bytes(RAW)
    edit = tmp_path / "source.csv"
    output = tmp_path / "nested" / dd.MEMBER
    run("export", raw, ids, edit)
    edit.write_bytes(b"\xef\xbb\xbf" + edit.read_bytes())
    run("build", edit, ids, output)
    assert output.read_bytes() == RAW
    edit.write_text("invalid", encoding="utf-8")
    for args in (("export", raw, ids, edit), ("build", edit, ids, output),
                 ("build", edit, ids, ids), ("build", edit, ids, edit)):
        with pytest.raises(SystemExit):
            run(*args)
    assert edit.read_text(encoding="utf-8") == "invalid"
    assert output.read_bytes() == RAW
    assert ids.read_bytes() == mapping
