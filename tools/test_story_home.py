"""Independent checks for the home dialogue preview."""

import pytest
from check_story_lines import HOME, WEST, caption_image, localized_reply, row_advances


@pytest.mark.parametrize("size,expected", [
    (40, [240]), (41, [240, 6]), (120, [240] * 3), (121, [240] * 3 + [6]),
    (254, [240] * 6 + [84]),
])
def test_plain_row_boundaries(size, expected):
    assert row_advances("s", b"\xf1" * size) == expected


def test_caption_advances():
    assert row_advances("s", b"\xa1Gran victoria!") == [90]
    # Korean ASCII digits expand into wide glyphs before the column test.
    assert row_advances("k", b"1" * 21) == [240, 12]
    # Wrap after drawing, even when the last glyph starts in column 39.
    assert row_advances("j", b"a" * 39 + b"\x82\xa0 ") == [246, 6]


def test_preview_tile_order():
    tiles = bytearray(32 * 7 * 32)
    tiles[31] = 0x8F
    tiles[32] = 0x0F
    tiles[32 * 32] = 0x08
    tiles[-1] = 0xF0
    page = caption_image(tiles)
    assert page.size == (256, 56)
    for x, y, value in ((6, 7, 15), (7, 7, 8), (8, 0, 15), (0, 8, 8), (255, 55, 15), (0, 0, 0)):
        assert page.getpixel((x, y)) == value


def test_reject_missing_translation_row(tmp_path):
    table = tmp_path / "hom01_extra.csv"
    table.write_text("id,j,e,g,f,i,s,k\n149,a,b,c,d,e,f,g\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing message 150"):
        localized_reply(HOME, {}, table, 150)
    with pytest.raises(ValueError, match="does not match dialogue group"):
        localized_reply(WEST, {}, table, 278)
