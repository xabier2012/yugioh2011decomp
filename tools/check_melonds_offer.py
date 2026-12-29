"""Verify Lagoon Noula's English price quote and the following menu in Windows melonDS 1.1."""

import argparse
import shutil
import struct
import tempfile
import time
import zlib
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_melonds_exchange import CHOICES, NOTICE, RADAR, STEPS, STORY, press
from check_melonds_title import HEIGHT, WIDTH, run_window
from check_rpg_paths import Replay
from check_story_dp import DUEL_POINTS
from check_story_save import LOCK, StorySave

# English message 35, excluding the moving prompt in the lower right.
QUOTES = {50: 0x490A558E, 75: 0xCA995B69}


def prepare(link):
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        cart.call("Save_ResetDirectory")
        cart.store(cart.profile + DUEL_POINTS, 100)
        cart.cpu.mem_write(cart.profile + 0x2E, b"\x01")
        cart.cpu.mem_write(cart.story + 4, b"data/bik01.ws\0")
        # Resume on opposite sides of the counter with the player and actor 5 aligned.
        for actor, z in ((0, -0x23000), (5, -0x34000)):
            cart.cpu.mem_write(cart.story + 0x390 + 12 * actor, struct.pack("<iii", 0x5000, 0, z))
        cart.call("Save_SetVariable", 1, 1)
        before = cart.backup.copy()
        expect("fixture commit", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, 100, before)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        cart.load_copy(1, 100, False, language=1)
        return bytes(cart.backup)


def play(root, price, back_first):
    phase = "Continue"

    def inspect(user, hwnd, image):
        nonlocal phase
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        def advance(delay):
            time.sleep(delay)
            press(user, hwnd, "A", 0.13)

        if phase == "Continue":
            if crc(STEPS[0][1]) == STEPS[0][2]:
                advance(1.5)
                phase = "Story"
        elif phase == "Story":
            if crc(NOTICE) in {step[2] for step in STEPS[1:4]}:
                advance(0.7)
            elif crc(STORY) == STEPS[4][2] and crc((55, 197, 196, 211)) == 0x515D3645:
                advance(1.5)
                phase = "bik01"
        elif phase == "bik01":
            if crc(RADAR) == 0xC939BBCE:
                time.sleep(0.8)
                press(user, hwnd, "Up", 0.37)
                advance(0.4)
                phase = "offer"
        elif phase == "offer":
            quote = crc((6, 136, 208, 184))
            if quote in QUOTES.values():
                expect("Lagoon Noula's price", quote, QUOTES[price])
                advance(0.6)
                phase = "purchase menu"
        elif crc(CHOICES) == 0xD63A9E37 and crc((205, 231, 253, 241)) == 0xB0035630:
            # Sample the left edge of each row, away from text and the moving cursor.
            colors = crc((38, 280, 48, 287)), crc((38, 312, 48, 319))
            active, idle = 0xED0827F7, 0xA4F910D1
            if colors not in ((active, idle), (idle, active)):
                return
            if phase == "purchase menu" and back_first:
                expect("initial Back highlight", colors, (idle, active))
                time.sleep(0.5)
                press(user, hwnd, "Up", 0.13)
                phase = "move to first row"
            elif phase == "purchase menu" or colors == (active, idle):
                expect("first row highlight", colors, (active, idle))
                return True

    if not run_window(root, 100, inspect):
        raise SystemExit(f"timeout waiting for {phase}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path, help="override the ROM from the linked build")
    parser.add_argument("--price", type=int, choices=QUOTES, default=50)
    parser.add_argument("--back-first", action="store_true", help="expect Back highlighted and move up")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="byyp-offer-") as tmp:
        root = Path(tmp)
        shutil.copyfile(args.emulator, root / "melonDS.exe")
        shutil.copyfile(args.rom or args.link / "yugioh2011_eur.nds", root / "test.nds")
        (root / "melonDS.toml").write_text(
            "LimitFPS = true\n[Instance0]\n[Instance0.Keyboard]\nA = 88\nUp = 87\n[Instance0.Firmware]\nLanguage = 1\n",
            encoding="ascii",
        )
        (root / "test.sav").write_bytes(prepare(args.link))
        play(root, args.price, args.back_first)
    cursor = "Back then Up" if args.back_first else "first row"
    print(f"melonDS OK: bik01 English offer at {args.price} DP and purchase menu with 100 DP, {cursor}")


if __name__ == "__main__":
    main()
