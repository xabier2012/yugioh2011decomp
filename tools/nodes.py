"""Read BYYP MDL0 scene nodes and edit local translations, rotations and scales."""

import csv
import struct
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from io import StringIO
from pathlib import Path
from typing import TextIO

import materials
import teximage

NODE_COUNT = 0x17
SECTION = 0x40
TRANSLATION = struct.Struct("<3i")
SCALE = struct.Struct("<6i")
MATRIX = [f"m{r}{c}" for r in range(3) for c in range(3)]
FIELDS = {
    "translations": ["index", "name", "source", "x", "y", "z"],
    "rotations": ["index", "name", "source", "layout", *MATRIX],
    "scales": [
        "index",
        "name",
        "source",
        "x",
        "y",
        "z",
        "inverse_x",
        "inverse_y",
        "inverse_z",
    ],
}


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
            size += SCALE.size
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


def pivot_slots(flags: int) -> list[int]:
    """Four row-major indices outside the pivot's row and column."""
    pivot = (flags >> 4) & 15
    if pivot >= 9:
        raise ValueError(f"invalid rotation pivot {pivot}")
    return [i for i in range(9) if i // 3 != pivot // 3 and i % 3 != pivot % 3]


def expand_rotation(flags: int, a: int, b: int) -> tuple[int, ...]:
    pivot = (flags >> 4) & 15
    i, j, k, l = pivot_slots(flags)
    values = [0] * 9
    values[pivot] = -materials.UNIT if flags & 0x100 else materials.UNIT
    values[i], values[j] = a, b
    values[k] = -b if flags & 0x200 else b
    values[l] = -a if flags & 0x400 else a
    return tuple(values)


@dataclass(frozen=True)
class Translation:
    offset: int
    source: str
    values: tuple[int, ...]

    def write(self, output: bytearray, cells: list[str]) -> None:
        TRANSLATION.pack_into(
            output, self.offset, *(materials.fixed(v, 32) for v in cells)
        )


@dataclass(frozen=True)
class Scale:
    offset: int
    source: str
    values: tuple[int, ...]

    def write(self, output: bytearray, cells: list[str]) -> None:
        axes = [materials.fixed(v, 32) for v in cells[:3]]
        inverses = []
        for value, text in zip(axes, cells[3:]):
            if text == "auto":
                # Match BYYP's zero pairs. A nonzero axis is already quantized.
                inverses.append(
                    round(Fraction(materials.UNIT**2, value)) if value else 0
                )
            else:
                inverses.append(materials.fixed(text, 32))
        SCALE.pack_into(output, self.offset, *axes, *inverses)


@dataclass(frozen=True)
class Rotation:
    node: Node
    offset: int
    source: str
    values: tuple[int, ...]

    @property
    def layout(self) -> str:
        flags = self.node.flags
        if not flags & 8:
            return "full"
        pivot = MATRIX[(flags >> 4) & 15]
        b = "-B" if flags & 0x200 else "B"
        a = "-A" if flags & 0x400 else "A"
        return f"{pivot}/{b}/{a}"

    def write(self, output: bytearray, cells: list[str]) -> None:
        if cells[0] != self.layout:
            raise ValueError("rotation layout must stay unchanged")
        flags = self.node.flags
        if flags & 8:
            i, j, _, _ = pivot_slots(flags)
            a, b = (materials.fixed(cells[k + 1], 16) for k in (i, j))
            # Negating -32768 in ARM registers can produce +32768.
            if tuple(materials.fixed(v, 32) for v in cells[1:]) != expand_rotation(
                flags, a, b
            ):
                raise ValueError(f"matrix does not fit compact layout {self.layout}")
            struct.pack_into("<hh", output, self.offset, a, b)
        else:
            first, *rest = (materials.fixed(v, 16) for v in cells[1:])
            struct.pack_into("<h", output, self.node.offset + 2, first)
            struct.pack_into("<8h", output, self.offset, *rest)


def rotation(model: bytes, node: Node) -> Rotation:
    offset = node.offset + 4 + (0 if node.flags & 1 else TRANSLATION.size)
    if node.flags & 8:
        raw = model[offset : offset + 4]
        values = expand_rotation(node.flags, *struct.unpack("<hh", raw))
        source = f"{node.flags & 0x7F8:03X}-{raw.hex().upper()}"
    else:
        raw = model[node.offset + 2 : node.offset + 4] + model[offset : offset + 16]
        values = struct.unpack("<9h", raw)
        source = raw.hex().upper()
    return Rotation(node, offset, source, values)


def entries(
    model: bytes, kind: str
) -> dict[int, tuple[str, Translation | Rotation | Scale]]:
    result = {}
    for index, node in records(model).items():
        if kind == "translations" and not node.flags & 1:
            offset = node.offset + 4
            raw = model[offset : offset + TRANSLATION.size]
            result[index] = (
                node.name,
                Translation(offset, raw.hex().upper(), TRANSLATION.unpack(raw)),
            )
        elif kind == "rotations" and not node.flags & 2:
            result[index] = node.name, rotation(model, node)
        elif kind == "scales" and not node.flags & 4:
            offset = node.offset + node.size - SCALE.size
            raw = model[offset : offset + SCALE.size]
            result[index] = (
                node.name,
                Scale(offset, raw.hex().upper(), SCALE.unpack(raw)),
            )
    return result


def export_csv(model: bytes, kind: str = "translations") -> str:
    items = entries(model, kind)
    if not items:
        return ""
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS[kind])
    for index, (name, item) in items.items():
        layout = [item.layout] if isinstance(item, Rotation) else []
        coords = [format(Decimal(v) / materials.UNIT, "f") for v in item.values]
        writer.writerow([index, name, item.source, *layout, *coords])
    return out.getvalue()


def build(model: bytes, stream: TextIO, kind: str = "translations") -> bytes:
    fields = FIELDS[kind]
    remaining = entries(model, kind)
    if not remaining:
        raise ValueError(f"model has no stored {kind}")
    output = bytearray(model)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != fields:
        raise ValueError(f"expected CSV header {','.join(fields)}")
    for row in rows:
        try:
            if len(row) != len(fields):
                raise ValueError(f"expected {len(fields)} columns")
            index, name, source, *coords = row
            item = remaining.pop(int(index), None)
            if item is None:
                raise ValueError(f"unknown or duplicate node {index}")
            original, field = item
            if (name, source) != (original, field.source):
                raise ValueError(f"stale node name or source at {index}")
            field.write(output, coords)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing node {min(remaining)}")
    return bytes(output)


def export(root: Path, kind: str = "translations") -> None:
    tables = {}
    for path in sorted(root.rglob("MDL0.bin")):
        dest = path.with_name(f"{kind}.csv")
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            text = export_csv(path.read_bytes(), kind)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if text:
            tables[dest] = text
    if not tables:
        raise ValueError(f"no models with stored {kind} in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply(model: bytes, path: Path, kind: str = "translations") -> bytes:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return build(model, stream, kind)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{path}: {error}") from error
