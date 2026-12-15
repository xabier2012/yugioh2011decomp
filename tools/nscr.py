#!/usr/bin/env python3
"""Edit BYYP NSCR screen maps as CSV using the companion NCGR and NCLR.

    python tools/nscr.py export extract/eur_pac/Data_arc_pac extract/eur_pac/maps
    python tools/nscr.py export source.lznscr source.lznscr.map.csv
    python tools/nscr.py build source.lznscr source.lznscr.map.csv build/edited.lznscr

See docs/formats/nscr.md for panel order and palette banks.
"""

import argparse
import csv
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

import bgmap
import ncgr
import nclr
from lz import compress, decompress

HEADER = struct.Struct("<4sHHIHH")
SCREEN = struct.Struct("<4sIHHHHI")
START = HEADER.size + SCREEN.size
PANEL = 32


@dataclass(frozen=True)
class Screen(bgmap.CellGrid):
    original: bytes

    def offset(self, index: int) -> int:
        # The wide title screen stores two consecutive 32x24 panels.
        if self.width > PANEL:
            y, x = divmod(index, self.width)
            panel, column = divmod(x, PANEL)
            index = (panel * self.height + y) * PANEL + column
        return super().offset(index)

    def accepts_bank(self, index: int, bank: int) -> bool:
        if super().accepts_bank(index, bank):
            return True
        # mess_w uses bank 3 in twelve cells despite its two-bank NCLR.
        # Preserve these references without allowing new ones elsewhere.
        original = bgmap.ENTRY.unpack_from(self.original, self.offset(index))[0]
        return bank == original >> 12


def layout(data: bytes, graphics: bytes, palette: bytes) -> Screen:
    if len(data) < START:
        raise ValueError("truncated NSCR header")
    magic, bom, version, size, start, blocks = HEADER.unpack_from(data)
    if (magic, bom, version) != (b"RCSN", 0xFEFF, 0x100):
        raise ValueError("unsupported NSCR header")
    if size != len(data) or start != HEADER.size or blocks != 1:
        raise ValueError("invalid NSCR size or block layout")
    tag, length, width, height, color, fmt, count = SCREEN.unpack_from(data, start)
    if tag != b"NRCS" or fmt or color not in (0, 1, 2):
        raise ValueError("unsupported NRCS format")
    if length != len(data) - start or count != len(data) - START:
        raise ValueError("invalid NRCS size")
    if (
        not width
        or not height
        or width % 8
        or height % 8
        or count != width * height // 32
    ):
        raise ValueError("invalid NSCR dimensions")
    if width > 256 and (width, height) != (512, 192):
        raise ValueError("unsupported NSCR panel layout")
    sheet = ncgr.layout(graphics)
    if sheet.depth != (4 if color == 0 else 8):
        raise ValueError("NSCR color mode disagrees with NCGR depth")
    banks = frozenset(bank for bank, _ in nclr.color_offsets(palette))
    if color == 1:
        banks = banks & {0}
    return Screen(START, width // 8, height // 8, sheet.count, banks, data)


def companions(path: Path) -> tuple[bytes, bytes]:
    return path.with_suffix(".lzncgr").read_bytes(), path.with_suffix(
        ".lznclr"
    ).read_bytes()


def rebuild(template: bytes, source: Path, graphics: bytes, palette: bytes) -> bytes:
    try:
        data = decompress(template)
        grid = layout(data, decompress(graphics), decompress(palette))
        with source.open(encoding="utf-8-sig", newline="") as stream:
            raw = bgmap.build_cells(data, stream, grid)
        return compress(raw, template[0])
    except (ValueError, csv.Error) as error:
        raise ValueError(f"{source}: {error}") from error


def export(source: Path, output: Path) -> None:
    tree = source.is_dir()
    tables = {}
    for path in source.rglob("*.lznscr") if tree else [source]:
        if tree and not path.is_file():
            continue
        dest = (
            output / path.relative_to(source).with_suffix(".lznscr.map.csv")
            if tree
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            data = decompress(path.read_bytes())
            graphics, palette = companions(path)
            grid = layout(data, decompress(graphics), decompress(palette))
            tables[dest] = bgmap.export_cells(data, grid)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no NSCR maps in {source}")
    for dest, text in tables.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8", newline="") as stream:
            stream.write(text)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export one map or a directory tree")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    build = commands.add_parser("build", help="recompress an edited NSCR map")
    build.add_argument("template", type=Path)
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    else:
        data = rebuild(
            args.template.read_bytes(), args.source, *companions(args.template)
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"nscr: {error}")
