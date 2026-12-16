"""BYYP model nodes. Use tools/narc.py export --hierarchy or --static-transforms."""

import csv
import io
import struct
from typing import NamedTuple

from yica import CHANNELS

SUFFIX = "_mdl.bin"
CSV_SUFFIX = "_mdl.csv"
HEADER = struct.Struct("<4s17I")
STRIDE = 104
LINK_OFFSET = 0x40
LINKS = struct.Struct("<bbb")
COLUMNS = ["node", "parent", "firstChild", "nextSibling"]
STATIC_COLUMNS = COLUMNS + CHANNELS
SCALE_OFFSET = 0x48
SCALE_ROTATION = struct.Struct("<3i3H")
TRANSLATION_OFFSET = 0x5C
TRANSLATION = struct.Struct("<3i")


class Node(NamedTuple):
    parent: int
    child: int
    sibling: int


def traversal(nodes: list[Node]) -> list[int]:
    """Visit child before sibling, checking each parent against the incoming edge."""
    if not nodes or nodes[0].sibling != -1:
        raise ValueError("expected a single root at node 0")
    order = []
    seen = set()
    stack = [(0, -1)]
    while stack:
        index, parent = stack.pop()
        if not 0 <= index < len(nodes):
            raise ValueError(f"invalid node reference {index}")
        if index in seen:
            raise ValueError(f"repeated node {index} in hierarchy")
        seen.add(index)
        order.append(index)
        node = nodes[index]
        if node.parent != parent:
            raise ValueError(f"node {index}: expected parent {parent}, got {node.parent}")
        if node.sibling != -1:
            stack.append((node.sibling, parent))
        if node.child != -1:
            stack.append((node.child, index))
    if len(seen) != len(nodes):
        raise ValueError(f"unreachable nodes: {sorted(set(range(len(nodes))) - seen)}")
    return order


def table(data: bytes) -> tuple[int, int]:
    if len(data) < HEADER.size:
        raise ValueError("truncated YIMD header")
    words = HEADER.unpack_from(data)
    if words[:6] != (b"YIMD", 0x610B0000, 0x98765432, 0x56781234, 0x31313232, 0):
        raise ValueError("invalid YIMD header")
    count, start = words[12:14]
    end = words[17]
    if (not 1 <= count <= 128 or start < HEADER.size or start % 4
            or start + count * STRIDE != end or end > len(data)):
        raise ValueError("invalid YIMD node table")
    return count, start


def decode(data: bytes) -> list[Node]:
    count, start = table(data)
    nodes = [Node(*LINKS.unpack_from(data, start + i * STRIDE + LINK_OFFSET)) for i in range(count)]
    traversal(nodes)
    return nodes


def transforms(data: bytes) -> list[tuple[int, ...]]:
    count, start = table(data)
    return [
        SCALE_ROTATION.unpack_from(data, pos + SCALE_OFFSET)
        + TRANSLATION.unpack_from(data, pos + TRANSLATION_OFFSET)
        for pos in range(start, start + count * STRIDE, STRIDE)
    ]


def to_csv(data: bytes, *, static_transforms: bool = False) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(STATIC_COLUMNS if static_transforms else COLUMNS)
    values = transforms(data) if static_transforms else None
    for index, node in enumerate(decode(data)):
        row = [index, *node]
        if values is not None:
            row.extend(values[index])
        writer.writerow(row)
    return stream.getvalue().encode("utf-8")


def from_csv(source: bytes, template: bytes) -> bytes:
    count, start = table(template)
    reader = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""))
    columns = next(reader, None)
    if columns not in (COLUMNS, STATIC_COLUMNS):
        raise ValueError("invalid YIMD node columns")
    data = bytearray(template)
    nodes = []
    for index, row in enumerate(reader):
        if index >= count or len(row) != len(columns) or int(row[0]) != index:
            raise ValueError(f"expected node {index} with {len(columns)} columns")
        nodes.append(Node(*map(int, row[1:4])))
        if columns == STATIC_COLUMNS:
            values = tuple(map(int, row[4:]))
            for name, value in zip(CHANNELS, values):
                low, high = (0, 65535) if name.startswith("rotation") else (-2147483648, 2147483647)
                if not low <= value <= high:
                    raise ValueError(f"node {index} {name} out of range: {value}")
            pos = start + index * STRIDE
            # Keep the two bytes between rotation and translation from the template.
            SCALE_ROTATION.pack_into(data, pos + SCALE_OFFSET, *values[:6])
            TRANSLATION.pack_into(data, pos + TRANSLATION_OFFSET, *values[6:])
    if len(nodes) != count:
        raise ValueError(f"expected {count} nodes, got {len(nodes)}")
    traversal(nodes)
    for index, node in enumerate(nodes):
        LINKS.pack_into(data, start + index * STRIDE + LINK_OFFSET, *node)
    return bytes(data)
