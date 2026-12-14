"""Handle BYYP card links for tools/card_prop.py export/build --table link."""

import csv
import re
import struct
from pathlib import Path
from typing import TextIO

LINK = struct.Struct("<HH")
LINK_COUNT = 0x76F
NAME_COUNT = 13
ARCHETYPE_COUNT = 112
GROUP_FIRST = NAME_COUNT + ARCHETYPE_COUNT
CID_FIRST = 0x9F
COLUMNS = ["index", "cid", "kind", "target"]


def target_labels() -> dict[int, str]:
    """Use the same check order and explicit archetype IDs as the C lookup."""
    root = Path(__file__).resolve().parents[1]
    source = (root / "src/main/card.c").read_text(encoding="utf-8")
    checks = re.search(r"sNameChecks\[\w+\]\s*=\s*\{([^}]+)\}", source)
    if not checks:
        raise ValueError("missing sNameChecks in card.c")
    names = re.findall(r"\bCard_IsNamed(\w+)\s*,", checks[1])
    if len(set(names)) != NAME_COUNT or len(names) != NAME_COUNT:
        raise ValueError("unexpected sNameChecks entries in card.c")
    labels = dict(enumerate(names))
    header = (root / "include/card_archetype.h").read_text(encoding="utf-8")
    for name, value in re.findall(r"\bARCHETYPE_(\w+)\s*=\s*(\d+)\s*,", header):
        target = NAME_COUNT + int(value)
        if target >= GROUP_FIRST or target in labels:
            raise ValueError(f"invalid or duplicate archetype ID {value}")
        labels[target] = name
    return labels


def number(text: str) -> int:
    return int(text, 16 if text.lower().startswith("0x") else 10)


def format_target(
    target: int, labels: dict[int, str], cids: set[int]
) -> tuple[str, str]:
    if target < NAME_COUNT:
        return "name", labels[target]
    if target < GROUP_FIRST:
        return "archetype", labels.get(target, str(target - NAME_COUNT))
    if target < CID_FIRST:
        return "group", str(target)
    if target not in cids:
        raise ValueError(f"unknown target CID {target:#x}")
    return "cid", f"0x{target:04X}"


def parse_target(kind: str, text: str, labels: dict[int, str], cids: set[int]) -> int:
    # Numeric archetypes use the same zero-based IDs as Card_IsInArchetype.
    if kind in ("name", "archetype"):
        start, end = (0, NAME_COUNT) if kind == "name" else (NAME_COUNT, GROUP_FIRST)
        for target in range(start, end):
            if labels.get(target) == text:
                return target
        value = number(text)
        if 0 <= value < end - start:
            return start + value
    elif kind == "group":
        value = number(text)
        if GROUP_FIRST <= value < CID_FIRST:
            return value
    elif kind == "cid":
        value = number(text)
        if value in cids:
            return value
    raise ValueError(f"invalid {kind!r} target {text!r}")


def export_links(data: bytes, stream: TextIO, cids: set[int]) -> None:
    if len(data) != LINK_COUNT * LINK.size:
        raise ValueError(f"expected {LINK_COUNT} link records")
    labels = target_labels()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for index, (cid, target) in enumerate(LINK.iter_unpack(data)):
        if cid not in cids:
            raise ValueError(f"link {index}: unknown source CID {cid:#x}")
        writer.writerow([index, f"0x{cid:04X}", *format_target(target, labels, cids)])


def build_links(stream: TextIO, cids: set[int]) -> bytes:
    """Preserve traversal order even if the user sorts the CSV by target."""
    labels = target_labels()
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != COLUMNS:
        raise ValueError(f"expected CSV header {','.join(COLUMNS)}")
    data = bytearray(LINK_COUNT * LINK.size)
    seen = set()
    for row in rows:
        try:
            if len(row) != len(COLUMNS):
                raise ValueError(f"expected {len(COLUMNS)} columns")
            index = int(row[0])
            if not 0 <= index < LINK_COUNT or index in seen:
                raise ValueError(f"invalid or duplicate link index {index}")
            seen.add(index)
            cid = number(row[1].strip())
            if cid not in cids:
                raise ValueError(f"unknown source CID {cid:#x}")
            target = parse_target(row[2].strip(), row[3].strip(), labels, cids)
            LINK.pack_into(data, index * LINK.size, cid, target)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if len(seen) != LINK_COUNT:
        raise ValueError(f"expected {LINK_COUNT} links, found {len(seen)}")
    return bytes(data)
