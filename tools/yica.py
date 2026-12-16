"""BYYP model animation channels. Use tools/narc.py export --transforms and build."""

import csv
import io
import struct
from dataclasses import dataclass

SUFFIX = "_mdlanm.bin"
CSV_SUFFIX = "_mdlanm.csv"
HEADER = struct.Struct("<4s14I")
NODE = struct.Struct("<28H")
GROUPS = ("scale", "rotation", "translation")
CHANNELS = [group + axis for group in GROUPS for axis in "XYZ"]
COLUMNS = ["node", "frames", "channel", "start", "values"]


@dataclass
class Channel:
    start: int | None
    values: tuple[int, ...]


def decode(data: bytes) -> tuple[int, list[list[Channel]]]:
    if len(data) < HEADER.size:
        raise ValueError("truncated YICA header")
    *words, frames, ns, scale, nr, rotation, nt, translation, count, table = HEADER.unpack_from(data)
    if words != [b"YICA", 0x9F660000, len(data), 0x10010, 0x31313232, 0]:
        raise ValueError("invalid YICA header")
    if not 1 <= frames <= 65535 or not 1 <= count <= 65536 or table + count * NODE.size != len(data):
        raise ValueError("invalid animation dimensions")
    arrays = []
    pos = HEADER.size
    for size, offset in ((ns, scale), (nr, rotation), (nt, translation)):
        if offset != pos or not size or pos + size * 4 > table:
            raise ValueError("invalid animation array")
        arrays.append(struct.unpack_from(f"<{size}i", data, offset))
        pos += size * 4
    if pos != table or not all(0 <= angle <= 65535 for angle in arrays[1]):
        raise ValueError("invalid animation data or rotation")
    nodes = []
    for index in range(count):
        entry = NODE.unpack_from(data, table + index * NODE.size)
        if entry[0] != index:
            raise ValueError(f"unexpected node index at {index}")
        channels = []
        for i, name in enumerate(CHANNELS):
            step, length, start = entry[1 + i * 3:4 + i * 3]
            array = arrays[i // 3]
            if step != 1 or length not in (1, frames) or start + length > len(array):
                raise ValueError(f"node {index} {name}: invalid sample range")
            channels.append(Channel(start, array[start:start + length]))
        nodes.append(channels)
    return frames, nodes


def to_csv(data: bytes) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    frames, nodes = decode(data)
    for index, channels in enumerate(nodes):
        for name, channel in zip(CHANNELS, channels):
            writer.writerow([index, frames, name, channel.start, " ".join(map(str, channel.values))])
    return stream.getvalue().encode("utf-8")


def encode(frames: int, nodes: list[list[Channel]]) -> bytes:
    if not 1 <= frames <= 65535 or not 1 <= len(nodes) <= 65536:
        raise ValueError("invalid animation dimensions")
    # Place explicit ranges first. A blank start requests a private copy at the end.
    arrays = [[], [], []]
    pending = []
    entries = []
    for index, channels in enumerate(nodes):
        if len(channels) != len(CHANNELS):
            raise ValueError(f"node {index}: expected nine channels")
        entry = [index]
        for i, channel in enumerate(channels):
            group = i // 3
            values = channel.values
            length = len(values)
            low, high = (0, 65535) if group == 1 else (-2147483648, 2147483647)
            if length not in (1, frames) or min(values) < low or max(values) > high:
                raise ValueError(f"node {index} {CHANNELS[i]}: invalid sample count or value")
            start = channel.start
            array = arrays[group]
            entry.extend((1, length, start))
            if start is None:
                pending.append((array, entry, len(entry) - 1, values))
                continue
            if not 0 <= start <= 65535:
                raise ValueError("start outside u16 range")
            if start + length > len(array):
                array.extend([None] * (start + length - len(array)))
            for pos, value in enumerate(values, start):
                if array[pos] is not None and array[pos] != value:
                    raise ValueError(f"node {index} {CHANNELS[i]}: conflicting shared sample {pos}")
                array[pos] = value
        entries.append(entry)
    for array, entry, slot, values in pending:
        if len(array) > 65535:
            raise ValueError("private start outside u16 range")
        entry[slot] = len(array)
        array.extend(values)

    data = bytearray(HEADER.size)
    layout = []
    for name, array in zip(GROUPS, arrays):
        if None in array:
            raise ValueError(f"gap in {name} array")
        layout.extend((len(array), len(data)))
        data.extend(struct.pack(f"<{len(array)}i", *array))
    table = len(data)
    for entry in entries:
        data.extend(NODE.pack(*entry))
    HEADER.pack_into(data, 0, b"YICA", 0x9F660000, len(data), 0x10010, 0x31313232, 0,
                     frames, *layout, len(nodes), table)
    return bytes(data)


def number(text: str) -> int:
    digits = text.removeprefix("-")
    if not digits.isascii() or not digits.isdecimal():
        raise ValueError("expected decimal integers")
    return int(text)


def from_csv(source: bytes, template: bytes | None = None) -> bytes:
    rows = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""), strict=True)
    nodes = []
    frames = None
    try:
        if next(rows, None) != COLUMNS:
            raise ValueError(f"expected {','.join(COLUMNS)}")
        for position, row in enumerate(rows):
            if len(row) != len(COLUMNS):
                raise ValueError(f"line {rows.line_num}: expected five columns")
            node, duration, name, start, samples = row
            if frames is None:
                frames = number(duration)
            index, axis = divmod(position, len(CHANNELS))
            if number(node) != index or number(duration) != frames or name != CHANNELS[axis]:
                raise ValueError(f"line {rows.line_num}: unexpected node, frames or channel")
            if not axis:
                nodes.append([])
            nodes[-1].append(Channel(number(start) if start else None,
                                     tuple(number(text) for text in samples.split())))
    except csv.Error as error:
        raise ValueError(f"line {rows.line_num}: {error}") from error
    if not nodes:
        raise ValueError("missing animation nodes")
    if template is not None:
        duration, original = decode(template)
        if frames != duration or len(nodes) != len(original):
            raise ValueError("animation duration or node count changed")
    return encode(frames, nodes)
