"""Edit BYYP joint translations, rotation keys and matrices, and scale pairs."""

import csv
import hashlib
import struct
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from io import StringIO
from pathlib import Path
from typing import TextIO

import materials
import nodes

HEADER = struct.Struct("<4sHHIII")
WORD = struct.Struct("<I")
DESCRIPTOR = struct.Struct("<II")
TABLE = "joint_translations.csv"
SCALE_TABLE = "joint_scales.csv"
ROTATION_TABLE = "joint_rotation_keys.csv"
MATRIX_TABLE = "joint_rotation_matrices.csv"
MATRIX_FIELDS = ["bank", "index", "source_sha256", "layout", *nodes.MATRIX]
TABLES = {
    "translation": TABLE,
    "scale": SCALE_TABLE,
    "rotation": ROTATION_TABLE,
    "matrix": MATRIX_TABLE,
}
KEY = ["targets", "frame", "bits", "source_sha256"]
FIELDS = {
    "translation": [*KEY, "value"],
    "scale": [*KEY, "scale", "inverse"],
    "rotation": [*KEY, "bank", "index"],
}
BANKS = ("matrix", "pivot")


@dataclass(frozen=True)
class Curve:
    kind: str
    start: int
    width: int
    step: int
    frames: int

    @property
    def count(self) -> int:
        if not self.step:
            return 1
        intervals, tail = divmod(self.frames - 1, self.step)
        return intervals + 1 + tail

    @property
    def stride(self) -> int:
        return self.width * (2 if self.kind == "scale" else 1)

    def positions(self) -> Iterator[tuple[str, int]]:
        if not self.step:
            yield "constant", self.start
            return
        intervals = (self.frames - 1) // self.step
        for slot in range(self.count):
            frame = min(slot, intervals) * self.step + max(0, slot - intervals)
            yield str(frame), self.start + slot * self.stride


def curve(data: bytes, kind: str, pos: int, frames: int) -> Curve:
    mode, start = DESCRIPTOR.unpack_from(data, pos)
    step = 1 << (mode >> 30)
    limit = frames if step == 1 else (frames - 1) // step * step
    if step > 4 or (mode & 0x1FFFFFFF) != limit << 16:
        raise ValueError(f"invalid JNT0 {kind} sample step or limit")
    width = 2 if mode & 0x20000000 else 4
    if kind == "rotation":
        if width != 4:
            raise ValueError("invalid JNT0 rotation descriptor")
        width = 2
    return Curve(kind, start, width, step, frames)


def check_padding(data: bytes, end: int, aligned: int) -> None:
    if aligned != (end + 3) & ~3 or aligned > len(data) or any(data[end:aligned]):
        raise ValueError("invalid JNT0 range or padding")


def rotation_counts(data: bytes, items: dict[Curve, list[str]]) -> tuple[int, int]:
    """Derive capacities from offsets even if an edit leaves entries unused."""
    pivot, matrix = DESCRIPTOR.unpack_from(data, 12)
    end = min((item.start for item in items if item.step), default=len(data))
    return (end - matrix) // 10, (matrix - pivot) // 6


def tracks(data: bytes) -> dict[Curve, list[str]]:
    """Validate all track ranges so edits cannot cross into another channel."""
    if len(data) < HEADER.size:
        raise ValueError("truncated JNT0 header")
    tag, frames, nodes, flags, pivot, matrix = HEADER.unpack_from(data)
    if tag != b"J\0AC" or not frames or not 1 <= nodes <= 255 or flags not in (0, 1, 3):
        raise ValueError("invalid JNT0 signature, counts or flags")
    table_end = HEADER.size + nodes * 2
    if not table_end <= pivot <= matrix <= len(data):
        raise ValueError("invalid JNT0 table offsets")
    offsets = struct.unpack_from(f"<{nodes}H", data, HEADER.size) + (pivot,)
    check_padding(data, table_end, offsets[0])
    result = {}
    arrays = {}
    for node in range(nodes):
        pos, end = offsets[node : node + 2]
        if pos % 4 or pos + 4 > end or end > pivot:
            raise ValueError(f"invalid JNT0 track range for node {node}")
        bits = WORD.unpack_from(data, pos)[0]
        # BYYP never requests a fallback to the model's translation,
        # rotation or scale (bits 2, 7 and 10).
        if bits >> 24 != node or bits & 0xFFC000 or bits & 0x484:
            raise ValueError(f"invalid JNT0 node index or flags for node {node}")
        pos += 4
        if bits & 1:
            if pos != end:
                raise ValueError("invalid JNT0 identity track")
            continue
        for kind, omit, first_bit, axes in (
            ("translation", 2, 8, "xyz"),
            ("rotation", 0x40, 0x100, "r"),
            ("scale", 0x200, 0x800, "xyz"),
        ):
            if bits & omit:
                continue
            for index, axis in enumerate(axes):
                constant = bits & (first_bit << index)
                size = 4 if constant and kind != "scale" else 8
                if pos + size > end:
                    raise ValueError(f"truncated JNT0 {kind} at node {node}")
                if constant:
                    item = Curve(kind, pos, 4, 0, frames)
                else:
                    item = curve(data, kind, pos, frames)
                    if arrays.setdefault(item.start, item) != item:
                        raise ValueError("incompatible shared JNT0 samples")
                result.setdefault(item, []).append(f"{node}.{axis}")
                pos += size
        if pos != end:
            raise ValueError(f"unexpected JNT0 track size for node {node}")

    # Rotation indices address two tables before the sample arrays. Both
    # table boundaries matter even when editing other channels.
    pos = min(arrays, default=len(data))
    if pos < matrix or pos % 4:
        raise ValueError("invalid JNT0 sample offset")
    counts = rotation_counts(data, result)
    check_padding(data, pivot + counts[1] * 6, matrix)
    check_padding(data, matrix + counts[0] * 10, pos)
    for offset in range(pivot, pivot + counts[1] * 6, 6):
        flags = struct.unpack_from("<H", data, offset)[0]
        if flags > 0x7F or (flags & 15) > 8:
            raise ValueError("invalid JNT0 pivot flags")
    for start, item in sorted(arrays.items()):
        if start != pos:
            check_padding(data, pos, start)
        pos = start + item.count * item.stride
        if start % item.width or pos > len(data):
            raise ValueError("invalid JNT0 sample alignment or size")
    check_padding(data, pos, len(data))
    for item in result:
        if item.kind != "rotation":
            continue
        for offset in range(
            item.start, item.start + item.count * item.stride, item.stride
        ):
            ref = int.from_bytes(data[offset : offset + item.width], "little")
            if ref > 0xFFFF or (ref & 0x7FFF) >= counts[ref >> 15]:
                raise ValueError("JNT0 rotation index out of range")
    return result


def translations(data: bytes) -> dict[Curve, list[str]]:
    return {c: names for c, names in tracks(data).items() if c.kind == "translation"}


def rotation_slots(
    data: bytes, items: dict[Curve, list[str]]
) -> Iterator[tuple[str, int, int]]:
    pivot, matrix = DESCRIPTOR.unpack_from(data, 12)
    matrices, pivots = rotation_counts(data, items)
    for index in range(matrices):
        yield "matrix", index, matrix + 10 * index
    for index in range(pivots):
        yield "pivot", index, pivot + 6 * index


def decode_rotation(data: bytes, bank: str, pos: int) -> tuple[str, tuple[int, ...]]:
    """Match the nine or six components written by the ARM9 reader at 0x0204CC2C."""
    if bank == "pivot":
        flags, a, b = struct.unpack_from("<Hhh", data, pos)
        pivot = nodes.MATRIX[flags & 15]
        copy_b = "-B" if flags & 0x20 else "B"
        copy_a = "-A" if flags & 0x40 else "A"
        return f"{pivot}/{copy_b}/{copy_a}", nodes.expand_rotation(flags << 4, a, b)

    words = struct.unpack_from("<5h", data, pos)
    # The low bit of word 4 is the sign of the sixth component. Words
    # 0 through 3 contribute the remaining twelve bits, high group first.
    last = -(words[4] & 1)
    for word in words[:4]:
        last = (last << 3) | (word & 7)
    return "rows", (*(word >> 3 for word in words), last)


@lru_cache(maxsize=16384)
def component(text: str, bits: int) -> int:
    # Hundreds of thousands of records reuse the same fixed-point decimals.
    return materials.fixed(text, bits)


def encode_rotation(
    output: bytearray, bank: str, pos: int, layout: str, cells: list[str]
) -> None:
    if bank == "matrix":
        if layout != "rows" or any(cells[6:]):
            raise ValueError("matrix requires rows layout and an empty third row")
        *values, last = (component(cell, 13) for cell in cells[:6])
        # Preserve bits 1 and 2 of the last word, ignored by the decoder.
        low = [(last >> shift) & 7 for shift in (9, 6, 3, 0)]
        low.append((output[pos + 8] & 6) | ((last >> 12) & 1))
        words = [(value << 3) | bits for value, bits in zip(values, low, strict=True)]
        struct.pack_into("<5h", output, pos, *words)
        return

    parts = layout.split("/")
    if (
        len(parts) != 3
        or parts[0] not in nodes.MATRIX
        or parts[1] not in ("B", "-B")
        or parts[2] not in ("A", "-A")
    ):
        raise ValueError("expected pivot layout such as m00/-B/A")
    pivot = nodes.MATRIX.index(parts[0])
    flags = (
        pivot | (0x20 if parts[1] == "-B" else 0) | (0x40 if parts[2] == "-A" else 0)
    )
    values = tuple(component(cell, 32) for cell in cells)
    if values[pivot] < 0:
        flags |= 0x10
    i, j, _, _ = nodes.pivot_slots(flags << 4)
    a, b = (component(cells[k], 16) for k in (i, j))
    if values != nodes.expand_rotation(flags << 4, a, b):
        raise ValueError(f"matrix does not fit pivot layout {layout}")
    struct.pack_into("<Hhh", output, pos, flags, a, b)


def export_matrices(data: bytes, items: dict[Curve, list[str]]) -> str:
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    digest = hashlib.sha256(data).hexdigest()
    for bank, index, pos in rotation_slots(data, items):
        if not out.tell():
            writer.writerow(MATRIX_FIELDS)
        layout, values = decode_rotation(data, bank, pos)
        cells = [format(Decimal(v) / materials.UNIT, "f") for v in values]
        writer.writerow(
            [bank, index, digest, layout, *cells, *([""] * (9 - len(cells)))]
        )
    return out.getvalue()


def write_matrices(
    output: bytearray, stream: TextIO, items: dict[Curve, list[str]], digest: str
) -> None:
    remaining = {
        (bank, str(index)): pos for bank, index, pos in rotation_slots(output, items)
    }
    if not remaining:
        raise ValueError("no stored JNT0 rotations")
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != MATRIX_FIELDS:
        raise ValueError("invalid joint matrix CSV header")
    for row in rows:
        try:
            if len(row) != len(MATRIX_FIELDS):
                raise ValueError(f"expected {len(MATRIX_FIELDS)} columns")
            bank, index, source, layout, *cells = row
            if source != digest:
                raise ValueError("stale JNT0 source")
            pos = remaining.pop((bank, index), None)
            if pos is None:
                raise ValueError(f"unknown or duplicate rotation {bank}/{index}")
            encode_rotation(output, bank, pos, layout, cells)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing rotation {'/'.join(next(iter(remaining)))}")


def export_csv(data: bytes, kind: str = "translation") -> str:
    if kind == "matrix":
        return export_matrices(data, tracks(data))
    fields = FIELDS[kind]
    items = {c: names for c, names in tracks(data).items() if c.kind == kind}
    if not items:
        return ""
    digest = hashlib.sha256(data).hexdigest()
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(fields)
    for item, names in items.items():
        targets = "|".join(names)
        for frame, pos in item.positions():
            key = [targets, frame, item.width * 8, digest]
            if kind == "rotation":
                ref = struct.unpack_from("<H", data, pos)[0]
                writer.writerow([*key, BANKS[ref >> 15], ref & 0x7FFF])
                continue
            values = []
            for offset in range(pos, pos + item.stride, item.width):
                raw = int.from_bytes(
                    data[offset : offset + item.width], "little", signed=True
                )
                values.append(format(Decimal(raw) / materials.UNIT, "f"))
            writer.writerow([*key, *values])
    return out.getvalue()


def write_table(
    output: bytearray,
    stream: TextIO,
    kind: str,
    items: dict[Curve, list[str]],
    digest: str,
) -> None:
    if kind == "matrix":
        write_matrices(output, stream, items, digest)
        return
    fields = FIELDS[kind]
    remaining = {
        ("|".join(names), frame): (item.width, pos)
        for item, names in items.items()
        if item.kind == kind
        for frame, pos in item.positions()
    }
    if not remaining:
        raise ValueError(f"no stored JNT0 {kind}s")
    if kind == "rotation":
        counts = rotation_counts(output, items)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != fields:
        raise ValueError(f"invalid joint {kind} CSV header")
    for row in rows:
        try:
            if len(row) != len(fields):
                raise ValueError(f"expected {len(fields)} columns")
            targets, frame, bits, source, *values = row
            if source != digest:
                raise ValueError("stale JNT0 source")
            key = remaining.pop((targets, frame), None)
            if key is None:
                raise ValueError(f"unknown or duplicate {kind} {targets}/{frame}")
            width, pos = key
            if bits != str(width * 8):
                raise ValueError(f"changed joint {kind} width")
            if kind == "rotation":
                name, index = values
                if name not in BANKS:
                    raise ValueError("expected matrix or pivot rotation bank")
                bank = BANKS.index(name)
                if not index.isascii() or not index.isdecimal() or len(index) > 5:
                    raise ValueError("expected unsigned decimal rotation index")
                if int(index) >= min(counts[bank], 0x8000):
                    raise ValueError(f"{name} rotation index out of range")
                ref = (bank << 15) | int(index)
                output[pos : pos + width] = ref.to_bytes(width, "little")
                continue
            for value in values:
                raw = materials.fixed(value, width * 8)
                output[pos : pos + width] = raw.to_bytes(width, "little", signed=True)
                pos += width
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing joint {kind} {'/'.join(next(iter(remaining)))}")


def build(data: bytes, stream: TextIO, kind: str = "translation") -> bytes:
    output = bytearray(data)
    write_table(output, stream, kind, tracks(data), hashlib.sha256(data).hexdigest())
    return bytes(output)


def export(root: Path, kind: str = "translation") -> None:
    tables = {}
    for path in sorted(root.rglob("JNT0.bin")):
        dest = path.with_name(TABLES[kind])
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            text = export_csv(path.read_bytes(), kind)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if text:
            tables[dest] = text
    if not tables:
        label = "matrices" if kind == "matrix" else f"{kind}s"
        raise ValueError(f"no stored joint {label} in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply_tables(data: bytes, tables: dict[str, Path]) -> bytes:
    """Validate all tables against the same source before returning any edits."""
    digest = hashlib.sha256(data).hexdigest()
    items = tracks(data)
    output = bytearray(data)
    for kind, path in tables.items():
        try:
            with path.open(encoding="utf-8-sig", newline="") as stream:
                write_table(output, stream, kind, items, digest)
        except (ValueError, csv.Error) as error:
            raise ValueError(f"{path}: {error}") from error
    return bytes(output)
