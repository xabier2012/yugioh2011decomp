"""Independent examples for the single-page story caption replay."""

import pytest

pytest.importorskip("unicorn")
from check_story_text import (
    KOREAN,
    LATIN,
    PAGE_BYTES,
    caption_bitmap,
    caption_steps,
    draw_caption_glyph,
)


def test_caption_control_and_multibyte_trail():
    assert list(caption_steps("j", b"\\co05\x81\\A")) == [
        (7, 2, 0, 5, b"\x81\\"),
        (8, 3, 0, 5, b"A"),
        (9, 3, 0, 5, None),
    ]


def test_caption_localized_glyphs():
    assert list(caption_steps("k", b"-A0z \xb8\xe7")) == [
        (1, 2, 0, 15, b"\x81\x7c"),
        (2, 4, 0, 15, b"\x82\x60"),
        (3, 6, 0, 15, b"\x82\x4f"),
        (4, 8, 0, 15, b"\x82\x9a"),
        (5, 9, 0, 15, b" "),
        (7, 11, 0, 15, b"\xb8\xe7"),
        (8, 11, 0, 15, None),
    ]
    assert [step[-1] for step in caption_steps("s", b"\xed\xb7\xbc\xbd")] == [
        b"\xed", b"\x95", b"\x8c", b"\x9c", None,
    ]


def test_caption_wrap_and_line_break():
    assert list(caption_steps("e", b"A" * 40 + b"B\\n\\co07Z"))[-5:] == [
        (40, 0, 1, 15, b"A"),
        (41, 1, 1, 15, b"B"),
        (43, 0, 2, 15, None),
        (49, 1, 2, 7, b"Z"),
        (50, 1, 2, 7, None),
    ]


@pytest.mark.parametrize("text, reason", [
    (b"\\co0", "unsupported"), (b"\\coA5", "unsupported"), (b"@", "unsupported"),
    (b"\x81", "truncated"), (b"\n\n\n", "single page"),
])
def test_caption_limits(text, reason):
    with pytest.raises(ValueError, match=reason):
        list(caption_steps("j", text))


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
