"""Resolve static Nitro 3D scene matrices in BYYP draw order."""

import math
import struct
from collections import defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

import geometry
import nodes
from materials import UNIT

# Command sizes include the opcode. Only forms found in the BYYP models.
SBC_SIZES = {
    0x02: 3,
    0x03: 2,
    0x04: 2,
    0x24: 2,
    0x44: 2,
    0x05: 2,
    0x06: 4,
    0x26: 5,
    0x46: 5,
    0x66: 6,
    0x07: 2,
    0x0B: 1,
    0x2B: 1,
}


def commands(model: bytes) -> Iterator[bytes]:
    if len(model) < 44:
        raise ValueError("truncated model")
    start, end = struct.unpack_from("<II", model, 4)
    if not 44 <= start < end <= len(model) or (start | end) % 4:
        raise ValueError("invalid scene command range")
    data = model[start:end]
    pos = 0
    while pos < len(data):
        op = data[pos]
        if op == 1:
            padding = data[pos + 1 :]
            if len(padding) > 3 or any(padding):
                raise ValueError("invalid scene padding")
            return
        if op not in SBC_SIZES or pos + SBC_SIZES[op] > len(data):
            raise ValueError(f"unknown or truncated scene command at {pos}")
        yield data[pos : pos + SBC_SIZES[op]]
        pos += SBC_SIZES[op]
    raise ValueError("missing scene terminator")


Vector = tuple[float, ...]
Basis = tuple[Vector, ...]
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def multiply(v: Sequence[float], rows: Basis) -> Vector:
    x, y, z = v
    return tuple(x * a + y * b + z * c for a, b, c in zip(*rows))


@dataclass(frozen=True)
class Matrix:
    # Row-vector convention. Keep positions in 1/4096 units until OBJ output.
    basis: Basis = IDENTITY
    origin: Vector = (0.0, 0.0, 0.0)
    directions: Basis = IDENTITY

    def __post_init__(self) -> None:
        for row in (*self.basis, self.origin, *self.directions):
            if not all(map(math.isfinite, row)):
                raise ValueError("scene matrix overflow")

    def point(self, v: Sequence[float]) -> Vector:
        position = tuple(a + b for a, b in zip(self.origin, multiply(v, self.basis)))
        if not all(map(math.isfinite, position)):
            raise ValueError("scene position overflow")
        return position

    def scale(self, factors: Sequence[int]) -> "Matrix":
        rows = tuple(
            tuple(x * (factor / UNIT) for x in row)
            for row, factor in zip(self.basis, factors)
        )
        # The geometry scale command leaves the direction matrix alone.
        return Matrix(rows, self.origin, self.directions)

    def billboard(self) -> "Matrix":
        # Fixed, axis-aligned camera for a static OBJ.
        rows = tuple(
            tuple(x * math.hypot(*row) for x in axis)
            for row, axis in zip(self.basis, IDENTITY)
        )
        return Matrix(rows, self.origin, IDENTITY)

    def child(
        self, model: bytes, node: nodes.Node, compensation: tuple[int, ...] | None
    ) -> "Matrix":
        current = self
        if not node.flags & 1:
            translation = nodes.TRANSLATION.unpack_from(model, node.offset + 4)
            current = Matrix(self.basis, self.point(translation), self.directions)
        if compensation is not None:
            current = current.scale(compensation)
        if not node.flags & 2:
            values = nodes.rotation(model, node).values
            rotation = [tuple(x / UNIT for x in values[i : i + 3]) for i in (0, 3, 6)]
            current = Matrix(
                tuple(multiply(r, current.basis) for r in rotation),
                current.origin,
                tuple(multiply(r, current.directions) for r in rotation),
            )
        if not node.flags & 4:
            current = current.scale(scale_pair(model, node)[:3])
        return current


def scale_pair(model: bytes, node: nodes.Node) -> tuple[int, ...]:
    return nodes.SCALE.unpack_from(model, node.offset + node.size - nodes.SCALE.size)


@dataclass
class Placement:
    starts: dict[int, Matrix]
    changes: dict[int, Matrix]
    billboards: bool


def placements(model: bytes) -> Placement:
    """Snapshot each shape and its inline matrix changes before OBJ reordering."""
    records = nodes.records(model)
    if model[0x15] not in (0, 1):
        raise ValueError("unsupported node scaling mode")
    updates = defaultdict(list)
    for op, index, _, _, at in geometry.parameters(model, (0x14, 0x1B)):
        updates[index].append((op, at))

    slots = {}
    seen = set()
    inverses = {}
    result = Placement({}, {}, False)
    active = None
    matrix = Matrix()

    def restore(slot: int) -> tuple[int, Matrix]:
        if slot not in slots:
            raise ValueError(f"uninitialized matrix slot {slot}")
        return slots[slot]

    for cmd in commands(model):
        op = cmd[0]
        if op & 31 == 6:
            _, index, parent, flags = cmd[:4]
            if op & 0x40:
                active, matrix = restore(cmd[-1])
            if index not in records or index in seen or flags & ~3:
                raise ValueError(f"invalid scene node {index}")
            if (active is None and (index or parent)) or (
                active is not None and parent != active
            ):
                raise ValueError(f"invalid parent for scene node {index}")
            node = records[index]
            compensation = None
            if model[0x15] == 1:
                if flags & 2:
                    inverses[index] = (
                        None if node.flags & 4 else scale_pair(model, node)[3:]
                    )
                if flags & 1:
                    if parent not in inverses:
                        raise ValueError(f"missing scale cache for node {parent}")
                    compensation = inverses[parent]
            matrix = matrix.child(model, node, compensation)
            active = index
            seen.add(index)
            if op & 0x20:
                if cmd[4] >= 32:
                    raise ValueError(f"invalid matrix slot {cmd[4]}")
                slots[cmd[4]] = index, matrix
        elif op == 3:
            active, matrix = restore(cmd[1])
        elif op == 7:
            if cmd[1] != active:
                raise ValueError("invalid billboard node")
            result.billboards = True
            matrix = matrix.billboard()
        elif op in (0x0B, 0x2B):
            factor = struct.unpack_from("<i", model, 0x1C if op == 0x0B else 0x20)[0]
            matrix = matrix.scale((factor,) * 3)
        elif op == 5:
            index = cmd[1]
            if active is None or index >= model[0x19] or index in result.starts:
                raise ValueError(f"invalid placement for shape {index}")
            result.starts[index] = matrix
            for code, at in updates[index]:
                if code == 0x14:
                    active, matrix = restore(geometry.WORD.unpack_from(model, at)[0])
                else:
                    matrix = matrix.scale(struct.unpack_from("<3i", model, at))
                result.changes[at] = matrix
    if len(seen) != len(records) or len(result.starts) != model[0x19]:
        raise ValueError("incomplete scene placements")
    return result
