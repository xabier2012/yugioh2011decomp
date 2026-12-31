"""Independent checks for the home dialogue preview."""

from unittest.mock import Mock

import check_melonds_race as driver
import lcfont
import lz
import pac
import pytest
from check_melonds_race import caption_matches
from check_story_color import color_matches
from check_story_font import changes, edit_font
from check_story_lines import HOME, WEST, caption_image, localized_reply, row_advances
from check_story_text import LATIN
from PIL import Image


@pytest.mark.parametrize("size,expected", [
    (40, [240]), (41, [240, 6]), (120, [240] * 3), (121, [240] * 3 + [6]),
    (254, [240] * 6 + [84]),
])
def test_plain_row_boundaries(size, expected):
    assert row_advances("s", b"\xf1" * size) == expected


def home_frames(monkeypatch):
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value
    monkeypatch.setattr(driver, "time", Mock())
    monkeypatch.setattr(driver, "press", Mock())
    monkeypatch.setattr(driver, "zlib", Mock(crc32=lambda data: data))
    area = (6, 136, 188, 183)
    line = driver.REPLIES["EN"]
    frames = [
        {driver.STEPS[0][1]: driver.STEPS[0][2]},
        {driver.STORY: driver.STEPS[4][2], (55, 197, 196, 211): 0x515D3645},
        {(153, 11, 245, 48): 0x76C170F0},
        {area: line[52]},
        {(153, 11, 245, 97): 0x68CB5AD6, area: 0x8106278A},
    ]

    def window(root, timeout, inspect, poll_ms):
        for frame in frames:
            screen.crop.side_effect = lambda box, frame=frame: Mock(tobytes=lambda: frame.get(box))
            if inspect(None, None, image):
                return True
        return None

    monkeypatch.setattr(driver, "run_window", window)
    return frames, area, line


@pytest.mark.parametrize("cap,duration,ok", [(0, 5, True), (30, 0.5, True), (0, 0.5, False), (30, 5, False)])
def test_caption_wait(monkeypatch, cap, duration, ok):
    frames, area, _ = home_frames(monkeypatch)
    frames.insert(4, {area: 0})
    monkeypatch.setattr(driver, "caption_matches", Mock(side_effect=[True, True]))
    driver.time.monotonic.side_effect = [0, 0, 0, 1, 1 + duration, 10]

    def play():
        driver.play(None, 1, False, None, None, resume=True, nearby=True, reply=52, confirm_caption="button",
                    caption=object(), caption_wait=(object(), cap))

    if ok:
        play()
        assert driver.press.call_args.args[2] == "A"
    else:
        with pytest.raises(SystemExit, match="unexpected pause"):
            play()


def test_caption_b(monkeypatch):
    frames, area, line = home_frames(monkeypatch)

    def play(mode):
        driver.press.reset_mock()
        driver.time.monotonic.side_effect = [0, 0, 0, 0, 1.49, 1.5, 1.5]
        driver.play(None, 1, False, None, None, resume=True, nearby=True, reply=52, confirm_caption=mode)
        return [call.args[2] for call in driver.press.call_args_list]

    assert play("b") == ["A", "A", "Right", "A", "B"]
    frames[-1:-1] = [{area: line[52]}, {area: line[52]}]
    assert play("b-then-a") == ["A", "A", "Right", "A", "B", "A"]
    frames.pop(-2)
    with pytest.raises(SystemExit, match="Klaus after ignored B"):
        play("b-then-a")


@pytest.mark.parametrize("answer,reply,buttons", [(0, 120, ["A"]), (1, 52, ["Down", "A"]), (10, 52, ["B"])])
def test_home_hint(monkeypatch, answer, reply, buttons):
    frames, area, line = home_frames(monkeypatch)
    frames.insert(3, {driver.YES: 0x9DE305A1})
    frames[4] = {area: line[reply]}

    def play():
        driver.play(None, 1, False, None, None, resume=True, nearby=True, reply=reply,
                    answer=answer, confirm_caption="button")

    play()
    assert [args.args[2] for args in driver.press.call_args_list] == ["A", "A", "Right", "A", *buttons, "A"]
    frames[4] = {area: line[52 if reply == 120 else 120]}
    with pytest.raises(SystemExit, match="Klaus after Continue"):
        play()
    frames.pop(3)
    with pytest.raises(SystemExit, match="Klaus menu"):
        play()


@pytest.mark.parametrize("answer", [0, 1, 10])
def test_spanish_hint(monkeypatch, answer):
    frames, area, _ = home_frames(monkeypatch)
    frames[0][driver.STEPS[0][1]] = 0x88E3EAAE
    frames[1][55, 197, 196, 211] = 0xC0D37F4E
    title = (43, 198, 193, 210)
    frames.insert(3, {driver.YES: 0x5AA01A80, title: 0x24DE1580})
    frames[4] = {area: driver.REPLIES["SP"][52]}
    match = Mock(return_value=True)
    monkeypatch.setattr(driver, "caption_matches", match)
    hint = object()

    def play():
        driver.play(None, 1, False, None, None, resume=True, nearby=True, language="SP",
                    reply=149 if answer == 0 else 52, answer=answer, confirm_caption="button",
                    caption=hint if answer == 0 else None)

    play()
    if answer == 0:
        assert match.call_args.args[1] is hint
        match.return_value = False
        with pytest.raises(SystemExit, match="waiting for Klaus on"):
            play()
        match.return_value = True
    else:
        match.assert_not_called()
        frames[4][area] = driver.REPLIES["SP"][149]
        with pytest.raises(SystemExit, match="Klaus after Continue"):
            play()
        frames[4][area] = driver.REPLIES["SP"][52]
    frames[-1][area] = 0
    with pytest.raises(SystemExit, match="return from Klaus"):
        play()
    frames[3][title] = 0
    with pytest.raises(SystemExit, match="Klaus menu"):
        play()


def test_hint_must_fit_the_compared_area():
    page = bytearray(32 * 7 * 32)
    with pytest.raises(SystemExit, match="visible text"):
        driver.hint_caption([page])
    page[32] = 0x8F
    assert driver.hint_caption([page]).getbbox() == (8, 0, 10, 1)
    with pytest.raises(SystemExit, match="single page"):
        driver.hint_caption([page, page])
    for offset in (0, 208 // 8 * 32, 6 * 32 * 32):
        clipped = page.copy()
        clipped[offset] = 0x0F
        with pytest.raises(SystemExit, match="checked caption area"):
            driver.hint_caption([clipped])


def test_followup_needs_both_lines_and_map(monkeypatch):
    frames, area, line = home_frames(monkeypatch)
    # The first caption can persist after the button press.
    frames[-1:-1] = [{area: line[52]}, {area: line[120]}]

    def play():
        driver.play(None, 1, False, None, None, resume=True, nearby=True, reply=52,
                    followup=120, confirm_caption="button")

    play()
    assert [args.args[2] for args in driver.press.call_args_list] == ["A", "A", "Right", "A", "A", "A"]
    frames[-1][area] = 0
    with pytest.raises(SystemExit, match="return from Klaus"):
        play()
    frames[-1][area] = 0x8106278A
    frames[-2][area] = line[149]
    with pytest.raises(SystemExit, match="second Klaus line"):
        play()
    frames.pop(-2)
    with pytest.raises(SystemExit, match="Klaus follow-up"):
        play()


def test_spanish_followup_matches_the_supplied_page(monkeypatch):
    frames, area, _ = home_frames(monkeypatch)
    frames[0][driver.STEPS[0][1]] = 0x88E3EAAE
    frames[1][55, 197, 196, 211] = 0xC0D37F4E
    line = driver.REPLIES["SP"]
    frames[3][area] = line[52]
    page = object()
    match = Mock(return_value=True)
    monkeypatch.setattr(driver, "caption_matches", match)

    def play(added):
        driver.press.reset_mock()
        driver.play(None, 1, False, None, None, resume=True, nearby=True, language="SP",
                    reply=52, followup=149 if added else None, followup_caption=page if added else None,
                    confirm_caption="button")

    play(False)
    match.assert_not_called()
    assert [args.args[2] for args in driver.press.call_args_list] == ["A", "A", "Right", "A", "A"]
    frames[-1:-1] = [{area: line[52]}, {area: 123}]
    play(True)
    assert match.call_count == 1 and match.call_args.args[1] is page
    assert [args.args[2] for args in driver.press.call_args_list] == ["A", "A", "Right", "A", "A", "A"]
    # The CRC of an earlier example with the same ID cannot validate this translation.
    frames[-2][area] = line[149]
    match.return_value = False
    with pytest.raises(SystemExit, match="Klaus follow-up"):
        play(True)
    match.return_value = True
    frames[-1][area] = 0
    with pytest.raises(SystemExit, match="return from Klaus"):
        play(True)
    frames[3][area] = line[149]
    with pytest.raises(SystemExit, match="Klaus after Continue"):
        play(True)


def test_caption_advances():
    assert row_advances("s", b"\xa1Gran victoria!") == [90]
    # Korean ASCII digits expand into wide glyphs before the column test.
    assert row_advances("k", b"1" * 21) == [240, 12]
    # Wrap after drawing, even when the last glyph starts in column 39.
    assert row_advances("j", b"a" * 39 + b"\x82\xa0 ") == [246, 6]


def test_preview_tile_order():
    tiles = bytearray(32 * 7 * 32)
    tiles[31] = 0x8F
    tiles[32] = 0x0F
    tiles[32 * 32] = 0x08
    tiles[-1] = 0xF0
    page = caption_image(tiles)
    assert page.size == (256, 56)
    for x, y, value in ((6, 7, 15), (7, 7, 8), (8, 0, 15), (0, 8, 8), (255, 55, 15), (0, 0, 0)):
        assert page.getpixel((x, y)) == value


def test_reject_missing_translation_row(tmp_path):
    table = tmp_path / "hom01_extra.csv"
    table.write_text("id,j,e,g,f,i,s,k\n149,a,b,c,d,e,f,g\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing message 150"):
        localized_reply(HOME, {}, table, 150)
    with pytest.raises(ValueError, match="does not match dialogue group"):
        localized_reply(WEST, {}, table, 278)


def test_latin_example_round_trip(tmp_path):
    raw = bytearray(lcfont.FONTS[LATIN].length)
    raw[1053] = 0x28
    members = [(LATIN, lz.compress(bytes(raw), lz.LZ11)), ("other", b"unchanged")]
    base = {lcfont.ARCHIVE: pac.pack_pac(members), "script": b"same"}
    output = tmp_path / "example"
    result = edit_font(base, export=output)
    raw[1054] = 0x28
    members[0] = LATIN, lz.compress(bytes(raw), lz.LZ11)
    assert result == {**base, lcfont.ARCHIVE: pac.pack_pac(members)}
    assert edit_font(base, sheet=output / (LATIN + ".png")) == result
    with pytest.raises(FileExistsError):
        edit_font(base, export=output)
    with pytest.raises(SystemExit, match="original W"):
        edit_font(result)


def test_marked_caption_color():
    page = Image.new("P", (256, 56))
    screen = Image.new("RGB", (256, 384), (12, 52, 81))
    white, shadow, marked = (251, 251, 251), (0, 0, 0), (12, 81, 52)
    for x, ink, rgb in ((8, 15, white), (9, 8, shadow), (20, 5, marked), (21, 5, marked), (32, 15, white)):
        page.putpixel((x, 2), ink)
        screen.putpixel((x, 138), rgb)
    assert caption_matches(screen, lambda image: color_matches(image, page))
    for rgb in (white, shadow, (12, 52, 81), (60, 10, 10)):
        screen.putpixel((20, 138), rgb)
        assert not color_matches(screen, page)
        screen.putpixel((21, 138), rgb)
        assert color_matches(screen, page) == (rgb == (60, 10, 10))
        screen.putpixel((21, 138), marked)
    screen.putpixel((20, 138), marked)
    screen.putpixel((32, 138), marked)
    assert not color_matches(screen, page)


def test_caption_foreground_and_shadow():
    original = Image.new("P", (256, 56))
    page = original.copy()
    page.putpixel((10, 11), 15)
    page.putpixel((11, 12), 8)
    assert changes(original, page) == {(10, 147): (0, 15), (11, 148): (0, 8)}
    screen = Image.new("RGB", (256, 384), (12, 52, 81))
    screen.putpixel((10, 147), (251, 251, 251))
    assert not caption_matches(screen, page)
    screen.putpixel((11, 148), (0, 0, 0))
    assert caption_matches(screen, page)
    assert not caption_matches(screen, original)
    # Keep the animated prompt outside the comparison, but catch stray text.
    screen.putpixel((237, 175), (0, 0, 0))
    assert caption_matches(screen, page)
    screen.putpixel((200, 153), (0, 0, 0))
    assert not caption_matches(screen, page)
