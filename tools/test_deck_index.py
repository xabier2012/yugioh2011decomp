"""Synthetic tests for the deck filename pair in BYYP bin.pac."""

import csv
import struct

import deck_index as index
import pac
import pac_inventory
import pytest


def test_rebuild_updates_offsets_and_preserves_case_and_duplicates(tmp_path):
    archive = tmp_path / "deck.pac"
    archive.write_bytes(pac.pack_pac([("a.ydc", b"a"), ("abc.ydc", b"b")]))
    source = tmp_path / "bin"
    source.mkdir()
    (source / index.INDEX).write_bytes(struct.pack("<254H", *range(0, 508, 2)))
    (source / index.NAMES).write_bytes(b"A\0" * 253)
    path = tmp_path / "decks.csv"
    index.export(source, index.deck_names(archive.read_bytes()), path)
    with pytest.raises(FileExistsError):
        index.export(source, {"a.ydc"}, path)
    result = tmp_path / "generated"
    index.build(path, archive, result)
    for name in (index.INDEX, index.NAMES):
        assert (source / name).read_bytes() == (result / name).read_bytes()
    rows = list(csv.reader(path.read_text().splitlines()))
    assert rows[0] == ["index", "stem"]
    rows[1][1] = "AbC"
    rows[-1][1] = "a"
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows(rows)
    index.build(path, archive, result)
    assert (result / index.NAMES).read_bytes() == b"AbC\0" + b"A\0" * 251 + b"a\0"
    assert struct.unpack("<254H", (result / index.INDEX).read_bytes()) == (
        0, *range(4, 510, 2)
    )


@pytest.mark.parametrize("stem", ["", "../a", "foo.ydc", "a,b", "a\0b", "é", "a/b", "a b"])
def test_invalid_stem(stem):
    with pytest.raises(ValueError, match="invalid deck stem"):
        index.pack([stem] * 253, {stem + ".ydc"})


def test_path_buffer_includes_terminator():
    stem = "A" * 22
    index.pack([stem] * 253, {stem.lower() + ".ydc"})
    with pytest.raises(ValueError, match="32-byte"):
        index.pack([stem + "a"] * 253, {stem.lower() + "a.ydc"})
    with pytest.raises(ValueError, match="absent"):
        index.pack(["unknown"] * 253, {"different.ydc"})


@pytest.mark.parametrize("csv_text,error", [
    ("stem,index\n", "header"),
    ("index,stem\n1,A\n", "index 0"),
    ("index,stem\n0,A\n0,B\n", "index 1"),
    ("index,stem\n0,A,B\n", "index 0"),
    ("index,stem\n0,A\n", "expected 253"),
])
def test_bad_csv_never_updates_outputs(tmp_path, csv_text, error):
    path = tmp_path / "index.csv"
    path.write_text(csv_text)
    archive = tmp_path / "deck.pac"
    archive.write_bytes(pac.pack_pac([("a.ydc", b"a")]))
    (tmp_path / index.NAMES).write_bytes(b"keep")
    with pytest.raises(ValueError, match=error):
        index.build(path, archive, tmp_path)
    assert (tmp_path / index.NAMES).read_bytes() == b"keep"
    assert not (tmp_path / index.INDEX).exists()


def test_bad_offsets_and_strings():
    decks = {"a.ydc"}
    offsets, names = index.pack(["a"] * 253, decks)
    for bad in (offsets[:-2], b"\1" + offsets[1:], offsets[:-2] + b"\0\0"):
        with pytest.raises(ValueError, match="size|offset"):
            index.unpack(bad, names, decks)
    for bad in (b"AA", b"\0\0"):
        with pytest.raises(ValueError, match="terminated"):
            index.unpack(offsets, bad + names[2:], decks)
    with pytest.raises(ValueError, match="terminated"):
        index.unpack(offsets[:2] + b"\x04\0" + offsets[4:], names, decks)


def test_inventory_requires_bin_archive():
    for name in (index.INDEX, index.NAMES):
        assert pac_inventory.editor("bin", name, ".bin", b"") == "deck-index"
        assert pac_inventory.editor("bin2", name, ".bin", b"") == ""
