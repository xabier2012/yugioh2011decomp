"""Shared UTF-8 JSON Lines and padded string codec for BYYP dialogue."""

import json
from collections.abc import Iterable, Sequence

from card_text import unique_fields

LANGUAGES = tuple("jegfisk")
CODECS = {lang: "cp1252" for lang in "egfis"} | {"j": "cp932", "k": "cp949"}


def encode_block(language: str, text: str, limit: int) -> bytes:
    if not isinstance(text, str) or "\0" in text:
        raise ValueError("expected text without embedded NULs")
    codec = CODECS[language]
    raw = text.encode(codec)
    if raw.decode(codec) != text:
        raise ValueError(f"text does not round-trip in {codec}")
    block = raw + bytes(4 - len(raw) % 4)
    if len(block) > limit:
        raise ValueError(f"padded text exceeds {limit} bytes")
    return block


def export_line(language: str, i: int, block: bytes, limit: int) -> str:
    try:
        text = block.rstrip(b"\0").decode(CODECS[language])
        if encode_block(language, text, limit) != block:
            raise ValueError("invalid termination, padding or encoding")
    except ValueError as error:
        raise ValueError(f"{language}, ID {i}: {error}") from error
    return json.dumps({"id": i, "text": text}, ensure_ascii=False)


def read_blocks(
    language: str, lines: Iterable[str], limits: Sequence[int], kind: str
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
            records[i] = encode_block(language, row["text"], limits[i])
        except ValueError as error:
            raise ValueError(f"{language}, line {number}: {error}") from error
    if len(records) != len(limits):
        raise ValueError(f"expected {len(limits)} texts, found {len(records)}")
    return [records[i] for i in range(len(limits))]
