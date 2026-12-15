#!/usr/bin/env python3
"""Export, locate and rebuild the 12-pixel font in BYYP's RPG.pac."""

import argparse
from functools import cache
from pathlib import Path

import lcfont
import lz
from PIL import Image

ARCHIVE = "Data_arc_pac/RPG.pac"
MEMBER = "font12.lzchar"
COUNT = 3563
SIDE = 12
STRIDE = SIDE * SIDE // 8
COLUMNS = 16
SIZE = (COLUMNS * SIDE, (COUNT + COLUMNS - 1) // COLUMNS * SIDE)


@cache
def codes() -> tuple[int, ...]:
    """Reproduce overlay 31's sorted table, excluding duplicate CP932 encodings."""
    values = []
    for code in range(0x8140, 0x9873):
        pair = code.to_bytes(2, "big")
        try:
            char = pair.decode("cp932")
        except UnicodeDecodeError:
            continue
        if len(char) == 1 and char.encode("cp932") == pair:
            values.append(code)
    if len(values) != COUNT:
        raise ValueError(f"expected {COUNT} RPG font codes, got {len(values)}")
    return tuple(values)


def locate(code: int) -> tuple[int, int, int]:
    try:
        index = codes().index(code)
    except ValueError as error:
        raise ValueError(f"no RPG glyph for {code:#x}") from error
    return index, index % COLUMNS * SIDE, index // COLUMNS * SIDE


def validate(raw: bytes) -> None:
    if len(raw) != COUNT * STRIDE:
        raise ValueError(f"expected {COUNT * STRIDE} decoded bytes, got {len(raw)}")


def scanlines():
    """Pair a row of a packed glyph with its horizontal span on the sheet."""
    for index in range(COUNT):
        left = index % COLUMNS * SIDE
        top = index // COLUMNS * SIDE
        for line in range(SIDE):
            src = (index * SIDE + line) * SIDE
            dst = (top + line) * SIZE[0] + left
            yield slice(src, src + SIDE), slice(dst, dst + SIDE)


def sheet(raw: bytes) -> Image.Image:
    validate(raw)
    # Treat a glyph as a single 144-bit row to avoid padding its 12-bit lines.
    bits = Image.frombytes("1", (SIDE * SIDE, COUNT), raw, "raw", "1;R")
    src = bits.convert("L").tobytes()
    pixels = bytearray(SIZE[0] * SIZE[1])
    for glyph_row, sheet_row in scanlines():
        pixels[sheet_row] = src[glyph_row]
    return Image.frombytes("L", SIZE, bytes(pixels)).convert(
        "1", dither=Image.Dither.NONE
    )


def glyphs(image: Image.Image) -> bytes:
    image = lcfont.monochrome(image, SIZE)
    if image.crop((COUNT % COLUMNS * SIDE, SIZE[1] - SIDE, *SIZE)).getbbox():
        raise ValueError("unused cells at the end of the sheet must stay black")
    pixels = image.convert("L").tobytes()
    raw = bytearray(COUNT * SIDE * SIDE)
    for glyph_row, sheet_row in scanlines():
        raw[glyph_row] = pixels[sheet_row]
    bits = Image.frombytes("L", (SIDE * SIDE, COUNT), bytes(raw))
    return bits.convert("1", dither=Image.Dither.NONE).tobytes("raw", "1;R")


def decode(source: Path) -> bytes:
    blob = source.read_bytes()
    if not blob or blob[0] != lz.LZ11:
        raise ValueError("expected an LZ11 RPG font")
    raw = lz.decompress(blob)
    validate(raw)
    return raw


def export(source: Path, output: Path) -> None:
    image = sheet(decode(source))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        image.save(stream, format="PNG")


def rebuild(template: Path, png: Path, output: Path) -> None:
    if output.exists() and (output.samefile(template) or output.samefile(png)):
        raise ValueError("choose a separate output file")
    decode(template)
    with Image.open(png, formats=["PNG"]) as image:
        if getattr(image, "is_animated", False):
            raise ValueError("expected a single PNG frame")
        raw = glyphs(image)
    data = lz.compress(raw, lz.LZ11)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export font12.lzchar to a new PNG")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="rebuild font12.lzchar from a PNG")
    build.add_argument("template", type=Path)
    build.add_argument("png", type=Path)
    build.add_argument("output", type=Path)
    find = commands.add_parser("locate", help="find a two-byte code in the sheet")
    find.add_argument("code", type=lambda s: int(s, 0), help="e.g. 0x82A0")
    args = parser.parse_args()
    try:
        if args.command == "export":
            export(args.source, args.output)
        elif args.command == "locate":
            index, x, y = locate(args.code)
            print(f"slot {index}, x={x}, y={y}")
        else:
            rebuild(args.template, args.png, args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
