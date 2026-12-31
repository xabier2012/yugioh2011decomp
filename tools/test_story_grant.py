"""Check field pickup verification without opening a native window."""

import struct
import zlib
from unittest.mock import Mock

import check_story_grant as grant
import pytest


def cartridge(copies, *, loaded_profile=1):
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
        offset = {
            cart.story + 4: grant.STORIES[1 - loaded_profile] + 4,
            cart.profile + grant.COLLECTION: grant.PROFILES[loaded_profile] + grant.COLLECTION,
        }[address]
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


@pytest.mark.parametrize("dp", [30, 60])
def test_dp_pickup_requires_the_new_balance_and_no_card(dp):
    def setup(copies, balance):
        cart, output = cartridge(copies)
        first = grant.PROFILES[0]
        struct.pack_into("<I", output, first + grant.DUEL_POINTS, 100)
        offset = grant.PROFILES[1] + grant.COLLECTION
        if not copies:
            output[offset + grant.FLAGS + grant.INDEX] = 0
        for start in grant.PROFILES:
            end = start + grant.PROFILE_SIZE - 4
            struct.pack_into("<I", output, end, zlib.crc32(output[start:end]))
        cart.word.side_effect = [1, balance]
        return cart, output

    grant.check_save(*setup(0, 100 + dp), 0, dp=dp)
    with pytest.raises(SystemExit, match="loaded DP"):
        grant.check_save(*setup(0, 100), 0, dp=dp)
    with pytest.raises(SystemExit, match="loaded collection"):
        grant.check_save(*setup(1, 100 + dp), 0, dp=dp)


def test_retry_story_once_and_only_while_selected(monkeypatch):
    clock = Mock()
    clock.monotonic.return_value = 10
    press = Mock()
    monkeypatch.setattr(grant, "press", press)
    monkeypatch.setattr(grant, "time", clock)
    monkeypatch.setattr(grant, "zlib", Mock(crc32=lambda pixels: pixels))
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value

    def window(root, seconds, inspect):
        def show(fields):
            screen.crop.side_effect = lambda rect: Mock(tobytes=lambda: fields.get(rect))
            press.reset_mock()
            inspect(None, 1, image)
            return [call.args[2] for call in press.call_args_list]

        for _, box, crc, _ in grant.STEPS[:4]:
            assert show({box: crc}) == ["A"]
        icon = {grant.STORY: grant.STEPS[4][2]}
        title = {(55, 197, 196, 211): 0x515D3645}
        assert show({**icon, **title}) == ["A"]
        assert not show({**icon, **title})
        clock.monotonic.return_value = 14
        assert not show(icon)
        assert not show(title)
        assert show({**icon, **title}) == ["A"]
        clock.monotonic.return_value = 18
        assert not show({**icon, **title})
        return True

    monkeypatch.setattr(grant, "run_window", window)
    grant.play(None, dp=60)


def restart_save(copies):
    cart, first = cartridge(copies, loaded_profile=0)
    cart.backup[:] = first
    second = first.copy()
    struct.pack_into("<I", second, grant.DIRECTORIES[0] + 4, (4 << 20) | (1 << 27))
    for slots, size, source in ((grant.PROFILES, grant.PROFILE_SIZE, 1), (grant.STORIES, grant.STORY_SIZE, 0)):
        start, end = slots[source], slots[1 - source]
        second[end:end + size] = first[start:start + size]
    cart.call.side_effect = [1, 0, 1]
    cart.word.side_effect = [100]
    return cart, second


@pytest.mark.parametrize("copies", [1, 2])
def test_second_save_loads_the_new_pair(copies):
    cart, second = restart_save(copies)
    grant.check_restart(cart, second, copies)
    cart.load_copy.assert_called_once_with(0, 100, False, language=1, story_index=1)
    assert cart.backup == second


def test_restart_rejects_stale_save_or_damaged_previous_copy():
    cart, second = restart_save(1)
    with pytest.raises(SystemExit, match="restart generation"):
        grant.check_restart(cart, cart.backup, 1)
    second[grant.STORIES[0] + 0x42] ^= 1
    with pytest.raises(SystemExit, match="previous copy intact"):
        grant.check_restart(cart, second, 1)
    cart.load_copy.assert_not_called()


def test_restart_rejects_an_extra_copy():
    cart, second = restart_save(1)
    second[grant.PROFILES[0] + grant.COLLECTION + grant.INDEX // 2] = 2
    with pytest.raises(SystemExit, match="loaded collection"):
        grant.check_restart(cart, second, 1)


def test_radar_requires_the_player_at_the_pickup():
    screen = Mock()
    marker = {(x, y) for x in (193, 194) for y in (30, 31)}
    screen.getpixel.side_effect = lambda point: (251, 65, 227) if point in marker else (0, 0, 0)
    assert grant.at_pickup(screen)
    marker.remove((194, 31))
    assert not grant.at_pickup(screen)


def test_restart_requires_the_marker_and_rejects_another_pickup(monkeypatch):
    press = Mock()
    monkeypatch.setattr(grant, "press", press)
    monkeypatch.setattr(grant, "time", Mock())
    monkeypatch.setattr(grant, "zlib", Mock(crc32=lambda pixels: 0x386627D1 if pixels == b"\x01" else pixels))
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value

    def window(root, seconds, inspect):
        def show(fields):
            screen.crop.side_effect = lambda rect: Mock(tobytes=lambda: fields.get(rect, b""))
            press.reset_mock()
            inspect(None, 1, image)
            return [call.args[2] for call in press.call_args_list]

        _, title, crc, _ = grant.STEPS[0]
        assert show({title: crc}) == ["A"]
        assert show({grant.STORY: grant.STEPS[4][2], (55, 197, 196, 211): 0x515D3645}) == ["A"]
        bar = {(154, 62, 245, 94): 0xE6761EFD}
        assert show(bar) == ["Up"]
        screen.getpixel.return_value = (0, 0, 0)
        assert not show(bar)
        screen.getpixel.return_value = (251, 65, 227)
        assert show(bar) == ["A"]
        show({(6, 136, 208, 166): b"\xff"})
        pytest.fail("accepted another pickup")

    monkeypatch.setattr(grant, "run_window", window)
    with pytest.raises(SystemExit, match="pickup dialogue returned"):
        grant.play(None, restart=True)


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
