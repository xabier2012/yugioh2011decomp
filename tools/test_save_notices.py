"""Check the layout probe without any game assets."""

import zlib

import pytest
from check_save_notices import wifi_ink


@pytest.mark.parametrize("width", [27, 29])
def test_wifi_ink_across_tile_boundaries(width):
    tiles = bytearray(width * 24 * 32)
    # Rightmost pixel in the first tile, then leftmost in the next column and tile row.
    tiles[31] = 0xA0
    tiles[(width + 1) * 32] = 0x0B
    crc = zlib.crc32(bytes([10, 0, 0, 11]))
    assert wifi_ink(tiles, width, 6) == (7, 1, 2, crc)
    assert wifi_ink(tiles, width, 7) == (7, 0, 1, crc)


def test_wifi_ink_rejects_empty_page():
    with pytest.raises(SystemExit, match="empty Wi-Fi notice"):
        wifi_ink(bytes(29 * 24 * 32), 29, 0)
