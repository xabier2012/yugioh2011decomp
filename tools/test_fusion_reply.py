"""Check the two supported turn 2 draws without requiring a ROM."""

import struct

import pac
import pytest
from check_deck_redirect import DECK, PLAYER
from check_fusion_reply import DE_SPELL, TRUNADE, TYPHOON, reply_files


def archive(replacement):
    raw = bytearray(96)
    struct.pack_into("<H", raw, 8, 40)
    struct.pack_into("<H", raw, 64, replacement)
    return pac.pack_pac([(PLAYER, bytes(raw))])


@pytest.mark.parametrize("replacement, draw", [(DE_SPELL, TYPHOON), (TRUNADE, TRUNADE)])
def test_reply_deck_is_the_only_change(tmp_path, replacement, draw):
    files = {DECK: archive(5131)}
    link = b"link" + files[DECK] + b"tail"
    path = tmp_path / "edited.nds"
    edited = archive(replacement)
    path.write_bytes(b"link" + edited + b"tail")
    assert reply_files(files, link, path) == ({DECK: edited}, draw)
    assert files[DECK] == archive(5131)
    for wrong in (link, b"link" + archive(TYPHOON) + b"tail", b"link" + edited + b"edit"):
        path.write_bytes(wrong)
        with pytest.raises(SystemExit, match="only De-Spell"):
            reply_files(files, link, path)
