"""Check language selection and signed Card List profiles without starting melonDS."""

import struct
import sys
import zlib
from contextlib import contextmanager
from unittest.mock import Mock

import check_card_list as lists
import check_card_tables as tables
import check_melonds_exchange as exchange
import pytest


@pytest.mark.parametrize(("option", "firmware", "profile_id"), [((), "EN", 1), (("--language", "SP"), "SP", 5)])
def test_puzzle_language(tmp_path, monkeypatch, option, firmware, profile_id):
    profile = lists.PROFILES[1]
    end = profile + lists.PROFILE_SIZE - 4
    staged = bytearray(end + 4)
    staged[profile + 0x2439] = 0xF9
    monkeypatch.setattr(lists, "start", lambda *args, **kwargs: bytes(staged))
    monkeypatch.setattr(lists, "stage_card_list", lambda data: data)
    (tmp_path / "yugioh2011_eur.nds").write_bytes(b"test")
    monkeypatch.setattr(tables.pac, "nitrofs_files", lambda data: {tables.ARCHIVE: b"cards"})
    monkeypatch.setattr(tables, "run", Mock())
    play = Mock()
    monkeypatch.setattr(tables, "play", play)

    @contextmanager
    def session(emulator, link, backup, *, trade, resume, rom, language):
        assert language == firmware
        assert trade and resume
        assert backup[profile + 0x2439] == 0xF8 | profile_id
        assert struct.unpack_from("<I", backup, end)[0] == zlib.crc32(backup[profile:end])
        for index in tables.COLLECTION:
            assert backup[profile + lists.COLLECTION + lists.FLAGS + index] == 0x19
        yield None, tmp_path, None

    monkeypatch.setattr(exchange, "field_session", session)
    monkeypatch.setattr(sys, "argv", ["test", str(tmp_path), "--selection", "original", "--melonds", "emu", *option])
    tables.main()
    play.assert_called_once_with(tmp_path, False, language=firmware)


def test_puzzle_language_requires_emulator(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["test", "link", "--selection", "original", "--language", "SP"])
    with pytest.raises(SystemExit):
        tables.main()
    assert "--language requires --melonds" in capsys.readouterr().err


@pytest.mark.parametrize("language", [-1, 8])
def test_bad_language_cannot_overwrite_profile_flags(language):
    with pytest.raises(ValueError, match="profile language"):
        lists.cartridge(None, (), language=language)
