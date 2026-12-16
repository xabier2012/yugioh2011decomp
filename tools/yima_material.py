"""BYYP YIMA material animations. Use tools/narc.py export --materials and build."""

import csv
import io
import struct
from dataclasses import dataclass

SUFFIX = "_matanm.bin"
CSV_SUFFIX = "_matanm.csv"
HEADER = struct.Struct("<4s7I")
ENTRY = struct.Struct("<IIHHI")
CHANNEL = struct.Struct("<HHI")
COLORS = ("diffuse", "ambient", "specular", "emission")
CHANNELS = [color + component for color in COLORS for component in "RGB"] + ["alpha"]
COLUMNS = ["track", "frames", "flag8", "frame", *CHANNELS]
BLOCK_SIZE = len(CHANNELS) * CHANNEL.size
# The update compares a signed ten-bit tick against the channel length.
MAX_FRAMES = 511


@dataclass
class Track:
    frames: int
    flag8: int
    channels: list[bytes]


def encode(tracks: list[Track]) -> bytes:
    if not tracks:
        raise ValueError("expected material tracks")
    blocks = HEADER.size + len(tracks) * ENTRY.size
    data = bytearray(blocks + len(tracks) * BLOCK_SIZE)
    for index, track in enumerate(tracks):
        active = bool(track.frames)
        if not 0 <= track.frames <= MAX_FRAMES or track.flag8 not in (0, 1):
            raise ValueError(f"track {index}: invalid length or flag8")
        if (not active and track.flag8) or len(track.channels) != (len(CHANNELS) if active else 0):
            raise ValueError(f"track {index}: invalid material channels")
        block = blocks + index * BLOCK_SIZE
        ENTRY.pack_into(data, HEADER.size + index * ENTRY.size, active, track.frames,
                        track.flag8, active, block)
        for channel, values in enumerate(track.channels):
            if len(values) not in (1, track.frames) or max(values) > 31:
                raise ValueError(f"track {index} {CHANNELS[channel]}: expected one or "
                                 f"{track.frames} samples in 0..31")
            CHANNEL.pack_into(data, block + channel * CHANNEL.size, len(values), 1, len(data))
            data.extend(values)
            data.extend(bytes(-len(data) % 4))
    HEADER.pack_into(data, 0, b"YIMA", 0x9F670000, len(data), 0x10010, 0x31313232, 0,
                     len(tracks), HEADER.size)
    return bytes(data)


def decode(data: bytes) -> list[Track]:
    if len(data) < HEADER.size:
        raise ValueError("truncated material header")
    *words, count, table = HEADER.unpack_from(data)
    if words != [b"YIMA", 0x9F670000, len(data), 0x10010, 0x31313232, 0] or table != HEADER.size:
        raise ValueError("invalid YIMA material header")
    blocks = table + count * ENTRY.size
    pos = blocks + count * BLOCK_SIZE
    if not count or pos > len(data):
        raise ValueError("invalid material track count")
    tracks = []
    for index in range(count):
        active, frames, flag8, step, block = ENTRY.unpack_from(data, table + index * ENTRY.size)
        if (active != bool(frames) or step != active or block != blocks + index * BLOCK_SIZE
                or frames > MAX_FRAMES):
            raise ValueError(f"track {index}: invalid material entry")
        channels = []
        if active:
            for i, name in enumerate(CHANNELS):
                n, stride, offset = CHANNEL.unpack_from(data, block + i * CHANNEL.size)
                if stride != 1 or n not in (1, frames) or offset != pos or pos + n > len(data):
                    raise ValueError(f"track {index} {name}: invalid material samples")
                channels.append(data[pos:pos + n])
                pos += (n + 3) & ~3
        tracks.append(Track(frames, flag8, channels))
    if encode(tracks) != data:
        raise ValueError("unexpected material padding, inactive channels or trailing bytes")
    return tracks


def to_csv(data: bytes) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for index, track in enumerate(decode(data)):
        if not track.frames:
            writer.writerow([index, 0, 0, "", *([""] * len(CHANNELS))])
        for frame in range(track.frames):
            values = [v[frame] if frame < len(v) else "" for v in track.channels]
            writer.writerow([index, track.frames, track.flag8, frame, *values])
    return stream.getvalue().encode("utf-8")


def number(text: str) -> int:
    if not text.isascii() or not text.isdecimal():
        raise ValueError("expected unsigned decimal numbers")
    return int(text)


def from_csv(source: bytes, template: bytes | None = None) -> bytes:
    rows = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""), strict=True)
    tracks = []
    try:
        if next(rows, None) != COLUMNS:
            raise ValueError(f"expected {','.join(COLUMNS)}")
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ValueError(f"expected {len(COLUMNS)} fields")
            index, frames, flag8 = map(number, row[:3])
            if index != len(tracks) or frames > MAX_FRAMES:
                raise ValueError("unexpected track index or length")
            if not frames:
                if flag8 or any(row[3:]):
                    raise ValueError("expected an empty inactive track")
                tracks.append(Track(0, 0, []))
                continue
            channels = [bytearray() for _ in CHANNELS]
            for frame in range(frames):
                if frame:
                    row = next(rows, [])
                if len(row) != len(COLUMNS) or tuple(map(number, row[:4])) != (index, frames, flag8, frame):
                    raise ValueError(f"expected track {index} frame {frame} with consistent length and flag8")
                for name, values, field in zip(CHANNELS, channels, row[4:]):
                    if frame and not field:
                        continue
                    value = number(field)
                    if value > 31 or len(values) != frame:
                        raise ValueError(f"{name}: expected a constant or consecutive samples in 0..31")
                    values.append(value)
            tracks.append(Track(frames, flag8, list(map(bytes, channels))))
    except (csv.Error, ValueError) as error:
        raise ValueError(f"line {rows.line_num}: {error}") from error

    if template is not None:
        original = decode(template)
        if [(bool(t.frames), t.flag8) for t in tracks] != [(bool(t.frames), t.flag8) for t in original]:
            raise ValueError("material track count, active slots or flag8 changed")
    return encode(tracks)
