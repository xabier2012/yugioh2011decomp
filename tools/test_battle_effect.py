"""Check the per-CID battle effect editor with synthetic data."""

import io
import sys

import battle_effect as be
import pac_inventory
import pytest


def source():
    stream = io.StringIO()
    be.export(bytes([1]) * be.COUNT, stream)
    return stream.getvalue()


def test_round_trip_and_inventory():
    raw = bytes(be.EFFECTS[i % len(be.EFFECTS)] for i in range(5648))
    stream = io.StringIO()
    be.export(be.decode(raw), stream)
    assert stream.getvalue().splitlines()[:3] == ["cid,effect", "3801,1", "3802,2"]
    assert stream.getvalue().splitlines()[-1].startswith("9448,")
    stream.seek(0)
    assert be.build(stream) == raw
    assert pac_inventory.editor("bin", be.MEMBER, ".bin", raw) == "battle-effects"


def test_first_and_last_effects():
    rows = source().splitlines()
    rows[1] = "3801,31"
    rows[-1] = "9448,16"
    assert be.build(io.StringIO("\n".join(rows))) == b"\x1f" + b"\x01" * 5646 + b"\x10"


@pytest.mark.parametrize("size", [0, 5647, 5649])
def test_bad_length(size):
    with pytest.raises(ValueError, match="5648"):
        be.decode(bytes([1]) * size)


@pytest.mark.parametrize("value", [0, 3, 8, 10, 12, 17, 20, 26, 32, 255])
def test_unavailable_effects(value):
    with pytest.raises(ValueError, match="CID 3801"):
        be.decode(bytes([value]) + bytes([1]) * 5647)


@pytest.mark.parametrize("row", [
    "3800,1", "3802,1", "3801,3", "3801,0", "3801,-1", "3801,256", "3801, 1",
    "3801,1,2", "3801,", "3801", "3801,１", "",
])
def test_bad_row(row):
    with pytest.raises(ValueError):
        be.build(io.StringIO(source().replace("3801,1\n", row + "\n", 1)))


@pytest.mark.parametrize("change", ["header", "duplicate", "missing", "extra"])
def test_bad_structure(change):
    rows = source().splitlines()
    if change == "header":
        rows[0] = "effect,cid"
    elif change == "duplicate":
        rows[2] = rows[1]
    elif change == "missing":
        rows.pop()
    else:
        rows.append("9449,1")
    with pytest.raises(ValueError):
        be.build(io.StringIO("\n".join(rows)))


def test_cli_preserves_edits_and_rejects_bad_input(tmp_path, monkeypatch):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["battle_effect", *map(str, args)])
        be.main()

    binary = tmp_path / be.MEMBER
    binary.write_bytes(bytes([1]) * 5648)
    csv = tmp_path / "source.csv"
    run("export", binary, csv)
    csv.write_text(source().replace("3801,1\n", "3801,31\n"), encoding="utf-8-sig")
    with pytest.raises(SystemExit):
        run("export", binary, csv)
    output = tmp_path / "build" / be.MEMBER
    run("build", csv, output)
    assert output.read_bytes() == b"\x1f" + binary.read_bytes()[1:]
    with pytest.raises(SystemExit):
        run("build", csv, csv)
    csv.write_text("cid,effect\n3801,0\n")
    with pytest.raises(SystemExit):
        run("build", csv, output)
    assert output.read_bytes() == b"\x1f" + binary.read_bytes()[1:]
