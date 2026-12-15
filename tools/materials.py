"""Edit BYYP model lighting colors and polygon alpha with nsb.py materials."""

import csv
import struct
from dataclasses import dataclass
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

    def write(self, output: bytearray, values: list[int]) -> None:
        if not all(0 <= v <= 31 for v in values):
            raise ValueError("color channels and alpha must be in 0..31")
        for i, old in enumerate(self.colors):
            r, g, b = values[3 * i : 3 * i + 3]
            word = (old & 0x8000) | r | g << 5 | b << 10
            HALF.pack_into(output, self.offset + COLOR_OFFSET + 2 * i, word)
        polygon = (self.polygon & ~ALPHA_MASK) | values[-1] << 16
        WORD.pack_into(output, self.offset + POLYGON, polygon)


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
            expected += sum(n for bit, n in ((2, 8), (4, 4), (8, 8)) if not flags & bit)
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


def export_csv(model: bytes) -> str:
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for index, item in records(model).items():
        writer.writerow([index, item.name, item.source, *item.values()])
    return out.getvalue()


def build(model: bytes, stream: TextIO) -> bytes:
    remaining = records(model)
    output = bytearray(model)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != FIELDS:
        raise ValueError(f"expected CSV header {','.join(FIELDS)}")
    for row in rows:
        try:
            if len(row) != len(FIELDS):
                raise ValueError(f"expected {len(FIELDS)} columns")
            index, name, source, *values = row
            item = remaining.pop(int(index), None)
            if item is None:
                raise ValueError(f"unknown or duplicate material {index}")
            if (name, source) != (item.name, item.source):
                raise ValueError(f"stale material name or source at {index}")
            item.write(output, list(map(int, values)))
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        raise ValueError(f"missing material {min(remaining)}")
    return bytes(output)


def export(root: Path) -> None:
    tables = {}
    for path in sorted(root.rglob("MDL0.bin")):
        dest = path.with_name("materials.csv")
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
