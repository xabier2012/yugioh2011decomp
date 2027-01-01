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
    play.assert_called_once_with(Path("emu"), tmp_path, rom, case, toggle=toggle, cursor_y=None, magenta=False)


@pytest.mark.parametrize("initial, offset, decline", [("yes", 0, True), ("no", 3, False)])
def test_cursor_checks_both_choices(monkeypatch, tmp_path, initial, offset, decline):
    cursor, choice, play = Mock(), Mock(), Mock()
    monkeypatch.setattr(purchase, "check_cursor", cursor)
    monkeypatch.setattr(purchase, "check_choice", choice)
    monkeypatch.setattr(purchase, "melonds", play)
    monkeypatch.setattr("sys.argv", ["check", str(tmp_path), "--default-choice", initial,
                                    "--cursor-y", str(offset), "--magenta", "--toggle", "--melonds", "emu"])
    purchase.main()
    cursor.assert_called_once_with(tmp_path, offset, True)
    rom = tmp_path / "yugioh2011_eur.nds"
    choice.assert_called_once_with(tmp_path, initial == "no", rom)
    play.assert_called_once_with(Path("emu"), tmp_path, rom, "decline" if decline else "accept",
                                 toggle=True, cursor_y=offset, magenta=True)


@pytest.mark.parametrize("no", [False, True])
def test_cursor_edges(no):
    pixels = {(x + 128 * no, y) for x in (49, 64, 78) for y in (286, 309)}
    screen = Mock()
    stripe = {(x + 128 * no, y) for x in (49, 64, 78) for y in (287, 308)}

    def sample(point):
        if point in pixels:
            return (0, 251, 251)
        return (73, 162, 162) if point in stripe else (0, 0, 0)

    screen.getpixel.side_effect = sample
    assert purchase.cursor_visible(screen, no, 3)
    assert not purchase.cursor_visible(screen, no, 0)
    assert not purchase.cursor_visible(screen, not no, 3)
    pixels.add((49 + 128 * (not no), 283))
    assert not purchase.cursor_visible(screen, no, 3)
    pixels.remove((49 + 128 * (not no), 283))
    pixels.remove((64 + 128 * no, 309))
    assert not purchase.cursor_visible(screen, no, 3)


@pytest.mark.parametrize("no", [False, True])
def test_magenta_cursor(no):
    pixels = {(x + 128 * no, y): (0, 251, 251) for x in (49, 64, 78) for y in (283, 306)}
    screen = Mock()
    stripe = {(x + 128 * no, y) for x in (49, 64, 78) for y in (284, 305)}
    screen.getpixel.side_effect = lambda point: pixels.get(point, (0, 0, 0))
    for color in ((251, 251, 251), (73, 162, 162)):
        pixels.update(dict.fromkeys(stripe, color))
        assert not purchase.cursor_visible(screen, no, 0, True)
    pixels.update(dict.fromkeys(stripe, (251, 73, 162)))
    assert purchase.cursor_visible(screen, no, 0, True)
    assert not purchase.cursor_visible(screen, no, 0)
    other = (49 + 128 * (not no), 283)
    pixels[other] = (0, 251, 251)
    assert not purchase.cursor_visible(screen, no, 0, True)
    del pixels[other]
    pixels[64 + 128 * no, 305] = (73, 162, 162)
    assert not purchase.cursor_visible(screen, no, 0, True)


@pytest.mark.parametrize("args", [
    ["--default-choice", "yes", "--magenta"],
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
