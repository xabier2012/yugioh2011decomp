"""Verify the scope of the story deck redirect without a cartridge image."""

import struct

import check_deck_redirect as redirect
import deck_index
import pac
import pytest


def archive(row22, row23=redirect.SALIDA.stem):
    names = ["Example"] * deck_index.COUNT
    names[22:24] = row22, row23
    stems = ("Example", redirect.NARUMI.stem, redirect.SALIDA.stem, redirect.REPLACEMENT, redirect.ROSSI)
    decks = [(stem.lower() + ".ydc", b"fixture") for stem in stems]
    index, text = deck_index.pack(names, {name for name, _ in decks})
    return {
        redirect.BIN: pac.pack_pac([(deck_index.INDEX, index), ("other", b"x"), (deck_index.NAMES, text)]),
        redirect.DECK: pac.pack_pac(decks),
    }


def test_only_the_requested_row_changes():
    base = archive(redirect.NARUMI.stem)
    edit = archive(redirect.REPLACEMENT)
    assert redirect.redirect(base, redirect.REPLACEMENT) == edit
    assert redirect.redirect(base, redirect.REPLACEMENT, edit) is edit
    assert base == archive(redirect.NARUMI.stem)
    with pytest.raises(SystemExit, match="changed NitroFS"):
        redirect.redirect(base, redirect.REPLACEMENT, base)
    with pytest.raises(SystemExit, match="only row 22"):
        redirect.redirect(base, redirect.REPLACEMENT, archive(redirect.REPLACEMENT, "Example"))
    with pytest.raises(SystemExit, match="only row 22"):
        redirect.redirect(base, "Example", edit)


def test_salida_redirect_keeps_narumi_and_rejects_the_wrong_row():
    base = archive(redirect.NARUMI.stem)
    edit = archive(redirect.NARUMI.stem, redirect.ROSSI)
    target = redirect.SALIDA
    assert redirect.redirect(base, redirect.ROSSI, target=target) == edit
    assert redirect.redirect(base, redirect.ROSSI, edit, target=target) is edit
    for other in (archive(redirect.ROSSI), archive(redirect.ROSSI, redirect.ROSSI)):
        with pytest.raises(SystemExit, match="only row 23"):
            redirect.redirect(base, redirect.ROSSI, other, target=target)
    with pytest.raises(ValueError, match="another deck"):
        redirect.redirect(base, target.stem.lower(), target=target)
    assert base == archive(redirect.NARUMI.stem)


@pytest.mark.parametrize("key", [redirect.DECK, "unexpected.pac"])
def test_other_files_rejected(key):
    base = archive(redirect.NARUMI.stem)
    edit = archive(redirect.REPLACEMENT)
    edit[key] = b"changed"
    with pytest.raises(SystemExit, match="changed NitroFS"):
        redirect.redirect(base, redirect.REPLACEMENT, edit)


def test_same_file_in_another_case_is_not_a_redirect():
    with pytest.raises(ValueError, match="another deck"):
        redirect.redirect(archive(redirect.NARUMI.stem), redirect.NARUMI.stem.lower())


def test_section_sort_uses_internal_indices_not_card_ids():
    raw = bytearray(192)
    struct.pack_into("<III3H", raw, 0, 3, 2, 1, 21, 21, 30)
    struct.pack_into("<2H", raw, 0x84, 18, 30)
    struct.pack_into("<H", raw, 0xA2, 21)
    expected = raw.copy()
    struct.pack_into("<3H", expected, 12, 30, 21, 21)
    struct.pack_into("<2H", expected, 0x84, 30, 18)
    assert redirect.sorted_deck(raw, {21: 1, 30: 0, 18: 2}) == expected
