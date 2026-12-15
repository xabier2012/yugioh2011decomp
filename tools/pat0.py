"""Edit the texture and palette keys of split BYYP PAT0 animations."""

import csv
import hashlib
import struct
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import TextIO

import teximage

HEADER = struct.Struct("<4sHBBHH")
TRACK = struct.Struct("<HHhH")
KEY = struct.Struct("<HBB")
TABLE = "patterns.csv"
FIELDS = ["track", "material", "key", "source_sha256", "frame", "texture", "palette"]


@dataclass(frozen=True)
class Key:
    offset: int
    frame: int
    texture: str
    palette: str


@dataclass(frozen=True)
class Pattern:
    frames: int
    textures: list[str]
    palettes: list[str]
    tracks: dict[str, list[Key]]


@dataclass(frozen=True)
class Frame:
    index: int
    keys: dict[str, Key]


def frame(data: bytes, index: int) -> Frame:
    """Select the most recent key on each material track at this frame."""
    pattern = parse(data)
    if not 0 <= index < pattern.frames:
        raise ValueError(f"pattern frame must be in 0..{pattern.frames - 1}")
    return Frame(
        index,
        {
            material: next(k for k in reversed(keys) if k.frame <= index)
            for material, keys in pattern.tracks.items()
        },
    )


def name(raw: bytes) -> str:
    text = raw.rstrip(b"\0").decode("ascii")
    if not text or not text.isprintable():
        raise ValueError("invalid PAT0 name")
    return text


def names(data: bytes, start: int, count: int) -> list[str]:
    result = [
        name(data[pos : pos + 16]) for pos in range(start, start + count * 16, 16)
    ]
    if len(set(result)) != count:
        raise ValueError("duplicate PAT0 name")
    return result


def parse(data: bytes) -> Pattern:
    if len(data) < HEADER.size:
        raise ValueError("truncated PAT0 header")
    tag, frames, ntex, npal, tex, pal = HEADER.unpack_from(data)
    if tag != b"M\0PT" or not frames or not ntex or not npal:
        raise ValueError("invalid PAT0 signature or counts")
    if tex + 16 * ntex != pal or pal + 16 * npal != len(data):
        raise ValueError("invalid PAT0 name table offsets")
    textures = names(data, tex, ntex)
    palettes = names(data, pal, npal)
    entries = teximage.dictionary(data, HEADER.size, TRACK.size)
    pos = HEADER.size + struct.unpack_from("<H", data, HEADER.size + 2)[0]
    tracks = {}
    for raw, entry in entries.items():
        material = name(raw)
        count, flags, ratio, offset = TRACK.unpack(entry)
        if not count or flags or ratio != count * 4096 // frames:
            raise ValueError(f"invalid PAT0 track parameters for {material}")
        if offset != pos or pos + count * KEY.size > tex:
            raise ValueError(f"invalid PAT0 key range for {material}")
        keys = []
        for _ in range(count):
            frame, image, palette = KEY.unpack_from(data, pos)
            if frame >= frames or (frame != 0 if not keys else frame <= keys[-1].frame):
                raise ValueError(f"invalid frame order or range for {material}")
            if image >= ntex or palette >= npal:
                raise ValueError(f"invalid texture or palette index for {material}")
            keys.append(Key(pos, frame, textures[image], palettes[palette]))
            pos += KEY.size
        tracks[material] = keys
    if not tracks or pos != tex:
        raise ValueError("invalid PAT0 track layout")
    return Pattern(frames, textures, palettes, tracks)


def export_csv(data: bytes) -> str:
    pattern = parse(data)
    source = hashlib.sha256(data).hexdigest()
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for track, (material, keys) in enumerate(pattern.tracks.items()):
        for index, key in enumerate(keys):
            writer.writerow(
                [track, material, index, source, key.frame, key.texture, key.palette]
            )
    return out.getvalue()


def build(data: bytes, stream: TextIO) -> bytes:
    pattern = parse(data)
    source = hashlib.sha256(data).hexdigest()
    remaining = {
        (track, index): (material, key)
        for track, (material, keys) in enumerate(pattern.tracks.items())
        for index, key in enumerate(keys)
    }
    output = bytearray(data)
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != FIELDS:
        raise ValueError("invalid pattern CSV header")
    for row in rows:
        try:
            if len(row) != len(FIELDS):
                raise ValueError(f"expected {len(FIELDS)} columns")
            track, material, index, digest, text, texture, palette = row
            item = remaining.pop((int(track), int(index)), None)
            if item is None:
                raise ValueError(f"unknown or duplicate key {track}/{index}")
            if (material, digest) != (item[0], source):
                raise ValueError(f"stale pattern material or source at {track}/{index}")
            frame = int(text)
            if not 0 <= frame < pattern.frames:
                raise ValueError(f"frame must be in 0..{pattern.frames - 1}")
            if texture not in pattern.textures or palette not in pattern.palettes:
                raise ValueError("unknown texture or palette name")
            KEY.pack_into(
                output,
                item[1].offset,
                frame,
                pattern.textures.index(texture),
                pattern.palettes.index(palette),
            )
        except ValueError as error:
            raise ValueError(f"line {rows.line_num}: {error}") from error
    if remaining:
        track, index = min(remaining)
        raise ValueError(f"missing pattern key {track}/{index}")
    # Rows may arrive in any order. Validate each complete timeline after all edits.
    result = bytes(output)
    parse(result)
    return result


def export(root: Path) -> None:
    tables = {}
    for path in sorted(root.rglob("PAT0.bin")):
        dest = path.with_name(TABLE)
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_csv(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no pattern animations in {root}")
    for path, text in tables.items():
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def apply(data: bytes, path: Path) -> bytes:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return build(data, stream)
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{path}: {error}") from error
