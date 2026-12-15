"""Shared UTF-8 JSON Lines and padded string codec for BYYP dialogue."""

import json
import struct
from collections.abc import Iterable, Sequence
from itertools import pairwise

from card_text import unique_fields

LANGUAGES = tuple("jegfisk")
CODECS = {lang: "cp1252" for lang in "egfis"} | {
    "j": "cp932",
    "r": "cp932",
    "k": "cp949",
}
WORD = struct.Struct("<I")


def encode_block(
    language: str, text: str, limit: int | None = None, *, alignment: int = 4
) -> bytes:
    if not isinstance(text, str) or "\0" in text:
        raise ValueError("expected text without embedded NULs")
    codec = CODECS[language]
    raw = text.encode(codec)
    if raw.decode(codec) != text:
        raise ValueError(f"text does not round-trip in {codec}")
    block = raw + bytes(alignment - len(raw) % alignment)
    if limit is not None and len(block) > limit:
        raise ValueError(f"padded text exceeds {limit} bytes")
    return block


def decode_block(language: str, block: bytes, limit: int | None = None) -> str:
    text = block.rstrip(b"\0").decode(CODECS[language])
    if encode_block(language, text, limit) != block:
        raise ValueError("invalid termination, padding or encoding")
    return text


def export_line(language: str, i: int, block: bytes, limit: int) -> str:
    try:
        text = decode_block(language, block, limit)
    except ValueError as error:
        raise ValueError(f"{language}, ID {i}: {error}") from error
    return json.dumps({"id": i, "text": text}, ensure_ascii=False)


def read_blocks(
    language: str,
    lines: Iterable[str],
    limits: Sequence[int],
    kind: str,
    *,
    alignment: int = 4,
) -> list[bytes]:
    records = {}
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(row, dict) or row.keys() != {"id", "text"}:
                raise ValueError("expected id and text")
            i = row["id"]
            if type(i) is not int or not 0 <= i < len(limits) or i in records:
                raise ValueError(f"invalid or duplicate {kind} text ID {i!r}")
            records[i] = encode_block(
                language, row["text"], limits[i], alignment=alignment
            )
        except ValueError as error:
            raise ValueError(f"{language}, line {number}: {error}") from error
    if len(records) != len(limits):
        raise ValueError(f"expected {len(limits)} texts, found {len(records)}")
    return [records[i] for i in range(len(limits))]


def offsets(index: bytes) -> list[int]:
    if len(index) < 8 or len(index) % WORD.size:
        raise ValueError("invalid message index size")
    values = [value for (value,) in WORD.iter_unpack(index)]
    if values[0] or any(a >= b or b % 4 for a, b in pairwise(values)):
        raise ValueError("expected increasing word-aligned offsets starting at zero")
    return values


def export_lines(language: str, index: bytes, data: bytes) -> list[str]:
    starts = offsets(index)
    if starts[-1] != len(data):
        raise ValueError("final offset does not match the text file size")
    return [
        export_line(language, i, data[a:b], b - a)
        for i, (a, b) in enumerate(pairwise(starts))
    ]


def pack_blocks(blocks: Iterable[bytes]) -> tuple[bytes, bytes]:
    data = bytearray()
    index = bytearray(WORD.size)
    for block in blocks:
        data.extend(block)
        index.extend(WORD.pack(len(data)))
    return bytes(index), bytes(data)
