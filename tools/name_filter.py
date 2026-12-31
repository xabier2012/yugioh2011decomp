#!/usr/bin/env python3
"""Edit both BYYP name filter tables in a single UTF-8 JSON file.

    python tools/name_filter.py export bin name_filter.json
    python tools/name_filter.py add-prefix name_filter.json edited.json AAA
    python tools/name_filter.py build edited.json output
"""

import argparse
import itertools
import json
import struct
import sys
from pathlib import Path

# The binary searches in overlay 1 use fixed upper bounds.
COUNTS = {"e": 1446, "j": 555}
ENCODINGS = {"e": "latin-1", "j": "shift_jis"}
TERMINATORS = {"e": b"\0", "j": b"\0\0"}
ESCAPES = {value: f"\\u{value:04x}" for value in range(0x7F, 0xA0)}


def filenames(table: str) -> tuple[str, str]:
    return f"bw_indx_{table}.bin", f"bw_text_{table}.bin"


MEMBERS = tuple(name for table in COUNTS for name in filenames(table))


def pack(table: str, entries: list[str]) -> tuple[bytes, bytes]:
    if not isinstance(entries, list) or len(entries) != COUNTS[table]:
        raise ValueError(f"{table}: expected an array of {COUNTS[table]} strings")
    encoding = ENCODINGS[table]
    text = bytearray()
    offsets = []
    previous = b""
    for i, value in enumerate(entries):
        if not isinstance(value, str) or not value or "\0" in value:
            raise ValueError(f"{table}[{i}]: expected nonempty text without NULs")
        try:
            raw = value.encode(encoding)
        except UnicodeEncodeError as error:
            raise ValueError(f"{table}[{i}]: cannot encode as {encoding}") from error
        if table == "j" and len(raw) != 2 * len(value):
            raise ValueError(f"j[{i}]: expected double-byte Shift JIS characters")
        if raw < previous:
            raise ValueError(f"{table}[{i}]: out of order by encoded bytes")
        offsets.append(len(text))
        text.extend(raw)
        text.extend(TERMINATORS[table])
        if len(text) > 0xFFFF:
            raise ValueError(f"{table}[{i}]: text exceeds 16-bit range")
        previous = raw
    if table == "e":
        offsets.append(len(text))
    return struct.pack(f"<{len(offsets)}H", *offsets), bytes(text)


def unpack(table: str, index: bytes, text: bytes) -> list[str]:
    count = COUNTS[table] + (table == "e")
    if len(index) != 2 * count:
        raise ValueError(f"{table}: expected {count} offsets")
    offsets = list(struct.unpack(f"<{count}H", index))
    if table == "j":
        offsets.append(len(text))
    if offsets[0] != 0 or offsets[-1] != len(text):
        raise ValueError(f"{table}: invalid first or final offset")
    end = TERMINATORS[table]
    entries = []
    for i, (start, stop) in enumerate(itertools.pairwise(offsets)):
        record = text[start:stop]
        if stop > len(text) or not record.endswith(end):
            raise ValueError(f"{table}[{i}]: invalid offsets or terminator")
        entries.append(record[:-len(end)].decode(ENCODINGS[table]))
    if pack(table, entries) != (index, text):
        raise ValueError(f"{table}: encoded bytes do not round-trip")
    return entries


def export(source: Path, output: Path) -> None:
    tables = {}
    for table in COUNTS:
        index, text = filenames(table)
        tables[table] = unpack(table, (source / index).read_bytes(), (source / text).read_bytes())
    write_tables(output, tables)


def write_tables(output: Path, tables: dict[str, list[str]]) -> None:
    # Preserve the nonprinting Western byte 0x83 without guessing a glyph.
    content = json.dumps(tables, ensure_ascii=False, indent=2).translate(ESCAPES)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content + "\n")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def read_tables(source: Path) -> dict[str, list[str]]:
    tables = json.loads(source.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    if not isinstance(tables, dict) or tables.keys() != COUNTS.keys():
        raise ValueError("expected exactly the e and j arrays")
    return tables


# The Western branch at 0x02149580 adds 0x20 only for these bytes.
UPPER = (
    *range(0x41, 0x5B), 0x8C, *range(0xC0, 0xC3), 0xC4, *range(0xC7, 0xD0),
    *range(0xD1, 0xD5), 0xD6, *range(0xD9, 0xDD),
)
FOLD = bytes.maketrans(bytes(UPPER), bytes(value + 0x20 for value in UPPER))


def add_prefix(source: Path, output: Path, prefix: str) -> None:
    """Use one duplicate Western row without dropping a distinct record."""
    tables = read_tables(source)
    for table, rows in tables.items():
        pack(table, rows)
    try:
        raw = prefix.encode(ENCODINGS["e"])
    except UnicodeEncodeError as error:
        raise ValueError("expected a Western prefix encodable as Latin-1") from error
    if not 1 <= len(raw) <= 20 or b"\0" in raw or b" " in raw:
        raise ValueError("expected a single prefix of 1 to 20 bytes without spaces or NULs")
    folded = raw.translate(FOLD).decode(ENCODINGS["e"])
    rows = tables["e"]
    if folded in rows:
        raise ValueError("prefix already present in the Western table")
    spare = next((i for i in range(1, len(rows)) if rows[i] == rows[i - 1]), None)
    if spare is None:
        raise ValueError("no duplicate Western row available")
    rows[spare] = folded
    rows.sort(key=lambda value: value.encode(ENCODINGS["e"]))
    pack("e", rows)
    write_tables(output, tables)


def build(source: Path, output: Path) -> None:
    tables = read_tables(source)
    files = {}
    for table in COUNTS:
        index, text = filenames(table)
        files[output / index], files[output / text] = pack(table, tables[table])
    seen = [source]
    for path in files:
        if path.exists():
            if not path.is_file() or any(path.samefile(other) for other in seen):
                raise ValueError(f"invalid or overlapping output: {path}")
            seen.append(path)
    output.mkdir(parents=True, exist_ok=True)
    for path, content in files.items():
        path.write_bytes(content)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("export", "build", "add-prefix"):
        sub = commands.add_parser(command)
        sub.add_argument("source", type=Path)
        sub.add_argument("output", type=Path)
        if command == "add-prefix":
            sub.add_argument("prefix", help="Western word prefix to insert using one duplicate row")
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    elif args.command == "add-prefix":
        add_prefix(args.source, args.output, args.prefix)
    else:
        build(args.source, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"name filter: {error}")
