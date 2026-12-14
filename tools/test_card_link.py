"""Synthetic card links. Run with python -m pytest tools/test_card_link.py."""

import struct
from io import StringIO

import pytest
from card_link import (
    LINK_COUNT,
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
