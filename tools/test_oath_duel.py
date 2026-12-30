"""Verify the single-card edit before starting a duel."""

import struct

import check_oath_duel as oath
import pac
import pytest


def test_exactly_one_fossil_dig_replaced(tmp_path, monkeypatch):
    def archive(left, right):
        deck = bytearray(96)
        struct.pack_into("<H", deck, 8, 40)
        struct.pack_into("<2H", deck, 52, left, right)
        return pac.pack_pac([(oath.NARUMI.stem.lower() + ".ydc", bytes(deck))])

    base = archive(oath.FOSSIL_DIG, oath.FOSSIL_DIG)
    correct = archive(oath.OATH, oath.FOSSIL_DIG)
    monkeypatch.setattr(pac, "nitrofs_files", lambda rom: {oath.DECK: base})
    path = tmp_path / "edited.nds"
    path.write_bytes(b"header" + correct)
    assert oath.oath_files(b"header" + base, path) == {oath.DECK: correct}
    for other in (base, archive(oath.FOSSIL_DIG, oath.OATH), archive(oath.OATH, oath.OATH), correct + b"x"):
        path.write_bytes(b"header" + other)
        with pytest.raises(SystemExit, match="only Narumi"):
            oath.oath_files(b"header" + base, path)
