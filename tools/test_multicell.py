"""Synthetic multi-cell banks and animations with shared slots and empty groups."""

import struct
from io import StringIO

import multicell
import nanr
import pytest
from lz import LZ10, LZ11, compress, decompress
from pac import group_sources, pack_directory, pack_pac, parse_pac
from test_nanr import sample as animations

NODES = """group,node,slot,sequence,x,y
1,0,0,0,-12,5
1,1,1,1,3,-4
1,2,1,1,8,7
"""
FRAMES = """sequence,frame,duration,group,rotation,scale_x,scale_y,x,y
0,0,2,0,,,,,
1,0,3,1,,,,-13,19
"""


def groups():
    # The first group is empty. The next group has three nodes and two slots.
    return (
        struct.pack("<4sHHIHH", b"RCMN", 0xFEFF, 256, 84, 16, 1)
        + struct.pack("<4sIHHIIII", b"KBCM", 68, 2, 0xBEEF, 20, 36, 0, 0)
        + struct.pack("<HHIHHI", 0, 0, 0, 3, 2, 0)
        + struct.pack("<HhhH", 0, -12, 5, 1)
        + struct.pack("<HhhH", 1, 3, -4, 0x121)
        + struct.pack("<HhhH", 1, 8, 7, 0x121)
    )


def timeline():
    return (
        struct.pack("<4sHHIHH", b"RAMN", 0xFEFF, 256, 116, 16, 2)
        + struct.pack("<4sIHHIIIII", b"KNBA", 92, 2, 2, 24, 56, 72, 0, 0)
        + struct.pack("<HHIII", 1, 0, 0x20000, 1, 0)
        + struct.pack("<HHIII", 1, 0, 0x20002, 2, 8)
        + struct.pack("<IHHIHH", 0, 2, 0xBEEF, 4, 3, 0xBEEF)
        + struct.pack("<HHHHhh", 0, 0xCCCC, 1, 0xBEEF, -13, 19)
        + struct.pack("<4sI", b"LBAL", 8)
    )


def test_known_layout_and_shared_slots():
    assert multicell.export_nodes(groups(), 3) == NODES
    assert multicell.build_nodes(groups(), StringIO(NODES), 3) == groups()
    rows = NODES.splitlines()
    rows[2:] = ["1,1,1,2,-32768,32767", "1,2,1,2,8,7"]
    reordered = rows[0] + "\n" + "\n".join(reversed(rows[1:]))
    raw = multicell.build_nodes(groups(), StringIO(reordered), 3)
    assert raw[:68] == groups()[:68]
    assert struct.unpack_from("<HhhHHhhH", raw, 68) == (
        2,
        -32768,
        32767,
        0x121,
        2,
        8,
        7,
        0x121,
    )


def test_timeline_and_translation():
    assert nanr.export_csv(timeline(), 2, nanr.NMAR) == FRAMES
    assert nanr.build_frames(timeline(), StringIO(FRAMES), 2, nanr.NMAR) == timeline()
    edited = FRAMES.replace("3,1,,,,-13,19", "7,0,,,,21,-9")
    raw = nanr.build_frames(timeline(), StringIO(edited), 2, nanr.NMAR)
    expected = bytearray(timeline())
    struct.pack_into("<H", expected, 92, 7)
    struct.pack_into("<HHhh", expected, 100, 0, 0xBEEF, 21, -9)
    assert raw == expected
    with pytest.raises(ValueError, match="missing group"):
        nanr.export_csv(timeline(), 1, nanr.NMAR)
    with pytest.raises(ValueError, match="missing group"):
        nanr.build_frames(
            timeline(), StringIO(FRAMES.replace("3,1,", "3,2,")), 2, nanr.NMAR
        )
    with pytest.raises(ValueError, match="header"):
        nanr.export_csv(timeline(), 2)
    wrong = bytearray(timeline())
    wrong[54] = 1
    with pytest.raises(ValueError, match="sequence"):
        nanr.export_csv(bytes(wrong), 2, nanr.NMAR)


@pytest.mark.parametrize(
    "offset,value,reason",
    [
        (0, 0, "header"),
        (8, 0, "size"),
        (14, 2, "layout"),
        (16, 0, "KBCM"),
        (20, 64, "block"),
        (24, 0, "tables"),
        (26, 0, "tables"),
        (32, 28, "tables"),
        (52, 4, "range"),
        (54, 3, "unused"),
        (56, 8, "range"),
        (60, 3, "missing sequence"),
        (66, 2, "flags"),
        (67, 2, "slot"),
        (76, 0, "conflicting"),
    ],
)
def test_invalid_layout(offset, value, reason):
    data = bytearray(groups())
    data[offset] = value
    with pytest.raises(ValueError, match=reason):
        multicell.export_nodes(bytes(data), 3)


@pytest.mark.parametrize(
    "old,new,reason",
    [
        ("slot", "state", "header"),
        ("1,2,1,1,8,7\n", "", "missing"),
        ("1,2,1,1,8,7", "", "line 4"),
        ("1,2,1,1,8,7", "1,1,1,1,8,7", "duplicate"),
        ("1,2,1,1,8,7", "0,0,0,1,8,7", "unknown"),
        ("1,2,1,1,8,7", "1,2,0,1,8,7", "slot"),
        ("1,2,1,1,8,7", "1,2,1,0,8,7", "conflicting"),
        ("1,2,1,1,8,7", "1,2,1,3,8,7", "missing sequence"),
        ("-12", "-32769", "coordinates"),
        ("-12", "32768", "coordinates"),
    ],
)
def test_bad_row(old, new, reason):
    with pytest.raises(ValueError, match=reason):
        multicell.build_nodes(groups(), StringIO(NODES.replace(old, new)), 3)


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_pack_uses_final_dependencies(tmp_path, mode):
    source = tmp_path / "source"
    source.mkdir()
    entries = [
        ("demo.lznmar", compress(timeline(), mode)),
        ("demo.lznmcr", compress(groups(), mode)),
        ("demo.lznanr", compress(animations(), mode)),
    ]
    for name, blob in entries:
        (source / name).write_bytes(blob)
    template = tmp_path / "template.pac"
    template.write_bytes(pack_pac(entries))
    tables = tmp_path / "tables"
    multicell.export(source, tables)
    with pytest.raises(ValueError, match="overwrite"):
        multicell.export(source, tables)
    nodes = tables / "demo.lznmcr.csv"
    frames = tables / "demo.lznmar.csv"
    output = tmp_path / "rebuilt.pac"
    pack_directory(template, source, output, raw_members=(frames, nodes))
    assert output.read_bytes() == template.read_bytes()
    for table in (frames, nodes):
        with pytest.raises(ValueError, match="conflicting"):
            group_sources([table, table.with_suffix(".raw")])
    nodes.write_text(NODES.replace("-12", "15"), encoding="utf-8-sig")
    frames.write_text(FRAMES.replace("-13", "-4"))
    pack_directory(template, source, output, raw_members=(nodes, frames))
    result = dict(parse_pac(output.read_bytes()))
    assert result["demo.lznmcr"][0] == result["demo.lznmar"][0] == mode
    assert struct.unpack_from("<h", decompress(result["demo.lznmcr"]), 62) == (15,)
    assert struct.unpack_from("<h", decompress(result["demo.lznmar"]), 104) == (-4,)
    # The replacement has one group, so the timeline's group 1 is absent.
    raw = bytearray(groups())
    raw[8] -= 8
    raw[20] -= 8
    raw[24] = 1
    raw[32] -= 8
    del raw[44:52]
    replacement = nodes.with_suffix(".raw")
    replacement.write_bytes(raw)
    for paths in ((replacement, frames), (frames, replacement)):
        with pytest.raises(ValueError, match="missing group"):
            pack_directory(template, source, output, raw_members=paths)
