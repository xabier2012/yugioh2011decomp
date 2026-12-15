"""BYYP YIMA texture patterns. Use tools/narc.py export --patterns and build."""

import csv
import io
import struct
from dataclasses import dataclass

SUFFIX = "_texptn.bin"
CSV_SUFFIX = "_texptn.csv"
HEADER = struct.Struct("<4s7I")
ENTRY = struct.Struct("<IHH4I")
COLUMNS = ["track", "frames", "frame", "texture", "palette"]
# Both the frame counter and the current key are signed ten-bit fields.
MAX_FRAMES = 511


@dataclass
class Track:
    frames: int
    keys: list[tuple[int, int, int]]


def encode(tracks: list[Track]) -> bytes:
    if not tracks:
        raise ValueError("expected at least one pattern track")
    data = bytearray(HEADER.size + ENTRY.size * len(tracks))
    for index, track in enumerate(tracks):
        if not track.frames and not track.keys:
            continue
        if not 1 <= track.frames <= MAX_FRAMES or not track.keys:
            raise ValueError(f"track {index}: expected keys and 1 to {MAX_FRAMES} frames")
        previous = -1
        for frame, texture, palette in track.keys:
            if frame <= previous or frame >= track.frames or (previous == -1 and frame != 0):
                raise ValueError(f"track {index}: frames must increase from zero and stay below length")
            if not (0 <= texture <= 255 and 0 <= palette <= 255):
                raise ValueError(f"track {index}: expected byte indices")
            previous = frame
        offsets = []
        for field, fmt in ((1, "B"), (2, "B"), (0, "H")):
            offsets.append(len(data))
            data.extend(struct.pack(f"<{len(track.keys)}{fmt}", *(k[field] for k in track.keys)))
            data.extend(bytes(-len(data) % 4))
        ENTRY.pack_into(data, HEADER.size + index * ENTRY.size, 1, len(track.keys),
                        track.frames, *offsets, 0)
    HEADER.pack_into(data, 0, b"YIMA", 0x9F680000, len(data), 0x10010, 0x31313232, 0,
                     len(tracks), HEADER.size)
    return bytes(data)


def decode(data: bytes) -> list[Track]:
    if len(data) < HEADER.size:
        raise ValueError("truncated texture pattern header")
    *words, count, table = HEADER.unpack_from(data)
    if words != [b"YIMA", 0x9F680000, len(data), 0x10010, 0x31313232, 0] or table != HEADER.size:
        raise ValueError("invalid YIMA texture pattern header")
    pos = table + count * ENTRY.size
    if not count or pos > len(data):
        raise ValueError("invalid pattern track count")
    tracks = []
    for index in range(count):
        active, n, frames, tex, pal, times, reserved = ENTRY.unpack_from(data, table + index * ENTRY.size)
        if not active:
            tracks.append(Track(0, []))
            continue
        stride = (n + 3) & ~3
        end = times + n * 2
        if (active != 1 or reserved or not n or tex != pos or pal != tex + stride
                or times != pal + stride or end > len(data)):
            raise ValueError(f"track {index}: invalid pattern arrays")
        starts = struct.unpack_from(f"<{n}H", data, times)
        tracks.append(Track(frames, list(zip(starts, data[tex:tex + n], data[pal:pal + n]))))
        pos = (end + 3) & ~3
    if encode(tracks) != data:
        raise ValueError("unexpected pattern padding, empty slots or trailing bytes")
    return tracks


def to_csv(data: bytes) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for index, track in enumerate(decode(data)):
        if not track.keys:
            writer.writerow((index, 0, "", "", ""))
        for key in track.keys:
            writer.writerow((index, track.frames, *key))
    return stream.getvalue().encode("utf-8")


def from_csv(source: bytes, template: bytes | None = None) -> bytes:
    rows = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""), strict=True)
    tracks = []
    try:
        if next(rows, None) != COLUMNS:
            raise ValueError(f"expected {','.join(COLUMNS)}")
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ValueError("expected five fields")
            empty = row[2:] == ["", "", ""]
            if not all(s.isascii() and s.isdecimal() for s in (row[:2] if empty else row)):
                raise ValueError("expected unsigned decimal numbers")
            index, frames = map(int, row[:2])
            if index == len(tracks):
                tracks.append(Track(frames, []))
            elif index != len(tracks) - 1 or empty or not tracks[-1].keys:
                raise ValueError("unexpected pattern track order")
            if frames != tracks[-1].frames or empty != (frames == 0):
                raise ValueError("inconsistent pattern length")
            if not empty:
                frame, texture, palette = map(int, row[2:])
                tracks[-1].keys.append((frame, texture, palette))
    except (csv.Error, ValueError) as error:
        raise ValueError(f"line {rows.line_num}: {error}") from error

    if template is not None:
        original = decode(template)
        if [bool(t.keys) for t in tracks] != [bool(t.keys) for t in original]:
            raise ValueError("pattern track count or active slots changed")
        # Model resource counts are not in the pattern file. Reuse known indices.
        for index, (track, old) in enumerate(zip(tracks, original)):
            for field in (1, 2):
                allowed = {key[field] for key in old.keys}
                if any(key[field] not in allowed for key in track.keys):
                    raise ValueError(f"track {index}: unknown {COLUMNS[field + 2]} index")
    return encode(tracks)
