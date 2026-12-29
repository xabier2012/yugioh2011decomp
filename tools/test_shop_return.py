"""Check the memory reward and hint options before loading a linked image."""

import check_shop_return
import pytest


@pytest.mark.parametrize("flags", [
    ["--double-factor", "2"],
    ["--prizes", "--double-factor", "0"],
    ["--prizes", "--double-factor", "10"],
    ["--prizes", "--double-factor", "2", "--route", "shop"],
    ["--clear-pairs", "3", "--hint-count", "1"],
    ["--hint-ticks", "180", "--hint-count", "1"],
    ["--clear-pairs", "3", "--hint-ticks", "0"],
    ["--clear-pairs", "3", "--hint-ticks", "-1"],
    ["--clear-pairs", "3", "--hint-ticks", "180", "--hint-count", "2"],
    ["--clear-pairs", "3", "--hint-ticks", "180", "--route", "shop"],
])
def test_invalid_memory_options(monkeypatch, flags):
    monkeypatch.setattr("sys.argv", ["check", "link", *flags])
    with pytest.raises(SystemExit) as exc:
        check_shop_return.main()
    assert exc.value.code == 2
