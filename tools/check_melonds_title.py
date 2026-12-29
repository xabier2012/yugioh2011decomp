#!/usr/bin/env python3
"""Check BYYP title pixels in a private Windows desktop with standalone melonDS 1.1."""

import argparse
import ctypes as ct
import os
import shutil
import struct
import subprocess
import tempfile
import time
import uuid
from contextlib import contextmanager
from ctypes import wintypes as wt
from pathlib import Path

import ncer
import nscr
import pac
from PIL import ImageGrab

# Firmware language order differs from the profile language order in overlay 31.
FIRMWARE = ("j", "EN", "FR", "GE", "IT", "SP")
WIDTH, HEIGHT = 256, 192
# Compare the whole lower band, including every shadow in the tested layouts.
FIRST_ROW = 48
SHADOW = 1 << 15


def object_pixels(tiles, colors, tile_base, attrs):
    """Expand one normal 8-bit OBJ in 1D mode with a 128-byte character boundary."""
    a, b, c = attrs
    if a & 0xF00 or not a & ncer.COLOR_256:
        raise ValueError("expected a visible non-affine opaque 256-color object")
    width, height = ncer.DIMENSIONS[a >> 14][b >> 14]
    start = ((c & 1023) - tile_base) * 128
    if start < 0 or start + width * height > len(tiles):
        raise ValueError("title object outside its tile sheet")
    for offset in range(width * height):
        index = tiles[start + offset]
        if not index:
            continue
        tile, pos = divmod(offset, 64)
        x = tile % (width // 8) * 8 + pos % 8
        y = tile // (width // 8) * 8 + pos // 8
        x = (b + (width - 1 - x if b & 0x1000 else x)) & 511
        y = (a + (height - 1 - y if b & 0x2000 else y)) & 255
        if x < WIDTH and y < HEIGHT:
            yield (x, y), colors[index]


def menu_pixels(members, language, *, blink=False):
    """Predict the first menu, exposing the wing when New Game blinks off."""
    from check_title_graphics import ICON_X, LANGUAGES, TitleSlot

    icon = ICON_X[LANGUAGES.index(language)][1]
    layers = (
        (0, f"newgame_{language}", 0, 0, 48),
        (3, f"wifi_{language}", 1, 0, 120),
        (9, "wlink_icon", 0, icon, 128),
        (8, "select_wing", 0, 0, 48),
        (4, "copyright_en", 0, 3, 156),
    )
    pixels = {}
    counts = []
    for number, name, sequence, x, y in (layers[1:] if blink else layers):
        slot = TitleSlot(number, "/RPG2D_TI/title_" + name, members)
        _, _, nodes = slot.frames[sequence]
        colors = struct.unpack("<256H", slot.colors)
        tiles = slot.tiles[0x30:]
        before = len(pixels)
        for anim, dx, dy, _ in nodes:
            if len(slot.cells.sequences[anim].frames) != 1:
                raise ValueError(f"{name} requires animation timing")
            for attrs in slot.cells.objects(anim, 0, x + dx, y + dy, number):
                # New Game precedes the wing in OAM and covers part of it.
                for point, color in object_pixels(tiles, colors, slot.cells.tile, attrs):
                    pixels.setdefault(point, color)
        if len(pixels) == before:
            raise ValueError(f"{name} has no visible pixels")
        counts.append(len(pixels) - before)
    return pixels, counts


def bike_layer(tiles, colors, tile_base, objects):
    """Keep the first nontransparent object, including shadows that hide later bikes."""
    layer = {}
    for a, b, c in objects:
        shadow = a & 0x400
        for point, color in object_pixels(tiles, colors, tile_base, (a & ~0x400, b, c)):
            layer.setdefault(point, color | SHADOW if shadow else color)
    return layer


def bike_poses(members):
    """Index the simultaneous poses. A screen capture has no emulator tick number."""
    from check_title_graphics import TitleSlot
    from check_title_oam import bike_period

    slots = [TitleSlot(i, "/RPG2D_TI/title_bike", members) for i in (5, 6)]
    layers = []
    period = bike_period(slots)
    for slot in slots:
        colors = struct.unpack("<256H", slot.colors)
        for anim, dx, dy, _ in slot.frames[slot.sequence][2]:
            frames = []
            cache = {}
            for tick in range(slot.cells.period(anim)):
                attrs = tuple(slot.cells.objects(anim, tick, 128 + dx, 80 + dy, slot.number))
                if attrs not in cache:
                    cache[attrs] = bike_layer(slot.tiles[0x30:], colors, slot.cells.tile, attrs)
                frames.append(attrs)
            layers.append((frames, cache))
    # Equal cell attributes can recur at several ticks. Keep the first occurrence.
    poses = {}
    for tick in range(period):
        key = tuple(frames[tick % len(frames)] for frames, _ in layers)
        if key not in poses:
            poses[key] = tuple(cache[attrs] for attrs, (_, cache) in zip(key, layers))
    return list(poses.values())


def rgb5(pixel):
    red, green, blue = pixel
    return (red >> 3) | ((green >> 3) << 5) | ((blue >> 3) << 10)


def bike_counts(pixels, menu, pose):
    """Count matching opaque pixels for each bike, rejecting any visible mismatch."""
    covered = set()
    counts = []
    for layer in pose:
        count = 0
        for point, color in layer.items():
            if color & SHADOW or point in menu or point in covered:
                continue
            if rgb5(pixels[point]) != color:
                return None
            count += 1
        if not count:
            return None
        counts.append(count)
        covered.update(layer)
    return counts


def background_rows(members):
    """Expand the two 32 × 24 NSCR panels to one row-major RGB555 image."""
    screen, graphics, palette = (members["rpg2d_ti/title_bg01.lz" + ext] for ext in ("nscr", "ncgr", "nclr"))
    return opaque_background(screen, graphics, palette, 2)


def opaque_background(screen, graphics, palette, panels):
    """Expand one or two 32 × 24 NSCR panels to row-major RGB555 pixels."""
    grid = nscr.layout(screen, graphics, palette)
    if (grid.width, grid.height, grid.banks) != (32 * panels, 24, {0}) or len(graphics) != 0x30 + 64 * grid.tiles:
        raise ValueError("expected an 8-bit background with one palette bank")
    colors = struct.unpack_from("<256H", palette, 0x28)
    rows = [[0] * (panels * WIDTH) for _ in range(HEIGHT)]
    for cell in range(grid.width * grid.height):
        tile, = struct.unpack_from("<H", screen, grid.offset(cell))
        if tile >> 12 or (tile & 1023) >= grid.tiles:
            raise ValueError(f"invalid background cell {cell}")
        y, x = divmod(cell, grid.width)
        start = 0x30 + 64 * (tile & 1023)
        for i, index in enumerate(graphics[start:start + 64]):
            dy, dx = divmod(i, 8)
            if not index:
                raise ValueError("transparent background needs a backdrop color")
            rows[8 * y + (7 - dy if tile & 2048 else dy)][8 * x + (7 - dx if tile & 1024 else dx)] = colors[index]
    return rows


def shadow_rgb6(front, back):
    """Use the sub engine's 8:11 weights and the six-bit channels seen in melonDS 1.1."""
    return tuple(min(63, (8 * (front >> shift & 31) + 11 * (back >> shift & 31) + 4) // 8)
                 for shift in (0, 5, 10))


def check_background(pixels, menu, pose, rows):
    """Require a single scroll position across all visible background and shadow pixels."""
    objects = {}
    for layer in pose:
        for point, color in layer.items():
            if point not in menu:
                objects.setdefault(point, color)
    shadows = {pt: color for pt, color in objects.items() if color & SHADOW}
    if not shadows or any(y < FIRST_ROW for _, y in shadows):
        return None

    # The scroll register advances by -20 modulo 512, giving 128 possible offsets.
    offsets = range(0, 2 * WIDTH, 4)
    for y in range(FIRST_ROW, HEIGHT):
        row = rows[y]
        for x in range(WIDTH):
            point = (x, y)
            if point in menu or point in objects:
                continue
            actual = rgb5(pixels[point])
            if len(offsets) == 1:
                if row[(x + offsets[0]) % (2 * WIDTH)] != actual:
                    return None
            else:
                offsets = [d for d in offsets if row[(x + d) % (2 * WIDTH)] == actual]
                if not offsets:
                    return None
    if len(offsets) != 1:
        return None
    offset = offsets[0]
    for (x, y), front in shadows.items():
        back = rows[y][(x + offset) % (2 * WIDTH)]
        if tuple(c >> 2 for c in pixels[x, y]) != shadow_rgb6(front, back):
            return None
    return offset, len(shadows)


def mismatches(screen, expected):
    """Compare RGB5 components, ignoring the low three bits of each captured channel."""
    if screen.size != (WIDTH, HEIGHT) or screen.mode != "RGB":
        raise ValueError("expected the native 256 by 192 RGB lower screen")
    pixels = screen.load()
    return sum(rgb5(pixels[point]) != color for point, color in expected.items())


def fade_rgb6(color, level):
    """Apply the sub engine's master brightness to an opaque OBJ color."""
    return tuple(((color >> shift) & 31) * (16 - level) // 8 for shift in (0, 5, 10))


def selection_samples(images, visible, hidden):
    """Keep distinct blink and fade states, then check every static sprite pixel."""
    # Find a high-contrast overlap between the label and the exposed wing.
    point = max(visible.keys() & hidden.keys(), key=lambda p: sum(
        abs(a - b) for a, b in zip(fade_rgb6(visible[p], 0), fade_rgb6(hidden[p], 0))
    ))
    samples = []
    for image in images:
        # The animated top screen reaches white. Its peak identifies the fade
        # level independently of the sub screen's sprite colors.
        upper = image.crop((0, image.height - 2 * HEIGHT, WIDTH, image.height - HEIGHT))
        peak = max(high for _, high in upper.getextrema()) >> 2
        level = 16 - (peak + 1) // 4
        bottom = image.crop((0, image.height - HEIGHT, WIDTH, image.height))
        if level == 16:
            if upper.getbbox() is None and bottom.getbbox() is None:
                break
            continue
        actual = tuple(c >> 2 for c in bottom.getpixel(point))
        on = actual == fade_rgb6(visible[point], level)
        if not on and actual != fade_rgb6(hidden[point], level):
            continue
        if not samples or samples[-1][:2] != (level, on):
            samples.append((level, on, []))
        # A window grab can straddle two frames. Keep several candidates per state.
        if len(samples[-1][2]) < 8:
            samples[-1][2].append(bottom)
    else:
        raise SystemExit("title selection did not reach black on both screens")

    levels = []
    blinks = 0
    shown = True
    for level, on, candidates in samples:
        menu = visible if on else hidden
        for screen in candidates:
            pixels = screen.load()
            if all(tuple(c >> 2 for c in pixels[pos]) == fade_rgb6(color, level)
                   for pos, color in menu.items()):
                break
        else:
            continue
        if level == 1 or (levels and level < levels[-1]):
            raise SystemExit(f"unexpected title fade {levels} -> {level}")
        if level == 0:
            blinks += int(on and not shown)
            shown = on
        elif on != (level == 2 or level % 4 == 3):
            raise SystemExit(f"wrong New Game visibility at fade level {level}")
        elif not levels or levels[-1] != level:
            levels.append(level)
    if blinks < 2 or len(levels) < 6 or levels[0] > 6 or levels[-1] < 12:
        raise SystemExit(f"insufficient title samples: {blinks} blinks, fade levels {levels}")
    return blinks, levels


def confirm(user, hwnd):
    """Send X (mapped to A) only to the private emulator window."""
    start = time.monotonic()
    pressed = user.PostMessageW(hwnd, 0x100, 0x58, 0x002D0001)
    if not pressed:
        raise ct.WinError(ct.get_last_error())
    try:
        while time.monotonic() - start < 4:
            if pressed and time.monotonic() - start >= 0.1:
                if not user.PostMessageW(hwnd, 0x101, 0x58, 0xC02D0001):
                    raise ct.WinError(ct.get_last_error())
                pressed = False
            yield ImageGrab.grab(window=hwnd)
    finally:
        if pressed:
            user.PostMessageW(hwnd, 0x101, 0x58, 0xC02D0001)


# subprocess.STARTUPINFO does not expose lpDesktop. Keep the emulator and the
# window capture on the same temporary desktop without switching the user's view.
class StartupInfo(ct.Structure):
    _fields_ = [
        ("cb", wt.DWORD), ("reserved", wt.LPWSTR), ("desktop", wt.LPWSTR), ("title", wt.LPWSTR),
        ("geometry", wt.DWORD * 7), ("flags", wt.DWORD), ("show", wt.WORD),
        ("reserved_size", wt.WORD), ("reserved_data", wt.LPVOID), ("streams", wt.HANDLE * 3),
    ]


class ProcessInfo(ct.Structure):
    _fields_ = [("process", wt.HANDLE), ("thread", wt.HANDLE), ("pid", wt.DWORD), ("tid", wt.DWORD)]


@contextmanager
def private_desktop(user, kernel, name):
    user.CreateDesktopW.restype = wt.HANDLE
    user.GetThreadDesktop.restype = wt.HANDLE
    previous = user.GetThreadDesktop(kernel.GetCurrentThreadId())
    if not previous:
        raise ct.WinError(ct.get_last_error())
    desktop = user.CreateDesktopW(name, None, None, 0, 0x1FF, None)
    if not desktop:
        raise ct.WinError(ct.get_last_error())
    try:
        if not user.SetThreadDesktop(wt.HANDLE(desktop)):
            raise ct.WinError(ct.get_last_error())
        try:
            yield wt.HANDLE(desktop)
        finally:
            if not user.SetThreadDesktop(wt.HANDLE(previous)):
                raise ct.WinError(ct.get_last_error())
    finally:
        user.CloseDesktop(wt.HANDLE(desktop))


def find_window(user, desktop, pid):
    found = []

    @ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def visit(hwnd, data):
        owner = wt.DWORD()
        user.GetWindowThreadProcessId(hwnd, ct.byref(owner))
        if owner.value == pid:
            size = wt.RECT()
            user.GetClientRect(hwnd, ct.byref(size))
            if size.right == WIDTH and size.bottom >= 2 * HEIGHT:
                found.append(hwnd)
        return True

    user.EnumDesktopWindows(desktop, visit, 0)
    return found[0] if found else None


def run_window(root, seconds, inspect, *, poll_ms=120):
    """Pass native frames to inspect until it returns a result or the timeout expires."""
    user = ct.WinDLL("user32", use_last_error=True)
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    name = "byyp-" + uuid.uuid4().hex
    env = dict(os.environ, APPDATA=str(root), LOCALAPPDATA=str(root), USERPROFILE=str(root),
               HOME=str(root), QT_QPA_PLATFORM="windows", QT_OPENGL="software",
               QT_SCALE_FACTOR="1", SDL_AUDIODRIVER="dummy")
    block = ct.create_unicode_buffer("".join(f"{key}={env[key]}\0" for key in sorted(env, key=str.upper)))
    startup = StartupInfo(cb=ct.sizeof(StartupInfo), desktop=name,
                          flags=subprocess.STARTF_USESHOWWINDOW, show=subprocess.SW_HIDE)
    proc = ProcessInfo()
    command = ct.create_unicode_buffer("melonDS.exe test.nds")
    with private_desktop(user, kernel, name) as desktop:
        if not kernel.CreateProcessW(str(root / "melonDS.exe"), command, None, None, False,
                                     subprocess.CREATE_NO_WINDOW | 0x400, block, str(root),
                                     ct.byref(startup), ct.byref(proc)):
            raise ct.WinError(ct.get_last_error())
        kernel.CloseHandle(wt.HANDLE(proc.thread))
        process = wt.HANDLE(proc.process)
        hwnd = None
        try:
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                if kernel.WaitForSingleObject(process, poll_ms) != 258:  # WAIT_TIMEOUT
                    code = wt.DWORD()
                    kernel.GetExitCodeProcess(process, ct.byref(code))
                    raise SystemExit(f"melonDS exited early ({code.value:#x})")
                if not hwnd:
                    hwnd = find_window(user, desktop, proc.pid)
                    if hwnd:
                        user.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE on the private desktop
                    continue
                result = inspect(user, hwnd, ImageGrab.grab(window=hwnd))
                if result is not None:
                    return result
            if not hwnd:
                raise SystemExit("no native-size melonDS window on the private desktop")
            return None
        finally:
            if hwnd:
                user.PostMessageW(hwnd, 0x10, 0, 0)  # WM_CLOSE
            if kernel.WaitForSingleObject(process, 2000) == 258:
                kernel.TerminateProcess(process, 1)
                kernel.WaitForSingleObject(process, 5000)
            kernel.CloseHandle(process)


def capture(root, expected, poses, rows, seconds, hidden=None):
    best = len(expected)
    frames = {}

    def inspect(user, hwnd, image):
        nonlocal best
        screen = image.crop((0, image.height - HEIGHT, WIDTH, image.height))
        errors = mismatches(screen, expected)
        best = min(errors, best)
        if errors == 0:
            pixels = screen.load()
            for index, pose in enumerate(poses):
                counts = bike_counts(pixels, expected, pose)
                if counts:
                    background = check_background(pixels, expected, pose, rows)
                    if background:
                        frames[index] = (counts, *background)
                        break
            if len(frames) == 3:
                if hidden is not None:
                    blinks, levels = selection_samples(confirm(user, hwnd), expected, hidden)
                    print(f"New Game: {blinks} blinks, fade {levels}, both screens black", flush=True)
                return list(frames.values())

    result = run_window(root, seconds, inspect)
    if result is None:
        raise SystemExit(f"only {len(frames)} matching bike poses, best menu mismatch count {best}")
    return result


def check_title(emulator, rom, languages, seconds, *, select=False):
    from check_rpg_paths import graphics_members

    data = rom.read_bytes()
    if data[12:16] != b"BYYP":
        raise SystemExit(f"{rom} is not BYYP")
    members = graphics_members(pac.nitrofs_files(data), ("RPG2D_TI",))
    poses = bike_poses(members)
    rows = background_rows(members)
    for language in languages:
        expected, counts = menu_pixels(members, language)
        hidden = menu_pixels(members, language, blink=True)[0] if select else None
        with tempfile.TemporaryDirectory(prefix="byyp-title-") as tmp:
            root = Path(tmp)
            shutil.copyfile(emulator, root / "melonDS.exe")
            (root / "test.nds").write_bytes(data)
            # melonDS 1.1 needs the explicit parent table when setting firmware language.
            keyboard = "[Instance0.Keyboard]\nA = 88\n" if select else ""
            (root / "melonDS.toml").write_text(
                f"LimitFPS = false\n[Instance0]\n{keyboard}[Instance0.Firmware]\nLanguage = {FIRMWARE.index(language)}\n",
                encoding="ascii",
            )
            bikes = capture(root, expected, poses, rows, seconds, hidden)
        print(f"{rom} {language} OK: {len(expected)} menu pixels {counts}, "
              f"3 distinct bike poses (opaque counts, scroll, shadow count) {bikes}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path, help="standalone melonDS.exe")
    parser.add_argument("rom", type=Path, nargs="+", help="BYYP ROM paths")
    parser.add_argument("--language", choices=(*FIRMWARE, "all"), default="EN")
    parser.add_argument("--select", action="store_true", help="confirm New Game and verify the blink and fade")
    parser.add_argument("--seconds", type=int, default=60, help="timeout per boot")
    args = parser.parse_args()
    if os.name != "nt" or args.seconds <= 0:
        parser.error("requires Windows and a positive timeout")
    languages = FIRMWARE if args.language == "all" else (args.language,)
    for rom in args.rom:
        check_title(args.emulator, rom, languages, args.seconds, select=args.select)


if __name__ == "__main__":
    main()
