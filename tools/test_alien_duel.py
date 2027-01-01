"""Check that the Narumi movement test waits for the correct field in both modes."""

import pytest
from check_alien_duel import (
    ALIEN_TITLE,
    ATK_800,
    ATK_1400,
    EMPTY,
    STEPS,
    TITLE,
    inspect_duel,
)


@pytest.mark.parametrize("distance", (1, 2))
def test_alien_destination(monkeypatch, distance):
    monkeypatch.setattr("check_alien_duel.time.sleep", lambda _: None)
    inspect = inspect_duel(distance)
    taps = []

    def frame(title, stats, extra=None):
        regions = {(x, 324, x + 18, 331): v for x, v in zip((89, 122, 155, 188), stats, strict=True)}
        regions[TITLE] = title
        regions.update(extra or {})
        return inspect(lambda box: regions.get(box), lambda x, y: taps.append((x, y)))

    before = (EMPTY, ATK_800, ATK_1400, EMPTY)
    for _, box, crc, point in STEPS[:-1]:
        assert not frame(ALIEN_TITLE, before, {box: crc})
        assert taps[-1] == point
    select = STEPS[-1][2]
    # Do not choose a zone with a missing blocker or during the prompt.
    count = len(taps)
    assert not frame(select, (EMPTY, ATK_800, EMPTY, EMPTY))
    assert not frame(ALIEN_TITLE, before)
    assert len(taps) == count
    assert not frame(select, before)
    assert taps[-1] == (193, 122)
    assert not frame(select, before)
    assert taps[-1] == ((95, 122) if distance == 1 else (193, 122))
    adjacent = (ATK_800, EMPTY, ATK_1400, EMPTY)
    jump = (EMPTY, EMPTY, ATK_1400, ATK_800)
    assert not frame(ALIEN_TITLE, before)
    assert frame(ALIEN_TITLE, jump if distance == 1 else adjacent) is None
    assert frame(select, adjacent if distance == 1 else jump) is None
    assert frame(ALIEN_TITLE, adjacent if distance == 1 else jump)
