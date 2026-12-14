#!/usr/bin/env python3
"""Export and rebuild BYYP card names, descriptions and their shared index.

    python tools/card_text.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/text
    python tools/card_text.py build s card_text_s.jsonl card_intid.bin build/text

The export command accepts --language for a single suffix. See docs/formats/cards.md.
"""

import argparse
import json
import struct
import sys
from collections.abc import Iterable
from pathlib import Path

from card_prop import cids_by_index

LANGUAGES = tuple("jegfiskr")
INDEX = struct.Struct("<II")
ALIGNMENT = 4
NAME_BUFFER = 0x50
TEXT_BUFFER = 0x800
FIELDS = {"internal_id", "cid", "name", "description"}

# CP1252 punctuation and ligatures found in Western tables. Leave other
# nonprinting bytes as reversible JSON escapes, including 8F, 90 and 9D.
WESTERN = {b: bytes([b]).decode("cp1252") for b in (0x84, 0x8C, 0x92, 0x93, 0x95, 0x9C)}
REVERSE_WESTERN = {ord(ch): b for b, ch in WESTERN.items()}
JSON_ESCAPES = {b: f"\\u{b:04x}" for b in range(0x7F, 0xA0)}
CODECS = {"j": "cp932", "r": "cp932", "k": "cp949"}


def filenames(language: str) -> tuple[str, str, str]:
    return (
        f"card_indx_{language}.bin",
        f"card_name_{language}.bin",
        f"card_desc_{language}.bin",
    )


def decode_text(raw: bytes, language: str) -> str:
    if language in CODECS:
        return raw.decode(CODECS[language])
    return raw.decode("latin-1").translate(WESTERN)


def encode_text(text: str, language: str, limit: int) -> bytes:
    if not isinstance(text, str) or "\0" in text:
        raise ValueError("expected text without embedded NULs")
    if language in CODECS:
        raw = text.encode(CODECS[language])
    else:
        raw = text.translate(REVERSE_WESTERN).encode("latin-1")
    if decode_text(raw, language) != text:
        raise ValueError("text does not round-trip in the selected encoding")
    # Even an aligned string needs a terminator before the next record.
    size = len(raw) + ALIGNMENT - len(raw) % ALIGNMENT
    if size > limit:
        raise ValueError(f"{size} padded bytes exceed the {limit}-byte read buffer")
    return raw.ljust(size, b"\0")


def read_string(blob: bytes, start: int, end: int, language: str, limit: int) -> str:
    if not 0 <= start < end <= len(blob) or end % ALIGNMENT:
        raise ValueError(f"invalid text range {start}..{end}")
    chunk = blob[start:end]
    text = decode_text(chunk.rstrip(b"\0"), language)
    if encode_text(text, language, limit) != chunk:
        raise ValueError(f"invalid termination, padding or encoding at offset {start}")
    return text


def export_lines(
    language: str, cids: list[int], index: bytes, names: bytes, descs: bytes
) -> list[str]:
    if len(index) != (len(cids) + 1) * INDEX.size:
        raise ValueError("wrong number of text offsets")
    offsets = list(INDEX.iter_unpack(index))
    if (
        offsets[:2] != [(4, 4), (8, 8)]
        or names[:8] != bytes(8)
        or descs[:8] != bytes(8)
    ):
        raise ValueError("expected a zero prefix and empty record 0")
    if offsets[-1] != (len(names), len(descs)):
        raise ValueError("final offsets do not match the two text file lengths")
    name_limit = TEXT_BUFFER if language == "r" else NAME_BUFFER
    lines = []
    for i in range(1, len(cids)):
        start, end = offsets[i], offsets[i + 1]
        try:
            row = {
                "internal_id": i,
                "cid": f"0x{cids[i]:04X}",
                "name": read_string(names, start[0], end[0], language, name_limit),
                "description": read_string(
                    descs, start[1], end[1], language, TEXT_BUFFER
                ),
            }
        except ValueError as error:
            raise ValueError(f"{language}, ID {i}: {error}") from error
        lines.append(json.dumps(row, ensure_ascii=False).translate(JSON_ESCAPES))
    return lines


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("duplicate JSON field")
    return row


def build_files(
    language: str, cids: list[int], lines: Iterable[str]
) -> tuple[bytes, bytes, bytes]:
    records = {}
    name_limit = TEXT_BUFFER if language == "r" else NAME_BUFFER
    for line_number, line in enumerate(lines, 1):
        field = "record"
        try:
            row = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(row, dict) or row.keys() != FIELDS:
                raise ValueError("expected internal_id, cid, name and description")
            i = row["internal_id"]
            if type(i) is not int or not 1 <= i < len(cids) or i in records:
                raise ValueError(f"invalid or duplicate internal ID {i!r}")
            if row["cid"] != f"0x{cids[i]:04X}":
                raise ValueError(f"CID does not match internal ID {i}")
            field = "name"
            name = encode_text(row[field], language, name_limit)
            field = "description"
            records[i] = name, encode_text(row[field], language, TEXT_BUFFER)
        except ValueError as error:
            raise ValueError(
                f"{language}, line {line_number}, {field}: {error}"
            ) from error
    if len(records) != len(cids) - 1:
        raise ValueError(f"expected {len(cids) - 1} cards, found {len(records)}")

    # Record 0 follows a four-byte zero prefix. The final pair bounds the last card.
    index = bytearray(INDEX.pack(4, 4))
    names = bytearray(8)
    descs = bytearray(8)
    for i in range(1, len(cids)):
        index.extend(INDEX.pack(len(names), len(descs)))
        name, desc = records[i]
        names.extend(name)
        descs.extend(desc)
    index.extend(INDEX.pack(len(names), len(descs)))
    return bytes(index), bytes(names), bytes(descs)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser(
        "export", help="create one UTF-8 JSON Lines file per language"
    )
    export.add_argument("bin2", type=Path)
    export.add_argument("directory", type=Path)
    export.add_argument("--language", choices=LANGUAGES)
    build = commands.add_parser("build", help="generate one set of three binary files")
    build.add_argument("language", choices=LANGUAGES)
    build.add_argument("source", type=Path)
    build.add_argument("ids", type=Path)
    build.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        cids = cids_by_index((args.bin2 / "card_intid.bin").read_bytes())
        outputs = {
            lang: args.directory / f"card_text_{lang}.jsonl"
            for lang in args.language or LANGUAGES
        }
        for path in outputs.values():
            if path.exists():
                raise ValueError(f"refusing to overwrite {path}")
        # Validate every requested table before creating any editable files.
        texts = {}
        for lang in outputs:
            blobs = [(args.bin2 / name).read_bytes() for name in filenames(lang)]
            lines = export_lines(lang, cids, *blobs)
            texts[lang] = "\n".join(lines) + "\n"
        args.directory.mkdir(parents=True, exist_ok=True)
        for lang, path in outputs.items():
            with path.open("x", encoding="utf-8", newline="\n") as out:
                out.write(texts[lang])
    else:
        cids = cids_by_index(args.ids.read_bytes())
        with args.source.open(encoding="utf-8-sig") as stream:
            blobs = build_files(args.language, cids, stream)
        paths = [args.directory / name for name in filenames(args.language)]
        for path in paths:
            if path.exists() and (
                path.samefile(args.source) or path.samefile(args.ids)
            ):
                raise ValueError(f"output would overwrite an input: {path}")
        args.directory.mkdir(parents=True, exist_ok=True)
        for path, data in zip(paths, blobs):
            path.write_bytes(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"card_text: {error}")
