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


@pytest.mark.parametrize(("rarity", "cleared"), [(4, 0x50), (3, 0x44), (2, 0x14)])
def test_counter_writeback_uses_the_drawn_tier(purchase, rarity, cleared):
    cart, output, packs = purchase
    packs[8 * 5] = rarity
    first, second = PROFILES
    output[first + 0x2279] = 0x54
    output[first + 0x22E1] = output[second + 0x22E1] = 0xA8
    output[second + COLLECTION:second + COLLECTION + 3] = bytes([0x10, 0x11, 0x11])
    output[second + COLLECTION + FLAGS + 5] = 0x19
    output[second + 0x227A] = 9

    def run(mode, value):
        output[second + 0x2279] = value
        for offset in PROFILES:
            end = offset + PROFILE_SIZE - 4
            struct.pack_into("<I", output, end, zlib.crc32(output[offset:end]))
        cart.cpu.mem_read.return_value = output[second:second + PROFILE_SIZE]
        return check_purchase(cart, output, packs, 150, counters=mode)

    expected = dict.fromkeys(range(1, 6), 1)
    assert run("row", 0x54) == run("pack", cleared) == expected
    for mode, value in (("row", cleared), ("pack", 0x54), ("pack", 0)):
        with pytest.raises(SystemExit, match="pack 6 after purchase"):
            run(mode, value)
    output[second + 0x22E1] ^= 1
    with pytest.raises(SystemExit, match="pack 32 counters unchanged"):
        run("pack", cleared)


@pytest.mark.parametrize("price,remaining", [(9999, 1), (10000, 0)])
def test_large_purchase_uses_all_digits(purchase, price, remaining):
    cart, output, packs = purchase
    for offset, balance in zip(PROFILES, (10000, remaining)):
        struct.pack_into("<I", output, offset + DUEL_POINTS, balance)
        end = offset + PROFILE_SIZE - 4
        struct.pack_into("<I", output, end, zlib.crc32(output[offset:end]))
    cart.cpu.mem_read.return_value = output[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    with pytest.raises(SystemExit, match="payment"):
        check_purchase(cart, output, packs, 10000 if price == 9999 else 9999)
    check_purchase(cart, output, packs, price)
    cart.load_copy.assert_called_once_with(1, remaining, False, language=1)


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


def test_existing_box_uses_current_pool_after_checkout(purchase):
    cart, output, packs = purchase
    first, second = PROFILES
    # Five owned cards used to give 9%. Card 53 has moved out of the box.
    packs[8 * 53 + 3] = 5
    output[first + 0x2278:first + 0x227C] = bytes([1, 0, 9, 0])
    for base in PROFILES:
        start = base + COLLECTION
        for index in (1, 2, 3, 4, 53):
            output[start + index // 2] += 1 << (4 * (index % 2))
            output[start + FLAGS + index] = 0x19
    size = shop.COLLECTION_SIZE
    cart.backup[second + COLLECTION:second + COLLECTION + size] = output[first + COLLECTION:first + COLLECTION + size]

    def run():
        for offset in PROFILES:
            end = offset + PROFILE_SIZE - 4
            struct.pack_into("<I", output, end, zlib.crc32(output[offset:end]))
        cart.cpu.mem_read.return_value = output[second:second + PROFILE_SIZE]
        return check_purchase(cart, output, packs, 150, existing_rise=True)

    output[first + 0x227A] = 7
    with pytest.raises(SystemExit, match="saved coverage"):
        run()
    output[first + 0x227A] = 9
    output[second + 0x227A] = 9
    with pytest.raises(SystemExit, match="pack 6 after purchase"):
        run()
    output[second + 0x227A] = 7
    output[second + COLLECTION + 26] = 0
    with pytest.raises(SystemExit, match="retained copies 53"):
        run()
    output[second + COLLECTION + 26] = 0x10
    assert run() == {1: 2, 2: 1, 3: 1, 4: 1}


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
    assert shop.check_rarities(cards, packs, None) == [5 - tier]
    assert shop.check_rarities(cards, packs, tier) == [5 - tier]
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


@pytest.mark.parametrize("shared", [False, True])
def test_starter_deck_extra_and_pack_coverage(purchase, shared):
    cart, output, packs = purchase
    # One main card belongs to pack 6. Count it once even when the booster repeats it.
    index = 1 if shared else 5
    deck = {index: 1, 60: 2, 61: 1, 62: 1, **dict.fromkeys(range(63, 76), 3)}
    start = PROFILES[1] + COLLECTION
    for card, count in deck.items():
        output[start + card // 2] += count << (4 * (card % 2))
        output[start + FLAGS + card] = 0x19
    output[PROFILES[1] + 0x227A] = (4 if shared else 5) * 100 // 53
    output[PROFILES[1] + 0x3324] = 21
    for i, offset in enumerate(PROFILES):
        output[offset + 0x23A4:offset + 0x23A8] = bytes([1, 0, 0, 0] if i else [4, 0, 0, 1])
        struct.pack_into("<I", output, offset + DUEL_POINTS, 850 if i else 3000)
        end = offset + PROFILE_SIZE - 4
        struct.pack_into("<I", output, end, zlib.crc32(output[offset:end]))
    loaded = output[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    cart.cpu.mem_read.return_value = loaded
    assert check_purchase(cart, output, packs, 150, deck=deck, deck_price=2000, starter=True) == {
        1: 2, 2: 1, 3: 1, 4: 1,
    }
    loaded[COLLECTION + 30] -= 1
    cart.backup = bytearray(65536)
    with pytest.raises(SystemExit, match="deck copies 60"):
        check_purchase(cart, output, packs, 150, deck=deck, deck_price=2000, starter=True)


@pytest.mark.parametrize("promoted", [False, True])
def test_two_shared_draws_keep_separate_box_coverage(purchase, promoted):
    _, _, packs = purchase
    for i in range(1, 239):
        packs[8 * i + 3] = 1
    for i in [*range(1, 9), *range(239, 281)]:
        packs[8 * i + 4] = 32
    # The second shared card replaces an exclusive card in the second booster.
    draws = {1: 2, 2: 1 + promoted, **dict.fromkeys([9, 10, 11, 239, 240, 241], 1)}
    if not promoted:
        draws[242] = 1
    deck = dict.fromkeys([3, *range(12, 21)], 1)
    before = bytes(PROFILE_SIZE)
    after = bytearray(before)
    for i, count in {**draws, **deck}.items():
        after[COLLECTION + i // 2] += count << (4 * (i % 2))
        after[COLLECTION + FLAGS + i] = 0x19
    after[0x2264:0x2268] = bytes([1, 0, 6, 0])
    after[0x22E0:0x22E4] = bytes([1, 0, 12 if promoted else 14, 0])

    def check():
        return shop.check_cards(before, after, packs, deck, 2, overlap=draws, boxes=(1, 32))

    assert check() == draws
    after[0x22E2] ^= 2
    with pytest.raises(SystemExit, match="pack 32 after purchase"):
        check()
    after[0x22E2] ^= 2
    # Moving one copy between shared cards preserves both percentages.
    after[COLLECTION] -= 0x10
    after[COLLECTION + 1] += 1
    with pytest.raises(SystemExit, match="combined draws"):
        check()


def test_shared_card_counts_twice_but_adds_one_to_each_box(purchase):
    _, _, packs = purchase
    for i in [1, *range(60, 109)]:
        packs[8 * i + 4] = 33
    draws = {1: 2, **dict.fromkeys([2, 3, 4, 5, 60, 61, 62, 63], 1)}
    before = bytes(PROFILE_SIZE)
    after = bytearray(before)
    # One extra card from the structure deck belongs to pack 33.
    for i, count in {**draws, 64: 1}.items():
        after[COLLECTION + i // 2] += count << (4 * (i % 2))
        after[COLLECTION + FLAGS + i] = 0x19
    after[0x2278:0x227C] = bytes([1, 0, 9, 0])
    after[0x22E4:0x22E8] = bytes([1, 0, 12, 0])

    def check():
        return shop.check_cards(before, after, packs, {64: 1}, 2, overlap=draws)

    assert check() == draws
    after[0x22E6] = 14
    with pytest.raises(SystemExit, match="pack 33 after purchase"):
        check()
    after[0x22E6] = 12
    # Keep ten copies and both coverage percentages while moving one copy.
    after[COLLECTION] -= 0x10
    after[COLLECTION + 1] += 1
    with pytest.raises(SystemExit, match="combined draws"):
        check()


@pytest.mark.parametrize("shared", [False, True])
def test_split_cart_uses_secondary_pack_and_rarity(purchase, shared):
    _, _, packs = purchase
    for i in range(60, 110):
        packs[8 * i + 4] = 32
    packs[8 * 5] = 3
    packs[8 * 64 + 1] = 2
    before = bytes(PROFILE_SIZE)
    after = bytearray(before)
    # Dragon's Roar adds one Synchro card, possibly already drawn.
    deck = {64 if shared else 65: 1, **dict.fromkeys(range(120, 133), 3)}
    draws = dict.fromkeys([*range(1, 6), *range(60, 65)], 1)
    for group in (deck, draws):
        for i, count in group.items():
            after[COLLECTION + i // 2] += count << (4 * (i % 2))
            after[COLLECTION + FLAGS + i] = 0x19
    after[0x2278:0x227C] = bytes([1, 0, 9, 0])
    after[0x22E0:0x22E4] = bytes([1, 0, 10 if shared else 12, 0])
    received = shop.check_cards(before, after, packs, deck, 2, split=True)
    assert received == draws
    assert shop.split_rarities(received, packs, 2, 3) == [3, 2]
    with pytest.raises(SystemExit, match="fifth rarity"):
        shop.split_rarities(received, packs, 2, 1)
    after[0x22E2] ^= 1
    with pytest.raises(SystemExit, match="pack 32 after purchase"):
        shop.check_cards(before, after, packs, deck, 2, split=True)
    after[0x22E2] ^= 1
    for value in (32, 6):
        packs[8 * 60 + 3] = value
        packs[8 * 60 + 4] = 32 if value == 6 else 0
        with pytest.raises(SystemExit, match="matches one box"):
            shop.check_cards(before, after, packs, deck, 2, split=True)
    packs[8 * 60 + 4] = 0
    with pytest.raises(SystemExit, match="pack 6 copies"):
        shop.check_cards(before, after, packs, deck, 2, split=True)


@pytest.mark.parametrize(("price", "price32"), [(100, 150), (150, 150), (150, 100), (100, 100)])
def test_second_boot_buys_only_the_refilled_boosters(purchase, price, price32):
    cart, first, packs = purchase
    for i in range(60, 110):
        packs[8 * i + 4] = 32
    # Retain the deck card and two sets of five. Each new draw repeats one card.
    before = bytearray(PROFILE_SIZE)
    before[:4] = b"SYS_"
    struct.pack_into("<I", before, DUEL_POINTS, 700)
    before[0x2354] = before[0x3324] = 1

    def add(profile, indices):
        for i in indices:
            profile[COLLECTION + i // 2] += 1 << (4 * (i % 2))
            profile[COLLECTION + FLAGS + i] = 0x19

    add(before, [*range(1, 6), *range(60, 65), 120])
    first[PROFILES[1]:PROFILES[1] + PROFILE_SIZE] = before
    output = first.copy()
    after = before.copy()
    struct.pack_into("<I", after, DUEL_POINTS, 700 - price - price32)
    add(after, [*range(5, 10), *range(64, 69)])
    after[0x2278:0x227C] = bytes([1, 0, 16, 0])
    after[0x22E0:0x22E4] = bytes([1, 0, 18, 0])
    after[0x2815] = 1
    struct.pack_into("<I", output, DIRECTORIES[0] + 4, (4 << 20) | (1 << 27))
    directory = DIRECTORIES[0]
    struct.pack_into("<I", output, directory + 0x3CC, zlib.crc32(output[directory:directory + 0x3CC]))

    def run():
        cart.backup[:] = first
        struct.pack_into("<I", after, PROFILE_SIZE - 4, zlib.crc32(after[:-4]))
        output[PROFILES[0]:PROFILES[0] + PROFILE_SIZE] = after
        cart.cpu.mem_read.return_value = after
        return shop.check_repeat(cart, output, packs, price, price32)

    assert run() == dict.fromkeys([*range(5, 10), *range(64, 69)], 1)
    cart.load_copy.assert_called_once_with(0, 700 - price - price32, False, language=1, story_index=1)
    for offset, message in ((DUEL_POINTS, "payment"), (0x3326, "sold out"), (0x227A, "pack 6"),
                            (COLLECTION + 60, "retained copies")):
        after[offset] ^= 1
        with pytest.raises(SystemExit, match=message):
            run()
        after[offset] ^= 1
    for offset, message in ((STORIES[1], "only directory"), (PROFILES[1], "only directory"),
                            (directory + 0x3CC, "repeat CRC")):
        output[offset] ^= 1
        with pytest.raises(SystemExit, match=message):
            run()
        output[offset] ^= 1


def test_two_boosters_can_share_commons_and_the_fifth_card():
    packs = bytearray(8 * 7)
    packs[8 * 5] = 3
    packs[8 * 6] = 4
    cards = dict.fromkeys(range(1, 6), 2)
    assert shop.check_rarities(cards, packs, 2, 2) == [3, 3]
    cards.update({5: 1, 6: 1})
    assert shop.check_rarities(cards, packs, None, 2) == [3, 4]
    with pytest.raises(SystemExit, match="fifth rarity"):
        shop.check_rarities(cards, packs, 2, 2)
    cards.update({1: 3, 2: 1})
    with pytest.raises(SystemExit, match="copy limit"):
        shop.check_rarities(cards, packs, None, 2)


def test_two_boosters_and_deck_reload(purchase):
    cart, output, packs = purchase
    start = PROFILES[1] + COLLECTION
    output[start:start + 3] = bytes([0x20, 0x22, 0x22])
    output[start + FLAGS + 5] = 0x19
    output[start + 30:start + 40] = bytes([0x22] * 10)
    output[start + FLAGS + 60:start + FLAGS + 80] = bytes([0x19] * 20)
    output[PROFILES[1] + 0x227A] = 9
    output[PROFILES[1] + 0x3324] = 1
    for i, offset in enumerate(PROFILES):
        output[offset + 0x2354:offset + 0x2358] = bytes([1, 0, 0, 0] if i else [4, 0, 0, 1])
        struct.pack_into("<I", output, offset + DUEL_POINTS, 3000 - 2300 * i)
        end = offset + PROFILE_SIZE - 4
        struct.pack_into("<I", output, end, zlib.crc32(output[offset:end]))
    loaded = output[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    cart.cpu.mem_read.return_value = loaded
    options = {"deck": dict.fromkeys(range(60, 80), 2), "deck_price": 2000, "boosters": 2}
    assert check_purchase(cart, output, packs, 150, **options) == dict.fromkeys(range(1, 6), 2)
    cart.load_copy.assert_called_once_with(1, 700, False, language=1)
    loaded[0x3326] = 1
    with pytest.raises(SystemExit, match="reloaded deck state"):
        check_purchase(cart, output, packs, 150, **options)


@pytest.mark.parametrize(("price", "price32", "split"), [
    (100, 150, True), (150, 150, True), (150, 100, True), (100, 100, True), (150, 150, False),
])
def test_reopen_checks_the_visible_boxes_and_empty_cart(monkeypatch, price, price32, split):
    press = Mock()
    monkeypatch.setattr(shop, "press", press)
    monkeypatch.setattr(shop, "time", Mock(monotonic=Mock(return_value=10)))
    monkeypatch.setattr(shop, "zlib", Mock(crc32=lambda value: value))
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value

    def window(root, seconds, inspect):
        def show(fields):
            screen.crop.side_effect = lambda rect: Mock(tobytes=lambda: fields.get(rect))
            press.reset_mock()
            inspect(None, 1, image)
            return [call.args[2] for call in press.call_args_list]

        title = (55, 197, 196, 211)
        assert show({shop.STEPS[0][1]: shop.STEPS[0][2]}) == ["A"]
        if not split:
            assert not show({shop.NOTICE: shop.STEPS[2][2]})
            assert show({shop.NOTICE: 0xB2B9503C}) == ["A"]
        assert show({shop.STORY: shop.STEPS[4][2], title: 0x515D3645}) == ["Down"]
        assert show({title: 0x738047C9}) == ["A"]
        for help_crc, key in ((0x3B6241BA, "Down"), (0xB6134BEB, "Down"), (0x5763B792, "A")):
            assert show({shop.HELP: help_crc}) == [key]
        for value in (0x22EAB1D8, 0x6D565ED5, 0x16DCA50A, 0x40901F13):
            assert show({shop.TITLE: value}) == ["Right"]
        if not split:
            rise = {shop.TITLE: shop.RISE, shop.BALANCE: 0xA2E840EB, shop.TOTAL: shop.EMPTY,
                    (171, 176, 248, 190): 0x27C727EB, (180, 313, 198, 324): 0x9C3B709B}
            assert show(rise) == ["A"]
            box = {shop.TITLE: shop.RISE, shop.BALANCE: 0xA2E840EB, (52, 198, 98, 210): shop.PRICES[150][0]}
            assert show({**box, (15, 229, 60, 243): 0xDB78F314}) == ["A"]
            assert show({**box, shop.TOTAL: shop.PRICES[150][1]}) == ["X"]
            return True
        rise = {shop.TITLE: shop.RISE, shop.BALANCE: 0xB5C18943, shop.TOTAL: shop.EMPTY,
                (171, 176, 248, 190): 0xFA474109, (180, 313, 198, 324): 0x9C3B709B,
                (220, 313, 238, 324): 0x9C3B709B}
        for rect, message in ((shop.BALANCE, "balance"), (shop.TOTAL, "empty cart"),
                              ((180, 313, 198, 324), "RISE"), ((220, 313, 238, 324), "Synchro")):
            with pytest.raises(SystemExit, match=message):
                show({**rise, rect: 0})
        assert show(rise) == ["A"]
        label = (52, 198, 98, 210)
        box = {shop.TITLE: shop.RISE, shop.BALANCE: 0xB5C18943, label: shop.PRICES[price][0]}
        assert show({**box, (15, 229, 60, 243): 0xDB78F314}) == ["A"]
        box[shop.TOTAL] = shop.PRICES[price][1]
        assert show(box) == ["B"]
        assert show({shop.DECK_ICON: 0xB700C13E, shop.TITLE: shop.RISE}) == ["Right"]
        box[shop.TITLE] = shop.SYNCHRO
        assert show(box) == ["A"]
        mark = (22, 240, 50, 268)
        with pytest.raises(SystemExit, match="unit price"):
            show({**box, label: shop.PRICES[250 - price32][0], mark: 0x31A96133})
        box[label] = shop.PRICES[price32][0]
        assert show({**box, mark: 0x31A96133}) == ["A"]
        pair = price + price32
        assert not show({**box, mark: 0x61898A9B})
        box[shop.TOTAL] = {200: 0x39C0F936, 250: 0x0F39CA1A, 300: 0x21469BE5}[pair]
        assert show({**box, mark: 0x61898A9B}) == ["B"]
        selected = {200: 0x74A8F1E2, 250: 0xB59992DB, 300: 0x08114582}
        row = {shop.DECK_ICON: 0xB700C13E, shop.TITLE: shop.SYNCHRO, shop.ACTIONS: selected[pair]}
        assert show(row) == ["Right"]
        assert not show(row)
        shop.time.monotonic.return_value += 3
        assert show(row) == ["Right"]
        for value in (0x9A25E165, 0xFEECBAF0):
            assert show({shop.TITLE: value}) == ["Right"]
        deck = {shop.TITLE: shop.DRAGON, shop.BALANCE: 0xB5C18943}
        assert not show(deck)
        deck[210, 312, 246, 325] = 0x1101C356
        for i, digit in enumerate(str(pair)):
            deck[63 + 11 * i, 365, 74 + 11 * i, 377] = shop.DIGITS[digit]
        assert show(deck) == ["X"]
        for action, button in ((0x64D00A80, "A"), (0x3D3710F9, "Down"), (0x64D00A80, "A"), (0xD7B0A9DA, "B")):
            assert show({shop.ACTIONS: action}) == [button]
        final = {shop.TITLE: shop.DRAGON, shop.TOTAL: shop.EMPTY, shop.ACTIONS: 0xA1CD92BF,
                 (210, 312, 246, 325): 0x1101C356, (60, 313, 78, 324): 0x4FBFB696,
                 (100, 313, 118, 324): 0x4FBFB696}
        with pytest.raises(SystemExit, match="balance after two boosters"):
            show(final)
        final[shop.BALANCE] = {200: 0x01173829, 250: 0x5C873917, 300: 0x5F3C9BCB}[pair]
        assert not show(final)
        return True

    monkeypatch.setattr(shop, "run_window", window)
    if split:
        shop.play(None, price, 2000, 2, split=True, reopen=True, price32=price32)
    else:
        shop.play(None, price, reopen=True)


@pytest.mark.parametrize(("price", "split", "offset"), [
    (100, False, 0), (150, False, 0), (150, False, -4), (150, True, 0),
])
def test_retry_only_on_the_same_pack_or_deck_preview(monkeypatch, price, split, offset):
    clock = Mock()
    clock.monotonic.return_value = 7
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

        clock.monotonic.return_value = 4
        for _, box, crc, _ in shop.STEPS[:3]:
            assert show({box: crc}) == ["A"]
        notice = {shop.NOTICE: shop.STEPS[2][2]}
        assert not show(notice)
        clock.monotonic.return_value = 7
        assert not show({shop.NOTICE: shop.STEPS[1][2]})
        assert show(notice) == ["A"]
        assert not show(notice)
        title = (55, 197, 196, 211)
        assert show({shop.STORY: shop.STEPS[4][2], title: 0x515D3645}) == ["Down"]
        story = {shop.STORY: shop.STEPS[4][2], title: 0x515D3645}
        assert not show(story)
        clock.monotonic.return_value += 3
        assert not show({title: story[title]})
        assert not show({shop.STORY: story[shop.STORY]})
        assert show(story) == ["Down"]
        assert not show(story)
        assert show({title: 0x738047C9}) == ["A"]
        assert show({shop.HELP: 0x3B6241BA}) == ["Down"]
        turbo = {shop.TITLE: 0x790C5A8C, shop.HELP: 0xB6134BEB}
        assert show(turbo) == ["Down"]
        assert not show(turbo)
        clock.monotonic.return_value += 3
        assert not show({shop.HELP: turbo[shop.HELP]})
        assert show(turbo) == ["Down"]
        assert not show(turbo)
        assert show({shop.HELP: 0x5763B792}) == ["A"]
        menu = {shop.TITLE: 0x790C5A8C, shop.HELP: 0x5763B792}
        assert not show(menu)
        clock.monotonic.return_value += 3
        assert not show({shop.TITLE: menu[shop.TITLE]})
        assert show(menu) == ["A"]
        assert not show(menu)
        first = {shop.TITLE: 0x22EAB1D8, shop.ACTIONS: 0xA1CD92BF}
        assert show(first) == ["Right"]
        assert not show(first)
        clock.monotonic.return_value += 3
        assert not show({shop.TITLE: first[shop.TITLE]})
        assert not show({**first, shop.TITLE: shop.RISE})
        assert show(first) == ["Right"]
        assert not show(first)
        for value in (0x6D565ED5, 0x16DCA50A, 0x40901F13):
            assert show({shop.TITLE: value}) == ["Right"]
        assert show({shop.TITLE: shop.RISE}) == ["A"]
        if price == 100:
            label, total = shop.PRICES[price]
            box = {shop.TITLE: shop.RISE, shop.BALANCE: 0x01173829, (15, 229, 60, 243): 0xDB78F314}
            with pytest.raises(SystemExit, match="unit price"):
                show({**box, (52, 198, 98, 210): label})
            box[48, 198, 94, 210] = label
            assert show(box) == ["A"]
            assert not show({**box, (62, 365, 111, 377): total})
            assert show({**box, shop.TOTAL: total}) == ["X"]
            return True
        box = {shop.TITLE: shop.RISE, shop.BALANCE: 0xAF48C460, (52, 198, 98, 210): shop.PRICES[150][0]}
        assert show({**box, (15, 229, 60, 243): 0xDB78F314}) == ["A"]
        one = {**box, shop.TOTAL: shop.PRICES[150][1]}
        if split:
            assert show(one) == ["B"]
            marked = {**one, (22, 240, 50, 268): 0x938A97AE}
            assert not show(marked)
            clock.monotonic.return_value += 3
            assert not show(one)
            assert show(marked) == ["B"]
            assert not show(marked)
            row = {shop.DECK_ICON: 0xB700C13E, shop.TITLE: shop.RISE, shop.ACTIONS: 0xC7ED9F04}
            assert show(row) == ["Right"]
            assert not show(row)
            clock.monotonic.return_value += 3
            assert not show({**row, shop.TITLE: 0x9A25E165})
            assert not show({**row, shop.ACTIONS: 0xCEB76CC5})
            assert show(row) == ["Right"]
            assert not show(row)
            assert show({shop.TITLE: shop.SYNCHRO}) == ["A"]
            second = {**one, shop.TITLE: shop.SYNCHRO}
            assert not show(second)
            assert show({**second, (22, 240, 50, 268): 0x31A96133}) == ["A"]
            assert show({**second, shop.TOTAL: 0x21469BE5, (22, 240, 50, 268): 0x61898A9B}) == ["B"]
            row = {**row, shop.TITLE: shop.SYNCHRO, shop.ACTIONS: 0x08114582}
            assert show(row) == ["Right"]
            clock.monotonic.return_value += 3
            assert show(row) == ["Right"]
            assert show({shop.TITLE: 0x9A25E165}) == ["Right"]
            return True
        assert show(one) == ["Right"]
        first_slot = {**one, (22, 240, 50, 268): 0x938A97AE, (64, 240, 89, 268): 0xE7B53421}
        assert not show(first_slot)
        clock.monotonic.return_value += 3
        assert show({**first_slot, (19, 218, 20, 284): 0x85AA3ED3}) == ["Right"]
        second_slot = {**first_slot, (59, 218, 60, 284): 0x85AA3ED3}
        assert show(second_slot) == ["A"]
        assert not show(second_slot)
        clock.monotonic.return_value += 3
        assert show(second_slot) == ["A"]
        assert show({**box, shop.TOTAL: 0x21469BE5, (22, 240, 50, 268): 0x938A97AE,
                     (64, 240, 89, 268): 0x6B7CAD32}) == ["B"]
        assert show({shop.DECK_ICON: 0xB700C13E}) == ["Right"]
        for value in (0x7E866FB0, 0x9A25E165, 0xFEECBAF0):
            assert show({shop.TITLE: value}) == ["Right"]
        assert show({shop.TITLE: shop.DRAGON}) == ["A"]
        assert show({shop.DECK_ICON: 0xC7F72325}) == ["A"]
        mixed = {shop.TITLE: shop.DRAGON, shop.DECK_ICON: 0x9C1FD6D6, (118, 360, 245, 380): 0x54113F1C}
        for x, y, amount in ((40, 198, "2000"), (52, 365, "2300")):
            for digit in amount:
                mixed[x, y, x + 11, y + 12] = shop.DIGITS[digit]
                x += 11
        if offset:
            with pytest.raises(SystemExit, match="2300 DP at x=48"):
                show(mixed)
            for x in range(52, 96, 11):
                mixed[x - 4, 365, x + 7, 377] = mixed.pop((x, 365, x + 11, 377))
        assert show(mixed) == ["X"]
        for action, button in ((0x64D00A80, "A"), (0x3D3710F9, "Down"), (0x64D00A80, "A"), (0x88DA6DA5, "X")):
            assert show({shop.ACTIONS: action}) == [button]
        preview = {shop.TITLE: 0xB065EE7F, shop.ACTIONS: 0xD7B0A9DA}
        assert show(preview) == ["B"]
        assert not show(preview)
        clock.monotonic.return_value += 3
        assert not show({shop.ACTIONS: preview[shop.ACTIONS]})
        assert not show({shop.TITLE: preview[shop.TITLE]})
        assert show(preview) == ["B"]
        assert not show(preview)
        return True

    monkeypatch.setattr(shop, "run_window", window)
    if price == 100:
        shop.play(None, price, price_offset=-4)
    else:
        shop.play(None, price, 2000, 2, split=split, total_offset=offset)
