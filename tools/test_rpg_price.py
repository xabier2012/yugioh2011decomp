"""Synthetic offer tables, script guards and encoded DP totals."""

import struct

import pytest
import rpg_price
from message_text import decode_block, encode_block


def table(tmp_path, contents):
    folder = tmp_path / "bik01.lzws"
    folder.mkdir()
    path = folder / "price.csv"
    path.write_text(contents, encoding="utf-8")
    return path


@pytest.mark.parametrize("value", ["", "0", "-1", "65536", "1.5", "７５", "1,2", "75\n75", " 75", "01"])
def test_bad_row(tmp_path, value):
    with pytest.raises(ValueError):
        rpg_price.read_price(table(tmp_path, f"dp\n{value}\n"), "bik01")


def test_table_is_local(tmp_path):
    path = table(tmp_path, "dp\n")
    assert rpg_price.read_price(path, "bik01") is None
    with pytest.raises(ValueError):
        rpg_price.read_price(path, "bik02")
    for value in (1, 75, 65535):
        path.write_text(f"dp\n{value}\n", encoding="utf-8-sig")
        assert rpg_price.read_price(path, "bik01") == value


def script():
    code = bytearray(0x3900)
    code[0x384E:0x385C] = bytes.fromhex("b89c00bb230033c9ba0100e8a1e2")
    code[0x38A7:0x38B0] = bytes.fromhex("b83200bb0000e863e0")
    code[0x38C3:0x38CC] = bytes.fromhex("b8ceffbbffffe803e0")
    return code


@pytest.mark.parametrize("amount", [1, 50, 75, 32768, 65535])
def test_pair(amount):
    code = script()
    edited = rpg_price.set_price(bytes(code), "bik01", amount)
    for offset, expected in ((0x38A8, amount), (0x38C4, -amount)):
        struct.pack_into("<H", code, offset, expected & 0xFFFF)
    assert edited == code


@pytest.mark.parametrize("offset", [0x3852, 0x385A, 0x38A8, 0x38AB, 0x38AD, 0x38C4, 0x38C7, 0x38CA])
def test_reject_conflicting_script(offset):
    code = script()
    code[offset] ^= 1
    with pytest.raises(ValueError, match="conflicting"):
        rpg_price.set_price(bytes(code), "bik01", 75)


@pytest.mark.parametrize("text", ["50", "75 DP", "50 DP and 50DP", "1,50 DP", "-50 DP", "050 DP", ""])
def test_reject_conflicting_quote(text):
    blocks = [b""] * 35 + [encode_block("e", text)]
    with pytest.raises(ValueError, match="DP"):
        rpg_price.set_quote(blocks, "bik01", "e", 75, 256)


def test_quote_width_and_empty_hint():
    blocks = [b""] * 35 + [encode_block("j", "１回５０ＤＰ")]
    rpg_price.set_quote(blocks, "bik02", "j", 65535, 256)
    assert decode_block("j", blocks[35]) == "１回６５５３５ＤＰ"
    blocks = [b""] * 178 + [bytes(4)]
    rpg_price.set_quote(blocks, "bar01", "k", 1, 256)
    assert blocks[178] == bytes(4)


def test_confirmation_space():
    blocks = [b""] * 35 + [encode_block("e", "A" * 246 + " 50 DP")]
    with pytest.raises(ValueError, match="confirmation"):
        rpg_price.set_quote(blocks, "bik01", "e", 10000, 256)
