import json
import struct

import name_filter as bw
import pac_inventory
import pytest


def tables():
    return {
        "e": ["!abc"] + ["b"] * 1444 + ["é\x83"],
        "j": ["Ａ"] + ["あ"] * 553 + ["漢字"],
    }


def test_offsets_order_and_duplicates():
    e, j = tables().values()
    index, text = bw.pack("e", e)
    assert index[:6] == struct.pack("<3H", 0, 5, 7)
    assert index[-2:] == struct.pack("<H", len(text))
    assert text.endswith(b"b\0\xe9\x83\0")
    assert bw.unpack("e", index, text) == e
    index, text = bw.pack("j", j)
    assert len(index) == 1110
    assert index[-2:] == struct.pack("<H", len(text) - 6)
    assert text.endswith("漢字".encode("shift_jis") + b"\0\0")
    assert bw.unpack("j", index, text) == j
    # Compare Shift JIS bytes, not Unicode code points.
    assert j[0] > j[1]


def test_export_and_rebuild(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    for table, rows in tables().items():
        for name, data in zip(bw.filenames(table), bw.pack(table, rows)):
            (source / name).write_bytes(data)
            assert pac_inventory.editor("bin", name, ".bin", b"") == "name-filter"
            assert pac_inventory.editor("bin2", name, ".bin", b"") == ""
    path = tmp_path / "edit.json"
    bw.export(source, path)
    assert b"\\u0083" in path.read_bytes()
    with pytest.raises(FileExistsError):
        bw.export(source, path)
    output = tmp_path / "generated"
    bw.build(path, output)
    for name in bw.MEMBERS:
        assert (output / name).read_bytes() == (source / name).read_bytes()

    rows = json.loads(path.read_text(encoding="utf-8"))
    rows["e"][0] += "def"
    rows["j"][0] += "Ｂ"
    path.write_text(json.dumps(rows), encoding="utf-8-sig")
    bw.build(path, output)
    for table, delta in (("e", 3), ("j", 2)):
        index, text = bw.filenames(table)
        old = struct.unpack_from("<H", (source / index).read_bytes(), 2)[0]
        new = (output / index).read_bytes()
        assert struct.unpack_from("<H", new, 2)[0] == old + delta
        assert bw.unpack(table, new, (output / text).read_bytes()) == rows[table]


@pytest.mark.parametrize("table,value", [
    ("e", None), ("e", 1), ("e", ""), ("e", "a\0b"), ("e", "あ"),
    ("j", "ｱ"), ("j", "a"), ("j", "Ａa"), ("j", "🙂"),
])
def test_bad_entry(table, value):
    rows = tables()[table]
    rows[0] = value
    with pytest.raises(ValueError, match=rf"{table}\[0\]"):
        bw.pack(table, rows)


@pytest.mark.parametrize("table", ["e", "j"])
def test_invalid_layout(table):
    rows = tables()[table]
    with pytest.raises(ValueError, match="array"):
        bw.pack(table, rows[:-1])
    with pytest.raises(ValueError, match="out of order"):
        bw.pack(table, rows[::-1])
    with pytest.raises(ValueError, match="16-bit"):
        bw.pack(table, [rows[0] * 100] * len(rows))
    index, text = bw.pack(table, rows)
    for bad in (index[2:], index + b"\0\0", b"\x01" + index[1:], b"\0" * 4 + index[4:]):
        with pytest.raises(ValueError):
            bw.unpack(table, bad, text)
    for bad in (text[:-1], text + b"\0", text[:-1] + b"x"):
        with pytest.raises(ValueError):
            bw.unpack(table, index, bad)


@pytest.mark.parametrize("content", ['[]', '{}', '{"e":[],"e":[],"j":[]}', '{"e":[],"j":[],"x":1}'])
def test_invalid_json_shape(tmp_path, content):
    path = tmp_path / "edit.json"
    path.write_text(content)
    with pytest.raises(ValueError):
        bw.build(path, tmp_path)


def test_add_prefix_preserves_distinct_entries(tmp_path):
    source = tmp_path / "source.json"
    output = tmp_path / "edited.json"
    rows = tables()
    rows["e"] = ["!abc", "!abc"] + [f"x{i:04}" for i in range(1444)]
    bw.write_tables(source, rows)
    original = source.read_bytes()
    bw.add_prefix(source, output, "AÄÃÑ\x8c")
    edited = bw.read_tables(output)
    assert source.read_bytes() == original
    assert edited["j"] == rows["j"]
    assert edited["e"] == ["!abc", "aäÃñ¬", *rows["e"][2:]]
    with pytest.raises(FileExistsError):
        bw.add_prefix(source, output, "aaa")
    with pytest.raises(ValueError, match="already present"):
        bw.add_prefix(source, tmp_path / "other.json", "!ABC")
    with pytest.raises(ValueError, match="no duplicate"):
        bw.add_prefix(output, tmp_path / "other.json", "aaa")
    assert not (tmp_path / "other.json").exists()


@pytest.mark.parametrize("value", ["", "a b", "a\0b", "a" * 21, "あ"])
def test_bad_prefix(tmp_path, value):
    source = tmp_path / "source.json"
    output = tmp_path / "edited.json"
    bw.write_tables(source, tables())
    with pytest.raises(ValueError, match="prefix"):
        bw.add_prefix(source, output, value)
    assert not output.exists()


def test_validate_both_before_writing(tmp_path):
    rows = tables()
    path = tmp_path / "edit.json"
    rows["j"].pop()
    path.write_text(json.dumps(rows))
    first = tmp_path / bw.MEMBERS[0]
    first.write_bytes(b"keep")
    with pytest.raises(ValueError, match="555"):
        bw.build(path, tmp_path)
    assert first.read_bytes() == b"keep"
    first.write_text(json.dumps(tables()))
    with pytest.raises(ValueError, match="overlapping"):
        bw.build(first, tmp_path)
