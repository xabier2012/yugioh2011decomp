"""Guard the race placement editor checks without a game image."""

import json
import struct
import sys

import check_melonds_race as driver
import check_race
import check_race_edge as edge
import lz
import pac
import pytest
import race_gimmick
import race_road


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


def patch_files(point):
    road = bytearray(37 * 72)
    for row in (35, 36):
        struct.pack_into("<i8xi8xi", road, row * 72 + 0x2C, 19210240, 18554880, 18882560)
    # Keep slot 5 at the course 1 offset, with one more point after the patch.
    slots = {"1": [[1, 2, 3]] * 12, "2": [[4, 5, 6]] * 13, "5": [list(point), [7, 8, 9]]}
    archive = pac.pack_pac([
        (edge.ROAD, lz.compress(bytes(road), lz.LZ11)),
        (edge.OBJECTS, lz.compress(race_gimmick.encode(slots), lz.LZ11)),
    ])
    return {race_road.ARCHIVE: archive, "other": b"unchanged"}


@pytest.mark.parametrize("target, z", [(edge.MIRRORED, 19038129), (edge.CLEAR, 19128320)])
def test_patch_only_moves_one_point(tmp_path, target, z):
    base = patch_files(edge.ORIGINAL)
    export = tmp_path / "mirror"
    expected = patch_files((-2944496, 1310721, z))
    edge.check_patch(base, expected, target, export)
    path = export / (edge.OBJECTS + ".json")
    assert json.loads(path.read_bytes())["slots"]["5"] == [[-2944496, 1310721, z], [7, 8, 9]]
    with pytest.raises(FileExistsError):
        edge.check_patch(base, expected, target, export)


@pytest.mark.parametrize("target, wrong", [(edge.MIRRORED, edge.CLEAR), (edge.CLEAR, edge.MIRRORED)])
def test_patch_rejects_other_edits(target, wrong):
    base = patch_files(edge.ORIGINAL)
    other = {**patch_files(target), "other": b"changed"}
    for actual in (base, patch_files(edge.MOVED), patch_files(wrong), other):
        with pytest.raises(SystemExit, match="only the selected patch"):
            edge.check_patch(base, actual, target)


def test_compare_rider_at_clock_transitions():
    def samples(start, end):
        return [(0x854AFAED, start), (0x7E6047CF, start + 1), (0xEFBAC4E4, end), (0x6C96FF7D, end + 1)]

    original = samples(5, 20)
    driver.check_travel(original, samples(5, 25))
    with pytest.raises(SystemExit, match="already differ"):
        driver.check_travel(original, samples(7, 25))
    with pytest.raises(SystemExit, match="no clear lead"):
        driver.check_travel(original, samples(5, 21))
    with pytest.raises(SystemExit, match="missing clock"):
        driver.check_travel(original, samples(5, 25)[:-1])
    with pytest.raises(SystemExit, match="unreliable rider"):
        driver.check_travel(original, samples(5, 25)[:-1] + [(0x6C96FF7D, 28)])
