"""Check the shop prize fixture and cartridge assertions without a ROM or native window."""

import struct
from types import SimpleNamespace
from unittest.mock import Mock

import check_melonds_replays as replays
import check_melonds_shop as shop
import pytest
from check_fusion_reply import TRUNADE


@pytest.mark.parametrize("position", ["top", "bottom"])
def test_robo_deck(tmp_path, monkeypatch, position):
    start, check = Mock(return_value=b"save"), Mock()
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    args = ["check", "emu", str(tmp_path), "--robo-return", position]
    monkeypatch.setattr("sys.argv", args)
    shop.main()
    start.assert_called_once_with(tmp_path, struct.pack("<3I40H100x", 40, 0, 0, *([0x12CC] * 39), 0x15DC))
    check.assert_called_once()
    assert check.call_args.kwargs == {"robo_return": position}
    for extra in (["--charity-draw", "3"], ["--marker-column", "3"], ["--salida"]):
        monkeypatch.setattr("sys.argv", args + extra)
        with pytest.raises(SystemExit):
            shop.main()
    start.assert_called_once()


@pytest.mark.parametrize(("position", "other", "card"), [
    ("top", "bottom", 0xBD9760F4),
    ("bottom", "top", 0xCA86F1C4),
])
def test_robo_next_draw(position, other, card):
    fields = {
        (23, 274, 182, 290): 0xB04F50E9,
        (219, 338, 238, 356): 0x0CA5DC22,
        (46, 364, 164, 382): 0x22F9F290,
        (166, 369, 184, 382): card,
    }
    shop.check_robo_draw(fields.get, position)
    with pytest.raises(SystemExit, match="next card"):
        shop.check_robo_draw(fields.get, other)
    for rect in fields:
        with pytest.raises(SystemExit):
            shop.check_robo_draw((fields | {rect: 0}).get, position)


@pytest.mark.parametrize("minimum", [34, 35])
def test_charity_minimum(tmp_path, monkeypatch, minimum):
    start, check = Mock(return_value=b"save"), Mock()
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    args = ["check", "emu", str(tmp_path), "--charity-min", str(minimum)]
    monkeypatch.setattr("sys.argv", args)
    shop.main()
    start.assert_called_once_with(tmp_path, struct.pack("<3I40H100x", 40, 0, 0, *([0x12CC] * 40)))
    check.assert_called_once()
    assert check.call_args.kwargs == {"charity_min": minimum}
    for extra in (["--charity-draw", "3"], ["--robo-return", "top"], ["--salida"]):
        monkeypatch.setattr("sys.argv", args + extra)
        with pytest.raises(SystemExit):
            shop.main()
    start.assert_called_once()


@pytest.mark.parametrize(("minimum", "label", "icons"), [
    (34, 0xD1A39F35, 0x0A7DBE1C),
    (35, 0xD12DBC0D, 0xEBEA77DD),
])
def test_charity_menu(minimum, label, icons):
    fields = {
        (0, 0, 180, 18): 0x3CD9A50B,
        (46, 364, 210, 382): 0xD7157294,
        (225, 348, 234, 355): 0x714493FA,
        (144, 302, 210, 316): label,
        (178, 322, 198, 339): icons,
    }
    shop.check_charity_menu(fields.get, minimum)
    with pytest.raises(SystemExit, match="action label"):
        shop.check_charity_menu(fields.get, 35 if minimum == 34 else 34)
    for rect in fields:
        with pytest.raises(SystemExit):
            shop.check_charity_menu((fields | {rect: 0}).get, minimum)


def test_free_sanctity(tmp_path, monkeypatch):
    start, check = Mock(return_value=b"save"), Mock()
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    args = ["check", "emu", str(tmp_path), "--sanctity-free"]
    monkeypatch.setattr("sys.argv", args)
    shop.main()
    start.assert_called_once_with(tmp_path, struct.pack("<3I40H100x", 40, 0, 0, *([0x1567] * 40)))
    check.assert_called_once()
    assert check.call_args.kwargs == {"sanctity_free": True}
    for extra in (["--sanctity-hand", "2"], ["--sanctity-min", "34"], ["--sanctity-empty"], ["--salida"]):
        monkeypatch.setattr("sys.argv", args + extra)
        with pytest.raises(SystemExit):
            shop.main()
    start.assert_called_once()
    fields = {
        (244, 314, 254, 323): 0x07B7BEB0,
        (224, 313, 235, 323): 0xC0E2E432,
        (225, 348, 234, 355): 0x714493FA,
        (46, 364, 210, 382): 0x21A6B525,
    }
    shop.check_free_sanctity(fields.get)
    for rect in fields:
        with pytest.raises(SystemExit):
            shop.check_free_sanctity((fields | {rect: 0}).get)


@pytest.mark.parametrize("minimum", [34, 35])
def test_sanctity_second_menu(tmp_path, monkeypatch, minimum):
    start, check = Mock(return_value=b"save"), Mock()
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    args = ["check", "emu", str(tmp_path), "--sanctity-min", str(minimum)]
    monkeypatch.setattr("sys.argv", args)
    shop.main()
    start.assert_called_once_with(tmp_path, struct.pack("<3I40H100x", 40, 0, 0, *([0x1567] * 40)))
    check.assert_called_once()
    assert check.call_args.kwargs == {"sanctity_min": minimum}
    for extra in (["--sanctity-hand", "1"], ["--sanctity-empty"], ["--charity-min", "34"], ["--salida"]):
        monkeypatch.setattr("sys.argv", args + extra)
        with pytest.raises(SystemExit):
            shop.main()
    start.assert_called_once()

    fields = {
        (0, 0, 180, 18): 0xA4A81A7E,
        (46, 364, 210, 382): 0xBBAAF8A4,
        (225, 348, 234, 355): 0x714493FA,
        (132, 302, 198, 316): 0x3044A616 if minimum == 34 else 0xF3F2666B,
        (166, 322, 186, 339): 0x77104A6C if minimum == 34 else 0xEBEA77DD,
    }
    shop.check_sanctity_menu(fields.get, minimum)
    with pytest.raises(SystemExit, match="second action label"):
        shop.check_sanctity_menu(fields.get, 69 - minimum)
    for rect in fields:
        with pytest.raises(SystemExit):
            shop.check_sanctity_menu((fields | {rect: 0}).get, minimum)


@pytest.mark.parametrize("target", [1, 2])
def test_sanctity(tmp_path, monkeypatch, target):
    start, check = Mock(return_value=b"save"), Mock()
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    args = ["check", "emu", str(tmp_path), "--sanctity-hand", str(target)]
    monkeypatch.setattr("sys.argv", args)
    shop.main()
    start.assert_called_once_with(tmp_path, struct.pack("<3I40H100x", 40, 0, 0, *([0x1567] * 40)))
    check.assert_called_once()
    assert check.call_args.kwargs == {"sanctity_hand": target, "sanctity_empty": False}
    for extra in (["--charity-min", "34"], ["--charity-draw", "3"], ["--salida"]):
        monkeypatch.setattr("sys.argv", args + extra)
        with pytest.raises(SystemExit):
            shop.main()
    start.assert_called_once()
    monkeypatch.setattr("sys.argv", args[:3] + ["--sanctity-empty"])
    with pytest.raises(SystemExit):
        shop.main()
    monkeypatch.setattr("sys.argv", args + ["--sanctity-empty"])
    shop.main()
    assert check.call_args.kwargs == {"sanctity_hand": target, "sanctity_empty": True}

    fields = {
        (244, 314, 254, 323): 0x816BDA5A,
        (224, 313, 235, 323): 0xC0E2E432,
        (225, 348, 234, 355): 0xF67F2D6E if target == 1 else 0xA623A048,
    }
    for x in ((122,) if target == 1 else (110, 134)):
        fields[x, 363, x + 12, 379] = 0xBB4FFE53
    shop.check_sanctity_result(fields.get, target)
    with pytest.raises(SystemExit, match="cards left in Deck"):
        shop.check_sanctity_result(fields.get, 3 - target)
    for rect in fields:
        with pytest.raises(SystemExit):
            shop.check_sanctity_result((fields | {rect: 0}).get, target)


def test_charity_packed_rom(tmp_path, monkeypatch):
    (tmp_path / "yugioh2011_eur.nds").write_bytes(b"mod")
    packed = tmp_path / "packed.nds"
    packed.write_bytes(b"pac")
    compare, check = Mock(), Mock()
    monkeypatch.setattr(shop, "check_charity_rom", compare)
    monkeypatch.setattr(shop, "start", Mock(return_value=b"save"))
    monkeypatch.setattr(shop, "check", check)
    args = ["check", "emu", str(tmp_path), "--charity-rom", str(packed)]
    for extra in ([], ["--charity-draw", "3"], ["--charity-draw", "2", "--salida"]):
        monkeypatch.setattr("sys.argv", args + extra)
        with pytest.raises(SystemExit):
            shop.main()
    compare.assert_not_called()
    monkeypatch.setattr("sys.argv", args + ["--charity-draw", "2"])
    shop.main()
    compare.assert_called_once_with(b"mod", b"pac")
    assert check.call_args.args[2] == packed
    assert check.call_args.kwargs["charity_text"]


@pytest.mark.parametrize(("choice", "keep"), [("robo", 2), ("robo-ptera", 1), ("robo-stauriko", 1)])
def test_charity_mixed_deck(tmp_path, monkeypatch, choice, keep):
    start, check = Mock(return_value=b"save"), Mock()
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    args = ["check", "emu", str(tmp_path), "--charity-mixed", choice]
    for extra in (["--charity-draw", "3"], ["--charity-keep", "2"], ["--robo-return", "top"], ["--salida"]):
        monkeypatch.setattr("sys.argv", args + extra)
        with pytest.raises(SystemExit):
            shop.main()
    monkeypatch.setattr("sys.argv", args)
    shop.main()
    start.assert_called_once_with(tmp_path, struct.pack("<3I40H100x", 40, 0, 0, *([0x12CC] * 37), 0x15DC, 0x202E, 0x20CE))
    check.assert_called_once()
    assert check.call_args.kwargs == {"charity_draw": 3, "charity_keep": keep, "charity_mixed": choice}


def test_charity_mixed_window():
    # The first touch removes Robo and brings Ptera back into view.
    first = {(50, 367, 62, 380): 0x5DAC5871, (74, 367, 86, 380): 0x9B89941B, (74, 359, 89, 365): 0x27FB09F4}
    second = {(50, 367, 62, 380): 0x6E596541, (0, 0, 180, 18): 0xCCA1D65B, (74, 359, 89, 365): 0x27FB09F4}
    second.update({(x - 6, 367, x + 6, 380): 0xF3EF8F24 for x in range(104, 201, 24)})
    for remaining, fields in enumerate((first, second)):
        shop.check_mixed_discard(fields.get, remaining)
        with pytest.raises(SystemExit):
            shop.check_mixed_discard(fields.get, not remaining)
        for rect in fields:
            with pytest.raises(SystemExit):
                shop.check_mixed_discard((fields | {rect: 0}).get, remaining)


@pytest.mark.parametrize(("choice", "keep", "centers", "cards"), [
    ("robo-ptera", 1, [68, 96, 120, 144, 168, 192], [0x2214A61F] + [0xF3EF8F24] * 5),
    ("robo-stauriko", 1, [64, 92, 120, 144, 168, 192], [0x6E596541, 0x27126228] + [0xF3EF8F24] * 4),
    ("robo", 2, [52, 80, 108, 132, 156, 180, 204], [0x6E596541, 0x2214A61F] + [0xF3EF8F24] * 5),
])
def test_charity_mixed_survivors(choice, keep, centers, cards):
    fields = {
        (82, 173, 172, 184): 0x625382AC,
        (224, 313, 235, 323): 0x4D10BB48 if keep == 1 else 0xAC930260,
        (24, 368, 40, 384): 0x82A312E7,
        (216, 368, 232, 384): 0x82A312E7,
        (68, 193, 188, 208): 0xF9138231,
        (219, 338, 238, 356): 0xBB651E7A,
    }
    fields.update({(x - 6, 367, x + 6, 380): card for x, card in zip(centers, cards, strict=True)})
    assert shop.charity_settled(fields.get, 3, keep, choice)
    shop.check_charity_result(fields.get, 3, keep, choice)
    for other in shop.MIXED_HAND.keys() - {choice}:
        assert not shop.charity_settled(fields.get, 3, keep, other)
    for rect in fields:
        changed = fields | {rect: 0}
        if rect[1] in (173, 313, 367):
            assert not shop.charity_settled(changed.get, 3, keep, choice)
        if rect[1] != 173:
            with pytest.raises(SystemExit):
                shop.check_charity_result(changed.get, 3, keep, choice)


def test_charity_keep_two(tmp_path, monkeypatch):
    check = Mock()
    monkeypatch.setattr(shop, "start", Mock(return_value=b"save"))
    monkeypatch.setattr(shop, "check", check)
    args = ["check", "emu", str(tmp_path), "--charity-keep", "2"]
    for extra in ([], ["--charity-draw", "2"], ["--charity-draw", "3", "--charity-rom", "other"]):
        monkeypatch.setattr("sys.argv", args + extra)
        with pytest.raises(SystemExit):
            shop.main()
    check.assert_not_called()
    monkeypatch.setattr("sys.argv", args + ["--charity-draw", "3"])
    shop.main()
    assert check.call_args.kwargs["charity_keep"] == 2
    assert check.call_args.kwargs["charity_draw"] == 3
    assert not check.call_args.kwargs["charity_text"]


def test_charity_text_and_discard_result():
    fields = {
        (0, 0, 256, 22): 0x8B7FA82E,
        (96, 24, 256, 110): 0xFF6586BC,
        (46, 364, 210, 382): 0xD748189C,
        (224, 313, 235, 323): 0xAC930260,
        (219, 338, 238, 356): 0x6972EC36,
        (24, 368, 40, 384): 0x82A312E7,
        (216, 368, 232, 384): 0x82A312E7,
        (68, 193, 188, 208): 0xF9138231,
    }
    shop.check_charity_text(fields.get)
    shop.check_charity_result(fields.get)
    seven = fields | {(46, 364, 210, 382): 0x7D9BAC7A, (219, 338, 238, 356): 0xBB651E7A}
    shop.check_charity_result(seven.get, 3, 2)
    field = {(82, 173, 172, 184): 0x625382AC}
    assert shop.charity_settled((fields | field).get, 2, 1)
    assert shop.charity_settled((seven | field).get, 3, 2)
    # The Graveyard already contains two cards while the hand is still animating.
    moving = seven | field | {(46, 364, 210, 382): 0x6DC253F4}
    assert not shop.charity_settled(moving.get, 3, 2)
    with pytest.raises(SystemExit, match="hand after discard"):
        shop.check_charity_result(fields.get, 3, 2)
    for rect in fields:
        fn = shop.check_charity_text if rect[1] < 192 else shop.check_charity_result
        with pytest.raises(SystemExit):
            fn((fields | {rect: 0}).get)


def test_charity_double_discard():
    common = {
        (24, 368, 40, 384): 0x82A312E7,
        (216, 368, 232, 384): 0x82A312E7,
        (68, 193, 188, 208): 0xF9138231,
        (219, 338, 238, 356): 0xBB651E7A,
    }
    remaining = common | {(126, 301, 155, 317): 0x21CC8CF4, (224, 313, 235, 323): 0x7DAC7C8F}
    shop.check_charity_remaining(remaining.get)
    for rect in remaining:
        with pytest.raises(SystemExit):
            shop.check_charity_remaining((remaining | {rect: 0}).get)

    final = common | {
        (46, 364, 143, 382): 0xC9111439,
        (150, 363, 178, 379): 0xC4357A0E,
        (185, 364, 210, 382): 0xE1692BB5,
        (224, 313, 235, 323): 0x4D10BB48,
    }
    shop.check_charity_result(final.get, 3, 1)
    assert not shop.charity_settled(final.get, 3, 1)
    field = final | {(82, 173, 172, 184): 0x625382AC}
    assert shop.charity_settled(field.get, 3, 1)
    assert not shop.charity_settled((field | {(224, 313, 235, 323): 0xAC930260}).get, 3, 1)
    for rect in final:
        with pytest.raises(SystemExit):
            shop.check_charity_result((final | {rect: 0}).get, 3, 1)
    # The spell can still be moving after both cards leave the hand.
    with pytest.raises(SystemExit, match="Graveyard"):
        shop.check_charity_result((final | {(224, 313, 235, 323): 0xAC930260}).get, 3, 1)
    with pytest.raises(SystemExit, match="hand after discard"):
        shop.check_charity_result(final.get, 3, 2)


@pytest.mark.parametrize("draw", [2, 3])
def test_charity_discard(draw):
    fields = {
        (24, 368, 40, 384): 0xDD39664B if draw == 3 else 0x82A312E7,
        (216, 368, 232, 384): 0x61C7A7ED if draw == 3 else 0x82A312E7,
        (68, 193, 188, 208): 0xF9138231,
        (219, 338, 238, 356): 0xBB651E7A if draw == 3 else 0x6972EC36,
        (126, 301, 155, 317): 0x9055E75D if draw == 3 else 0x21CC8CF4,
    }
    shop.check_charity_draw(fields.get, draw)
    if draw == 3:
        shop.check_charity_draw((fields | {(126, 301, 155, 317): 0x21CC8CF4}).get, 3, 2)
        with pytest.raises(SystemExit, match="discard count"):
            shop.check_charity_draw(fields.get, 3, 2)
    for rect, label in (((219, 338, 238, 356), "cards left"), ((126, 301, 155, 317), "discard count")):
        with pytest.raises(SystemExit, match=label):
            shop.check_charity_draw((fields | {rect: 0}).get, draw)


@pytest.mark.parametrize("column", [2, 3])
def test_hand_arrow_positions(column):
    left = column * 8
    right = 240 - left
    fields = {
        (left, 368, left + 16, 384): 0xDD39664B,
        (right, 368, right + 16, 384): 0x61C7A7ED,
        (68, 193, 188, 208): 0xF9138231,
    }
    shop.check_hand_arrows(fields.get, column)
    with pytest.raises(SystemExit, match="left hand arrow"):
        shop.check_hand_arrows(fields.get, 5 - column)
    with pytest.raises(SystemExit, match="left hand arrow"):
        shop.check_hand_arrows(fields.get, column, visible=False)
    fields[right, 368, right + 16, 384] = 0xDD39664B
    with pytest.raises(SystemExit, match="right hand arrow"):
        shop.check_hand_arrows(fields.get, column)
    fields[left, 368, left + 16, 384] = fields[right, 368, right + 16, 384] = 0x82A312E7
    shop.check_hand_arrows(fields.get, column, visible=False)


@pytest.mark.parametrize(("repeat", "elapsed"), [(2, 0.04), (30, 0.48)])
def test_hand_repeat_samples(repeat, elapsed):
    shop.check_repeat_samples(152, 176, elapsed, repeat)
    with pytest.raises(SystemExit, match="slow hand repeat"):
        shop.check_repeat_samples(152, 176, elapsed, 32 - repeat)
    with pytest.raises(SystemExit, match="first two hand moves"):
        shop.check_repeat_samples(152, 200, 0.48, 30)


@pytest.mark.parametrize(("repeat", "minimum"), [(None, None), (2, None), (30, None), (None, 6), (None, 8)])
def test_hand_arrow_deck(tmp_path, monkeypatch, repeat, minimum):
    save = Mock(return_value=b"save")
    check = Mock()
    monkeypatch.setattr(shop, "start", save)
    monkeypatch.setattr(shop, "check", check)
    extra = ["--hand-repeat", str(repeat)] if repeat else []
    if minimum:
        extra += ["--marker-min", str(minimum)]
    monkeypatch.setattr("sys.argv", ["check", "emu", str(tmp_path), "--marker-column", "2", *extra])
    shop.main()
    save.assert_called_once_with(tmp_path, struct.pack("<3I40H100x", 40, 0, 0, *([0x12CC] * 40)))
    assert check.call_args.kwargs == {"marker_column": 2, "hand_repeat": repeat, "marker_min": minimum,
                                      "charity_draw": None, "charity_text": False, "charity_keep": 1}
    assert check.call_args.args[2:4] == (tmp_path / "yugioh2011_eur.nds", b"save")
    monkeypatch.setattr("sys.argv", ["check", "emu", str(tmp_path), "--marker-column", "2", "--salida"])
    with pytest.raises(SystemExit):
        shop.main()
    save.assert_called_once()


@pytest.mark.parametrize(("spell", "salida", "top"), [
    ("fossil", False, None), ("jurassic", False, None), ("reinforcement", True, None),
    ("fusion", True, None), ("fusion", True, "queen"), ("fusion", True, "king"),
])
def test_first_spell_uses_opponent_fixture(tmp_path, monkeypatch, spell, salida, top):
    base = tmp_path / "yugioh2011_eur.nds"
    base.write_bytes(b"fixture")
    flags = ["--salida"] if salida else []
    if top:
        flags += ["--fusion-top", top]
    monkeypatch.setattr("sys.argv", ["check", "emu", str(tmp_path), "--first-spell", spell, *flags])
    monkeypatch.setattr(shop.pac, "nitrofs_files", lambda data: {shop.DECK: b"archive"})
    monkeypatch.setattr(shop.pac, "parse_pac", lambda data: [(shop.PLAYER, b"deck")])
    monkeypatch.setattr(shop, "expected_deck", lambda data: data)
    start = Mock(return_value=b"save")
    check = Mock()
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    shop.main()
    start.assert_called_once_with(tmp_path, b"deck", salida=salida)
    check.assert_called_once()
    assert check.call_args.args[2:7] == (base, b"save", 3 if salida else 9, 1240 if salida else 1330, spell)
    assert check.call_args.kwargs.get("salida", False) == salida
    assert check.call_args.kwargs.get("fusion_top") == top


@pytest.mark.parametrize(("visibility", "cards"), [("hidden", 0x81CB2C3D), ("revealed", 0x59009380)])
def test_jurassic_hand_waits_for_summon_and_checks_both_hands(visibility, cards):
    title = (0, 0, 180, 18)
    fields = {
        title: 0x5865F895,
        (68, 193, 188, 208): cards,
        (68, 362, 187, 383): 0xC5932C4E,
        (25, 215, 44, 246): 0xFEC341C5,
    }
    assert not shop.check_jurassic_hand(fields.get, visibility)
    fields[title] = 0xCC6D84F7
    assert shop.check_jurassic_hand(fields.get, visibility)
    for rect in fields.keys() - {title}:
        with pytest.raises(SystemExit):
            shop.check_jurassic_hand((fields | {rect: 0}).get, visibility)
    with pytest.raises(SystemExit):
        shop.check_jurassic_hand(fields.get, "hidden" if visibility == "revealed" else "revealed")


def test_designator_block_requires_a_summon_without_a_spent_spell():
    fields = {
        (25, 215, 44, 246): 0xFEC341C5,
        (82, 173, 172, 184): 0x625382AC,
        (68, 362, 187, 383): 0x03BEE418,
        (0, 0, 180, 18): 0xD18DB34F,
        (23, 252, 44, 277): 0x18662384,
    }
    phase = shop.designator_step("Designator opening", fields.get, False, blocked=True)
    assert phase == "Designator alternative"
    assert shop.designator_step(phase, fields.get, False, blocked=True) == phase
    fields[182, 262, 192, 272] = 0x4B5DCABA
    assert shop.designator_step(phase, fields.get, False, blocked=True) == "Designator done"
    fields[23, 252, 44, 277] = 0x1F5BD4F4
    assert shop.designator_step(phase, fields.get, False, blocked=True) == phase
    fields[0, 0, 180, 18] = 0x53F19309
    with pytest.raises(SystemExit, match="below its hand threshold"):
        shop.designator_step(phase, fields.get, False, blocked=True)


@pytest.mark.parametrize(("hit", "keep"), [(False, False), (True, False), (False, True)])
def test_designator_requires_the_right_hand_and_declaration(hit, keep):
    fields = {
        (0, 0, 180, 18): 0x53F19309,
        (18, 282, 20, 309): 0x94D5C3F4,
        (24, 288, 201, 302): 0xB1758493 if hit else 0xD8DE2F38,
        (23, 252, 44, 277): 0x1F5BD4F4,
        (0, 319, 17, 326): 0x74022DAF if hit else 0x21A4EB1E,
        (238, 260, 254, 271): 0x8A247164 if hit or keep else 0xD62B5BC0,
        (236, 299, 256, 325): 0x90BB7612 if hit else 0xD70D1049,
    }
    phase = "Designator declaration"
    assert shop.designator_step(phase, fields.get, not hit) == phase
    phase = shop.designator_step(phase, fields.get, hit)
    assert phase == "Designator destination"
    assert shop.designator_step(phase, fields.get, hit, keep) == "Designator done"
    if not hit:
        assert shop.designator_step(phase, fields.get, hit, not keep) == phase
    fields[0, 319, 17, 326] = 0
    assert shop.designator_step(phase, fields.get, hit, keep) == phase


@pytest.mark.parametrize("hit", [False, True])
def test_oath_checks_payment_and_destination(hit):
    fields = {
        (24, 288, 201, 302): 0x3F421158,
        (0, 0, 180, 18): 0xB85D1CB3,
        (224, 152, 256, 164): 0x779229D3,
        (116, 219, 136, 241): 0x2CF1AF64,
        (33, 232, 43, 241): 0x0448C6A7,
        (68, 362, 187, 383): 0x03BEE418,
        (90, 192, 209, 210): 0x62858EF4 if hit else 0x3DFE3736,
        (32, 267, 43, 278): 0x3821DE8D if hit else 0x29FE16B3,
        (22, 255, 42, 266): 0x218E22E0 if hit else 0xE5AB5B90,
    }
    assert shop.oath_step("Oath cost", fields.get, hit) == "Oath cost"
    fields[224, 152, 256, 164] = 0x0429B056
    assert shop.oath_step("Oath cost", fields.get, hit) == "Oath reveal"
    fields[0, 0, 180, 18] = 0x5865F895
    assert shop.oath_step("Oath reveal", fields.get, hit) == "Oath destination"
    fields[0, 0, 180, 18] = 0x79EFE1D0
    assert shop.oath_step("Oath destination", fields.get, hit) == "Oath done"
    assert shop.oath_step("Oath destination", fields.get, not hit) == "Oath destination"
    fields[90, 192, 209, 210] = 0
    assert shop.oath_step("Oath destination", fields.get, hit) == "Oath destination"


@pytest.mark.parametrize("flags", [
    ["--jurassic-hand", "hidden"],
    ["--first-spell", "fossil", "--jurassic-hand", "revealed"],
    ["--first-spell", "designator-hit"],
    ["--first-spell", "oath-hit", "--designator-rom", "other.nds"],
    ["--first-spell", "oath-hit"],
    ["--first-spell", "oath-miss", "--oath-rom", "other.nds", "--salida"],
    ["--first-spell", "fossil", "--oath-rom", "other.nds"],
    ["--first-spell", "fusion"],
    ["--salida", "--first-spell", "reinforcement", "--reply-rom", "other.nds"],
    ["--salida", "--first-spell", "fusion", "--reply-rom", "other.nds", "--fusion-rom", "two.nds"],
    ["--salida", "--first-spell", "fusion", "--reply-rom", "other.nds", "--prefer-dragon"],
    ["--salida", "--first-spell", "fusion", "--prefer-dragon"],
    ["--salida", "--first-spell", "fusion", "--summon-turn", "5"],
    ["--salida", "--first-spell", "fusion", "--fusion-rom", "two.nds", "--summon-turn", "3"],
    ["--salida", "--first-spell", "fusion", "--fusion-rom", "two.nds", "--set-only"],
    ["--salida", "--first-spell", "fusion", "--reply-rom", "other.nds", "--summon-turn", "4"],
    ["--salida", "--first-spell", "fusion", "--reply-rom", "other.nds", "--summon-turn", "3", "--set-only"],
    ["--salida", "--first-spell", "fusion", "--set-only"],
    ["--salida", "--first-spell", "fusion", "--return-target"],
    ["--salida", "--first-spell", "fusion", "--banish-target"],
    ["--salida", "--first-spell", "fusion", "--reply-rom", "other.nds", "--return-target", "--banish-target"],
    ["--salida", "--first-spell", "fusion", "--reply-rom", "other.nds", "--set-only", "--return-target"],
    ["--salida", "--first-spell", "fusion", "--fusion-rom", "other.nds", "--fusion-top", "queen"],
    ["--salida", "--first-spell", "reinforcement", "--fusion-rom", "other.nds"],
    ["--salida", "--fusion-top", "king"],
    ["--salida", "--first-spell", "reinforcement", "--fusion-top", "queen"],
    ["--salida", "--first-spell", "fossil"],
    ["--salida", "--first-spell", "reinforcement", "--rom", "other.nds"],
    ["--after-win", "memory", "--first-spell", "fusion"],
])
def test_first_spell_requires_correct_opponent(monkeypatch, flags):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", *flags])
    with pytest.raises(SystemExit) as exc:
        shop.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("extra", [
    [], ["--set-only"], ["--return-target"], ["--banish-target"], ["--summon-turn", "3"], ["--summon-turn", "5"],
])
def test_turn_two_uses_edited_player_deck(tmp_path, monkeypatch, extra):
    (tmp_path / "yugioh2011_eur.nds").write_bytes(b"fixture")
    edited = tmp_path / "edited.nds"
    monkeypatch.setattr("sys.argv", ["check", "emu", str(tmp_path), "--salida", "--first-spell", "fusion",
                                    "--reply-rom", str(edited), *extra])
    monkeypatch.setattr(shop.pac, "nitrofs_files", lambda data: {shop.DECK: b"original"})
    monkeypatch.setattr(shop, "reply_files", lambda *args: ({shop.DECK: b"changed"}, shop.TYPHOON))
    monkeypatch.setattr(shop.pac, "parse_pac", lambda data: [(shop.PLAYER, data)])
    monkeypatch.setattr(shop, "expected_deck", lambda data: data)
    start, check = Mock(return_value=b"save"), Mock()
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    shop.main()
    start.assert_called_once_with(tmp_path, b"changed", salida=True)
    assert check.call_args.args[2] == edited
    assert check.call_args.kwargs["fusion_top"] == "queen"
    assert check.call_args.kwargs["reply"] == shop.TYPHOON
    assert check.call_args.kwargs["summon_turn"] == (int(extra[1]) if "--summon-turn" in extra else None)
    assert check.call_args.kwargs["set_only"] == ("--set-only" in extra)
    assert check.call_args.kwargs["return_target"] == ("--return-target" in extra)
    assert check.call_args.kwargs["banish_target"] == ("--banish-target" in extra)


@pytest.mark.parametrize(("dragon", "turn"), [(False, None), (True, None), (False, 5), (True, 5), (True, 3)])
def test_two_fusions_keep_the_player_deck(tmp_path, monkeypatch, dragon, turn):
    (tmp_path / "yugioh2011_eur.nds").write_bytes(b"fixture")
    edited = tmp_path / "two.nds"
    args = ["check", "emu", str(tmp_path), "--salida", "--first-spell", "fusion", "--fusion-rom", str(edited)]
    if dragon:
        args.append("--prefer-dragon")
    if turn:
        args.extend(["--summon-turn", str(turn)])
    monkeypatch.setattr("sys.argv", args)
    monkeypatch.setattr(shop.pac, "nitrofs_files", lambda data: {shop.DECK: b"original"})
    monkeypatch.setattr(shop, "fusion_files", lambda *args: ({shop.DECK: b"two targets"}, None))
    monkeypatch.setattr(shop.pac, "parse_pac", lambda data: [(shop.PLAYER, b"unchanged")])
    monkeypatch.setattr(shop, "expected_deck", lambda data: data)
    start, check = Mock(return_value=b"save"), Mock()
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    shop.main()
    start.assert_called_once_with(tmp_path, b"unchanged", salida=True)
    assert check.call_args.args[2] == edited
    assert check.call_args.kwargs["fusion_top"] == (None if dragon else "queen")
    assert check.call_args.kwargs["reply"] is None
    assert check.call_args.kwargs["prefer_dragon"] == dragon
    assert check.call_args.kwargs["summon_turn"] == turn


@pytest.mark.parametrize(("turn", "turn_crc", "spell"), [
    (3, 0x0681B602, 0x78095B63), (5, 0x090B8266, 0x7DECBE08),
])
@pytest.mark.parametrize(("dragon", "title", "face", "x"), [
    (False, 0x4BBDB6CB, 0xA776A334, 148), (True, 0x96E8F8FC, 0xE18F953D, 82),
])
def test_summon_requires_standby_then_the_matching_field(turn, turn_crc, spell, dragon, title, face, x):
    other_turn = 5 if turn == 3 else 3
    number = (179, 160, 188, 171)
    phase = (82, 173, 172, 184)
    extra = (224, 236, 234, 244)
    middle = (117, 217, 138, 242)
    screen = {(0, 0, 180, 18): title, number: 0x830FACF5, phase: 0x625382AC}
    assert not shop.fusion_standby(screen.get, turn, dragon)
    screen[number] = turn_crc
    assert not shop.fusion_standby(screen.get, turn, dragon)
    screen[phase] = 0xE171F019
    assert not shop.fusion_standby(screen.get, other_turn, dragon)
    assert shop.fusion_standby(screen.get, turn, dragon)
    with pytest.raises(SystemExit, match="Standby fusion"):
        shop.fusion_standby(screen.get, turn, not dragon)

    screen[(x, 246, x + 29, 273)] = face
    assert not shop.fusion_on_field(screen.get, turn, dragon)
    screen[phase] = 0x625382AC
    screen[extra] = 0x28ECADD0
    assert not shop.fusion_on_field(screen.get, turn, not dragon)
    assert not shop.fusion_on_field(screen.get, other_turn, dragon)
    with pytest.raises(SystemExit, match="two cards"):
        shop.fusion_on_field(screen.get, turn, dragon)
    screen[extra] = 0x6F504D36
    with pytest.raises(SystemExit, match="still active"):
        shop.fusion_on_field(screen.get, turn, dragon)
    screen[middle] = spell
    assert shop.fusion_on_field(screen.get, turn, dragon)


def test_reply_summon_turn_requires_typhoon(tmp_path, monkeypatch, capsys):
    (tmp_path / "yugioh2011_eur.nds").write_bytes(b"fixture")
    monkeypatch.setattr("sys.argv", ["check", "emu", str(tmp_path), "--salida", "--first-spell", "fusion",
                                    "--reply-rom", "other.nds", "--summon-turn", "5"])
    monkeypatch.setattr(shop.pac, "nitrofs_files", lambda data: {})
    monkeypatch.setattr(shop, "reply_files", lambda *args: ({}, TRUNADE))
    with pytest.raises(SystemExit) as exc:
        shop.main()
    assert exc.value.code == 2
    assert "require the Typhoon draw" in capsys.readouterr().err


@pytest.mark.parametrize("order", ["forward", "reverse"])
def test_deal_order_needs_consistent_partial_boards(order):
    left = order == "forward"
    lead, wrong = (left, not left), (not left, left)
    shop.check_deal_order([(False, False), lead, lead, (True, True)], order)
    for samples in ([(True, True)], [lead], [lead, wrong], [wrong, wrong]):
        with pytest.raises(SystemExit):
            shop.check_deal_order(samples, order)


@pytest.mark.parametrize("take", [False, True])
@pytest.mark.parametrize(("option", "factor"), [("--triple-rom", 3), ("--quadruple-rom", 4)])
def test_present_rom_uses_the_same_prize_pool(tmp_path, monkeypatch, take, option, factor):
    link = tmp_path / "yugioh2011_eur.nds"
    link.write_bytes(b"fixture")
    rom = tmp_path / "present.nds"
    flags = ["--double-factor", str(factor)] if take else ["--skip-double"]
    monkeypatch.setattr("sys.argv", ["check", "emu", str(tmp_path), "--after-win", "memory", "--collect",
                                     option, str(rom), *flags])
    monkeypatch.setattr(shop.pac, "nitrofs_files", lambda data: {})
    verify = Mock(return_value={"checked": True})
    deal = Mock(return_value=b"board")
    check = Mock()
    monkeypatch.setattr(shop, "present_files", verify)
    monkeypatch.setattr(shop, "resumed_board", deal)
    monkeypatch.setattr(shop, "start", Mock(return_value=b"save"))
    monkeypatch.setattr(shop, "check", check)
    shop.main()
    verify.assert_called_once_with({}, rom, b"fixture", factor)
    deal.assert_called_once_with({"checked": True}, double_tile=True)
    assert check.call_args.args[2] == rom
    args = check.call_args.kwargs
    assert args["prize_row"] == 0x375350A1 and args["present_factor"] == factor
    assert args["double_factor"] == (factor if take else None)


@pytest.mark.parametrize(("factor", "caption", "badge"), [
    (2, 0x6CAE9E84, 0x0AAE9562),
    (3, 0x49B12F15, 0x361E67DD),
    (4, 0x603722E7, 0x8DFDC0FD),
])
def test_present_requires_caption_face_and_badge(factor, caption, badge):
    screen = {shop.CAPTION: caption, (40, 328, 72, 344): badge, (176, 336, 196, 360): 0x549018F1}
    for choice in (2, 3, 4):
        assert shop.present_visible(screen.get, choice) == (choice == factor)
    for rect in screen:
        assert not shop.present_visible({**screen, rect: 0}.get, factor)
    assert not shop.present_visible(screen.get, factor, 64)
    screen[48, 328, 80, 344] = screen.pop((40, 328, 72, 344))
    assert shop.present_visible(screen.get, factor, 64)
    assert not shop.present_visible(screen.get, factor)


@pytest.mark.parametrize("offset", [0, 4])
def test_prize_art_requires_unique_position_and_neighboring_back(offset):
    region = (135 + offset, 234, 151 + offset, 250)
    neighbor = (176, 234, 196, 258)
    screen = {region: 0x7C52E656, neighbor: shop.CARD_BACK}
    assert shop.prize_art_visible(screen.get, offset)
    assert not shop.prize_art_visible(screen.get, 4 - offset)
    assert not shop.prize_art_visible({**screen, neighbor: 0}.get, offset)
    screen[139 - offset, 234, 155 - offset, 250] = screen[region]
    assert not shop.prize_art_visible(screen.get, offset)


def test_tile_taps_keep_their_screen_coordinates(monkeypatch):
    tap = Mock()
    monkeypatch.setattr(shop, "tap_screen", tap)
    for i in range(9):
        shop.tap_tile(None, None, i)
        tap.assert_called_with(None, None, 146 + 40 * (i % 3), 57 + 51 * (i // 3))


@pytest.mark.parametrize("extra", [
    ["--deal-order", "forward"],
    ["--deal-order", "reverse", "--clear-pairs", "3"],
    ["--multiplier", "2"],
    ["--prizes", "--multiplier", "2"],
    ["--double-factor", "2"],
    ["--skip-double"],
    ["--triple-rom", "edited"],
    ["--quadruple-rom", "edited"],
    ["--collect", "--quadruple-rom", "edited", "--double-factor", "3"],
    ["--collect", "--quadruple-rom", "edited", "--triple-rom", "other", "--skip-double"],
    ["--collect", "--triple-rom", "edited", "--double-factor", "2"],
    ["--collect", "--triple-rom", "edited", "--skip-double", "--rom", "other"],
    ["--collect", "--triple-rom", "edited", "--double-factor", "3", "--multiplier", "2"],
    ["--collect", "--triple-rom", "edited", "--skip-double", "--memory-stars", "2"],
    ["--collect", "--double-factor", "0"],
    ["--collect", "--double-factor", "10"],
    ["--collect", "--skip-double", "--double-factor", "2"],
    ["--collect", "--multiplier", "0"],
    ["--collect", "--multiplier", "10"],
    ["--clear-pairs", "3", "--multiplier", "2"],
    ["--clear-pairs", "2", "--collect"],
    ["--art-offset", "0"],
    ["--collect", "--art-offset", "4", "--memory-stars", "2"],
    ["--collect", "--badge-x", "64"],
    ["--clear-pairs", "1"],
    ["--clear-pairs", "4"],
    ["--save-next"],
    ["--save-resumed"],
    ["--clear-pairs", "3", "--save-next", "--save-resumed"],
    ["--hint-count", "1"],
    ["--hint-display", "blink", "--hint-count", "2"],
    ["--clear-pairs", "3", "--save-next", "--resume-next", "pairs", "--hint-count", "1"],
    ["--hint-display", "steady", "--memory-stars", "2"],
    ["--hint-display", "blink", "--save-next"],
    ["--hint-display", "steady", "--collect"],
    ["--resume-next", "pairs"],
    ["--clear-pairs", "3", "--resume-next", "hint"],
    ["--clear-pairs", "2", "--save-next", "--resume-next", "pairs"],
    ["--save-next", "--collect"],
    ["--clear-pairs", "3", "--save-next", "--memory-stars", "2"],
])
def test_invalid_memory_options(monkeypatch, extra):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--after-win", "memory", *extra])
    with pytest.raises(SystemExit) as exc:
        shop.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("route", [[], ["--after-win", "shop"], ["--after-win", "reply"]])
def test_collection_requires_memory(monkeypatch, route):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--collect", *route])
    with pytest.raises(SystemExit) as exc:
        shop.main()
    assert exc.value.code == 2


@pytest.mark.parametrize(("flags", "show", "resume"), [
    ([], False, False),
    (["--prizes"], True, False),
    (["--collect"], True, True),
    (["--collect", "--skip-double"], True, True),
    (["--collect", "--double-factor", "3"], True, True),
    (["--collect", "--deal-order", "forward"], True, True),
    (["--collect", "--deal-order", "reverse"], True, True),
    (["--hint-display", "steady"], True, True),
    (["--hint-display", "blink", "--hint-count", "1"], True, True),
    (["--clear-pairs", "3", "--save-next", "--resume-next", "hint", "--hint-count", "1", "--save-resumed"], True, True),
    (["--hint-display", "blink"], True, True),
    (["--clear-pairs", "2"], True, True),
    (["--clear-pairs", "3"], True, True),
    (["--clear-pairs", "3", "--save-next"], True, True),
    (["--clear-pairs", "3", "--save-next", "--resume-next", "pairs"], True, True),
    (["--clear-pairs", "3", "--save-next", "--resume-next", "pairs", "--save-resumed"], True, True),
    (["--clear-pairs", "3", "--save-next", "--resume-next", "hint"], True, True),
    (["--collect", "--multiplier", "2"], True, True),
])
def test_board_options_resume_a_board(tmp_path, monkeypatch, flags, show, resume):
    (tmp_path / "yugioh2011_eur.nds").write_bytes(b"fixture")
    monkeypatch.setattr("sys.argv", ["check", "emu", str(tmp_path), "--after-win", "memory", *flags])
    monkeypatch.setattr(shop.pac, "nitrofs_files", lambda data: {})
    deal = Mock(return_value=b"board")
    start = Mock(return_value=b"save")
    check = Mock()
    monkeypatch.setattr(shop, "resumed_board", deal)
    monkeypatch.setattr(shop, "start", start)
    monkeypatch.setattr(shop, "check", check)
    shop.main()
    assert deal.call_count == int(resume)
    assert check.call_args.kwargs["deal_order"] == (flags[-1] if "--deal-order" in flags else None)
    assert check.call_args.kwargs["hint_display"] == (flags[1] if "--hint-display" in flags else None)
    count = 1 if "--hint-count" in flags else 3
    assert check.call_args.kwargs["hint_count"] == count
    if "--hint-display" in flags:
        assert deal.call_args.kwargs == {"hint_count": count}
    if "--collect" in flags:
        assert deal.call_args.kwargs == {"double_tile": "--skip-double" in flags or "--double-factor" in flags}
        assert check.call_args.kwargs["double_factor"] == (3 if "--double-factor" in flags else None)
    expected = b"board" if resume else None
    save_next = "--save-next" in flags
    assert start.call_args.kwargs == {"salida": True, "show_prizes": show, "board": expected, "save_next": save_next}
    assert check.call_args.kwargs["save_next"] == save_next
    assert check.call_args.kwargs["resume_next"] == (flags[flags.index("--resume-next") + 1] if "--resume-next" in flags else None)
    assert check.call_args.kwargs["save_resumed"] == ("--save-resumed" in flags)
    assert check.call_args.kwargs["board"] == expected
    assert check.call_args.kwargs["clear_pairs"] == (int(flags[1]) if "--clear-pairs" in flags else None)
    assert check.call_args.kwargs["multiplier"] == (2 if "--multiplier" in flags else 1)
    assert (check.call_args.kwargs["prize_row"] is not None) == show


@pytest.mark.parametrize("cid", [5389, 4007])
def test_resume_uses_the_selected_rom(monkeypatch, cid):
    script = SimpleNamespace(data=bytes(0x30) + struct.pack("<6H", 1, 2, 3, cid, 7202, 6963))
    monkeypatch.setattr(shop.pac, "parse_pac", lambda data: [("duel01.lzws", data)])
    monkeypatch.setattr(shop.rpg_ws, "parse", lambda data: data)
    monkeypatch.setattr(shop.rpg_ws, "shop_duels", lambda value: {770: ("Salida Noula", 0, 11)})
    hint = shop.resumed_board({shop.ARCHIVE: script}, hint_count=3)
    single = shop.resumed_board({shop.ARCHIVE: script}, hint_count=1)
    assert single == hint[:10] + b"\x04\x00" + hint[12:]
    assert struct.unpack("<22H", hint) == (11, cid, 7202, 6963, 8, 5, 13, 14, 14, 15, 15, 16, 16, 4, *([1] * 8))
    board = shop.resumed_board({shop.ARCHIVE: script})
    double = shop.resumed_board({shop.ARCHIVE: script}, double_tile=True)
    assert double == board[:22] + b"\x07\x00" + board[24:]
    assert struct.unpack("<22H", board) == (11, cid, 7202, 6963, 14, 14, 8, 15, 15, 16, 16, 3, 13, *([1] * 9))


@pytest.mark.parametrize(("cid", "index", "shift"), [(5389, 1042, 0), (4007, 245, 4)])
@pytest.mark.parametrize("multiplier", [1, 2, 9])
@pytest.mark.parametrize(("special", "factor"), [(3, None), (7, None), (7, 2), (7, 3), (7, 4)])
def test_saved_pair_requires_exact_reward(monkeypatch, cid, index, shift, multiplier, special, factor):
    board = struct.pack("<22H", 11, cid, 7202, 6963, 14, 14, 8, 15, 15, 16, 16, special, 13, *([1] * 9))
    data = bytearray(0x4000)
    data[0x3804:0x3812] = b"data/car01.ws\0"
    data[0x28B2:0x28DE] = board
    cart = SimpleNamespace(profile=0, story=0x3800, backup=bytearray(len(data)), addr={"gSaveLoadState": 0},
                           word=lambda site: 1)
    cart.cpu = SimpleNamespace(mem_read=lambda site, size: cart.backup[site:site + size])
    machine = Mock()
    machine.call.return_value = 1
    monkeypatch.setattr(replays, "cartridge", lambda link, hooks: (machine, cart))

    def verify():
        return shop.verify_collection(None, data, board, multiplier, double_factor=factor)

    with pytest.raises(SystemExit, match="matched pair"):
        verify()
    struct.pack_into("<3H", data, 0x28CC, 0x104, 0x104, 4)
    struct.pack_into("<H", data, 0x28CC + 14, 1 if factor else 4)
    with pytest.raises(SystemExit, match="matched pair"):
        verify()
    struct.pack_into("<H", data, 0x28CC + 14, 4 if factor else 1)
    copies = min(9, multiplier * (factor or 1))
    wrong_counts = (0, 1, 3) if copies == 4 else (0, 1 if copies != 1 else 2)
    for count in wrong_counts:
        data[0x906 + index // 2] = count << shift
        with pytest.raises(SystemExit, match="copies of"):
            verify()
    data[0x906 + index // 2] = copies << shift
    with pytest.raises(SystemExit, match="flags for"):
        verify()
    data[0x116F + index] = 11
    assert verify() == copies
    data[0x906 + index // 2] |= 1 << (4 - shift)
    with pytest.raises(SystemExit, match="copies of"):
        verify()
    data[0x906 + index // 2] = copies << shift
    other = 245 if index == 1042 else 1042
    data[0x906 + other // 2] = 1 << (4 - shift)
    with pytest.raises(SystemExit, match="copies of"):
        verify()


@pytest.mark.parametrize(("mode", "special", "again"), [
    ("pairs", 3, False), ("hint", 5, False), ("pairs", 3, True), ("hint", 4, True), ("hint", 5, True),
])
def test_resume_uses_the_same_field_save(tmp_path, monkeypatch, mode, special, again):
    fixture = tmp_path / "fixture"
    fixture.write_bytes(b"fixture")
    kinds = (8, 14, 13, 15, 16, 14, 16, 15, special)
    boots = []

    def play(root, *args, **kwargs):
        save = root / "test.sav"
        boots.append((save.read_bytes(), kwargs.get("resume")))
        if kwargs.get("save_next"):
            save.write_bytes(b"field save" if len(boots) == 1 else b"second save")

    sheet = shop.SavedSheet(kinds, (7570, 7202, 8188), 0xA683, b"copies")
    verify = Mock(return_value=sheet)
    monkeypatch.setattr(shop, "play", play)
    monkeypatch.setattr(shop, "verify_collection", verify)
    count = 1 if special == 4 else 3
    shop.check(fixture, tmp_path, fixture, b"start", 3, 1240, salida=True, after_win="memory",
               board=b"board", clear_pairs=3, save_next=True, resume_next=mode, save_resumed=again, hint_count=count)
    assert verify.call_count == 1 + again
    verify.assert_any_call(tmp_path, b"field save", b"board", next_sheet=3, resume_next=mode, hint_count=count)
    if again:
        verify.assert_called_with(tmp_path, b"second save", b"board", next_sheet=3, resume_next=mode, previous=sheet, hint_count=count)
    assert boots == [(b"start", None), (b"field save", kinds)]


def test_hint_samples_require_distinct_blink_and_steady_patterns():
    face = (1, 2, 3)
    blank = (shop.EMPTY_CENTER,) * 3
    shop.check_hint_samples([face] * 3, "steady")
    shop.check_hint_samples([face, blank, face], "blink")
    for samples, mode in (([face], "steady"), ([face] * 3, "blink"), ([face, blank, face], "steady"),
                          ([blank] * 3, "blink"), ([face, face, (1, 3, 2)], "steady"),
                          ([face, (1, shop.EMPTY_CENTER, 3), face], "blink")):
        with pytest.raises(SystemExit):
            shop.check_hint_samples(samples, mode)


@pytest.mark.parametrize("slot", [1, 2, 4, 5, 6, 7, 8])
def test_single_hint_can_show_dp_or_either_prize_copy(slot):
    kinds = (8, 15, 13, 4, 14, 16, 15, 16, 14)
    centers = [shop.EMPTY_CENTER] + [shop.CARD_BACK] * 8
    centers[3] = 123
    assert not shop.visible_hints(centers, kinds)
    centers[slot] = shop.EMPTY_CENTER
    assert not shop.visible_hints(centers, kinds)
    centers[slot] = 456
    assert shop.visible_hints(centers, kinds) == (slot,)
    centers[1 if slot != 1 else 2] = 456
    assert not shop.visible_hints(centers, kinds)


def test_hint_samples_reject_backs_and_wrong_count():
    face = (456,)
    shop.check_hint_samples([face] * 3, "steady", 1)
    shop.check_hint_samples([face, (shop.EMPTY_CENTER,), face], "blink", 1)
    for row in ((shop.CARD_BACK,), (456, 123, 123), (), (shop.EMPTY_CENTER,)):
        with pytest.raises(SystemExit):
            shop.check_hint_samples([row] * 3, "steady", 1)


def test_tile_hints_exclude_the_spy_card_and_blank_frames():
    kinds = (8, 15, 13, 14, 15, 16, 5, 16, 14)
    centers = [shop.EMPTY_CENTER] + [shop.CARD_BACK] * 8
    centers[6] = 123
    centers[5] = centers[7] = 456
    assert not shop.visible_hints(centers, kinds)
    centers[8] = shop.EMPTY_CENTER
    assert not shop.visible_hints(centers, kinds)
    centers[8] = 789
    assert shop.visible_hints(centers, kinds) == (5, 7, 8)
    centers[2] = 321
    assert not shop.visible_hints(centers, kinds)


def test_saved_pairs_follow_the_random_positions():
    kinds = (8, 14, 13, 15, 16, 14, 16, 15, 5)
    assert shop.saved_pairs(kinds) == ((1, 5), (3, 7), (4, 6))
    with pytest.raises(SystemExit, match="distinct pairs"):
        shop.saved_pairs((*kinds[:6], 14, 15, 5))


def test_second_payout_uses_saved_prizes_and_preserves_neighbors():
    board = struct.pack("<4H", 11, 5389, 7202, 6963)
    data = bytearray(0x4000)
    cart = SimpleNamespace(profile=0, cpu=SimpleNamespace(mem_read=lambda site, size: data[site:site + size]))
    struct.pack_into("<23H", data, 0x28B0, 100, 11, 8187, 8188, 7202,
                     8, 3, 13, 14, 14, 15, 15, 16, 16, 4, *([1] * 8))
    data[0xE0] = 4
    data[0x2ED4:0x2ED7] = b"\x83\xA6\x00"  # Day 9859, order 2.
    data[0x906 + 1042 // 2] = 1
    data[0x906 + 2221 // 2] = 16
    repeated = 0x906 + 2403 // 2
    adjacent = 0x906 + 3272 // 2
    data[repeated] = 0x17  # An unrelated card already occupies the low nibble.
    first = shop.verify_next_sheet(cart, board, 3)

    def verify():
        return shop.verify_next_sheet(cart, board, 3, previous=first)

    with pytest.raises(SystemExit, match="clear count"):
        verify()
    struct.pack_into("<H", data, 0x28B0, 101)
    # The pending prizes are different from the ones just awarded.
    struct.pack_into("<3H", data, 0x28B4, 7570, 5389, 6963)
    data[0x2ED5] = 0x66  # Same day, now order 1.
    data[adjacent] = 0x11
    data[repeated] = 0x27
    for index in (3272, 3273, 2403):
        data[0x116F + index] = 1
    assert verify().prizes == (7570, 5389, 6963)
    for offset, value, label in (
        (repeated, 0x17, "copies of 7202"),
        (repeated, 0x37, "copies of 7202"),
        (repeated, 0x26, "only the three"),
        (adjacent, 0x01, "copies of 8188"),
        (adjacent, 0x12, "copies of 8187"),
        (0x906 + 2717 // 2, 16, "copies of 7570"),
        (0x116F + 2403, 8, "acquired 7202"),
        (0x2ED4, 2, "unchanged milestone"),
        (0x2ED5, 0xE6, "appended again"),
    ):
        old = data[offset]
        data[offset] = value
        with pytest.raises(SystemExit, match=label):
            verify()
        data[offset] = old


@pytest.mark.parametrize("pairs", (2, 3))
def test_next_sheet_requires_new_snapshot_and_one_payout(pairs):
    board = struct.pack("<4H", 11, 5389, 7202, 6963)
    data = bytearray(0x4000)
    cart = SimpleNamespace(profile=0, cpu=SimpleNamespace(mem_read=lambda site, size: data[site:site + size]))
    struct.pack_into("<23H", data, 0x28B0, 100, 11, 7570, 7202, 8188,
                     8, 3, 13, 14, 14, 15, 15, 16, 16, 4, *([1] * 8))
    data[0xE0] = 4
    data[0x2ED4] = 1
    data[0x906 + 1042 // 2] = 1
    data[0x906 + 2403 // 2] = 16
    data[0x906 + 2221 // 2] = 16 if pairs == 3 else 0
    kinds = shop.verify_next_sheet(cart, board, pairs).kinds
    assert shop.saved_pairs(kinds) == ((3, 4), (5, 6), (7, 8))
    with pytest.raises(SystemExit, match="fresh deal"):
        shop.verify_next_sheet(cart, board, pairs, hint_count=3)
    for count, kind in ((1, 4), (3, 5)):
        data[0x28BC] = kind
        assert shop.verify_next_sheet(cart, board, pairs, hint_count=count).kinds[1] == kind
        with pytest.raises(SystemExit, match="fresh deal"):
            shop.verify_next_sheet(cart, board, pairs, hint_count=4 - count)
    with pytest.raises(SystemExit, match="fresh deal"):
        shop.verify_next_sheet(cart, board, pairs)
    data[0x28BC] = 3

    for offset, value, label in (
        (0x28B0, 99, "clear count"), (0x28B2, 10, "rival"), (0xE0, 0, "flag"),
        (0x2ED6, 0xFF, "event"), (0x28B4, 1, "pool"), (0x28BA, 14, "fresh deal"),
        (0x28CC, 1, "only surrender"), (0x28CF, 1, "only surrender"),
        (0x906 + 1042 // 2, 2, "copies"), (0x906 + 2221 // 2, 16 if pairs == 2 else 0, "copies"),
    ):
        old = data[:]
        if label == "event":
            data[0x2ED5] = 0xC0
        data[offset] = value
        with pytest.raises(SystemExit, match=label):
            shop.verify_next_sheet(cart, board, pairs)
        data[:] = old
