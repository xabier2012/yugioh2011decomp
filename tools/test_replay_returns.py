"""Boundary checks for individual replay entries and field returns."""

import struct
import sys

import pytest
from replay_returns import Return, action_offsets, change, insert, main, returns

START = 0x243 + 5
HAND = bytes.fromhex("04 03 0A 00")
DECK = bytes.fromhex("04 04 15 00")


def entry(actions, padding=b""):
    data = bytearray(START)
    struct.pack_into("<II", data, 0, START + len(actions), START - 4)
    struct.pack_into("<4H", data, 0x238, 2, 3, 0, 0)
    data[0x240:0x244] = HAND
    return bytes(data) + actions + padding


def test_boundaries_and_round_trip():
    # A six-byte action includes a false match. A tagged list index uses bit 6.
    prefix = b"\x05\x00" + HAND + b"\xc9\x03"
    record = entry(prefix + HAND + DECK + b"\x12", padding=HAND)
    offset = START + len(prefix)
    assert returns(record) == [Return(offset, "hand", 0, 5), Return(offset + 4, "deck", 1, 10)]
    edited = change(record, offset, action="deck", side=1, zone=10)
    assert edited == record[:offset] + DECK + record[offset + 4 :]
    assert change(edited, offset, action="hand", side=0, zone=5) == record
    assert change(record, offset, zone=0)[offset : offset + 4] == b"\x04\x03\0\0"
    for bad in (0x240, START + 2, offset + 1, offset + 9):
        with pytest.raises(ValueError, match="No direct"):
            change(record, bad, action="hand")


@pytest.mark.parametrize(
    "data",
    [
        b"",
        entry(b""),
        entry(b"\x04\x03", padding=b"\x0a\0\x12"),
        entry(HAND),
        entry(b"\x12\x12"),
        entry(b"\x13\x12"),
        entry(HAND + b"\x12")[:-1],
        entry(b"\x12")[:4] + bytes(4) + entry(b"\x12")[8:],
        entry(b"\x06" * 0xEFC + b"\x12"),
    ],
)
def test_bad_entry(data):
    with pytest.raises(ValueError):
        returns(data)


@pytest.mark.parametrize("opaque", ["04031600", "04034800", "04050000", "84030A00"])
def test_other_records_stay_opaque(opaque):
    record = entry(bytes.fromhex(opaque) + HAND + b"\x12")
    assert returns(record) == [Return(START + 4, "hand", 0, 5)]
    with pytest.raises(ValueError):
        change(record, START, zone=0)


@pytest.mark.parametrize("kwargs", [{"zone": -1}, {"zone": 11}, {"side": 2}, {"action": "graveyard"}])
def test_field_limits(kwargs):
    with pytest.raises(ValueError):
        change(entry(HAND + b"\x12"), START, **kwargs)


def test_cli_keeps_both_files(tmp_path, monkeypatch, capsys):
    source, output = tmp_path / "source.bin", tmp_path / "copy.bin"
    record = entry(HAND + b"\x12")
    source.write_bytes(record)
    monkeypatch.setattr(
        sys,
        "argv",
        ["replay_returns", str(source), "--offset", hex(START), "--action", "deck", "--output", str(output)],
    )
    main()
    assert "deck  side 0  zone 5" in capsys.readouterr().out
    assert output.read_bytes() == entry(bytes.fromhex("04 04 0A 00 12"))
    output.write_bytes(b"keep")
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert output.read_bytes() == b"keep"
    assert source.read_bytes() == record


def test_insert_shifts_only_actions_and_padding():
    prefix = b"\x05\x00" + HAND
    record = entry(prefix + b"\x12", padding=HAND)
    offset = START + len(prefix)
    assert action_offsets(record) == [START, offset]
    assert insert(record, offset, action="deck", side=1, zone=10) == entry(prefix + DECK + b"\x12", padding=HAND)
    for bad in (START - 1, START + 2, offset + 1):
        with pytest.raises(ValueError, match="boundary"):
            insert(record, bad, action="deck", side=1, zone=10)
    with pytest.raises(ValueError, match="Missing"):
        insert(entry(HAND), START, action="hand", side=0, zone=5)


def test_insert_respects_writer_limit():
    prefix = b"\x06" * (0xEFB - START - 5)
    assert len(insert(entry(prefix + b"\x12"), START, action="hand", side=0, zone=5)) == 0xEFB
    with pytest.raises(ValueError, match="buffer"):
        insert(entry(prefix + b"\x06\x12"), START, action="hand", side=0, zone=5)


def test_list_and_insert(tmp_path, monkeypatch, capsys):
    source, output = tmp_path / "source.bin", tmp_path / "copy.bin"
    record = entry(b"\x06\x12")
    source.write_bytes(record)
    args = ["replay_returns", str(source)]
    monkeypatch.setattr(sys, "argv", [*args, "--list-actions"])
    main()
    assert capsys.readouterr().out.splitlines() == [f"{START:#x}  06", f"{START + 1:#x}  12"]
    args.extend(["--insert-before", hex(START), "--output", str(output), "--action", "hand", "--side", "0"])
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit):
        main()
    assert not output.exists()
    args.extend(["--zone", "5"])
    main()
    assert output.read_bytes() == entry(HAND + b"\x06\x12")
    with pytest.raises(SystemExit):
        main()
    assert source.read_bytes() == record
