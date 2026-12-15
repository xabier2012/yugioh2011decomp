#!/usr/bin/env python3
"""Convert the six BYYP Forbidden and Limited Lists to JSON and back.

    python tools/card_limit.py export extract/eur_pac/Data_arc_pac extract/eur_pac/limits
    python tools/card_limit.py build limit201009.json card_intid.bin build/limit201009.bin

See docs/formats/cards.md and CardLimitList in include/card.h.
"""

import argparse
import json
import struct
import sys
from pathlib import Path

from card_prop import CID_MASK, cids_by_index

LISTS = (
    "limit200609",
    "limit200703",
    "limit200709",
    "limit200809",
    "limit200909",
    "limit201009",
)
HEADER = struct.Struct("<4H")
ENTRY = struct.Struct("<H")
MAX_ENTRIES = 248
LIMIT_SHIFT = 14
HEADER_FIELDS = ("textIndex", "code", "flags")


def decode(data: bytes) -> dict:
    if len(data) < HEADER.size:
        raise ValueError("truncated limit list header")
    count, text_index, code, flags = HEADER.unpack_from(data)
    if count > MAX_ENTRIES or len(data) != HEADER.size + count * ENTRY.size:
        raise ValueError(f"invalid limit list size for {count} entries")
    entries = [
        {"cid": f"0x{value & CID_MASK:04X}", "limit": value >> LIMIT_SHIFT}
        for (value,) in ENTRY.iter_unpack(data[HEADER.size :])
    ]
    return {"textIndex": text_index, "code": code, "flags": flags, "entries": entries}


def encode(record: dict, cids: set[str]) -> bytes:
    if not isinstance(record, dict) or record.keys() != {*HEADER_FIELDS, "entries"}:
        raise ValueError("expected textIndex, code, flags and entries")
    for field in HEADER_FIELDS:
        if type(record[field]) is not int or not 0 <= record[field] <= 0xFFFF:
            raise ValueError(f"{field} must be an unsigned 16-bit integer")
    entries = record["entries"]
    if not isinstance(entries, list) or len(entries) > MAX_ENTRIES:
        raise ValueError(f"expected a list of at most {MAX_ENTRIES} entries")
    data = bytearray(HEADER.pack(len(entries), *(record[k] for k in HEADER_FIELDS)))
    seen = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or entry.keys() != {"cid", "limit"}:
            raise ValueError(f"entry {index}: expected cid and limit")
        cid = entry["cid"]
        if not isinstance(cid, str) or cid not in cids or cid in seen:
            raise ValueError(f"entry {index}: unknown or duplicate CID {cid!r}")
        seen.add(cid)
        value = int(cid, 16)
        # Card_GetBaseCid maps sArtworks and two older variants before lookup.
        if 0x0ED8 <= value <= 0x0F13 or value in (0x1303, 0x142D):
            raise ValueError(
                f"entry {index}: use the base CID instead of artwork {cid}"
            )
        limit = entry["limit"]
        if type(limit) is not int or not 0 <= limit <= 3:
            raise ValueError(f"entry {index}: limit must be an integer from 0 to 3")
        data.extend(ENTRY.pack(value | (limit << LIMIT_SHIFT)))
    return bytes(data)


def export_lists(source: Path, directory: Path) -> None:
    ids = (source / "bin2" / "card_intid.bin").read_bytes()
    cids = {f"0x{cid:04X}" for cid in cids_by_index(ids)[1:]}
    outputs = {}
    for name in LISTS:
        path = directory / f"{name}.json"
        if path.exists():
            raise ValueError(f"refusing to overwrite {path}")
        data = (source / "bin" / f"{name}.bin").read_bytes()
        try:
            record = decode(data)
            if encode(record, cids) != data:
                raise ValueError("round trip changed the list")
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
        outputs[path] = json.dumps(record, indent=2) + "\n"
    directory.mkdir(parents=True, exist_ok=True)
    for path, text in outputs.items():
        with path.open("x", encoding="utf-8", newline="\n") as out:
            out.write(text)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="create one JSON file per list")
    export.add_argument("source", type=Path, help="extracted Data_arc_pac directory")
    export.add_argument("directory", type=Path)
    build = commands.add_parser("build", help="generate one binary list")
    build.add_argument("source", type=Path)
    build.add_argument("ids", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export_lists(args.source, args.directory)
    else:
        cids = {f"0x{cid:04X}" for cid in cids_by_index(args.ids.read_bytes())[1:]}
        record = json.loads(args.source.read_text(encoding="utf-8-sig"))
        data = encode(record, cids)
        if args.output.exists() and (
            args.output.samefile(args.source) or args.output.samefile(args.ids)
        ):
            raise ValueError("output would overwrite an input")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"card_limit: {error}")
