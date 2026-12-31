"""Check the purchase verifier without a ROM, save or native window."""

import struct
import zlib
from unittest.mock import Mock

import check_melonds_purchase as shop
import pytest
from check_melonds_purchase import (
    COLLECTION,
    DIRECTORIES,
    DUEL_POINTS,
    FLAGS,
    PROFILE_SIZE,
    PROFILES,
    RECORD_COUNT,
    check_purchase,
)
from check_story_save import STORIES


@pytest.fixture
def purchase():
    cart = Mock()
    cart.backup = bytearray(65536)
    output = cart.backup.copy()
    packs = bytearray(8 * RECORD_COUNT)
    for index in range(1, 54):
        packs[8 * index + 3] = 6
    for i, offset in enumerate(DIRECTORIES):
        output[offset:offset + 4] = b"FAT_"
        word = ((2 + i) << 20) | (i << 24) | (1 << 27)
        struct.pack_into("<I", output, offset + 4, word)
    for i, offset in enumerate(PROFILES):
        output[offset:offset + 4] = b"SYS_"
        struct.pack_into("<I", output, offset + DUEL_POINTS, 500 - 150 * i)
        output[offset + 0x2278:offset + 0x227C] = bytes([1, 0, 7, 0] if i else [4, 0, 0, 1])
    start = PROFILES[1] + COLLECTION
    output[start:start + 3] = bytes([0x20, 0x11, 0x01])
    output[start + FLAGS + 1:start + FLAGS + 5] = bytes([0x19] * 4)
    for offset in PROFILES:
        end = offset + PROFILE_SIZE - 4
        struct.pack_into("<I", output, end, zlib.crc32(output[offset:end]))
    cart.cpu.mem_read.return_value = output[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    return cart, output, packs


def test_repeated_card_counts_twice_but_only_once_for_coverage(purchase):
    cart, output, packs = purchase
    assert check_purchase(cart, output, packs, 150) == {1: 2, 2: 1, 3: 1, 4: 1}
    cart.load_copy.assert_called_once_with(1, 350, False, language=1)


@pytest.mark.parametrize("offset, message", [
    (STORIES[1], "unchanged cartridge"),
    (PROFILES[1] + COLLECTION, "profile CRC"),
    (DIRECTORIES[1] + 7, "generation and slots"),
])
def test_bad_cartridge(purchase, offset, message):
    cart, output, packs = purchase
    output[offset] ^= 1
    with pytest.raises(SystemExit, match=message):
        check_purchase(cart, output, packs, 150)


def test_wrong_price_or_pack(purchase):
    cart, output, packs = purchase
    with pytest.raises(SystemExit, match="payment"):
        check_purchase(cart, output, packs, 100)
    packs[8 + 3] = 5
    with pytest.raises(SystemExit, match="primary pack"):
        check_purchase(cart, output, packs, 150)


@pytest.mark.parametrize("offset, message", [
    (COLLECTION, "delivered copies"),
    (COLLECTION + FLAGS + 1, "acquisition flags"),
    (0x227A, "pack 6 after purchase"),
])
def test_reload_loses_cards_or_progress(purchase, offset, message):
    cart, output, packs = purchase
    cart.cpu.mem_read.return_value[offset] = 0
    with pytest.raises(SystemExit, match=message):
        check_purchase(cart, output, packs, 150)


@pytest.mark.parametrize("tier", [1, 2, 3])
def test_fifth_rarity_is_independent_of_collection_order(tier):
    packs = bytearray(8 * 6)
    packs[8 * 2] = 5 - tier
    cards = dict.fromkeys(range(1, 6), 1)
    assert shop.check_rarities(cards, packs, None) == 5 - tier
    assert shop.check_rarities(cards, packs, tier) == 5 - tier
    with pytest.raises(SystemExit, match="fifth rarity"):
        shop.check_rarities(cards, packs, tier % 3 + 1)
    packs[8 * 3] = 3
    with pytest.raises(SystemExit, match="distinct commons"):
        shop.check_rarities(cards, packs, tier)


@pytest.mark.parametrize("price", [1000, 2000])
def test_mixed_order_subtracts_the_whole_deck_before_counting_boosters(purchase, price):
    cart, output, packs = purchase
    # Twenty pairs outside pack 6 plus the five booster copies.
    deck = dict.fromkeys(range(60, 80), 2)
    start = PROFILES[1] + COLLECTION
    output[start + 30:start + 40] = bytes([0x22] * 10)
    output[start + FLAGS + 60:start + FLAGS + 80] = bytes([0x19] * 20)
    output[PROFILES[1] + 0x3324] = 1
    for i, offset in enumerate(PROFILES):
        output[offset + 0x2354:offset + 0x2358] = bytes([1, 0, 0, 0] if i else [4, 0, 0, 1])
        struct.pack_into("<I", output, offset + DUEL_POINTS, 3000 - (price + 150) * i)
        end = offset + PROFILE_SIZE - 4
        struct.pack_into("<I", output, end, zlib.crc32(output[offset:end]))
    cart.cpu.mem_read.return_value = output[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    with pytest.raises(SystemExit, match="payment"):
        check_purchase(cart, output, packs, 150, deck=deck, deck_price=price - 1)
    with pytest.raises(SystemExit, match="deck copies"):
        check_purchase(cart, output, packs, 150, deck={**deck, 60: 3}, deck_price=price)
    assert check_purchase(cart, output, packs, 150, deck=deck, deck_price=price) == {1: 2, 2: 1, 3: 1, 4: 1}
    cart.load_copy.assert_called_once_with(1, 2850 - price, False, language=1)


def test_retry_only_when_the_same_pack_is_still_selected(monkeypatch):
    clock = Mock()
    clock.monotonic.return_value = 10
    press = Mock()
    monkeypatch.setattr(shop, "time", clock)
    monkeypatch.setattr(shop, "press", press)
    monkeypatch.setattr(shop, "zlib", Mock(crc32=lambda value: value))
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value

    def window(root, seconds, inspect):
        def show(fields):
            screen.crop.side_effect = lambda rect: Mock(tobytes=lambda: fields.get(rect))
            press.reset_mock()
            inspect(None, 1, image)
            return [call.args[2] for call in press.call_args_list]

        for _, box, crc, _ in shop.STEPS[:3]:
            assert show({box: crc}) == ["A"]
        title = (55, 197, 196, 211)
        assert show({shop.STORY: shop.STEPS[4][2], title: 0x515D3645}) == ["Down"]
        assert show({title: 0x738047C9}) == ["A"]
        for help_crc, key in ((0x3B6241BA, "Down"), (0xB6134BEB, "Down"), (0x5763B792, "A")):
            assert show({shop.HELP: help_crc}) == [key]
        first = {shop.TITLE: 0x22EAB1D8, shop.ACTIONS: 0xA1CD92BF}
        assert show(first) == ["Right"]
        assert not show(first)
        clock.monotonic.return_value = 13
        assert not show({shop.TITLE: first[shop.TITLE]})
        assert not show({**first, shop.TITLE: shop.RISE})
        assert show(first) == ["Right"]
        assert not show(first)
        assert show({shop.TITLE: 0x6D565ED5}) == ["Right"]
        return True

    monkeypatch.setattr(shop, "run_window", window)
    shop.play(None, 100)
