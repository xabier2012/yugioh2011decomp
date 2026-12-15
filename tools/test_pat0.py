"""Synthetic Nitro PAT0 timelines and compressed texture animation edits."""

import csv
import struct
import sys
from io import StringIO

import lz
import nsb
import pat0
import pytest
from test_teximage import dictionary


def animation():
    # Two tracks, four frames. The first track uses all three name pairs.
    entries = {
        b"Face,L": struct.pack("<HHhH", 3, 0, 3072, 84),
        b"Body": struct.pack("<HHhH", 1, 0, 1024, 96),
    }
    tex = [b"Closed", b"Half", b"Open"]
    pal = [b"Dark", b"Middle", b"Light"]
    keys = [(0, 0, 2), (1, 1, 1), (2, 2, 0), (0, 0, 1)]
    return (
        struct.pack("<4sHBBHH", b"M\0PT", 4, 3, 3, 100, 148)
        + dictionary(entries, 8)
        + b"".join(struct.pack("<HBB", *key) for key in keys)
        + b"".join(name.ljust(16, b"\0") for name in tex + pal)
    )


def table(data):
    return list(csv.reader(StringIO(pat0.export_csv(data))))


def rebuild(data, rows):
    stream = StringIO()
    csv.writer(stream).writerows(rows)
    stream.seek(0)
    return pat0.build(data, stream)


def test_timeline_round_trip_and_edits():
    data = animation()
    header, a, b, c, d = table(data)
    assert a[:3] == ["0", "Face,L", "0"]
    assert a[4:] == ["0", "Closed", "Light"]
    assert d[:3] == ["1", "Body", "0"]
    assert rebuild(data, [header, d, c, b, a]) == data
    # Moving the second key first would temporarily collide with the third.
    b[4:] = ["2", "Open", "Dark"]
    c[4:] = ["3", "Half", "Light"]
    d[5:] = ["Half", "Middle"]
    result = rebuild(data, [header, b, c, a, d])
    assert (
        result == data[:88] + bytes([2, 0, 2, 0, 3, 0, 1, 2, 0, 0, 1, 1]) + data[100:]
    )


def test_cli_and_incremental_member(tmp_path, monkeypatch):
    folder = tmp_path / "edit"
    resource = nsb.Resource(".lznsbtp", "Test", animation())
    template = lz.compress(resource.encode(), lz.LZ11)
    source = tmp_path / "test.lznsbtp"
    source.write_bytes(template)
    nsb.export(source, folder)
    monkeypatch.setattr(sys, "argv", ["nsb.py", "patterns", str(folder)])
    nsb.main()
    assert nsb.rebuild(template, folder) == template
    rows = table(animation())
    rows[1][-1] = "Dark"
    with (folder / pat0.TABLE).open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows(rows[:1] + rows[:0:-1])
    output = tmp_path / "edited.lznsbtp"
    monkeypatch.setattr(
        sys, "argv", ["nsb.py", "build", str(source), str(folder), str(output)]
    )
    nsb.main()
    assert (
        nsb.parse(output.read_bytes()).payload
        == animation()[:87] + b"\0" + animation()[88:]
    )
    assert (folder / "PAT0.bin").read_bytes() == animation()


@pytest.mark.parametrize(
    "offset,value,message",
    [
        (0, 0, "signature"),
        (4, 0, "counts"),
        (6, 0, "counts"),
        (8, 99, "offsets"),
        (10, 120, "offsets"),
        (12, 1, "dictionary"),
        (36, 0, "parameters"),
        (38, 1, "parameters"),
        (40, 1, "parameters"),
        (42, 80, "range"),
        (50, 100, "range"),
        (84, 1, "frame"),
        (88, 0, "frame"),
        (92, 4, "frame"),
        (86, 3, "index"),
        (87, 255, "index"),
        (100, 1, "name"),
        (148, 127, "name"),
    ],
)
def test_invalid_layout(offset, value, message):
    data = bytearray(animation())
    data[offset] = value
    with pytest.raises(ValueError, match=message):
        pat0.parse(bytes(data))


def test_truncated_and_duplicate_names():
    data = animation()
    for size in (0, 11, 12, 100, len(data) - 1):
        with pytest.raises(ValueError):
            pat0.parse(data[:size])
    with pytest.raises(ValueError, match="duplicate"):
        pat0.parse(data[:116] + data[100:116] + data[132:])


@pytest.mark.parametrize(
    "column,value,message",
    [
        (0, "9", "unknown"),
        (1, "Wrong", "stale"),
        (2, "-1", "unknown"),
        (3, "bad", "stale"),
        (4, "4", "0..3"),
        (4, "-1", "0..3"),
        (4, "2", "frame order"),
        (4, "0", "frame order"),
        (5, "open", "unknown texture"),
        (6, "", "palette"),
    ],
)
def test_invalid_key_edit(column, value, message):
    data = animation()
    rows = table(data)
    rows[2][column] = value
    with pytest.raises(ValueError, match=message):
        rebuild(data, rows)


def test_stale_and_missing_keys():
    data = animation()
    h, a, b, c, d = table(data)
    for rows, message in [
        ([a, b, c, d], "header"),
        ([h, b, c, d], "missing"),
        ([h, a, a], "duplicate"),
        ([h, a[:-1]], "columns"),
    ]:
        with pytest.raises(ValueError, match=message):
            rebuild(data, rows)
    with pytest.raises(ValueError, match="stale"):
        rebuild(data.replace(b"Closed", b"CLOSED"), [h, a, b, c, d])


def test_preflight_and_wrong_section(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for folder in (a, b):
        folder.mkdir()
        (folder / "PAT0.bin").write_bytes(animation())
    (b / pat0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="overwrite"):
        pat0.export(tmp_path)
    assert not (a / pat0.TABLE).exists()
    assert (b / pat0.TABLE).read_text() == "edited"
    (tmp_path / "MDL0.bin").write_bytes(bytes(64))
    (tmp_path / pat0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="require a PAT0 animation"):
        nsb.edited_blocks(tmp_path, "MDL0.bin", False)
