"""BYYP model node links. Use tools/narc.py export --hierarchy and build."""

import csv
import io
import struct
from typing import NamedTuple

SUFFIX = "_mdl.bin"
CSV_SUFFIX = "_mdl.csv"
HEADER = struct.Struct("<4s17I")
STRIDE = 104
LINK_OFFSET = 0x40
LINKS = struct.Struct("<bbb")
COLUMNS = ["node", "parent", "firstChild", "nextSibling"]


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


def to_csv(data: bytes) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for index, node in enumerate(decode(data)):
        writer.writerow([index, *node])
    return stream.getvalue().encode("utf-8")


def from_csv(source: bytes, template: bytes) -> bytes:
    count, start = table(template)
    reader = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""))
    if next(reader, None) != COLUMNS:
        raise ValueError("invalid YIMD hierarchy columns")
    nodes = []
    for index, row in enumerate(reader):
        if len(row) != 4 or int(row[0]) != index:
            raise ValueError(f"expected node {index} and three links")
        nodes.append(Node(*map(int, row[1:])))
    if len(nodes) != count:
        raise ValueError(f"expected {count} nodes, got {len(nodes)}")
    traversal(nodes)
    data = bytearray(template)
    for index, node in enumerate(nodes):
        LINKS.pack_into(data, start + index * STRIDE + LINK_OFFSET, *node)
    return bytes(data)
