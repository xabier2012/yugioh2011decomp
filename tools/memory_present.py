"""Prepare the original, triple or quadruple memory reward badge and two GAME tables for Ninja."""

import argparse
import json
import zlib
from pathlib import Path

import game_text
import lz
import ncgr
from PIL import Image

BADGE = "mg02_x2_2011.lzncgr"
BADGE_CRC = 0xC1A66A72
MESSAGE = 4019
# Replace whole words only in this message. Preserve line breaks and control codes.
WORDS = {
    3: {
        "e": (("2x", "3x"), ("doubled", "tripled")),
        "s": (("doble", "triple"), ("duplican", "triplican")),
    },
    4: {
        "e": (("2x", "4x"), ("doubled", "quadrupled")),
        "s": (("doble", "x4"), ("duplican", "cuadruplican")),
    },
}

# New digit in cell coordinates, x = 19..30. Each hex digit is an NCLR index.
THREE = (
    "000011110000",
    "001155551100",
    "014bffffa310",
    "13efd77efd21",
    "19fb211bff41",
    "15511019ff31",
    "011116cff810",
    "0001afffb310",
    "00017fffed21",
    "00011116ff91",
    "01110011dfe1",
    "15511017fff1",
    "19fc316cff91",
    "13effffffd21",
    "014affffb310",
    "001111111100",
)
FOUR = (
    "000000111100",
    "0000015aa510",
    "000014eff910",
    "00013efff910",
    "0013dfbff910",
    "001aff6ff910",
    "014ff35ff910",
    "19fe215ff910",
    "1efb115ff911",
    "1ffffffffff1",
    "1ffffffffff1",
    "155555aff951",
    "0111115ff911",
    "0000015ff910",
    "0000013bb510",
    "000000111100",
)
DIGITS = {3: THREE, 4: FOUR}


def reward_message(language, row, factor):
    record = json.loads(row)
    if record["id"] != MESSAGE:
        raise ValueError(f"expected GAME {MESSAGE}")
    for old, new in WORDS[factor][language]:
        if record["text"].count(old) != 1:
            raise ValueError(f"expected one {old!r} in GAME {MESSAGE} ({language})")
        record["text"] = record["text"].replace(old, new)
    return json.dumps(record, ensure_ascii=False)


def badge_sheet(raw, factor):
    """Map the 32x16 cell to the eight consecutive 8x8 tiles used by --tiles."""
    sheet = ncgr.layout(raw)
    if sheet != ncgr.Sheet(8, 1, 8, 4) or zlib.crc32(raw) != BADGE_CRC:
        raise ValueError("expected the original BYYP memory reward badge")
    pixels = bytearray(ncgr.to_pixels(raw, sheet))
    if factor != 2:
        for y, row in enumerate(DIGITS[factor]):
            offset = (y % 8) * 64 + (y // 8) * 32 + 19
            pixels[offset:offset + 12] = bytes(int(value, 16) for value in row)
    return Image.frombytes("P", sheet.size, bytes(pixels))


def prepare(source, output, factor):
    """Write editable inputs in a new directory without changing the extraction."""
    badge = source / "Concentration" / BADGE
    image = badge_sheet(lz.decompress(badge.read_bytes()), factor)
    image.putpalette(ncgr.preview_palette(badge.with_suffix(".lznclr"), 4))
    tables = {}
    for language in ("e", "s"):
        table = Path(f"game_{language}.jsonl")
        pair = [(source / "bin2" / name).read_bytes() for name in game_text.filenames(table)]
        rows = game_text.export_lines(language, *pair)
        if len(rows) <= MESSAGE:
            raise ValueError(f"{table} has no message {MESSAGE}")
        if factor != 2:
            rows[MESSAGE] = reward_message(language, rows[MESSAGE], factor)
        game_text.build_files("game", language, *pair, rows)
        tables[table] = "\n".join(rows) + "\n"

    output.mkdir(parents=True, exist_ok=False)
    (output / "text").mkdir()
    for table, content in tables.items():
        (output / "text" / table).write_bytes(content.encode("utf-8"))
    folder = output / "tiles" / "Concentration"
    folder.mkdir(parents=True)
    image.save(folder / (BADGE + ".png"), bits=4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="extracted Data_arc_pac directory")
    parser.add_argument("output", type=Path, help="new directory for --tiles and --game-text")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--factor", type=int, choices=(2, 3, 4), default=2, help="match MEMORY_DOUBLE_FACTOR")
    choice.add_argument("--triple", dest="factor", action="store_const", const=3, help="alias for --factor 3")
    args = parser.parse_args()
    try:
        prepare(args.source, args.output, args.factor)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
