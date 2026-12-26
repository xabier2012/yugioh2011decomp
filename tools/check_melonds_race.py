"""Drive the opening straight from a temporary English crs01 save in Windows melonDS 1.1."""

import argparse
import ctypes as ct
import shutil
import tempfile
import time
import zlib
from contextlib import ExitStack
from pathlib import Path

import pac
import race_road
from check_display_cells import expect
from check_melonds_exchange import KEYS, NOTICE, STEPS, STORY, YES, press
from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, run_window
from check_race_edge import make_edits
from check_rpg_paths import Replay
from check_story_race import change_course
from check_story_save import LOCK, StorySave

# The area above the moving rider marker is fixed during the first straight.
MAP = (74, 213, 251, 320)
ROADS = {1: (0x7D531A39, 172), 2: (0x2B0DBCEE, 199)}


def start(link):
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        cart.call("Save_ResetDirectory")
        cart.cpu.mem_write(cart.profile + 0x2E, b"\x01")
        cart.cpu.mem_write(cart.story + 4, b"data/crs01.ws\0")
        cart.call("Save_SetVariable", 0, 200)  # Spawn by the Crash Town gate.
        cart.call("Save_SetVariable", 0x2835, 1)
        before = cart.backup.copy()
        expect("fixture commit", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, 0, before)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        cart.load_copy(1, 0, False, language=1)
        for key, value in ((0, 200), (0x2835, 1), (0x2836, 0), (0x2837, 0)):
            expect("gate variable", cart.call("Save_GetVariable", key), value)
        return bytes(cart.backup)


def rider(pixels):
    # The red outline straddles the center of the six-pixel marker.
    red = (219, 32, 16)
    return next((x for x in range(130, 205) if pixels[x, 349] == pixels[x + 5, 349] == red), None)


def dark_pixels(pixels, left):
    """Count near-neutral dark pixels in the dirt lane, outside the bike and HUD."""
    count = 0
    for y in range(53, 155):
        for x in range(left, left + 100):
            color = pixels[x, y]
            if max(color) <= 63 and max(color) - min(color) <= 16:
                count += 1
    return count


def play(root, course, moved):
    outline, start_x = ROADS[course]
    phase, last = "Continue", 0
    left = right = 0
    notices = {step[2] for step in STEPS[1:4]}

    def inspect(user, hwnd, image):
        nonlocal phase, last, left, right
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        def advance(delay):
            nonlocal last
            time.sleep(delay)
            press(user, hwnd, "A", 0.13)
            last = time.monotonic()

        if phase == "Continue":
            if crc(STEPS[0][1]) == STEPS[0][2]:
                advance(1.5)
                phase = "Story"
        elif phase == "Story":
            if crc(NOTICE) in notices:
                advance(0.7)
            elif crc(STORY) == STEPS[4][2] and crc((55, 197, 196, 211)) == 0x515D3645:
                advance(1.5)
                phase = "Crash Town"
        elif phase == "Crash Town":
            if crc((0, 0, WIDTH, 110)) == 0x43F0B934:
                time.sleep(0.7)
                press(user, hwnd, "Right", 0.25)
                advance(0.5)
                phase = "Begin the race"
        elif phase == "Begin the race":
            if crc((53, 198, 200, 209)) == 0xA2872276 and crc(YES) == 0x9DE305A1:
                advance(0.5)
                phase = "Toru"
            elif time.monotonic() - last > 3:
                press(user, hwnd, "Right", 0.09)
                advance(0.5)
        elif phase == "Toru":
            if crc((6, 136, 188, 183)) == 0x328BA62B:
                advance(0.4)
                phase = "starting line"
        elif phase == "starting line":
            if crc(MAP) == outline and rider(screen.load()) == start_x:
                key, scan = KEYS["A"]
                if not user.PostMessageW(hwnd, 0x100, key, (scan << 16) | 1):
                    raise ct.WinError(ct.get_last_error())
                phase = "driving"
        elif crc(MAP) == outline:
            pixels = screen.load()
            x = rider(pixels)
            if x is None:
                return None
            travel = start_x - x
            if course == 1:
                if 1 <= travel <= 4:
                    left = max(left, dark_pixels(pixels, 0))
                elif 6 <= travel <= 12:
                    right = max(right, dark_pixels(pixels, 155))
            if travel >= 16:
                key, scan = KEYS["A"]
                if not user.PostMessageW(hwnd, 0x101, key, (scan << 16) | 0xC0000001):
                    raise ct.WinError(ct.get_last_error())
                return travel

    travel = run_window(root, 110, inspect)
    if travel is None:
        raise SystemExit(f"timeout waiting for {phase} on course {course}")
    if course == 1 and (left > 120, right > 120) != (moved, not moved):
        raise SystemExit(f"unexpected surface patch for moved={moved}: left {left}, right {right}")
    return travel, left, right


def check(emulator, link, rom, course, moved=False):
    with tempfile.TemporaryDirectory(prefix="byyp-race-") as tmp:
        root = Path(tmp)
        shutil.copyfile(emulator, root / "melonDS.exe")
        shutil.copyfile(rom, root / "test.nds")
        (root / "melonDS.toml").write_text(
            "LimitFPS = true\n[Instance0]\n[Instance0.Keyboard]\nA = 88\nRight = 68\n"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
        )
        (root / "test.sav").write_bytes(start(link))
        travel, left, right = play(root, course, moved)
    patch = f", patch pixels left {left}, right {right}" if course == 1 else ""
    print(f"{link} melonDS OK: Toru, course {course}, rider advanced {travel} pixels{patch}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("link", type=Path)
    edits = parser.add_mutually_exclusive_group()
    edits.add_argument("--road-rom", type=Path, help="also drive with the widened road and relocated object")
    edits.add_argument("--course-rom", type=Path, help="also drive with the crs01 selector set to course 2")
    args = parser.parse_args()
    base = args.link / "yugioh2011_eur.nds"
    files = pac.nitrofs_files(base.read_bytes())
    # Reject partial examples before starting the emulator. Moving just the
    # object would reach OS_Terminate during construction.
    if args.road_rom:
        archive = race_road.ARCHIVE
        _, road = make_edits(files[archive])
        actual = pac.nitrofs_files(args.road_rom.read_bytes())
        expect("combined road and object edit", actual == {**files, archive: road}, True)
    elif args.course_rom:
        change_course(files, args.course_rom.read_bytes())
    check(args.emulator, args.link, base, 1)
    if args.road_rom:
        check(args.emulator, args.link, args.road_rom, 1, moved=True)
    if args.course_rom:
        check(args.emulator, args.link, args.course_rom, 2)


if __name__ == "__main__":
    main()
