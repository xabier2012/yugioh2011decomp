#!/usr/bin/env python3
"""Edit sprite animation frames in BYYP NANR banks.

    python tools/nanr.py export extract/eur_pac/Data_arc_pac extract/eur_pac/animations
    python tools/nanr.py export source.lznanr source.lznanr.csv
    python tools/nanr.py build source.lznanr source.lznanr.csv build/edited.lznanr

Keep the matching NCER beside the template. See docs/formats/nanr.md.
"""

import argparse
import csv
import struct
import sys
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import TextIO

import ncer
from lz import compress, decompress

HEADER = struct.Struct("<4sHHIHH")
BLOCK = struct.Struct("<4sI")
BANK = struct.Struct("<HHIIIII")
SEQUENCE = struct.Struct("<HHHHII")
FRAME = struct.Struct("<IHH")
CELL = 0
TRANSFORM = 1
TRANSLATE = 2
VALUES = {
    CELL: struct.Struct("<H"),
    TRANSFORM: struct.Struct("<HHiihh"),
    TRANSLATE: struct.Struct("<HHhh"),
}
MARKER = 0xBEEF
START = HEADER.size + BLOCK.size
COLUMNS = [
    "sequence",
    "frame",
    "duration",
    "cell",
    "rotation",
    "scale_x",
    "scale_y",
    "x",
    "y",
]


@dataclass(frozen=True)
class AnimationFormat:
    magic: bytes
    category: int
    trailing: tuple[bytes, ...]
    target: str

    @property
    def columns(self) -> list[str]:
        return [*COLUMNS[:3], self.target, *COLUMNS[4:]]


NANR = AnimationFormat(b"RNAN", 1, (b"LBAL", b"TXEU"), "cell")
NMAR = AnimationFormat(b"RAMN", 2, (b"LBAL",), "group")


@dataclass
class Sequence:
    mode: int
    playback: int
    frames: list[tuple[int, bytes]]


def pack(sequences: list[Sequence], tail: bytes, fmt: AnimationFormat = NANR) -> bytes:
    """Share equal values across sequences, aligning the pool after each sequence."""
    table = bytearray()
    frames = bytearray()
    pool = bytearray()
    offsets = {}
    for seq in sequences:
        table.extend(
            SEQUENCE.pack(
                len(seq.frames), 0, seq.mode, fmt.category, seq.playback, len(frames)
            )
        )
        for duration, value in seq.frames:
            if value not in offsets:
                offsets[value] = len(pool)
                pool.extend(value)
            frames.extend(FRAME.pack(offsets[value], duration, MARKER))
        pool.extend(b"\xcc" * (-len(pool) % 4))
    frame_start = BANK.size + len(table)
    bank = BANK.pack(
        len(sequences),
        len(frames) // FRAME.size,
        BANK.size,
        frame_start,
        frame_start + len(frames),
        0,
        0,
    )
    payload = bank + table + frames + pool
    size = START + len(payload) + len(tail)
    return (
        HEADER.pack(fmt.magic, 0xFEFF, 0x100, size, HEADER.size, 1 + len(fmt.trailing))
        + BLOCK.pack(b"KNBA", BLOCK.size + len(payload))
        + payload
        + tail
    )


def parse(
    data: bytes, cells: int | None, fmt: AnimationFormat = NANR
) -> tuple[list[Sequence], bytes]:
    if len(data) < START + BANK.size:
        raise ValueError("truncated animation header")
    magic, bom, version, size, start, blocks = HEADER.unpack_from(data)
    if (magic, bom, version) != (fmt.magic, 0xFEFF, 0x100):
        raise ValueError("unsupported animation header")
    if size != len(data) or start != HEADER.size or blocks != 1 + len(fmt.trailing):
        raise ValueError("invalid animation size or block layout")
    tag, length = BLOCK.unpack_from(data, start)
    end = start + length
    if tag != b"KNBA" or end > size or length % 4:
        raise ValueError("invalid KNBA block")
    pos = end
    for expected in fmt.trailing:
        if pos + BLOCK.size > size:
            raise ValueError("truncated animation block")
        tag, length = BLOCK.unpack_from(data, pos)
        if tag != expected or length < BLOCK.size or pos + length > size:
            raise ValueError(f"invalid {expected!r} block")
        pos += length
    if pos != size:
        raise ValueError("trailing bytes in animation bank")
    count, total, table, frames, pool, reserved, extra = BANK.unpack_from(data, START)
    if (
        not count
        or reserved
        or extra
        or table != BANK.size
        or frames != table + count * SEQUENCE.size
        or pool != frames + total * FRAME.size
        or START + pool > end
    ):
        raise ValueError("invalid KNBA tables")
    sequences = []
    pos = START + frames
    for n in range(count):
        amount, first, mode, category, playback, offset = SEQUENCE.unpack_from(
            data, START + table + n * SEQUENCE.size
        )
        if (
            first
            or category != fmt.category
            or mode not in VALUES
            or playback not in (1, 2)
        ):
            raise ValueError(f"unsupported sequence {n}")
        if (
            not amount
            or START + frames + offset != pos
            or pos + amount * FRAME.size > START + pool
        ):
            raise ValueError(f"invalid frame range in sequence {n}")
        entries = []
        for i in range(amount):
            relative, duration, pad = FRAME.unpack_from(data, pos)
            pos += FRAME.size
            value_start = START + pool + relative
            value_end = value_start + VALUES[mode].size
            if value_end > end or pad != MARKER:
                raise ValueError(f"invalid frame {n}/{i}")
            value = data[value_start:value_end]
            fields = VALUES[mode].unpack(value)
            if cells is not None and fields[0] >= cells:
                raise ValueError(f"frame {n}/{i} references a missing {fmt.target}")
            if mode == TRANSLATE and fields[1] != MARKER:
                raise ValueError(f"invalid translation marker in frame {n}/{i}")
            entries.append((duration, value))
        if not any(duration for duration, _ in entries):
            raise ValueError(f"zero total duration in sequence {n}")
        sequences.append(Sequence(mode, playback, entries))
    tail = data[end:]
    # Reject unexpected aliases, gaps and padding before regenerating offsets.
    if pos != START + pool or pack(sequences, tail, fmt) != data:
        raise ValueError("unexpected KNBA frame count or value pool layout")
    return sequences, tail


def export_csv(data: bytes, cells: int, fmt: AnimationFormat = NANR) -> str:
    sequences, _ = parse(data, cells, fmt)
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(fmt.columns)
    for n, seq in enumerate(sequences):
        for i, (duration, value) in enumerate(seq.frames):
            fields = VALUES[seq.mode].unpack(value)
            if seq.mode == CELL:
                fields = (*fields, "", "", "", "", "")
            elif seq.mode == TRANSLATE:
                fields = (fields[0], "", "", "", *fields[2:])
            writer.writerow([n, i, duration, *fields])
    return out.getvalue()


def encode(mode: int, cells: int, columns: list[str], fmt: AnimationFormat) -> bytes:
    cell, rotation, scale_x, scale_y, x, y = columns
    index = int(cell)
    if not 0 <= index < cells:
        raise ValueError(f"missing {fmt.target}")
    if mode != TRANSFORM and (rotation or scale_x or scale_y):
        raise ValueError("rotation and scale must be blank in this sequence")
    if mode == CELL:
        if x or y:
            raise ValueError("translation must be blank in this sequence")
        return VALUES[mode].pack(index)
    if mode == TRANSLATE:
        return VALUES[mode].pack(index, MARKER, int(x), int(y))
    return VALUES[mode].pack(
        index, int(rotation), int(scale_x), int(scale_y), int(x), int(y)
    )


def build_frames(
    template: bytes, stream: TextIO, cells: int, fmt: AnimationFormat = NANR
) -> bytes:
    sequences, tail = parse(template, cells, fmt)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != fmt.columns:
        raise ValueError(f"expected CSV header {','.join(fmt.columns)}")
    pending = {
        (n, i) for n, seq in enumerate(sequences) for i in range(len(seq.frames))
    }
    for row in rows:
        try:
            if len(row) != len(COLUMNS):
                raise ValueError("wrong number of columns")
            n, i, duration = map(int, row[:3])
            if (n, i) not in pending:
                raise ValueError("unknown or duplicate frame")
            pending.remove((n, i))
            if not 0 <= duration <= 65535:
                raise ValueError("duration outside 0..65535")
            seq = sequences[n]
            seq.frames[i] = duration, encode(seq.mode, cells, row[3:], fmt)
        except (ValueError, struct.error) as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if pending:
        raise ValueError(f"missing {len(pending)} frames")
    for n, seq in enumerate(sequences):
        if not any(duration for duration, _ in seq.frames):
            raise ValueError(f"zero total duration in sequence {n}")
    return pack(sequences, tail, fmt)


def rebuild(template: bytes, source: Path, companion: bytes) -> bytes:
    try:
        cells = ncer.cell_count(decompress(companion))
        with source.open(encoding="utf-8-sig", newline="") as stream:
            raw = build_frames(decompress(template), stream, cells)
        return compress(raw, template[0])
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{source}: {error}") from error


def export(source: Path, output: Path) -> None:
    tree = source.is_dir()
    tables = {}
    for path in source.rglob("*.lznanr") if tree else [source]:
        if tree and not path.is_file():
            continue
        dest = (
            output / path.relative_to(source).with_suffix(".lznanr.csv")
            if tree
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            cells = ncer.cell_count(
                decompress(path.with_suffix(".lzncer").read_bytes())
            )
            tables[dest] = export_csv(decompress(path.read_bytes()), cells)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no NANR animations in {source}")
    for dest, text in tables.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser(
        "export", help="export one animation bank or a directory tree"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser(
        "build", help="recompress an edited NANR animation bank"
    )
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        data = rebuild(
            args.template.read_bytes(),
            args.source,
            args.template.with_suffix(".lzncer").read_bytes(),
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"nanr: {error}")
