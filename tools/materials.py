"""Edit BYYP model materials with nsb.py materials and nsb.py transforms."""

import csv
import re
import struct
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from io import StringIO
from pathlib import Path
from typing import TextIO

import teximage

COLOR_NAMES = ("diffuse", "ambient", "specular", "emission")
FIELDS = [
    "index",
    "name",
    "source",
    *(f"{name}_{channel}" for name in COLOR_NAMES for channel in ("r", "g", "b")),
    "alpha",
]
WORD = struct.Struct("<I")
HALF = struct.Struct("<H")
COLORS = struct.Struct("<4H")
MATERIAL_COUNT = 0x18
COLOR_OFFSET = 4
POLYGON = 0x0C
FLAGS = 0x1E
FIXED_SIZE = 0x2C
ALPHA_MASK = 31 << 16
UNIT = 1 << 12
MATRIX_MODE = 0x16
TRANSFORM_FIELDS = [
    "index",
    "name",
    "source",
    "scale_s",
    "scale_t",
    "sin",
    "cos",
    "translate_s",
    "translate_t",
]
# A set bit omits the corresponding pair from the variable-length tail.
PAIRS = (
    (2, struct.Struct("<ii")),
    (4, struct.Struct("<hh")),
    (8, struct.Struct("<ii")),
)


@dataclass(frozen=True)
class Material:
    name: str
    offset: int
    colors: tuple[int, ...]
    polygon: int

    @property
    def alpha(self) -> int:
        return (self.polygon & ALPHA_MASK) >> 16

    @property
    def source(self) -> str:
        # Only guard the bits the CSV owns. Independent binary edits survive.
        return "-".join(
            [*(f"{c & 0x7FFF:04X}" for c in self.colors), f"{self.alpha:02X}"]
        )

    def values(self) -> list[int]:
        return [(c >> shift) & 31 for c in self.colors for shift in (0, 5, 10)] + [
            self.alpha
        ]

    def write(self, output: bytearray, cells: list[str]) -> None:
        values = list(map(int, cells))
        if not all(0 <= v <= 31 for v in values):
            raise ValueError("color channels and alpha must be in 0..31")
        for i, old in enumerate(self.colors):
            r, g, b = values[3 * i : 3 * i + 3]
            word = (old & 0x8000) | r | g << 5 | b << 10
            HALF.pack_into(output, self.offset + COLOR_OFFSET + 2 * i, word)
        polygon = (self.polygon & ~ALPHA_MASK) | values[-1] << 16
        WORD.pack_into(output, self.offset + POLYGON, polygon)


def signed_word(value: int) -> int:
    """Keep the low 32 bits of an ARM9 arithmetic result."""
    return ((value + 0x80000000) & 0xFFFFFFFF) - 0x80000000


def fixed(text: str, bits: int, *, unit: int = UNIT) -> int:
    """Round a decimal to the closest signed fixed-point value, ties to even."""
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", text):
        raise ValueError(f"expected a decimal number, got {text!r}")
    raw = round(Fraction(text) * unit)
    limit = 1 << (bits - 1)
    if not -limit <= raw < limit:
        raise ValueError(f"{text} exceeds signed {bits}-bit fixed-point range")
    return raw


@dataclass(frozen=True)
class Transform:
    name: str
    offset: int
    flags: int
    tail: bytes

    @property
    def source(self) -> str:
        return f"{self.flags:X}-{self.tail.hex().upper()}"

    def values(self) -> list[str]:
        result = []
        pos = 0
        for bit, pair in PAIRS:
            if self.flags & bit:
                result.extend(["", ""])
                continue
            for value in pair.unpack_from(self.tail, pos):
                result.append(format(Decimal(value) / UNIT, "f"))
            pos += pair.size
        return result

    def write(self, output: bytearray, cells: list[str]) -> None:
        pos = self.offset
        for i, (bit, pair) in enumerate(PAIRS):
            a, b = cells[2 * i : 2 * i + 2]
            if self.flags & bit:
                if a or b:
                    raise ValueError("absent transform fields must stay empty")
                continue
            bits = pair.size * 8 // 2
            pair.pack_into(output, pos, fixed(a, bits), fixed(b, bits))
            pos += pair.size


def record_start(section: bytes) -> int:
    """Locate the first record after the three dictionaries and their user lists."""
    textures, palettes = struct.unpack_from("<HH", section)
    if textures != 4 + HALF.unpack_from(section, 6)[0]:
        raise ValueError("invalid texture dictionary position")
    tex = teximage.dictionary(section, textures, teximage.BINDING.size)
    if palettes != textures + HALF.unpack_from(section, textures + 2)[0]:
        raise ValueError("invalid palette dictionary position")
    pal = teximage.dictionary(section, palettes, teximage.BINDING.size)
    pos = palettes + HALF.unpack_from(section, palettes + 2)[0]
    for entry in (*tex.values(), *pal.values()):
        start, count, _ = teximage.BINDING.unpack(entry)
        if start != pos or not count or pos + count > len(section):
            raise ValueError("invalid material index list")
        if any(index >= section[5] for index in section[pos : pos + count]):
            raise ValueError("material index outside dictionary")
        pos += count
    return (pos + 3) & ~3


def records(model: bytes) -> dict[int, Material]:
    if len(model) <= MATERIAL_COUNT:
        raise ValueError("truncated model")
    size, commands, start, end, limit = struct.unpack_from("<5I", model)
    if (
        size != len(model)
        or limit != size
        or not MATERIAL_COUNT < commands <= start < end <= size
        or (commands | start | end | size) % 4
    ):
        raise ValueError("invalid model section offsets")
    section = model[start:end]
    entries = teximage.dictionary(section, 4, WORD.size)
    if not entries or len(entries) != model[MATERIAL_COUNT]:
        raise ValueError("invalid model material count")
    pos = record_start(section)
    result = {}
    for index, (key, entry) in enumerate(entries.items()):
        name = key.decode("ascii")
        if not name.isprintable():
            raise ValueError("invalid material name")
        if WORD.unpack(entry)[0] != pos or pos + FIXED_SIZE > len(section):
            raise ValueError(f"invalid material offset at {index}")
        tag, length = struct.unpack_from("<HH", section, pos)
        flags = HALF.unpack_from(section, pos + FLAGS)[0]
        expected = FIXED_SIZE
        if flags & 1:
            expected += sum(pair.size for bit, pair in PAIRS if not flags & bit)
        if tag or length != expected or pos + length > len(section):
            raise ValueError(f"invalid material size or tag at {index}")
        polygon, mask = struct.unpack_from("<II", section, pos + POLYGON)
        if flags & 0xFC0 != 0xFC0 or mask & ALPHA_MASK != ALPHA_MASK:
            raise ValueError(f"unsupported color or alpha mask at {index}")
        colors = COLORS.unpack_from(section, pos + COLOR_OFFSET)
        result[index] = Material(name, start + pos, colors, polygon)
        pos += length
    if pos != len(section):
        raise ValueError("unexpected data after materials")
    return result


def transforms(model: bytes) -> dict[int, Transform]:
    items = records(model)
    if model[MATRIX_MODE] != 0:
        raise ValueError("unsupported texture matrix mode")
    result = {}
    for index, item in items.items():
        flags = HALF.unpack_from(model, item.offset + FLAGS)[0] & 15
        length = HALF.unpack_from(model, item.offset + 2)[0]
        if length > FIXED_SIZE:
            start = item.offset + FIXED_SIZE
            result[index] = Transform(
                item.name, start, flags, model[start : item.offset + length]
            )
    return result


def export_csv(model: bytes, *, transform: bool = False) -> str:
    items = transforms(model) if transform else records(model)
    if not items:
        return ""
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(TRANSFORM_FIELDS if transform else FIELDS)
    for index, item in items.items():
        writer.writerow([index, item.name, item.source, *item.values()])
    return out.getvalue()


def build(model: bytes, stream: TextIO, *, transform: bool = False) -> bytes:
    remaining = transforms(model) if transform else records(model)
    if not remaining:
        raise ValueError("model has no stored texture transforms")
    fields = TRANSFORM_FIELDS if transform else FIELDS
    output = bytearray(model)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != fields:
        raise ValueError(f"expected CSV header {','.join(fields)}")
    for row in rows:
        try:
            if len(row) != len(fields):
                raise ValueError(f"expected {len(fields)} columns")
            index, name, source, *values = row
            item = remaining.pop(int(index), None)
            if item is None:
                raise ValueError(f"unknown or duplicate material {index}")
            if (name, source) != (item.name, item.source):
                raise ValueError(f"stale material name or source at {index}")
            item.write(output, values)
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing material {min(remaining)}")
    return bytes(output)


def export(root: Path, *, transform: bool = False) -> None:
    tables = {}
    for path in sorted(root.rglob("MDL0.bin")):
        dest = path.with_name("transforms.csv" if transform else "materials.csv")
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            text = export_csv(path.read_bytes(), transform=transform)
            if text:
                tables[dest] = text
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no matching models in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply(model: bytes, path: Path, *, transform: bool = False) -> bytes:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return build(model, stream, transform=transform)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{path}: {error}") from error
