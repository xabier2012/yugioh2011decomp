"""Synthetic duel questions with irregular lists and CP932 annotations."""

import struct

import pytest
import ydq
from card_prop import CID_END, CID_FIRST, RECORD_COUNT
from lz import LZ10, LZ11, compress, decompress

TEXT = """[DUEL QUESTION]
Turn=1
LimitTurn=-1
Phase=Draw
[Player0]
PlayerLP0=8000
CardInGame0_002=3500\t//\tテスト
CardInGame0_002_Face=1
CardInGame0_002_Turn=0
CardInDeck0=1
CardInDeck0_001=3510\t//\t例
CardInDeck0_002=3500
[Player1]
PlayerLP1=4000
[Equipment]
EquipAct000_Type=ONLYFACE
EquipAct000_DstPlayer=0
EquipAct000_DstLocate=11
EquipAct000_SrcCardID=3500\t//
EquipAct000_Param=1
[END]
"""
CIDS = {3500, 3510}


def encoded(text):
    return text.replace("\n", "\r\n").encode("cp932")


def test_lf_crlf_and_missing_final_newline():
    assert ydq.decode(encoded(TEXT), False) == TEXT
    for edited in (TEXT, TEXT.rstrip(), TEXT.replace("\n", "\r\n")):
        assert ydq.build_text(TEXT, edited, CIDS) == encoded(TEXT)


def test_edit_while_preserving_irregular_indices_and_comments():
    text = TEXT.replace("Phase=Draw", "Phase=MAIN1").replace("Turn=1", "Turn=3")
    text = text.replace("8000", "100").replace("3500", "3510").replace("例", "変更")
    text = text.replace("ONLYFACE", "ONLYINTURN").replace("Face=1", "Face=0")
    assert ydq.build_text(TEXT, text, CIDS) == encoded(text)


@pytest.mark.parametrize(
    "old,new,reason",
    [
        ("[Player1]", "[Player2]", "expected"),
        ("[END]", "[end]", "expected"),
        ("Turn=1\n", "", "line count"),
        ("PlayerLP0", "PlayerLP1", "expected"),
        ("PlayerLP1=4000", "PlayerLP1=0", "65535"),
        ("8000", "65536", "65535"),
        ("Draw", "draw", "phase"),
        ("Turn=-1", "Turn=-2", "decimal"),
        ("Deck0=1", "Deck0=2", "list count"),
        ("Deck0_001", "Deck0_000", "expected"),
        ("3510", "3511", "unknown card ID"),
        ("3510", "３５１０", "decimal"),
        ("Face=1", "Face=2", "0 or 1"),
        ("ONLYFACE", "OTHER", "equipment type"),
        ("DstLocate=11", "DstLocate=12", "location"),
        ("SrcCardID=3500", "SrcCardID=0", "unknown card ID"),
        ("Param=1", "Param=65536", "parameter"),
        ("例", "\x00", "control"),
        ("例", "🂡", "line 11"),
        ("例", "例" * 126, "too long"),
        ("\t//\t例", "\t//wrong", "comment"),
    ],
)
def test_invalid_edits(old, new, reason):
    with pytest.raises(ValueError, match=reason):
        ydq.build_text(TEXT, TEXT.replace(old, new), CIDS)


def test_line_limit_counts_both_crlf_bytes():
    prefix = "CardInDeck0_001=3510\t//\t"
    text = TEXT.replace("例", "a" * (252 - len(prefix)))
    assert ydq.build_text(TEXT, text, CIDS) == encoded(text)
    with pytest.raises(ValueError, match="too long"):
        ydq.build_text(TEXT, text.replace(prefix, prefix + "a"), CIDS)


@pytest.mark.parametrize("mode", [None, LZ10, LZ11])
def test_export_and_rebuild(tmp_path, mode):
    root = tmp_path / "source"
    archive = root / "example"
    archive.mkdir(parents=True)
    suffix = ".lzydq" if mode else ".ydq"
    source = archive / ("sample" + suffix)
    raw = encoded(TEXT)
    original = compress(raw, mode) if mode else raw
    source.write_bytes(original)
    binary = archive / "binary.ydq"
    binary.write_bytes(b"YQ" + bytes(9))
    output = tmp_path / "tables"
    ydq.export(root, output)
    assert not (output / "example/binary.ydq.txt").exists()
    with pytest.raises(ValueError, match="binary YQ"):
        ydq.export(binary, tmp_path / "binary.txt")
    with pytest.raises(ValueError, match="overwrite"):
        ydq.export(root, output)
    text = output / "example" / (source.name + ".txt")
    assert text.read_bytes() == TEXT.encode("utf-8")
    ids = tmp_path / "ids.bin"
    table = bytearray((CID_END - CID_FIRST) * 2)
    for index in range(1, RECORD_COUNT):
        struct.pack_into("<H", table, index * 2, index)
    ids.write_bytes(table)
    built = tmp_path / "build" / source.name
    ydq.build(source, text, ids, built)
    assert built.read_bytes() == original
    edited = TEXT.replace("8000", "500")
    text.write_bytes(edited.encode("utf-8-sig"))
    ydq.build(source, text, ids, built)
    result = built.read_bytes()
    if mode:
        assert result[0] == mode
        result = decompress(result)
    assert result == encoded(edited)
    for path in (source, text, ids):
        with pytest.raises(ValueError, match="overwrite"):
            ydq.build(source, text, ids, path)
    text.write_text("invalid")
    with pytest.raises(ValueError, match="line count"):
        ydq.build(source, text, ids, built)
    assert source.read_bytes() == original
