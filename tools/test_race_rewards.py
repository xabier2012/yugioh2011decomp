"""Check the course 5 receipt sequence without opening an emulator window."""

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


def test_picture_uses_five_bits_per_channel():
    screen = Image.new("RGB", (256, 384), (251, 65, 227))
    picture = bytes((255, 64, 230)) * 4096
    rewards.check_picture(screen, picture)
    screen.putpixel((159, 121), (247, 65, 227))
    with pytest.raises(SystemExit, match="wrong race reward picture"):
        rewards.check_picture(screen, picture)


def run_sequence(monkeypatch, *messages, wrong_picture=False):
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
    rewards.play_reward(None, 3527, (b"\xff" if wrong_picture else b"\0") * 12288)
    assert press.call_count == 6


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
