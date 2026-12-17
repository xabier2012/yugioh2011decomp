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
import pac
from PIL import ImageGrab

# Firmware language order differs from the profile language order in overlay 31.
FIRMWARE = ("j", "EN", "FR", "GE", "IT", "SP")
WIDTH, HEIGHT = 256, 192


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


def menu_pixels(members, language):
    """Predict the five static sprite groups in the first menu with no profile."""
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
    for number, name, sequence, x, y in layers:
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


def mismatches(screen, expected):
    """Compare RGB5 components, ignoring the low three bits of each captured channel."""
    if screen.size != (WIDTH, HEIGHT) or screen.mode != "RGB":
        raise ValueError("expected the native 256 by 192 RGB lower screen")
    pixels = screen.load()
    errors = 0
    for point, color in expected.items():
        red, green, blue = pixels[point]
        actual = (red >> 3) | ((green >> 3) << 5) | ((blue >> 3) << 10)
        errors += actual != color
    return errors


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


def capture(root, expected, seconds):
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
            best = len(expected)
            frames = set()
            while time.monotonic() < deadline:
                if kernel.WaitForSingleObject(process, 120) != 258:  # WAIT_TIMEOUT
                    code = wt.DWORD()
                    kernel.GetExitCodeProcess(process, ct.byref(code))
                    raise SystemExit(f"melonDS exited early ({code.value:#x})")
                if not hwnd:
                    hwnd = find_window(user, desktop, proc.pid)
                    if hwnd:
                        user.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE on the private desktop
                    continue
                image = ImageGrab.grab(window=hwnd)
                screen = image.crop((0, image.height - HEIGHT, WIDTH, image.height))
                errors = mismatches(screen, expected)
                best = min(errors, best)
                if errors == 0:
                    frames.add(screen.tobytes())
                    if len(frames) == 3:
                        return
            if not hwnd:
                raise SystemExit("no native-size melonDS window on the private desktop")
            raise SystemExit(f"only {len(frames)} matching frames, best mismatch count {best}")
        finally:
            if hwnd:
                user.PostMessageW(hwnd, 0x10, 0, 0)  # WM_CLOSE
            if kernel.WaitForSingleObject(process, 2000) == 258:
                kernel.TerminateProcess(process, 1)
                kernel.WaitForSingleObject(process, 5000)
            kernel.CloseHandle(process)


def check_title(emulator, rom, languages, seconds):
    from check_rpg_paths import graphics_members

    data = rom.read_bytes()
    if data[12:16] != b"BYYP":
        raise SystemExit(f"{rom} is not BYYP")
    members = graphics_members(pac.nitrofs_files(data), ("RPG2D_TI",))
    for language in languages:
        expected, counts = menu_pixels(members, language)
        with tempfile.TemporaryDirectory(prefix="byyp-title-") as tmp:
            root = Path(tmp)
            shutil.copyfile(emulator, root / "melonDS.exe")
            (root / "test.nds").write_bytes(data)
            # melonDS 1.1 needs the explicit parent table when setting firmware language.
            (root / "melonDS.toml").write_text(
                f"LimitFPS = false\n[Instance0]\n[Instance0.Firmware]\nLanguage = {FIRMWARE.index(language)}\n",
                encoding="ascii",
            )
            capture(root, expected, seconds)
        print(f"{rom} {language} OK: 3 distinct frames, {len(expected)} pixels {counts}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path, help="standalone melonDS.exe")
    parser.add_argument("rom", type=Path, nargs="+", help="BYYP ROM paths")
    parser.add_argument("--language", choices=(*FIRMWARE, "all"), default="EN")
    parser.add_argument("--seconds", type=int, default=60, help="timeout per boot")
    args = parser.parse_args()
    if os.name != "nt" or args.seconds <= 0:
        parser.error("requires Windows and a positive timeout")
    languages = FIRMWARE if args.language == "all" else (args.language,)
    for rom in args.rom:
        check_title(args.emulator, rom, languages, args.seconds)


if __name__ == "__main__":
    main()
