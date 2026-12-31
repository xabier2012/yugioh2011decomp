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
    parse_args,
    replace_cards,
)
from check_story_save import PROFILES

FIRST, SECOND = 0x1000, 0x1001
INDICES = {FIRST: 4, SECOND: 5}


def test_only_requested_main_slot_changes():
    source = b"abcdefgh" + struct.pack("<6H", 2, FIRST, FIRST, 1, SECOND, 0)
    assert replace_cards(source, [("main", 1, SECOND)]) == source[:12] + struct.pack("<H", SECOND) + source[14:]
    for slot in (-1, 2):
        with pytest.raises(SystemExit, match="main index"):
            replace_cards(source, [("main", slot, SECOND)])
    with pytest.raises(SystemExit, match="must change"):
        replace_cards(source, [("main", 0, FIRST)])


@pytest.mark.parametrize("starter", (1, 2))
def test_wrong_starter_with_same_grants(starter):
    source = b"abcdefgh" + struct.pack("<4H", 1, FIRST, 0, 0)
    before = dict.fromkeys(NAMES, source)
    after = before.copy()
    edits = [("main", 0, SECOND)]
    after[NAMES[starter - 1]] = replace_cards(source, edits)
    archive = pac.pack_pac(list(after.items()))
    check_replacement(before, archive, edits, starter)
    with pytest.raises(SystemExit, match="only the requested card"):
        check_replacement(before, archive, edits, 3 - starter)


@pytest.mark.parametrize("starter", (0, 3))
def test_invalid_starter(starter):
    with pytest.raises(SystemExit, match="starter must be"):
        check_replacement({}, b"", [("main", 0, SECOND)], starter)


def test_extra_then_side_in_file_order():
    source = b"abcdefgh" + struct.pack("<7H", 1, FIRST, 2, FIRST, SECOND, 1, SECOND)
    edits = [("side", 0, FIRST), ("extra", 0, SECOND)]
    result = replace_cards(source, edits)
    assert result == source[:8] + struct.pack("<7H", 1, FIRST, 2, SECOND, SECOND, 1, FIRST)
    assert replace_cards(source, edits[::-1]) == result


@pytest.mark.parametrize(("edits", "message"), [
    ([], "at least one"),
    ([("extra", -1, FIRST)], "extra index"),
    ([("extra", 1, FIRST)], "extra index"),
    ([("side", 0, FIRST)], "side index"),
    ([("other", 0, FIRST)], "unknown deck section"),
    ([("extra", 0, FIRST), ("extra", 0, SECOND)], "duplicate edit"),
])
def test_bad_section_edit(edits, message):
    source = b"abcdefgh" + struct.pack("<5H", 1, FIRST, 1, SECOND, 0)
    with pytest.raises(SystemExit, match=message):
        replace_cards(source, edits)


def test_combined_command_and_main_shorthand():
    args = parse_args([
        "base", "pac", "--starter", "2", "--replace", "extra", "0", "0x1E11", "--replace", "side", "0", "0x137C",
    ])
    assert args.starter == 2 and args.slot is args.cid is None
    assert args.replace == [("extra", 0, 0x1E11), ("side", 0, 0x137C)]
    args = parse_args(["base", "pac", "0", "0x22BD"])
    assert (args.starter, args.slot, args.cid, args.replace) == (1, 0, 0x22BD, [])


@pytest.mark.parametrize("options", ["", "3", "--replace extra x 0x1E11"])
def test_bad_command(options):
    with pytest.raises(SystemExit):
        parse_args(["base", "pac", *options.split()])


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
    (FIRST_DECK + NAMED_SIZE + 28 + 0x84, "starter 2 cards"),
    (FIRST_DECK + NAMED_SIZE + 28 + 0xA2, "starter 2 cards"),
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
