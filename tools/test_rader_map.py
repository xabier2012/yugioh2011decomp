"""Synthetic minimap records and malformed inputs."""

import io
import struct
import sys

import pac_inventory
import pytest
import rader_map as maps


def table():
    return b"".join(
        struct.pack("<h8shhh", i or 60, f"abc{i:02}_r".encode(), 450, -45, 70)
        for i in range(60)
    )


def test_export_edit_rebuild(tmp_path, monkeypatch):
    source = tmp_path / maps.MEMBER
    source.write_bytes(table())
    csv = tmp_path / "edit.csv"
    output = tmp_path / "generated" / maps.MEMBER
    monkeypatch.setattr(sys, "argv", ["rader_map", "export", str(source), str(csv)])
    maps.main()
    text = csv.read_text()
    assert text.startswith("key,divisor,origin_x,origin_z\nabc00_r,450,-45,70\n")
    assert maps.build(io.StringIO(text)) == table()
    csv.write_text(text.replace("abc59_r,450,-45,70", "abc59_r,1,32767,-32768"))
    with pytest.raises(SystemExit):
        maps.main()
    monkeypatch.setattr(sys, "argv", ["rader_map", "build", str(csv), str(output)])
    maps.main()
    assert output.read_bytes() == table()[:-6] + b"\x01\x00\xff\x7f\x00\x80"
    assert pac_inventory.editor("bin", maps.MEMBER, ".bin", table()) == "rader-map"


@pytest.mark.parametrize("offset,value", [
    (0, 59), (1, 1), (16, 0), (9, 1), (2, 0), (11, 0xFF),
])
def test_bad_record(offset, value):
    data = bytearray(table())
    data[offset] = value
    with pytest.raises(ValueError):
        maps.decode(data)


def test_partial_table():
    with pytest.raises(ValueError, match="60 records"):
        maps.decode(table()[:-1])


def test_extra_row():
    lines = [",".join(map(str, row)) for row in maps.decode(table())]
    with pytest.raises(ValueError, match="only 60"):
        maps.build(io.StringIO("\n".join([",".join(maps.COLUMNS)] + lines + ["abc60_r,1,0,0"])))


@pytest.mark.parametrize("replacement", [
    "", "abc01_r,450,-45,70", "abc000_r,450,-45,70", "abc00_r,0,-45,70",
    "abc00_r,32768,-45,70", "abc00_r,1,-32769,70", "abc00_r,1,0,32768",
    "abc00_r,1,2", "abc00_r,1,2,3,4", "abc00_r,NaN,2,3",
])
def test_bad_csv(replacement):
    lines = [",".join(map(str, row)) for row in maps.decode(table())]
    lines[0:1] = [replacement] if replacement else []
    with pytest.raises(ValueError):
        maps.build(io.StringIO("\n".join([",".join(maps.COLUMNS)] + lines)))
