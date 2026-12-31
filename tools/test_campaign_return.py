"""Controls for the staged West draw scene."""

import pytest
from check_campaign_duels import NICO, WEST, check_screen
from check_campaign_return import draw_scene
from check_melonds_shop import CAPTION


def test_draw_rejects_the_wrong_route():
    with pytest.raises(SystemExit, match="West reply"):
        draw_scene(True)({CAPTION: 0x392E1DCB}.get, None)
    with pytest.raises(SystemExit, match="West reply"):
        draw_scene(False)({CAPTION: 0x968F8BCF}.get, None)


def test_reward_needs_both_offer_and_picture():
    inspect = draw_scene(True)
    panels = {CAPTION: 0x37D2D1A4, (6, 114, 42, 130): 0x5DA9D701}
    presses = []
    assert inspect(panels.get, presses.append) is None
    for caption in (0x968F8BCF, 0x968F8BCF, 0x82F65EC8):
        panels[CAPTION] = caption
        assert inspect(panels.get, presses.append) is None
    assert len(presses) == 2
    panels[CAPTION] = 0x37D2D1A4
    with pytest.raises(SystemExit, match="Spore picture"):
        inspect(panels.get, presses.append)
    panels[97, 58, 158, 121] = 0x58D27977
    assert inspect(panels.get, presses.append)


def test_original_draw_reaches_nico():
    inspect = draw_scene(False)
    panels = {CAPTION: 0x392E1DCB, (6, 114, 42, 130): 0x5DA9D701}
    presses = []
    assert inspect(panels.get, presses.append) is None
    panels[CAPTION] = 0x49F33471
    with pytest.raises(SystemExit, match="Nico speaker"):
        inspect(panels.get, presses.append)
    panels[6, 114, 42, 130] = 0x17410E56
    assert inspect(panels.get, presses.append)
    assert len(presses) == 1


def test_campaign_opponent_panel_still_distinguishes_the_two_rivals():
    panels = {(82, 231, 216, 281): 0x23576143, (82, 39, 216, 89): 0x1F7B7F48}
    assert check_screen(panels.get, WEST)
    with pytest.raises(SystemExit, match="opponent"):
        check_screen(panels.get, NICO)
