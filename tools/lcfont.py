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


# The Korean reader also accepts these CP932 runs, including the full-width
# digits and letters emitted by story captions. Exclude gaps that alias slots.
KOREAN_WIDE_RANGES = (
    (0x8140, 0x817E, 352), (0x8180, 0x81AC, 415), (0x81B8, 0x81BF, 460),
    (0x81C8, 0x81CE, 468), (0x81DA, 0x81E8, 475), (0x81F0, 0x81F7, 490),
    (0x81FC, 0x81FC, 498), (0x824F, 0x8258, 499), (0x8260, 0x8279, 509),
    (0x8281, 0x829A, 535), (0x829F, 0x82F1, 561), (0x8340, 0x837E, 644),
    (0x8380, 0x8396, 707), (0x839F, 0x83B6, 730), (0x83BF, 0x83D6, 754),
    (0x8440, 0x8460, 778), (0x8470, 0x847E, 811), (0x8480, 0x8491, 826),
    (0x849F, 0x84BE, 844), (0x8740, 0x875D, 876), (0x875F, 0x8775, 906),
    (0x877E, 0x877E, 929), (0x8780, 0x879C, 930),
)

# Korean wide lookup at 0x02004078. The game remaps these symbols before
# computing a byte offset. Keep only explicit mappings, never the default slot.
KOREAN_SYMBOLS = {
    0xA1A1: 64, 0xA1A4: 279, 0xA1A6: 387, 0xA1AF: 71,
    0xA1B8: 405, 0xA1B9: 406, 0xA1BF: 311, 0xA1C4: 422,
    0xA1D8: 453, 0xA1D9: 440, 0xA1DA: 441, 0xA1DB: 442,
    0xA1DC: 443, 0xA1DD: 444, 0xA1E0: 447, 0xA1E1: 448,
    0xA1E2: 449, 0xA1E3: 450, 0xA1E6: 455, 0xA2A6: 384,
    0xA2DC: 494, 0xA3A1: 65, 0xA3A3: 435, 0xA3A5: 69,
    0xA3A6: 70, 0xA3A8: 72, 0xA3A9: 73, 0xA3AB: 411,
    0xA3AD: 412, 0xA3BA: 90, 0xA3BC: 92, 0xA3BD: 416,
    0xA3BE: 94, 0xA3BF: 95, 0xA5D8: 753, 0xA5E1: 754,
    0xA5E2: 755, 0xA5E3: 756,
    **{0xA3B0 + i: 499 + i for i in range(10)},
    **{0xA3C1 + i: 509 + i for i in range(26)},
    **{0xA3E1 + i: 535 + i for i in range(26)},
    **{0xA5B0 + i: 896 + i for i in range(10)},
}
# When gTextState + 0x0C is zero, the digits, L and P use other slots.
KOREAN_DEFAULTS = {**{0xA3B0 + i: 80 + i for i in range(10)}, 0xA3CC: 108, 0xA3D0: 112}


def korean_slot(code: int, alternate: bool) -> int:
    lead, trail = divmod(code, 256)
    if 0x81 <= lead <= 0x87:
        for first, last, start in KOREAN_WIDE_RANGES:
            if first <= code <= last:
                return start + code - first
    if 0xB0 <= lead <= 0xC8 and 0xA1 <= trail <= 0xFE:
        return 959 + (lead - 0xB0) * 94 + trail - 0xA1
    if not alternate and code in KOREAN_DEFAULTS:
        return KOREAN_DEFAULTS[code]
    if code not in KOREAN_SYMBOLS:
        raise ValueError("outside supported Korean double-byte codes")
    return KOREAN_SYMBOLS[code]


def locate(name: str, code: int, *, alternate: bool = False) -> tuple[int, int, int]:
    """Return the zero-based slot and top-left pixel for an encoded game value."""
    font = FONTS[name]
    if alternate and not name.startswith("lc_kor"):
        raise ValueError("alternate selection requires a Korean sheet")
    if name.startswith("lc_latin"):
        if not 0 <= code <= 255:
            raise ValueError("expected a single Latin byte")
        index = code
    elif name.startswith("lc_kor"):
        index = korean_slot(code, alternate)
    elif name.endswith("_s.lzbin"):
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
        "locate", help="find a game code in a Latin, wide or Korean sheet"
    )
    find.add_argument("member", choices=sorted(FONTS))
    find.add_argument(
        "--alternate", action="store_true", help="use alternate Korean digits, L and P"
    )
    find.add_argument(
        "code", type=lambda s: int(s, 0), help="decimal or hexadecimal, e.g. 0x82A0"
    )
    args = parser.parse_args()
    try:
        if args.command == "export":
            export(args.source, args.output)
        elif args.command == "locate":
            index, x, y = locate(args.member, args.code, alternate=args.alternate)
            print(f"slot {index}, x={x}, y={y}")
        else:
            rebuild(args.template, args.png, args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
