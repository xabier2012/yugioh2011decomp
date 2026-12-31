"""Negative controls for the New Game to shop duel comparison."""

import struct

import pytest
from check_deck_redirect import DECK_SIZE, DECK_START, SETUP_SIZE
from check_melonds_shop import EXTRA, starter_hand
from check_shop_mirror import compare_loan
from check_starter_duel import compare_setup


def test_hand_waits_for_the_deal_and_rejects_the_wrong_first_card():
    regions = {
        (0, 0, 180, 18): 0x79EFE1D0,
        (25, 215, 44, 246): 0x3F098603,
        (211, 327, 234, 356): 0xB513F646,
        (92, 362, 187, 383): 0,
        EXTRA: 0x39722EE4,
        (68, 362, 91, 383): 0x1683E972,
    }
    assert not starter_hand(regions.get, 0x22BD)
    regions[92, 362, 187, 383] = 0x898D6678
    assert starter_hand(regions.get, 0x2279)
    with pytest.raises(SystemExit, match="starter first card"):
        starter_hand(regions.get, 0x22BD)
    regions[68, 362, 91, 383] = 0xD52C79B1
    assert starter_hand(regions.get, 0x22BD)
    assert not starter_hand(regions.get, 0x20CE)
    regions[68, 362, 91, 383] = 0xDBBC2F45
    regions[92, 362, 187, 383] = 0xDDD1530E
    with pytest.raises(SystemExit, match="player extra deck"):
        starter_hand(regions.get, 0x20CE)
    regions[35, 350, 44, 359] = 0xB5920098
    assert starter_hand(regions.get, 0x20CE)


@pytest.mark.parametrize("offset", [0x460, DECK_START + 14, DECK_START + DECK_SIZE + 12])
def test_setup_rejects_other_changes(offset):
    before = bytearray(SETUP_SIZE)
    struct.pack_into("<H", before, DECK_START + 12, 0x1B31)
    after = before.copy()
    after[0x2E4] = 1
    struct.pack_into("<H", after, DECK_START + 12, 0x22BD)
    compare_setup(before, after)
    after[offset] = 1
    with pytest.raises(SystemExit, match="only player identity"):
        compare_setup(before, after)


@pytest.mark.parametrize("offset", [0xD8, 0x2E4, 0x2D4, DECK_START + DECK_SIZE + 12])
def test_loan_checks_identity_marker_and_both_decks(offset):
    before = bytearray(SETUP_SIZE)
    before[0x1E5] = 1
    before[0x222:0x226] = b"Deck"
    before[0x2D6] = 3
    before[DECK_START + DECK_SIZE + 12] = 4
    after = before.copy()
    after[0x1E4] = 1
    after[0x1E8:0x1EC] = b"Deck"
    after[0x2D4] = 3
    after[DECK_START + 12] = 4
    compare_loan(before, after)
    after[offset] ^= 1
    with pytest.raises(SystemExit, match="only the player's deck"):
        compare_loan(before, after)
