"""Synthetic NANR banks with shared values, mixed modes and empty NCER cells."""

import struct
from io import StringIO

import nanr
import pytest
from lz import LZ10, LZ11, compress, decompress
from pac import group_sources, pack_directory, pack_pac, parse_pac
from test_ncer import sample as cell_bank

CSV = """sequence,frame,duration,cell,rotation,scale_x,scale_y,x,y
0,0,0,0,,,,,
0,1,1,0,,,,,
1,0,4,1,32768,4096,-4096,2,-3
2,0,8,1,,,,-4,5
2,1,6,1,,,,-4,5
"""


def sample():
    return (
        struct.pack("<4sHHIHH", b"RNAN", 0xFEFF, 256, 184, 16, 3)
        + struct.pack("<4sIHHIIIII", b"KNBA", 148, 3, 5, 24, 72, 112, 0, 0)
        + struct.pack("<HHIII", 2, 0, 0x10000, 2, 0)
        + struct.pack("<HHIII", 1, 0, 0x10001, 1, 16)
        + struct.pack("<HHIII", 2, 0, 0x10002, 2, 24)
        + struct.pack("<IHH", 0, 0, 0xBEEF)
        + struct.pack("<IHH", 0, 1, 0xBEEF)
        + struct.pack("<IHH", 4, 4, 0xBEEF)
        + struct.pack("<IHH", 20, 8, 0xBEEF)
        + struct.pack("<IHH", 20, 6, 0xBEEF)
        + struct.pack("<HH", 0, 0xCCCC)
        + struct.pack("<HHiihh", 1, 32768, 4096, -4096, 2, -3)
        + struct.pack("<HHhh", 1, 0xBEEF, -4, 5)
        + struct.pack("<4sI4sII", b"LBAL", 8, b"TXEU", 12, 0)
    )


def test_known_layout_and_reordered_rows():
    assert nanr.export_csv(sample(), 2) == CSV
    rows = CSV.splitlines(keepends=True)
    edited = rows[0] + "".join(reversed(rows[1:]))
    assert nanr.build_frames(sample(), StringIO(edited), 2) == sample()


def test_split_shared_translation_and_merge_again():
    edited = CSV.replace("2,1,6,1,,,,-4,5", "2,1,7,0,,,,15,-16")
    data = nanr.build_frames(sample(), StringIO(edited), 2)
    assert len(data) == 192
    assert struct.unpack_from("<I", data, 8) == (192,)
    assert struct.unpack_from("<I", data, 20) == (156,)
    assert struct.unpack_from("<IHH", data, 128) == (28, 7, 0xBEEF)
    assert data[136:164] == sample()[136:164]
    assert struct.unpack_from("<HHhh", data, 164) == (0, 0xBEEF, 15, -16)
    assert data[172:] == sample()[164:]
    assert nanr.export_csv(data, 2) == edited
    assert nanr.build_frames(data, StringIO(CSV), 2) == sample()


def test_cell_padding_replaced_by_new_value():
    edited = CSV.replace("0,1,1,0,", "0,1,1,1,")
    data = nanr.build_frames(sample(), StringIO(edited), 2)
    assert data[136:140] == b"\0\0\1\0"
    assert data[140:] == sample()[140:]
    assert struct.unpack_from("<I", data, 104) == (2,)


def test_same_value_across_sequences():
    entry = (1, b"\x01\x00")
    seq = nanr.Sequence(nanr.CELL, 2, [entry])
    data = nanr.pack([seq, seq], sample()[164:])
    assert struct.unpack_from("<I", data, 88) == (0,)
    assert data[96:100] == b"\x01\x00\xcc\xcc"
    assert nanr.parse(data, 2) == ([seq, seq], sample()[164:])


@pytest.mark.parametrize(
    "offset,value,reason",
    [
        (0, 0, "header"),
        (8, 0, "size"),
        (14, 1, "layout"),
        (16, 0, "KNBA"),
        (20, 151, "KNBA"),
        (24, 0, "tables"),
        (26, 4, "tables"),
        (28, 28, "tables"),
        (36, 114, "tables"),
        (40, 1, "tables"),
        (48, 0, "range"),
        (50, 1, "sequence"),
        (52, 3, "sequence"),
        (56, 4, "sequence"),
        (60, 8, "range"),
        (96, 64, "frame"),
        (102, 0, "frame"),
        (108, 0, "zero total"),
        (136, 2, "missing cell"),
        (138, 0, "layout"),
        (158, 0, "marker"),
        (164, 0, "LBAL"),
        (172, 0, "TXEU"),
    ],
)
def test_invalid_template(offset, value, reason):
    data = bytearray(sample())
    data[offset] = value
    with pytest.raises(ValueError, match=reason):
        nanr.parse(bytes(data), 2)


@pytest.mark.parametrize(
    "old,new,reason",
    [
        ("sequence", "seq", "header"),
        ("0,1,1,0,,,,,\n", "", "missing"),
        ("0,1,1,0", "0,0,1,0", "duplicate"),
        ("0,1,1,0", "-1,1,1,0", "unknown"),
        ("0,1,1,0", "0,1,0,0", "zero total"),
        ("0,1,1,0", "0,1,-1,0", "duration"),
        ("0,1,1,0", "0,1,65536,0", "duration"),
        ("0,1,1,0", "0,1,1,2", "missing cell"),
        ("0,1,1,0,,,,,", "0,1,1,0,,,,1,2", "translation"),
        ("32768", "65536", "line 4"),
        ("-4096", "-2147483649", "line 4"),
        ("1,,,,-4,5", "1,0,,,-4,5", "rotation"),
        ("1,,,,-4,5", "1,,,,-4", "columns"),
        ("1,,,,-4,5", "1,,,,32768,5", "line 5"),
    ],
)
def test_invalid_csv(old, new, reason):
    with pytest.raises(ValueError, match=reason):
        nanr.build_frames(sample(), StringIO(CSV.replace(old, new)), 2)


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_pack_validates_final_cell_count(tmp_path, mode):
    source = tmp_path / "source"
    source.mkdir()
    entries = [
        ("demo.lznanr", compress(sample(), mode)),
        ("demo.lzncer", compress(cell_bank(), mode)),
    ]
    for name, blob in entries:
        (source / name).write_bytes(blob)
    template = tmp_path / "template.pac"
    template.write_bytes(pack_pac(entries))
    tables = tmp_path / "tables"
    nanr.export(source, tables)
    with pytest.raises(ValueError, match="overwrite"):
        nanr.export(source, tables)
    table = tables / "demo.lznanr.csv"
    output = tmp_path / "out.pac"
    pack_directory(template, source, output, raw_members=(table,))
    assert template.read_bytes() == output.read_bytes()
    with pytest.raises(ValueError, match="conflicting"):
        group_sources([table, tables / "demo.lznanr.raw"])
    edited = CSV.replace("1,0,4,1,", "1,0,4,2,")
    table.write_text(edited, encoding="utf-8-sig")
    with pytest.raises(ValueError, match="missing cell"):
        pack_directory(template, source, output, raw_members=(table,))
    # Insert another empty cell into the NCER table.
    data = bytearray(cell_bank())
    data[48:48] = bytes(8)
    data[24] = 3
    data[8] += 8
    data[20] += 8
    cells = tables / "demo.lzncer.raw"
    cells.write_bytes(data)
    for paths in ((table, cells), (cells, table)):
        pack_directory(template, source, output, raw_members=paths)
        result = dict(parse_pac(output.read_bytes()))["demo.lznanr"]
        assert result[0] == mode
        assert nanr.export_csv(decompress(result), 3) == edited
