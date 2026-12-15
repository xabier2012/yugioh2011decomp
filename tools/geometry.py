"""Edit positions, normals, colors and texture coordinates in BYYP display lists."""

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
NORMAL = 0x21
TEXCOORD = 0x22
BEGIN = 0x40
END = 0x41
# Parameter words per opcode in the packed display lists found in BYYP.
WORDS = {
    0: 0,
    0x14: 1,
    0x1B: 3,
    COLOR: 1,
    NORMAL: 1,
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
FLAGS = {NORMAL: 1, COLOR: 2, TEXCOORD: 4}
VERTICES = "vertices"
VERTEX_OPS = {
    0x23: "XYZ16",
    0x24: "XYZ10",
    0x25: "XY",
    0x26: "XZ",
    0x27: "YZ",
    0x28: "DELTA",
}
EXPORTS = {
    "geometry": (COLOR, TEXCOORD),
    "normals": (NORMAL,),
    VERTICES: tuple(VERTEX_OPS),
}
TABLES = {
    COLOR: "vertex_colors.csv",
    NORMAL: "normals.csv",
    TEXCOORD: "texcoords.csv",
    VERTICES: "vertices.csv",
}
KEYS = ["shape", "name", "offset", "source"]
FIELDS = {
    COLOR: KEYS + ["r", "g", "b"],
    NORMAL: KEYS + ["x", "y", "z"],
    TEXCOORD: KEYS + ["s", "t"],
    VERTICES: KEYS + ["command", "x", "y", "z"],
}


def source_word(model: bytes, at: int, code: int) -> str:
    source = f"{WORD.unpack_from(model, at)[0]:08X}"
    if code == 0x23:
        source += f"-{WORD.unpack_from(model, at + 4)[0]:08X}"
    return source


def packed_components(model: bytes, at: int) -> list[int]:
    """Unpack three signed 10-bit components in X, Y, Z order."""
    word = WORD.unpack_from(model, at)[0]
    return [(((word >> shift) & 1023) ^ 512) - 512 for shift in (0, 10, 20)]


def write_packed(output: bytearray, at: int, values: list[str], unit: int) -> None:
    word = WORD.unpack_from(output, at)[0] & 0xC0000000
    for i, value in enumerate(values):
        word |= (fixed(value, 10, unit=unit) & 1023) << (10 * i)
    WORD.pack_into(output, at, word)


def vertex_components(model: bytes, at: int, code: int) -> list[int | None]:
    """Return components in units of 1/4096, leaving inherited axes unset."""
    if code in (0x24, 0x28):
        scale = 64 if code == 0x24 else 1
        return [v * scale for v in packed_components(model, at)]
    axes = VERTEX_OPS[code][:3]
    values = iter(struct.unpack_from("<hhh" if code == 0x23 else "<hh", model, at))
    return [next(values) if axis in axes else None for axis in "XYZ"]


def write_vertex(output: bytearray, at: int, code: int, cells: list[str]) -> None:
    command, *values = cells
    if command != VERTEX_OPS[code]:
        raise ValueError("stale vertex command")
    if code in (0x24, 0x28):
        unit = 64 if code == 0x24 else 4096
        write_packed(output, at, values, unit)
    else:
        for axis, value in zip("XYZ", values):
            if axis in command:
                struct.pack_into("<h", output, at, fixed(value, 16))
                at += 2
            elif value:
                raise ValueError("inherited vertex coordinates must stay empty")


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


def parameters(
    model: bytes, codes: tuple[int, ...]
) -> Iterator[tuple[int, int, str, int, int]]:
    """Yield editable commands with shape index, name, local and model offsets."""
    vertices = all(code in codes for code in VERTEX_OPS)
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
    count = 0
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
        first = True
        for op, at in commands(model, pos, pos + size, flags):
            if op not in codes:
                continue
            if vertices and op in VERTEX_OPS:
                if first and op not in (0x23, 0x24):
                    raise ValueError(f"missing initial vertex at shape {index}")
                first = False
                count += 1
            yield op, index, name, at - pos, at
        if vertices and first:
            raise ValueError(f"no vertices at shape {index}")
        header += SHAPE.size
        pos += size
    if pos != end:
        raise ValueError("trailing shape data")
    if vertices and (
        script < 0x26 or struct.unpack_from("<H", model, 0x24)[0] != count
    ):
        raise ValueError("invalid model vertex count")


def export_csv(model: bytes, *, kind: str = "geometry") -> dict[str, str]:
    streams = {}
    writers = {}
    for code, index, name, offset, at in parameters(model, EXPORTS[kind]):
        op = VERTICES if kind == VERTICES else code
        if op not in streams:
            streams[op] = StringIO()
            writers[op] = csv.writer(streams[op], lineterminator="\n")
            writers[op].writerow(FIELDS[op])
        if op == VERTICES:
            components = vertex_components(model, at, code)
            values = [
                VERTEX_OPS[code],
                *("" if v is None else f"{v / 4096:.13g}" for v in components),
            ]
        elif op == NORMAL:
            values = [f"{v / 512:.13g}" for v in packed_components(model, at)]
        elif op == COLOR:
            word = WORD.unpack_from(model, at)[0]
            values = [(word >> shift) & 31 for shift in (0, 5, 10)]
        else:
            # All signed 16-bit multiples of 1/16 are exact in binary floats.
            values = [f"{v / 16:.8g}" for v in UV.unpack_from(model, at)]
        writers[op].writerow(
            [index, name, offset, source_word(model, at, code), *values]
        )
    return {TABLES[op]: stream.getvalue() for op, stream in streams.items()}


def export(root: Path, *, kind: str = "geometry") -> None:
    tables = {}
    for path in sorted(root.rglob("MDL0.bin")):
        try:
            for name, text in export_csv(path.read_bytes(), kind=kind).items():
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


def build(model: bytes, stream: TextIO, op: int | str) -> bytes:
    codes = EXPORTS[VERTICES] if op == VERTICES else (op,)
    remaining = {
        (index, offset): (name, at, code)
        for code, index, name, offset, at in parameters(model, codes)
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
            expected, at, code = item
            if name != expected or source != source_word(model, at, code):
                raise ValueError("stale shape name or source")
            if op == VERTICES:
                write_vertex(output, at, code, cells)
            elif op == NORMAL:
                write_packed(output, at, cells, 512)
            elif op == COLOR:
                word = WORD.unpack_from(model, at)[0]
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
