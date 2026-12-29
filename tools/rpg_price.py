"""Apply a story offer's price.csv to its script and localized DP quote.

Put a dp header and one decimal value next to code.csv, configure the
script and message exports together, then run ninja pac.
"""

import csv
import re
import struct
from dataclasses import dataclass
from pathlib import Path

from message_text import decode_block, encode_block


@dataclass(frozen=True)
class Offer:
    speaker: int
    message: int
    original: int
    # Calls to the dialogue, balance comparison and deduction, in script order.
    calls: tuple[tuple[int, int, int], ...]


OFFERS = {
    "bar01": Offer(22, 178, 100, (
        (0x3E92, 0x3ED8, 0x3EF1), (0x3F71, 0x3FB7, 0x3FD0), (0x4050, 0x4096, 0x40AF),
        (0x414B, 0x4197, 0x41B0), (0x4284, 0x42D0, 0x42EC),
    )),
    "bik01": Offer(156, 35, 50, ((0x3859, 0x38AD, 0x38C9),)),
    "bik02": Offer(158, 35, 50, ((0x3841, 0x3895, 0x38B1),)),
    "car01": Offer(152, 55, 50, ((0x37A2, 0x37F6, 0x3812),)),
    "car02": Offer(154, 40, 50, ((0x39C8, 0x3A1C, 0x3A38),)),
}


def read_price(path: Path, group: str) -> int | None:
    if group not in OFFERS or path.parent.name != f"{group}.lzws":
        raise ValueError(f"{path}: expected a supported offer in {group}.lzws")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        try:
            rows = list(csv.reader(stream, strict=True))
        except csv.Error as error:
            raise ValueError(f"{path}: {error}") from error
    if rows == [["dp"]]:
        return None
    if (len(rows) != 2 or rows[0] != ["dp"] or len(rows[1]) != 1
            or not re.fullmatch(r"[1-9][0-9]{0,4}", rows[1][0]) or int(rows[1][0]) > 65535):
        raise ValueError(f"{path}: expected a dp header and one price from 1 to 65535")
    return int(rows[1][0])


def set_price(code: bytes, group: str, price: int) -> bytes:
    """Verify the original calls and both 32-bit operands before replacing the low words."""
    offer = OFFERS[group]
    result = bytearray(code)

    def verify(pc, setup, target):
        expected = setup + struct.pack("<Bh", 0xE8, target - pc - 3)
        if code[pc - len(setup):pc + 3] != expected:
            raise ValueError(f"{group}: conflicting offer instructions at call {pc:#x}")

    for dialogue, compare, debit in offer.calls:
        # MOV AX, speaker / MOV BX, message / XOR CX, CX / MOV DX, 1
        verify(dialogue, struct.pack("<BHBH", 0xB8, offer.speaker, 0xBB, offer.message)
               + b"\x33\xc9\xba\x01\x00", 0x1AFD)
        for pc, sign, target in ((compare, 1, 0x1913), (debit, -1, 0x18CF)):
            old = sign * offer.original
            verify(pc, struct.pack("<BHBH", 0xB8, old & 0xFFFF, 0xBB, (old >> 16) & 0xFFFF), target)
            struct.pack_into("<H", result, pc - 5, (sign * price) & 0xFFFF)
    return bytes(result)


def set_quote(blocks: list[bytes], group: str, lang: str, price: int, limit: int) -> None:
    """Preserve the script's original digit width, spacing and surrounding dialogue."""
    offer = OFFERS[group]
    if offer.message >= len(blocks):
        raise ValueError(f"{group}: missing offer message {offer.message}")
    text = decode_block(lang, blocks[offer.message], limit)
    if group == "bar01" and lang == "k" and not text:
        return
    matches = list(re.finditer(r"(?<![\d+＋\-－−])(?<!\d[.,，． 　])([0-9０-９]+)[ 　]*(?:DP|ＤＰ)", text))
    if len(matches) != 1 or len(re.findall(r"DP|ＤＰ", text)) != 1:
        raise ValueError(f"{group} {lang}: expected one DP quote")
    wide = str.maketrans("0123456789", "０１２３４５６７８９")
    original = str(offer.original)
    if matches[0][1] not in (original, original.translate(wide)):
        raise ValueError(f"{group} {lang}: expected one original {offer.original} DP quote")
    match = matches[0]
    digits = str(price)
    if not match[1].isascii():
        digits = digits.translate(wide)
    changed = text[:match.start(1)] + digits + text[match.end(1):]
    block = encode_block(lang, changed, limit)
    if len(block.rstrip(b"\0")) > limit - 2:
        raise ValueError(f"{group} {lang}: leave space for confirmation after the terminator")
    blocks[offer.message] = block
