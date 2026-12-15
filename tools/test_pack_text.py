"""Synthetic tests for the three BYYP pack message files per language."""

import json
import struct

import pack_text as packs
import pytest


def row(i, name="", description=""):
    return json.dumps(
        {"id": i, "name": name, "description": description}, ensure_ascii=False
    )


def rows():
    return [row(i) for i in range(97)]


@pytest.mark.parametrize(
    "lang,suffix,name,encoded",
    [
        ("j", "jpn", "あ", b"\x82\xa0"),
        ("e", "eng", "test", b"test"),
        ("g", "ger", "„A“", b"\x84A\x93"),
        ("f", "fra", "œ", b"\x9c"),
        ("i", "ita", "à", b"\xe0"),
        ("s", "spa", "ñ", b"\xf1"),
        ("k", "kor", "가", b"\xb0\xa1"),
    ],
)
def test_language_and_final_entry(lang, suffix, name, encoded):
    assert packs.filenames(lang) == (
        f"pack_indx{suffix}.bin",
        f"pack_name{suffix}.bin",
        f"pack_desc{suffix}.bin",
    )
    lines = rows()
    lines[96] = row(96, name, "A\nB")
    index, names, descs = packs.build_files(lang, reversed(lines))
    assert index == b"".join(struct.pack("<II", 4 * i, 4 * i) for i in range(97))
    assert names == bytes(96 * 4) + encoded + bytes(4 - len(encoded) % 4)
    assert descs == bytes(96 * 4) + b"A\nB\0"
    assert packs.export_lines(lang, index, names, descs) == lines


def test_offsets_move_independently():
    lines = rows()
    lines[1] = row(1, "abcd")
    lines[2] = row(2, "", "12345678")
    index, names, descs = packs.build_files("e", lines)
    assert list(struct.iter_unpack("<II", index[:32])) == [
        (0, 0),
        (4, 4),
        (12, 8),
        (16, 20),
    ]
    assert struct.unpack_from("<II", index, 96 * 8) == (388, 392)
    assert names == bytes(4) + b"abcd" + bytes(384)
    assert descs == bytes(8) + b"12345678" + bytes(380)
    assert packs.export_lines("e", index, names, descs) == lines


@pytest.mark.parametrize(
    "bad",
    [
        "[]",
        '{"id":0,"name":""}',
        '{"id":0,"name":"","description":"","x":0}',
        '{"id":0,"id":1,"name":"","description":""}',
        row(1),
        row(False),
        row(-1),
        row(97),
        row(0, None),
        row(0, "x\0y"),
        row(0, "", "あ"),
    ],
)
def test_invalid_edits(bad):
    lines = rows()
    lines[0] = bad
    with pytest.raises(ValueError):
        packs.build_files("s", lines)


def test_missing_id():
    with pytest.raises(ValueError, match="expected 97"):
        packs.build_files("s", rows()[:-1])


@pytest.mark.parametrize(
    "i,a,b",
    [
        (0, 4, 0),
        (0, 0, 4),
        (1, 0, 4),
        (1, 4, 0),
        (1, 3, 4),
        (1, 4, 5),
        (96, 388, 384),
        (96, 384, 388),
    ],
)
def test_invalid_offsets(i, a, b):
    index, names, descs = packs.build_files("e", rows())
    bad = bytearray(index)
    struct.pack_into("<II", bad, 8 * i, a, b)
    with pytest.raises(ValueError):
        packs.export_lines("e", bad, names, descs)


def test_malformed_final_string_and_extra_index_pair():
    index, names, descs = packs.build_files("e", rows())
    for bad in (index[:-8], index + struct.pack("<II", len(names), len(descs))):
        with pytest.raises(ValueError, match="97 pack index"):
            packs.export_lines("e", bad, names, descs)
    for bad in [b"abcd", b"a\0b\0", bytes(8), b"\x81\0\0\0"]:
        with pytest.raises(ValueError, match="ID 96"):
            packs.export_lines("e", index, names, descs[:-4] + bad)


def test_export_subset_and_build(tmp_path):
    source = tmp_path / "bin"
    source.mkdir()
    folder = tmp_path / "edits"
    original = packs.build_files("s", rows())
    for path, data in zip(packs.filenames("s"), original):
        (source / path).write_bytes(data)
    packs.export(source, folder, "s")
    path = folder / "pack_text_s.jsonl"
    assert path.read_text(encoding="utf-8").splitlines() == rows()
    edited = rows()
    edited[96] = row(96, "ñ", "nuevo")
    path.write_text("\n".join(edited), encoding="utf-8-sig")
    with pytest.raises(ValueError, match="overwrite"):
        packs.export(source, folder, "s")
    packs.build("s", path, folder)
    assert tuple(
        (folder / p).read_bytes() for p in packs.filenames("s")
    ) == packs.build_files("s", edited)
    with pytest.raises(ValueError, match="overwrite"):
        packs.build("s", folder / "pack_namespa.bin", folder)
    assert tuple((source / p).read_bytes() for p in packs.filenames("s")) == original
