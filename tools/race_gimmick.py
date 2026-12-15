#!/usr/bin/env python3
"""Edit RACE gimmick positions. Use export RACE_DIR JSON_DIR or build MEMBER JSON OUTPUT."""

import argparse
import json
import re
import struct
from pathlib import Path

import lz

ARCHIVE = "Data_arc_pac/RACE.pac"
MEMBER = re.compile(r"racegimmickdata[0-6]\.lzbin")
SLOTS = 19
HEADER = struct.Struct("<19I")
COUNT = struct.Struct("<I")
POINT = struct.Struct("<3i")


def check_count(slot, count):
    # The two random selections copy candidates to 240-byte stack arrays.
    minimum = 2 if slot == 12 else 1
    if count < minimum or (slot in (12, 13) and count > 20):
        raise ValueError(f"invalid count {count} in slot {slot}")


def decode(raw: bytes) -> dict:
    """Read densely packed blocks in slot order and reject unaccounted bytes."""
    cursor = HEADER.size
    if len(raw) < cursor:
        raise ValueError("truncated gimmick header")

    def count():
        nonlocal cursor
        if cursor + COUNT.size > len(raw):
            raise ValueError("truncated count")
        value = COUNT.unpack_from(raw, cursor)[0]
        cursor += COUNT.size
        return value

    def points(size):
        nonlocal cursor
        end = cursor + size * POINT.size
        if end > len(raw):
            raise ValueError("truncated point list")
        values = [list(p) for p in POINT.iter_unpack(raw[cursor:end])]
        cursor = end
        return values

    slots = {}
    for slot, offset in enumerate(HEADER.unpack_from(raw)):
        if not offset:
            continue
        if offset != cursor:
            raise ValueError(f"slot {slot}: expected offset {cursor}, got {offset}")
        size = count()
        check_count(slot, size)
        if slot == 0:
            groups = []
            for _ in range(size):
                length = count()
                if not 2 <= length <= 12:
                    raise ValueError("slot 0 groups need 2 to 12 points")
                groups.append(points(length))
            slots["0"] = groups
        else:
            slots[str(slot)] = points(size)
    if cursor != len(raw):
        raise ValueError("trailing gimmick data")
    return slots


def encode(slots: dict) -> bytes:
    if not isinstance(slots, dict) or slots.keys() - {str(i) for i in range(SLOTS)}:
        raise ValueError("slots must be an object with keys 0 through 18")
    offsets = [0] * SLOTS
    data = bytearray(HEADER.size)
    for slot in range(SLOTS):
        if str(slot) not in slots:
            continue
        items = slots[str(slot)]
        if not isinstance(items, list) or not items:
            raise ValueError(f"slot {slot}: expected a nonempty array")
        check_count(slot, len(items))
        offsets[slot] = len(data)
        data.extend(COUNT.pack(len(items)))
        groups = items if slot == 0 else [items]
        for group in groups:
            if slot == 0:
                if not isinstance(group, list) or not 2 <= len(group) <= 12:
                    raise ValueError("slot 0 groups need 2 to 12 points")
                data.extend(COUNT.pack(len(group)))
            for point in group:
                if (
                    not isinstance(point, list)
                    or len(point) != 3
                    or any(
                        type(v) is not int or not -(1 << 31) <= v < 1 << 31
                        for v in point
                    )
                ):
                    raise ValueError(
                        f"slot {slot}: expected three signed 32-bit integers"
                    )
                data.extend(POINT.pack(*point))
    HEADER.pack_into(data, 0, *offsets)
    return bytes(data)


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def read_member(path):
    if not MEMBER.fullmatch(path.name):
        raise ValueError(f"{path}: expected a gimmick member")
    blob = path.read_bytes()
    return decode(lz.decompress(blob)), blob[0]


def export(source: Path, output: Path) -> None:
    files = [(source, output)]
    if source.is_dir():
        files = [
            (path, output / (path.name + ".json"))
            for path in sorted(source.iterdir())
            if path.is_file() and MEMBER.fullmatch(path.name)
        ]
    if not files:
        raise ValueError(f"{source}: no gimmick members")
    for _, dest in files:
        if dest.exists():
            raise ValueError(f"{dest}: refusing to overwrite an existing file")
    for path, dest in files:
        slots, _ = read_member(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump({"member": path.name, "slots": slots}, stream, indent=2)
            stream.write("\n")


def rebuild(template: Path, source: Path, output: Path) -> None:
    if output.exists() and (output.samefile(template) or output.samefile(source)):
        raise ValueError("choose a separate output file")
    _, mode = read_member(template)
    doc = json.loads(source.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if (
        not isinstance(doc, dict)
        or doc.keys() != {"member", "slots"}
        or doc["member"] != template.name
    ):
        raise ValueError(f"{source}: expected member {template.name} and slots")
    packed = lz.compress(encode(doc["slots"]), mode)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(packed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export one member or a RACE directory")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="rebuild one compressed gimmick table")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "export":
            export(args.source, args.output)
        else:
            rebuild(args.template, args.source, args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
