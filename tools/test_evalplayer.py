"""Synthetic EvalPlayer rows, selector aliases and profile limits."""

import io
import sys

import evalplayer as ev
import pac_inventory
import pytest


def source():
    return "\n".join([",".join(ev.COLUMNS)] + [f"{i},-5,5,0,0,0" for i in range(160)]) + "\n"


def test_export_edit_build(tmp_path, monkeypatch, capsys):
    raw = b"AKFFF\r\n" * 160
    member = tmp_path / ev.MEMBER
    member.write_bytes(raw)
    csv = tmp_path / "edit.csv"
    output = tmp_path / "rebuilt" / ev.MEMBER

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["evalplayer", *map(str, args)])
        ev.main()

    run("export", member, csv)
    assert csv.read_text() == source()
    assert ev.build(io.StringIO(source())) == raw
    assert pac_inventory.editor("bin", ev.MEMBER, ".bin", raw) == "evalplayer"
    csv.write_text(source().replace("159,-5,5", "159,-4,+4"), encoding="utf-8-sig")
    with pytest.raises(SystemExit):
        run("export", member, csv)
    run("preview", csv, 200, 20, 20, 20, 20, 20)
    assert "row 159, deltas (-4, 4, 0, 0, 0), result (16, 24, 20, 20, 20)" in capsys.readouterr().out
    run("build", csv, output)
    assert output.read_bytes() == raw[:-7] + b"BJFFF\r\n"
    assert member.read_bytes() == raw


def test_selectors():
    assert [ev.row_index(n) for n in (1, 32, 33, 40, 41, 48, 80, 192, 200)] == [
        0, 31, 32, 31, 32, 39, 63, 159, 159
    ]
    assert {ev.row_index(40 * block + i) for block in range(5) for i in range(1, 33)} == set(range(160))


@pytest.mark.parametrize("selector", [-1, 0, 193, 199, 201, 65535, 65536])
def test_bad_selector(selector):
    with pytest.raises(ValueError, match="outside"):
        ev.row_index(selector)


def test_atomic_limits():
    deltas = (-5, 5, 0, 0, 0)
    assert ev.apply((10, 35, 20, 20, 15), deltas) == (5, 40, 20, 20, 15)
    for values in ((9, 35, 20, 20, 16), (10, 36, 20, 20, 14), (10, 35, 20, 20, 4)):
        assert ev.apply(values, deltas) == values


@pytest.mark.parametrize("values", [(1, 2), (-1, 0, 0, 0, 0), (256, 0, 0, 0, 0)])
def test_bad_profile(values):
    with pytest.raises(ValueError, match="profile bytes"):
        ev.apply(values, (0,) * 5)


@pytest.mark.parametrize("record", [b"FFFFF\n", b"FFFFF\n\r", b"@LFFF\r\n", b"FFFFG\r\n"])
def test_malformed_binary(record):
    with pytest.raises(ValueError):
        ev.decode(b"FFFFF\r\n" * 159 + record)


@pytest.mark.parametrize("old,new", [
    ("row,", "id,"), ("0,-5,5,0,0,0\n", ""), ("1,-5,", "0,-5,"),
    ("-5,5,", "-6,6,"), ("-5,5,", "-5,4,"), ("-5,5,", "-5,"),
    ("-5,5,", "-5,5,0,"), ("-5,5,", "A,K,"), ("-5,5,", "-5,5.0,"),
    ("159,-5,5,0,0,0", "159,-5,5,0,0,0\n160,0,0,0,0,0"),
])
def test_malformed_csv(old, new):
    with pytest.raises(ValueError):
        ev.build(io.StringIO(source().replace(old, new, 1)))
