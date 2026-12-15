#!/usr/bin/env python3
"""Edit BYYP font.pac glyphs and Latin advances without a binary template."""

import argparse
import csv
from pathlib import Path
from typing import NamedTuple

from PIL import Image

ARCHIVE = "Data_arc_pac/font.pac"
COLUMNS = 16


class Font(NamedTuple):
    size: int
    latin: bool
    count: int

    @property
    def prefix(self):
        return 128 if self.latin else 0

    @property
    def dimensions(self):
        return COLUMNS * self.size, ((self.count + COLUMNS - 1) // COLUMNS) * self.size

    def offset(self, slot):
        return self.prefix + slot * self.size * self.size // 2


FONTS = {}
for size in (8, 10, 12, 14):
    FONTS[f"fw_r{size:02}{size:02}l.bin"] = Font(size, True, 256)
    FONTS[f"fw_r{size:02}{size:02}a.bin"] = Font(size, False, 691 if size == 8 else 6934)


# One representative per slot in the non-Korean branch at 0x02002DC4.
# Do not expose aliases or leads outside the game's double-byte ranges.
WIDE_CODES = {
    code: slot
    for slot, code in enumerate(
        code
        for first, last in ((0x8140, 0x83D6), (0x8754, 0x875D),
                            (0x889F, 0x9FFC), (0xE040, 0xEAA4))
        for code in range(first, last + 1)
        if 0x40 <= code & 255 <= 0xFC and code & 255 != 0x7F
    )
}


def locate(font, code):
    slot = code if font.latin else WIDE_CODES.get(code, -1)
    if not 0 <= slot < font.count:
        raise ValueError(f"{code:#x} outside the supported codes for this sheet")
    return slot, slot % COLUMNS * font.size, slot // COLUMNS * font.size


def layout(name, raw):
    if name not in FONTS:
        raise ValueError(f"{name}: unknown FW member")
    font = FONTS[name]
    if len(raw) != font.offset(font.count):
        raise ValueError(f"{name}: expected {font.offset(font.count)} bytes, got {len(raw)}")
    return font


def scanlines(font):
    """Pair a row of unpacked glyph pixels with the corresponding sheet row."""
    width, _ = font.dimensions
    size = font.size
    for slot in range(font.count):
        start = slot // COLUMNS * size * width + slot % COLUMNS * size
        for row in range(size):
            src = (slot * size + row) * size
            dst = start + row * width
            yield slice(src, src + size), slice(dst, dst + size)


def unpack(data):
    pixels = bytearray(len(data) * 2)
    pixels[::2] = data.translate(bytes(i & 15 for i in range(256)))
    pixels[1::2] = data.translate(bytes(i >> 4 for i in range(256)))
    return pixels


def pack(values):
    return bytes(lo | hi << 4 for lo, hi in zip(values[::2], values[1::2]))


def sheet(font, raw):
    width, height = font.dimensions
    pixels = bytearray(width * height)
    data = unpack(raw[font.prefix:]).translate(bytes((i & 15) * 17 for i in range(256)))
    for src, dst in scanlines(font):
        pixels[dst] = data[src]
    return Image.frombytes("L", font.dimensions, bytes(pixels))


def glyphs(font, image):
    if image.size != font.dimensions or getattr(image, "is_animated", False):
        raise ValueError(f"expected a single {font.dimensions} sheet")
    if image.mode != "L" or "transparency" in image.info:
        raise ValueError("expected an opaque 8-bit grayscale PNG")
    if any(n and i % 17 for i, n in enumerate(image.histogram())):
        raise ValueError("gray levels must be multiples of 17")
    pixels = image.tobytes().translate(bytes(i // 17 for i in range(256)))
    used = font.count % COLUMNS
    if used:
        width, height = font.dimensions
        for row in range(height - font.size, height):
            if any(pixels[row * width + used * font.size:(row + 1) * width]):
                raise ValueError("unused cells must stay black")
    data = bytearray(font.size * font.size * font.count)
    for src, dst in scanlines(font):
        data[src] = pixels[dst]
    return pack(data)


def advances(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows, None) != ["code", "advance"]:
            raise ValueError(f"{path}: expected code,advance")
        values = {}
        for key, value in rows:
            code, width = int(key, 0), int(value)
            if code in values or not 0 <= code <= 255 or not 0 <= width <= 15:
                raise ValueError(f"{path}:{rows.line_num}: invalid or duplicate code or advance")
            values[code] = width
    if len(values) != 256:
        raise ValueError(f"{path}: expected 256 advances")
    return pack([values[i] for i in range(256)])


def sources(directory):
    pngs = {p.stem: p.as_posix() for p in sorted(directory.glob("*.png"))}
    if not pngs or not pngs.keys() <= FONTS.keys():
        raise ValueError(f"{directory}: expected PNGs named after FW members")
    expected = {name for name in pngs if FONTS[name].latin}
    if {p.stem for p in directory.glob("*.csv")} != expected:
        raise ValueError(f"{directory}: supply exactly one CSV for each Latin PNG")
    return pngs


def export(source, output):
    paths = sorted(source.glob("*.bin")) if source.is_dir() else [source]
    if not paths:
        raise ValueError(f"{source}: no FW members")
    files = []
    for path in paths:
        raw = path.read_bytes()
        font = layout(path.name, raw)
        png = output / (path.name + ".png")
        widths = png.with_suffix(".csv")
        if png.exists() or (font.latin and widths.exists()):
            raise ValueError(f"{path.name}: refusing to overwrite an existing export")
        files.append((font, raw, png, widths))
    output.mkdir(parents=True, exist_ok=True)
    for font, raw, png, widths in files:
        with png.open("xb") as stream:
            sheet(font, raw).save(stream, format="PNG")
        if font.latin:
            with widths.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(("code", "advance"))
                writer.writerows((f"0x{i:02X}", n) for i, n in enumerate(unpack(raw[:font.prefix])))


def rebuild(png, output):
    if png.stem not in FONTS:
        raise ValueError(f"{png}: unknown FW member")
    font = FONTS[png.stem]
    widths = png.with_suffix(".csv")
    if output.exists() and (output.samefile(png) or (font.latin and output.samefile(widths))):
        raise ValueError("choose a separate output file")
    prefix = advances(widths) if font.latin else b""
    with Image.open(png, formats=["PNG"]) as image:
        data = prefix + glyphs(font, image)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export a member or the font directory")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="read a PNG and any sibling Latin CSV")
    build.add_argument("png", type=Path)
    build.add_argument("output", type=Path)
    find = commands.add_parser("locate", help="look up an encoded game value")
    find.add_argument("member", choices=sorted(FONTS))
    find.add_argument("code", type=lambda s: int(s, 0))
    args = parser.parse_args()
    try:
        if args.command == "export":
            export(args.source, args.output)
        elif args.command == "locate":
            font = FONTS[args.member]
            slot, x, y = locate(font, args.code)
            print(f"slot {slot}, x={x}, y={y}, offset={font.offset(slot):#x}")
        else:
            rebuild(args.png, args.output)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
