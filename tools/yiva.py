"""Convert BYYP m6639 visibility keys. Use narc.py export --visibility and build."""

import csv
import io
import struct

SUFFIX = "_visanm.bin"
CSV_SUFFIX = "_visanm.csv"
TRACKS = 31
FRAMES = 181
HEADER = struct.Struct("<4s7I")
ENTRY = struct.Struct("<IHHII")
COLUMNS = ["track", "frame", "visible"]
Tracks = list[list[tuple[int, int]]]


def header(size: int) -> bytes:
    return HEADER.pack(
        b"YIVA", 0x60CC0000, size, 0x10010, 0x31313232, 0, TRACKS, HEADER.size
    )


def encode(tracks: Tracks) -> bytes:
    """Rebuild the complete file, including the two aligned arrays per track."""
    if len(tracks) != TRACKS:
        raise ValueError(f"expected {TRACKS} visibility tracks")
    data = bytearray(HEADER.size + TRACKS * ENTRY.size)
    for index, keys in enumerate(tracks):
        if not keys or keys[0][0] != 0:
            raise ValueError(f"track {index} must start at frame 0")
        previous = -1
        values = len(data)
        for frame, visible in keys:
            if not previous < frame < FRAMES:
                raise ValueError(
                    f"track {index}: expected increasing frames below {FRAMES}"
                )
            if visible not in (0, 1):
                raise ValueError(f"track {index}: visibility must be 0 or 1")
            data.append(visible)
            previous = frame
        data.extend(bytes(-len(data) % 4))
        times = len(data)
        for frame, _ in keys:
            data.extend(struct.pack("<H", frame))
        data.extend(bytes(-len(data) % 4))
        ENTRY.pack_into(
            data, HEADER.size + index * ENTRY.size, 1, len(keys), FRAMES, values, times
        )
    data[: HEADER.size] = header(len(data))
    return bytes(data)


def decode(data: bytes) -> Tracks:
    """Accept only the active, densely packed tracks seen in the BYYP member."""
    if (
        data[: HEADER.size] != header(len(data))
        or len(data) < HEADER.size + TRACKS * ENTRY.size
    ):
        raise ValueError("invalid BYYP visibility header or truncated table")
    tracks = []
    for index in range(TRACKS):
        active, count, duration, values, times = ENTRY.unpack_from(
            data, HEADER.size + index * ENTRY.size
        )
        if active != 1 or duration != FRAMES or not 1 <= count <= FRAMES:
            raise ValueError(f"unsupported visibility track {index}")
        if values + count > len(data) or times + count * 2 > len(data):
            raise ValueError(f"track {index}: array exceeds file")
        frames = struct.unpack_from(f"<{count}H", data, times)
        tracks.append(list(zip(frames, data[values : values + count])))
    if encode(tracks) != data:
        raise ValueError("unexpected visibility offsets, padding or trailing data")
    return tracks


def to_csv(data: bytes) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for index, keys in enumerate(decode(data)):
        writer.writerows((index, frame, visible) for frame, visible in keys)
    return stream.getvalue().encode("utf-8")


def from_csv(source: bytes) -> bytes:
    rows = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""), strict=True)
    tracks: Tracks = []
    try:
        if next(rows, None) != COLUMNS:
            raise ValueError(f"expected {','.join(COLUMNS)}")
        for row in rows:
            if len(row) != 3 or not all(
                field.isascii() and field.isdecimal() for field in row
            ):
                raise ValueError(
                    f"line {rows.line_num}: expected three unsigned decimal numbers"
                )
            track, frame, visible = map(int, row)
            if track == len(tracks) and track < TRACKS:
                tracks.append([])
            if track != len(tracks) - 1:
                raise ValueError(f"line {rows.line_num}: unexpected track {track}")
            tracks[track].append((frame, visible))
    except csv.Error as error:
        raise ValueError(f"line {rows.line_num}: {error}") from error
    return encode(tracks)
