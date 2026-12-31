"""Negative controls for Card List membership and the single-card CSV edit."""

import check_card_list as lists
import pytest


def test_membership_uses_the_matching_slot():
    table = bytearray(8 * 4)
    for index, pair in enumerate(((6, 32), (5, 6), (32, 0)), 1):
        table[8 * index + 3:8 * index + 5] = bytes(pair)
    assert lists.members(table, 6) == [1]
    assert lists.members(table, 32) == [1]
    assert lists.members(table, 5) == [2]


def test_only_harpie_girl_moves():
    table = bytearray(8 * (lists.HARPIE + 1))
    offset = 8 * lists.HARPIE + 3
    table[offset] = 6
    edited = table.copy()
    edited[offset] = 5
    lists.check_table(table, edited, True)
    lists.check_table(table, table, False)
    for value, moved in ((table, True), (edited, False)):
        with pytest.raises(SystemExit, match="single-card edit"):
            lists.check_table(table, value, moved)
    for change in (offset - 3, offset + 1, offset - 8):
        other = edited.copy()
        other[change] ^= 1
        with pytest.raises(SystemExit, match="single-card edit"):
            lists.check_table(table, other, True)
