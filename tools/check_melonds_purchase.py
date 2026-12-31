"""Buy one RISE OF DESTINY booster in Windows melonDS 1.1 and reload its isolated save."""

import argparse
import struct
import time
import zlib
from pathlib import Path

import pac
from check_display_cells import expect
from check_exchange_menu import COLLECTION, FLAGS, RECORD_COUNT
from check_melonds_exchange import KEYS, NOTICE, STEPS, STORY, field_session, press
from check_melonds_menu_save import check_save
from check_melonds_shop import start
from check_melonds_title import HEIGHT, WIDTH, run_window
from check_story_save import DIR_SIZE, DIRECTORIES, DUEL_POINTS, PROFILE_SIZE, PROFILES

BUTTONS = {**KEYS, "X": (67, 0x2E)}
TITLE = (0, 0, 256, 22)
HELP = (13, 136, 157, 150)
TOTAL = (66, 365, 115, 377)
BALANCE = (193, 198, 251, 210)
ACTIONS = (10, 360, 245, 380)
RISE = 0xFDE5BEAA
EMPTY = 0xE1C09428
PRICES = {150: (0x277742E6, 0x419C2351), 100: (0xB0C985FC, 0x7765107D)}


def play(root, price):
    label, total = PRICES[price]
    # Match the English captions, not the animated NEW markers or random cards.
    steps = [
        ("Continue", STEPS[0][1], STEPS[0][2], "A"),
        ("pack", NOTICE, STEPS[1][2], "A"),
        ("structure deck", NOTICE, STEPS[2][2], "A"),
        ("Story", STORY, STEPS[4][2], "Down"),
        ("Duelist Menu", (55, 197, 196, 211), 0x738047C9, "A"),
        ("deck", HELP, 0x3B6241BA, "Down"),
        ("turbo deck", HELP, 0xB6134BEB, "Down"),
        ("Get Cards", HELP, 0x5763B792, "A"),
        ("pack 1", TITLE, 0x22EAB1D8, "Right"),
        ("pack 2", TITLE, 0x6D565ED5, "Right"),
        ("pack 3", TITLE, 0x16DCA50A, "Right"),
        ("pack 4", TITLE, 0x40901F13, "Right"),
        ("pack 6", TITLE, RISE, "A"),
        ("box", (15, 229, 60, 243), 0xDB78F314, "A"),
        ("one booster", TOTAL, total, "X"),
        ("open", ACTIONS, 0x64D00A80, "A"),
        ("cards", ACTIONS, 0xD7B0A9DA, "B"),
        ("back in shop", TITLE, RISE, None),
    ]
    step = 0
    moved = 0.0

    def inspect(user, hwnd, image):
        nonlocal step, moved
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        name, box, expected, key = steps[step]
        if crc(box) != expected:
            # The first title can appear while the shop still ignores input.
            # Only retry a move if the previous pack is still selected.
            if (moved and time.monotonic() - moved > 2.5 and crc(TITLE) == steps[step - 1][2]
                    and crc(ACTIONS) == 0xA1CD92BF):
                press(user, hwnd, "Right", 0.09, keys=BUTTONS)
                moved = time.monotonic()
            return
        if name == "Story" and crc((55, 197, 196, 211)) != 0x515D3645:
            return
        if name in ("box", "one booster"):
            expect("pack title", crc(TITLE), RISE)
            expect("unit price", crc((52, 198, 98, 210)), label)
            expect("500 DP", crc(BALANCE), 0x01173829)
        if key is None:
            if crc(TOTAL) == EMPTY and crc(ACTIONS) == 0xA1CD92BF:
                return True
            return
        time.sleep({"Continue": 1.5, "Story": 1.5, "pack 1": 3.0}.get(name, 0.8))
        press(user, hwnd, key, 0.09 if key == "Right" else 0.11, keys=BUTTONS)
        moved = time.monotonic() if key == "Right" else 0.0
        step += 1

    if not run_window(root, 120, inspect):
        raise SystemExit(f"timeout waiting for {steps[step][0]}")


def check_cards(before, after, packs):
    """Count copies, including repeated draws, independently of the shop RNG."""
    received = {}
    for index in range(RECORD_COUNT):
        offset = COLLECTION + index // 2
        shift = 4 * (index % 2)
        old = before[offset] >> shift & 15
        new = after[offset] >> shift & 15
        expect("empty starting collection", old, 0)
        if new:
            expect(f"card {index} primary pack", packs[8 * index + 3], 6)
            expect(f"acquisition flags {index}", after[COLLECTION + FLAGS + index] & 0x19, 0x19)
            received[index] = new
    expect("delivered copies", sum(received.values()), 5)
    coverage = len(received) * 100 // packs[3::8].count(6)
    expect("pack 6 after purchase", after[0x2278:0x227C], bytes([1, 0, coverage, 0]))
    return received


def check_purchase(cart, output, packs, price):
    # Continue writes copy 0. The purchase replaces copy 1 without a story write.
    menu = bytearray(output)
    for offset, size in ((DIRECTORIES[1], DIR_SIZE), (PROFILES[1], PROFILE_SIZE)):
        menu[offset:offset + size] = cart.backup[offset:offset + size]
    check_save(cart.backup, menu)
    word, = struct.unpack_from("<I", output, DIRECTORIES[1] + 4)
    expect("purchase generation and slots", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1), (3, 1, 1))
    before, after = (output[p:p + PROFILE_SIZE] for p in PROFILES)
    expect("starting balance", struct.unpack_from("<I", before, DUEL_POINTS)[0], 500)
    expect("new pack 6", before[0x2278:0x227C], b"\x04\0\0\x01")
    expect("profile CRC", int.from_bytes(after[-4:], "little"), zlib.crc32(after[:-4]))
    expect("payment", struct.unpack_from("<I", after, DUEL_POINTS)[0], 500 - price)
    received = check_cards(before, after, packs)
    cart.backup[:] = output
    cart.load_copy(1, 500 - price, False, language=1)
    loaded = cart.cpu.mem_read(cart.profile, PROFILE_SIZE)
    expect("reloaded cards", check_cards(before, loaded, packs), received)
    return received


def check_rarities(received, packs, tier):
    """The first four cards are distinct commons. Slot zero supplies the fifth."""
    rarities = sorted(packs[8 * index] for index in received)
    expect("four distinct commons and a fifth card", (len(rarities), rarities[:4]), (5, [0] * 4))
    allowed = (2, 3, 4) if not tier else (5 - tier,)
    expect(f"fifth rarity {rarities[4]} in {allowed}", rarities[4] in allowed, True)
    return rarities[4]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("link", type=Path)
    parser.add_argument("--price", type=int, choices=PRICES, default=150)
    parser.add_argument("--tier", type=int, choices=(1, 2, 3), help="expect this pack 6 tier override")
    args = parser.parse_args()
    rom = (args.link / "yugioh2011_eur.nds").read_bytes()
    packs = dict(pac.parse_pac(pac.nitrofs_files(rom)["Data_arc_pac/bin2.pac"]))["card_pack.bin"]
    deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
    save = start(args.link, deck, salida=True, pack_total=50, balance=500, structure_deck=1)
    with field_session(args.emulator, args.link, save, trade=True, resume=True, keys=BUTTONS) as (cart, root, path):
        play(root, args.price)
        received = check_purchase(cart, path.read_bytes(), packs, args.price)
    rarity = check_rarities(received, packs, args.tier)
    print(f"{args.link} melonDS purchase OK: 500 - {args.price} = {500 - args.price} DP, "
          f"five copies {received}, fifth rarity {rarity}, profile reloaded, story intact")


if __name__ == "__main__":
    main()
