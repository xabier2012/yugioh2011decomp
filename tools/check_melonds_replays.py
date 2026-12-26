"""Check a direct deletion in the English Records menu on Windows melonDS 1.1."""

import argparse
import ctypes as ct
import shutil
import tempfile
import time
import zlib
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import Machine, expect
from check_melonds_exchange import STEPS as CONTINUE
from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, run_window
from check_replay_choice import READBACK, TAG, seed_replays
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

# Windows virtual keys and scan codes. Use only inputs from the private instance.
KEYS = {
    "A": (88, 0x2D), "B": (90, 0x2C), "Y": (81, 0x10),
    "Down": (83, 0x1F), "Right": (68, 0x20), "Up": (87, 0x11),
}
TITLE = (55, 197, 196, 211)
HELP = (10, 137, 231, 165)
DETAIL = (10, 137, 175, 179)
ROWS = (15, 263, 110, 346)
QUESTION = (15, 263, 110, 278)
STEPS = (
    *CONTINUE[:4],  # Continue, pack, structure deck and duel disk.
    ("5D's Story", TITLE, 0x515D3645, "Down"),
    ("Duelist Menu", TITLE, 0x738047C9, "Right"),
    ("Records", TITLE, 0x9C4131C7, "A"),
    ("Duel Statistics", HELP, 0xF3034ACE, "Up"),
    ("View Replays", HELP, 0x9AD98FE5, "A"),
    ("Guest1", DETAIL, 0xD4B6C42B, "Y"),
    ("cancel deletion", QUESTION, 0x1325190C, "B"),
    ("Guest1", DETAIL, 0xD4B6C42B, "Y"),
    ("confirm deletion", QUESTION, 0x1325190C, "A"),
    ("Guest2", DETAIL, 0xF3AB01B5, "B"),
    ("return to Records", HELP, 0x9AD98FE5, None),
)


def play(root):
    step = 0
    last = 0

    def inspect(user, hwnd, image):
        nonlocal step, last
        screen = image.crop((0, image.height - 2 * HEIGHT, WIDTH, image.height)).convert("RGB")
        current = step
        _, box, expected, _ = STEPS[current]
        if zlib.crc32(screen.crop(box).tobytes()) != expected:
            # During a fade a menu can be visible before it accepts input.
            # Only repeat on the previous screen, never during deletion.
            if not step or time.monotonic() - last < 3 or STEPS[step - 1][1] == QUESTION:
                return
            current -= 1
            _, box, expected, _ = STEPS[current]
            if zlib.crc32(screen.crop(box).tobytes()) != expected:
                return
        label, box, _, button = STEPS[current]
        if button == "Down":
            # The menu title can reappear while the game is still saving the unlocks.
            _, icon, selected, _ = CONTINUE[4]
            if zlib.crc32(screen.crop(icon).tobytes()) != selected:
                return
        if box == DETAIL:
            # The top screen stays visible behind the question. Wait for the
            # uncovered bottom rows, including the sixth slot after deletion.
            rows = 0xAB10737C if label == "Guest1" else 0xE2B6FEF2
            if zlib.crc32(screen.crop(ROWS).tobytes()) != rows:
                return
        if button is None:
            return True
        key, scan = KEYS[button]
        time.sleep(2 if current == 0 or button == "Down" else 0.9)
        if not user.PostMessageW(hwnd, 0x100, key, (scan << 16) | 1):
            raise ct.WinError(ct.get_last_error())
        time.sleep(0.09 if button in ("Down", "Right", "Up") else 0.17)
        if not user.PostMessageW(hwnd, 0x101, key, (scan << 16) | 0xC0000001):
            raise ct.WinError(ct.get_last_error())
        step = current + 1
        last = time.monotonic()

    if not run_window(root, 120, inspect):
        raise SystemExit(f"timed out waiting for {STEPS[step][0]}")


def cartridge(link, hooks):
    machine = Machine(link, duel=False, hooks=[])
    cart = StorySave(machine, hooks, linked_heap=True)
    cart.store(cart.addr["gSaveLockId"], LOCK)
    cart.store(cart.profile + 0x2438, 1 << 8)
    heap = machine.call("NNS_FndCreateExpHeapEx", 0x02374000, 0x10000, 0)
    expect("save heap", heap, 0x02374000)
    cart.store(cart.addr["gOverlayState"] + 0x2C, heap)
    return machine, cart


def check_replays(emulator, link):
    with ExitStack() as hooks:
        machine, cart = cartridge(link, hooks)
        machine.call("Save_ResetDirectory")
        expect("initial story", machine.call("Save_CommitStory", limit=5000000), 0)
        records = seed_replays(machine, [3832] * 6)
        expect("write signature", machine.call("Save_WriteSignature"), 0)
        cart.check_io("initial save")
        saved = bytes(cart.backup)
    with tempfile.TemporaryDirectory(prefix="byyp-replays-") as tmp:
        root = Path(tmp)
        shutil.copyfile(emulator, root / "melonDS.exe")
        shutil.copyfile(link / "yugioh2011_eur.nds", root / "test.nds")
        keyboard = "".join(f"{button} = {key}\n" for button, (key, _) in KEYS.items())
        (root / "melonDS.toml").write_text(
            f"LimitFPS = true\n[Instance0]\n[Instance0.Keyboard]\n{keyboard}"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
        )
        path = root / "test.sav"
        path.write_bytes(saved)
        play(root)
        output = path.read_bytes()
    expect("save length", len(output), len(saved))
    with ExitStack() as hooks:
        machine, cart = cartridge(link, hooks)
        cart.backup[:] = output
        expect("normal load", machine.call("Save_Load", limit=5000000), 1)
        expect("valid profile", cart.word(cart.addr["gSaveLoadState"]), 1)
        # The menu saves the unlocks first. The list publishes a new directory only.
        expect("generation", cart.word(cart.addr["gSaveDirectoryGeneration"]) & 0xFFFF, 9)
        expect("selected copies", cart.transfers[:4], [
            ("read", DIRECTORIES[0], DIR_SIZE), ("read", DIRECTORIES[1], DIR_SIZE),
            ("read", PROFILES[0], PROFILE_SIZE), ("read", STORIES[1], STORY_SIZE),
        ])
        expect("load reads", len(cart.transfers), 169)
        expect("replay count", machine.call("Save_CountType5"), 5)
        expect("free blocks", machine.call("Save_CountAvailableBlocks"), 40)
        for i, (record, tag) in enumerate(records[1:]):
            expect("payload size", machine.call("Save_GetList5EntrySize", i), len(record))
            machine.cpu.mem_write(TAG, b"\xFF")
            machine.cpu.mem_write(READBACK, b"\xA5" * (len(record) + 1))
            expect("read record", machine.call("Save_ReadList5", i, READBACK, TAG, limit=5000000), 1)
            expect("tag", machine.cpu.mem_read(TAG, 1), bytes([tag]))
            data = machine.cpu.mem_read(READBACK, len(record) + 1)
            expect(f"record {i} and guard", data == record + b"\xA5", True)
        expect("reads only", all(kind == "read" for kind, _, _ in cart.transfers), True)
        expect("unchanged after load", cart.backup == output, True)
        cart.check_io("read emulator save")
    print(f"{link} melonDS OK: Continue, Records, Y B, Y A, Guest2 through Guest6, 40 free blocks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    for link in args.links:
        check_replays(args.emulator, link)


if __name__ == "__main__":
    main()
