"""Exercise the English trade selection without starting melonDS or offering a card."""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import check_melonds_exchange as trade
import pytest


@pytest.mark.parametrize("def_first", [False, True])
def test_stat_order_only_changes_the_two_monsters(def_first):
    rows = trade.trade_panels(def_first)
    spell, genex, barkion = rows.values()
    assert spell == trade.trade_panels(not def_first)["Hydro Pressure Cannon"]
    for row, defense in ((genex, 0x3B85AC56), (barkion, 0xFFBEABFA)):
        values = (0xE89A636F, defense)
        assert tuple(crc for _, crc in row[2:4]) == (values[::-1] if def_first else values)
    assert genex[4:] == barkion[4:]


def test_stat_selection_waits_for_both_screens_and_stops_before_offering(monkeypatch):
    panels = trade.trade_panels(True)
    monkeypatch.setattr(trade, "time", SimpleNamespace(monotonic=lambda: 0, sleep=lambda _: None))
    monkeypatch.setattr(trade, "zlib", SimpleNamespace(crc32=lambda value: value))
    press = Mock()
    monkeypatch.setattr(trade, "press", press)
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value
    screen.getpixel.return_value = (0, 113, 154)

    def window(root, seconds, inspect):
        def show(fields):
            screen.crop.side_effect = lambda rect: Mock(tobytes=lambda: fields.get(rect))
            press.reset_mock()
            return inspect(None, 1, image)

        for _, box, crc, button in trade.TRADE_STEPS[:10]:
            assert show({box: crc, (55, 197, 196, 211): 0x515D3645}) is None
            assert press.call_args.args[2] == button

        _, box, crc, _ = trade.TRADE_STEPS[10]
        for i, regions in enumerate(panels.values()):
            fields = {box: crc, **dict(regions)}
            for rect, value in fields.items():
                assert show({**fields, rect: value ^ 1}) is None
                press.assert_not_called()
            done = show(fields)
            if i == 2:
                press.assert_not_called()
                return done
            assert done is None
            assert press.call_args.args[2] == "Down"
        pytest.fail("did not reach Naturia Barkion")

    monkeypatch.setattr(trade, "run_window", window)
    trade.play(None, True, False, panels=panels)


@pytest.mark.parametrize(("offering", "resume"), [(True, False), (False, False), (False, True)])
def test_field_save_still_rejects_an_unchanged_cartridge(tmp_path, monkeypatch, offering, resume):
    path = tmp_path / "test.sav"
    path.write_bytes(b"backup")
    cart = SimpleNamespace(backup=b"backup")

    @contextmanager
    def session(emulator, link, backup, *, trade, resume):
        assert trade == offering
        yield cart, tmp_path, path

    play = Mock()
    monkeypatch.setattr(trade, "field_session", session)
    monkeypatch.setattr(trade, "play", play)
    with pytest.raises(SystemExit, match="cartridge changed"), trade.field_save(
        None, None, cart.backup, trade=offering, resume=resume,
    ):
        pytest.fail("accepted unmodified save")
    play.assert_called_once_with(tmp_path, offering, resume)
