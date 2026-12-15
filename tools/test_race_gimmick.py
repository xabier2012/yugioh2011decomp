"""Synthetic files for the RACE gimmick editor."""

import json
import struct

import lz
import pytest
import race_gimmick as gimmick

NAME = "racegimmickdata1.lzbin"
POINT = [-(1 << 31), 0, (1 << 31) - 1]
GROUP = [[1, 2, 3], [4, 5, 6], [7, 8, 9], [1, 2, 3], [4, -5, 6]]
SLOTS = {"0": [GROUP, [POINT, POINT]], "18": [POINT]}
RAW = (
    struct.pack("<19I", 76, *([0] * 17), 172)
    + struct.pack("<II", 2, 5)
    + b"".join(struct.pack("<3i", *p) for p in GROUP)
    + struct.pack("<I6i", 2, *POINT, *POINT)
    + struct.pack("<I3i", 1, *POINT)
)


def test_nested_and_empty_blocks():
    assert gimmick.decode(RAW) == SLOTS
    assert gimmick.encode(dict(reversed(list(SLOTS.items())))) == RAW
    assert gimmick.decode(bytes(76)) == {}
    assert gimmick.encode({}) == bytes(76)


def test_insert_before_last_slot():
    data = gimmick.encode({**SLOTS, "1": [[-5, 4, 3]]})
    assert struct.unpack_from("<I", data, 4)[0] == 172
    assert struct.unpack_from("<I", data, 72)[0] == 188
    assert data[76:172] == RAW[76:172]
    assert data[188:] == RAW[172:]


@pytest.mark.parametrize(
    "data",
    [
        bytes(75),
        RAW[:76],
        RAW[:-1],
        RAW + b"\0",
        struct.pack("<I", 80) + RAW[4:],
        RAW[:72] + struct.pack("<I", 76) + RAW[76:],
        RAW[:76] + bytes(4) + RAW[80:],
        RAW[:80] + struct.pack("<I", 13) + RAW[84:],
        RAW[:80] + struct.pack("<I", 1) + RAW[84:],
        RAW[:172] + struct.pack("<I", 0xFFFFFFFF) + RAW[176:],
    ],
)
def test_bad_structure(data):
    with pytest.raises(ValueError):
        gimmick.decode(data)


@pytest.mark.parametrize(
    "slots",
    [
        [],
        {"19": [POINT]},
        {"00": [GROUP]},
        {"1": []},
        {"1": {}},
        {"0": [POINT]},
        {"0": [[POINT]]},
        {"0": [[POINT] * 13]},
        {"12": [POINT]},
        {"13": [POINT] * 21},
        {"1": [[1, 2]]},
        {"1": [[1, 2, True]]},
        {"1": [[1, 2, 3.0]]},
        {"1": [[1, 2, 1 << 31]]},
        {"1": [[1, 2, -(1 << 31) - 1]]},
    ],
)
def test_reject_unsafe_edits(slots):
    with pytest.raises(ValueError):
        gimmick.encode(slots)


def test_directory_and_rebuild(tmp_path):
    source = tmp_path / "RACE"
    source.mkdir()
    template = source / NAME
    template.write_bytes(lz.compress(RAW, lz.LZ11))
    (source / "raceroaddatatbl01_00.lzbin").write_bytes(b"ignored")
    dest = tmp_path / "json"
    doc = dest / (NAME + ".json")
    output = tmp_path / "build" / NAME
    gimmick.export(source, dest)
    assert list(dest.iterdir()) == [doc]
    with pytest.raises(ValueError, match="overwrite"):
        gimmick.export(source, dest)
    for path in (template, doc):
        with pytest.raises(ValueError, match="separate"):
            gimmick.rebuild(template, doc, path)
    gimmick.rebuild(template, doc, output)
    assert template.read_bytes() == output.read_bytes()
    data = json.loads(doc.read_text())
    data["slots"]["18"][0][1] = -1
    doc.write_text(json.dumps(data))
    gimmick.rebuild(template, doc, output)
    assert lz.decompress(output.read_bytes()) == RAW[:-8] + b"\xff" * 4 + RAW[-4:]
    data["member"] = "racegimmickdata3.lzbin"
    doc.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="expected member"):
        gimmick.rebuild(template, doc, output)
    doc.write_text('{"member":"racegimmickdata1.lzbin","slots":{"1":[],"1":[]}}')
    with pytest.raises(ValueError, match="duplicate"):
        gimmick.rebuild(template, doc, output)
