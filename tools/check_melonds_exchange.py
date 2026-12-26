"""Resume the English exchange save on an isolated Windows melonDS 1.1 desktop."""

import ctypes as ct
import shutil
import tempfile
import time
import zlib
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE
from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, run_window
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

# English RGB rectangles relative to the two stacked 256 x 192 screens.
NOTICE = (10, 258, 233, 269)
STORY = (22, 242, 65, 287)
RADAR = (153, 11, 245, 97)
YES = (76, 278, 175, 288)
STEPS = (
    ("Continue", (85, 265, 166, 278), 0xD454955E, "A"),
    ("pack", NOTICE, 0x0D0DFCAB, "A"),
    ("structure deck", NOTICE, 0xBE664E56, "A"),
    ("duel disk", NOTICE, 0x40ACAD51, "A"),
    # The unselected icon is visible while the menu still saves the unlocks.
    ("selected story icon", STORY, 0x9F6B22A6, "A"),
    ("car02 radar", RADAR, 0xB629633E, "A"),
    ("decline save", YES, 0x9DE305A1, "B"),
    ("back in field", RADAR, 0xB629633E, "A"),
    ("confirm save", YES, 0x9DE305A1, "A"),
    ("Data saved", (10, 138, 72, 148), 0x10106B2D, None),
)


def play(root):
    # Wait for each screen before sending a button. No movement keys are mapped.
    step = 0

    def inspect(user, hwnd, image):
        nonlocal step
        _, box, expected, button = STEPS[step]
        screen = image.crop((0, image.height - 2 * HEIGHT, WIDTH, image.height)).convert("RGB")
        if zlib.crc32(screen.crop(box).tobytes()) != expected:
            return
        # The last notification can still cover the menu title when the icon returns.
        if box == STORY and zlib.crc32(screen.crop((55, 197, 196, 211)).tobytes()) != 0x515D3645:
            return
        if box == YES and zlib.crc32(screen.crop((43, 198, 193, 210)).tobytes()) != 0xCDD14662:
            return
        if button is None:
            return True
        key, scan = (88, 0x2D) if button == "A" else (90, 0x2C)
        time.sleep(1.25 if box == STORY else 0.7)
        if not user.PostMessageW(hwnd, 0x100, key, (scan << 16) | 1):
            raise ct.WinError(ct.get_last_error())
        time.sleep(0.09)
        if not user.PostMessageW(hwnd, 0x101, key, (scan << 16) | 0xC0000001):
            raise ct.WinError(ct.get_last_error())
        step += 1

    if not run_window(root, 60, inspect):
        raise SystemExit(f"timed out waiting for {STEPS[step][0]}")


def check_exchange(emulator, link, backup, collection, saved):
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        # Save_InitBackup invalidates the section tags if the signature is absent.
        cart.backup[:] = backup
        expect("write signature", cart.call("Save_WriteSignature"), 0)
        expect("signature transfers", cart.transfers, [("read", 0, 4), ("write", 0, 16)])
        expect("signed sections", cart.backup[16:] == backup[16:], True)
        with tempfile.TemporaryDirectory(prefix="byyp-exchange-") as tmp:
            root = Path(tmp)
            shutil.copyfile(emulator, root / "melonDS.exe")
            shutil.copyfile(link / "yugioh2011_eur.nds", root / "test.nds")
            (root / "melonDS.toml").write_text(
                "LimitFPS = false\n[Instance0]\n[Instance0.Keyboard]\nA = 88\nB = 90\n"
                f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
            )
            path = root / "test.sav"
            path.write_bytes(cart.backup)
            play(root)
            output = path.read_bytes()
        expect("save length", len(output), len(cart.backup))
        expect("cartridge changed", output != cart.backup, True)
        # The menu publishes profile 1 after the notices. The field then
        # publishes profile 0 with story 1. Reject a return to the original copy.
        for offset, generation, profile, story in ((DIRECTORIES[1], 3, 1, 0), (DIRECTORIES[0], 4, 0, 1)):
            word = int.from_bytes(output[offset + 4:offset + 8], "little")
            expect("published directory", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1),
                   (generation, profile, story))
        cart.backup[:] = output
        expect("read emulator save", cart.call("Save_Load"), 1)
        expect("valid emulator profile", cart.word(cart.addr["gSaveLoadState"]), 1)
        expect("emulator save reads", cart.transfers, [
            ("read", DIRECTORIES[0], DIR_SIZE), ("read", DIRECTORIES[1], DIR_SIZE),
            ("read", PROFILES[0], PROFILE_SIZE), ("read", STORIES[1], STORY_SIZE),
        ])
        actual = cart.cpu.mem_read(cart.profile + COLLECTION, COLLECTION_SIZE)
        expect("collection after emulator save", actual == collection, True)
        story = cart.cpu.mem_read(cart.story, STORY_SIZE)
        expect("story after emulator save", story == saved, True)
    print(f"{link} melonDS OK: Continue, three notices, car02, B then A, Data saved, collection and story")
