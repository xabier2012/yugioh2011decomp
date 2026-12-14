"""Synthetic card text and index checks. Run with python -m pytest tools/test_card_text.py."""

import json
import struct

import pytest
from card_text import build_files, export_lines

CIDS = [0, 0x0D48, 0x0D49]


def row(index, name, desc):
    return json.dumps(
        {
            "internal_id": index,
            "cid": f"0x{CIDS[index]:04X}",
            "name": name,
            "description": desc,
        }
    )


def test_index_uses_padded_byte_sizes_and_final_lengths():
    lines = [row(1, "abcd", ""), row(2, "x", "abc")]
    index, names, descs = build_files("e", CIDS, reversed(lines))
    assert names == bytes(8) + b"abcd\0\0\0\0x\0\0\0"
    assert descs == bytes(12) + b"abc\0"
    assert list(struct.iter_unpack("<II", index)) == [
        (4, 4),
        (8, 8),
        (16, 12),
        (20, 16),
    ]
    assert export_lines("e", CIDS, index, names, descs) == lines


@pytest.mark.parametrize(
    "language,text,raw",
    [
        ("g", "„A“", b"\x84A\x93"),
        ("f", "Œœ", b"\x8c\x9c"),
        ("i", "à", b"\xe0"),
        ("e", "\u009d", b"\x9d"),
        ("s", "ñ", b"\xf1"),
        ("j", "あ", b"\x82\xa0"),
        ("k", "가", b"\xb0\xa1"),
        ("r", "$Rあ(い)", b"$R\x82\xa0(\x82\xa2)"),
    ],
)
def test_encodings_and_line_endings(language, text, raw):
    lines = [row(1, text, "a\r\nb\rc"), row(2, "", "")]
    files = build_files(language, CIDS, lines)
    assert files[1][8 : 8 + len(raw)] == raw
    decoded = export_lines(language, CIDS, *files)
    assert list(map(json.loads, decoded)) == list(map(json.loads, lines))
    assert "\u009d" not in decoded[0]
    assert build_files(language, CIDS, decoded) == files


def test_byte_limits_include_the_terminator():
    lines = [row(1, "あ" * 39, "a" * 2047), row(2, "", "")]
    build_files("j", CIDS, lines)
    lines[0] = row(1, "あ" * 40, "")
    with pytest.raises(ValueError, match="name: .*80-byte"):
        build_files("j", CIDS, lines)
    build_files("r", CIDS, lines)
    lines[0] = row(1, "", "a" * 2048)
    with pytest.raises(ValueError, match="description: .*2048-byte"):
        build_files("e", CIDS, lines)


@pytest.mark.parametrize("name", ["bad\0text", "あ", 123])
def test_reject_invalid_names(name):
    with pytest.raises(ValueError, match="line 1, name"):
        build_files("s", CIDS, [row(1, name, "")])


def test_reject_bad_ids_and_duplicate_keys():
    first = row(1, "", "")
    for bad in (
        first.replace("0x0D48", "0x0D49"),
        first.replace("{", '{"name":"x",'),
        "{}",
    ):
        with pytest.raises(ValueError, match="line 1"):
            build_files("e", CIDS, [bad])
    with pytest.raises(ValueError, match="duplicate internal ID"):
        build_files("e", CIDS, [first, first])
    with pytest.raises(ValueError, match="found 1"):
        build_files("e", CIDS, [first])


def test_reject_wrong_sentinel_and_bad_padding():
    files = build_files("e", CIDS, [row(1, "a", ""), row(2, "", "")])
    index, names, descs = files
    with pytest.raises(ValueError, match="final offsets"):
        export_lines("e", CIDS, index, names + bytes(4), descs)
    with pytest.raises(ValueError, match="termination"):
        export_lines("e", CIDS, index, names[:8] + b"abcd" + names[12:], descs)
    with pytest.raises(ValueError, match="record 0"):
        export_lines("e", CIDS, index, names, b"x" + descs[1:])
