"""Synthetic NSCR maps with sparse palette banks and horizontal panels."""

import struct
from io import StringIO

import bgmap
import nscr
import pytest
from lz import LZ10, LZ11, compress, decompress
from pac import group_sources, pack_directory, pack_pac, parse_pac
from test_ncgr import character
from test_nclr import palette


def screen(words=(0, 0x8C01), width=16, height=8, color=0):
    cells = struct.pack(f"<{len(words)}H", *words)
    return (
        struct.pack(
            "<4sHHIHH4sIHHHHI",
            b"RCSN",
            0xFEFF,
            256,
            len(cells) + 36,
            16,
            1,
            b"NRCS",
            len(cells) + 20,
            width,
            height,
            color,
            0,
            len(cells),
        )
        + cells
    )


def test_sparse_banks_and_flips():
    raw = screen()
    grid = nscr.layout(raw, character(bytes(64)), palette())
    csv = bgmap.export_cells(raw, grid)
    assert csv == "x,y,tile,hflip,vflip,bank\n0,0,0,0,0,0\n1,0,1,1,1,8\n"
    assert bgmap.build_cells(raw, StringIO(csv), grid) == raw
    for replacement, reason in [
        ("1,0,1,0,0,1", "bank"),
        ("1,0,2,0,0,8", "tile"),
        ("1,0,1,0,2,8", "flip"),
        ("0,0,1,0,0,8", "duplicate"),
    ]:
        with pytest.raises(ValueError, match=reason):
            bgmap.build_cells(
                raw, StringIO(csv.replace("1,0,1,1,1,8", replacement)), grid
            )


def test_missing_bank_can_only_be_kept_at_original_position():
    raw = screen((0x3001, 0))
    grid = nscr.layout(raw, character(bytes(64)), palette((0, 1)))
    csv = bgmap.export_cells(raw, grid)
    assert bgmap.build_cells(raw, StringIO(csv), grid) == raw
    with pytest.raises(ValueError, match="bank"):
        bgmap.build_cells(
            raw, StringIO(csv.replace("1,0,0,0,0,0", "1,0,0,0,0,3")), grid
        )


def test_two_panels_and_reordered_rows():
    raw = screen([0] * 768 + [1] * 768, 512, 192, 1)
    grid = nscr.layout(raw, character(bytes(128), fmt=4), palette(None, 4))
    rows = bgmap.export_cells(raw, grid).splitlines(keepends=True)
    assert rows[32] == "31,0,0,0,0,0\n"
    assert rows[33] == "32,0,1,0,0,0\n"
    assert rows[65] == "0,1,0,0,0,0\n"
    rows[33] = "32,0,0,1,1,0\n"
    edited = rows[0] + "".join(reversed(rows[1:]))
    expected = bytearray(raw)
    struct.pack_into("<H", expected, 36 + 768 * 2, 0xC00)
    assert bgmap.build_cells(raw, StringIO(edited), grid) == expected


@pytest.mark.parametrize("color,allowed", [(1, False), (2, True)])
def test_eight_bit_banks(color, allowed):
    raw = screen((0, 1), color=color)
    grid = nscr.layout(raw, character(bytes(128), fmt=4), palette((0, 8), 4))
    edits = StringIO(
        bgmap.export_cells(raw, grid).replace("1,0,1,0,0,0", "1,0,1,0,0,8")
    )
    if allowed:
        assert bgmap.build_cells(raw, edits, grid)[-2:] == b"\x01\x80"
    else:
        with pytest.raises(ValueError, match="bank"):
            bgmap.build_cells(raw, edits, grid)


@pytest.mark.parametrize(
    "offset,value,reason",
    [
        (0, 0, "header"),
        (8, 0, "size"),
        (14, 2, "layout"),
        (16, 0, "format"),
        (20, 0, "size"),
        (24, 7, "dimensions"),
        (28, 1, "depth"),
        (30, 2, "format"),
        (32, 0, "size"),
    ],
)
def test_bad_screen_header(offset, value, reason):
    data = bytearray(screen())
    data[offset] = value
    with pytest.raises(ValueError, match=reason):
        nscr.layout(bytes(data), character(bytes(64)), palette())


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_pac_uses_final_companions_in_either_order(tmp_path, mode):
    source = tmp_path / "source"
    source.mkdir()
    entries = [
        ("menu.lznscr", compress(screen(), mode)),
        ("menu.lzncgr", compress(character(bytes(64)), mode)),
        ("menu.lznclr", compress(palette(), mode)),
    ]
    for n, b in entries:
        (source / n).write_bytes(b)
    template = tmp_path / "template.pac"
    template.write_bytes(pack_pac(entries))
    maps = tmp_path / "maps"
    nscr.export(source, maps)
    with pytest.raises(ValueError, match="overwrite"):
        nscr.export(source, maps)
    table = maps / "menu.lznscr.map.csv"
    output = tmp_path / "out.pac"
    pack_directory(template, source, output, raw_members=(table,))
    assert template.read_bytes() == output.read_bytes()
    with pytest.raises(ValueError, match="conflicting"):
        group_sources([table, maps / "menu.lznscr.raw"])
    table.write_text(table.read_text().replace("1,0,1,1,1,8", "1,0,2,1,1,8"))
    with pytest.raises(ValueError, match="tile"):
        pack_directory(template, source, output, raw_members=(table,))
    tiles = maps / "menu.lzncgr.raw"
    tiles.write_bytes(character(bytes(96), width=3))
    for paths in ((table, tiles), (tiles, table)):
        pack_directory(template, source, output, raw_members=paths)
        members = dict(parse_pac(output.read_bytes()))
        assert decompress(members["menu.lznscr"]) == screen((0, 0x8C02))
        assert members["menu.lznscr"][0] == mode
