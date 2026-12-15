"""Synthetic battle monster index, graphics and CSV checks."""

import csv
import io
import struct
import sys

import card_prop
import monbattle_index as index
import pac
import pac_inventory
import pytest


SLOTS = [0, 3801, *range(3801, 6359)]
CIDS = set(SLOTS[1:])
RAW = struct.pack("<2561H", 2560, *SLOTS)


def source():
    stream = io.StringIO()
    index.export(index.decode(RAW, CIDS), stream)
    return stream.getvalue()


def test_round_trip_preserves_duplicate_and_zero():
    text = source()
    assert text.startswith("slot,cid\n0,0\n1,3801\n2,3801\n")
    assert index.build(io.StringIO(text), CIDS) == RAW
    assert pac_inventory.editor("bin", index.MEMBER, ".bin", RAW) == "monbattle-index"


def test_edit_changes_only_one_slot():
    data = index.build(io.StringIO(source().replace("2,3801\n", "2,3802\n")), CIDS)
    assert data == RAW[:6] + struct.pack("<H", 3802) + RAW[8:]


@pytest.mark.parametrize("data", [
    RAW[:-1], RAW + b"\0", b"\0\0" + RAW[2:], RAW[:2] + b"\1" + RAW[3:],
    RAW[:4] + b"\0\0" + RAW[6:], RAW[:4] + struct.pack("<H", 3802) + RAW[6:],
    RAW[:-2] + b"\xff\xff",
])
def test_bad_layout(data):
    with pytest.raises(ValueError):
        index.decode(data)


@pytest.mark.parametrize("line", [
    "1,", "1, 3801", "1,3801,1", "1,３８０１", "1,-1", '1,"3801', "1,0xED9",
    "2,3801", "1,3803", "1,0", "1,9999", "1," + "1" * 5000,
])
def test_bad_row(line):
    with pytest.raises((csv.Error, ValueError)):
        index.build(io.StringIO(source().replace("1,3801\n", line + "\n")), CIDS)


def test_csv_requires_header_length_and_known_ids():
    text = source()
    for bad in (text[1:], text[:-10], text + "2560,6358\n"):
        with pytest.raises(ValueError):
            index.build(io.StringIO(bad), CIDS)
    with pytest.raises(ValueError, match="card_intid"):
        index.build(io.StringIO(text), CIDS - {3802})


def archives(first):
    return {
        index.GRAPHICS.format(i): pac.pack_pac([(name + ".lz5bg", b"x") for name in names])
        for i, names in enumerate([first, ["6400"], ["8000_r", "8000", "8000_l"]], 1)
    }


def test_standalone_and_pair_count_separately():
    files = archives(["6399", "0000_l", "0000_r"])
    assert index.graphics_slots(files) == [0, 6399, 6400, 8000, 8000]


def test_audit_reports_first_difference_even_for_valid_ids(monkeypatch):
    files = {
        index.ARCHIVE: pac.pack_pac([(index.MEMBER, RAW)]),
        "Data_arc_pac/bin2.pac": pac.pack_pac([("card_intid.bin", b"x")]),
    }
    monkeypatch.setattr(pac, "nitrofs_files", lambda rom: files)
    monkeypatch.setattr(card_prop, "cids_by_index", lambda ids: CIDS)
    images = SLOTS.copy()
    monkeypatch.setattr(index, "graphics_slots", lambda files: images)
    index.audit(b"")
    images[2] = 3802
    with pytest.raises(ValueError, match="slot 2: index has 3801, graphics yield 3802"):
        index.audit(b"")
    images.pop()
    with pytest.raises(ValueError, match="2559 slots"):
        index.audit(b"")


@pytest.mark.parametrize("first", [["0000_l"], ["3801_r"], ["6400"], ["name"], ["3801", "3801"]])
def test_reject_bad_graphics(first):
    with pytest.raises(ValueError):
        index.graphics_slots(archives(first))


def test_cli_refuses_to_clobber_inputs_and_validates_before_writing(monkeypatch, tmp_path):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["monbattle_index", *map(str, args)])
        index.main()

    ids = tmp_path / "card_intid.bin"
    mapping = bytearray((card_prop.CID_END - card_prop.CID_FIRST) * 2)
    for i in range(1, card_prop.RECORD_COUNT):
        struct.pack_into("<H", mapping, 2 * (i - 1), i | 0x8000)
    ids.write_bytes(mapping)
    raw = tmp_path / index.MEMBER
    raw.write_bytes(RAW)
    edit = tmp_path / "index.csv"
    output = tmp_path / "generated" / index.MEMBER
    run("export", raw, ids, edit)
    edit.write_bytes(b"\xef\xbb\xbf" + edit.read_bytes())
    run("build", edit, ids, output)
    edit.write_text("invalid", encoding="utf-8")
    for args in (("export", raw, ids, edit), ("build", edit, ids, ids),
                 ("build", edit, ids, edit), ("build", edit, ids, output)):
        with pytest.raises(SystemExit):
            run(*args)
    assert edit.read_text(encoding="utf-8") == "invalid"
    assert ids.read_bytes() == mapping
    assert output.read_bytes() == RAW
