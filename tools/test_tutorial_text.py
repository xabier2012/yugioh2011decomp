"""Synthetic tests for the tutorial dialogue index and text codecs."""

import json
import struct
import sys

import pytest
import tutorial_text as tutorial


def rows(first=""):
    return [json.dumps({"id": i, "text": first if i == 0 else ""}) for i in range(730)]


@pytest.mark.parametrize(
    "language,text,raw",
    [
        ("e", "test", b"test"),
        ("s", "ñ–", b"\xf1\x96"),
        ("f", "œ", b"\x9c"),
        ("g", "„A“", b"\x84A\x93"),
        ("i", "à", b"\xe0"),
        ("j", "あ", b"\x82\xa0"),
        ("k", "가", b"\xb0\xa1"),
    ],
)
def test_dialogue(language, text, raw):
    lines = rows("@2" + text + "@0\n")
    data = tutorial.build_file(language, reversed(lines))
    block = b"@2" + raw + b"@0\n"
    block += bytes(4 - len(block) % 4)
    assert struct.unpack_from("<4I", data) == (
        0x16D0,
        len(block),
        0x16D0 + len(block),
        4,
    )
    assert struct.unpack_from("<II", data, 729 * 8) == (len(data) - 4, 4)
    assert data[0x16D0:] == block + bytes(729 * 4)
    exported = tutorial.export_lines(language, data)
    assert all("\n" not in line for line in exported)
    assert list(map(json.loads, exported)) == list(map(json.loads, lines))
    assert tutorial.build_file(language, exported) == data


def test_read_limit_includes_terminator():
    assert len(tutorial.encode_text("j", "あ" * 511 + "X")) == 1024
    with pytest.raises(ValueError, match="1024"):
        tutorial.encode_text("j", "あ" * 512)


@pytest.mark.parametrize(
    "line",
    [
        "[]",
        '{"id":0}',
        '{"id":0,"text":"","extra":0}',
        '{"id":0,"id":0,"text":""}',
        '{"id":true,"text":""}',
        '{"id":-1,"text":""}',
        '{"id":730,"text":""}',
        '{"id":0,"text":false}',
        '{"id":0,"text":"a\\u0000b"}',
        '{"id":0,"text":"あ"}',
    ],
)
def test_invalid_line(line):
    with pytest.raises(ValueError, match="s, line 1"):
        tutorial.build_file("s", [line])


def test_ids_must_be_complete_and_unique():
    lines = rows()
    with pytest.raises(ValueError, match="duplicate tutorial text ID"):
        tutorial.build_file("e", lines + lines[:1])
    with pytest.raises(ValueError, match="expected 730"):
        tutorial.build_file("e", lines[:-1])


@pytest.mark.parametrize("offset,size", [(0, 4), (0x16D4, 4), (0x16D0, 0), (0x16D0, 3)])
def test_bad_entry(offset, size):
    data = tutorial.build_file("e", rows())
    with pytest.raises(ValueError, match="range at ID 0"):
        tutorial.export_lines("e", struct.pack("<II", offset, size) + data[8:])


def test_invalid_binary():
    data = tutorial.build_file("e", rows("abcd"))
    for bad in [data[:100], data[:-1], data + bytes(4)]:
        with pytest.raises(ValueError):
            tutorial.export_lines("e", bad)
    for block in (bytes(8), b"abcdefgh", b"\0abcdef\0", b"abcd\x81\0\0\0"):
        with pytest.raises(ValueError, match="e, ID 0"):
            tutorial.export_lines("e", data[:0x16D0] + block + data[0x16D8:])


def test_cli_preserves_inputs(tmp_path, monkeypatch):
    source = tmp_path / "tuto_text_s.bin"
    data = tutorial.build_file("s", rows("ñ"))
    source.write_bytes(data)
    folder = tmp_path / "dialogue"
    path = folder / "tuto_text_s.jsonl"
    monkeypatch.setattr(
        sys, "argv", ["tool", "export", str(tmp_path), str(folder), "--language", "s"]
    )
    tutorial.main()
    path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8-sig")
    edited = path.read_bytes()
    with pytest.raises(ValueError, match="overwrite"):
        tutorial.main()
    monkeypatch.setattr(sys, "argv", ["tool", "build", "s", str(path), str(path)])
    with pytest.raises(ValueError, match="overwrite"):
        tutorial.main()
    assert path.read_bytes() == edited
    sys.argv[-1] = str(folder / source.name)
    tutorial.main()
    assert (folder / source.name).read_bytes() == data
