"""Guard the race placement editor checks without a game image."""

import json
import struct
import sys
from pathlib import Path
from unittest.mock import Mock, call

import check_melonds_race as driver
import check_race
import check_race_edge as edge
import check_race_steering as steering
import check_story_race as story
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


@pytest.mark.parametrize("mode", ["stock", "auto"])
def test_hands_free_launch(monkeypatch, tmp_path, mode):
    check = Mock()
    monkeypatch.setattr(driver, "check", check)
    monkeypatch.setattr(sys, "argv", ["check", "melonDS.exe", str(tmp_path), "--hands-free", mode])
    driver.main()
    check.assert_called_once_with(Path("melonDS.exe"), tmp_path, tmp_path / "yugioh2011_eur.nds", 1,
                                  samples=[], launch=True, hands_free=mode)


@pytest.mark.parametrize("layout", ["--mirror", "--clear-center"])
def test_type4_option(monkeypatch, tmp_path, layout):
    (tmp_path / "yugioh2011_eur.nds").write_bytes(b"base")
    monkeypatch.setattr(pac, "nitrofs_files", lambda data: {race_road.ARCHIVE: data})
    monkeypatch.setattr(edge, "check_patch", lambda *args: b"edit")
    archive = Mock(return_value=42)
    monkeypatch.setattr(edge, "check_archive", archive)
    monkeypatch.setattr(sys, "argv", ["edge", str(tmp_path), "--no-type4-slowdown"])
    with pytest.raises(SystemExit) as exc:
        edge.main()
    assert exc.value.code == 2
    monkeypatch.setattr(sys, "argv", [*sys.argv, layout])
    edge.main()
    assert archive.call_count == 2
    for run in archive.call_args_list:
        options = run.kwargs["first_course"].keywords
        assert options["slowdown"] is False
        assert options["patch_factor"] == 3686


@pytest.mark.parametrize("option", ["--acceleration-link", "--slow-road-link", "--speed-link", "--start-boost-link"])
def test_acceleration_links(monkeypatch, tmp_path, option):
    edited = tmp_path / "edited"
    edited.mkdir()
    name = "yugioh2011_eur.nds"
    for link in (tmp_path, edited):
        (link / name).write_bytes(b"same files")
    monkeypatch.setattr(pac, "nitrofs_files", lambda data: {race_road.ARCHIVE: data})
    check = Mock()
    if option == "--start-boost-link":
        # Identical travel is valid when the visual effect ends earlier.
        check.side_effect = lambda *args, **kw: kw["samples"].extend([(0x854AFAED, 13), (0x7E6047CF, 13)])
    monkeypatch.setattr(driver, "check", check)
    monkeypatch.setattr(driver, "check_launch", Mock())
    monkeypatch.setattr(driver, "check_travel", Mock())
    monkeypatch.setattr(sys, "argv", ["check", "melonDS.exe", str(tmp_path), option, str(edited)])
    driver.main()
    assert check.call_count == 2
    for run, link in zip(check.call_args_list, (tmp_path, edited), strict=True):
        assert run.args == (Path("melonDS.exe"), link, link / name, 1)
        assert run.kwargs["launch"] == (option != "--speed-link")
    first, second = (run.kwargs["samples"] for run in check.call_args_list)
    assert first is not second
    if option == "--start-boost-link":
        assert [run.kwargs["start_lines"] for run in check.call_args_list] == [False, True]
        driver.check_launch.assert_not_called()
        driver.check_travel.assert_not_called()
    elif option == "--speed-link":
        assert all(run.kwargs["compare_patch"] for run in check.call_args_list)
        driver.check_travel.assert_called_once_with(first, second)
        driver.check_launch.assert_not_called()
    elif option == "--slow-road-link":
        assert all(run.kwargs["slow_road"] for run in check.call_args_list)
        driver.check_travel.assert_called_once_with(first, second, slow_road=True)
        driver.check_launch.assert_not_called()
    else:
        driver.check_launch.assert_called_once_with(first, second)
        driver.check_travel.assert_not_called()
    (edited / name).write_bytes(b"different files")
    with pytest.raises(SystemExit, match="unchanged NitroFS"):
        driver.main()
    assert check.call_count == 2


@pytest.mark.parametrize("surface,boost,slow", [
    ("stock", [-1], [-1]), ("opening", [0, -1], [-1]), ("slow", [-1], [0, -1]),
])
def test_opening_road_lists(monkeypatch, surface, boost, slow):
    monkeypatch.setattr(check_race, "ROAD_ROUTES", {})
    data = bytearray(8 * 0x168)
    for course in range(8):
        first = boost if course == 1 else [-1]
        second = {1: slow, 3: [12, 16, -1], 4: [8, -1]}.get(course, [-1])
        for offset, values in ((0, first), (0x28, second)):
            struct.pack_into(f"<{len(values)}i", data, 0x168 * course + offset, *values)

    def word(address):
        return struct.unpack_from("<I", data, address)[0]

    check_race.check_road_effects(word, 0, 0x1000, surface)
    data[0x168 + 0x28 + 4 * (len(slow) - 1)] = 0
    with pytest.raises(SystemExit, match="course 1 effects"):
        check_race.check_road_effects(word, 0, 0x1000, surface)


@pytest.mark.parametrize("streak", [
    [0x3BF4FCC1, 0x2F8CE348], [0xE11D369C, 0x1A378BBE], [0xB3779DBD, 0x485D209F],
])
def test_start_boost_clock(monkeypatch, streak):
    # Preserve the unmodified timer and reject a frame with no recognized transition.
    clean = [0x854AFAED, 0x7E6047CF]
    monkeypatch.setattr(driver, "elapsed", lambda sample, *, whole: sample if whole else None)
    assert [driver.launch_clock(s) for s in clean + streak] == clean * 2
    for visible, frames in ((False, clean), (True, streak)):
        assert [driver.launch_clock(s, start_lines=visible) for s in frames] == clean
        for frame in frames:
            with pytest.raises(SystemExit, match="start boost lines"):
                driver.launch_clock(frame, start_lines=not visible)
    driver.check_launch(list(zip(clean, (5, 5))), [(driver.launch_clock(s), 14) for s in streak])
    with pytest.raises(SystemExit, match="missing clock transition"):
        driver.check_launch(list(zip(clean, (5, 5))), [(driver.launch_clock(s), 14) for s in (streak[0], 0)])


def test_compare_rider_at_clock_transitions():
    def samples(start, end):
        return [(0x854AFAED, start), (0x7E6047CF, start + 1), (0xEFBAC4E4, end), (0x6C96FF7D, end + 1)]

    original = samples(5, 20)
    driver.check_launch(original, samples(7, 25))
    for other in (samples(3, 25), original, samples(6, 25)):
        with pytest.raises(SystemExit, match="no clear lead"):
            driver.check_launch(original, other)
    driver.check_travel(original, samples(5, 25))
    driver.check_travel(samples(5, 25), original, jet=True)
    driver.check_travel(original, samples(3, 13), slow_road=True)
    for other in (samples(5, 13), samples(4, 13), samples(7, 13), samples(0, 13)):
        with pytest.raises(SystemExit, match="no clear slowdown"):
            driver.check_travel(original, other, slow_road=True)
    with pytest.raises(SystemExit, match="no clear lead"):
        driver.check_travel(original, samples(3, 19), slow_road=True)
    with pytest.raises(SystemExit, match="no clear lead"):
        driver.check_travel(original, samples(5, 25), jet=True)
    with pytest.raises(SystemExit, match="already differ"):
        driver.check_travel(original, samples(7, 25))
    with pytest.raises(SystemExit, match="no clear lead"):
        driver.check_travel(original, samples(5, 21))
    with pytest.raises(SystemExit, match="missing clock"):
        driver.check_travel(original, samples(5, 25)[:-1])
    with pytest.raises(SystemExit, match="unreliable rider"):
        driver.check_travel(original, samples(5, 25)[:-1] + [(0x6C96FF7D, 28)])


def test_boost_requires_same_clock_and_clear_lead():
    def samples(x, digit=0x1234):
        return [(0x854AFAED, 3), (0x7E6047CF, 4), (0x7E6047CF, x), (digit, x + 1), (digit, x + 1)]

    stock = samples(6)
    driver.check_boost_travel(stock, samples(8))
    with pytest.raises(SystemExit, match="no clear boost lead"):
        driver.check_boost_travel(stock, samples(7))
    with pytest.raises(SystemExit, match="clock after two seconds"):
        driver.check_boost_travel(stock, samples(8, 0x5678))
    with pytest.raises(SystemExit, match="missing third second"):
        driver.check_boost_travel(stock, samples(8)[:-2])


def test_life_gauge():
    pixels = {(x, y): (0, 170 if x < 21 else 50, 0) for y in range(18, 23) for x in range(7, 43)}
    assert driver.gauge_width(pixels) == 14
    pixels[20, 20] = (120, 170, 120)
    with pytest.raises(SystemExit, match="inconsistent life gauge"):
        driver.gauge_width(pixels)
    widths = {0: 14, 8: 13, 9: 13, 10: 13}
    driver.check_impact_gauge(widths, 5)
    for pair, width in (((10, 8), 12), ((22, 20), 9)):
        samples = {0: 14, 5: width, 6: width, 7: width}
        driver.check_impact_gauge(samples, pair)
        with pytest.raises(SystemExit, match="life gauge at 6"):
            driver.check_impact_gauge({**samples, 6: width + 1}, pair)
    for damage, width in ((15, 10), (30, 7)):
        samples = {0: 14, 2: 14, 4: width, 5: width, 6: width}
        driver.check_impact_gauge(samples, damage)
        with pytest.raises(SystemExit, match="life gauge at 4"):
            driver.check_impact_gauge({**samples, 4: 14}, damage)
        with pytest.raises(SystemExit, match="life before type 8"):
            driver.check_impact_gauge({**samples, 2: width}, damage)
    edited = {0: 20, 8: 19, 9: 19, 10: 19}
    driver.check_impact_gauge(edited, 5, start_life=100)
    with pytest.raises(SystemExit, match="initial life gauge"):
        driver.check_impact_gauge(widths, 5, start_life=100)
    with pytest.raises(SystemExit, match="life gauge at 10"):
        driver.check_impact_gauge({**edited, 10: 20}, 5, start_life=100)
    driver.check_impact_gauge(widths, 5, 150)
    driver.check_impact_gauge({0: 14, 8: 12, 9: 12, 10: 12}, 5, 15)
    with pytest.raises(SystemExit, match="life gauge at 8"):
        driver.check_impact_gauge(widths, 5, 15)
    driver.check_impact_gauge({0: 14, 8: 12, 9: 12, 10: 12}, 9)
    with pytest.raises(SystemExit, match="life gauge at 8"):
        driver.check_impact_gauge(widths, 9)
    with pytest.raises(SystemExit, match="initial life gauge"):
        driver.check_impact_gauge({**widths, 0: 13}, 5)
    del widths[9]
    with pytest.raises(SystemExit, match="life gauge at 9"):
        driver.check_impact_gauge(widths, 5)


@pytest.mark.parametrize(("own", "width"), [(False, 14), (True, 20)])
def test_equipment_gauge(own, width):
    samples = dict.fromkeys((0, 4, 8), width)
    driver.check_equipment_gauge(samples, own)
    with pytest.raises(SystemExit, match="equipment gauge at 0"):
        driver.check_equipment_gauge(samples, not own)
    for distance in samples:
        with pytest.raises(SystemExit, match=f"equipment gauge at {distance}"):
            driver.check_equipment_gauge({**samples, distance: width - 1}, own)
    del samples[4]
    with pytest.raises(SystemExit, match="equipment gauge at 4"):
        driver.check_equipment_gauge(samples, own)


@pytest.mark.parametrize("selected,variants", [
    ((7,), (0, 0, 1, 2, 3, 4, 5, 6)),
    ((1, 7), (0, 6, 1, 2, 3, 4, 5, 6)),
    ((), (0, 0, 1, 2, 3, 4, 5, 0)),
    ((2, 3, 4, 5, 6), (0, 0, 6, 6, 6, 6, 6, 0)),
])
def test_controller_table(selected, variants):
    def records(values):
        return b"".join(struct.pack("<40sI32s", b"part", value, b"speed steps") for value in values)

    query = bytearray(records((0, 0, 1, 2, 3, 4, 5, 6)))
    original = bytes(query)
    assert steering.controller_table(query, selected) == records(variants)
    assert query == original
    query[0x74] = 6
    with pytest.raises(SystemExit, match="controller 1 query variant"):
        steering.controller_table(query, selected)


@pytest.mark.parametrize("option,value", [
    ("bonus_controllers", [1, 7]), ("bonus_controllers", []),
    ("pitch_scale", 5000), ("pitch_scale", 2696), ("course5_pitch", True),
    ("driver_cues", "stock"), ("driver_cues", "swap"), ("driver_cues", "swap-impact"),
    ("driver_cues", "fade-crash"), ("driver_cues", "fade-alt"), ("driver_cues", "fade-both"),
    ("chip", "stock"), ("chip", "loaner"), ("chip", "strong"),
    ("chip", "rapid"), ("chip", "early"), ("chip", "short"), ("start_cost", 100),
    ("course_steering", "stock"), ("course_steering", "slow"),
    ("controls", "stock"), ("controls", "brake"), ("controls", "drag"),
])
def test_rider_link(monkeypatch, tmp_path, option, value):
    (tmp_path / "yugioh2011_eur.nds").write_bytes(b"base")
    monkeypatch.setattr(pac, "nitrofs_files", lambda data: {race_road.ARCHIVE: data})
    replay = Mock()
    monkeypatch.setattr(steering, "check_steering", replay)
    monkeypatch.setattr(steering, "check_archive", lambda root, data, **kw: kw["first_course"]("cpu", "map", "road"))
    flags = ["--" + option.replace("_", "-")]
    if option == "start_cost":
        flags[:0] = ["--chip", "early"]
    if isinstance(value, list):
        flags.extend(map(str, value))
    elif value is not True:
        flags.append(str(value))
    monkeypatch.setattr(sys, "argv", ["check", str(tmp_path), *flags])
    steering.main()
    expected = {"pitch_scale": None, "driver_cues": None, "controls": None, "chip": None,
                "course5_pitch": False, "course_steering": None, "bonus_controllers": (7,), "start_cost": 1}
    if option == "start_cost":
        expected["chip"] = "early"
    expected[option] = value
    replay.assert_called_once_with("cpu", "map", "road", slow=False, raised=False, quick=False,
                                   boost=None, jet=None, surface=None, **expected)
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--quick-start"])
    with pytest.raises(SystemExit) as exc:
        steering.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("chip,cost", [("stock", 2), ("early", 0), ("short", -1), ("early", 0x80000000)])
def test_invalid_start_cost(monkeypatch, chip, cost):
    monkeypatch.setattr(sys, "argv", ["check", "link", "--chip", chip, "--start-cost", str(cost)])
    with pytest.raises(SystemExit) as exc:
        steering.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("side, width", [(0, 14), (4, 20)])
@pytest.mark.parametrize("short", [False, True])
def test_loaner_side(monkeypatch, tmp_path, side, width, short):
    flags = ["--short-finish"] if short else []
    samples = dict.fromkeys((0, 4, 8), width)
    driver.check_equipment_gauge(samples, False, side)
    with pytest.raises(SystemExit, match="equipment gauge at 0"):
        driver.check_equipment_gauge(samples, False, 4 - side)

    drive = Mock()
    monkeypatch.setattr(driver, "check", drive)
    monkeypatch.setattr(sys, "argv", ["check", "emu", str(tmp_path), "--loaner-side", str(side), *flags])
    driver.main()
    rom = tmp_path / "yugioh2011_eur.nds"
    if short:
        drive.assert_called_once_with(Path("emu"), tmp_path, rom, 1, own=False, loaner_side=side,
                                      seconds=180, finish=True, saved_value=0)
    else:
        drive.assert_called_once_with(Path("emu"), tmp_path, rom, 1, own=False, loaner_side=side)

    rom.write_bytes(b"base")
    monkeypatch.setattr(pac, "nitrofs_files", lambda data: {"script": data})
    profile = Mock(return_value={"script": b"profile"})
    compare = Mock()
    monkeypatch.setattr(story, "own_equipment", profile)
    monkeypatch.setattr(story, "check_equipment", compare)
    monkeypatch.setattr(sys, "argv", ["check", str(tmp_path), "--loaner-side", str(side), *flags])
    story.main()
    profile.assert_called_once_with({"script": b"base"})
    compare.assert_called_once_with(tmp_path, {"script": b"base"}, profile.return_value, loaner_side=side, short=short)


@pytest.mark.parametrize("loaner, own, expected", [
    (0, False, 0), (4, False, 0), (None, False, 6), (None, True, 6), (None, None, None),
])
def test_race_save_checks_the_original_profile(monkeypatch, tmp_path, loaner, own, expected):
    emulator = tmp_path / "emu"
    rom = tmp_path / "rom"
    emulator.write_bytes(b"")
    rom.write_bytes(b"")
    start = Mock(return_value=b"profile")
    verify = Mock()
    play = Mock(side_effect=[(33, 0, 1300), None])
    monkeypatch.setattr(driver, "start", start)
    monkeypatch.setattr(driver, "verify_save", verify)
    monkeypatch.setattr(driver, "play", play)
    win = loaner is not None
    driver.check(emulator, tmp_path, rom, 1, own=own, loaner_side=loaner,
                 seconds=180 if win else 7, finish=True if win else None, saved_value=0)
    assert start.call_args.kwargs["unarmored"] == (expected == 0)
    assert start.call_args.kwargs["armor"] == (expected == 6)
    verify.assert_called_once_with(tmp_path, b"profile", 0, profile_side=expected)
    assert play.call_args_list[0].kwargs["save"]
    assert play.call_args_list[1].kwargs["resume"]


def test_short_finish_requires_a_loaner_in_melonds(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["check", "emu", "link", "--short-finish"])
    with pytest.raises(SystemExit) as exc:
        driver.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("own", [False, True])
def test_save_after_timeout(monkeypatch, tmp_path, own):
    base = tmp_path / "yugioh2011_eur.nds"
    base.write_bytes(b"base")
    rom = tmp_path / "edited.nds"
    rom.write_bytes(b"edited")
    option = "--equipment-save-rom" if own else "--loaner-save-rom"
    monkeypatch.setattr(sys, "argv", ["check", "emu", str(tmp_path), option, str(rom)])
    monkeypatch.setattr(pac, "nitrofs_files", lambda data: {"script": data})
    timer = Mock(return_value={"script": b"timed"})
    equipment = Mock()
    drive = Mock()
    monkeypatch.setattr(driver, "change_race", timer)
    monkeypatch.setattr(driver, "own_equipment", equipment)
    monkeypatch.setattr(driver, "check", drive)
    driver.main()
    timer.assert_called_once_with({"script": b"base"}, None if own else b"edited", timer=True)
    assert equipment.call_args_list == ([call(timer.return_value, b"edited")] if own else [])
    drive.assert_called_once_with(Path("emu"), tmp_path, rom, 1, seconds=7, saved_value=0, own=own)


@pytest.mark.parametrize("option, seconds", [("--equipment-rom", 180), ("--equipment-save-rom", 7)])
def test_equipment_timer_applies_to_both_loadouts(monkeypatch, tmp_path, option, seconds):
    (tmp_path / "yugioh2011_eur.nds").write_bytes(b"base")
    rom = tmp_path / "edited.nds"
    rom.write_bytes(b"edited")
    monkeypatch.setattr(sys, "argv", ["check", str(tmp_path), option, str(rom)])
    monkeypatch.setattr(pac, "nitrofs_files", lambda data: {"script": data})
    timer = Mock(return_value={"script": b"timed"})
    equipment = Mock(return_value={"script": b"own"})
    compare = Mock()
    monkeypatch.setattr(story, "change_race", timer)
    monkeypatch.setattr(story, "own_equipment", equipment)
    monkeypatch.setattr(story, "check_equipment", compare)
    story.main()
    control = timer.return_value if seconds == 7 else {"script": b"base"}
    assert timer.call_args_list == ([call({"script": b"base"}, timer=True)] if seconds == 7 else [])
    equipment.assert_called_once_with(control, b"edited")
    compare.assert_called_once_with(tmp_path, control, equipment.return_value, seconds=seconds)


@pytest.mark.parametrize(("slow", "x"), [(False, 116), (True, 125)])
def test_steering_mask_and_position(slow, x):
    pixels = {(i, j): (20, 0, 45 if x - 4 <= i <= x + 4 and j < 128 else 44)
              for i in range(80, 176) for j in range(108, 158)}
    center = driver.rider_center(pixels)
    assert center == x
    driver.check_steering([center, center + 0.5], slow)
    with pytest.raises(SystemExit, match="unexpected rider center"):
        driver.check_steering([center, center], not slow)
    with pytest.raises(SystemExit, match="too few samples"):
        driver.check_steering([center], slow)
    for color in ((0, 0, 0), (0, 0, 255)):
        with pytest.raises(SystemExit, match="ambiguous rider mask"):
            driver.rider_center(dict.fromkeys(pixels, color))


def test_impact_blink():
    pixels = {(x, y): (0, 0, 255) for x in range(123, 133) for y in range(109, 164)}
    assert driver.rider_visible(pixels)
    blank = dict.fromkeys(pixels, (120, 60, 30))
    assert not driver.rider_visible(blank)
    blank[123, 109] = (0, 0, 255)
    with pytest.raises(SystemExit, match="ambiguous rider"):
        driver.rider_visible(blank)
    steady = {4: [True, True], 5: [True, True]}
    blink = {4: [True, False], 5: [False, True]}
    driver.check_blink(steady, 15)
    driver.check_blink(blink, 150)
    with pytest.raises(SystemExit, match="rider blink"):
        driver.check_blink(steady, 150)
    with pytest.raises(SystemExit, match="rider blink"):
        driver.check_blink(blink, 15)
    with pytest.raises(SystemExit, match="visible rider"):
        driver.check_blink({4: [False, False], 5: [False, False]}, 150)
    with pytest.raises(SystemExit, match="too few rider samples"):
        driver.check_blink({**steady, 5: [True]}, 15)


def test_impact_requires_single_move():
    def files(point):
        slots = {"1": [point, [10, 20, 30]]}
        data = lz.compress(race_gimmick.encode(slots), lz.LZ11)
        return {race_road.ARCHIVE: pac.pack_pac([(edge.OBJECTS, data)])}

    base = files([-25790971, 1310721, 6228956])
    moved = files([-862550, 1310721, 18882560])
    driver.check_impact_files(base, moved)
    for kind, slot in ((3, "4"), (8, "9")):
        hazard = driver.move_to_row10(base, kind=kind)
        data = dict(pac.parse_pac(hazard[race_road.ARCHIVE]))[edge.OBJECTS]
        assert race_gimmick.decode(lz.decompress(data)) == {"1": [[10, 20, 30]], slot: [[-862550, 1310721, 18882560]]}
        driver.check_impact_files(base, hazard, kind=kind)
        with pytest.raises(SystemExit, match="only the row 10 obstacle"):
            driver.check_impact_files(base, moved, kind=kind)
        with pytest.raises(SystemExit, match="only the row 10 obstacle"):
            driver.check_impact_files(base, hazard)
    with pytest.raises(ValueError, match="unsupported"):
        driver.move_to_row10(base, kind=1)
    for wrong in (base, {**moved, "other": b"changed"}, files([-862551, 1310721, 18882560])):
        with pytest.raises(SystemExit, match="only the row 10 obstacle"):
            driver.check_impact_files(base, wrong)
