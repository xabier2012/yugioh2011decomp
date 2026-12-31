"""Check field pickup verification without opening a native window."""

import struct
import zlib
from unittest.mock import Mock

import check_story_grant as grant
import pytest


def cartridge(copies):
    cart = Mock(profile=0x20000, story=0x30000, addr={"gSaveLoadState": 0x10000})
    cart.backup = bytearray(65536)
    cart.backup[grant.STORIES[1] + 0x42] = 7
    output = cart.backup.copy()
    cart.transfers = []
    for i, offset in enumerate(grant.DIRECTORIES):
        output[offset:offset + 4] = b"FAT_"
        word = ((2 + i) << 20) | (i << 24) | ((1 - i) << 27)
        struct.pack_into("<I", output, offset + 4, word)
        cart.transfers.append(("read", offset, grant.DIR_SIZE))
    profile, story = grant.PROFILES[1], grant.STORIES[0]
    output[story:story + 18] = b"RPG_data/bar01.ws\0"
    start = profile + grant.COLLECTION
    output[start + grant.INDEX // 2] = copies
    output[start + grant.FLAGS + grant.INDEX] = 0x0B
    for offset in grant.PROFILES:
        output[offset:offset + 4] = b"SYS_"
    for offset, size in ((grant.PROFILES[0], grant.PROFILE_SIZE), (profile, grant.PROFILE_SIZE),
                         (story, grant.STORY_SIZE)):
        end = offset + size - 4
        struct.pack_into("<I", output, end, zlib.crc32(output[offset:end]))
    cart.transfers += [("read", profile, grant.PROFILE_SIZE), ("read", story, grant.STORY_SIZE)]
    cart.call.side_effect = [1, 1, 0, 1]
    cart.word.side_effect = [1, 100]

    def read(address, size):
        offset = {cart.story + 4: story + 4, cart.profile + grant.COLLECTION: start}[address]
        return cart.backup[offset:offset + size]

    cart.cpu.mem_read.side_effect = read
    return cart, output


@pytest.mark.parametrize("copies", [1, 2])
def test_field_reward_survives_reload(copies):
    cart, output = cartridge(copies)
    grant.check_save(cart, output, copies)
    cart.call.assert_any_call("Save_Load")


@pytest.mark.parametrize("copies", [0, 2])
def test_cleared_sparkle_alone_does_not_prove_delivery(copies):
    cart, output = cartridge(copies)
    with pytest.raises(SystemExit, match="loaded collection"):
        grant.check_save(cart, output, 1)


def test_wrong_story_slot():
    cart, output = cartridge(1)
    cart.transfers[-1] = ("read", grant.STORIES[1], grant.STORY_SIZE)
    with pytest.raises(SystemExit, match="save reads"):
        grant.check_save(cart, output, 1)


def test_old_story_retains_actor():
    cart, output = cartridge(1)
    cart.call.side_effect = [1, 1, 7, 1]
    with pytest.raises(SystemExit, match="loaded variable 0xf"):
        grant.check_save(cart, output, 1)
