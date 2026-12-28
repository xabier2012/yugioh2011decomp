"""Independent checks for the home dialogue preview."""

import lcfont
import lz
import pac
import pytest
from check_melonds_race import caption_matches
from check_story_font import changes, edit_font
from check_story_lines import HOME, WEST, caption_image, localized_reply, row_advances
from check_story_text import LATIN
from PIL import Image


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


def test_latin_example_round_trip(tmp_path):
    raw = bytearray(lcfont.FONTS[LATIN].length)
    raw[1053] = 0x28
    members = [(LATIN, lz.compress(bytes(raw), lz.LZ11)), ("other", b"unchanged")]
    base = {lcfont.ARCHIVE: pac.pack_pac(members), "script": b"same"}
    output = tmp_path / "example"
    result = edit_font(base, export=output)
    raw[1054] = 0x28
    members[0] = LATIN, lz.compress(bytes(raw), lz.LZ11)
    assert result == {**base, lcfont.ARCHIVE: pac.pack_pac(members)}
    assert edit_font(base, sheet=output / (LATIN + ".png")) == result
    with pytest.raises(FileExistsError):
        edit_font(base, export=output)
    with pytest.raises(SystemExit, match="original W"):
        edit_font(result)


def test_caption_foreground_and_shadow():
    original = Image.new("P", (256, 56))
    page = original.copy()
    page.putpixel((10, 11), 15)
    page.putpixel((11, 12), 8)
    assert changes(original, page) == {(10, 147): (0, 15), (11, 148): (0, 8)}
    screen = Image.new("RGB", (256, 384), (12, 52, 81))
    screen.putpixel((10, 147), (251, 251, 251))
    assert not caption_matches(screen, page)
    screen.putpixel((11, 148), (0, 0, 0))
    assert caption_matches(screen, page)
    assert not caption_matches(screen, original)
    # Keep the animated prompt outside the comparison, but catch stray text.
    screen.putpixel((237, 175), (0, 0, 0))
    assert caption_matches(screen, page)
    screen.putpixel((200, 153), (0, 0, 0))
    assert not caption_matches(screen, page)
