"""Edit stored color and alpha samples in split BYYP MAT0 animations."""

import csv
import hashlib
import struct
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import TextIO

import materials
import teximage

HEADER = struct.Struct("<4sHH")
TRACK = struct.Struct("<5I")
CHANNELS = (*materials.COLOR_NAMES, "alpha")
TABLE = "material_keys.csv"
FIELDS = ["material", "channel", "frame", "source_sha256", "r", "g", "b", "alpha"]
CONSTANT = 0x2000
STEP_FOUR = 0x8000


@dataclass(frozen=True)
class Sample:
    offset: int
    width: int
    value: int


@dataclass(frozen=True)
class Values:
    colors: tuple[int, ...]
    alpha: int


@dataclass(frozen=True)
class Frame:
    index: int
    values: dict[str, Values]


def samples(data: bytes) -> dict[tuple[str, str, str], Sample]:
    """Index the stored samples. Interpolated frames have no independent value."""
    if len(data) < HEADER.size:
        raise ValueError("truncated MAT0 header")
    tag, frames, flags = HEADER.unpack_from(data)
    if tag != b"M\0AM" or not 1 <= frames < CONSTANT or flags not in (0, 1):
        raise ValueError("invalid MAT0 signature, frame count or flags")
    entries = teximage.dictionary(data, HEADER.size, TRACK.size)
    size = struct.unpack_from("<H", data, HEADER.size + 2)[0]
    pos = HEADER.size + size
    entry = pos - len(entries) * (TRACK.size + 16)
    result = {}
    for raw, record in entries.items():
        name = raw.decode("ascii")
        if not name.isprintable():
            raise ValueError("invalid MAT0 material name")
        for i, word in enumerate(TRACK.unpack(record)):
            channel = CHANNELS[i]
            alpha = channel == "alpha"
            mode, low = word >> 16, word & 0xFFFF
            limit = 31 if alpha else 32767
            if mode == CONSTANT | frames:
                if low > limit:
                    raise ValueError(f"invalid MAT0 constant for {name} {channel}")
                result[name, channel, "constant"] = Sample(entry + i * 4, 2, low)
                continue
            if mode == frames:
                indices = range(frames)
            elif alpha and mode == STEP_FOUR | ((frames - 1) & ~3):
                # The last aligned frame is followed by a full-rate tail.
                last = (frames - 1) & ~3
                indices = [*range(0, last, 4), *range(last, frames)]
            else:
                raise ValueError(f"unsupported MAT0 sampling for {name} {channel}")
            width = 1 if alpha else 2
            if low != pos or pos + width * len(indices) > len(data):
                raise ValueError(f"invalid MAT0 sample range for {name} {channel}")
            for frame in indices:
                value = int.from_bytes(data[pos : pos + width], "little")
                if value > limit:
                    raise ValueError(f"invalid MAT0 value for {name} {channel}")
                result[name, channel, str(frame)] = Sample(pos, width, value)
                pos += width
        entry += TRACK.size
    if not result or len(data) != (pos + 3) & ~3 or any(data[pos:]):
        raise ValueError("invalid MAT0 size or padding")
    return result


def frame(data: bytes, index: int) -> Frame:
    """Resolve the five material channels at a zero-based frame."""
    keys = samples(data)
    _, count, _ = HEADER.unpack_from(data)
    if not 0 <= index < count:
        raise ValueError(f"material frame must be in 0..{count - 1}")

    def value(name: str, channel: str) -> int:
        sample = keys.get((name, channel, "constant")) or keys.get(
            (name, channel, str(index))
        )
        if sample is not None:
            return sample.value
        # Only step-four alpha tracks can omit a frame. The final tail
        # has explicit samples, so both surrounding endpoints exist here.
        k = index % 4
        a = keys[name, channel, str(index - k)].value
        b = keys[name, channel, str(index - k + 4)].value
        return ((4 - k) * a + k * b) // 4

    values = {}
    for name in dict.fromkeys(name for name, _, _ in keys):
        colors = tuple(value(name, channel) for channel in materials.COLOR_NAMES)
        values[name] = Values(colors, value(name, "alpha"))
    return Frame(index, values)


def export_csv(data: bytes) -> str:
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    digest = hashlib.sha256(data).hexdigest()
    for (name, channel, frame), sample in samples(data).items():
        value = sample.value
        if channel == "alpha":
            cells = ["", "", "", value]
        else:
            cells = [value & 31, (value >> 5) & 31, value >> 10, ""]
        writer.writerow([name, channel, frame, digest, *cells])
    return out.getvalue()


def build(data: bytes, stream: TextIO) -> bytes:
    remaining = samples(data)
    digest = hashlib.sha256(data).hexdigest()
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != FIELDS:
        raise ValueError("invalid material key CSV header")
    output = bytearray(data)
    for row in rows:
        try:
            if len(row) != len(FIELDS):
                raise ValueError(f"expected {len(FIELDS)} columns")
            name, channel, frame, source, r, g, b, alpha = row
            if source != digest:
                raise ValueError("stale MAT0 source")
            sample = remaining.pop((name, channel, frame), None)
            if sample is None:
                raise ValueError(f"unknown or duplicate key {name}/{channel}/{frame}")
            if channel == "alpha":
                if r or g or b:
                    raise ValueError("leave RGB blank for alpha keys")
                values = [int(alpha)]
            else:
                if alpha:
                    raise ValueError("leave alpha blank for color keys")
                values = [int(r), int(g), int(b)]
            if not all(0 <= v <= 31 for v in values):
                raise ValueError("color and alpha values must be in 0..31")
            value = sum(v << (5 * i) for i, v in enumerate(values))
            start = sample.offset
            output[start : start + sample.width] = value.to_bytes(
                sample.width, "little"
            )
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing material key {'/'.join(next(iter(remaining)))}")
    return bytes(output)


def export(root: Path) -> None:
    tables = {}
    for path in sorted(root.rglob("MAT0.bin")):
        dest = path.with_name(TABLE)
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_csv(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no material animations in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply(data: bytes, path: Path) -> bytes:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return build(data, stream)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{path}: {error}") from error
