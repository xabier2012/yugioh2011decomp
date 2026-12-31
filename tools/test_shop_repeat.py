"""Exercise counter and delivered-card checks independently of the emulator."""

import struct
import zlib
from unittest.mock import Mock

import check_shop_repeat as shop
import pytest


@pytest.mark.parametrize("by_pack", [False, True])
def test_second_order_requires_the_expected_fifth_card_and_counter(by_pack):
    cart = Mock(profile=0x20000)
    cart.backup = bytearray(65536)
    old, new = shop.PROFILES
    struct.pack_into("<I", cart.backup, new + shop.DUEL_POINTS, 350)
    cart.backup[new + shop.RISE + 1] = 0x20 if by_pack else 0x10
    cart.backup[new + shop.COLLECTION:new + shop.COLLECTION + 3] = bytes([0x22, 0x22, 0x02])
    indices = dict(zip((*shop.COMMONS, shop.DUPLICATE, shop.MISSING), range(6), strict=True))

    def verify(counts, counter):
        data = cart.backup.copy()
        for slot, directory in enumerate(shop.DIRECTORIES):
            word = ((4 + slot) << 20) | (slot << 24) | (1 << 27)
            struct.pack_into("<4sI", data, directory, b"FAT_", word)
            end = directory + 0x3CC
            struct.pack_into("<I", data, end, zlib.crc32(data[directory:end]))
            struct.pack_into("<I", data, directory + 0x5E4, zlib.crc32(data[directory + 0x400:directory + 0x5E4]))
        data[old:old + shop.PROFILE_SIZE] = data[new:new + shop.PROFILE_SIZE]
        data[old:old + 4] = b"SYS_"
        data[new:new + 4] = b"SYS_"
        struct.pack_into("<I", data, new + shop.DUEL_POINTS, 200)
        data[new + shop.RISE:new + shop.RISE + 4] = bytes([1, counter, 100 if by_pack else 98, 0])
        data[new + shop.SYNCHRO + 1] = 0xA8
        start = new + shop.COLLECTION
        data[start:start + 3] = bytes([0x33, 0x33, counts])
        data[start + shop.FLAGS:start + shop.FLAGS + 6] = b"\x19" * 6
        for offset in shop.PROFILES:
            end = offset + shop.PROFILE_SIZE - 4
            struct.pack_into("<I", data, end, zlib.crc32(data[offset:end]))

        def read(address, size):
            offset = new + address - cart.profile
            return data[offset:offset + size]

        cart.cpu.mem_read.side_effect = read
        shop.check_order(cart, data, 2, by_pack, indices)

    counts = 0x12 if by_pack else 0x03
    counter = 0 if by_pack else 0x10
    with pytest.raises(SystemExit, match="all card counts"):
        verify(0x03 if by_pack else 0x12, counter)
    with pytest.raises(SystemExit, match="RISE row"):
        verify(counts, 0x20)
    verify(counts, counter)
    cart.load_copy.assert_called_once_with(1, 200, False, language=1, story_index=1)
