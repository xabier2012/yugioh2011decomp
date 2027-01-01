"""Check password confirmation scenarios without a ROM or native window."""

from pathlib import Path
from unittest.mock import Mock

import check_password_purchase as purchase
import pytest


@pytest.mark.parametrize("initial, toggle, case", [
    ("yes", False, "accept"),
    ("yes", True, "decline"),
    ("no", False, "decline"),
    ("no", True, "accept"),
])
def test_default_choice(monkeypatch, tmp_path, initial, toggle, case):
    arm, play = Mock(), Mock()
    monkeypatch.setattr(purchase, "check_choice", arm)
    monkeypatch.setattr(purchase, "melonds", play)
    args = ["check", str(tmp_path), "--default-choice", initial, "--melonds", "emu"]
    if toggle:
        args.append("--toggle")
    monkeypatch.setattr("sys.argv", args)
    purchase.main()
    rom = tmp_path / "yugioh2011_eur.nds"
    arm.assert_called_once_with(tmp_path, initial == "no", rom)
    play.assert_called_once_with(Path("emu"), tmp_path, rom, case, toggle=toggle, cursor_y=None)


@pytest.mark.parametrize("initial, offset, decline", [("yes", 0, True), ("no", 3, False)])
def test_cursor_checks_both_choices(monkeypatch, tmp_path, initial, offset, decline):
    cursor, choice, play = Mock(), Mock(), Mock()
    monkeypatch.setattr(purchase, "check_cursor", cursor)
    monkeypatch.setattr(purchase, "check_choice", choice)
    monkeypatch.setattr(purchase, "melonds", play)
    monkeypatch.setattr("sys.argv", ["check", str(tmp_path), "--default-choice", initial,
                                    "--cursor-y", str(offset), "--toggle", "--melonds", "emu"])
    purchase.main()
    cursor.assert_called_once_with(tmp_path, offset)
    rom = tmp_path / "yugioh2011_eur.nds"
    choice.assert_called_once_with(tmp_path, initial == "no", rom)
    play.assert_called_once_with(Path("emu"), tmp_path, rom, "decline" if decline else "accept",
                                 toggle=True, cursor_y=offset)


@pytest.mark.parametrize("no", [False, True])
def test_cursor_edges(no):
    pixels = {(x + 128 * no, y) for x in (49, 64, 78) for y in (286, 309)}
    screen = Mock()
    screen.getpixel.side_effect = lambda point: (0, 251, 251) if point in pixels else (0, 0, 0)
    assert purchase.cursor_visible(screen, no, 3)
    assert not purchase.cursor_visible(screen, no, 0)
    assert not purchase.cursor_visible(screen, not no, 3)
    pixels.add((49 + 128 * (not no), 283))
    assert not purchase.cursor_visible(screen, no, 3)
    pixels.remove((49 + 128 * (not no), 283))
    pixels.remove((64 + 128 * no, 309))
    assert not purchase.cursor_visible(screen, no, 3)


@pytest.mark.parametrize("args", [
    ["--cursor-y", "3"],
    ["--toggle", "--melonds", "emu"],
    ["--default-choice", "no", "--toggle"],
    ["--default-choice", "yes", "--reserve", "1"],
    ["other.nds", "--default-choice", "no"],
])
def test_invalid_choice_options(monkeypatch, args):
    monkeypatch.setattr("sys.argv", ["check", "link", *args])
    with pytest.raises(SystemExit) as exc:
        purchase.main()
    assert exc.value.code == 2
