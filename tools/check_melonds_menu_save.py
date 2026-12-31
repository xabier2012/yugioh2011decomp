"""Check the save notice background on first Continue in an isolated English melonDS 1.1 session."""

import argparse
import shutil
import struct
import tempfile
import time
import zlib
from pathlib import Path

from check_display_cells import expect
from check_melonds_exchange import KEYS, NOTICE, STEPS, STORY, press
from check_melonds_shop import start
from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, rgb5, run_window
from check_story_save import DIR_SIZE, DIRECTORIES, PROFILE_SIZE, PROFILES
from menu_pulse import DEFAULT_RGB, add_pulse_options, save_ramp


def check_pulse(samples, dim, rgb=DEFAULT_RGB):
    """Sampling can skip frames. The ARM check covers the exact peak and all 64 ticks."""
    ramp = save_ramp(rgb, dim)
    if ramp[0] == ramp[-1]:
        raise SystemExit("constant background, use the ARM palette check")
    for color in samples:
        if color not in ramp:
            raise SystemExit(f"unexpected save background {color:#06x}")
    if not samples or max(samples) < ramp[26]:
        raise SystemExit("missed the bright part of the save pulse")
    peak = samples.index(max(samples))
    if not any(color <= ramp[20] for color in samples[:peak]) or not any(color <= ramp[6] for color in samples[peak + 1:]):
        raise SystemExit("missing rise or fall of save pulse")
    return max(samples)


def wifi_preview(screen, rows):
    """Match the English profile notice before pressing A on a prepared boot."""
    rect = screen.getbbox()
    if not rect or zlib.crc32(screen.crop(rect).tobytes()) != 0xF12EAE7C:
        return False
    top = HEIGHT + (HEIGHT - 14 * rows) // 2 + 2
    expect("Wi-Fi text bounds", rect, (22, top, 228, top + 82))
    return True


def save_outline(pixels, text_x):
    """Match both lines of the English save text independently of the pulse color."""
    left = 7 + text_x - 2
    outline = bytes(pixels[x, y] == (16, 16, 16) for y in range(267, 294) for x in range(left, left + 152))
    return zlib.crc32(outline) == 0x9A619727


# RISE OF DESTINY at the percentage corresponding to 42 of 53 cards.
RISE_ROW = 0x2264 + 5 * 4
LIST_FLAGS = 0x23A8
LIST_STAMP = 0x2ACC + 212 * 3
LIST_NOTICE = 0xB2B9503C


def stage_card_list(save):
    """Stage the saved percentage and an empty stamp, leaving the collection unchanged."""
    data = bytearray(save)
    profile = PROFILES[1]
    data[profile + RISE_ROW:profile + RISE_ROW + 4] = bytes([1, 16, 79, 0])
    data[profile + LIST_STAMP:profile + LIST_STAMP + 3] = b"\x00\xc0\xff"
    expect("RISE list initially locked", data[profile + LIST_FLAGS] & 32, 0)
    end = profile + PROFILE_SIZE - 4
    struct.pack_into("<I", data, end, zlib.crc32(data[profile:end]))
    return bytes(data)


def check_card_list(before, after, minimum):
    """A new list changes the event flag and stamp without changing the pack."""
    source = before[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    profile = after[PROFILES[0]:PROFILES[0] + PROFILE_SIZE]
    expect("RISE state, counter and coverage", profile[RISE_ROW:RISE_ROW + 4], bytes([1, 16, 79, 0]))
    expect("card collection", profile[0x906:0x2241] == source[0x906:0x2241], True)
    unlocked = minimum <= 79
    expect("list flags", profile[LIST_FLAGS], source[LIST_FLAGS] | (32 if unlocked else 0))
    expect("event 212", profile[LIST_STAMP:LIST_STAMP + 3] != b"\x00\xc0\xff", unlocked)


def play(root, dim, rgb=DEFAULT_RGB, wifi_rows=None, save_text_x=2, pack6=None, card_list=None):
    # The five-card Salida profile unlocks the pack and structure deck only.
    notices = [step[2] for step in STEPS[1:3]]
    expected = notices[1:] if pack6 == 50 else notices
    if card_list:
        notices = [LIST_NOTICE, *notices]
        expected = [LIST_NOTICE, notices[-1]] if card_list <= 79 else notices[-1:]
    seen = []
    samples = []
    started = False
    previewed = False

    def inspect(user, hwnd, image):
        nonlocal started, previewed
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(box):
            return zlib.crc32(screen.crop(box).tobytes())

        if wifi_rows is not None and not previewed:
            if wifi_preview(screen, wifi_rows):
                press(user, hwnd, "A", 0.13)
                previewed = True
            return
        if not started:
            if crc(STEPS[0][1]) == STEPS[0][2]:
                time.sleep(1.5)
                press(user, hwnd, "A", 0.13)
                started = True
        elif (notice := crc(NOTICE)) in notices:
            if not seen or seen[-1] != notice:
                seen.append(notice)
            time.sleep(0.7)
            press(user, hwnd, "A", 0.13)
        elif crc(STORY) == STEPS[4][2] and crc((55, 197, 196, 211)) == 0x515D3645:
            expect("menu unlock notices", seen, expected)
            return check_pulse(samples, dim, rgb)
        else:
            pixels = screen.load()
            if save_outline(pixels, save_text_x):
                color = rgb5(pixels[201, 282])
                expect("uniform notice background", rgb5(pixels[195, 278]), color)
                samples.append(color)

    peak = run_window(root, 65, inspect, poll_ms=25)
    if peak is None:
        if wifi_rows is not None and not previewed:
            raise SystemExit("missing English Wi-Fi notice on the prepared boot")
        raise SystemExit(f"timeout waiting for the main menu after {len(samples)} save samples")
    return peak


def check_save(before, after):
    """One new profile and directory. Both story slots and the old copies stay intact."""
    expected = bytearray(before)
    for offset, size, tag in ((DIRECTORIES[0], DIR_SIZE, b"FAT_"), (PROFILES[0], PROFILE_SIZE, b"SYS_")):
        data = after[offset:offset + size]
        expect("published section", data[:4], tag)
        if tag == b"SYS_":
            expect("profile CRC", int.from_bytes(data[-4:], "little"), zlib.crc32(data[:-4]))
        expected[offset:offset + size] = data
    expect("unchanged cartridge outside the menu write", after == expected, True)
    word, = struct.unpack_from("<I", after, DIRECTORIES[0] + 4)
    expect("generation, profile and story copies", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1), (2, 0, 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("link", type=Path)
    pack = parser.add_mutually_exclusive_group()
    pack.add_argument("--card-list", type=int, choices=(79, 80), help="expect this threshold with pack 6 at 79%%")
    pack.add_argument("--pack6", type=int, choices=(49, 50), help="expect this pack 6 threshold with stat 1 at 49")
    add_pulse_options(parser)
    parser.add_argument("--save-text-x", type=int, choices=range(2, 35), default=2, metavar="X",
                        help="English text origin (2 to 34), keeping the background probes clear")
    parser.add_argument("--preview-wifi-rows", type=int, choices=range(3, 9),
                        help="expect the short Wi-Fi notice during a prepared boot")
    args = parser.parse_args()
    deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
    total = 50 if args.card_list else 49 if args.pack6 else None
    save = start(args.link, deck, salida=True, pack_total=total)
    if args.card_list:
        save = stage_card_list(save)
    with tempfile.TemporaryDirectory(prefix="byyp-menu-save-") as tmp:
        root = Path(tmp)
        shutil.copyfile(args.emulator, root / "melonDS.exe")
        shutil.copyfile(args.link / "yugioh2011_eur.nds", root / "test.nds")
        (root / "melonDS.toml").write_text(
            f"LimitFPS = true\n[Instance0]\n[Instance0.Keyboard]\nA = {KEYS['A'][0]}\n"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
        )
        path = root / "test.sav"
        path.write_bytes(save)
        peak = play(root, args.dim_save, args.save_rgb, args.preview_wifi_rows, args.save_text_x, args.pack6,
                    args.card_list)
        after = path.read_bytes()
        check_save(save, after)
        if args.card_list:
            check_card_list(save, after, args.card_list)
            print(f"Card List at 79%, minimum {args.card_list}%: unlocked={args.card_list <= 79}")
        if args.pack6:
            profile = after[PROFILES[0]:PROFILES[0] + PROFILE_SIZE]
            expect("pack stat total", struct.unpack_from("<H", profile, 0x2A4)[0], 49)
            enabled = args.pack6 == 49
            expect("saved pack 6", profile[0x2278:0x227C], b"\x04\0\0\x01" if enabled else bytes(4))
            expect("event 132", profile[0x2C58:0x2C5B] != b"\x00\xc0\xff", enabled)
            print(f"Pack 6 notice, row and stamp at stat 49: {enabled}")
    if args.preview_wifi_rows is not None:
        print(f"Wi-Fi preview OK: {args.preview_wifi_rows} rows, English pixels and A to continue")
    print(f"{args.link} melonDS OK: save text x={args.save_text_x}, brightest sample {peak:#06x}, profile updated, story intact")


if __name__ == "__main__":
    main()
