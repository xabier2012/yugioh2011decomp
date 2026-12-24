#!/usr/bin/env python3
"""Edit indexed BYYP NTTX textures as PNGs.

    python tools/nttx.py export extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
    python tools/nttx.py export --blocks extract/eur_pac/maps extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
    python tools/nttx.py export source.lz5tx source.lz5tx.png
    python tools/nttx.py build source.lz5tx source.lz5tx.png build/edited.lz5tx
    python tools/nttx.py preview --rpg-frame build/edited.lz5tx build/frame.png

PNG indices encode the original texels, including alpha for format 1.
Edit colors in the PALT CSV. See docs/formats/ntbg.md for the supported formats.
"""

import argparse
import csv
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

import ncgr
import nclr
import ntbg
import txblocks
from lz import compress, decompress
from PIL import Image

HEADER = struct.Struct("<BBBBHHI")
A3I5 = 1
INDEX4 = 3
INDEX8 = 4
BLOCK4X4 = 5
BITS = {A3I5: 8, INDEX4: 4, INDEX8: 8, BLOCK4X4: 3}


@dataclass(frozen=True)
class Texture:
    mode: int
    size: tuple[int, int]
    start: int
    colors: int


def layout(data: bytes) -> Texture:
    parts = ntbg.blocks(data)
    if b"IMGE" not in parts:
        raise ValueError("expected an NTTX texture")
    pos, length = parts[b"IMGE"]
    if length < HEADER.size:
        raise ValueError("truncated IMGE header")
    mode, sx, sy, _, width, height, count = HEADER.unpack_from(data, pos)
    if mode not in BITS:
        raise ValueError("unsupported IMGE format")
    if sx > 7 or sy > 7 or width != 8 << sx or height != 8 << sy:
        raise ValueError("invalid IMGE dimensions")
    if count != width * height * BITS[mode] // 8 or length != HEADER.size + count:
        raise ValueError("invalid IMGE data size")
    colors = len(ntbg.color_offsets(data))
    if (
        (mode == A3I5 and colors != 32)
        or (mode == INDEX4 and colors > 16)
        or (mode == INDEX8 and colors > 256)
    ):
        raise ValueError("invalid PALT size for IMGE format")
    return Texture(mode, (width, height), pos + HEADER.size, colors)


def check_indices(texture: Texture, pixels: bytes) -> None:
    if texture.mode != A3I5 and max(pixels) >= texture.colors:
        raise ValueError("texel references a missing PALT color")


def to_image(data: bytes) -> Image.Image:
    texture = layout(data)
    if texture.mode == BLOCK4X4:
        image = Image.frombytes("P", texture.size, txblocks.indices(data, texture))
        image.putpalette(bytes(level for level in (0, 85, 170, 255) for _ in range(3)))
        return image
    pixels = data[texture.start :]
    if texture.mode == INDEX4:
        expanded = bytearray(len(pixels) * 2)
        expanded[::2] = pixels.translate(bytes(i & 15 for i in range(256)))
        expanded[1::2] = pixels.translate(bytes(i >> 4 for i in range(256)))
        pixels = bytes(expanded)
    check_indices(texture, pixels)
    image = Image.frombytes("P", texture.size, pixels)
    rgb = ntbg.preview_palette(data)
    if texture.mode == A3I5:
        # Keep the full byte as the PNG index, even for transparent texels.
        rgb *= 8
        image.info["transparency"] = bytes((i >> 5) * 255 // 7 for i in range(256))
    image.putpalette(rgb.ljust(256 * 3, b"\0"))
    return image


def build_pixels(data: bytes, image: Image.Image) -> bytes:
    texture = layout(data)
    pixels = ncgr.indexed_pixels(image, texture.size)
    if texture.mode == BLOCK4X4:
        return txblocks.build_indices(data, texture, pixels)
    check_indices(texture, pixels)
    if texture.mode == INDEX4:
        pixels = bytes(lo | (hi << 4) for lo, hi in zip(pixels[::2], pixels[1::2]))
    return data[: texture.start] + pixels


def block_layout(data: bytes) -> Texture:
    texture = layout(data)
    if texture.mode != BLOCK4X4:
        raise ValueError("expected a 4x4 compressed texture")
    return texture


def rebuild(
    template: bytes,
    source: Path | None,
    palette: Path | None = None,
    blocks: Path | None = None,
) -> bytes:
    data = decompress(template)
    if palette is not None:
        try:
            with palette.open(encoding="utf-8-sig", newline="") as stream:
                data = nclr.build_palette(data, stream)
        except (ValueError, csv.Error) as error:
            raise ValueError(f"{palette}: {error}") from error
    if blocks is not None:
        try:
            with blocks.open(encoding="utf-8-sig", newline="") as stream:
                data = txblocks.build_table(data, block_layout(data), stream)
        except (ValueError, csv.Error) as error:
            raise ValueError(f"{blocks}: {error}") from error
    if source is not None:
        try:
            with Image.open(source, formats=["PNG"]) as image:
                data = build_pixels(data, image)
        except (ValueError, OSError) as error:
            raise ValueError(f"{source}: {error}") from error
    return compress(data, template[0])


def export(source: Path, output: Path, blocks: Path | None = None) -> None:
    tree = source.is_dir()
    files = {}
    tables = {}
    for path in source.rglob("*.lz5tx") if tree else [source]:
        if tree and not path.is_file():
            continue
        try:
            data = decompress(path.read_bytes())
            texture = layout(data)
            if tree and (texture.mode == BLOCK4X4) != (blocks is not None):
                continue
            if blocks is not None:
                table = (
                    blocks / path.relative_to(source).with_suffix(".lz5tx.map.csv")
                    if tree
                    else blocks
                )
                if table.exists() or table.resolve() == output.resolve():
                    raise ValueError(f"refusing to overwrite {table}")
                tables[table] = txblocks.export_csv(data, block_layout(data))
            image = to_image(data)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        dest = (
            output / path.relative_to(source).with_suffix(".lz5tx.png")
            if tree
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        files[dest] = image
    if not files:
        raise ValueError(f"no matching NTTX textures in {source}")
    for table, text in tables.items():
        table.parent.mkdir(parents=True, exist_ok=True)
        with table.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)
    for dest, image in files.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            image.save(stream, format="PNG", bits=8)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="convert indexed NTTX textures to PNG")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    dump.add_argument(
        "--blocks",
        type=Path,
        help="select 4x4 textures and export their block CSVs here",
    )
    preview = commands.add_parser(
        "preview", help="render a 4x4 texture to a separate color PNG"
    )
    preview.add_argument("source", type=Path)
    preview.add_argument("output", type=Path)
    preview.add_argument(
        "--rpg-frame",
        action="store_true",
        help="use the software color blend from RPG card rewards",
    )
    build = commands.add_parser("build", help="recompress an edited texture")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    build.add_argument("--palette", type=Path, help="also apply this PALT color CSV")
    build.add_argument("--blocks", type=Path, help="also apply this 4x4 block CSV")
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output, args.blocks)
    elif args.command == "preview":
        data = decompress(args.source.read_bytes())
        image = txblocks.preview(data, block_layout(data), rpg_frame=args.rpg_frame)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as stream:
            image.save(stream, format="PNG")
    else:
        data = rebuild(
            args.template.read_bytes(), args.source, args.palette, args.blocks
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"nttx: {error}")
