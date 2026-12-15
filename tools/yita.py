"""BYYP texture animation keys. Use narc.py export --textures and build."""

import csv
import io
import math
import re
import struct
from dataclasses import dataclass

SUFFIX = "_texanm.bin"
CSV_SUFFIX = "_texanm.csv"
HEADER = struct.Struct("<4s7I")
ENTRY = struct.Struct("<IHHI")
CHANNEL = struct.Struct("<4I")
CHANNELS = 5
COLUMNS = ["track", "frames", "flag4", "channel", "key", "value", "duration"]


@dataclass
class Track:
    index: int
    frames: int
    flag4: int
    channels: list[list[tuple[float, int]]]


def header(size: int, count: int) -> bytes:
    return HEADER.pack(b"YITA", 0x9F670000, size, 0x10010, 0x31313232, 0, count, HEADER.size)


def encode(tracks: list[Track]) -> bytes:
    """Write tables by track index and payloads in the supplied order."""
    count = len(tracks)
    if not count or sorted(t.index for t in tracks) != list(range(count)):
        raise ValueError("expected each texture track exactly once, numbered from zero")
    table = HEADER.size + count * ENTRY.size
    data = bytearray(table + count * CHANNELS * CHANNEL.size)
    for track in tracks:
        index, frames = track.index, track.frames
        if not 0 <= frames <= 32767 or track.flag4 not in (0, 1) or (not frames and track.flag4):
            raise ValueError(f"track {index}: invalid frames or flag4")
        if len(track.channels) != (CHANNELS if frames else 0):
            raise ValueError(f"track {index}: expected five channels or an empty track")
        base = table + index * CHANNELS * CHANNEL.size
        ENTRY.pack_into(data, HEADER.size + index * ENTRY.size,
                        frames, track.flag4, int(bool(frames)), base)
        for channel, keys in enumerate(track.channels):
            label = f"track {index} channel {channel}"
            if not keys or any(duration <= 0 for _, duration in keys):
                raise ValueError(f"{label}: expected positive durations")
            total = 1 if len(keys) == 1 else frames
            if sum(duration for _, duration in keys) != total:
                raise ValueError(f"{label}: durations must sum to {total}")
            values = len(data)
            for value, _ in keys:
                if not math.isfinite(value) or abs(value) > 3.4028234663852886e38:
                    raise ValueError(f"{label}: expected a finite binary32 value")
                data.extend(struct.pack("<f", value))
            CHANNEL.pack_into(data, base + channel * CHANNEL.size,
                              len(keys), 0, values, len(data))
            for _, duration in keys:
                data.extend(struct.pack("<H", duration))
            data.extend(bytes(-len(data) % 4))
    data[:HEADER.size] = header(len(data), count)
    return bytes(data)


def decode(data: bytes) -> list[Track]:
    if len(data) < HEADER.size:
        raise ValueError("truncated texture header")
    count = HEADER.unpack_from(data)[6]
    table = HEADER.size + count * ENTRY.size
    pos = table + count * CHANNELS * CHANNEL.size
    if not count or pos > len(data) or data[:HEADER.size] != header(len(data), count):
        raise ValueError("invalid BYYP texture header or truncated tables")
    tracks = []
    order = {}
    for index in range(count):
        frames, flag, active, base = ENTRY.unpack_from(data, HEADER.size + index * ENTRY.size)
        if active != int(bool(frames)) or base != table + index * CHANNELS * CHANNEL.size:
            raise ValueError(f"track {index}: invalid active flag or channel table")
        if frames:
            order[index] = CHANNEL.unpack_from(data, base)[2]
        tracks.append(Track(index, frames, flag, []))

    # Some files store key blocks in a different order from their table entries.
    for index in sorted(order, key=order.get):
        base = table + index * CHANNELS * CHANNEL.size
        for channel in range(CHANNELS):
            n, reserved, values, times = CHANNEL.unpack_from(data, base + channel * CHANNEL.size)
            end = times + 2 * n
            if not n or reserved or values != pos or times != values + 4 * n or end > len(data):
                raise ValueError(f"track {index} channel {channel}: invalid arrays")
            floats = struct.unpack_from(f"<{n}f", data, values)
            durations = struct.unpack_from(f"<{n}H", data, times)
            tracks[index].channels.append(list(zip(floats, durations)))
            pos = (end + 3) & ~3
    tracks.sort(key=lambda t: order.get(t.index, len(data)))
    if encode(tracks) != data:
        raise ValueError("unexpected texture padding, empty slots or trailing bytes")
    return tracks


def to_csv(data: bytes) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for track in decode(data):
        prefix = (track.index, track.frames, track.flag4)
        if not track.channels:
            writer.writerow((*prefix, "", "", "", ""))
        for channel, keys in enumerate(track.channels):
            for key, (value, duration) in enumerate(keys):
                writer.writerow((*prefix, channel, key, value, duration))
    return stream.getvalue().encode("utf-8")


def from_csv(source: bytes) -> bytes:
    rows = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""), strict=True)
    tracks = []
    try:
        if next(rows, None) != COLUMNS:
            raise ValueError(f"expected {','.join(COLUMNS)}")
        for row in rows:
            if len(row) != 7:
                raise ValueError("expected seven fields")
            empty = row[3:] == [""] * 4
            numbers = row[:3] if empty else row[:5] + row[6:]
            if not all(field.isascii() and field.isdecimal() for field in numbers):
                raise ValueError("expected unsigned decimal indices, flags and times")
            index, frames, flag = map(int, row[:3])
            if not tracks or tracks[-1].index != index or empty:
                tracks.append(Track(index, frames, flag, []))
            track = tracks[-1]
            if empty:
                continue
            if (frames, flag) != (track.frames, track.flag4):
                raise ValueError("inconsistent track metadata")
            channel, key = map(int, row[3:5])
            if channel == len(track.channels):
                track.channels.append([])
            if channel != len(track.channels) - 1 or key != len(track.channels[channel]):
                raise ValueError("unexpected channel or key order")
            if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", row[5]):
                raise ValueError("expected a decimal texture value")
            track.channels[channel].append((float(row[5]), int(row[6])))
    except (csv.Error, ValueError) as error:
        raise ValueError(f"line {rows.line_num}: {error}") from error
    return encode(tracks)
