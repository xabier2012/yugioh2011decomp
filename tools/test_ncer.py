"""Synthetic NCER cell banks and companion graphic checks."""

import struct
from io import StringIO

import ncer
import pytest
from lz import LZ10, LZ11, compress, decompress
from pac import group_sources, pack_directory, pack_pac, parse_pac
from test_ncgr import character


def sample(mapping=2, objects=((0x40FF, 0x11FF, 0x9400), (0x0380, 0x3F00, 1))):
    # First cell is empty. The second has a distinctive attribute and object order.
    entries = b"".join(struct.pack("<HHH", *obj) for obj in objects)
    entries += bytes(-len(entries) % 4)
    bank = (
        struct.pack("<HHIIIII", 2, 0, 24, mapping, 0, 0, 0)
        + struct.pack("<HHIHHI", 0, 0, 0, len(objects), 7, 0)
        + entries
    )
    tail = struct.pack("<4sII4sII", b"LBAL", 12, 0, b"TXEU", 12, 1)
    return (
        struct.pack("<4sHHIHH", b"RECN", 0xFEFF, 256, 24 + len(bank) + len(tail), 16, 3)
        + struct.pack("<4sI", b"KBEC", len(bank) + 8)
        + bank
        + tail
    )


def sheet(length=256, depth=4, bitmap=False):
    data = bytearray(
        character(bytes(length), 3 if depth == 4 else 4, 65535, 65535, 0x200010)
    )
    data[36] = int(bitmap)
    return bytes(data)


def test_signed_positions_blank_cell_and_affine_matrix():
    raw = sample()
    text = ncer.export_csv(raw, sheet())
    header, first, second = text.splitlines()
    assert first == "1,0,-1,-1,16,8,0,1,0,1,9"
    assert second == "1,1,-256,-128,8,8,1,0,0,0,0"
    assert ncer.build_cells(raw, StringIO(text), sheet()) == raw
    edited = f"{header}\n{second}\n1,0,255,127,8,32,1,0,1,3,15"
    expected = sample(objects=((0x807F, 0x60FF, 0xFC01), (0x0380, 0x3F00, 1)))
    assert ncer.build_cells(raw, StringIO(edited), sheet()) == expected
    with pytest.raises(ValueError, match="flips"):
        ncer.build_cells(
            raw,
            StringIO(text.replace(second, second.replace("8,8,1,0", "8,8,1,1"))),
            sheet(),
        )


def test_2d_sheet_edges():
    image = character(bytes(32 * 32 * 32), width=32, height=32)
    raw = sample(4, [(0, 0x4000, 990)])
    text = ncer.export_csv(raw, image)
    assert ncer.build_cells(raw, StringIO(text), image) == raw
    for base in (991, 1022):
        with pytest.raises(ValueError, match="beyond"):
            ncer.build_cells(raw, StringIO(text.replace("990", str(base))), image)


def test_small_mapping_and_color_mode():
    image = character(bytes(128), 4, 65535, 65535, 0x100010)
    raw = sample(1, [(0x2000, 0, 1)])
    text = ncer.export_csv(raw, image)
    assert ncer.build_cells(raw, StringIO(text), image) == raw
    with pytest.raises(ValueError, match="bank zero"):
        ncer.build_cells(raw, StringIO(text.rstrip()[:-1] + "1"), image)
    with pytest.raises(ValueError, match="depth"):
        ncer.export_csv(sample(1), image)
    with pytest.raises(ValueError, match="mapping"):
        ncer.export_csv(sample(), image)


@pytest.mark.parametrize(
    "offset,value,reason",
    [
        (0, 0, "header"),
        (8, 0, "size"),
        (14, 2, "layout"),
        (16, 0, "KBEC"),
        (20, 200, "KBEC"),
        (24, 50, "cell count"),
        (26, 1, "layout"),
        (28, 8, "layout"),
        (32, 3, "layout"),
        (56, 3, "range"),
        (60, 6, "range"),
        (65, 0xC0, "shape"),
        (76, 0, "LBAL"),
        (92, 0, "TXEU"),
    ],
)
def test_bad_structure(offset, value, reason):
    data = bytearray(sample())
    data[offset] = value
    with pytest.raises(ValueError, match=reason):
        ncer.export_csv(bytes(data), sheet())


def test_padding():
    raw = bytearray(sample(objects=[(0, 0, 0)]))
    raw[70] = 1
    with pytest.raises(ValueError, match="padding"):
        ncer.layout(bytes(raw))


@pytest.mark.parametrize(
    "column,value,reason",
    [
        (0, 0, "unknown"),
        (1, 2, "unknown"),
        (2, 256, "coordinates"),
        (3, -129, "coordinates"),
        (4, 24, "dimensions"),
        (5, 64, "dimensions"),
        (6, -1, "base"),
        (6, 2, "beyond"),
        (7, 2, "flips"),
        (8, -1, "flips"),
        (9, 4, "priority"),
        (10, 16, "bank"),
    ],
)
def test_bad_object(column, value, reason):
    rows = ncer.export_csv(sample(), sheet()).splitlines()
    fields = rows[1].split(",")
    fields[column] = str(value)
    rows[1] = ",".join(fields)
    with pytest.raises(ValueError, match=reason):
        ncer.build_cells(sample(), StringIO("\n".join(rows)), sheet())


def test_duplicate_object():
    text = ncer.export_csv(sample(), sheet())
    with pytest.raises(ValueError, match="duplicate"):
        ncer.build_cells(sample(), StringIO(text + text.splitlines()[1]), sheet())


def test_incomplete_table():
    text = ncer.export_csv(sample(), sheet())
    for bad, reason in [
        (text[1:], "header"),
        (text.splitlines()[0], "missing"),
        (text + "1,0", "line 4"),
    ]:
        with pytest.raises(ValueError, match=reason):
            ncer.build_cells(sample(), StringIO(bad), sheet())


@pytest.mark.parametrize("mode,bitmap", [(LZ11, False), (LZ10, True)])
def test_pac_uses_final_graphics(tmp_path, mode, bitmap):
    source = tmp_path / "source"
    source.mkdir()
    graphic = "icon.lzncbr" if bitmap else "icon.lzncgr"
    entries = [
        ("icon.lzncer", compress(sample(), mode)),
        (graphic, compress(sheet(bitmap=bitmap), mode)),
    ]
    for name, blob in entries:
        (source / name).write_bytes(blob)
    template = tmp_path / "template.pac"
    template.write_bytes(pack_pac(entries))
    cells = tmp_path / "cells"
    ncer.export(source, cells)
    with pytest.raises(ValueError, match="overwrite"):
        ncer.export(source, cells)
    table = cells / "icon.lzncer.csv"
    output = tmp_path / "out.pac"
    pack_directory(template, source, output, raw_members=(table,))
    assert template.read_bytes() == output.read_bytes()
    with pytest.raises(ValueError, match="conflicting"):
        group_sources([table, cells / "icon.lzncer.raw"])
    table.write_text(table.read_text().replace("16,8,0", "16,8,2"))
    with pytest.raises(ValueError, match="beyond"):
        pack_directory(template, source, output, raw_members=(table,))
    tiles = cells / (graphic + ".raw")
    tiles.write_bytes(sheet(320, bitmap=bitmap))
    for paths in ((table, tiles), (tiles, table)):
        pack_directory(template, source, output, raw_members=paths)
        members = dict(parse_pac(output.read_bytes()))
        expected = sample(objects=((0x40FF, 0x11FF, 0x9402), (0x0380, 0x3F00, 1)))
        assert decompress(members["icon.lzncer"]) == expected
        assert members["icon.lzncer"][0] == mode
