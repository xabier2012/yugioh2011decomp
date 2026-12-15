#!/usr/bin/env python3
"""Edit BYYP NMCR sprite groups and NMAR animations as CSV.

    python tools/multicell.py export extract/eur_pac/Data_arc_pac extract/eur_pac/multicells
    python tools/multicell.py export source.lznmcr source.lznmcr.csv
    python tools/multicell.py build source.lznmar source.lznmar.csv build/edited.lznmar

Keep the same-name NANR beside an NMCR and the NMCR beside an NMAR.
See docs/formats/multicell.md.
"""

import argparse
import csv
import struct
import sys
from io import StringIO
from pathlib import Path
from typing import TextIO

import nanr
from lz import compress, decompress

HEADER = struct.Struct("<4sHHIHH")
BLOCK = struct.Struct("<4sI")
BANK = struct.Struct("<HHIIII")
GROUP = struct.Struct("<HHI")
NODE = struct.Struct("<HhhH")
START = HEADER.size + BLOCK.size
COLUMNS = ["group", "node", "slot", "sequence", "x", "y"]
COMPANIONS = {".lznmcr": ".lznanr", ".lznmar": ".lznmcr"}


def layout(
    data: bytes, sequences: int | None = None
) -> tuple[int, dict[tuple[int, int], int]]:
    if len(data) < START + BANK.size:
        raise ValueError("truncated NMCR header")
    magic, bom, version, size, start, blocks = HEADER.unpack_from(data)
    if (magic, bom, version) != (b"RCMN", 0xFEFF, 0x100):
        raise ValueError("unsupported NMCR header")
    if size != len(data) or start != HEADER.size or blocks != 1:
        raise ValueError("invalid NMCR size or block layout")
    tag, length = BLOCK.unpack_from(data, start)
    if tag != b"KBCM" or start + length != size:
        raise ValueError("invalid KBCM block")
    count, pad, table, nodes, reserved, extra = BANK.unpack_from(data, START)
    if (
        not count
        or pad != 0xBEEF
        or table != BANK.size
        or reserved
        or extra
        or nodes != table + count * GROUP.size
        or START + nodes > size
    ):
        raise ValueError("invalid KBCM tables")
    offsets = {}
    pos = START + nodes
    for group in range(count):
        amount, slots, offset = GROUP.unpack_from(
            data, START + table + group * GROUP.size
        )
        if (
            slots > amount
            or START + nodes + offset != pos
            or pos + amount * NODE.size > size
        ):
            raise ValueError(f"invalid node range in group {group}")
        used = {}
        for node in range(amount):
            sequence, _, _, flags = NODE.unpack_from(data, pos)
            slot = flags >> 8
            if sequences is not None and sequence >= sequences:
                raise ValueError(f"node {group}/{node} references a missing sequence")
            if slot >= slots or flags & 255 not in (1, 0x21):
                raise ValueError(f"invalid slot or flags for node {group}/{node}")
            if used.setdefault(slot, sequence) != sequence:
                raise ValueError(f"conflicting sequences in group {group}, slot {slot}")
            offsets[group, node] = pos
            pos += NODE.size
        if len(used) != slots:
            raise ValueError(f"unused slot in group {group}")
    if pos != size:
        raise ValueError("trailing bytes in KBCM")
    return count, offsets


def export_nodes(data: bytes, sequences: int) -> str:
    _, offsets = layout(data, sequences)
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for (group, node), pos in offsets.items():
        sequence, x, y, flags = NODE.unpack_from(data, pos)
        writer.writerow([group, node, flags >> 8, sequence, x, y])
    return out.getvalue()


def build_nodes(template: bytes, stream: TextIO, sequences: int) -> bytes:
    _, pending = layout(template)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    output = bytearray(template)
    for row in rows:
        try:
            group, node, slot, sequence, x, y = map(int, row)
            pos = pending.pop((group, node), None)
            if pos is None:
                raise ValueError("unknown or duplicate node")
            flags = NODE.unpack_from(template, pos)[3]
            if slot != flags >> 8:
                raise ValueError("slot must match the template")
            if not 0 <= sequence < sequences:
                raise ValueError("missing sequence")
            if not (-32768 <= x <= 32767 and -32768 <= y <= 32767):
                raise ValueError("coordinates outside signed 16-bit range")
            NODE.pack_into(output, pos, sequence, x, y, flags)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if pending:
        raise ValueError(f"missing {len(pending)} nodes")
    # Check shared animation slots only after applying all rows.
    result = bytes(output)
    layout(result, sequences)
    return result


def sequence_count(data: bytes) -> int:
    sequences, _ = nanr.parse(data, None)
    return len(sequences)


def companion(path: Path) -> bytes:
    if path.suffix not in COMPANIONS:
        raise ValueError(f"expected .lznmcr or .lznmar: {path}")
    return path.with_suffix(COMPANIONS[path.suffix]).read_bytes()


def rebuild(template: bytes, source: Path, related: bytes) -> bytes:
    try:
        data = decompress(template)
        other = decompress(related)
        with source.open(encoding="utf-8-sig", newline="") as stream:
            if data.startswith(b"RCMN"):
                raw = build_nodes(data, stream, sequence_count(other))
            else:
                count, _ = layout(other)
                raw = nanr.build_frames(data, stream, count, nanr.NMAR)
        return compress(raw, template[0])
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{source}: {error}") from error


def export(source: Path, output: Path) -> None:
    tree = source.is_dir()
    tables = {}
    for path in source.rglob("*.lznm[ac]r") if tree else [source]:
        if tree and not path.is_file():
            continue
        dest = (
            output / path.relative_to(source).with_suffix(path.suffix + ".csv")
            if tree
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            data = decompress(path.read_bytes())
            other = decompress(companion(path))
            if path.suffix == ".lznmcr":
                tables[dest] = export_nodes(data, sequence_count(other))
            else:
                count, _ = layout(other)
                tables[dest] = nanr.export_csv(data, count, nanr.NMAR)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no NMCR or NMAR files in {source}")
    for dest, text in tables.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export one file or a directory tree")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="recompress an edited NMCR or NMAR")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        data = rebuild(
            args.template.read_bytes(), args.source, companion(args.template)
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"multicell: {error}")
