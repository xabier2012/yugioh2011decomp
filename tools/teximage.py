"""Edit TEX0 images in split models using nsb.py textures, blocks and direct."""

import csv
import hashlib
import struct
from dataclasses import dataclass
from io import StringIO
from pathlib import Path

import ncgr
import tex0
import txblocks
from PIL import Image

IMAGE = struct.Struct("<II")
BINDING = struct.Struct("<HBB")
BITS = {1: 8, 2: 2, 3: 4, 4: 8, 5: 2, 6: 8, 7: 16}
INDEX_BITS = {1: 5, 2: 2, 3: 4, 4: 8, 6: 3}
PATTERNS = {
    "textures": ("texture_*.png",),
    "blocks": ("block_*.png", "block_*.csv"),
    "direct": ("direct_*.png",),
}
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


def material_users(model: bytes) -> tuple[dict[int, bytes], dict[int, bytes]]:
    """Look up texture and palette names by material index."""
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

    textures, palettes = struct.unpack_from("<HH", data)
    return by_material(textures), by_material(palettes)


def bindings(model: bytes) -> dict[bytes, bytes]:
    """Pair texture and palette names through their shared material indices."""
    textures, palettes = material_users(model)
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
    table: int | None = None

    @property
    def filename(self) -> str:
        if self.mode == 7:
            return f"direct_{self.slot:03d}.png"
        if self.table is not None:
            return f"block_{self.slot:03d}.png"
        return f"texture_{self.slot:03d}.png"

    def source(self, data: bytes) -> bytes:
        pixels = data[self.start : self.end]
        if self.table is None:
            return pixels
        return pixels + data[self.table : self.table + len(pixels) // 2]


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
                slot,
                name,
                mode,
                (width, height),
                start,
                end,
                bool(flags & (1 << 29)),
                indices + (start - blocks) // 2 if compressed else None,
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
class Direct:
    texture: Texture

    def image(self, data: bytes, color_start: int) -> Image.Image:
        pixels = bytearray()
        for (word,) in struct.iter_unpack("<H", self.texture.source(data)):
            # Transparent pixels can still contain distinct RGB values.
            pixels.extend(((word >> shift) & 31) * 255 // 31 for shift in (0, 5, 10))
            pixels.append(255 if word & 0x8000 else 0)
        return Image.frombytes("RGBA", self.texture.size, bytes(pixels))

    def encode(self, image: Image.Image) -> bytes:
        if (
            image.mode != "RGBA"
            or image.size != self.texture.size
            or getattr(image, "is_animated", False)
        ):
            raise ValueError(f"expected a single RGBA PNG of size {self.texture.size}")
        output = bytearray()
        for r, g, b, alpha in struct.iter_unpack("4B", image.tobytes()):
            if alpha not in (0, 255):
                raise ValueError("direct texture alpha must be 0 or 255")
            red, green, blue = ((channel * 31 + 127) // 255 for channel in (r, g, b))
            word = red | green << 5 | blue << 10 | (0x8000 if alpha else 0)
            output.extend(struct.pack("<H", word))
        return bytes(output)


@dataclass(frozen=True)
class Indexed:
    texture: Texture
    palette: bytes
    first: int
    colors: int
    binding: str

    def block_info(self) -> txblocks.ModelTexture:
        return txblocks.ModelTexture(self.texture.size, self.colors)

    def check(self, pixels: bytes) -> None:
        mask = (1 << INDEX_BITS[self.texture.mode]) - 1
        if any((v & mask) >= self.colors for v in set(pixels)):
            raise ValueError("index exceeds texture palette range")

    def image(self, data: bytes, color_start: int) -> Image.Image:
        tex = self.texture
        if tex.table is not None:
            pixels = txblocks.indices(tex.source(data), self.block_info())
            image = Image.frombytes("P", tex.size, pixels)
            image.putpalette(
                bytes(level for level in (0, 85, 170, 255) for _ in range(3))
            )
            return image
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


@dataclass(frozen=True)
class Palette:
    first: int
    count: int
    small: bool

    def bind(self, tex: Texture, name: bytes, binding: str) -> Indexed:
        colors = self.count
        if tex.table is None:
            colors = min(colors, 1 << INDEX_BITS[tex.mode])
        return Indexed(tex, name, self.first, colors, binding)


def palette_ranges(data: bytes) -> dict[bytes, Palette]:
    """Resolve named palettes in a validated TEX0, including shared offsets."""
    header = tex0.HEADER.unpack_from(data)
    entries = dictionary(data, header[-2], tex0.PALETTE.size)
    offsets = {name: tex0.PALETTE.unpack(rec) for name, rec in entries.items()}
    starts = sorted({offset for offset, _ in offsets.values()})
    stops = dict(zip(starts, starts[1:] + [header[-4]]))
    return {
        name: Palette(4 * offset, 4 * (stops[offset] - offset), bool(kind))
        for name, (offset, kind) in offsets.items()
    }


def indexed(data: bytes, model: bytes, *, blocks: bool = False) -> list[Indexed]:
    modes = {5} if blocks else INDEX_BITS
    textures = [t for t in layout(data) if t.mode in modes]
    if not textures:
        return []
    pairs = bindings(model)
    palettes = palette_ranges(data)
    result = []
    for tex in textures:
        name = pairs.get(tex.name, (tex.name + b"_pl")[:16])
        if name not in palettes:
            raise ValueError(f"unknown palette for {tex.name!r}")
        binding = "material" if tex.name in pairs else "name"
        result.append(palettes[name].bind(tex, name, binding))
    return result


def images(data: bytes, model: bytes, kind: str) -> list[Indexed | Direct]:
    if kind not in PATTERNS:
        raise ValueError(f"unknown texture group {kind}")
    if kind == "direct":
        return [Direct(t) for t in layout(data) if t.mode == 7]
    return list(indexed(data, model, blocks=kind == "blocks"))


def manifest(data: bytes, items: list[Indexed | Direct]) -> str:
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for item in items:
        tex = item.texture
        palette = ("", "", "", "")
        if isinstance(item, Indexed):
            palette = (
                item.palette.decode("ascii", "backslashreplace"),
                item.first,
                item.colors,
                item.binding,
            )
        writer.writerow(
            [
                tex.filename,
                tex.name.decode("ascii", "backslashreplace"),
                tex.mode,
                *tex.size,
                *palette,
                hashlib.sha256(tex.source(data)).hexdigest(),
            ]
        )
    return out.getvalue()


def files_in(folder: Path, kind: str) -> set[str]:
    return {p.name for pattern in PATTERNS[kind] for p in folder.glob(pattern)}


def export(root: Path, *, kind: str = "textures") -> None:
    files = {}
    for path in sorted(root.rglob("TEX0.bin")):
        folder = path.parent
        data = path.read_bytes()
        try:
            items = images(data, (folder / "MDL0.bin").read_bytes(), kind)
            if not items:
                continue
            table = folder / f"{kind}.csv"
            if table.exists() or files_in(folder, kind):
                raise ValueError("refusing to overwrite texture files")
            if kind == "textures" and (folder / "palette.csv").exists():
                data = tex0.apply_palette(data, folder / "palette.csv")
            colors = tex0.palette_start(data)
            files[table] = manifest(data, items)
            for item in items:
                png = folder / item.texture.filename
                files[png] = item.image(data, colors)
                if isinstance(item, Indexed) and item.texture.table is not None:
                    files[png.with_suffix(".csv")] = txblocks.export_csv(
                        item.texture.source(data), item.block_info()
                    )
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not files:
        raise ValueError(f"no matching textures in {root}")
    for path, content in files.items():
        with path.open("xb") as stream:
            if isinstance(content, str):
                stream.write(content.encode("utf-8"))
            else:
                content.save(stream, format="PNG", bits=8)


def apply(data: bytes, model: bytes, folder: Path, *, kind: str = "textures") -> bytes:
    items = images(data, model, kind)
    expected = {item.texture.filename for item in items}
    if kind == "blocks":
        expected |= {Path(name).with_suffix(".csv").name for name in expected}
    actual = files_in(folder, kind)
    if not items or actual != expected:
        raise ValueError(
            f"{folder}: missing or unexpected files for {kind} {sorted(actual ^ expected)}"
        )
    table = folder / f"{kind}.csv"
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
                if isinstance(item, Direct) or tex.table is None:
                    output[tex.start : tex.end] = item.encode(image)
                    continue
                pixels = ncgr.indexed_pixels(image, tex.size)
                info = item.block_info()
                planes = txblocks.build_indices(tex.source(data), info, pixels)
            path = path.with_suffix(".csv")
            with path.open(encoding="utf-8-sig", newline="") as stream:
                planes = txblocks.build_table(planes, info, stream)
            split = tex.end - tex.start
            output[tex.start : tex.end] = planes[:split]
            output[tex.table : tex.table + split // 2] = planes[split:]
        except (ValueError, OSError, csv.Error) as error:
            raise ValueError(f"{path}: {error}") from error
    return bytes(output)


def render_rgba(item: Indexed | Direct, data: bytes) -> Image.Image:
    """Resolve indexed, compressed and direct-color textures to RGBA."""
    colors = tex0.palette_start(data)
    if isinstance(item, Direct) or item.texture.table is None:
        return item.image(data, colors).convert("RGBA")
    start = colors + 2 * item.first
    palette = [
        tuple((color >> bit) & 31 for bit in (0, 5, 10))
        for (color,) in struct.iter_unpack("<H", data[start : start + 2 * item.colors])
    ]
    return txblocks.render(item.texture.source(data), item.block_info(), palette)


def preview_blocks(folder: Path, slot: int, output: Path) -> None:
    """Render a model slot after applying the current palette and 4x4 edits."""
    data = (folder / "TEX0.bin").read_bytes()
    model = (folder / "MDL0.bin").read_bytes()
    if (folder / "palette.csv").exists():
        data = tex0.apply_palette(data, folder / "palette.csv")
    data = apply(data, model, folder, kind="blocks")
    for item in indexed(data, model, blocks=True):
        if item.texture.slot != slot:
            continue
        image = render_rgba(item, data)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as stream:
            image.save(stream, format="PNG")
        return
    raise ValueError(f"no 4x4 texture in slot {slot}")
