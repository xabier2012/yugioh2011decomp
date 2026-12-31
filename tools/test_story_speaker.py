"""Check speaker frame boundaries independently of the linked game."""

import struct
from types import SimpleNamespace

import pytest
from check_story_speaker import MAP, SpeakerReplay, cyan_stripe


@pytest.mark.parametrize(("lang", "size", "inset", "padding", "left", "width"), [
    ("e", 0, 2, 2, 0, 0),
    ("e", 5, 0, 2, 0, 7),
    ("e", 5, 2, 2, 2, 7),
    ("e", 24, 0, 2, 0, 21),
    ("e", 25, 0, 2, 0, 20),
    ("e", 24, 2, 2, 2, 19),  # Keep the inset when only the padding fails.
    ("e", 25, 2, 1, 0, 21),  # The inset fails, but the padding fits.
    ("e", 27, 0, 2, 0, 21),
    ("j", 1, 0, 20, 0, 21),
    ("j", 19, 0, 2, 0, 21),
    ("k", 20, 0, 2, 0, 20),
    ("j", 30, 0, 2, 0, 30),
])
def test_speaker_frame(lang, size, inset, padding, left, width):
    columns = [tuple(range(n, n + 3)) for n in range(0, 15, 3)]
    data = bytearray(b"\xA5" * 320)
    pieces = [3] * (max(width, 21) + 2) if size else [3] * 22
    pieces[0] = 1
    if size:
        pieces[left:left + width + 2] = [0] + [2] * width + [4]
    for x, piece in enumerate(pieces):
        for y, value in enumerate(columns[piece], 1):
            struct.pack_into("<H", data, y * 64 + x * 2, value)

    def read(address, length):
        assert (address, length) == (MAP + 13 * 64, len(data))
        return data

    replay = SimpleNamespace(cpu=SimpleNamespace(mem_read=read), columns=columns, inset=inset, padding=padding)
    assert SpeakerReplay.check_frame(replay, b"A" * size, lang) == (left * 8, width)
    for pos in (0, 64 + 2 * (left + width + 1), len(data) - 1):
        data[pos] ^= 1
        with pytest.raises(SystemExit, match="neighboring cells"):
            SpeakerReplay.check_frame(replay, b"A" * size, lang)
        data[pos] ^= 1


@pytest.mark.parametrize(("offset", "width", "last"), [(0, 5, 51), (16, 7, 83)])
def test_cyan_stripe(offset, width, last):
    gold = (251, 229, 30)
    cyan = (40, 235, 239)
    pixels = {(x, y): gold for x in range(256) for y in (129, 130)}
    assert not cyan_stripe(pixels, offset, width)
    for x in range(offset + 3, last + 1):
        pixels[x, 130] = cyan
    assert not cyan_stripe(pixels, offset, width)
    pixels[last + 1, 129] = cyan
    assert cyan_stripe(pixels, offset, width)
    for pos in ((offset + 2, 130), (offset + 3, 130), (last - 8, 130), (last, 130), (last + 2, 129)):
        original = pixels[pos]
        pixels[pos] = gold if original == cyan else cyan
        assert not cyan_stripe(pixels, offset, width)
        pixels[pos] = original
