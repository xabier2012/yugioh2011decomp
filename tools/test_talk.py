"""Synthetic fixtures for the four Talk files per BYYP language."""

import json
import struct

import pytest
import talk


def row(i, text=""):
    return json.dumps({"id": i, "text": text}, ensure_ascii=False)


EMPTY = [row(i) for i in range(5012)]
INDEX = b"".join(struct.pack("<I", i) for i in range(5013))
DATA = bytes(5012)


@pytest.mark.parametrize(
    "lang,text,encoded",
    [
        ("j", "あ", b"\x82\xa0"),
        ("e", "test", b"test"),
        ("g", "„A“", b"\x84A\x93"),
        ("f", "œ", b"\x9c"),
        ("i", "à", b"\xe0"),
        ("s", "ñ", b"\xf1"),
        ("k", "가", b"\xb0\xa1"),
    ],
)
def test_unpadded_text_and_final_offset(lang, text, encoded):
    lines = EMPTY.copy()
    lines[0] = row(0, "A\r\nB")
    lines[-1] = row(5011, text)
    files = talk.build_files(lang, reversed(lines), INDEX, DATA)
    index, data, cat, same = files
    assert data == b"A\r\nB\0" + bytes(5010) + encoded + b"\0"
    assert struct.unpack_from("<3I", index) == (0, 5, 6)
    assert struct.unpack_from("<II", index, 5011 * 4) == (5015, len(data))
    assert len(cat) == 6 + 29 * 177 and len(same) == 28 * 177
    assert talk.export_lines(lang, *files) == lines


@pytest.mark.parametrize("lang,last", [("e", 115), ("s", 98)])
def test_latest_group_per_entry_including_empty_text(lang, last):
    lines = EMPTY.copy()
    for g in (0, 1, 7, 22, 99):
        i = 56 + 28 * g + 27
        lines[i] = row(i, "shared")
    lines[56 + 28 * 2 + 27] = row(56 + 28 * 2 + 27, "other")
    _, _, cat, same = talk.build_files(lang, lines, INDEX, DATA)
    assert cat[:6] == struct.pack("<3H", 6, 28, 177)
    assert cat[6:] == (bytes([last]) + b"\xff" * 176) * 27 + bytes(
        [1, 2, last]
    ) + b"\xff" * (174 + 177)
    active = (set(range(99)) - {7, 22}) | {last}
    empty = bytes(last if g in active else 255 for g in range(177))
    assert same == empty * 27 + bytes([1, 1, 2]) + empty[3:]


def test_korean_original_shift_only_for_unmodified_text():
    shifted = INDEX[: 2080 * 4] + b"".join(
        struct.pack("<I", i + 1) for i in range(2080, 5013)
    )
    original = talk.build_files("k", reversed(EMPTY), shifted, DATA)
    assert original[:2] == (shifted, DATA)
    assert talk.export_lines("k", *original) == EMPTY
    lines = EMPTY.copy()
    lines[2080] = row(2080, "가")
    files = talk.build_files("k", lines, shifted, DATA)
    assert struct.unpack_from("<3I", files[0], 2079 * 4) == (2079, 2080, 2083)
    assert files[0][-4:] == struct.pack("<I", 5014)
    assert talk.export_lines("k", *files) == lines
    with pytest.raises(ValueError, match="offsets"):
        talk.build_files("s", EMPTY, shifted, DATA)
    with pytest.raises(ValueError, match="offsets"):
        talk.build_files("k", EMPTY, INDEX[:-4] + shifted[-4:], DATA)


@pytest.mark.parametrize("field", range(4))
def test_reject_damaged_member(field):
    files = list(talk.build_files("e", EMPTY, INDEX, DATA))
    files[field] = files[field][:-1]
    with pytest.raises(ValueError):
        talk.export_lines("e", *files)


@pytest.mark.parametrize(
    "line",
    [
        row(0, "a\0b"),
        row(False),
        row(-1),
        row(5012),
        row(0, "가"),
        row(0, "A" * 2048),
        row(0, 1),
        '{"id":0,"text":"","text":"x"}',
    ],
)
def test_reject_invalid_lines(line):
    with pytest.raises(ValueError, match="line 1"):
        talk.build_files("e", [line, *EMPTY[1:]], INDEX, DATA)


def test_duplicate_or_missing_ids():
    with pytest.raises(ValueError, match="line 2: invalid or duplicate"):
        talk.build_files("j", [row(1), row(1)], INDEX, DATA)
    with pytest.raises(ValueError, match="5012 texts"):
        talk.build_files("j", EMPTY[:-1], INDEX, DATA)


def test_exact_buffer_limit():
    lines = EMPTY.copy()
    lines[0] = row(0, "A" * 2047)
    assert talk.build_files("e", lines, INDEX, DATA)[1].startswith(b"A" * 2047 + b"\0")


def test_export_and_build_protect_inputs(tmp_path):
    files = talk.build_files("s", EMPTY, INDEX, DATA)
    paths = [tmp_path / name for name in talk.filenames("s")]
    for path, data in zip(paths, files):
        path.write_bytes(data)
    talk.export(tmp_path, tmp_path, "s")
    source = tmp_path / "talk_s.jsonl"
    with pytest.raises(ValueError, match="overwrite"):
        talk.export(tmp_path, tmp_path, "s")
    with pytest.raises(ValueError, match="overwrite"):
        talk.build("s", source, *paths[:2], tmp_path)
    output = tmp_path / "generated"
    talk.build("s", source, *paths[:2], output)
    assert tuple((output / p.name).read_bytes() for p in paths) == files
