"""Synthetic paired search tables and JSON Lines validation."""

import json
import struct

import card_kana as kana
import pac_inventory
import pytest
from card_prop import CID_END, CID_FIRST, RECORD_COUNT, cids_by_index


@pytest.fixture
def ids(tmp_path):
    data = bytearray((CID_END - CID_FIRST) * 2)
    for i in range(1, RECORD_COUNT):
        struct.pack_into("<H", data, (i - 1) * 2, i | 0xC000)
    path = tmp_path / "card_intid.bin"
    path.write_bytes(data)
    return path


def table(code):
    return kana.TABLE.pack(0, code, *([0] * (RECORD_COUNT - 2)))


def test_all_pairs(tmp_path, ids):
    source = tmp_path / "json"
    out = tmp_path / "build"
    for pair in kana.PAIRS:
        codes = (68, 114)
        if pair in ("j", "r", "base"):
            codes = (0x829F, 0x815B)
        elif pair == "k":
            codes = (0x8145, 0x83B6)
        for name, code in zip(kana.filenames(pair), codes):
            assert pac_inventory.editor("bin2", name, ".bin", b"") == "card-kana"
            assert pac_inventory.editor("bin", name, ".bin", b"") != "card-kana"
            (tmp_path / name).write_bytes(table(code))
    assert kana.filenames("base") == ("card_kana.bin", "card_kana2.bin")
    (tmp_path / "card_kana2.bin").write_bytes(b"")
    with pytest.raises(ValueError, match="8612-byte"):
        kana.export(tmp_path, source)
    assert not source.exists()
    (tmp_path / "card_kana2.bin").write_bytes(table(0x815B))
    kana.export(tmp_path, source)
    with pytest.raises(FileExistsError):
        kana.export(tmp_path, source)
    for pair in kana.PAIRS:
        path = source / f"card_kana_{pair}.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines()
        assert len(lines) == RECORD_COUNT - 1
        row = json.loads(lines[0])
        expected = ("D", "r")
        if pair in ("j", "r", "base"):
            expected = ("ぁ", "ー")
        elif pair == "k":
            expected = ("0x8145", "0x83B6")
        assert (row["first"], row["second"]) == expected
        assert json.loads(lines[-1])["second"] == ""
        kana.build(pair, path, ids, out)
        for name in kana.filenames(pair):
            assert (out / name).read_bytes() == (tmp_path / name).read_bytes()

    path = source / "card_kana_s.jsonl"
    edited = path.read_text(encoding="utf-8").replace('"D"', '"Z"')
    path.write_text(edited, encoding="utf-8-sig")
    kana.build("s", path, ids, out)
    assert (out / "card_kana1_s.bin").read_bytes() == table(ord("Z"))
    assert (out / "card_kana2_s.bin").read_bytes() == table(ord("r"))
    alias = out / "card_kana2_s.bin"
    alias.write_bytes(path.read_bytes())
    with pytest.raises(ValueError, match="overwrite"):
        kana.build("s", alias, ids, out)
    assert alias.read_bytes() == path.read_bytes()


@pytest.mark.parametrize("change", [
    {"internal_id": True}, {"internal_id": 2}, {"cid": "0x0000"},
    {"extra": 0}, {"first": "Dr"}, {"second": "ú"}, {"second": []},
])
def test_bad_row(ids, change):
    cids = cids_by_index(ids.read_bytes())
    row = dict(internal_id=1, cid=f"0x{CID_FIRST:04X}", first="D", second="r")
    with pytest.raises(ValueError, match="line 1"):
        kana.build_files("s", cids, [json.dumps(row | change)])


def test_invalid_tables(ids):
    cids = cids_by_index(ids.read_bytes())
    with pytest.raises(ValueError, match="duplicate JSON"):
        kana.build_files("s", cids, ['{"first":"A","first":"B"}'])
    with pytest.raises(ValueError, match="4305 cards"):
        kana.build_files("s", cids, [])
    with pytest.raises(ValueError, match="ID zero"):
        kana.export_lines("s", cids, table(0), b"\x01" + table(0)[1:])
    with pytest.raises(ValueError, match="unsupported key"):
        kana.export_lines("j", cids, table(0xFFFF), table(0))
