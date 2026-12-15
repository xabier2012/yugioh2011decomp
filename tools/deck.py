#!/usr/bin/env python3
"""Edit the BYYP decks as UTF-8 JSON Lines.

    python tools/deck.py export deck.pac card_intid.bin decks.jsonl
    python tools/deck.py build deck.pac card_intid.bin decks.jsonl build/deck.pac

The template supplies archive order and the opaque header of each .ydc.
See docs/formats/cards.md for the layout read by Deck_Load.
"""

import argparse
import json
import struct
import sys
from collections.abc import Iterable
from pathlib import Path

from card_prop import cids_by_index
from pac import pack_pac, parse_pac

HEADER_SIZE = 8
# File order differs from the order of the arrays in include/deck.h.
CAPACITIES = {"main": 60, "extra": 15, "side": 15}
WORD = struct.Struct("<H")


def decode(name: str, data: bytes, cids: set[str]) -> dict:
    row = {"name": name}
    pos = HEADER_SIZE
    for field, capacity in CAPACITIES.items():
        if pos + WORD.size > len(data):
            raise ValueError(f"{name}: truncated {field} count")
        count = WORD.unpack_from(data, pos)[0]
        pos += WORD.size
        end = pos + count * WORD.size
        if count > capacity or end > len(data):
            raise ValueError(f"{name}: invalid {field} count {count}")
        cards = [f"0x{cid:04X}" for (cid,) in WORD.iter_unpack(data[pos:end])]
        for cid in cards:
            if cid not in cids:
                raise ValueError(f"{name}: unknown {field} CID {cid}")
        row[field] = cards
        pos = end
    if pos != len(data):
        raise ValueError(f"{name}: unexpected trailing bytes")
    return row


def read_decks(template: bytes, cids: set[str]) -> tuple[dict[str, bytes], list[dict]]:
    headers = {}
    rows = []
    for name, data in parse_pac(template):
        if not name.endswith(".ydc") or name in headers:
            raise ValueError(f"unexpected or duplicate deck name: {name}")
        rows.append(decode(name, data, cids))
        headers[name] = data[:HEADER_SIZE]
    return headers, rows


def build_archive(
    headers: dict[str, bytes], cids: set[str], lines: Iterable[str]
) -> bytes:
    decks = {}
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
            if not isinstance(row, dict) or row.keys() != {"name", *CAPACITIES}:
                raise ValueError("expected name, main, extra and side")
            name = row["name"]
            if not isinstance(name, str) or name not in headers or name in decks:
                raise ValueError(f"unknown or duplicate deck: {name!r}")
            data = bytearray(headers[name])
            for field, capacity in CAPACITIES.items():
                cards = row[field]
                if not isinstance(cards, list) or len(cards) > capacity:
                    raise ValueError(
                        f"{name}: expected at most {capacity} cards in {field}"
                    )
                data.extend(WORD.pack(len(cards)))
                for cid in cards:
                    if not isinstance(cid, str) or cid not in cids:
                        raise ValueError(f"{name}: unknown {field} CID {cid!r}")
                    data.extend(WORD.pack(int(cid, 16)))
            decks[name] = bytes(data)
        except ValueError as error:
            raise ValueError(f"line {number}: {error}") from error
    for name in headers:
        if name not in decks:
            raise ValueError(f"missing deck: {name}")
    return pack_pac([(name, decks[name]) for name in headers])


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("export", "build"):
        sub = commands.add_parser(command)
        sub.add_argument("template", type=Path)
        sub.add_argument("ids", type=Path)
        sub.add_argument("jsonl", type=Path)
        if command == "build":
            sub.add_argument("output", type=Path)
    args = parser.parse_args()
    cids = {f"0x{cid:04X}" for cid in cids_by_index(args.ids.read_bytes())[1:]}
    headers, rows = read_decks(args.template.read_bytes(), cids)
    if args.command == "export":
        args.jsonl.parent.mkdir(parents=True, exist_ok=True)
        with args.jsonl.open("x", encoding="utf-8", newline="\n") as out:
            for row in rows:
                out.write(json.dumps(row) + "\n")
    else:
        with args.jsonl.open(encoding="utf-8-sig") as stream:
            archive = build_archive(headers, cids, stream)
        if args.output.exists() and any(
            args.output.samefile(path) for path in (args.template, args.ids, args.jsonl)
        ):
            raise ValueError("output would overwrite an input")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(archive)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"deck: {error}")
