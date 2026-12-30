"""Negative controls for the first profile produced by New Game."""

import struct
import zlib

import pytest
from check_melonds_new_game import check_profile
from check_story_save import DIRECTORIES, DUEL_POINTS, PROFILE_SIZE, PROFILES


def cartridge(amount):
    data = bytearray(65536)
    struct.pack_into("<4sI", data, DIRECTORIES[1], b"FAT_", (1 << 20) | (1 << 24))
    profile = memoryview(data)[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    profile[:4] = b"SYS_"
    profile[13] = ord("a")
    struct.pack_into("<I", profile, DUEL_POINTS, amount)
    struct.pack_into("<I", profile, PROFILE_SIZE - 4, zlib.crc32(profile[:-4]))
    return data


@pytest.mark.parametrize("amount", [1500, 5000])
def test_initial_balance(amount):
    data = cartridge(amount)
    check_profile(data, amount)
    with pytest.raises(SystemExit, match="saved DP"):
        check_profile(data, amount + 1)


@pytest.mark.parametrize(("offset", "label"), [
    (DIRECTORIES[1], "first directory"),
    (DIRECTORIES[1] + 7, "generation and profile copy"),
    (PROFILES[1], "profile tag"),
    (PROFILES[1] + DUEL_POINTS, "profile CRC"),
])
def test_invalid_profile(offset, label):
    data = cartridge(1500)
    data[offset] ^= 1
    with pytest.raises(SystemExit, match=label):
        check_profile(data, 1500)
