"""Edit static Nitro 3D visibility flags by scene command offset."""

import csv
import struct
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import TextIO

import nodes
import scene

FIELDS = ["offset", "node", "name", "shapes", "source", "visible"]


@dataclass
class Group:
    node: int
    name: str
    shapes: list[int]
    visible: int

    def identity(self) -> list[str]:
        return [
            str(self.node),
            self.name,
            " ".join(map(str, self.shapes)),
            str(self.visible),
        ]


def groups(model: bytes) -> dict[int, Group]:
    """Each visibility command governs draws until the next such command."""
    records = nodes.records(model)
    result = {}
    seen = set()
    current = None
    offset = 0
    for cmd in scene.commands(model):
        if cmd[0] == 2:
            index = cmd[1]
            if index not in records:
                raise ValueError(f"unknown visibility node at offset {offset}")
            current = Group(index, records[index].name, [], cmd[2] & 1)
            result[offset] = current
        elif cmd[0] == 5:
            if current is None:
                raise ValueError("shape before first visibility command")
            shape = cmd[1]
            if shape >= model[0x19] or shape in seen:
                raise ValueError(f"invalid or duplicate visibility shape {shape}")
            seen.add(shape)
            current.shapes.append(shape)
        offset += len(cmd)
    if (
        not result
        or len(seen) != model[0x19]
        or any(not g.shapes for g in result.values())
    ):
        raise ValueError("incomplete visibility groups")
    return result


def export_csv(model: bytes) -> str:
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for offset, group in groups(model).items():
        writer.writerow([offset, *group.identity(), group.visible])
    return out.getvalue()


def build(model: bytes, stream: TextIO) -> bytes:
    remaining = groups(model)
    start = struct.unpack_from("<I", model, 4)[0]
    output = bytearray(model)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != FIELDS:
        raise ValueError(f"expected CSV header {','.join(FIELDS)}")
    for row in rows:
        try:
            if len(row) != len(FIELDS):
                raise ValueError(f"expected {len(FIELDS)} columns")
            offset = int(row[0])
            group = remaining.pop(offset, None)
            if group is None:
                raise ValueError(f"unknown or duplicate visibility offset {offset}")
            if row[1:-1] != group.identity():
                raise ValueError(f"stale visibility group at offset {offset}")
            if row[-1] not in ("0", "1"):
                raise ValueError("visible must be 0 or 1")
            pos = start + offset + 2
            output[pos] = (output[pos] & ~1) | int(row[-1])
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing visibility offset {min(remaining)}")
    return bytes(output)


def export(root: Path) -> None:
    tables = {}
    for path in sorted(root.rglob("MDL0.bin")):
        dest = path.with_name("visibility.csv")
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_csv(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no models in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply(model: bytes, path: Path) -> bytes:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return build(model, stream)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{path}: {error}") from error
