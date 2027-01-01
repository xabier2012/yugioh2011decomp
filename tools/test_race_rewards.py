"""Check the course 5 receipt sequence without opening an emulator window."""

import struct
from unittest.mock import Mock

import check_race_rewards as rewards
import pytest
from PIL import Image


@pytest.mark.parametrize(("low", "high", "expected"), [
    (0, 0, (3408, 3508, 3579, 3456, 3589)),
    (1, 8, (3559, 3508, 3579, 3456, 3589)),
    (40, 60, (3527, 3527, 3559, 3456, 3559)),
    (100, 100, (3527, 3527, 3559, 3543, 3559)),
])
def test_seed_17_with_two_object_1_pickups(low, high, expected):
    assert rewards.seeded_cards(low, high, 2) == expected


@pytest.mark.parametrize("cutoffs", [
    (-1, 0, 40, 60), (5, 0, 40, 60), (3, -1, 40, 60), (3, 3, 40, 60),
    (3, 0, -1, 60), (3, 0, 61, 60), (3, 0, 40, 101),
])
def test_invalid_override_rejected_before_loading_rom(monkeypatch, cutoffs, capsys):
    monkeypatch.setattr("sys.argv", ["check", "unused", "--cutoffs", *map(str, cutoffs)])
    with pytest.raises(SystemExit) as exc:
        rewards.main()
    assert exc.value.code == 2
    assert "0 <= exclusive <= local <= 100" in capsys.readouterr().err


def test_direct_requires_pickup_comparison(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["check", "unused", "--direct"])
    with pytest.raises(SystemExit) as exc:
        rewards.main()
    assert exc.value.code == 2
    assert "--direct requires --pair --pickup-dp" in capsys.readouterr().err


def test_picture_uses_five_bits_per_channel():
    screen = Image.new("RGB", (256, 384), (251, 65, 227))
    picture = bytes((255, 64, 230)) * 4096
    rewards.check_picture(screen, picture)
    screen.putpixel((159, 121), (247, 65, 227))
    with pytest.raises(SystemExit, match="wrong race reward picture"):
        rewards.check_picture(screen, picture)


def run_sequence(monkeypatch, *messages, wrong_picture=False, pair=False, dp=10):
    """Supply the five real menu steps, then the indicated message signatures."""
    monkeypatch.setattr(rewards, "time", Mock(monotonic=lambda: 0))
    press = Mock()
    monkeypatch.setattr(rewards, "press", press)
    signatures = [step[2] for step in rewards.STEPS[:4]]
    signatures.extend((0x515D3645, rewards.STEPS[4][2], *messages))
    sequence = iter(signatures)
    monkeypatch.setattr(rewards, "zlib", Mock(crc32=lambda pixels: next(sequence)))
    image = Image.new("RGB", (256, 384))

    def window(root, seconds, inspect):
        return any(inspect(None, None, image) for _ in range(5 + len(messages)))

    monkeypatch.setattr(rewards, "run_window", window)
    second = (3543, bytes(12288)) if pair else None
    rewards.play_reward(None, 3527, (b"\xff" if wrong_picture else b"\0") * 12288, second=second, dp=dp)
    if pair:
        assert [call.args[2] for call in press.call_args_list] == ["A"] * 11 + ["Right", "Up", "A", "A"]
    else:
        assert press.call_count == 6


@pytest.mark.parametrize("repeat", [None, *rewards.RECEIPTS.values(), rewards.CARD_MESSAGES[3543]])
def test_pair_restart_at_save_point(monkeypatch, repeat):
    press = Mock()
    monkeypatch.setattr(rewards, "press", press)
    monkeypatch.setattr(rewards, "time", Mock(monotonic=lambda: 0))
    image = Image.new("RGB", (256, 384))
    signatures = iter([rewards.STEPS[0][2], 0x515D3645, rewards.STEPS[4][2],
                       repeat or 0, 0xEA7A13F3, 0, 0x43DFDE8C,
                       0, 0x9DE305A1, 0xCDD14662, 0x6544DE0B])
    monkeypatch.setattr(rewards, "zlib", Mock(crc32=lambda pixels: next(signatures)))

    def window(root, seconds, inspect):
        for count in (1, 2, 2, 3, 4):
            assert not inspect(None, None, image)
            assert press.call_count == count
        return inspect(None, None, image)

    monkeypatch.setattr(rewards, "run_window", window)
    if repeat:
        with pytest.raises(SystemExit, match="race prize repeated"):
            rewards.play_field(None, (), restart=True)
    else:
        rewards.play_field(None, (), restart=True)
        assert [call.args[2] for call in press.call_args_list] == ["A"] * 4


@pytest.mark.parametrize("dp", [10, 25])
def test_pair_through_save(monkeypatch, dp):
    first, second = rewards.CARD_MESSAGES[3527], rewards.CARD_MESSAGES[3543]
    run_sequence(monkeypatch, first, first, second, second, rewards.RECEIPTS[dp],
                 0, 0x02249E00, 0, 0x2A6CB6CB, 0, 0x30823736, 0, 0xABCF44EF,
                 0, 0xEA7A13F3, 0, 0x9DE305A1, 0xCDD14662,
                 0x6544DE0B, pair=True, dp=dp)


def test_wrong_receipt_after_both_cards(monkeypatch):
    first, second = rewards.CARD_MESSAGES[3527], rewards.CARD_MESSAGES[3543]
    with pytest.raises(SystemExit, match="race DP receipt"):
        run_sequence(monkeypatch, first, second, rewards.TEN_DP, pair=True, dp=25)


def test_pickup_requires_pair(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["check", "unused", "--pickup-dp", "25"])
    with pytest.raises(SystemExit) as exc:
        rewards.main()
    assert exc.value.code == 2
    assert "--pickup-dp requires --pair" in capsys.readouterr().err


def test_one_card_cannot_stand_in_for_two(monkeypatch):
    first = rewards.CARD_MESSAGES[3527]
    with pytest.raises(SystemExit, match="reached DP before"):
        run_sequence(monkeypatch, first, first, rewards.TEN_DP, pair=True)


def test_pair_requires_the_documented_draw(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["check", "unused", "--pair", "--cutoffs", "3", "0", "1", "8"])
    with pytest.raises(SystemExit) as exc:
        rewards.main()
    assert exc.value.code == 2
    assert "--pair requires" in capsys.readouterr().err


def test_restart_requires_pair_and_emulator(monkeypatch, capsys):
    for options in (["--pair", "--cutoffs", "3", "0", "40", "60"], ["--melonds", "unused"]):
        monkeypatch.setattr("sys.argv", ["check", "unused", "--restart", *options])
        with pytest.raises(SystemExit) as exc:
            rewards.main()
        assert exc.value.code == 2
        assert "--restart requires" in capsys.readouterr().err


def test_pair_reload(monkeypatch):
    cart = Mock(profile=0x20000, story=0x30000)
    menu = bytearray(65536)
    struct.pack_into("<I", menu, rewards.PROFILES[0] + rewards.DUEL_POINTS, 100)
    load = Mock()
    monkeypatch.setattr(rewards, "load_field_save", load)
    collection = bytearray(rewards.COLLECTION_SIZE)
    collection[43] = collection[51] = 0x10
    collection[2240] = collection[2256] = 11
    cart.cpu.mem_read.side_effect = lambda addr, size: {
        cart.story + 4: b"data/tow04.ws\0", cart.profile + rewards.COLLECTION: collection,
    }[addr][:size]
    cart.word.return_value = 110
    cart.call.return_value = 0
    rewards.check_pair_save(cart, menu)
    load.assert_called_once_with(cart, menu)
    restart = Mock()
    monkeypatch.setattr(rewards, "load_field_restart", restart)
    struct.pack_into("<I", menu, rewards.PROFILES[0] + rewards.DUEL_POINTS, 110)
    rewards.check_pair_save(cart, menu, restart=True)
    restart.assert_called_once_with(cart, menu, 110)
    load.assert_called_once_with(cart, menu)
    with pytest.raises(SystemExit, match="paid once"):
        rewards.check_pair_save(cart, menu, restart=True, dp=25)
    cart.word.return_value = 125
    rewards.check_pair_save(cart, menu, restart=True, dp=25)
    restart.assert_called_with(cart, menu, 125)
    cart.word.return_value = 120
    with pytest.raises(SystemExit, match="paid once"):
        rewards.check_pair_save(cart, menu, restart=True)
    cart.word.return_value = 110
    collection[43] = 0x20
    with pytest.raises(SystemExit, match="both race cards"):
        rewards.check_pair_save(cart, menu, restart=True)
    collection[43] = 0x10
    struct.pack_into("<I", menu, rewards.PROFILES[0] + rewards.DUEL_POINTS, 100)
    for offset in (43, 51, 2240, 2256, 52):
        collection[offset] ^= 0x10
        with pytest.raises(SystemExit, match="both race cards"):
            rewards.check_pair_save(cart, menu)
        collection[offset] ^= 0x10
    cart.call.side_effect = lambda name, key: 10 if key == 21 else 0
    with pytest.raises(SystemExit, match="variable 21"):
        rewards.check_pair_save(cart, menu)
    cart.word.return_value = 100
    with pytest.raises(SystemExit, match="paid once"):
        rewards.check_pair_save(cart, menu)


def test_partial_caption_and_repeated_frame_do_not_advance(monkeypatch):
    card = rewards.CARD_MESSAGES[3527]
    run_sequence(monkeypatch, 0, card, card, rewards.TEN_DP)


def test_wrong_card_with_matching_picture(monkeypatch):
    with pytest.raises(SystemExit, match="race card name"):
        run_sequence(monkeypatch, rewards.CARD_MESSAGES[3542], rewards.TEN_DP)


def test_right_card_with_wrong_picture(monkeypatch):
    with pytest.raises(SystemExit, match="wrong race reward picture"):
        run_sequence(monkeypatch, rewards.CARD_MESSAGES[3527], rewards.TEN_DP, wrong_picture=True)


def test_dp_without_card(monkeypatch):
    with pytest.raises(SystemExit, match="reached DP before"):
        run_sequence(monkeypatch, rewards.TEN_DP)


def test_missing_dp(monkeypatch):
    with pytest.raises(SystemExit, match="timeout waiting for 10 DP"):
        run_sequence(monkeypatch, rewards.CARD_MESSAGES[3527])
