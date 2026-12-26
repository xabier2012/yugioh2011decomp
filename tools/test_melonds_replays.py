"""Exercise Records menu input timing without a ROM or native window."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

pytest.importorskip("unicorn")
import check_melonds_replays as replays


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
