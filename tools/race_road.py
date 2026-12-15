#!/usr/bin/env python3
"""Export and rebuild the road tables in BYYP's RACE.pac."""

import argparse
import csv
import re
import struct
from pathlib import Path

import lz

ARCHIVE = "Data_arc_pac/RACE.pac"
MEMBER = re.compile(r"raceroaddatatbl[0-9]{2}_[0-9]{2}\.lzbin")
RECORD = struct.Struct("<18i")
VECTORS = ("axis0", "axis1", "axis2", "edge_a", "edge_b", "center")
HEADER = ["member", "index", *(f"{v}_{c}" for v in VECTORS for c in "xyz")]


def row_count(raw: bytes) -> int:
    count, remainder = divmod(len(raw), RECORD.size)
    if not count or remainder:
        raise ValueError("expected a nonempty sequence of 72-byte road records")
    return count


def read_member(path: Path) -> tuple[bytes, int]:
    if not MEMBER.fullmatch(path.name):
        raise ValueError(f"{path}: expected a road table name")
    data = path.read_bytes()
    raw = lz.decompress(data)
    row_count(raw)
    return raw, data[0]


def export(source: Path, output: Path) -> None:
    files = [(source, output)]
    if source.is_dir():
        files = [
            (path, output / (path.name + ".csv"))
            for path in sorted(source.iterdir())
            if path.is_file() and MEMBER.fullmatch(path.name)
        ]
    if not files:
        raise ValueError(f"{source}: no road tables")
    for _, dest in files:
        if dest.exists():
            raise ValueError(f"{dest}: refusing to overwrite an existing file")
    for path, dest in files:
        raw, _ = read_member(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(HEADER)
            for i, record in enumerate(RECORD.iter_unpack(raw)):
                writer.writerow((path.name, i, *record))


def encode(path: Path, member: str, count: int) -> bytes:
    data = bytearray()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != HEADER:
            raise ValueError(f"{path}: unexpected road CSV header")
        for i, row in enumerate(reader):
            where = f"{path}:{reader.line_num}"
            if i >= count:
                raise ValueError(f"{where}: expected only {count} records")
            if len(row) != len(HEADER):
                raise ValueError(f"{where}: expected {len(HEADER)} columns")
            if row[:2] != [member, str(i)]:
                raise ValueError(f"{where}: expected {member} record {i}")
            values = []
            for field, text in zip(HEADER[2:], row[2:]):
                if (
                    not re.fullmatch(r"-?[0-9]{1,10}", text)
                    or not -(1 << 31) <= int(text) < 1 << 31
                ):
                    raise ValueError(
                        f"{where}: {field} must be a signed 32-bit integer"
                    )
                values.append(int(text))
            data.extend(RECORD.pack(*values))
    if len(data) != count * RECORD.size:
        raise ValueError(
            f"{path}: expected {count} records, got {len(data) // RECORD.size}"
        )
    return bytes(data)


def rebuild(template: Path, source: Path, output: Path) -> None:
    if output.exists() and (output.samefile(template) or output.samefile(source)):
        raise ValueError("choose a separate output file")
    original, mode = read_member(template)
    raw = encode(source, template.name, row_count(original))
    packed = lz.compress(raw, mode)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(packed)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export one road or a RACE directory")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="rebuild one compressed road table")
    build.add_argument("template", type=Path)
    build.add_argument("csv", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "export":
            export(args.source, args.output)
        else:
            rebuild(args.template, args.csv, args.output)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
