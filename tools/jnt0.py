"""Edit BYYP joint translations, rotation references and scale pairs."""

import csv
import hashlib
import struct
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from io import StringIO
from pathlib import Path
from typing import TextIO

import materials

HEADER = struct.Struct("<4sHHIII")
WORD = struct.Struct("<I")
DESCRIPTOR = struct.Struct("<II")
TABLE = "joint_translations.csv"
SCALE_TABLE = "joint_scales.csv"
ROTATION_TABLE = "joint_rotation_keys.csv"
TABLES = {"translation": TABLE, "scale": SCALE_TABLE, "rotation": ROTATION_TABLE}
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


def export_csv(data: bytes, kind: str = "translation") -> str:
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


def write_keys(
    output: bytearray,
    stream: TextIO,
    kind: str,
    items: dict[Curve, list[str]],
    digest: str,
) -> None:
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
    write_keys(output, stream, kind, tracks(data), hashlib.sha256(data).hexdigest())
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
        raise ValueError(f"no stored joint {kind}s in {root}")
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
                write_keys(output, stream, kind, items, digest)
        except (ValueError, csv.Error) as error:
            raise ValueError(f"{path}: {error}") from error
    return bytes(output)
