"""Edit stored texture transform keys in split BYYP SRT0 animations."""

import csv
import hashlib
import struct
from dataclasses import dataclass
from decimal import Decimal
from io import StringIO
from pathlib import Path
from typing import TextIO

import materials
import teximage

HEADER = struct.Struct("<4sHH")
DESCRIPTOR = struct.Struct("<II")
CHANNELS = ("scale_s", "scale_t", "rotation", "translate_s", "translate_t")
TRACK_SIZE = DESCRIPTOR.size * len(CHANNELS)
WORD = struct.Struct("<i")
HALF = struct.Struct("<h")
ROTATION = struct.Struct("<hh")
TABLE = "transform_keys.csv"
FIELDS = [
    "material",
    "channel",
    "frame",
    "bits",
    "source_sha256",
    "value",
    "sin",
    "cos",
]


@dataclass(frozen=True)
class Curve:
    start: int
    inline: int | None
    fmt: struct.Struct
    step: int
    frames: int

    @property
    def bits(self) -> int:
        return 32 if self.fmt is WORD else 16

    @property
    def last(self) -> int:
        return (self.frames - 1) // self.step * self.step

    def positions(self) -> dict[str, int]:
        if self.inline is not None:
            return {"constant": self.start}
        # Only the interval up to the final aligned frame is subsampled.
        indices = [*range(0, self.last, self.step), *range(self.last, self.frames)]
        return {str(f): self.start + i * self.fmt.size for i, f in enumerate(indices)}

    def scalar(self, data: bytes, index: int) -> int:
        """Evaluate a scale or translation as in ARM9 0x0204D1B8."""
        if self.inline is not None:
            return self.fmt.unpack_from(data, self.inline)[0]
        if index >= self.last:
            slot = self.last // self.step + index - self.last
            return self.fmt.unpack_from(data, self.start + self.fmt.size * slot)[0]
        slot, k = divmod(index, self.step)
        pos = self.start + self.fmt.size * slot
        a = self.fmt.unpack_from(data, pos)[0]
        if not k:
            return a
        b = self.fmt.unpack_from(data, pos + self.fmt.size)[0]
        # A midpoint uses a single addition even on step-four curves.
        if k * 2 == self.step:
            return materials.signed_word(a + b) >> 1
        return materials.signed_word((4 - k) * a + k * b) >> 2


@dataclass(frozen=True)
class Transform:
    scale: tuple[int, int]
    rotation: tuple[int, int]
    translation: tuple[int, int]


@dataclass(frozen=True)
class Frame:
    index: int
    transforms: dict[str, Transform]


def curves(data: bytes) -> dict[tuple[str, str], Curve]:
    if len(data) < HEADER.size:
        raise ValueError("truncated SRT0 header")
    tag, frames, flags = HEADER.unpack_from(data)
    if tag != b"M\0AT" or not frames or flags not in (0, 1):
        raise ValueError("invalid SRT0 signature, frame count or flags")
    entries = teximage.dictionary(data, HEADER.size, TRACK_SIZE)
    pos = HEADER.size + struct.unpack_from("<H", data, HEADER.size + 2)[0]
    entry = pos - len(entries) * (TRACK_SIZE + 16)
    result = {}
    for raw, record in entries.items():
        name = raw.decode("ascii")
        if not name.isprintable():
            raise ValueError("invalid SRT0 material name")
        for channel, (mode, value) in zip(CHANNELS, DESCRIPTOR.iter_unpack(record)):
            step = 1 << (mode >> 30)
            constant = bool(mode & 0x20000000)
            short = bool(mode & 0x10000000)
            last = (frames - 1) // step * step
            if (mode & 0x0FFFFFFF) != (frames if step == 1 else last) or step > 4:
                raise ValueError(f"invalid SRT0 sample step or limit for {name}")
            if channel == "rotation" and (short or not constant):
                raise ValueError(f"unsupported SRT0 rotation for {name}")
            if constant:
                # The reader uses the inline word, even when bit 28 is set.
                # All BYYP files also store a copy with the sample arrays.
                if step != 1 or data[pos : pos + 4] != data[entry + 4 : entry + 8]:
                    raise ValueError(f"invalid SRT0 constant or copy for {name}")
                fmt = ROTATION if channel == "rotation" else WORD
                result[name, channel] = Curve(pos, entry + 4, fmt, step, frames)
                pos += 4
            else:
                fmt = HALF if short else WORD
                count = last // step + frames - last
                end = pos + count * fmt.size
                aligned = (end + 3) & ~3
                if value != pos or aligned > len(data) or any(data[end:aligned]):
                    raise ValueError(f"invalid SRT0 sample range or padding for {name}")
                result[name, channel] = Curve(pos, None, fmt, step, frames)
                pos = aligned
            entry += DESCRIPTOR.size
    if not result or pos != len(data):
        raise ValueError("invalid SRT0 payload size")
    return result


def frame(data: bytes, index: int) -> Frame:
    tracks = curves(data)
    _, count, _ = HEADER.unpack_from(data)
    if not 0 <= index < count:
        raise ValueError(f"transform frame must be in 0..{count - 1}")
    values = {}
    for name in dict.fromkeys(name for name, _ in tracks):
        sx, sy, rotation, tx, ty = (tracks[name, key] for key in CHANNELS)
        values[name] = Transform(
            (sx.scalar(data, index), sy.scalar(data, index)),
            ROTATION.unpack_from(data, rotation.start),
            (tx.scalar(data, index), ty.scalar(data, index)),
        )
    return Frame(index, values)


def export_csv(data: bytes) -> str:
    digest = hashlib.sha256(data).hexdigest()
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for (name, channel), curve in curves(data).items():
        for frame, offset in curve.positions().items():
            values = [
                format(Decimal(v) / materials.UNIT, "f")
                for v in curve.fmt.unpack_from(data, offset)
            ]
            cells = ["", *values] if channel == "rotation" else [*values, "", ""]
            writer.writerow([name, channel, frame, curve.bits, digest, *cells])
    return out.getvalue()


def build(data: bytes, stream: TextIO) -> bytes:
    remaining = {
        (name, channel, frame): (curve, offset)
        for (name, channel), curve in curves(data).items()
        for frame, offset in curve.positions().items()
    }
    digest = hashlib.sha256(data).hexdigest()
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != FIELDS:
        raise ValueError("invalid transform key CSV header")
    output = bytearray(data)
    for row in rows:
        try:
            if len(row) != len(FIELDS):
                raise ValueError(f"expected {len(FIELDS)} columns")
            name, channel, frame, bits, source, value, sin, cos = row
            if source != digest:
                raise ValueError("stale SRT0 source")
            item = remaining.pop((name, channel, frame), None)
            if item is None:
                raise ValueError(f"unknown or duplicate key {name}/{channel}/{frame}")
            curve, offset = item
            if bits != str(curve.bits):
                raise ValueError("changed transform key width")
            if channel == "rotation":
                if value:
                    raise ValueError("leave value blank for rotation")
                values = (materials.fixed(sin, 16), materials.fixed(cos, 16))
            else:
                if sin or cos:
                    raise ValueError("leave sin and cos blank for scalar keys")
                values = (materials.fixed(value, curve.bits),)
            curve.fmt.pack_into(output, offset, *values)
            if curve.inline is not None:
                curve.fmt.pack_into(output, curve.inline, *values)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing transform key {'/'.join(next(iter(remaining)))}")
    return bytes(output)


def export(root: Path) -> None:
    tables = {}
    for path in sorted(root.rglob("SRT0.bin")):
        dest = path.with_name(TABLE)
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_csv(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no texture transform animations in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply(data: bytes, path: Path) -> bytes:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return build(data, stream)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{path}: {error}") from error
