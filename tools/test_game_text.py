"""Synthetic GAME and DLG message pairs."""

import json
import struct
from pathlib import Path

import game_text as game
import pytest


def row(i, text):
    return json.dumps({"id": i, "text": text}, ensure_ascii=False)


def pair(*raw):
    index = bytearray(4)
    data = bytearray()
    for block in raw:
        data.extend(block)
        data.extend(bytes(4 - len(block) % 4))
        index.extend(struct.pack("<I", len(data)))
    return bytes(index), bytes(data)


@pytest.mark.parametrize("kind", ["game", "dlg"])
@pytest.mark.parametrize(
    "lang,text,raw",
    [
        ("e", "test", b"test"),
        ("s", "ñ", b"\xf1"),
        ("j", "あ", b"\x82\xa0"),
        ("r", "$Rあ(い)", b"$R\x82\xa0(\x82\xa2)"),
        ("k", "가", b"\xb0\xa1"),
    ],
)
def test_edit_and_reorder(kind, lang, text, raw):
    original = pair(b"", b"%s", b"")
    lines = [row(0, ""), row(1, "@2" + text + "@0\r\n%s"), row(2, "abcd")]
    result = game.build_files(kind, lang, *original, reversed(lines))
    assert result == pair(b"", b"@2" + raw + b"@0\r\n%s", b"abcd")
    assert game.export_lines(lang, *result) == lines
    assert game.build_files(kind, lang, *result, lines) == result


@pytest.mark.parametrize(
    "edited",
    ["%d%s", "%s%d", "%s%02d", "%s%02d%%%s", "%s%02d%%%", "%s%02d%v", ""],
)
def test_preserve_percent_sequences(edited):
    template = pair(b"", b"%s %02d %%")
    with pytest.raises(ValueError, match="ID 1: preserve percent"):
        game.build_files("game", "e", *template, [row(1, edited), row(0, "")])


def test_percent_sequences_are_local_to_each_id():
    template = pair(b"A%s", b"B%d", b"100%")
    lines = [row(0, "%s"), row(1, "%d"), row(2, "50%")]
    assert game.build_files("game", "e", *template, lines) == pair(b"%s", b"%d", b"50%")
    with pytest.raises(ValueError, match="ID 0"):
        game.build_files("game", "e", *template, [row(0, ""), row(1, "%s%d"), lines[2]])


@pytest.mark.parametrize("kind,limit", [("game", 2048), ("dlg", 512)])
def test_limits_include_termination_and_padding(kind, limit):
    template = pair(b"")
    text = "あ" * (limit // 2 - 1) + "x"
    assert len(game.build_files(kind, "j", *template, [row(0, text)])[1]) == limit
    with pytest.raises(ValueError, match=f"{limit} bytes"):
        game.build_files(kind, "j", *template, [row(0, text + "x")])


def test_large_game_message_cannot_grow_or_raise_another_slots_limit():
    template = pair(b"x" * 2500, b"")
    lines = game.export_lines("j", *template)
    assert game.build_files("game", "j", *template, lines) == template
    with pytest.raises(ValueError, match="2504 bytes"):
        game.build_files("game", "j", *template, [row(0, "x" * 2504), lines[1]])
    with pytest.raises(ValueError, match="2048 bytes"):
        game.build_files("game", "j", *template, [lines[0], row(1, "x" * 2048)])


@pytest.mark.parametrize(
    "name", ["game_x.jsonl", "dlg_.jsonl", "game_ee.jsonl", "game_r.txt", "msg_s.jsonl"]
)
def test_wrong_filename(name):
    with pytest.raises(ValueError, match="expected game_"):
        game.filenames(Path(name))


def test_template_and_id_checks():
    index, data = pair(b"A", b"B")
    lines = [row(0, "A"), row(1, "B")]
    with pytest.raises(ValueError, match="final offset"):
        game.build_files("dlg", "s", index, data[:-1], lines)
    with pytest.raises(ValueError, match="duplicate dlg text ID"):
        game.build_files("dlg", "s", index, data, [lines[0], lines[0]])
    with pytest.raises(ValueError, match="expected 2 texts"):
        game.build_files("game", "s", index, data, lines[:1])


def test_export_subset_and_rebuild(tmp_path):
    bin2 = tmp_path / "bin2"
    bin2.mkdir()
    folder = tmp_path / "edits"
    dest = folder / "game_s.jsonl"
    idx, txt = game.filenames(dest)
    original = pair(b"\xf1", b"%d")
    for name, blob in zip([idx, txt], original):
        (bin2 / name).write_bytes(blob)
    with pytest.raises(FileNotFoundError):
        game.export(bin2, folder, "s")
    assert not folder.exists()
    game.export(bin2, folder, "s", "game")
    assert list(folder.iterdir()) == [dest]
    assert dest.read_text(encoding="utf-8").splitlines() == [row(0, "ñ"), row(1, "%d")]
    dest.write_text(row(1, "X%d") + "\n" + row(0, "test"), encoding="utf-8-sig")
    with pytest.raises(ValueError, match="overwrite"):
        game.export(bin2, folder, "s", "game")
    with pytest.raises(ValueError, match="overwrite"):
        game.build(dest, bin2, bin2)
    game.build(dest, bin2, folder)
    assert ((folder / idx).read_bytes(), (folder / txt).read_bytes()) == pair(
        b"test", b"X%d"
    )
    assert ((bin2 / idx).read_bytes(), (bin2 / txt).read_bytes()) == original
