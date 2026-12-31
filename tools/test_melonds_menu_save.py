"""Controls for the sampled menu indicator and the first unlock save."""

import struct
import zlib

import check_melonds_menu_save as menu
import pytest
from check_melonds_menu_save import check_pulse, check_save
from check_story_save import DIRECTORIES, PROFILE_SIZE, PROFILES, STORIES
from PIL import Image


@pytest.mark.parametrize(("dim", "peak", "near"), [(False, 0x524F, 0x4E2E), (True, 0x3D87, 0x3966)])
def test_both_pulse_directions(dim, peak, near):
    # The peak itself may be between frames.
    assert check_pulse([0x28C0, near, 0x28C0], dim) == near
    assert check_pulse([0x28C0, peak, 0x28C0], dim) == peak
    for samples in ([], [0x28C0], [peak, 0x28C0], [0x28C0, peak], [0x28C0, 0x7FFF, 0x28C0]):
        with pytest.raises(SystemExit):
            check_pulse(samples, dim)
    with pytest.raises(SystemExit):
        check_pulse([0x28C0, peak, 0x28C0], not dim)


@pytest.mark.parametrize(("dim", "peak", "near"), [(False, 0x3E54, 0x3A33), (True, 0x1D8F, 0x196E)])
def test_amber_background(dim, peak, near):
    samples = [0x00CA, near, peak, near, 0x00CA]
    assert check_pulse(samples, dim, (10, 6, 0)) == peak
    with pytest.raises(SystemExit):
        check_pulse(samples, dim)
    with pytest.raises(SystemExit):
        check_pulse(samples, dim, (0, 10, 6))
    with pytest.raises(SystemExit):
        check_pulse([0x7FFF] * 3, dim, (31, 31, 31))


@pytest.mark.parametrize("rows", [3, 5, 8])
def test_wifi_preview_requires_matching_text_and_position(monkeypatch, rows):
    screen = Image.new("RGB", (256, 384))
    top = 290 - 7 * rows
    screen.paste("white", (22, top, 228, top + 82))
    assert not menu.wifi_preview(screen, rows)
    monkeypatch.setattr(menu.zlib, "crc32", lambda data: 0xF12EAE7C)
    assert menu.wifi_preview(screen, rows)
    with pytest.raises(SystemExit):
        menu.wifi_preview(screen, 3 if rows != 3 else 8)


def test_save_keeps_story_and_previous_profile():
    before = bytes(0x10000)
    saved = bytearray(before)
    struct.pack_into("<4sI", saved, DIRECTORIES[0], b"FAT_", 2 << 20 | 1 << 27)
    profile = PROFILES[0]
    saved[profile:profile + 4] = b"SYS_"
    end = profile + PROFILE_SIZE - 4
    struct.pack_into("<I", saved, end, zlib.crc32(saved[profile:end]))
    check_save(before, saved)
    for offset in (DIRECTORIES[0] + 7, DIRECTORIES[1], profile + 4, PROFILES[1], *STORIES):
        corrupt = saved.copy()
        corrupt[offset] ^= 1
        with pytest.raises(SystemExit):
            check_save(before, corrupt)


def test_save_outline_tracks_only_the_expected_origin(monkeypatch):
    screen = Image.new("RGB", (256, 384))
    pixels = screen.load()
    pixels[15, 267] = pixels[166, 293] = (16, 16, 16)
    expected = b"\x01" + bytes(152 * 27 - 2) + b"\x01"
    monkeypatch.setattr(menu.zlib, "crc32", lambda data: 0x9A619727 if data == expected else 0)
    assert menu.save_outline(pixels, 10)
    assert not menu.save_outline(pixels, 2)
    assert not menu.save_outline(pixels, 11)
    pixels[15, 267] = (0, 0, 0)
    assert not menu.save_outline(pixels, 10)


@pytest.mark.parametrize("minimum", [79, 80])
def test_card_list_preserves_collection_and_pack(minimum):
    before = bytes(0x10000)
    staged = menu.stage_card_list(before)
    profile = PROFILES[1]
    end = profile + PROFILE_SIZE - 4
    assert staged[profile + 0x2278:profile + 0x227C] == bytes([1, 16, 79, 0])
    assert staged[profile + 0x2D48:profile + 0x2D4B] == b"\x00\xc0\xff"
    assert struct.unpack_from("<I", staged, end)[0] == zlib.crc32(staged[profile:end])
    after = bytearray(staged)
    target = PROFILES[0]
    after[target:target + PROFILE_SIZE] = staged[profile:profile + PROFILE_SIZE]
    if minimum == 79:
        after[target + 0x23A8] |= 32
        after[target + 0x2D48] = 1
    menu.check_card_list(staged, after, minimum)
    with pytest.raises(SystemExit):
        menu.check_card_list(staged, after, 80 if minimum == 79 else 79)
    for offset in (0x906, 0x116F, 0x2278, 0x2279, 0x227A, 0x227B, 0x23A8, 0x2D48):
        corrupt = after.copy()
        corrupt[target + offset] ^= 1
        with pytest.raises(SystemExit):
            menu.check_card_list(staged, corrupt, minimum)


def test_menu_uses_both_screens(monkeypatch, tmp_path):
    # The lower-screen coordinates include the height of the upper screen.
    screen = Image.new("RGB", (256, 384), (1, 2, 3))
    window = Image.new("RGB", (256, 408))
    window.paste(screen, (0, 24))
    seen = []

    def window_frames(root, timeout, inspect, *, poll_ms):
        inspect(None, None, window)
        return 0x524F

    monkeypatch.setattr(menu, "run_window", window_frames)
    monkeypatch.setattr(menu.time, "sleep", lambda delay: None)
    monkeypatch.setattr(menu, "press", lambda user, hwnd, button, duration: seen.append(button))
    rect = menu.STEPS[0][1]
    monkeypatch.setattr(menu, "STEPS", [("Continue", rect, zlib.crc32(screen.crop(rect).tobytes()), "A")])
    assert menu.play(tmp_path, False) == 0x524F
    assert seen == ["A"]
