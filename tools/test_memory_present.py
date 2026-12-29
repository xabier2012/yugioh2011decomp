"""Checks for the memory reward inputs without a cartridge or emulator."""

import json
import zlib

import game_text
import lz
import memory_present as present
import ncgr
import pytest
from PIL import Image
from test_ncgr import character


@pytest.mark.parametrize(("language", "old", "new"), [
    ("e", "2x\ndoubled.", "3x\ntripled."),
    ("s", "doble\nduplican.", "triple\ntriplican."),
])
def test_local_change(language, old, new):
    row = json.dumps({"id": 4019, "text": old})
    assert json.loads(present.triple_message(language, row)) == {"id": 4019, "text": new}
    for bad in (row.replace("4019", "4018"), row.replace("2x", "4x").replace("doble", "simple")):
        with pytest.raises(ValueError, match="4019"):
            present.triple_message(language, bad)


def test_reward_sources(tmp_path, monkeypatch):
    # Synthetic linear sheet with a solid background. Keep the left half unchanged.
    raw = character(b"\x44" * 256, width=8, height=1)
    with pytest.raises(ValueError, match="original"):
        present.badge_sheet(raw, True)
    monkeypatch.setattr(present, "BADGE_CRC", zlib.crc32(raw))
    art = tmp_path / "Concentration"
    art.mkdir()
    badge = art / present.BADGE
    badge.write_bytes(lz.compress(raw, 0x10))
    text = tmp_path / "bin2"
    text.mkdir()
    for lang, words in (("e", b"2x doubled"), ("s", b"doble duplican")):
        index, data = game_text.pack_blocks([bytes(4)] * 4019 + [words + bytes(4 - len(words) % 4), bytes(4)])
        (text / f"game_indx_{lang}.bin").write_bytes(index)
        (text / f"game_text_{lang}.bin").write_bytes(data)

    for triple in (False, True):
        dest = tmp_path / str(triple)
        present.prepare(tmp_path, dest, triple)
        with pytest.raises(FileExistsError):
            present.prepare(tmp_path, dest, triple)
        for lang, word in (("e", "tripled"), ("s", "triplican")):
            table = dest / "text" / f"game_{lang}.jsonl"
            lines = table.read_text(encoding="utf-8").splitlines()
            assert (word in lines[4019]) == triple
            assert len(lines) == 4021 and json.loads(lines[4020])["text"] == ""
        png = dest / "tiles" / "Concentration" / (present.BADGE + ".png")
        with Image.open(png) as image:
            assert image.mode == "P" and image.size == (64, 8)
            for y in range(16):
                for x in range(32):
                    expected = 4
                    if triple and 19 <= x <= 30:
                        expected = int(present.THREE[y][x - 19], 16)
                    assert image.getpixel((x + 32 * (y // 8), y % 8)) == expected
        rebuilt = lz.decompress(ncgr.rebuild(badge.read_bytes(), png))
        changed = {(i - ncgr.DATA_START) // 32 for i, b in enumerate(raw) if b != rebuilt[i]}
        assert changed == ({2, 3, 6, 7} if triple else set())
