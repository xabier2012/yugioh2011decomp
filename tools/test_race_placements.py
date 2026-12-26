"""Guard the race placement editor checks without a game image."""

import sys

import check_race
import lz
import pytest
import race_gimmick


def test_all_candidates_and_last_polygon_point(monkeypatch):
    end = [2, -3, 5]
    candidates = [[8, 9, 10], [11, 12, 13], [14, 15, 16]]
    slots = {"0": [[[1, 2, 3], [4, 5, 6], end]], "12": candidates}
    tables = {"/race/racegimmickdata1.lzbin": lz.compress(race_gimmick.encode(slots), lz.LZ11)}
    seen = []

    def lookup(cpu, addresses, loaded, point):
        seen.append(point)
        return 2, len(seen)

    monkeypatch.setattr(check_race, "road_at", lookup)
    hits = check_race.placements(None, {}, [], 1, tables)
    assert seen == [end, *candidates]
    assert hits == {(0, 0): (2, 1), (12, 0): (2, 2), (12, 1): (2, 3), (12, 2): (2, 4)}

    monkeypatch.setattr(check_race, "road_at", lambda *args: None if args[-1] == candidates[2] else (0, 0))
    with pytest.raises(SystemExit, match="slot 12 point 2 .*no road found"):
        check_race.placements(None, {}, [], 1, tables)


@pytest.mark.parametrize("values", [
    ["0", "0", "0", "0"], ["7", "0", "0", "0"], ["2", "-2147483649", "0", "0"],
    ["1", "0", "2147483648", "0"], ["6", "0", "0", "2147483648"],
])
def test_location_bounds_before_loading(monkeypatch, values):
    monkeypatch.setattr(sys, "argv", ["check_race", "build/eur", "--locate", *values])
    with pytest.raises(SystemExit) as error:
        check_race.main()
    assert error.value.code == 2
