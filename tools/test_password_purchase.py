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
    play.assert_called_once_with(Path("emu"), tmp_path, rom, case, toggle=toggle)


@pytest.mark.parametrize("args", [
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
