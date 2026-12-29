"""Verify Lagoon Noula's English price, cancellation and payment in Windows melonDS 1.1."""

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

# Checksums of the visible English balance, including the DP suffix.
BALANCES = {100: 0xB0035630, 50: 0x7E0EA99D, 25: 0x8448CAF8, 0: 0x89511017}
CANCELLED = 0x941CCDA4  # Local message 37.
PAID = 0xCCF00F24  # Local message 36.
REFUSED = 0x859B5749  # Edited English message 43 for the 75 DP example.
FIRST = (0xED0827F7, 0xA4F910D1)
BACK = FIRST[::-1]


class Offer:
    """Follow the quote, row selection and optional cancellation and purchase."""

    def __init__(self, price, back_first, transaction, initial=100):
        self.initial = initial
        self.refused = False
        self.price = price
        self.back_first = back_first
        self.transaction = transaction
        self.phase = "offer"
        self.cancelled = False
        self.debit_frames = 0
        self.saw_debit = False

    def step(self, message, radar, menu, balance, colors):
        if self.phase == "offer":
            if message in QUOTES.values():
                expect("Lagoon Noula's price", message, QUOTES[self.price])
                self.phase = "purchase menu"
                return "A"
        elif self.phase == "cancel reply":
            if message == PAID:
                raise SystemExit("reading started after selecting Back")
            if message == CANCELLED and not menu:
                self.phase = "return to counter"
                return "A"
        elif self.phase == "refusal":
            if message == PAID:
                raise SystemExit("reading started with insufficient DP")
            if message == REFUSED and not menu:
                expect("balance during refusal", balance, BALANCES[self.initial])
                self.refused = True
                self.phase = "return to counter"
                return "A"
        elif self.phase == "return to counter":
            # Use the lower half of the radar, away from the player marker.
            if radar == 0xE0DB0E4A:
                self.cancelled = True
                self.phase = "offer"
                return "A"
        elif self.phase == "payment":
            # The script leaves the balance on screen for 90 ticks after the debit.
            if not menu and balance == BALANCES[self.initial - self.price]:
                self.debit_frames += 1
                if self.debit_frames >= 2:
                    self.saw_debit = True
            else:
                self.debit_frames = 0
                if balance in BALANCES.values():
                    self.saw_debit = False
            if message == PAID:
                if not self.saw_debit:
                    raise SystemExit(f"missing stable balance of {self.initial - self.price} DP after payment")
                return "done"
        elif menu and balance == BALANCES[self.initial] and colors in (FIRST, BACK):
            if self.phase == "purchase menu":
                expect("initial highlight", colors, BACK if self.back_first else FIRST)
                if self.back_first:
                    if self.transaction and not self.cancelled:
                        # Test A on the initial selection before any directional input.
                        self.phase = "cancel reply"
                        return "A"
                    self.phase = "move to first row"
                    return "Up"
            if self.phase == "move to Back":
                if colors == BACK:
                    self.phase = "cancel reply"
                    return "A"
            elif colors == FIRST:
                if not self.transaction or self.refused:
                    return "done"
                if not self.cancelled:
                    self.phase = "move to Back"
                    return "Down"
                self.phase = "refusal" if self.initial < self.price else "payment"
                return "A"


def prepare(link, initial):
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        cart.call("Save_ResetDirectory")
        cart.store(cart.profile + DUEL_POINTS, initial)
        cart.cpu.mem_write(cart.profile + 0x2E, b"\x01")
        cart.cpu.mem_write(cart.story + 4, b"data/bik01.ws\0")
        # Resume on opposite sides of the counter with the player and actor 5 aligned.
        for actor, z in ((0, -0x23000), (5, -0x34000)):
            cart.cpu.mem_write(cart.story + 0x390 + 12 * actor, struct.pack("<iii", 0x5000, 0, z))
        cart.call("Save_SetVariable", 1, 1)
        before = cart.backup.copy()
        expect("fixture commit", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, initial, before)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        cart.load_copy(1, initial, False, language=1)
        return bytes(cart.backup)


def play(root, price, back_first, transaction, initial):
    phase = "Continue"
    offer = Offer(price, back_first, transaction, initial)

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
        else:
            # Sample each row away from the text and moving cursor.
            action = offer.step(
                crc((6, 136, 208, 184)), crc((153, 48, 245, 97)), crc(CHOICES) == 0xD63A9E37,
                crc((205, 231, 253, 241)), (crc((38, 280, 48, 287)), crc((38, 312, 48, 319))),
            )
            if action == "done":
                return True
            if action:
                time.sleep(0.6)
                press(user, hwnd, action, 0.13)

    if not run_window(root, 125 if transaction else 100, inspect):
        waiting = offer.phase if phase == "offer" else phase
        raise SystemExit(f"timeout waiting for {waiting}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path, help="override the ROM from the linked build")
    parser.add_argument("--price", type=int, choices=QUOTES, default=50)
    parser.add_argument("--back-first", action="store_true", help="expect Back initially, press A there first with --transaction")
    parser.add_argument("--transaction", action="store_true", help="cancel, reopen and check payment or refusal")
    parser.add_argument("--balance", type=int, choices=(50, 100), default=100,
                        help="starting DP (50 with --price 75 expects the edited English refusal)")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="byyp-offer-") as tmp:
        root = Path(tmp)
        shutil.copyfile(args.emulator, root / "melonDS.exe")
        shutil.copyfile(args.rom or args.link / "yugioh2011_eur.nds", root / "test.nds")
        (root / "melonDS.toml").write_text(
            "LimitFPS = true\n[Instance0]\n[Instance0.Keyboard]\nA = 88\nUp = 87\nDown = 83\n[Instance0.Firmware]\nLanguage = 1\n",
            encoding="ascii",
        )
        (root / "test.sav").write_bytes(prepare(args.link, args.balance))
        play(root, args.price, args.back_first, args.transaction, args.balance)
    cursor = "first row"
    if args.back_first:
        cursor = "A on Back, then Up on reopening" if args.transaction else "Back then Up"
    result = ""
    if args.transaction:
        outcome = (f"payment left {args.balance - args.price} DP" if args.balance >= args.price
                   else f"refused and reopened with {args.balance} DP")
        result = f", Back kept {args.balance} DP, {outcome}"
    print(f"melonDS OK: bik01 English offer at {args.price} DP, started with {args.balance} DP, {cursor}{result}")


if __name__ == "__main__":
    main()
