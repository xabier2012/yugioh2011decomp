"""Controls for the New Game starter deck and collection comparisons."""

import struct

import pac
import pytest
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_starter_profile import (
    FIRST_DECK,
    NAMED_SIZE,
    NAMES,
    check_replacement,
    check_saved_cards,
    inventory,
    replace_card,
)
from check_story_save import PROFILES

FIRST, SECOND = 0x1000, 0x1001
INDICES = {FIRST: 4, SECOND: 5}


def test_only_requested_main_slot_changes():
    source = b"abcdefgh" + struct.pack("<6H", 2, FIRST, FIRST, 1, SECOND, 0)
    assert replace_card(source, 1, SECOND) == source[:12] + struct.pack("<H", SECOND) + source[14:]
    for slot in (-1, 2):
        with pytest.raises(SystemExit, match="main index"):
            replace_card(source, slot, SECOND)
    with pytest.raises(SystemExit, match="must change"):
        replace_card(source, 0, FIRST)


@pytest.mark.parametrize("starter", (1, 2))
def test_wrong_starter_with_same_grants(starter):
    source = b"abcdefgh" + struct.pack("<4H", 1, FIRST, 0, 0)
    before = dict.fromkeys(NAMES, source)
    after = before.copy()
    after[NAMES[starter - 1]] = replace_card(source, 0, SECOND)
    archive = pac.pack_pac(list(after.items()))
    check_replacement(before, archive, 0, SECOND, starter)
    with pytest.raises(SystemExit, match="only the requested card"):
        check_replacement(before, archive, 0, SECOND, 3 - starter)


@pytest.mark.parametrize("starter", (0, 3))
def test_invalid_starter(starter):
    with pytest.raises(SystemExit, match="starter must be"):
        check_replacement({}, b"", 0, SECOND, starter)


def decks():
    # The left deck needs two copies across main and side. The right
    # needs three of the neighboring ID across main and extra.
    left = struct.pack("<3I2H116xH58x", 2, 1, 0, FIRST, SECOND, FIRST)
    right = struct.pack("<3I3H144xH28x", 3, 0, 1, FIRST, SECOND, SECOND, SECOND)
    return left, right


def test_shared_copies_and_nibbles():
    expected = bytearray(COLLECTION_SIZE)
    expected[2] = 0x32
    expected[FLAGS + 4:FLAGS + 6] = b"\x09\x09"
    assert inventory(decks(), INDICES) == expected
    assert inventory(decks()[::-1], INDICES) == expected


@pytest.mark.parametrize("cid", [0x0F3C, 0x3FFF])
def test_unavailable_card(cid):
    data = struct.pack("<3IH178x", 1, 0, 0, cid)
    with pytest.raises(SystemExit, match="unavailable"):
        inventory([data], {0x0F3C: 4})


@pytest.mark.parametrize(("offset", "label"), [
    (FIRST_DECK + 24, "name and slot"),
    (FIRST_DECK + 40, "starter 1 cards"),
    (FIRST_DECK + NAMED_SIZE + 46, "starter 2 cards"),
    (COLLECTION + 2, "collection"),
    (COLLECTION + FLAGS + 4, "collection"),
    (COLLECTION + COLLECTION_SIZE - 1, "collection"),
])
def test_saved_card_mismatch(offset, label):
    data = bytearray(65536)
    profile = memoryview(data)[PROFILES[1]:]
    for slot, deck in enumerate(decks()):
        pos = FIRST_DECK + NAMED_SIZE * slot
        profile[pos:pos + 13] = b"\x01Starter Deck"
        profile[pos + 24] = slot
        profile[pos + 28:pos + NAMED_SIZE] = deck
    cards = inventory(decks(), INDICES)
    profile[COLLECTION:COLLECTION + COLLECTION_SIZE] = cards
    check_saved_cards(data, decks(), cards)
    profile[offset] ^= 1
    with pytest.raises(SystemExit, match=label):
        check_saved_cards(data, decks(), cards)
