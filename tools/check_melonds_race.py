"""Check the opening straight or a saved home conversation in Windows melonDS 1.1."""

import argparse
import ctypes as ct
import shutil
import struct
import tempfile
import time
import zlib
from contextlib import ExitStack
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from statistics import median

import lz
import pac
import race_gimmick
import race_road
from check_display_cells import expect
from check_melonds_exchange import KEYS, NOTICE, STEPS, STORY, YES, press
from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, run_window
from check_race_edge import CLEAR, MIRRORED, OBJECTS, check_patch, make_edits
from check_rpg_paths import Replay
from check_story_home import Home, HomeChoice, home_choice, home_followup, home_reply
from check_story_lines import HOME, WEST, caption_image, new_reply
from check_story_race import (
    KEY,
    VALUE,
    change_race,
    own_equipment,
    runner_parts,
    victory_write,
)
from check_story_save import (
    DIR_SIZE,
    DIRECTORIES,
    LOCK,
    PROFILE_SIZE,
    PROFILES,
    STORIES,
    STORY_SIZE,
    StorySave,
)

# The area above the moving rider marker is fixed during the first straight.
MAP = (74, 213, 251, 320)
ROADS = {1: (0x7D531A39, 172), 2: (0x2B0DBCEE, 199)}


def start(link, *, home_value=None, language=1, armor=False, boost=False, jet=False, unarmored=False, player_name=None):
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, language << 8)
        cart.call("Save_ResetDirectory")
        if player_name is not None:
            if not (1 <= len(player_name) <= 20 and player_name.isalpha() and player_name.isascii()):
                raise ValueError("use 1 to 20 ASCII letters for the Latin test name")
            identity = b"\x01" + player_name + b"\0"
            cart.cpu.mem_write(cart.profile + 0x0C, identity)
        parts = runner_parts(6) if armor else b"\x01"
        if unarmored:
            parts = runner_parts(0)
        if boost or jet:
            # Beta Frame I, engine 1, controller 1, no armor and either Turbo Jet I or Booster I.
            parts = bytes((4, 1, 1, 0, 0, 7 if jet else 1)) + runner_parts(0)[6:]
        cart.cpu.mem_write(cart.profile + 0x2E, parts)
        if home_value is None:
            cart.cpu.mem_write(cart.story + 4, b"data/crs01.ws\0")
            variables = ((0, 200), (0x2835, 1))  # Spawn by the Crash Town gate.
        else:
            cart.cpu.mem_write(cart.story + 4, b"data/hom01.ws\0")
            variables = ((1, 1), (0x2837, 1), (0x2838, 1), (KEY, home_value))
            # Restore the player just west of Klaus. His position comes from hom01 command 0x308.
            for actor, x in ((0, 0), (2, 0xA000)):
                cart.cpu.mem_write(cart.story + 0x390 + 12 * actor, struct.pack("<iii", x, 0, 0xF000))
        for key, value in variables:
            cart.call("Save_SetVariable", key, value)
        before = cart.backup.copy()
        expect("fixture commit", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, 0, before)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        cart.load_copy(1, 0, False, language=language)
        if player_name is not None:
            expect("loaded name", bytes(cart.cpu.mem_read(cart.profile + 0x0C, len(identity))), identity)
        if armor or boost or jet or unarmored:
            expect("loaded equipment", bytes(cart.cpu.mem_read(cart.profile + 0x2E, 38)), parts)
        if home_value is None:
            variables += ((0x2836, 0), (0x2837, 0))
        for key, value in variables:
            expect("fixture variable", cart.call("Save_GetVariable", key), value)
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


def mask_crc(image, test):
    rgb = iter(image.tobytes())
    return zlib.crc32(bytes(test(r, g, b) for r, g, b in zip(rgb, rgb, rgb)))


def move_to_row10(files, *, kind=0):
    """Place one obstacle or speed pad on the original road."""
    members = pac.parse_pac(files[race_road.ARCHIVE])
    source = dict(members)[OBJECTS]
    slots = race_gimmick.decode(lz.decompress(source))
    if kind not in (0, 3, 8, 9):
        raise ValueError(f"unsupported row 10 object type {kind}")
    jet = kind == 9
    slot = "10" if jet else "1"
    original = [-23056073, 1310721, 11310159] if jet else [-25790971, 1310721, 6228956]
    expect("stock obstacle", slots[slot][0], original)
    point = [-862550, 1310721, 18882560]
    if kind in (3, 8):
        target = str(kind + 1)
        expect(f"no stock type {kind} on course 1", target in slots, False)
        slots[slot].pop(0)
        slots[target] = [point]
    else:
        slots[slot][0] = point
    changed = lz.compress(race_gimmick.encode(slots), source[0])
    edited = pac.pack_pac([(name, changed if name == OBJECTS else data) for name, data in members])
    return {**files, race_road.ARCHIVE: edited}


def check_impact_files(files, actual, *, kind=0):
    expect("only the row 10 obstacle in NitroFS", actual == move_to_row10(files, kind=kind), True)


def gauge_width(pixels):
    """All five rows of the green life gauge must agree at the measurement points."""
    widths = []
    for y in range(18, 23):
        colors = (pixels[x, y] for x in range(7, 43))
        widths.append(sum(g > max(r, b) + 80 for r, g, b in colors))
    if len(set(widths)) != 1:
        raise SystemExit(f"inconsistent life gauge rows: {widths}")
    return widths[0]


def rider_visible(pixels):
    """Count blue-dominant pixels on the rider during straight-line travel."""
    count = sum(pixels[x, y][2] > pixels[x, y][0] for x in range(123, 133) for y in range(109, 164))
    if 0 < count < 250:
        raise SystemExit(f"ambiguous rider sample: {count} blue pixels")
    return count != 0


def check_blink(samples, cooldown):
    for distance in (4, 5):
        if len(samples[distance]) < 2:
            raise SystemExit(f"too few rider samples at {distance} pixels")
    frames = samples[4] + samples[5]
    expect("visible rider", any(frames), True)
    expect("rider blink", False in frames, cooldown == 150)
    print(f"Object protection {cooldown}: rider hidden in {frames.count(False)} of {len(frames)} samples")


def rider_center(pixels):
    """Horizontal center of the blue rider pixels during the opening left turn."""
    xs = []
    for y in range(108, 158):
        for x in range(80, 176):
            r, _, b = pixels[x, y]
            if b > r + 24:
                xs.append(x)
    if not 120 <= len(xs) <= 220:
        raise SystemExit(f"ambiguous rider mask: {len(xs)} pixels")
    return sum(xs) / len(xs)


def check_steering(samples, slow):
    if len(samples) < 2:
        raise SystemExit("too few samples at two minimap pixels")
    center = median(samples)
    low, high = (123, 127) if slow else (114, 119)
    if not low <= center <= high:
        raise SystemExit(f"unexpected rider center {center:.2f}, expected {low} to {high}")
    print(f"Steering step {0.125 if slow else 1.0}: rider center {center:.2f} from {len(samples)} samples")


def check_equipment_gauge(widths, own, loaner_side=None):
    expected = 20 if own or loaner_side == 4 else 14
    for distance in (0, 4, 8):
        expect(f"equipment gauge at {distance} pixels", widths.get(distance), expected)
    print(f"Equipment: {'profile' if own else 'loaner'}, gauge {expected} pixels")


def impact_samples(damage):
    # A type 3 object's initial animation phase varies. Either radius can hit first.
    if isinstance(damage, tuple):
        return (5, 6, 7)
    # The type 8 hit slows the rider before the ordinary obstacle sampling window.
    return (4, 5, 6) if damage in (15, 30) else (8, 9, 10)


def check_impact_gauge(widths, damage, cooldown=None, start_life=70):
    # With short protection the same obstacle can hit again before the rider gets clear.
    # Each type 3 pair gives the same visible width for the two possible hits.
    widths_after_hit = {5: 13, 9: 12, 15: 10, 30: 7, (10, 8): 12, (22, 20): 9}
    expected = 12 if cooldown == 15 else widths_after_hit[damage]
    initial = 14
    if start_life == 100:
        initial, expected = 20, 19
    expect("initial life gauge", widths.get(0), initial)
    if damage in (15, 30):
        expect("life before type 8", widths.get(2), initial)
    for distance in impact_samples(damage):
        expect(f"life gauge at {distance} pixels", widths.get(distance), expected)
    print(f"Life gauge for {damage} damage per hit: {initial} -> {expected} pixels")


def elapsed(screen, *, whole=False):
    """Match the blue digits even as the screen fades after expiry."""
    crop = screen.crop((206, 1, 236 if whole else 256, 12))
    peak = crop.getextrema()[2][1]
    return mask_crc(crop, lambda r, g, b: 4 * b > 3 * peak and 3 * g > 2 * peak)


def launch_clock(screen, *, start_lines=None):
    # The white speed lines cycle through three positions over the timer.
    # Normalize only the full masks for 00:01 and 00:02. Keep adjacent samples.
    clock = elapsed(screen, whole=True)
    if clock in (0x3BF4FCC1, 0xE11D369C, 0xB3779DBD):
        digit = 0x854AFAED
    elif clock in (0x2F8CE348, 0x1A378BBE, 0x485D209F):
        digit = 0x7E6047CF
    else:
        digit = clock
    if start_lines is not None and digit in (0x854AFAED, 0x7E6047CF):
        expect("start boost lines over timer", clock != digit, start_lines)
    return digit


def travel_at(samples, before, after):
    """Bracket minimap travel between adjacent samples at a game clock transition."""
    for (first, low), (second, high) in pairwise(samples):
        if first == before and second == after:
            if not 0 <= high - low <= 2:
                raise SystemExit(f"unreliable rider samples: {low}, {high}")
            return low, high
    raise SystemExit(f"missing clock transition {before:#x} to {after:#x}")


def check_launch(original, edited):
    stock, edited_range = [travel_at(run, 0x854AFAED, 0x7E6047CF) for run in (original, edited)]
    if not 0 < stock[0] <= stock[1] < edited_range[0]:
        raise SystemExit(f"no clear lead at two seconds: {stock}, {edited_range}")
    print(f"Minimap travel at 2 s: stock {stock}, edited {edited_range}")


def check_boost_travel(original, edited):
    # The first full second of launch can include an A-only input phase.
    ranges = []
    digits = []
    for run in (original, edited):
        travel_at(run, 0x854AFAED, 0x7E6047CF)
        digits.append(run[-1][0])
        if digits[-1] == 0x7E6047CF:
            raise SystemExit("missing third second")
        ranges.append(travel_at(run, 0x7E6047CF, digits[-1]))
    expect("clock after two seconds", digits[0], digits[1])
    if not 0 < ranges[0][0] <= ranges[0][1] < ranges[1][0]:
        raise SystemExit(f"no clear boost lead at three seconds: {ranges}")
    print(f"Minimap travel at 3 s: {ranges}, clock {digits[0]:#x}")


def check_travel(original, edited, *, jet=False, slow_road=False):
    # Use the game timer. Sampling frequency depends on the host.
    start = [travel_at(run, 0x854AFAED, 0x7E6047CF) for run in (original, edited)]
    end = [travel_at(run, 0xEFBAC4E4, 0x6C96FF7D) for run in (original, edited)]
    if slow_road:
        # The slow road starts at the grid. A late obstacle alone must not pass this check.
        if not 0 < start[1][0] <= start[1][1] < start[0][0]:
            raise SystemExit(f"no clear slowdown at two seconds: {start}")
    elif max(low for low, _ in start) > min(high for _, high in start):
        raise SystemExit(f"riders already differ at two seconds: {start}")
    slower, faster = (1, 0) if jet or slow_road else (0, 1)
    if end[slower][1] >= end[faster][0]:
        raise SystemExit(f"no clear lead at eight seconds: {end}")
    print(f"Original and edited minimap travel at 2 s: {start}, at 8 s: {end}")


def check_limit(screen, seconds):
    orange = mask_crc(screen.crop((206, 15, 256, 26)), lambda r, g, b: r >= 190 and g >= 90 and b < 40)
    expect("time limit", orange, {180: 0x6B848569, 7: 0x1DAB28F5}[seconds])


def verify_save(link, data, expected, *, profile_side=None):
    """Load the field save in a fresh linked ARM instance with cartridge transfers intercepted."""
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        expect("cartridge length", len(data), len(cart.backup))
        cart.backup[:] = data
        if profile_side is not None:
            # Neither the loaner nor an unchanged RAM buffer may pass as a loaded profile.
            cart.cpu.mem_write(cart.profile + 0x2E, bytes(38))
            cart.call("Save_SetVariable", 0x2737, 1)
        cart.call("Save_SetVariable", KEY, 123)
        expect("load after race", cart.call("Save_Load"), 1)
        expect("normal load", cart.word(cart.addr["gSaveLoadState"]), 1)
        expect("field save reads", cart.transfers, [
            ("read", DIRECTORIES[0], DIR_SIZE), ("read", DIRECTORIES[1], DIR_SIZE),
            ("read", PROFILES[1], PROFILE_SIZE), ("read", STORIES[0], STORY_SIZE),
        ])
        expect("saved map", cart.cpu.mem_read(cart.story + 4, 14), b"data/hom01.ws\0")
        for key in (1, 0x2837, 0x2838):
            expect(f"field variable {key:#x}", cart.call("Save_GetVariable", key), 1)
        expect("saved victory variable", cart.call("Save_GetVariable", KEY), expected)
        if profile_side is not None:
            expect("saved loaner flag", cart.call("Save_GetVariable", 0x2737), 0)
            expect("saved runner parts", bytes(cart.cpu.mem_read(cart.profile + 0x2E, 38)), runner_parts(profile_side))


def caption_matches(screen, page):
    """Match the text and shadow indices from ARM, excluding the animated prompt."""
    if callable(page):
        return page(screen)
    left, top, right, bottom = 6, 136, 208, 184
    colors = {(251, 251, 251): 15, (0, 0, 0): 8}
    pixels, indices = screen.load(), page.load()
    return all(colors.get(pixels[x, y], 0) == indices[x, y - top]
               for y in range(top, bottom) for x in range(left, right))


def hint_caption(pages):
    """Keep the entire hint inside the area checked by caption_matches."""
    if len(pages) != 1:
        raise SystemExit("use a single page for the melonDS hint check")
    page = caption_image(pages[0])
    bounds = page.getbbox()
    if not bounds or bounds[0] < 6 or bounds[2] > 208 or bounds[3] > 48:
        raise SystemExit("hint must have visible text within the checked caption area")
    return page


def at_save_point(screen):
    """Allow a few frames of walking variance around the pink player marker."""
    if zlib.crc32(screen.crop((153, 11, 245, 48)).tobytes()) != 0x76C170F0:
        return False
    pixels = screen.load()
    return any(all(pixels[x + dx, y + dy] == (251, 65, 227) for dx in (0, 1) for dy in (0, 1))
               for x in range(176, 186) for y in range(60, 69))


# The two home saves share the menu layout and radar. Their text depends on the firmware.
REPLIES = {
    "EN": {52: 0xFF578240, 120: 0x77B3FCF5, 149: 0xD63D0CC1},
    "SP": {52: 0x1759D078, 149: 0x23018DDC},
}


WEST_LINES = {103: 0x82F5690E, 278: 0x3DF5F0CF}


def tap(user, hwnd, duration=0.13):
    # The bottom screen ends at the bottom of the unscaled client area.
    rect = (ct.c_long * 4)()
    if not user.GetClientRect(hwnd, ct.byref(rect)):
        raise ct.WinError(ct.get_last_error())
    point = WIDTH // 2 | ((rect[3] - HEIGHT // 2) << 16)

    def send(message, buttons):
        if not user.PostMessageW(hwnd, message, buttons, point):
            raise ct.WinError(ct.get_last_error())

    send(0x200, 0)  # WM_MOUSEMOVE
    send(0x201, 1)  # WM_LBUTTONDOWN
    try:
        time.sleep(duration)
    finally:
        send(0x202, 0)  # WM_LBUTTONUP


def play(root, course, moved, seconds, finish, *, survival=False, save=False, resume=False, reply=None, nearby=False,
         followup=None, followup_caption=None, answer=None,
         language="EN", west=103, confirm_caption=None, compare_patch=False, samples=None, caption=None,
         impact_damage=None, object_cooldown=None, start_life=70, own=None, slow=None, launch=False, boost=False, jet=False,
         loaner_side=None, hands_free=None, slow_road=False, prompt_frames=None, start_lines=None, caption_wait=None):
    outline, start_x = ROADS[course]
    phase, last = "Continue", 0
    prompt_start = None
    wait_start = None
    timed_run = launch or (compare_patch and samples is not None)
    left = right = 0
    distance = 0
    stop_at = 36 if finish is False else 16
    widths = {}
    centers = []
    visibility = {4: [], 5: []}
    if own is not None and seconds == 7:
        # Release A after the last patch sample, even with a slower armored frame.
        stop_at = 12
    if impact_damage:
        distances = (0, 2) if impact_damage in (15, 30) else (0,)
        distances += impact_samples(impact_damage)
        stop_at = distances[-1]
    elif samples is not None:
        stop_at = 32
    if language == "SP":
        menu, title = 0x88E3EAAE, 0xC0D37F4E
        notices = {0xC68BB9B0, 0x2A06D983, 0x37BBE199}
    else:
        menu, title = STEPS[0][2], 0x515D3645
        notices = {step[2] for step in STEPS[1:4]}
    replies = REPLIES[language]

    def inspect(user, hwnd, image):
        nonlocal phase, last, left, right, distance, prompt_start, wait_start
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        def advance(delay, button="A"):
            nonlocal last
            time.sleep(delay)
            press(user, hwnd, button, 0.13)
            last = time.monotonic()

        if phase == "Continue":
            if crc(STEPS[0][1]) == menu:
                advance(1.5)
                phase = "Story"
        elif phase == "Story":
            if crc(NOTICE) in notices:
                advance(0.7)
            elif crc(STORY) == STEPS[4][2] and crc((55, 197, 196, 211)) == title:
                advance(2.0 if timed_run else 1.5)
                phase = "resume hom01" if resume else "Crash Town"
        elif phase == "Crash Town":
            if (timed_run and time.monotonic() - last > 3 and crc(STORY) == STEPS[4][2]
                    and crc((55, 197, 196, 211)) == title):
                advance(0)
            elif crc((0, 0, WIDTH, 110)) == 0x43F0B934:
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
                if seconds:
                    check_limit(screen, seconds)
                key, scan = KEYS["A"]
                if hands_free:
                    press(user, hwnd, "A", 0.13)
                elif not user.PostMessageW(hwnd, 0x100, key, (scan << 16) | 1):
                    raise ct.WinError(ct.get_last_error())
                if boost and not user.PostMessageW(hwnd, 0x100, 82, (0x13 << 16) | 1):  # Hold R alongside A.
                    raise ct.WinError(ct.get_last_error())
                if slow is not None:
                    key, scan = KEYS["Left"]
                    if not user.PostMessageW(hwnd, 0x100, key, (scan << 16) | 1):
                        raise ct.WinError(ct.get_last_error())
                phase = "driving"
        elif phase == "driving" and finish and distance >= 30 and crc(MAP) != outline:
            key, scan = KEYS["A"]
            if not user.PostMessageW(hwnd, 0x101, key, (scan << 16) | 0xC0000001):
                raise ct.WinError(ct.get_last_error())
            phase = "Toru after finish"
        elif phase == "Toru after finish":
            if crc((6, 136, 188, 183)) == 0x4EA731D8:
                advance(0.5)
                phase = "West"
        elif phase == "West":
            # Both outcomes reach the same next day. Check the actual line before advancing.
            line = crc((6, 136, 188, 183))
            if line in WEST_LINES.values():
                expect("West after the race", line, WEST_LINES[west])
                advance(0.5)
                phase = "next day"
        elif phase == "eight seconds":
            if crc(MAP) == outline and elapsed(screen, whole=True) == 0x6C96FF7D:
                check_limit(screen, 180)
                return distance
        elif phase == "survival":
            if elapsed(screen) == 0xAAD981B8:
                phase = "Toru after finish"
        elif phase == "timeout":
            # 00:07:00 on the upper clock and the pink expiry message.
            if elapsed(screen) == 0xAAD981B8 and mask_crc(
                screen.crop((38, 70, 224, 124)),
                lambda r, g, b: b >= 35 and b * 10 > g * 11 and r * 10 > g * 11,
            ) == 0x7549EDA5:
                phase = "Toru after timeout"
        elif phase == "Toru after timeout":
            # The next day is common to both outcomes. Require loss line 104 first.
            if crc((6, 136, 188, 183)) == 0xA47041FB:
                advance(0.5)
                phase = "next day"
        elif phase == "next day":
            if crc((6, 136, 188, 183)) == 0xA2EF45B5:
                if not save:
                    return distance
                advance(0.5)
                phase = "hom01"
            elif time.monotonic() - last > 0.8:
                advance(0.1)
        elif phase == "hom01":
            if crc((153, 11, 245, 97)) == 0x5630B6FD:
                time.sleep(0.5)
                press(user, hwnd, "Down", 20 / 60)
                time.sleep(0.3)
                press(user, hwnd, "Left", 30 / 60)
                advance(0.5)
                phase = "Save"
            elif time.monotonic() - last > 1.0:
                advance(0.1)
        elif phase == "Save":
            if crc((53, 198, 200, 209)) == 0xA3D6FE70 and crc(YES) == 0x9DE305A1:
                advance(0.5)
                phase = "Data saved"
        elif phase == "Data saved":
            if crc((10, 138, 72, 148)) == 0x1A7FC47A:
                time.sleep(1.0)
                return distance
        elif phase == "resume hom01":
            if (crc((153, 11, 245, 48)) == 0x76C170F0 if nearby else at_save_point(screen)):
                if reply is None:
                    return True
                time.sleep(0.6)
                press(user, hwnd, "Right", 0.7 if nearby else 1.6)
                advance(0.75)
                phase = "Klaus menu" if answer is not None else "Klaus"
        elif phase == "Klaus menu":
            if language == "SP":
                ready = crc(YES) == 0x5AA01A80 and crc((43, 198, 193, 210)) == 0x24DE1580
            else:
                ready = crc(YES) == 0x9DE305A1
            if ready:
                time.sleep(0.6)
                if answer == 1:
                    press(user, hwnd, "Down", 0.1)
                    time.sleep(0.4)
                press(user, hwnd, "B" if answer == 10 else "A", 0.13)
                phase = "Klaus"
        elif phase == "Klaus":
            if caption is None:
                line = crc((6, 136, 188, 183))
                if line not in replies.values():
                    return None
                expect("Klaus after Continue", line, replies[reply])
            if caption_wait is not None and wait_start is None:
                if caption_matches(screen, caption_wait[0]):
                    wait_start = time.monotonic()
                elif caption_matches(screen, caption):
                    raise SystemExit("missed the first glyph before the pause")
                return None
            if caption is None or caption_matches(screen, caption):
                if caption_wait is not None:
                    pause = time.monotonic() - wait_start
                    print(f"Klaus first to second glyph: {pause:.2f} s", flush=True)
                    # Allow for screen polling and slower hosts. ARM checks the exact count.
                    if not (0.2 <= pause < 3 if caption_wait[1] else pause >= 4):
                        raise SystemExit("unexpected pause between glyphs")
                if prompt_frames is not None:
                    # Sample the separate animation only after the text has settled.
                    if prompt_start is None:
                        prompt_start = time.monotonic()
                    duration = time.monotonic() - prompt_start
                    if duration >= 0.6:
                        prompt_frames.add(crc((208, 136, 256, 192)))
                    if duration < 3:
                        return None
                if not confirm_caption:
                    return True
                if confirm_caption in ("b", "b-then-a"):
                    advance(0.6, "B")
                elif confirm_caption == "button":
                    advance(0.6)
                else:
                    time.sleep(0.6)
                    tap(user, hwnd)
                    last = time.monotonic()
                phase = "hold Klaus" if confirm_caption in ("buttons-only", "hold", "b-then-a") else "return from Klaus"
                if followup is not None:
                    phase = "Klaus follow-up"
        elif phase == "Klaus follow-up":
            line = crc((6, 136, 188, 183))
            if line == replies[reply]:
                return None  # The first line can persist after confirmation.
            if followup_caption is not None:
                if not caption_matches(screen, followup_caption):
                    return None
            else:
                if line not in replies.values():
                    return None
                expect("second Klaus line", line, replies[followup])
            advance(0.6)
            phase = "return from Klaus"
        elif phase == "hold Klaus":
            ignored = "B" if confirm_caption == "b-then-a" else "touch"
            expect(f"Klaus after ignored {ignored}", crc((6, 136, 188, 183)), replies[reply])
            if time.monotonic() - last >= 1.5:
                if confirm_caption == "hold":
                    tap(user, hwnd, 2.0)
                else:
                    advance(0)
                phase = "return from Klaus"
        elif phase == "return from Klaus":
            if crc((153, 11, 245, 97)) == 0x68CB5AD6 and crc((6, 136, 188, 183)) == 0x8106278A:
                return True
        elif crc(MAP) == outline:
            pixels = screen.load()
            x = rider(pixels)
            if x is None:
                return None
            travel = start_x - x
            if slow is not None:
                if travel == 2:
                    expect("life before contact", gauge_width(pixels), 14)
                    centers.append(rider_center(pixels))
                if travel > 2:
                    check_steering(centers, slow)
                    return travel
                return None
            if launch:
                clock = launch_clock(screen, start_lines=start_lines)
                samples.append((clock, travel))
                if jet or slow_road:
                    if clock == 0x6C96FF7D:
                        expect("life at eight seconds", gauge_width(pixels), 14)
                        return travel
                elif boost:
                    if len(samples) >= 3 and samples[-3][0] == 0x7E6047CF != clock and samples[-2][0] == clock:
                        expect("life at three seconds", gauge_width(pixels), 14)
                        return travel
                elif clock == 0x7E6047CF:
                    expect("life at two seconds", gauge_width(pixels), 14)
                    if hands_free is not None:
                        low, high = travel_at(samples, 0x854AFAED, 0x7E6047CF)
                        if hands_free == "stock":
                            expect("no throttle", (low, high), (0, 0))
                        else:
                            expect("automatic throttle", low > 0, True)
                    return travel
                return None
            if object_cooldown and travel in visibility:
                visibility[travel].append(rider_visible(pixels))
            if own is not None and travel in (0, 4, 8) and travel not in widths:
                widths[travel] = gauge_width(pixels)
            if impact_damage and travel in distances and travel not in widths:
                widths[travel] = gauge_width(pixels)
            if course == 1:
                if samples is not None:
                    samples.append((elapsed(screen, whole=True), travel))
                # Both patch edits keep the original row. Sample both lanes at the
                # same distance, unlike the earlier patch on the widened road.
                left_window = (6, 12) if compare_patch else (1, 4)
                if left_window[0] <= travel <= left_window[1]:
                    left = max(left, dark_pixels(pixels, 0))
                if 6 <= travel <= 12:
                    right = max(right, dark_pixels(pixels, 155))
            if finish:
                distance = max(distance, travel)
                if distance >= 36:
                    raise SystemExit("rider passed the expected finish")
            elif travel >= stop_at:
                key, scan = KEYS["A"]
                if not user.PostMessageW(hwnd, 0x101, key, (scan << 16) | 0xC0000001):
                    raise ct.WinError(ct.get_last_error())
                if not seconds:
                    return travel
                distance = travel
                phase = "survival" if survival else "timeout" if seconds == 7 else "eight seconds"

    timeout = 210 if save else 150 if finish or seconds == 7 else 110
    travel = run_window(root, timeout, inspect, poll_ms=40 if slow is not None or launch else 120)
    if travel is None:
        raise SystemExit(f"timeout waiting for {phase} on course {course}")
    if resume:
        return
    if slow is not None or launch:
        return travel, left, right
    if own is not None:
        check_equipment_gauge(widths, own, loaner_side)
    if impact_damage:
        check_impact_gauge(widths, impact_damage, object_cooldown, start_life)
        if object_cooldown:
            check_blink(visibility, object_cooldown)
    elif course == 1 and (left > 120, right > 120) != (moved, not moved):
        raise SystemExit(f"unexpected surface patch for moved={moved}: left {left}, right {right}")
    return travel, left, right


def check(emulator, link, rom, course, moved=False, seconds=None, finish=None, *,
          survival=False, saved_value=None, reply_rom=None, home_value=None, language="EN", west=103, confirm_caption=None,
          followup=None, followup_caption=None, answer=None,
          compare_patch=False, samples=None, caption=None, impact_damage=None, object_cooldown=None, start_life=70, own=None,
          slow=None, launch=False, boost=False, jet=False, loaner_side=None, hands_free=None,
          slow_road=False, prompt_frames=None, start_lines=None, caption_wait=None, player_name=None):
    with tempfile.TemporaryDirectory(prefix="byyp-race-") as tmp:
        root = Path(tmp)
        shutil.copyfile(emulator, root / "melonDS.exe")
        shutil.copyfile(rom, root / "test.nds")
        (root / "melonDS.toml").write_text(
            "LimitFPS = true\n[Instance0]\n[Instance0.Keyboard]\nA = 88\nB = 90\nRight = 68\nDown = 83\nLeft = 74\nR = 82\n"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index(language)}\n", encoding="ascii",
        )
        save_data = start(link, home_value=home_value, language=FIRMWARE.index(language),
                          armor=own is not None and loaner_side is None, boost=boost, jet=jet,
                          unarmored=loaner_side is not None, player_name=player_name)
        (root / "test.sav").write_bytes(save_data)
        if home_value is not None:
            reply = 149 if home_value == VALUE and followup is None else 52
            if answer is not None:
                reply = HOME.first if caption is not None else 120 if answer == 0 else HOME.original
            play(root, course, moved, seconds, finish, resume=True, reply=reply, nearby=True, answer=answer,
                 language=language, confirm_caption=confirm_caption, caption=caption, followup=followup,
                 followup_caption=followup_caption, prompt_frames=prompt_frames, caption_wait=caption_wait)
            result = f", then {followup}" if followup is not None else ""
            if answer is not None:
                result += f" after choice {answer}"
            if confirm_caption:
                result += f" and return to map ({confirm_caption})"
            print(f"{link} melonDS OK: prepared {language} hom01 save, variable 79 = {home_value:#x}, "
                  f"Klaus line {reply}{result}", flush=True)
            return
        save = saved_value is not None
        travel, left, right = play(root, course, moved, seconds, finish, survival=survival, save=save, west=west,
                                   compare_patch=compare_patch, samples=samples, impact_damage=impact_damage,
                                   object_cooldown=object_cooldown, start_life=start_life, own=own, slow=slow,
                                   launch=launch, boost=boost, jet=jet, loaner_side=loaner_side, hands_free=hands_free,
                                   slow_road=slow_road, start_lines=start_lines)
        if save:
            profile_side = 0 if loaner_side is not None else 6 if own is not None else None
            verify_save(link, (root / "test.sav").read_bytes(), saved_value, profile_side=profile_side)
            reply = None
            if reply_rom is not None:
                # Resume both saves on the same ROM, including the control won without the write.
                shutil.copyfile(reply_rom, root / "test.nds")
                reply = 120 if saved_value == VALUE else 52
            play(root, course, moved, seconds, finish, resume=True, reply=reply)
    patch = f", patch pixels left {left}, right {right}" if course == 1 and slow is None and not launch else ""
    if survival:
        patch += f", 7 s survival, Toru and West victory line {west} and next day"
    elif finish:
        patch += f", Toru and West victory line {west} and next day"
    elif seconds:
        patch += ", 7 s timeout, loss dialogue and next day" if seconds == 7 else ", 180 s limit, still racing at 8 s"
    if save:
        patch += f", saved variable 79 = {saved_value:#x}, Continue at hom01 save point"
        if own is not None:
            patch += f", {'profile' if own else 'loaner'} gauge, saved profile parts and cleared loaner flag"
        if reply is not None:
            patch += f", Klaus line {reply}"
    print(f"{link} melonDS OK: Toru, course {course}, rider advanced {travel} pixels{patch}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("link", type=Path)
    edits = parser.add_mutually_exclusive_group()
    parser.add_argument("--short-finish", action="store_true", help="win with --loaner-side, save and resume at home")
    edits.add_argument("--hands-free", choices=("stock", "auto"), help="leave A released after the starting line")
    edits.add_argument("--loaner-side", type=int, choices=(0, 4), help="drive with Toru's stock or armored loaner")
    edits.add_argument("--loaner-save-rom", type=Path, help="save after seven seconds with the loaner and resume")
    edits.add_argument("--equipment-save-rom", type=Path, help="save after seven seconds with profile parts and resume")
    edits.add_argument("--equipment-rom", type=Path, help="compare the loaner with a saved armored runner")
    edits.add_argument("--type3-rom", type=Path, help="drive into a type 3 object on row 10")
    parser.add_argument("--type3", choices=("stock", "edited"), help="expect 10/8 or 22/20 damage with --type3-rom")
    edits.add_argument("--type8-rom", type=Path, help="drive into a type 8 object on row 10")
    parser.add_argument("--type8-damage", type=int, choices=(15, 30), help="expected damage for --type8-rom")
    edits.add_argument("--impact-rom", type=Path, help="drive into the relocated type 0 object on row 10")
    parser.add_argument("--start-life", type=int, choices=(70, 100), help="expected initial life for --impact-rom")
    parser.add_argument("--object-cooldown", type=int, choices=(15, 150), help="check rider blink with --impact-rom")
    parser.add_argument("--impact-damage", type=int, choices=(5, 9), help="expected damage for --impact-rom")
    edits.add_argument("--jet-roms", nargs=2, type=Path, metavar=("STOCK", "DISABLED"),
                       help="compare Turbo Jet I on a row 10 speed pad with the profile equipment script")
    edits.add_argument("--boost-roms", nargs=2, type=Path, metavar=("STOCK", "EDITED"),
                       help="compare Booster I with the profile equipment script in both ROMs")
    edits.add_argument("--slow-road-link", type=Path, help="compare a slow road with the original opening straight")
    edits.add_argument("--surface-link", type=Path, help="compare a boost on the first road with the original start")
    edits.add_argument("--start-boost-link", type=Path, help="compare a short start boost with the 360-tick link")
    edits.add_argument("--acceleration-link", type=Path, help="compare launch acceleration with the same course and NitroFS")
    edits.add_argument("--capacity-link", type=Path, help="compare Beta Frame I load capacities 60 and 100")
    edits.add_argument("--steering-link", type=Path, help="compare stock and slower Beta Frame I steering")
    edits.add_argument("--speed-link", type=Path, help="compare full patch speed on the same road")
    edits.add_argument("--clear-rom", type=Path, help="compare center-line travel with the patch farther left")
    edits.add_argument("--patch-rom", type=Path, help="compare a mirrored patch on the original course 1 road")
    edits.add_argument("--road-rom", type=Path, help="also drive with the widened road and relocated object")
    edits.add_argument("--course-rom", type=Path, help="also drive with the crs01 selector set to course 2")
    edits.add_argument("--limit-rom", type=Path, help="compare 180 seconds with a seven-second timeout")
    edits.add_argument("--finish-link", type=Path, help="compare the original straight with a row 120 finish")
    edits.add_argument("--west-rom", type=Path, help="compare West's original and new lines with a row 120 finish")
    edits.add_argument("--victory-rom", type=Path, help="compare saves after two row 120 wins, with and without a write")
    edits.add_argument("--confirm-caption", nargs="?", const="button",
                       choices=("button", "b", "b-then-a", "tap", "buttons-only", "hold"),
                       help="dismiss Klaus's line with A, B, A after an ignored B, a tap, or A or a hold after an ignored tap")
    edits.add_argument("--choice-rom", type=Path, help="ask Klaus for a hint, decline it or cancel")
    edits.add_argument("--followup-rom", type=Path, help="check a conditional second line and return to the map")
    edits.add_argument("--paced-rom", type=Path, help="check the English speed prefix example and return to the map")
    edits.add_argument("--new-rom", type=Path, help="check the new Klaus line with two prepared home saves")
    edits.add_argument("--reply-rom", type=Path, help="check the two Klaus replies after Save and Continue")
    edits.add_argument("--loss-rom", type=Path, help="save after losing with the same write and a seven-second timer")
    parser.add_argument("--table", type=Path, help="check the first added hom01 line with --choice-rom or --followup-rom")
    parser.add_argument("--language", choices=REPLIES, default="EN", help="firmware language for --new-rom or --table")
    args = parser.parse_args()
    if args.short_finish and args.loaner_side is None:
        parser.error("--short-finish requires --loaner-side")
    if args.start_life and (not args.impact_rom or args.object_cooldown or args.impact_damage == 9):
        parser.error("--start-life requires --impact-rom with stock damage and protection")
    if args.object_cooldown and not args.impact_rom:
        parser.error("--object-cooldown requires --impact-rom")
    if args.object_cooldown and args.impact_damage == 9:
        parser.error("--object-cooldown uses the original five points of damage")
    if args.type3 and not args.type3_rom:
        parser.error("--type3 requires --type3-rom")
    if args.type8_damage and not args.type8_rom:
        parser.error("--type8-damage requires --type8-rom")
    if args.impact_damage and not args.impact_rom:
        parser.error("--impact-damage requires --impact-rom")
    if args.table and not (args.choice_rom or args.followup_rom):
        parser.error("--table requires --choice-rom or --followup-rom")
    if args.language != "EN" and not (args.new_rom or args.table):
        parser.error("--language SP requires --new-rom or a translated --table")
    base = args.link / "yugioh2011_eur.nds"
    if args.hands_free:
        check(args.emulator, args.link, base, 1, samples=[], launch=True, hands_free=args.hands_free)
        return
    if args.confirm_caption:
        check(args.emulator, args.link, base, 1, home_value=0, confirm_caption=args.confirm_caption)
        return
    if args.loaner_side is not None:
        # Keep the profile unarmored so bypassing the loaner cannot yield the edited gauge.
        win = {"seconds": 180, "finish": True, "saved_value": 0} if args.short_finish else {}
        check(args.emulator, args.link, base, 1, own=False, loaner_side=args.loaner_side, **win)
        return
    files = pac.nitrofs_files(base.read_bytes())
    if args.start_boost_link:
        long = args.start_boost_link
        expect("unchanged NitroFS", pac.nitrofs_files((long / base.name).read_bytes()) == files, True)
        for link, lines in ((args.link, False), (long, True)):
            samples = []
            check(args.emulator, link, link / base.name, 1, samples=samples, launch=True, start_lines=lines)
            travel = travel_at(samples, 0x854AFAED, 0x7E6047CF)
            expect("moving at two seconds", travel[0] > 0, True)
            print(f"{link} OK: speed lines {lines} at 1 and 2 s, minimap travel {travel}", flush=True)
        return
    if args.slow_road_link:
        edited = args.slow_road_link / base.name
        expect("unchanged NitroFS", pac.nitrofs_files(edited.read_bytes()) == files, True)
        runs = ([], [])
        for link, samples in zip((args.link, args.slow_road_link), runs, strict=True):
            check(args.emulator, link, link / base.name, 1, samples=samples, launch=True, slow_road=True)
        check_travel(*runs, slow_road=True)
        return
    if args.jet_roms:
        runs = ([], [])
        moved = move_to_row10(files, kind=9)
        for rom, samples in zip(args.jet_roms, runs, strict=True):
            own_equipment(moved, rom.read_bytes())
            check(args.emulator, args.link, rom, 1, samples=samples, launch=True, jet=True)
        check_travel(*runs, jet=True)
        return
    if args.boost_roms:
        runs = ([], [])
        for rom, samples in zip(args.boost_roms, runs, strict=True):
            own_equipment(files, rom.read_bytes())
            check(args.emulator, args.link, rom, 1, samples=samples, launch=True, boost=True)
        check_boost_travel(*runs)
        return
    if args.loaner_save_rom or args.equipment_save_rom:
        timed = change_race(files, args.loaner_save_rom.read_bytes() if args.loaner_save_rom else None, timer=True)
        if args.equipment_save_rom:
            own_equipment(timed, args.equipment_save_rom.read_bytes())
        check(args.emulator, args.link, args.equipment_save_rom or args.loaner_save_rom, 1, seconds=7,
              saved_value=0, own=args.equipment_save_rom is not None)
        return
    if args.equipment_rom:
        own_equipment(files, args.equipment_rom.read_bytes())
        check(args.emulator, args.link, base, 1, own=False)
        check(args.emulator, args.link, args.equipment_rom, 1, own=True)
        return
    if args.type3_rom:
        check_impact_files(files, pac.nitrofs_files(args.type3_rom.read_bytes()), kind=3)
        damage = (22, 20) if args.type3 == "edited" else (10, 8)
        check(args.emulator, args.link, args.type3_rom, 1, impact_damage=damage)
        return
    if args.type8_rom:
        check_impact_files(files, pac.nitrofs_files(args.type8_rom.read_bytes()), kind=8)
        check(args.emulator, args.link, args.type8_rom, 1, impact_damage=args.type8_damage or 30)
        return
    if args.impact_rom:
        check_impact_files(files, pac.nitrofs_files(args.impact_rom.read_bytes()))
        check(args.emulator, args.link, args.impact_rom, 1, impact_damage=args.impact_damage or 5,
              object_cooldown=args.object_cooldown, start_life=args.start_life or 70)
        return
    if args.steering_link:
        edited = args.steering_link / base.name
        expect("unchanged NitroFS", pac.nitrofs_files(edited.read_bytes()) == files, True)
        check(args.emulator, args.link, base, 1, slow=False)
        check(args.emulator, args.steering_link, edited, 1, slow=True)
        return
    link = args.surface_link or args.acceleration_link or args.capacity_link or args.speed_link
    if link:
        edited = link / base.name
        expect("unchanged NitroFS", pac.nitrofs_files(edited.read_bytes()) == files, True)
        original_run, edited_run = [], []
        launch = args.speed_link is None
        check(args.emulator, args.link, base, 1, compare_patch=True, samples=original_run, launch=launch)
        check(args.emulator, link, edited, 1, compare_patch=True, samples=edited_run, launch=launch)
        if launch:
            check_launch(original_run, edited_run)
        else:
            check_travel(original_run, edited_run)
        return
    if args.patch_rom or args.clear_rom:
        edited = args.clear_rom or args.patch_rom
        target = CLEAR if args.clear_rom else MIRRORED
        check_patch(files, pac.nitrofs_files(edited.read_bytes()), target)
        original_run, edited_run = ([], []) if args.clear_rom else (None, None)
        check(args.emulator, args.link, base, 1, compare_patch=True, samples=original_run)
        check(args.emulator, args.link, edited, 1, moved=True, compare_patch=True, samples=edited_run)
        if args.clear_rom:
            check_travel(original_run, edited_run)
        return
    # The row 10 example needs the wider road. Reject a partial edit
    # before the game reaches OS_Terminate during construction.
    if args.road_rom:
        archive = race_road.ARCHIVE
        _, road = make_edits(files[archive])
        actual = pac.nitrofs_files(args.road_rom.read_bytes())
        expect("combined road and object edit", actual == {**files, archive: road}, True)
    elif args.course_rom:
        change_race(files, args.course_rom.read_bytes())
    elif args.limit_rom:
        change_race(files, args.limit_rom.read_bytes(), timer=True)
    if args.west_rom:
        new_reply(WEST, files, args.west_rom.read_bytes())
        check(args.emulator, args.link, base, 1, seconds=180, finish=True)
        check(args.emulator, args.link, args.west_rom, 1, seconds=180, finish=True, west=WEST.first)
        return
    if args.choice_rom:
        try:
            changed = home_choice(files, args.choice_rom.read_bytes(), args.table)
        except (ValueError, OSError) as error:
            parser.error(str(error))
        hint = None
        if args.table:
            lang = {"EN": "e", "SP": "s"}[args.language]
            story = HomeChoice(args.link, changed, message=HOME.first, caption_language=lang)
            story.story_requests(HOME.stem, False)
            hint = hint_caption(story.pages[lang])
        for answer in (0, 1, 10):
            check(args.emulator, args.link, args.choice_rom, 1, home_value=0, confirm_caption="button",
                  answer=answer, language=args.language, caption=hint if answer == 0 else None)
        return
    if args.followup_rom:
        try:
            changed = home_followup(files, args.followup_rom.read_bytes(), args.table)
        except (ValueError, OSError) as error:
            parser.error(str(error))
        line, page = 120, None
        if args.table:
            lang = {"EN": "e", "SP": "s"}[args.language]
            line = HOME.first
            story = Home(args.link, changed, message=line, followup=True, followup_language=lang)
            story.story_requests(HOME.stem, False)
            page = hint_caption(story.pages[lang])
        for value in (0, VALUE):
            check(args.emulator, args.link, args.followup_rom, 1, home_value=value, confirm_caption="button",
                  language=args.language, followup=line if value == VALUE else None,
                  followup_caption=page if value == VALUE else None)
        return
    if args.paced_rom:
        paced = replace(HOME, example=HOME.example.replace("Great win!", r"\sp02Great win!"))
        new_reply(paced, files, args.paced_rom.read_bytes())
        for value in (0, VALUE):
            check(args.emulator, args.link, args.paced_rom, 1, home_value=value, confirm_caption="tap")
        return
    if args.new_rom:
        new_reply(HOME, files, args.new_rom.read_bytes())
        for value in (0, VALUE):
            check(args.emulator, args.link, args.new_rom, 1, home_value=value, language=args.language)
        return
    if args.reply_rom:
        home_reply(files, args.reply_rom.read_bytes())
        for rom, value in ((base, 0), (args.reply_rom, VALUE)):
            check(args.emulator, args.link, rom, 1, seconds=180, finish=True, saved_value=value, reply_rom=args.reply_rom)
        return
    if args.victory_rom:
        victory_write(files, args.victory_rom.read_bytes())
        check(args.emulator, args.link, base, 1, seconds=180, finish=True, saved_value=0)
        check(args.emulator, args.link, args.victory_rom, 1, seconds=180, finish=True, saved_value=VALUE)
        return
    if args.loss_rom:
        victory_write(change_race(files, timer=True), args.loss_rom.read_bytes())
        check(args.emulator, args.link, args.loss_rom, 1, seconds=7, saved_value=0)
        return
    if args.finish_link:
        modified = args.finish_link / "yugioh2011_eur.nds"
        expect("unchanged race files", pac.nitrofs_files(modified.read_bytes()) == files, True)
        check(args.emulator, args.link, base, 1, finish=False)
        check(args.emulator, args.finish_link, modified, 1, seconds=180, finish=True)
        return
    check(args.emulator, args.link, base, 1, seconds=180 if args.limit_rom else None)
    if args.limit_rom:
        check(args.emulator, args.link, args.limit_rom, 1, seconds=7)
    if args.road_rom:
        check(args.emulator, args.link, args.road_rom, 1, moved=True)
    if args.course_rom:
        check(args.emulator, args.link, args.course_rom, 2)


if __name__ == "__main__":
    main()
