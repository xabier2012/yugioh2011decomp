"""BYYP model nodes. Use tools/narc.py export --hierarchy, --static-transforms or --node-visibility."""

import csv
import io
import struct
from collections.abc import Iterator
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
VISIBLE_OFFSET = 0x43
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


def display_lists(data: bytes) -> list[tuple[int, int]]:
    """Return file offsets and byte lengths for the consecutive BYYP geometry lists."""
    if len(data) < 0x60:
        raise ValueError("truncated YIMD resource header")
    count, start = struct.unpack_from("<II", data, 0x28)
    end = start + count * 8
    # e0025_yure only carries a hierarchy. Its empty table starts at EOF.
    if count > 128 or start < 0x60 or start % 4 or end > len(data):
        raise ValueError("invalid YIMD display list table")
    lists = []
    for index in range(count):
        address, size = struct.unpack_from("<II", data, start + index * 8)
        if address != end or not size or size % 4 or address + size > len(data):
            raise ValueError(f"invalid display list {index}")
        lists.append((address, size))
        end += size
    if end != len(data):
        raise ValueError("trailing bytes after YIMD display lists")
    return lists


def commands(data: bytes, start: int, size: int) -> Iterator[tuple[int, int]]:
    """Yield the file offset and unpacked opcode of each command in one list."""
    end = start + size
    if start < 0 or start % 4 or size <= 0 or size % 4 or end > len(data):
        raise ValueError("invalid YIMD geometry range")
    while start < end:
        op = struct.unpack_from("<I", data, start)[0]
        if not 0x20 <= op <= 0x28 and op not in (0x14, 0x30, 0x40, 0x41):
            raise ValueError(f"unknown YIMD geometry opcode {op:#x}")
        # VTX_16 consumes two parameters. END consumes none.
        length = 12 if op == 0x23 else 4 if op == 0x41 else 8
        if start + length > end:
            raise ValueError("truncated YIMD geometry command")
        yield start, op
        start += length


def to_csv(data: bytes, *, static_transforms: bool = False, node_visibility: bool = False) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    columns = STATIC_COLUMNS if static_transforms else COLUMNS
    writer.writerow(columns + (["visible"] if node_visibility else []))
    _, start = table(data)
    values = transforms(data) if static_transforms else None
    for index, node in enumerate(decode(data)):
        row = [index, *node]
        if values is not None:
            row.extend(values[index])
        if node_visibility:
            visible = data[start + index * STRIDE + VISIBLE_OFFSET]
            if visible not in (0, 1):
                raise ValueError(f"node {index}: invalid initial visibility {visible}")
            row.append(visible)
        writer.writerow(row)
    return stream.getvalue().encode("utf-8")


def from_csv(source: bytes, template: bytes) -> bytes:
    count, start = table(template)
    reader = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""))
    columns = next(reader, [])
    node_visibility = columns[-1:] == ["visible"]
    fields = columns[:-1] if node_visibility else columns
    if fields not in (COLUMNS, STATIC_COLUMNS):
        raise ValueError("invalid YIMD node columns")
    data = bytearray(template)
    nodes = []
    for index, row in enumerate(reader):
        if index >= count or len(row) != len(columns) or int(row[0]) != index:
            raise ValueError(f"expected node {index} with {len(columns)} columns")
        nodes.append(Node(*map(int, row[1:4])))
        pos = start + index * STRIDE
        if node_visibility:
            visible = row.pop()
            if visible not in ("0", "1"):
                raise ValueError(f"node {index}: visible must be 0 or 1")
            data[pos + VISIBLE_OFFSET] = int(visible)
        if fields == STATIC_COLUMNS:
            values = tuple(map(int, row[4:]))
            for name, value in zip(CHANNELS, values):
                low, high = (0, 65535) if name.startswith("rotation") else (-2147483648, 2147483647)
                if not low <= value <= high:
                    raise ValueError(f"node {index} {name} out of range: {value}")
            # Keep the two bytes between rotation and translation from the template.
            SCALE_ROTATION.pack_into(data, pos + SCALE_OFFSET, *values[:6])
            TRANSLATION.pack_into(data, pos + TRANSLATION_OFFSET, *values[6:])
    if len(nodes) != count:
        raise ValueError(f"expected {count} nodes, got {len(nodes)}")
    traversal(nodes)
    for index, node in enumerate(nodes):
        LINKS.pack_into(data, start + index * STRIDE + LINK_OFFSET, *node)
    return bytes(data)
