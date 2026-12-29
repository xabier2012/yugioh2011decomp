"""Independent examples for story caption pixels."""

from check_story_text import (
    KOREAN,
    LATIN,
    PAGE_BYTES,
    caption_bitmap,
    draw_caption_glyph,
    printing_delays,
)


def test_delays_at_speed_command():
    before = [(0, 1, 3), (0, 2, 3)]
    for speed in (None, 0, 1, 2, 3, 4):
        assert list(printing_delays(3, 0, speed)) == before
    for speed in (5, 99):
        assert list(printing_delays(3, 0, speed)) == before + [(5, n, speed) for n in range(speed)]
    assert list(printing_delays(3, 3, None)) == []  # Counter retained after LF.
    assert list(printing_delays(0, 0, 3)) == [(5, 0, 3), (5, 1, 3), (5, 2, 3)]


def test_caption_tile_edges_and_overlapping_shadow():
    page = bytearray(PAGE_BYTES)
    # Pixel (7, 7) casts its shadow at (8, 8), under the second foreground pixel.
    draw_caption_glyph(page, b"\x80\x40" + bytes(10), 7, 7, 5)
    expected = bytearray(PAGE_BYTES)
    expected[31] = 0x50
    expected[0x420] = 5
    expected[0x424] = 0x80
    assert page == expected


def test_caption_transparent_and_packed_colors():
    page = bytearray(PAGE_BYTES)
    draw_caption_glyph(page, b"\x80" + bytes(11), 0, 0, 0)
    assert page[:5] == b"\0\0\0\0\x80"
    # The full 0x14 multiplier colors the adjacent pixel as well.
    draw_caption_glyph(page, b"\x80" + bytes(11), 0, 0, 20)
    assert page[:5] == b"\x14\0\0\0\x80"


def test_caption_last_glyph_edit_preserves_neighbor():
    page = bytearray(PAGE_BYTES)
    page[0x5424] = 0x70
    sheet = bytes(90 * 12) + b"\x80" + bytes(11)
    bitmap = caption_bitmap({LATIN: sheet}, "e", b"Z")
    draw_caption_glyph(page, bitmap, 8, 169, 7)
    assert page[0x5424] == 0x77
    assert page[0x5428] == 0x80
    assert sum(bool(b) for b in page) == 2


def test_caption_korean_second_lane_and_dot():
    sheet = bytearray(413 * 24)
    sheet[279 * 24:279 * 24 + 2] = b"\x02\x01"
    sheet[412 * 24 + 1] = 0x80
    assert caption_bitmap({KOREAN: sheet}, "k", b"\xa1\xa4") == b"\x20\x10" + bytes(22)
    bitmap = caption_bitmap({KOREAN: sheet}, "k", b"\x81\x7c")
    page = bytearray(PAGE_BYTES)
    draw_caption_glyph(page, bitmap, 8, 137, 5)
    assert page[0x4444] == 5
    assert page[0x4448] == 0x80
