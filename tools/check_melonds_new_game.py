"""Check starting DP in an English New Game and on Continue in Windows melonDS 1.1.

Run tools/check_melonds_new_game.py C:/tools/melonDS.exe build/eur build/eur/mod
with SAVE_INITIAL_DP set to 5000 in the second build. No input save is used.
"""

import argparse
import shutil
import tempfile
import time
import zlib
from pathlib import Path

from check_display_cells import expect
from check_melonds_exchange import KEYS, STEPS, STORY, press
from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, run_window
from check_story_save import DIRECTORIES, DUEL_POINTS, PROFILE_SIZE, PROFILES

BUTTONS = {"A": KEYS["A"], "Start": (75, 0x25)}
PROMPT = (12, 166, 200, 185)
# English menu, GBR, unspecified region, first avatar and the name "a".
SETUP = (
    ("New Game", (85, 250, 169, 261), 0xC9540C41, "A"),
    ("country", PROMPT, 0x5A1181A8, "A"),
    ("region", PROMPT, 0xB2F2BE2B, "A"),
    ("gender", PROMPT, 0x99847499, "A"),
    ("keyboard", (12, 143, 200, 160), 0xA4090BAE, "A"),
    ("letter a", (38, 196, 160, 207), 0xD750CBCE, "Start"),
    ("accept name", (136, 331, 217, 354), 0xBD0F2989, "A"),
    ("name notice", (15, 248, 232, 291), 0x771E8CD5, "A"),
    ("appearance", (201, 201, 246, 227), 0x834D413E, "Start"),
    ("accept appearance", (65, 351, 192, 374), 0x3962215F, "A"),
    ("confirm", (17, 262, 110, 278), 0x0E397812, "A"),
    *STEPS[1:3],  # Pack and structure deck notices.
)
# Six-pixel crops from the original 1500 DP display, in order of appearance.
DIGITS = {0xCCBD4B83: "1", 0xA4A0CEDA: "5", 0x3218D092: "0"}


def play(root, amount, resume, *, recovery=False):
    steps = (STEPS[0],) if resume else SETUP
    if recovery:
        # Wait for the deletion confirmation before starting a replacement profile.
        steps = (("deleted save", (17, 264, 238, 314), 0xB0695641, "A"), *SETUP)
    index = 0

    def inspect(user, hwnd, image):
        nonlocal index
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        if index < len(steps):
            _, rect, checksum, key = steps[index]
            if crc(rect) == checksum:
                time.sleep(0.6)
                press(user, hwnd, key, 0.12, keys=BUTTONS)
                index += 1
        elif crc(STORY) == STEPS[4][2] and crc((55, 197, 196, 211)) == 0x515D3645:
            shown = "".join(DIGITS.get(crc((x, 180, x + 6, 187)), "?") for x in (26, 33, 40, 47))
            expect("menu DP", shown, str(amount))
            return True

    if not run_window(root, 75, inspect):
        label = steps[index][0] if index < len(steps) else "Story menu"
        raise SystemExit(f"timeout waiting for {label}")


def check_profile(data, amount):
    expect("save length", len(data), 65536)
    directory = DIRECTORIES[1]
    expect("first directory", data[directory:directory + 4], b"FAT_")
    header = int.from_bytes(data[directory + 4:directory + 8], "little")
    expect("generation and profile copy", (header >> 20 & 15, header >> 24 & 1), (1, 1))
    profile = data[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    expect("profile tag", profile[:4], b"SYS_")
    expect("profile CRC", int.from_bytes(profile[-4:], "little"), zlib.crc32(profile[:-4]))
    expect("player name", profile[13:15], b"a\0")
    expect("saved DP", int.from_bytes(profile[DUEL_POINTS:DUEL_POINTS + 4], "little"), amount)


def check(emulator, link, amount, save=None):
    with tempfile.TemporaryDirectory(prefix="byyp-new-game-") as tmp:
        root = Path(tmp)
        shutil.copyfile(emulator, root / "melonDS.exe")
        shutil.copyfile(link / "yugioh2011_eur.nds", root / "test.nds")
        keyboard = "".join(f"{button} = {key}\n" for button, (key, _) in BUTTONS.items())
        (root / "melonDS.toml").write_text(
            f"LimitFPS = false\n[Instance0]\n[Instance0.Keyboard]\n{keyboard}"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
        )
        path = root / "test.sav"
        if save is not None:
            path.write_bytes(save)
        play(root, amount, save is not None)
        data = path.read_bytes()
        check_profile(data, amount)
        if save is not None:
            expect("unchanged cartridge on Continue", data == save, True)
        action = "Continue" if save is not None else "New Game"
        print(f"{link} {action} OK: {amount} DP in menu and profile", flush=True)
        return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("reference", type=Path, help="original link with 1500 DP")
    parser.add_argument("edited", type=Path, help="modified link with 5000 DP")
    args = parser.parse_args()
    original = check(args.emulator, args.reference, 1500)
    check(args.emulator, args.edited, 5000)
    check(args.emulator, args.edited, 1500, original)
