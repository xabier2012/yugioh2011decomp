"""Edit indexed TEX0 images in split models using nsb.py textures."""

import csv
import hashlib
import struct
from dataclasses import dataclass
from io import StringIO
from pathlib import Path

import ncgr
import tex0
from PIL import Image

IMAGE = struct.Struct("<II")
BINDING = struct.Struct("<HBB")
BITS = {1: 8, 2: 2, 3: 4, 4: 8, 5: 2, 6: 8, 7: 16}
INDEX_BITS = {1: 5, 2: 2, 3: 4, 4: 8, 6: 3}
FIELDS = [
    "file",
    "texture",
    "format",
    "width",
    "height",
    "palette",
    "first_color",
    "colors",
    "binding",
    "source_sha256",
]


def dictionary(data: bytes, start: int, stride: int) -> dict[bytes, bytes]:
    if start < 0 or start + 8 > len(data):
        raise ValueError("truncated resource dictionary")
    end = start + struct.unpack_from("<H", data, start + 2)[0]
    entries = tex0.records(data, start, end, stride)
    count = data[start + 1]
    result = {}
    for i in range(count):
        pos = end - 16 * (count - i)
        name = data[pos : pos + 16].rstrip(b"\0")
        if not name or name in result:
            raise ValueError("empty or duplicate dictionary name")
        result[name] = entries[i * stride : (i + 1) * stride]
    return result


def bindings(model: bytes) -> dict[bytes, bytes]:
    """Pair texture and palette names through their shared material indices."""
    if len(model) < 16:
        raise ValueError("truncated model")
    start, end = struct.unpack_from("<II", model, 8)
    if not 20 <= start < end <= len(model) or end - start < 6:
        raise ValueError("invalid material section")
    data = model[start:end]

    def by_material(offset: int) -> dict[int, bytes]:
        result = {}
        for name, entry in dictionary(data, offset, BINDING.size).items():
            pos, count, _ = BINDING.unpack(entry)
            if pos + count > len(data):
                raise ValueError("truncated material index list")
            for index in data[pos : pos + count]:
                if index >= data[5] or index in result:
                    raise ValueError("invalid or duplicate material index")
                result[index] = name
        return result

    textures, palettes = map(by_material, struct.unpack_from("<HH", data))
    pairs = {}
    for index, name in textures.items():
        if index in palettes:
            palette = palettes[index]
            if pairs.setdefault(name, palette) != palette:
                raise ValueError("ambiguous texture palette binding")
    return pairs


@dataclass(frozen=True)
class Texture:
    slot: int
    name: bytes
    mode: int
    size: tuple[int, int]
    start: int
    end: int
    transparent: bool

    @property
    def filename(self) -> str:
        return f"texture_{self.slot:03d}.png"


def layout(data: bytes) -> list[Texture]:
    """Account for both image streams, retaining the original dictionary slots."""
    tex0.palette_start(data)
    header = tex0.HEADER.unpack_from(data)
    images, blocks, indices = header[4], header[7], header[8]
    ranges = {False: [], True: []}
    textures = []
    entries = dictionary(data, tex0.HEADER.size, IMAGE.size)
    for slot, (name, entry) in enumerate(entries.items()):
        flags, dimensions = IMAGE.unpack(entry)
        mode = (flags >> 26) & 7
        width = 8 << ((flags >> 20) & 7)
        height = 8 << ((flags >> 23) & 7)
        if mode not in BITS or dimensions != (0x80000000 | height << 11 | width):
            raise ValueError("invalid texture format or dimensions")
        compressed = mode == 5
        start = (blocks if compressed else images) + (flags & 65535) * 8
        end = start + width * height * BITS[mode] // 8
        ranges[compressed].append((start, end))
        textures.append(
            Texture(
                slot, name, mode, (width, height), start, end, bool(flags & (1 << 29))
            )
        )
    for stream, pos, limit in ((False, images, blocks), (True, blocks, indices)):
        for start, end in sorted(ranges[stream]):
            if start != pos:
                raise ValueError("gap or overlap in TEX0 image stream")
            pos = end
        if pos != limit:
            raise ValueError("wrong TEX0 image stream length")
    return textures


@dataclass(frozen=True)
class Indexed:
    texture: Texture
    palette: bytes
    first: int
    colors: int
    binding: str

    def check(self, pixels: bytes) -> None:
        mask = (1 << INDEX_BITS[self.texture.mode]) - 1
        if any((v & mask) >= self.colors for v in set(pixels)):
            raise ValueError("index exceeds texture palette range")

    def image(self, data: bytes, color_start: int) -> Image.Image:
        tex = self.texture
        bits = BITS[tex.mode]
        pixels = data[tex.start : tex.end]
        if bits < 8:
            pixels = bytes(
                (v >> shift) & ((1 << bits) - 1)
                for v in pixels
                for shift in range(0, 8, bits)
            )
        self.check(pixels)
        image = Image.frombytes("P", tex.size, pixels)
        start = color_start + 2 * self.first
        rgb = bytes(
            ((value >> shift) & 31) * 255 // 31
            for (value,) in struct.iter_unpack(
                "<H", data[start : start + 2 * self.colors]
            )
            for shift in (0, 5, 10)
        )
        index_bits = INDEX_BITS[tex.mode]
        if index_bits < bits:
            levels = 1 << (bits - index_bits)
            rgb = rgb.ljust(3 << index_bits, b"\0") * levels
            image.info["transparency"] = bytes(
                (v >> index_bits) * 255 // (levels - 1) for v in range(256)
            )
        elif tex.transparent:
            image.info["transparency"] = 0
        image.putpalette(rgb.ljust(768, b"\0"))
        return image

    def encode(self, image: Image.Image) -> bytes:
        pixels = ncgr.indexed_pixels(image, self.texture.size)
        self.check(pixels)
        bits = BITS[self.texture.mode]
        if bits == 8:
            return pixels
        if max(pixels) >= (1 << bits):
            raise ValueError("index exceeds packed pixel width")
        stride = 8 // bits
        return bytes(
            sum(v << (j * bits) for j, v in enumerate(pixels[i : i + stride]))
            for i in range(0, len(pixels), stride)
        )


def indexed(data: bytes, model: bytes) -> list[Indexed]:
    textures = [t for t in layout(data) if t.mode in INDEX_BITS]
    if not textures:
        return []
    pairs = bindings(model)
    header = tex0.HEADER.unpack_from(data)
    entries = dictionary(data, header[-2], tex0.PALETTE.size)
    offsets = {name: 4 * tex0.PALETTE.unpack(rec)[0] for name, rec in entries.items()}
    stops = sorted(set(offsets.values())) + [header[-4] * 4]
    result = []
    for tex in textures:
        name = pairs.get(tex.name, (tex.name + b"_pl")[:16])
        if name not in offsets:
            raise ValueError(f"unknown palette for {tex.name!r}")
        first = offsets[name]
        count = next(stop for stop in stops if stop > first) - first
        colors = min(count, 1 << INDEX_BITS[tex.mode])
        result.append(
            Indexed(
                tex, name, first, colors, "material" if tex.name in pairs else "name"
            )
        )
    return result


def manifest(data: bytes, items: list[Indexed]) -> str:
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for item in items:
        tex = item.texture
        writer.writerow(
            [
                tex.filename,
                tex.name.decode("ascii", "backslashreplace"),
                tex.mode,
                *tex.size,
                item.palette.decode("ascii", "backslashreplace"),
                item.first,
                item.colors,
                item.binding,
                hashlib.sha256(data[tex.start : tex.end]).hexdigest(),
            ]
        )
    return out.getvalue()


def export(root: Path) -> None:
    files = {}
    for path in sorted(root.rglob("TEX0.bin")):
        folder = path.parent
        data = path.read_bytes()
        try:
            items = indexed(data, (folder / "MDL0.bin").read_bytes())
            if not items:
                continue
            if (folder / "textures.csv").exists() or any(folder.glob("texture_*.png")):
                raise ValueError("refusing to overwrite texture files")
            if (folder / "palette.csv").exists():
                data = tex0.apply_palette(data, folder / "palette.csv")
            colors = tex0.palette_start(data)
            files[folder / "textures.csv"] = manifest(data, items)
            for item in items:
                files[folder / item.texture.filename] = item.image(data, colors)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not files:
        raise ValueError(f"no indexed textures in {root}")
    for path, content in files.items():
        with path.open("xb") as stream:
            if isinstance(content, str):
                stream.write(content.encode("utf-8"))
            else:
                content.save(stream, format="PNG", bits=8)


def apply(data: bytes, model: bytes, folder: Path) -> bytes:
    items = indexed(data, model)
    expected = {item.texture.filename for item in items}
    actual = {p.name for p in folder.glob("texture_*.png")}
    if not items or actual != expected:
        raise ValueError(
            f"{folder}: missing or unexpected indexed textures {sorted(actual ^ expected)}"
        )
    table = folder / "textures.csv"
    if not table.is_file() or table.read_text(encoding="utf-8-sig") != manifest(
        data, items
    ):
        raise ValueError(f"{table}: missing or stale texture manifest")
    output = bytearray(data)
    for item in items:
        tex = item.texture
        path = folder / tex.filename
        try:
            with Image.open(path, formats=["PNG"]) as image:
                output[tex.start : tex.end] = item.encode(image)
        except (ValueError, OSError) as error:
            raise ValueError(f"{path}: {error}") from error
    return bytes(output)
