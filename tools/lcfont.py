#!/usr/bin/env python3
"""Edit the monochrome glyphs in BYYP's LCFont.pac as PNG sheets."""

import argparse
from pathlib import Path
from typing import NamedTuple

import lz
from PIL import Image

ARCHIVE = "Data_arc_pac/LCFont.pac"
COLUMNS = 16


class Font(NamedTuple):
    height: int
    row_bytes: int
    count: int

    @property
    def size(self) -> tuple[int, int]:
        rows = (self.count + COLUMNS - 1) // COLUMNS
        return COLUMNS * self.row_bytes * 8, rows * self.height

    @property
    def length(self) -> int:
        return self.count * self.height * self.row_bytes


FONTS = {}
for height in (8, 10, 12, 16):
    FONTS[f"lc_latin{height:02}.lzbin"] = Font(height, 1, 256)
    FONTS[f"lc{height:02}_s.lzbin"] = Font(height, 1, 752)
    FONTS[f"lc{height:02}.lzbin"] = Font(height, 1 if height == 8 else 2, 7117)
for height in (10, 12):
    FONTS[f"lc_kor{height}.bin"] = Font(height, 2, 3312)


# One code per slot in the non-Korean wide lookup at 0x02004880.
# Exclude gaps even when the game's arithmetic aliases another valid slot.
WIDE_RANGES = (
    (0x8140, 0x84FC, 0),
    (0x8754, 0x875D, 752),
    (0x889F, 0x9872, 762),
    (0x989F, 0x9FFC, 3727),
    (0xE040, 0xEAA4, 5137),
)


def locate(name: str, code: int) -> tuple[int, int, int]:
    """Return the zero-based slot and top-left pixel for an encoded game value."""
    font = FONTS[name]
    if name.startswith("lc_latin"):
        if not 0 <= code <= 255:
            raise ValueError("expected a single Latin byte")
        index = code
    elif name.startswith("lc_kor") or name.endswith("_s.lzbin"):
        raise ValueError(f"{name}: character mapping has not been verified")
    else:
        trail = code & 255
        if not 0x40 <= trail <= 0xFC or trail == 0x7F:
            raise ValueError("invalid trailing byte")
        for first, last, start in WIDE_RANGES:
            if first <= code <= last:
                # Each full lead byte covers 188 slots, skipping trail 0x7F.
                index = start + ((code >> 8) - (first >> 8)) * 188
                index += trail - (first & 255) - (trail >> 7) + ((first & 255) >> 7)
                break
        else:
            raise ValueError("outside supported double-byte ranges")
    return index, index % COLUMNS * font.row_bytes * 8, index // COLUMNS * font.height


def layout(name: str, raw: bytes) -> Font:
    if name not in FONTS:
        raise ValueError(f"{name}: unknown LCFont member")
    font = FONTS[name]
    if len(raw) != font.length:
        raise ValueError(
            f"{name}: expected {font.length} decoded bytes, got {len(raw)}"
        )
    return font


def decode(path: Path) -> tuple[Font, bytes, int | None]:
    data = path.read_bytes()
    if path.suffix == ".lzbin":
        raw = lz.decompress(data)
        return layout(path.name, raw), raw, data[0]
    return layout(path.name, data), data, None


def offsets(font: Font):
    """Pair glyph and sheet offsets for each byte lane of a scanline."""
    stride = font.height * font.row_bytes
    for first in range(0, font.count, COLUMNS):
        block = first * stride
        for line in range(font.height):
            for lane in range(font.row_bytes):
                src = block + line * font.row_bytes + lane
                dst = block + line * COLUMNS * font.row_bytes + lane
                yield (
                    slice(src, src + COLUMNS * stride, stride),
                    slice(dst, dst + COLUMNS * font.row_bytes, font.row_bytes),
                )


def sheet(font: Font, raw: bytes) -> Image.Image:
    width, height = font.size
    padded = raw.ljust(width * height // 8, b"\0")
    pixels = bytearray(len(padded))
    for src, dst in offsets(font):
        pixels[dst] = padded[src]
    return Image.frombytes("1", font.size, bytes(pixels))


def monochrome(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    if image.size != size:
        raise ValueError(f"expected a {size[0]} x {size[1]} sheet")
    if image.mode not in ("1", "L") or "transparency" in image.info:
        raise ValueError("expected an opaque monochrome or grayscale PNG")
    if image.mode == "L" and any(image.histogram()[1:255]):
        raise ValueError("only pure black and white pixels are allowed")
    return image.convert("1", dither=Image.Dither.NONE)


def glyphs(font: Font, image: Image.Image) -> bytes:
    pixels = monochrome(image, font.size).tobytes()
    raw = bytearray(len(pixels))
    for src, dst in offsets(font):
        raw[src] = pixels[dst]
    if any(raw[font.length :]):
        raise ValueError("unused cells at the end of the sheet must stay black")
    return bytes(raw[: font.length])


def export(source: Path, output: Path) -> None:
    paths = [source]
    if source.is_dir():
        paths = sorted(
            p
            for p in source.iterdir()
            if p.is_file() and p.suffix in (".bin", ".lzbin")
        )
    if not paths:
        raise ValueError(f"{source}: no LCFont members")
    outputs = [output / (p.name + ".png") if source.is_dir() else output for p in paths]
    for dest in outputs:
        if dest.exists():
            raise ValueError(f"{dest}: refusing to overwrite an existing file")
    for path, dest in zip(paths, outputs):
        font, raw, _ = decode(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            sheet(font, raw).save(stream, format="PNG")


def rebuild(template: Path, png: Path, output: Path) -> None:
    if output.exists() and (output.samefile(template) or output.samefile(png)):
        raise ValueError("choose a separate output file")
    font, _, mode = decode(template)
    with Image.open(png, formats=["PNG"]) as image:
        if getattr(image, "is_animated", False):
            raise ValueError("expected a single PNG frame")
        raw = glyphs(font, image)
    data = raw if mode is None else lz.compress(raw, mode)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export a member or the LCFont directory")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="rebuild one member from a PNG")
    build.add_argument("template", type=Path)
    build.add_argument("png", type=Path)
    build.add_argument("output", type=Path)
    find = commands.add_parser(
        "locate", help="find a game code in a Latin or wide sheet"
    )
    find.add_argument("member", choices=sorted(FONTS))
    find.add_argument(
        "code", type=lambda s: int(s, 0), help="decimal or hexadecimal, e.g. 0x82A0"
    )
    args = parser.parse_args()
    try:
        if args.command == "export":
            export(args.source, args.output)
        elif args.command == "locate":
            index, x, y = locate(args.member, args.code)
            print(f"slot {index}, x={x}, y={y}")
        else:
            rebuild(args.template, args.png, args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
