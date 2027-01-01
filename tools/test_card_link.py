"""Synthetic card links. Run with python -m pytest tools/test_card_link.py."""

import struct
import sys
from io import StringIO

import card_prop
import pytest
from card_link import (
    LINK_COUNT,
    add_direct_link,
    build_links,
    export_links,
    format_target,
    parse_target,
    target_labels,
)

VALID_CIDS = {0x0D48, 0x0D49}


@pytest.mark.parametrize(
    "raw,kind,text",
    [
        (0, "name", "BlueEyesWhiteDragon"),
        (12, "name", "GenexController"),
        (13, "archetype", "TOON"),
        (53, "archetype", "40"),
        (124, "archetype", "111"),
        (125, "group", "125"),
        (158, "group", "158"),
        (0x0D49, "cid", "0x0D49"),
    ],
)
def test_target_boundaries(raw, kind, text):
    labels = target_labels()
    if kind == "archetype" and text.isdecimal():
        labels.pop(raw, None)  # Keep testing the fallback as more archetypes get names.
    assert format_target(raw, labels, VALID_CIDS) == (kind, text)
    assert parse_target(kind, text, labels, VALID_CIDS) == raw


def test_link_order_and_one_edit():
    rows = [(0x0D48, target) for target in (0, 13, 135, 0x0D49)]
    data = b"".join(struct.pack("<HH", *rows[i % 4]) for i in range(LINK_COUNT))
    out = StringIO()
    export_links(data, out, VALID_CIDS)
    header, *lines = out.getvalue().splitlines()
    assert header == "index,cid,kind,target"
    assert lines[1] == "1,0x0D48,archetype,TOON"
    lines.reverse()
    assert build_links(StringIO("\n".join([header, *lines])), VALID_CIDS) == data
    lines[-2] = "1,0x0D48,archetype,8"
    expected = bytearray(data)
    struct.pack_into("<H", expected, 6, 21)
    assert build_links(StringIO("\n".join([header, *lines])), VALID_CIDS) == expected


@pytest.mark.parametrize(
    "row",
    [
        "0,0x0D48,name,13",
        "0,0x0D48,archetype,112",
        "0,0x0D48,archetype,-1",
        "0,0x0D48,group,124",
        "0,0x0D48,group,159",
        "0,0x0D48,cid,0x0D50",
        "0,0x0D50,cid,0x0D48",
        "0,0x0D48,other,0",
        "1903,0x0D48,name,0",
    ],
)
def test_reject_invalid_links(row):
    with pytest.raises(ValueError, match="line 2:"):
        build_links(StringIO("index,cid,kind,target\n" + row), VALID_CIDS)


def test_require_every_record_once():
    header = "index,cid,kind,target\n"
    row = "0,0x0D48,group,125\n"
    with pytest.raises(ValueError, match="found 1"):
        build_links(StringIO(header + row), VALID_CIDS)
    with pytest.raises(ValueError, match="duplicate link index"):
        build_links(StringIO(header + row + row), VALID_CIDS)
    with pytest.raises(ValueError, match="link records"):
        export_links(bytes(4), StringIO(), VALID_CIDS)


def sample_links(*targets):
    rows = [f"{i},0x0D48,name,0" for i in range(LINK_COUNT)]
    for i, record in enumerate(targets):
        rows[i] = f"{i},{record}"
    return "index,cid,kind,target\n" + "\n".join(reversed(rows)) + "\n"


def test_add_link_command_preserves_input_and_existing_output(tmp_path, monkeypatch):
    source = tmp_path / "source.csv"
    ids = tmp_path / "card_intid.bin"
    output = tmp_path / "edited.csv"
    text = sample_links("3400,group,128")
    source.write_text(text, encoding="utf-8-sig")
    table = bytearray((card_prop.CID_END - card_prop.CID_FIRST) * 2)
    for index in range(1, card_prop.RECORD_COUNT):
        struct.pack_into("<H", table, 2 * (index - 1), index)
    ids.write_bytes(table)
    monkeypatch.setattr(sys, "argv", ["card_prop", "add-link", str(source), str(ids), str(output), "3400", "0x0D49"])
    card_prop.main()
    assert output.read_text(encoding="utf-8") == text.replace("0,3400,group,128", "0,0x0D48,cid,0x0D49")
    output.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        card_prop.main()
    assert output.read_bytes() == b"keep"
    assert source.read_text(encoding="utf-8-sig") == text


def test_reuse_first_single_member_group_in_index_order():
    text = sample_links("3400,group,130", "3400,group,0x82", "3400,group,128", "3400,group,125")
    edited, index = add_direct_link(text, VALID_CIDS, 3400, 3401)
    assert index == 2
    assert edited == text.replace("2,3400,group,128", "2,0x0D48,cid,0x0D49")
    data = bytearray(build_links(StringIO(text), VALID_CIDS))
    struct.pack_into("<HH", data, 4 * index, 3400, 3401)
    assert build_links(StringIO(edited), VALID_CIDS) == data
    with pytest.raises(ValueError, match="direct link"):
        add_direct_link(edited, VALID_CIDS, 3401, 3400)


@pytest.mark.parametrize(("records", "source", "target", "error"), [
    ([], 3400, 3401, "no single-member"),
    (["3400,group,125", "3401,group,125"], 3400, 3401, "already belong"),
    (["3400,cid,3401"], 3400, 3401, "direct link"),
    ([], 3400, 3400, "different"),
    ([], 3400, 3500, "unknown CID"),
    ([], 0x0ED8, 3400, "artwork"),
    ([], 3400, 0x142D, "artwork"),
])
def test_add_direct_link_rejects_ambiguous_or_unavailable_pairs(records, source, target, error):
    with pytest.raises(ValueError, match=error):
        add_direct_link(sample_links(*records), VALID_CIDS, source, target)
