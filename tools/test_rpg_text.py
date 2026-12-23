"""Synthetic tests for the two RPG message archives."""

import json
import struct
import sys
from pathlib import Path

import pac
import pytest
import rpg_text as rpg

INDEX = struct.pack("<3I", 0, 4, 8)


def row(i, text):
    return json.dumps({"id": i, "text": text}, ensure_ascii=False)


@pytest.mark.parametrize(
    "language,text,encoded",
    [
        ("e", "test", b"test"),
        ("f", "œ", b"\x9c"),
        ("g", "„A“", b"\x84A\x93"),
        ("i", "è", b"\xe8"),
        ("s", "ñ–", b"\xf1\x96"),
        ("j", "あ", b"\x82\xa0"),
        ("k", "가", b"\xb0\xa1"),
    ],
)
def test_offsets_are_bytes_and_include_a_sentinel(language, text, encoded):
    lines = [row(0, "@M" + text + "\r\n@F\n"), row(1, "")]
    index, data = rpg.build_files(language, INDEX, reversed(lines))
    raw = b"@M" + encoded + b"\r\n@F\n"
    block = raw + bytes(4 - len(raw) % 4)
    assert data == block + bytes(4)
    assert index == struct.pack("<3I", 0, len(block), len(block) + 4)
    assert rpg.export_lines(language, index, data) == lines
    assert rpg.build_files(language, index, lines) == (index, data)


def test_padded_limits_depend_on_the_original_slot():
    template = struct.pack("<4I", 0, 4, 8, 356)
    lines = [row(0, ""), row(1, "あ" * 127 + "x"), row(2, "a" * 347)]
    index, data = rpg.build_files("j", template, lines, system=True)
    assert index == struct.pack("<4I", 0, 4, 260, 608)
    assert len(data) == 608
    with pytest.raises(ValueError, match="256 bytes"):
        rpg.build_files("j", template, [lines[0], row(1, "あ" * 128), lines[2]])
    with pytest.raises(ValueError, match="348 bytes"):
        rpg.build_files("j", template, [*lines[:2], row(2, "a" * 348)], system=True)


@pytest.mark.parametrize("language,text", [("e", "x" * 30), ("j", "あ" * 15), ("k", "가" * 15)])
def test_dialogue_names_count_encoded_bytes_without_pac_padding(language, text):
    template = struct.pack("<302I", *range(0, 302 * 4, 4))
    lines = [row(i, "") for i in range(301)]
    lines[299] = row(299, "x" * 255)
    lines[300] = row(300, text)
    _, data = rpg.build_files(language, template, reversed(lines), system=True)
    assert data[-3:] == text.encode({"j": "cp932", "k": "cp949"}.get(language, "ascii"))[-1:] + bytes(2)
    lines[300] = row(300, text + "x")
    with pytest.raises(ValueError, match="system name 300 exceeds 30 encoded bytes"):
        rpg.build_files(language, template, lines, system=True)
    rpg.build_files(language, template, lines)


def test_dialogue_names_and_debug_exceptions():
    assert len(rpg.SYSTEM_NAMES) == 230
    lines = [row(i, "") for i in range(5250)]
    sizes = [4] * len(lines)
    for i in (4011, 4019):
        sizes[i] = 104
        lines[i] = row(i, "x" * 103)
    index = [0]
    for size in sizes:
        index.append(index[-1] + size)
    template = struct.pack(f"<{len(index)}I", *index)
    rebuilt, _ = rpg.build_files("e", template, lines, system=True)
    assert rebuilt == template
    for i, size in ((0, 31), (11, 31), (4011, 104), (4019, 104), (5160, 31), (5249, 31)):
        original = lines[i]
        lines[i] = row(i, "a" * size)
        with pytest.raises(ValueError, match=f"system name {i} exceeds"):
            rpg.build_files("e", template, lines, system=True)
        lines[i] = original


def test_overlay_37_system_labels_have_a_smaller_buffer():
    template = struct.pack("<610I", *range(0, 610 * 4, 4))
    lines = [row(i, "") for i in range(609)]
    lines[574] = row(574, "x" * 100)
    for i in (573, 590, 596, 607):
        lines[i] = row(i, "x" * 63)
        rpg.build_files("e", template, lines, system=True)
        lines[i] = row(i, "x" * 64)
        with pytest.raises(ValueError, match="64 bytes"):
            rpg.build_files("e", template, lines, system=True)
        rpg.build_files("e", template, lines)
        lines[i] = row(i, "")


@pytest.mark.parametrize(
    "index",
    [
        b"",
        bytes(4),
        INDEX[:-1],
        struct.pack("<2I", 4, 8),
        struct.pack("<2I", 0, 5),
        struct.pack("<3I", 0, 4, 4),
        struct.pack("<3I", 0, 8, 4),
    ],
)
def test_invalid_offsets(index):
    with pytest.raises(ValueError):
        rpg.offsets(index)


@pytest.mark.parametrize(
    "data", [bytes(4), bytes(12), b"abcd" + bytes(4), b"a\0b\0" + bytes(4)]
)
def test_bad_text_or_sentinel(data):
    with pytest.raises(ValueError):
        rpg.export_lines("e", INDEX, data)


@pytest.mark.parametrize(
    "lines",
    [
        [row(0, "")],
        [row(0, ""), row(0, "")],
        [row(0, ""), row(2, "")],
        [row(True, ""), row(0, "")],
        [row(0, ""), row(1, "あ")],
        [row(0, ""), row(1, "a\0b")],
        [row(0, ""), '{"id":1,"text":"","text":"x"}'],
    ],
)
def test_bad_edits(lines):
    with pytest.raises(ValueError):
        rpg.build_files("e", INDEX, lines)


@pytest.mark.parametrize(
    "name", ["bad01_x.jsonl", "s.jsonl", "a_b_s.jsonl", "bad01_s.bin"]
)
def test_bad_name(name):
    with pytest.raises(ValueError):
        rpg.filenames(Path(name))


def test_tree_export_and_build(tmp_path):
    source = tmp_path / "source"
    output = tmp_path / "edit"
    (source / rpg.INDEX).mkdir(parents=True)
    (source / rpg.TEXT).mkdir()
    idx = source / rpg.INDEX / "system_idx_j.bin"
    template = idx.with_name("bad01_idx_s.bin")
    template.write_bytes(INDEX)
    idx.write_bytes(INDEX)
    (source / rpg.TEXT / "bad01_txt_s.bin").write_bytes(b"\xf1" + bytes(7))
    with pytest.raises(FileNotFoundError):
        rpg.export(source, output)
    assert not output.exists()
    rpg.export(source, output, "s")
    path = output / "bad01_s.jsonl"
    assert list(output.iterdir()) == [path]
    assert path.read_text(encoding="utf-8").splitlines() == [row(0, "ñ"), row(1, "")]
    with pytest.raises(ValueError, match="overwrite"):
        rpg.export(source, output, "s")
    path.write_text(row(0, "abcd") + "\n" + row(1, "x"), encoding="utf-8-sig")
    with pytest.raises(ValueError, match="expected template"):
        rpg.build(path, idx, output)
    with pytest.raises(ValueError, match="overwrite"):
        rpg.build(path, template, template.parent)
    rpg.build(path, template, output)
    assert (output / template.name).read_bytes() == struct.pack("<3I", 0, 8, 12)
    assert (output / "bad01_txt_s.bin").read_bytes() == b"abcd" + bytes(4) + b"x\0\0\0"


def test_replacement_list(tmp_path, monkeypatch):
    folder = tmp_path / "generated files"
    folder.mkdir()
    original = tmp_path / "original.pac"
    original.write_bytes(pac.pack_pac([("a", b"a"), ("b", b"b")]))
    output = tmp_path / "edited.pac"
    rsp = tmp_path / "input.rsp"
    a, b = folder / "a", folder / "b"
    a.write_bytes(b"edited")
    b.write_bytes(b"extra")
    argv = [
        "pac",
        "pack",
        str(original),
        str(tmp_path),
        str(output),
        "--replace-list",
        str(rsp),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    for bad in [{}, [False], [str(a), str(a)], [str(folder / "other")]]:
        rsp.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            pac.main()
    rsp.write_text(json.dumps([str(a), str(b)]))
    assert pac.main() == 0
    assert pac.parse_pac(output.read_bytes()) == [("a", b"edited"), ("b", b"extra")]
    argv[4] = str(rsp)
    with pytest.raises(ValueError, match="overwrite"):
        pac.main()
