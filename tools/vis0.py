"""Read and edit the packed visibility frames in BYYP VIS0 payloads."""

import csv
import struct
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import TextIO

HEADER = struct.Struct("<4sHHI")
TABLE = "visibility_frames.csv"


@dataclass(frozen=True)
class Frame:
    index: int
    values: tuple[int, ...]

    @property
    def source(self) -> str:
        mask = sum(value << node for node, value in enumerate(self.values))
        return f"0x{mask:0{(len(self.values) + 3) // 4}X}"


def dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < HEADER.size:
        raise ValueError("truncated VIS0 header")
    tag, count, nodes, size = HEADER.unpack_from(data)
    if tag != b"V\0AV" or not count or not 1 <= nodes <= 255:
        raise ValueError("invalid VIS0 signature or dimensions")
    expected = HEADER.size + 4 * ((count * nodes + 31) // 32)
    if size != len(data) or size != expected:
        raise ValueError("invalid VIS0 payload size")
    return count, nodes


def frame(data: bytes, index: int) -> Frame:
    count, nodes = dimensions(data)
    if not 0 <= index < count:
        raise ValueError(f"visibility frame must be in 0..{count - 1}")
    # Rows are contiguous even when a frame ends partway through a byte.
    first = index * nodes
    return Frame(
        index,
        tuple(
            (data[HEADER.size + bit // 8] >> (bit % 8)) & 1
            for bit in range(first, first + nodes)
        ),
    )


def fields(nodes: int) -> list[str]:
    return ["frame", "source", *(f"node_{i}" for i in range(nodes))]


def export_csv(data: bytes) -> str:
    count, nodes = dimensions(data)
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(fields(nodes))
    for index in range(count):
        item = frame(data, index)
        writer.writerow([index, item.source, *item.values])
    return out.getvalue()


def build(data: bytes, stream: TextIO) -> bytes:
    count, nodes = dimensions(data)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != fields(nodes):
        raise ValueError("invalid visibility frame CSV header")
    output = bytearray(data)
    remaining = set(range(count))
    for row in rows:
        try:
            if len(row) != 2 + nodes:
                raise ValueError(f"expected {2 + nodes} columns")
            index = int(row[0])
            if index not in remaining:
                raise ValueError(f"unknown or duplicate visibility frame {index}")
            remaining.remove(index)
            if row[1] != frame(data, index).source:
                raise ValueError(f"stale source for visibility frame {index}")
            for node, value in enumerate(row[2:]):
                if value not in ("0", "1"):
                    raise ValueError(f"node_{node} must be 0 or 1")
                bit = index * nodes + node
                pos = HEADER.size + bit // 8
                mask = 1 << (bit % 8)
                output[pos] = (output[pos] & ~mask) | (mask if value == "1" else 0)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing visibility frame {min(remaining)}")
    return bytes(output)


def export(root: Path) -> None:
    tables = {}
    for path in sorted(root.rglob("VIS0.bin")):
        dest = path.with_name(TABLE)
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_csv(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no visibility animations in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply(data: bytes, path: Path) -> bytes:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return build(data, stream)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{path}: {error}") from error
