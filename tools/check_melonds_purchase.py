"""Buy one or two boosters with an optional structure deck in Windows melonDS 1.1 and reload the save."""

import argparse
import struct
import time
import zlib
from collections import Counter
from pathlib import Path

import pac
from card_ids import TABLE
from card_prop import CID_FIRST, CID_MASK, INDEX_MASK
from check_deck_index import expected_deck
from check_display_cells import expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS, RECORD_COUNT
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
BEGINNING = 0x22EAB1D8
RISE = 0xFDE5BEAA
SYNCHRO = 0x7E866FB0
WORMS = 0x9A25E165
EMPTY = 0xE1C09428
PRICES = {150: (0x277742E6, 0x419C2351), 100: (0xB0C985FC, 0x7765107D)}


# Include all five digit positions in the unit price, cart and balance.
WIDE_UNIT = (29, 198, 98, 210)
WIDE_TOTAL = (41, 365, 115, 377)
WIDE_BALANCE = (175, 198, 251, 210)
# Unit price, selected total and remaining balance after one purchase from 10,000 DP.
WIDE_PRICES = {
    9999: (0xFA9A1A79, 0x6DA6D08B, 0x538FBF79),
    10000: (0x5D7D2DE0, 0xC44F2ECA, 0x727609C4),
}


DRAGON = 0x9903FF81
STARTER = 0xAEBDB022
DECK_ICON = (24, 260, 46, 300)
DIGITS = {"0": 0x8FB97834, "1": 0xEC46D9D1, "2": 0xFEFB48BC, "3": 0x17BFA316, "5": 0x3B1FC917}


def starting_balance(price, deck):
    if price in WIDE_PRICES:
        return 10000
    return 3000 if deck else 500


def check_amount(crc, x, y, amount):
    for digit in str(amount):
        expect(f"{amount} DP at x={x}", crc((x, y, x + 11, y + 12)), DIGITS[digit])
        x += 11


def play(root, price, deck_price=None, boosters=1, *, starter=False, split=False, reopen=False, boxes=(6, 32),
         rise_percent=None, price32=150, price_offset=0, total_offset=0):
    beginning = boxes[0] == 1
    worms = boxes[1] == 33
    first_title = BEGINNING if beginning else RISE
    first_mark = 0xEE1D5883 if beginning else 0x938A97AE
    second_title = WORMS if worms else SYNCHRO
    second_mark = 0x1FE2B3A8 if worms else 0x61898A9B
    title = STARTER if starter else DRAGON
    box_icon, selected_icon = (0x6B5DAB0F, 0xDDEC32D2) if starter else (0xC7F72325, 0x9C1FD6D6)
    preview = 0x2710C4B1 if starter else 0xB065EE7F
    wide = price in WIDE_PRICES
    if wide:
        label, total, remaining = WIDE_PRICES[price]
    else:
        label, total = PRICES[price]
    pair = price + price32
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
        ("pack 1", TITLE, BEGINNING, "A" if beginning else "Right"),
    ]
    through_rise = [
        ("pack 2", TITLE, 0x6D565ED5, "Right"),
        ("pack 3", TITLE, 0x16DCA50A, "Right"),
        ("pack 4", TITLE, 0x40901F13, "Right"),
        ("pack 6", TITLE, RISE, "Right" if beginning else "A"),
    ]
    if rise_percent is not None:
        # RISE has already been opened. Only the structure deck notice remains.
        del steps[1]
    if not beginning:
        steps.extend(through_rise)
    steps.extend([
        ("box", (15, 229, 60, 243), 0x60C0D05A if beginning else 0xDB78F314, "A"),
        ("one booster", WIDE_TOTAL if wide else TOTAL, total,
         "Right" if boosters == 2 and not split else "B" if deck_price else "X"),
    ])
    if reopen:
        # The one-box counter fixture unlocks a pack list before the second visit.
        steps = [steps[0], *steps[3:]]
        if not split:
            steps.insert(1, ("pack list", NOTICE, 0xB2B9503C, "A"))
    if boosters == 2 and not split:
        steps.extend([
            ("second slot", TOTAL, total, "A"),
            ("two boosters", TOTAL, 0x21469BE5, "B"),
        ])
    if deck_price:
        if beginning:
            steps.append(("back to list", DECK_ICON, 0x84931E68, "Right"))
            steps.extend(through_rise)
        else:
            steps.append(("back to list", DECK_ICON, 0xB700C13E, "Right"))
        steps.append(("pack 32", TITLE, SYNCHRO, "A" if split and not worms else "Right"))
        if worms:
            steps.append(("pack 33", TITLE, WORMS, "A"))
        if split:
            totals = {200: 0x39C0F936, 250: 0x0F39CA1A, 300: 0x21469BE5}
            steps.extend([
                ("second box", (22, 240, 50, 268), 0xB48193AB if worms else 0x31A96133, "A"),
                ("split cart", TOTAL, totals[pair], "B"),
                ("leave second box", ACTIONS if worms else DECK_ICON, 0x08114582 if worms else 0xB700C13E, "Right"),
            ])
        if not worms:
            steps.append(("pack 33", TITLE, WORMS, "Right"))
        steps.append(("pack 34", TITLE, 0xFEECBAF0, "Right"))
        if reopen:
            steps.append(("empty deck row", TITLE, DRAGON, "X"))
        else:
            steps.extend([
                ("deck title", TITLE, title, "A"),
                ("deck box", DECK_ICON, box_icon, "A"),
                ("mixed cart", DECK_ICON, selected_icon, "X"),
            ])
        steps.append(("open booster", ACTIONS, 0x64D00A80, "A"))
        if boosters == 2:
            steps.extend([
                ("second row", ACTIONS, 0x3D3710F9, "Down"),
                ("open second booster", ACTIONS, 0x64D00A80, "A"),
            ])
        if not reopen:
            steps.append(("view deck", ACTIONS, 0x88DA6DA5, "X"))
        steps.extend([
            ("cards" if reopen else "deck cards", ACTIONS, 0xD7B0A9DA, "B"),
            ("sold out", TITLE, title, None),
        ])
    else:
        steps.extend([
            ("open", ACTIONS, 0x64D00A80, "A"),
            ("cards", ACTIONS, 0xD7B0A9DA, "B"),
            ("back in shop", TITLE, RISE, None),
        ])
    step = 0
    moved = 0.0
    previous_pack = None

    def inspect(user, hwnd, image):
        nonlocal step, moved, previous_pack
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        name, box, expected, key = steps[step]
        if (name in ("second slot", "two boosters") and crc(TITLE) == RISE and crc(TOTAL) == total
                and crc((22, 240, 50, 268)) == 0x938A97AE and crc((64, 240, 89, 268)) == 0xE7B53421):
            # Both slots show 150 DP. Wait for the blinking border before pressing A.
            second = crc((59, 218, 60, 284)) == 0x85AA3ED3
            if name == "two boosters" or not second:
                if time.monotonic() - moved > 2.5:
                    if second:
                        press(user, hwnd, "A", 0.11, keys=BUTTONS)
                        moved = time.monotonic()
                    elif crc((19, 218, 20, 284)) == 0x85AA3ED3:
                        press(user, hwnd, "Right", 0.09, keys=BUTTONS)
                        moved = time.monotonic()
                return
        elif name == "second slot":
            return
        if crc(box) != expected:
            # Retry a missed acknowledgement only while the same unlock notice remains.
            if (name == "Story" and steps[step - 1][1] == NOTICE and time.monotonic() - moved > 2.5
                    and crc(NOTICE) == steps[step - 1][2]):
                press(user, hwnd, "A", 0.11, keys=BUTTONS)
                moved = time.monotonic()
            if (name == "Duelist Menu" and time.monotonic() - moved > 2.5
                    and crc(STORY) == STEPS[4][2] and crc(box) == 0x515D3645):
                press(user, hwnd, "Down", 0.11, keys=BUTTONS)
                moved = time.monotonic()
            if (name == "Get Cards" and time.monotonic() - moved > 2.5
                    and crc(TITLE) == 0x790C5A8C and crc(HELP) == 0xB6134BEB):
                press(user, hwnd, "Down", 0.11, keys=BUTTONS)
                moved = time.monotonic()
            if (name == "pack 1" and time.monotonic() - moved > 2.5
                    and crc(TITLE) == 0x790C5A8C and crc(HELP) == 0x5763B792):
                press(user, hwnd, "A", 0.11, keys=BUTTONS)
                moved = time.monotonic()
            if name in ("back to list", "leave second box") and time.monotonic() - moved > 2.5:
                expected_box = (second_title, second_mark) if name == "leave second box" else (first_title, first_mark)
                if (crc(TITLE), crc((22, 240, 50, 268))) == expected_box:
                    press(user, hwnd, "B", 0.11, keys=BUTTONS)
                    moved = time.monotonic()
            # Retry a missed B only while the deck preview is still open.
            if (name == "sold out" and time.monotonic() - moved > 2.5
                    and crc(TITLE) == preview and crc(ACTIONS) == 0xD7B0A9DA):
                press(user, hwnd, "B", 0.11, keys=BUTTONS)
                moved = time.monotonic()
            # The first title can appear while the shop still ignores input.
            # Only retry a move if the previous pack is still selected.
            strips = (0xA1CD92BF, 0xC7ED9F04, 0x08114582)
            if reopen and split:
                selected = {200: 0x74A8F1E2, 250: 0xB59992DB, 300: 0x08114582}
                strips = (0xA1CD92BF, 0x06DCFC3D if price == 100 else 0xC7ED9F04, selected[pair])
            if (previous_pack is not None and time.monotonic() - moved > 2.5 and crc(TITLE) == previous_pack
                    and crc(ACTIONS) in strips):
                press(user, hwnd, "Right", 0.09, keys=BUTTONS)
                moved = time.monotonic()
            return
        if name == "Story" and crc((55, 197, 196, 211)) != 0x515D3645:
            return
        if rise_percent is not None and name == "pack 6":
            coverage = {7: 0x26E67B8F, 9: 0xFA474109}
            expect(f"{rise_percent}% collected", crc((171, 176, 248, 190)), coverage[rise_percent])
            expect("empty cart", crc(TOTAL), EMPTY)
        if reopen and not split and name == "pack 6":
            expect("reopened balance", crc(BALANCE), 0xA2E840EB)
            expect("98% collected", crc((171, 176, 248, 190)), 0x27C727EB)
            expect("empty cart", crc(TOTAL), EMPTY)
        if reopen and split and name in ("pack 6", "pack 32", "empty deck row"):
            if name == "empty deck row" and crc((210, 312, 246, 325)) != 0x1101C356:
                return
            expect("reopened balance", crc(BALANCE), 0xB5C18943)
            if name == "pack 6":
                expect("9% collected", crc((171, 176, 248, 190)), 0xFA474109)
                expect("empty cart", crc(TOTAL), EMPTY)
                # Before scrolling, packs 6 and 32 are in columns five and six.
                expect("refilled RISE box", crc((180, 313, 198, 324)), 0x9C3B709B)
                expect("refilled Synchro box", crc((220, 313, 238, 324)), 0x9C3B709B)
            elif name == "pack 32":
                expect("first selection retained", crc(TOTAL), total)
            else:
                check_amount(crc, 63, 365, pair)
        if name in ("box", "one booster", "second slot", "two boosters", "second box", "split cart"):
            expect("pack title", crc(TITLE), second_title if name in ("second box", "split cart") else first_title)
            unit = PRICES[price32][0] if name in ("second box", "split cart") else label
            left, top, right, bottom = WIDE_UNIT if wide else (52, 198, 98, 210)
            expect("unit price", crc((left + price_offset, top, right + price_offset, bottom)), unit)
            balance = 0xAF48C460 if deck_price else 0x01173829
            if reopen:
                balance = 0xB5C18943 if split else 0xA2E840EB
            expect("starting DP", crc(WIDE_BALANCE if wide else BALANCE), 0xC1CEA4C5 if wide else balance)
        if beginning and name == "one booster":
            expect("pack 1 check mark", crc((22, 240, 50, 268)), first_mark)
        if beginning and name == "pack 32":
            expect("pack 1 retained", crc(TOTAL), total)
        if worms and name == "leave second box":
            expect("returned to pack 33", crc(TITLE), WORMS)
            expect("retained both boosters", crc(TOTAL), 0x21469BE5)
        if name == "split cart":
            expect("second box check mark", crc((22, 240, 50, 268)), second_mark)
        if name == "two boosters":
            expect("first check mark", crc((22, 240, 50, 268)), 0x938A97AE)
            expect("second check mark", crc((64, 240, 89, 268)), 0x6B7CAD32)
        if name == "mixed cart":
            expect("deck title", crc(TITLE), title)
            # Keep the action strip separate from the four changing digits.
            if crc((118, 360, 245, 380)) != 0x54113F1C:
                return
            check_amount(crc, 40, 198, deck_price)
            check_amount(crc, 52 + total_offset, 365, deck_price + boosters * price)
        if name == "sold out" and crc((210, 312, 246, 325)) != 0x1101C356:
            return
        if key is None:
            if crc(TOTAL) == EMPTY and crc(ACTIONS) == 0xA1CD92BF:
                if wide:
                    expect("remaining DP", crc(WIDE_BALANCE), remaining)
                if reopen and split:
                    balances = {200: 0x01173829, 250: 0x5C873917, 300: 0x5F3C9BCB}
                    expect("balance after two boosters", crc(BALANCE), balances[pair])
                elif reopen:
                    expect("200 DP remaining", crc(BALANCE), 0x44214708)
                if split:
                    if beginning:
                        # Pack 1 has scrolled off screen. RISE is still visible and untouched.
                        expect("50 RISE boosters left", crc((60, 313, 78, 324)), 0x9C3B709B)
                    else:
                        expect("49 RISE boosters left", crc((60, 313, 78, 324)), 0x4FBFB696)
                    x = 140 if worms else 100
                    expect("49 boosters left in second box", crc((x, 313, x + 18, 324)), 0x4FBFB696)
                elif boosters == 2:
                    expect("48 boosters left", crc((60, 313, 78, 324)), 0x507E131E)
                return True
            return
        # Returning to the list matches an icon, so keep the title separately.
        previous_pack = crc(TITLE) if key == "Right" and name != "one booster" else None
        delays = {"Continue": 1.5, "Story": 1.5, "Duelist Menu": 1.5, "pack 1": 3.0,
                  "back to list": 1.5, "leave second box": 1.5}
        if beginning or worms:
            delays["deck title"] = 1.6
        time.sleep(delays.get(name, 0.8))
        press(user, hwnd, key, 0.09 if key == "Right" else 0.11, keys=BUTTONS)
        retry = key in ("Right", "B") or name in (
            "Story", "structure deck", "pack list", "turbo deck", "Get Cards", "second slot")
        moved = time.monotonic() if retry else 0.0
        step += 1

    if not run_window(root, 150 if boosters == 2 else 120, inspect):
        raise SystemExit(f"timeout waiting for {steps[step][0]}")


def structure_cards(files, cards, starter):
    """Translate the delivered lists to save indices, preserving duplicates."""
    decks = dict(pac.parse_pac(files["Data_arc_pac/deck.pac"]))
    deck = expected_deck(decks["sd_starter10.ydc" if starter else "sd01_dragon.ydc"])
    main, side, extra = struct.unpack_from("<3I", deck)
    expect("structure deck counts", (main, side), (40, 0))
    cids = struct.unpack_from("<40H", deck, 12)
    if starter:
        expect("tested Starter Deck sizes", extra in (3, 4), True)
        cids += struct.unpack_from(f"<{extra}H", deck, 0xA2)
    ids = TABLE.unpack(cards["card_intid.bin"])
    return Counter(ids[(cid & CID_MASK) - CID_FIRST] & INDEX_MASK for cid in cids)


# Start with one miss at every tier for RISE, two for the unpurchased Synchro box.
COUNTERS = {6: 0x54, 32: 0xA8}


def check_cards(before, after, packs, deck=None, boosters=1, *, split=False, repeat=False, counters=None,
                overlap=None, boxes=(6, 33)):
    """Count copies, including repeated draws, independently of the shop RNG."""
    if overlap is None:
        boxes = (6, 32) if split else (6,)
    received = {}
    owned = set()
    for index in range(RECORD_COUNT):
        offset = COLLECTION + index // 2
        shift = 4 * (index % 2)
        old = before[offset] >> shift & 15
        new = after[offset] >> shift & 15
        if not repeat:
            expect("empty starting collection", old, 0)
        if new:
            owned.add(index)
            expect(f"acquisition flags {index}", after[COLLECTION + FLAGS + index] & 0x19, 0x19)
        if repeat:
            expect(f"retained copies {index}", new >= old, True)
            new -= old
        if deck:
            new -= deck.get(index, 0)
            expect(f"deck copies {index}", new >= 0, True)
        if new:
            if overlap is not None:
                # A card can belong to both pools. Check exact multiplicities below.
                expect(f"card {index} in either box", packs[8 * index + 3] == boxes[0]
                       or packs[8 * index + 4] == boxes[1], True)
            elif split:
                # These two pools are disjoint in BYYP. Reject ambiguous edits.
                matches = (packs[8 * index + 3] == 6) + (packs[8 * index + 4] == 32)
                expect(f"card {index} matches one box", matches, 1)
            else:
                expect(f"card {index} primary pack", packs[8 * index + 3], 6)
            received[index] = new
    expect("delivered copies", sum(received.values()), 5 * boosters)
    # The deck can supply a card that also appears in a booster.
    if overlap is not None:
        expect(f"combined draws from packs {boxes}", received, overlap)
    for slot, pack in enumerate(boxes):
        pool = {i for i, value in enumerate(packs[3 + slot::8]) if value == pack}
        if split:
            expect(f"pack {pack} copies", sum(received[i] for i in pool.intersection(received)), 5)
        coverage = len(pool.intersection(owned)) * 100 // len(pool)
        row = 0x2264 + 4 * (pack - 1)
        counter = 0
        if counters:
            # With an empty collection, the fourth and fifth cards clear the drawn tier.
            rarity, = check_rarities(received, packs, None)
            tier = 5 - rarity
            counter = COUNTERS[6]
            if counters == "pack":
                counter &= ~(3 << (2 * tier))
            expect("pack 32 counters unchanged", after[0x22E1], COUNTERS[32])
        expect(f"pack {pack} after purchase", after[row:row + 4], bytes([1, counter, coverage, 0]))
    return received


def check_purchase(cart, output, packs, price, *, deck=None, deck_price=0, boosters=1,
                   starter=False, split=False, counters=None, overlap=None, boxes=(6, 33), existing_rise=False):
    balance = starting_balance(price, deck)
    remaining = balance - boosters * price - deck_price
    # Continue writes copy 0. The purchase replaces copy 1 without a story write.
    menu = bytearray(output)
    for offset, size in ((DIRECTORIES[1], DIR_SIZE), (PROFILES[1], PROFILE_SIZE)):
        menu[offset:offset + size] = cart.backup[offset:offset + size]
    check_save(cart.backup, menu)
    word, = struct.unpack_from("<I", output, DIRECTORIES[1] + 4)
    expect("purchase generation and slots", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1), (3, 1, 1))
    before, after = (output[p:p + PROFILE_SIZE] for p in PROFILES)
    expect("starting balance", struct.unpack_from("<I", before, DUEL_POINTS)[0], balance)
    if existing_rise:
        expect("saved coverage before entering shop", before[0x2278:0x227C], bytes([1, 0, 9, 0]))
        start = PROFILES[1] + COLLECTION
        expect("collection before entering shop", before[COLLECTION:COLLECTION + COLLECTION_SIZE] ==
               cart.backup[start:start + COLLECTION_SIZE], True)
    else:
        expect("new pack 6", before[0x2278:0x227C], bytes([4, COUNTERS[6] if counters else 0, 0, 1]))
    if counters:
        expect("pack 5 locked", before[0x2274], 0)
        expect("pack 32 control", before[0x22E1], COUNTERS[32])
    if overlap is not None:
        if boxes[0] == 1:
            expect("new pack 1", before[0x2264:0x2268], bytes([4, 0, 0, 0]))
            expect("unopened pack 6", after[0x2278:0x227C], before[0x2278:0x227C])
        offset = 0x2264 + 4 * (boxes[1] - 1)
        expect(f"available pack {boxes[1]}", before[offset:offset + 4], bytes([1, 0, 0, 0]))
    if split:
        expect("available pack 32", before[0x22E0:0x22E4], bytes([1, 0, 0, 0]))
    expect("profile CRC", int.from_bytes(after[-4:], "little"), zlib.crc32(after[:-4]))
    expect("payment", struct.unpack_from("<I", after, DUEL_POINTS)[0], remaining)
    if deck:
        row = 0x23A4 if starter else 0x2354
        expect("deck available", before[row:row + 4], bytes([4, 0, 0, 1]))
        expect("deck purchased", after[row:row + 4], bytes([1, 0, 0, 0]))
        expect("structure selection cleared", after[0x2815], 0)
        expect("rotation, age and stock", after[0x3324:0x3327], bytes([21 if starter else 1, 0, 0]))
    received = check_cards(before, after, packs, deck, boosters, split=split, counters=counters,
                           repeat=existing_rise, overlap=overlap, boxes=boxes)
    cart.backup[:] = output
    cart.load_copy(1, remaining, False, language=1)
    loaded = cart.cpu.mem_read(cart.profile, PROFILE_SIZE)
    if deck:
        for offset, size in ((row, 4), (0x2815, 1), (0x3324, 3)):
            expect(f"reloaded deck state {offset:#x}", loaded[offset:offset + size], after[offset:offset + size])
    reloaded = check_cards(before, loaded, packs, deck, boosters, split=split, counters=counters,
                           repeat=existing_rise, overlap=overlap, boxes=boxes)
    expect("reloaded cards", reloaded, received)
    return received


def check_repeat(cart, output, packs, price, price32=150):
    """The second boot buys two boosters without another unlock or deck purchase."""
    # The profile switches to copy 0. Both stories and the previous profile must survive.
    expected = bytearray(cart.backup)
    for offset, size, tag in ((DIRECTORIES[0], 0x3D0, b"FAT_"), (PROFILES[0], PROFILE_SIZE, b"SYS_")):
        data = output[offset:offset + size]
        expect("repeat section", data[:4], tag)
        expect("repeat CRC", int.from_bytes(data[-4:], "little"), zlib.crc32(data[:-4]))
        expected[offset:offset + size] = data
    expect("only directory and profile 0 changed", output == expected, True)
    word, = struct.unpack_from("<I", output, DIRECTORIES[0] + 4)
    expect("repeat generation and slots", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1), (4, 0, 1))
    before = cart.backup[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    after = output[PROFILES[0]:PROFILES[0] + PROFILE_SIZE]
    remaining = 700 - price - price32
    expect("reopened balance", struct.unpack_from("<I", before, DUEL_POINTS)[0], 700)
    expect("repeat payment", struct.unpack_from("<I", after, DUEL_POINTS)[0], remaining)
    received = check_cards(before, after, packs, boosters=2, split=True, repeat=True)
    cart.backup[:] = output
    cart.load_copy(0, remaining, False, language=1, story_index=1)
    loaded = cart.cpu.mem_read(cart.profile, PROFILE_SIZE)
    for profile in (after, loaded):
        expect("deck still sold out", profile[0x3324:0x3327], bytes([1, 0, 0]))
        expect("deck row", profile[0x2354:0x2358], bytes([1, 0, 0, 0]))
        expect("rotation selected again", profile[0x2815], 1)
    expect("repeat reload", check_cards(before, loaded, packs, boosters=2, split=True, repeat=True), received)
    return received


def check_rarities(received, packs, tier, boosters=1, *, slot=0):
    """The save pools the draws. A card can occur once per booster."""
    expect("copy limit per card", all(1 <= count <= boosters for count in received.values()), True)
    rarities = sorted(packs[8 * index + slot] for index, count in received.items() for _ in range(count))
    expect("four distinct commons per booster", (len(rarities), rarities.count(0)), (5 * boosters, 4 * boosters))
    allowed = (2, 3, 4) if not tier else (5 - tier,)
    for rarity in rarities[-boosters:]:
        expect(f"fifth rarity {rarity} in {allowed}", rarity in allowed, True)
    return rarities[-boosters:]


def split_rarities(received, packs, tier, tier32):
    first = {i: count for i, count in received.items() if packs[8 * i + 3] == 6}
    second = {i: count for i, count in received.items() if packs[8 * i + 4] == 32}
    return check_rarities(first, packs, tier) + check_rarities(second, packs, tier32, slot=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("link", type=Path)
    parser.add_argument("--price", type=int, choices=(*PRICES, *WIDE_PRICES), default=150,
                        help="pack 6 price (9999 and 10000 start with 10000 DP)")
    parser.add_argument("--price-offset", type=int, choices=(0, -4), default=0,
                        help="horizontal offset in pixels of the single booster price and DP suffix")
    parser.add_argument("--total-offset", type=int, choices=(0, -4), default=0,
                        help="horizontal offset in pixels of the four-digit mixed order total")
    parser.add_argument("--tier", type=int, choices=(1, 2, 3), help="expect this pack 6 tier override")
    parser.add_argument("--tier32", type=int, choices=(1, 2, 3), help="expect this pack 32 tier with --split")
    parser.add_argument("--reopen-price", type=int, choices=PRICES,
                        help="restart after --split and buy both boosters again at this pack 6 price")
    parser.add_argument("--reopen-price32", type=int, choices=PRICES,
                        help="expect this pack 32 price on the second visit (default 150)")
    parser.add_argument("--rom", type=Path, help="run a rebuilt PAC ROM with this link")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--counters", choices=("row", "pack"), help="test counter writes with pack 5 locked")
    choice.add_argument("--split", action="store_true", help="buy packs 6 and 32 with Dragon's Roar")
    choice.add_argument("--starter", action="store_true", help="buy Starter Deck with its extra cards for 2000 DP")
    choice.add_argument("--deck-price", type=int, choices=(2000, 1000), help="also buy Dragon's Roar")
    parser.add_argument("--boosters", type=int, choices=(1, 2), help="buy two with Dragon's Roar")
    args = parser.parse_args()
    if args.reopen_price32 and not args.reopen_price:
        parser.error("--reopen-price32 requires --reopen-price")
    if args.reopen_price and not args.split:
        parser.error("--reopen-price requires --split")
    if args.split:
        if args.boosters == 1:
            parser.error("--split requires two boosters")
        args.boosters = 2
        args.deck_price = 2000
    elif args.tier32:
        parser.error("--tier32 requires --split")
    args.boosters = args.boosters or 1
    if args.starter:
        if args.boosters != 1:
            parser.error("--starter uses one booster")
        args.deck_price = 2000
    if args.boosters == 2 and not args.deck_price:
        parser.error("two boosters require --deck-price in this shop route")
    if args.price_offset and args.deck_price:
        parser.error("--price-offset uses a single booster")
    if args.total_offset and not args.deck_price:
        parser.error("--total-offset requires a mixed order")
    if args.deck_price and args.price != 150:
        parser.error("the mixed order uses a 150 DP booster")
    files = pac.nitrofs_files((args.rom or args.link / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    packs = cards["card_pack.bin"]
    order = structure_cards(files, cards, args.starter) if args.deck_price else None
    balance = starting_balance(args.price, order)
    cost = args.boosters * args.price + (args.deck_price or 0)
    deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
    save = start(args.link, deck, salida=True, pack_total=50, balance=balance,
                 structure_deck=21 if args.starter else 1, pack_counters=COUNTERS if args.counters else None)
    with field_session(args.emulator, args.link, save, trade=True, resume=True, keys=BUTTONS,
                       rom=args.rom) as (cart, root, path):
        play(root, args.price, args.deck_price, args.boosters, starter=args.starter, split=args.split,
             price_offset=args.price_offset, total_offset=args.total_offset)
        received = check_purchase(cart, path.read_bytes(), packs, args.price,
                                  deck=order, deck_price=args.deck_price or 0, boosters=args.boosters,
                                  starter=args.starter, split=args.split, counters=args.counters)
        if args.counters:
            value = cart.backup[PROFILES[1] + 0x2279]
            print(f"Pack 6 counters by {args.counters}: {COUNTERS[6]:#04x} -> {value:#04x}, pack 32 unchanged")
        if args.reopen_price:
            # Restart on the same cartridge without regenerating or patching the fixture.
            price32 = args.reopen_price32 or 150
            play(root, args.reopen_price, 2000, 2, split=True, reopen=True, price32=price32)
            repeat = check_repeat(cart, path.read_bytes(), packs, args.reopen_price, price32)
            fifth = split_rarities(repeat, packs, args.tier, args.tier32)
            print(f"Second boot: 50 per box, deck sold out, 700 - {args.reopen_price} - {price32} = "
                  f"{700 - args.reopen_price - price32} DP, fifth-card rarities {fifth}")
    if args.split:
        rarities = split_rarities(received, packs, args.tier, args.tier32)
    else:
        rarities = check_rarities(received, packs, args.tier, args.boosters)
    print(f"{args.link} melonDS purchase OK: {balance} - {cost} = {balance - cost} DP, "
          f"{sum(order.values()) if order else 0} deck cards, booster copies {received}, "
          f"fifth-card rarities {rarities}, profile reloaded, story intact")


if __name__ == "__main__":
    main()
