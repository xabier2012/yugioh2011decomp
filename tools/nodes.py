"""Read BYYP MDL0 scene nodes and edit their stored local translations."""

import csv
import struct
from dataclasses import dataclass
from decimal import Decimal
from io import StringIO
from pathlib import Path
from typing import TextIO

import materials
import teximage

NODE_COUNT = 0x17
SECTION = 0x40
TRANSLATION = struct.Struct("<3i")
FIELDS = ["index", "name", "source", "x", "y", "z"]


@dataclass(frozen=True)
class Node:
    name: str
    offset: int
    flags: int

    @property
    def size(self) -> int:
        # The first full rotation component lives in the four-byte header.
        size = 4
        if not self.flags & 1:
            size += TRANSLATION.size
        if not self.flags & 2:
            size += 4 if self.flags & 8 else 16
        if not self.flags & 4:
            size += 24
        return size


def records(model: bytes) -> dict[int, Node]:
    if len(model) < SECTION:
        raise ValueError("truncated model")
    size, commands, mats, shapes, end = struct.unpack_from("<5I", model)
    if (
        size != len(model)
        or end != size
        or not SECTION < commands <= mats <= shapes <= size
        or (commands | mats | shapes | size) % 4
    ):
        raise ValueError("invalid model section offsets")
    section = model[SECTION:commands]
    entries = teximage.dictionary(section, 0, 4)
    if not entries or len(entries) != model[NODE_COUNT]:
        raise ValueError("invalid model node count")
    pos = struct.unpack_from("<H", section, 2)[0]
    result = {}
    for index, (key, entry) in enumerate(entries.items()):
        name = key.decode("ascii")
        if not name.isprintable():
            raise ValueError("invalid node name")
        if struct.unpack("<I", entry)[0] != pos or pos + 4 > len(section):
            raise ValueError(f"invalid node offset at {index}")
        flags = struct.unpack_from("<H", section, pos)[0]
        node = Node(name, SECTION + pos, flags)
        pos += node.size
        if pos > len(section):
            raise ValueError(f"truncated node at {index}")
        result[index] = node
    if pos != len(section):
        raise ValueError("unexpected data after nodes")
    return result


def translations(model: bytes) -> dict[int, tuple[str, int, str]]:
    result = {}
    for index, node in records(model).items():
        if node.flags & 1:
            continue
        offset = node.offset + 4
        source = model[offset : offset + TRANSLATION.size].hex().upper()
        result[index] = node.name, offset, source
    return result


def export_csv(model: bytes) -> str:
    items = translations(model)
    if not items:
        return ""
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for index, (name, offset, source) in items.items():
        values = TRANSLATION.unpack_from(model, offset)
        coords = [format(Decimal(v) / materials.UNIT, "f") for v in values]
        writer.writerow([index, name, source, *coords])
    return out.getvalue()


def build(model: bytes, stream: TextIO) -> bytes:
    remaining = translations(model)
    if not remaining:
        raise ValueError("model has no stored translations")
    output = bytearray(model)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != FIELDS:
        raise ValueError(f"expected CSV header {','.join(FIELDS)}")
    for row in rows:
        try:
            if len(row) != len(FIELDS):
                raise ValueError(f"expected {len(FIELDS)} columns")
            index, name, source, *coords = row
            item = remaining.pop(int(index), None)
            if item is None:
                raise ValueError(f"unknown or duplicate node {index}")
            original, offset, raw = item
            if (name, source) != (original, raw):
                raise ValueError(f"stale node name or source at {index}")
            TRANSLATION.pack_into(
                output, offset, *(materials.fixed(v, 32) for v in coords)
            )
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing node {min(remaining)}")
    return bytes(output)


def export(root: Path) -> None:
    tables = {}
    for path in sorted(root.rglob("MDL0.bin")):
        dest = path.with_name("translations.csv")
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            text = export_csv(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if text:
            tables[dest] = text
    if not tables:
        raise ValueError(f"no models with stored translations in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply(model: bytes, path: Path) -> bytes:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return build(model, stream)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{path}: {error}") from error
