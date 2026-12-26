"""Run pit01, the credits and Continue into dae05 on a private Windows melonDS 1.1 desktop.

Use tools/check_melonds_credits.py path/to/melonDS.exe build/eur build/eur/shift-ov031.
All emulator files, including the English save, are temporary.
"""

import argparse
import shutil
import tempfile
import time
import zlib
from contextlib import ExitStack
from pathlib import Path

import lz
import pac
from check_display_cells import expect
from check_melonds_exchange import NOTICE, STEPS, STORY, press
from check_melonds_title import (
    FIRMWARE,
    HEIGHT,
    WIDTH,
    opaque_background,
    rgb5,
    run_window,
)
from check_rpg_paths import Replay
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


def start(link):
    """Write a signed save with the prerequisites of the last scene, before the milestone."""
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        cart.call("Save_ResetDirectory")
        cart.cpu.mem_write(cart.story + 4, b"data/pit01.ws\0")
        for key in (*range(0x2959, 0x2960), *range(0x271F, 0x2726)):
            cart.call("Save_SetVariable", key, 1)
        before = cart.backup.copy()
        expect("fixture commit", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, 0, before)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        cart.load_copy(1, 0, False, language=1)
        expect("initial flags", [cart.call("Save_GetVariable", key) for key in (0x295F, 0x2960, 0x27E0)], [1, 0, 0])
        return bytes(cart.backup)


def backgrounds(rom):
    data = pac.nitrofs_files(rom)["Data_arc_pac/RPG2D.pac"]
    members = dict(pac.parse_pac(data))

    def panel(stem):
        parts = (lz.decompress(members[f"{stem}_en.lz{ext}"]) for ext in ("nscr", "ncgr", "nclr"))
        return opaque_background(*parts, panels=1)

    return panel("end_title_logo"), [panel(f"staffroll_bg{i:02}") for i in range(1, 8)], panel("end_kde_logo")


def matches(pixels, offset, rows):
    # Reject most frames before comparing all 49,152 pixels of a fully lit screen.
    for y in range(4, HEIGHT, 23):
        if rgb5(pixels[128, offset + y]) != rows[y][128]:
            return False
    return all(rgb5(pixels[x, offset + y]) == color for y, row in enumerate(rows) for x, color in enumerate(row))


def play(root, images):
    title, pages, logo = images
    phase, last, seen = "Continue", 0, []
    notices = {step[2] for step in STEPS[1:4]}

    def inspect(user, hwnd, image):
        nonlocal phase, last
        screen = image.crop((0, image.height - 2 * HEIGHT, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        def advance(delay=0):
            nonlocal last
            time.sleep(delay)
            press(user, hwnd, "A", 0.13)
            last = time.monotonic()

        if phase == "Continue":
            if crc(STEPS[0][1]) == STEPS[0][2]:
                advance(1.5)
                phase = "Story"
        elif phase == "Story":
            # At uncapped speed the first press may dismiss a notice. Respond
            # only to the notice or selected Story icon currently visible.
            if crc(NOTICE) in notices:
                advance(0.7)
            elif crc(STORY) == STEPS[4][2] and crc((55, 197, 196, 211)) == 0x515D3645:
                advance(1.5)
                phase = "Misaki"
        elif phase == "Misaki":
            # Advance Misaki's dialogue. Stop sending keys once the last caption is complete.
            if crc((8, 117, 32, 128)) == 0xA581DAFA and crc((6, 136, 179, 182)) == 0x92CAD48C:
                advance(0.65)
                phase = "credits"
            elif time.monotonic() - last > 1.3:
                advance()
        elif phase == "credits":
            pixels = screen.load()
            if matches(pixels, 0, logo):
                if len(seen) < 2:
                    raise SystemExit(f"too few fully lit pages before the end logo: {seen}")
                phase = "save"
            elif len(seen) < len(pages) and matches(pixels, 0, title):
                for i, rows in enumerate(pages, 1):
                    if (not seen or i > seen[-1]) and matches(pixels, HEIGHT, rows):
                        seen.append(i)
                        break
        elif phase == "save":
            # The text color pulses, so use the dark outline of the stationary notice.
            pixels = screen.load()
            outline = bytes(pixels[x, y] == (16, 16, 16) for y in range(257, 282) for x in range(16, 174))
            if zlib.crc32(outline) == 0xF211D720:
                phase = "Continue again"
        elif phase == "Continue again":
            if crc((78, 279, 170, 290)) == 0x7C6BBC3F:  # Continue with New Game EX unlocked.
                advance(1.2)
                phase = "Toru"
        else:
            # Continue through unlock notices to Toru's first line in dae05.
            if crc((0, 192, 256, 236)) == 0x9E15BA44 and crc((8, 117, 32, 128)) == 0x428C3FEC:
                return seen
            if time.monotonic() - last > 1.2:
                advance()

    result = run_window(root, 360, inspect)
    if result is None:
        raise SystemExit(f"timeout waiting for {phase}, pages {seen}")
    return result


def verify(link, data):
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        expect("save length", len(data), len(cart.backup))
        cart.backup[:] = data
        expect("game save", cart.call("Save_Load"), 1)
        expect("cartridge reads", cart.transfers, [
            ("read", DIRECTORIES[0], DIR_SIZE), ("read", DIRECTORIES[1], DIR_SIZE),
            ("read", PROFILES[0], PROFILE_SIZE), ("read", STORIES[0], STORY_SIZE),
        ])
        expect("normal load", cart.word(cart.addr["gSaveLoadState"]), 1)
        expect("new location", cart.cpu.mem_read(cart.story + 4, 14), b"data/dae05.ws\0")
        keys = (0x295F, 0x2960, 0x27E0, 13, 0x2711, 0x2730)
        expect("ending flags", [cart.call("Save_GetVariable", key) for key in keys], [1, 1, 1, 51, 0, 0])
        # The next menu save advances the profile while keeping the story copy from the credits.
        for generation in (3, 4):
            offset = DIRECTORIES[generation % 2]
            word = int.from_bytes(data[offset + 4:offset + 8], "little")
            expect("generation, profile and story", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1),
                   (generation, generation % 2, 0))


def check(emulator, link):
    rom = (link / "yugioh2011_eur.nds").read_bytes()
    images = backgrounds(rom)
    with tempfile.TemporaryDirectory(prefix="byyp-credits-") as tmp:
        root = Path(tmp)
        shutil.copyfile(emulator, root / "melonDS.exe")
        (root / "test.nds").write_bytes(rom)
        (root / "melonDS.toml").write_text(
            "LimitFPS = false\n[Instance0]\n[Instance0.Keyboard]\nA = 88\n"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
        )
        path = root / "test.sav"
        path.write_bytes(start(link))
        pages = play(root, images)
        verify(link, path.read_bytes())
    print(f"{link} melonDS OK: pit01, pages {pages}, both logos, automatic save, Continue and dae05")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    for link in args.links:
        check(args.emulator, link)


if __name__ == "__main__":
    main()
