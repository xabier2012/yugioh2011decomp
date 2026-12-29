"""Check the memory hint options before loading a linked image."""

import check_shop_return
import pytest


@pytest.mark.parametrize("flags", [
    ["--clear-pairs", "3", "--hint-count", "1"],
    ["--hint-ticks", "180", "--hint-count", "1"],
    ["--clear-pairs", "3", "--hint-ticks", "0"],
    ["--clear-pairs", "3", "--hint-ticks", "-1"],
    ["--clear-pairs", "3", "--hint-ticks", "180", "--hint-count", "2"],
    ["--clear-pairs", "3", "--hint-ticks", "180", "--route", "shop"],
])
def test_invalid_hint_options(monkeypatch, flags):
    monkeypatch.setattr("sys.argv", ["check", "link", *flags])
    with pytest.raises(SystemExit) as exc:
        check_shop_return.main()
    assert exc.value.code == 2
