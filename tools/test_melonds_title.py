"""Synthetic checks for the title screen comparison. No emulator or ROM required."""

import pytest
from check_melonds_title import (
    SHADOW,
    bike_counts,
    bike_layer,
    check_background,
    mismatches,
    object_pixels,
    shadow_rgb6,
)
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


def test_shadow_masks_only_nonzero_texels():
    tiles = bytearray(192)
    tiles[0] = 1
    tiles[128:130] = b"\x02\x02"
    shadow = (0x2400, 0, 0)
    body = (0x2000, 0, 1)
    assert bike_layer(tiles, [0, 1, 2], 0, [shadow, body]) == {(0, 0): SHADOW | 1, (1, 0): 2}
    assert bike_layer(tiles, [0, 1, 2], 0, [body, shadow]) == {(0, 0): 2, (1, 0): 2}


def test_bike_priority_and_visible_mismatch():
    image = Image.new("RGB", (256, 192))
    image.putpixel((2, 0), (248, 0, 0))
    first = {(0, 0): 1, (1, 0): SHADOW, (2, 0): 31}
    second = {(1, 0): 2, (2, 0): 3, (3, 0): 0}
    third = {(4, 0): 0}
    menu = {(0, 0): 0}
    assert bike_counts(image.load(), menu, [first, second, third]) == [1, 1, 1]
    assert bike_counts(image.load(), menu, [second, first, third]) is None
    assert bike_counts(image.load(), menu, [first, second, first]) is None
    image.putpixel((4, 0), (0, 8, 0))
    assert bike_counts(image.load(), menu, [first, second, third]) is None


def test_shadow_weights_and_clipping():
    assert shadow_rgb6(0, 0x5A91) == (23, 28, 30)
    assert shadow_rgb6(31, 0x5A91) == (54, 28, 30)
    assert shadow_rgb6(0x7FFF, 0x7FFF) == (63, 63, 63)


def test_scroll_wrap_shadow_priority_and_split_capture():
    rows = [list(range(512)) for _ in range(192)]
    image = Image.new("RGB", (256, 192))
    pixels = image.load()
    for y in range(48, 192):
        for x in range(256):
            color = (x + 508) % 512
            pixels[x, y] = ((color & 31) * 8, (color >> 5) * 8, 0)
    pixels[21, 100] = (216, 0, 0)
    pose = [{(21, 100): SHADOW | 31, (22, 100): SHADOW}, {(21, 100): 0}]
    menu = {(22, 100): 0}
    assert check_background(pixels, menu, pose, rows) == (508, 1)
    assert check_background(pixels, menu, pose[::-1], rows) is None
    pixels[21, 100] = (220, 0, 0)
    assert check_background(pixels, menu, pose, rows) is None
    pixels[21, 100] = (216, 0, 0)
    pixels[0, 191] = pixels[20, 191]
    assert check_background(pixels, menu, pose, rows) is None
