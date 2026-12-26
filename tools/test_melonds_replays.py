"""Exercise Records menu input timing without a ROM or native window."""

from types import SimpleNamespace
from unittest.mock import Mock

import check_melonds_replays as replays
import pytest


@pytest.mark.parametrize("extra", [[], ["--turns"], ["--decks"]])
def test_last_turn_lp_requires_battle(monkeypatch, extra):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", *extra, "--last-turn-lp", "1500"])
    with pytest.raises(SystemExit) as exc:
        replays.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("lp", [0, -1, 32768])
def test_reject_invalid_story_lp(monkeypatch, lp):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--last-turn", "--last-turn-lp", str(lp)])
    with pytest.raises(SystemExit) as exc:
        replays.main()
    assert exc.value.code == 2


@pytest.mark.parametrize(("extra", "expected"), [([], 1000), (["--last-turn-lp", "1500"], 1500)])
def test_last_turn_passes_defender_lp(monkeypatch, extra, expected):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--last-turn", *extra])
    replays.main()
    run.assert_called_once_with(replays.Path("emu"), replays.Path("link"), 2, playback="battle", lp=expected)


@pytest.mark.parametrize("count", [0, 2, 4])
def test_last_unlock_can_cover_the_story_menu(monkeypatch, count):
    user = Mock()
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value
    now = 0
    monkeypatch.setattr(replays, "time", SimpleNamespace(monotonic=lambda: now, sleep=lambda _: None))
    # Supply the recognized rectangles for each frame, including overlapping ones.
    monkeypatch.setattr(replays, "zlib", SimpleNamespace(crc32=lambda value: value))

    def window(root, seconds, inspect):
        nonlocal now

        def frame(*visible):
            regions = {box: crc for _, box, crc, _ in visible}
            screen.crop.side_effect = lambda box: Mock(tobytes=lambda: regions.get(box))
            user.reset_mock()
            inspect(user, 1, image)
            return [call.args[2] for call in user.PostMessageW.call_args_list if call.args[1] == 0x100]

        accept = replays.KEYS["A"][0]
        for notice in replays.OPEN[:4]:
            assert frame(notice) == [accept]
        disk, title = replays.OPEN[3:5]
        selected = replays.CONTINUE[4]
        now = 2.9
        assert frame(disk, title) == []
        now = 3
        assert frame(disk, title) == [accept]
        now = 6
        assert frame(title) == []
        assert frame(selected) == []
        assert frame(title, selected) == [replays.KEYS["Down"][0]]
        return True

    monkeypatch.setattr(replays, "run_window", window)
    replays.play(None, count)


@pytest.mark.parametrize("playback, sequence", [("turns", replays.FIVE_TURNS), ("battle", replays.LAST_TURN)])
def test_playback_requires_each_frame_without_sending_duel_input(monkeypatch, playback, sequence):
    user = Mock()
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value
    monkeypatch.setattr(replays, "time", SimpleNamespace(monotonic=lambda: 0, sleep=lambda _: None))
    monkeypatch.setattr(replays, "zlib", SimpleNamespace(crc32=lambda value: value))

    def window(root, seconds, inspect):
        def frame(step, *, corrupt=False):
            _, box, crc, _ = step
            regions = {box: crc ^ int(corrupt)}
            if box == replays.DETAIL:
                regions[(15, 211, 217, 346)] = replays.RECORDED[2][2]
            if step[3] == "Down":
                _, icon, selected, _ = replays.CONTINUE[4]
                regions[icon] = selected
            screen.crop.side_effect = lambda rect: Mock(tobytes=lambda: regions.get(rect))
            user.reset_mock()
            done = inspect(user, 1, image)
            keys = [call.args[2] for call in user.PostMessageW.call_args_list if call.args[1] == 0x100]
            return done, keys

        for step in replays.OPEN:
            assert frame(step)[1] == [replays.KEYS[step[3]][0]]
        for index, step in enumerate(sequence):
            if index == damaged:
                assert frame(step, corrupt=True) == (None, [])
                break
            button = step[3]
            assert frame(step) == (None, [replays.KEYS[button][0]] if button else [])
        done, keys = frame(replays.OPEN[-1])
        assert keys == []
        return done

    monkeypatch.setattr(replays, "run_window", window)
    damaged = None
    replays.play(None, 2, playback)
    for damaged, step in enumerate(sequence):
        with pytest.raises(SystemExit) as exc:
            replays.play(None, 2, playback)
        assert str(exc.value) == f"timed out waiting for {step[0]}"
