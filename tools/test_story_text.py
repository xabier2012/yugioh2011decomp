"""Independent examples for the single-page story caption replay."""

import pytest

pytest.importorskip("unicorn")
from check_story_text import caption_steps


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
