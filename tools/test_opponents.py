"""Exercise the two fixed BYYP tables without game assets."""

import io
import sys

import opponents as op
import pac_inventory
import pytest


def tables():
    offsets = bytes(i % 7 for i in range(301))
    status = b"".join(
        op.RECORD.pack(i, 1000, 0 if i in (0, 1, 277) else 42, 1, 2, 3, 4, 5, 4010)
        for i in range(301)
    )
    return {op.CHARACTER: offsets, op.STATUS: status}


def source():
    stream = io.StringIO()
    files = tables()
    op.export(files[op.CHARACTER], files[op.STATUS], stream)
    return stream.getvalue()


def test_round_trip_and_inventory():
    assert op.build(io.StringIO(source()), {4010}) == tables()
    for name, raw in tables().items():
        assert pac_inventory.editor("bin", name, ".bin", raw) == "opponents"


def test_edit_last_row():
    text = source().splitlines()
    text[-1] = "300,6,65535,176,255,0,1,3,7,0"
    files = op.build(io.StringIO("\n".join(text)), {4010})
    assert files[op.CHARACTER] == tables()[op.CHARACTER][:-1] + b"\x06"
    assert files[op.STATUS][:-12] == tables()[op.STATUS][:-12]
    assert files[op.STATUS][-12:] == bytes.fromhex("2c 01 ff ff b0 ff 00 01 03 07 00 00")


@pytest.mark.parametrize("name", op.MEMBERS)
@pytest.mark.parametrize("delta", [-1, 1])
def test_bad_length(name, delta):
    raw = tables()[name]
    with pytest.raises(ValueError):
        op.decode(name, raw[:-1] if delta < 0 else raw + b"\0")


@pytest.mark.parametrize("column,value", [
    (0, "4"), (0, "03"), (1, "7"), (1, "-1"), (2, "65536"), (2, "0x41"),
    (3, "0"), (3, "177"), (4, "256"), (5, "-2"), (6, " 3"), (7, "1.5"),
    (8, ""), (9, "4011"),
])
def test_reject_invalid_field(column, value):
    text = source().splitlines()
    fields = text[4].split(",")
    fields[column] = value
    text[4] = ",".join(fields)
    with pytest.raises(ValueError):
        op.build(io.StringIO("\n".join(text)), {4010})


@pytest.mark.parametrize("index", [0, 1, 277])
def test_reserved_selectors(index):
    raw = bytearray(tables()[op.STATUS])
    raw[12 * index + 4] = 1
    with pytest.raises(ValueError, match="selector"):
        op.decode(op.STATUS, raw)


def test_invalid_structure():
    text = source()
    for bad in (text.replace("row,", "id,"), text.rsplit("\n", 2)[0], text + text.splitlines()[-1]):
        with pytest.raises(ValueError):
            op.build(io.StringIO(bad), {4010})
    with pytest.raises(ValueError, match="ID"):
        op.decode(op.STATUS, bytes(301 * 12))
    with pytest.raises(ValueError, match="offset"):
        op.decode(op.CHARACTER, bytes(300) + b"\x07")


def test_commands(tmp_path, monkeypatch):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["opponents", *map(str, args)])
        op.main()

    csv = tmp_path / "edit.csv"
    ids = tmp_path / "card_intid.bin"
    ids.write_bytes(b"ids")
    monkeypatch.setattr(op, "cids_by_index", lambda data: [4010] if data == b"ids" else [])
    for name, raw in tables().items():
        (tmp_path / name).write_bytes(raw)
    run("export", tmp_path, csv)
    assert csv.read_text() == source()
    with pytest.raises(SystemExit):
        run("export", tmp_path, csv)
    csv.write_text(source(), encoding="utf-8-sig")
    for name, raw in tables().items():
        output = tmp_path / "out" / name
        run("build", csv, ids, output)
        assert output.read_bytes() == raw
    with pytest.raises(SystemExit):
        run("build", csv, ids, csv)
    assert csv.read_text(encoding="utf-8-sig") == source()
