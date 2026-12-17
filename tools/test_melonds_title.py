"""Synthetic checks for the title screen comparison. No emulator or ROM required."""

import pytest
from check_melonds_title import mismatches, object_pixels
from PIL import Image


@pytest.mark.parametrize("flip", [0, 0x1000, 0x2000, 0x3000])
def test_tile_boundary_and_flips(flip):
    # A 16 by 16 object starts one 128-byte character into the sheet.
    sheet = bytearray(128 + 256)
    sheet[128 + 64 + 2] = 1
    sheet[128 + 128 + 8] = 2
    attrs = (0x2003, 0x4005 | flip, 0x400B)

    def point(x, y):
        return 5 + (15 - x if flip & 0x1000 else x), 3 + (15 - y if flip & 0x2000 else y)

    assert dict(object_pixels(sheet, [0, 31, 0x7FFF], 10, attrs)) == {
        point(10, 0): 31,
        point(0, 9): 0x7FFF,
    }


def test_wrap_and_transparency():
    sheet = bytearray(64)
    sheet[:2] = b"\x01\x01"
    sheet[8:10] = b"\x01\x01"
    assert dict(object_pixels(sheet, [0x7FFF, 0], 0, (0x20FF, 511, 0))) == {(0, 0): 0}


@pytest.mark.parametrize("a", [0, 0x2100, 0x2200, 0x2400, 0x2800])
def test_unsupported_object(a):
    with pytest.raises(ValueError, match="visible"):
        list(object_pixels(bytes(64), [], 0, (a, 0, 0)))


@pytest.mark.parametrize("base", [0, 2])
def test_sheet_bounds(base):
    with pytest.raises(ValueError, match="outside"):
        list(object_pixels(bytes(64), [], 1, (0x2000, 0, base)))


def test_native_color_and_geometry():
    image = Image.new("RGB", (256, 192))
    image.putpixel((195, 156), (251, 113, 0))
    expected = {(195, 156): 31 | 14 << 5, (200, 156): 0}
    assert mismatches(image, expected) == 0
    image.putpixel((195, 156), (247, 113, 0))
    assert mismatches(image, expected) == 1
    image.putpixel((200, 156), (0, 0, 8))
    assert mismatches(image, expected) == 2
    with pytest.raises(ValueError, match="native"):
        mismatches(image.resize((512, 384)), expected)
