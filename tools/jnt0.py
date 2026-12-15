"""Read BYYP joint animation tracks and edit their stored translation keys."""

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
FIELDS = ["targets", "frame", "bits", "source_sha256", "value"]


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
    # table boundaries matter even when editing only translation channels.
    counts = [0, 0]
    pos = min(arrays, default=len(data))
    if pos < matrix or pos % 4:
        raise ValueError("invalid JNT0 sample offset")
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
            if ref > 0xFFFF:
                raise ValueError("invalid JNT0 rotation index")
            bank = ref >> 15
            counts[bank] = max(counts[bank], (ref & 0x7FFF) + 1)
    check_padding(data, pivot + counts[1] * 6, matrix)
    check_padding(data, matrix + counts[0] * 10, min(arrays, default=len(data)))
    return result


def translations(data: bytes) -> dict[Curve, list[str]]:
    return {c: names for c, names in tracks(data).items() if c.kind == "translation"}


def export_csv(data: bytes) -> str:
    items = translations(data)
    if not items:
        return ""
    digest = hashlib.sha256(data).hexdigest()
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for item, names in items.items():
        targets = "|".join(names)
        for frame, pos in item.positions():
            raw = int.from_bytes(data[pos : pos + item.width], "little", signed=True)
            value = format(Decimal(raw) / materials.UNIT, "f")
            writer.writerow([targets, frame, item.width * 8, digest, value])
    return out.getvalue()


def build(data: bytes, stream: TextIO) -> bytes:
    remaining = {
        ("|".join(names), frame): (item.width, pos)
        for item, names in translations(data).items()
        for frame, pos in item.positions()
    }
    if not remaining:
        raise ValueError("no stored JNT0 translations")
    digest = hashlib.sha256(data).hexdigest()
    output = bytearray(data)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != FIELDS:
        raise ValueError("invalid joint translation CSV header")
    for row in rows:
        try:
            if len(row) != len(FIELDS):
                raise ValueError(f"expected {len(FIELDS)} columns")
            targets, frame, bits, source, value = row
            if source != digest:
                raise ValueError("stale JNT0 source")
            key = remaining.pop((targets, frame), None)
            if key is None:
                raise ValueError(f"unknown or duplicate translation {targets}/{frame}")
            width, pos = key
            if bits != str(width * 8):
                raise ValueError("changed joint translation width")
            raw = materials.fixed(value, width * 8)
            output[pos : pos + width] = raw.to_bytes(width, "little", signed=True)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing joint translation {'/'.join(next(iter(remaining)))}")
    return bytes(output)


def export(root: Path) -> None:
    tables = {}
    for path in sorted(root.rglob("JNT0.bin")):
        dest = path.with_name(TABLE)
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            text = export_csv(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if text:
            tables[dest] = text
    if not tables:
        raise ValueError(f"no stored joint translations in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply(data: bytes, path: Path) -> bytes:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return build(data, stream)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{path}: {error}") from error
