"""Edit vertex colors and texture coordinates in BYYP shape display lists."""

import csv
import struct
from collections.abc import Iterator
from io import StringIO
from pathlib import Path
from typing import TextIO

import teximage
from materials import fixed

SHAPE = struct.Struct("<HHIII")
WORD = struct.Struct("<I")
UV = struct.Struct("<hh")
COLOR = 0x20
TEXCOORD = 0x22
BEGIN = 0x40
END = 0x41
# Parameter words per opcode in the packed display lists found in BYYP.
WORDS = {
    0: 0,
    0x14: 1,
    0x1B: 3,
    COLOR: 1,
    0x21: 1,
    TEXCOORD: 1,
    0x23: 2,
    0x24: 1,
    0x25: 1,
    0x26: 1,
    0x27: 1,
    0x28: 1,
    BEGIN: 1,
    END: 0,
}
FLAGS = {0x21: 1, COLOR: 2, TEXCOORD: 4}
TABLES = {COLOR: "vertex_colors.csv", TEXCOORD: "texcoords.csv"}
KEYS = ["shape", "name", "offset", "source"]
FIELDS = {COLOR: KEYS + ["r", "g", "b"], TEXCOORD: KEYS + ["s", "t"]}


def commands(
    model: bytes, start: int, end: int, flags: int
) -> Iterator[tuple[int, int]]:
    """Yield opcodes and absolute parameter offsets within one shape."""
    pos = start
    active = False
    seen = 0
    while pos < end:
        group = model[pos : pos + 4]
        pos += 4
        for op in group:
            if op not in WORDS:
                raise ValueError(f"unsupported geometry opcode 0x{op:02X}")
            size = 4 * WORDS[op]
            if pos + size > end:
                raise ValueError("truncated geometry parameters")
            if op == BEGIN:
                if active or WORD.unpack_from(model, pos)[0] > 3:
                    raise ValueError("invalid primitive start")
                active = True
            elif op:
                if not active:
                    raise ValueError("geometry command outside primitive")
                if op == END:
                    active = False
            seen |= FLAGS.get(op, 0)
            yield op, pos
            pos += size
    if active:
        raise ValueError("unterminated primitive")
    if seen != flags & 7:
        raise ValueError("shape flags disagree with geometry commands")


def parameters(model: bytes) -> Iterator[tuple[int, int, str, int, int]]:
    """Yield editable commands with shape index, name, local and model offsets."""
    if len(model) < 26:
        raise ValueError("truncated model")
    total, script, materials, start, end = struct.unpack_from("<5I", model)
    if (
        total != len(model)
        or end != total
        or not 26 <= script <= materials <= start < end
        or (script | materials | start | end) % 4
    ):
        raise ValueError("invalid model section offsets")
    entries = teximage.dictionary(model, start, WORD.size)
    if not entries or len(entries) != model[0x19]:
        raise ValueError("invalid model shape count")
    header = start + struct.unpack_from("<H", model, start + 2)[0]
    pos = header + len(entries) * SHAPE.size
    if pos > end:
        raise ValueError("truncated shape headers")
    for index, (key, entry) in enumerate(entries.items()):
        name = key.decode("ascii")
        if not name.isprintable() or start + WORD.unpack(entry)[0] != header:
            raise ValueError(f"invalid shape name or offset at {index}")
        tag, length, flags, offset, size = SHAPE.unpack_from(model, header)
        if (
            tag
            or length != SHAPE.size
            or header + offset != pos
            or not size
            or size % 4
            or pos + size > end
        ):
            raise ValueError(f"invalid shape header at {index}")
        for op, at in commands(model, pos, pos + size, flags):
            if op in TABLES:
                yield op, index, name, at - pos, at
        header += SHAPE.size
        pos += size
    if pos != end:
        raise ValueError("trailing shape data")


def export_csv(model: bytes) -> dict[str, str]:
    streams = {}
    writers = {}
    for op, index, name, offset, at in parameters(model):
        if op not in streams:
            streams[op] = StringIO()
            writers[op] = csv.writer(streams[op], lineterminator="\n")
            writers[op].writerow(FIELDS[op])
        word = WORD.unpack_from(model, at)[0]
        if op == COLOR:
            values = [(word >> shift) & 31 for shift in (0, 5, 10)]
        else:
            # All signed 16-bit multiples of 1/16 are exact in binary floats.
            values = [f"{v / 16:.8g}" for v in UV.unpack_from(model, at)]
        writers[op].writerow([index, name, offset, f"{word:08X}", *values])
    return {TABLES[op]: stream.getvalue() for op, stream in streams.items()}


def export(root: Path) -> None:
    tables = {}
    for path in sorted(root.rglob("MDL0.bin")):
        try:
            for name, text in export_csv(path.read_bytes()).items():
                dest = path.with_name(name)
                if dest.exists():
                    raise ValueError(f"refusing to overwrite {dest}")
                tables[dest] = text
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no editable geometry in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def build(model: bytes, stream: TextIO, op: int) -> bytes:
    remaining = {
        (index, offset): (name, at)
        for code, index, name, offset, at in parameters(model)
        if code == op
    }
    if not remaining:
        raise ValueError(f"model has no commands for {TABLES[op]}")
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != FIELDS[op]:
        raise ValueError(f"expected CSV header {','.join(FIELDS[op])}")
    output = bytearray(model)
    for row in rows:
        try:
            if len(row) != len(FIELDS[op]):
                raise ValueError(f"expected {len(FIELDS[op])} columns")
            index, name, offset, source, *cells = row
            item = remaining.pop((int(index), int(offset)), None)
            if item is None:
                raise ValueError("unknown or duplicate geometry parameter")
            expected, at = item
            word = WORD.unpack_from(model, at)[0]
            if name != expected or source != f"{word:08X}":
                raise ValueError("stale shape name or source")
            if op == COLOR:
                r, g, b = map(int, cells)
                if not all(0 <= v <= 31 for v in (r, g, b)):
                    raise ValueError("color channels must be in 0..31")
                WORD.pack_into(output, at, (word & ~0x7FFF) | r | g << 5 | b << 10)
            else:
                UV.pack_into(output, at, *(fixed(v, 16, unit=16) for v in cells))
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing {len(remaining)} geometry parameters")
    return bytes(output)


def apply(model: bytes, folder: Path) -> bytes:
    for op, name in TABLES.items():
        path = folder / name
        if path.exists():
            try:
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    model = build(model, stream, op)
            except (ValueError, csv.Error) as error:
                raise ValueError(f"{path}: {error}") from error
    return model
