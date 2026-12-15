"""Synthetic tests for the RPG font's packed rows and code table."""

import lz
import pac_inventory
import pytest
import rpg_font as font
from PIL import Image


def test_packed_rows_and_partial_last_row():
    data = bytearray(64134)
    # The low and high nibbles of byte 1 belong to different rows.
    data[:3] = bytes([0x81, 0x18, 0x80])
    data[15 * 18] = 1
    data[16 * 18] = 1
    data[-1] = 0x80
    sheet = font.sheet(bytes(data))
    assert sheet.mode == "1"
    assert sheet.size == (192, 2676)
    assert {(x, y) for y in range(12) for x in range(12) if sheet.getpixel((x, y))} == {
        (0, 0),
        (7, 0),
        (11, 0),
        (0, 1),
        (11, 1),
    }
    assert sheet.getpixel((180, 0))
    assert sheet.getpixel((0, 12))
    assert sheet.getpixel((131, 2675))
    assert font.glyphs(sheet.convert("L")) == data
    sheet.putpixel((132, 2664), 255)
    with pytest.raises(ValueError, match="unused cells"):
        font.glyphs(sheet)


def test_build_and_export(tmp_path):
    member = tmp_path / font.MEMBER
    png = tmp_path / "sheet.png"
    output = tmp_path / "out" / font.MEMBER
    blob = lz.compress(bytes(64134), lz.LZ11)
    member.write_bytes(blob)
    font.export(member, png)
    with pytest.raises(FileExistsError):
        font.export(member, png)
    font.rebuild(member, png, output)
    assert output.read_bytes() == blob
    with Image.open(png) as image:
        edited = image.copy()
    edited.putpixel((35, 157), 255)
    edited.save(png)
    font.rebuild(member, png, output)
    expected = bytearray(64134)
    expected[210 * 18 + 2] = 0x80
    assert font.decode(output) == expected
    for target in (member, png):
        with pytest.raises(ValueError, match="separate"):
            font.rebuild(member, png, target)
    edited.convert("L").point(lambda _: 128).save(png)
    with pytest.raises(ValueError, match="pure"):
        font.rebuild(member, png, output)
    assert font.decode(output) == expected
    assert member.read_bytes() == blob


def test_inventory_and_invalid_inputs(tmp_path):
    blob = lz.compress(bytes(64134), lz.LZ11)
    (row,) = pac_inventory.member_rows(font.ARCHIVE, font.MEMBER, {font.MEMBER: blob})
    assert (row.access, row.options, row.decoded_size) == ("editor", "rpg-font", 64134)
    assert pac_inventory.editor("other", font.MEMBER, ".lzchar", b"") == ""
    with pytest.raises(ValueError, match="64134"):
        pac_inventory.editor("RPG", font.MEMBER, ".lzchar", bytes(64135))
    member = tmp_path / font.MEMBER
    member.write_bytes(lz.compress(bytes(64134), lz.LZ10))
    with pytest.raises(ValueError, match="LZ11"):
        font.decode(member)
    with pytest.raises(ValueError, match="LZ11"):
        list(
            pac_inventory.member_rows(
                font.ARCHIVE, font.MEMBER, {font.MEMBER: member.read_bytes()}
            )
        )
    with pytest.raises(ValueError, match="192 x 2676"):
        font.glyphs(Image.new("1", (192, 2675)))


def test_table_boundaries():
    assert len(set(font.codes())) == 3563
    assert font.locate(0x8140) == (0, 0, 0)
    assert font.locate(0x82A0) == (210, 24, 156)
    assert font.locate(0x889F) == (598, 72, 444)
    assert font.locate(0x9872) == (3562, 120, 2664)


@pytest.mark.parametrize("code", [0x41, 0x817F, 0x8790, 0x879C, 0x9873])
def test_gap_or_duplicate(code):
    with pytest.raises(ValueError, match="no RPG glyph"):
        font.locate(code)
