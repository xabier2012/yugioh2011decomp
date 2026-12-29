"""Prepare the original or triple memory reward badge and two GAME tables for Ninja."""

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
    "e": (("2x", "3x"), ("doubled", "tripled")),
    "s": (("doble", "triple"), ("duplican", "triplican")),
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


def triple_message(language, row):
    record = json.loads(row)
    if record["id"] != MESSAGE:
        raise ValueError(f"expected GAME {MESSAGE}")
    for old, new in WORDS[language]:
        if record["text"].count(old) != 1:
            raise ValueError(f"expected one {old!r} in GAME {MESSAGE} ({language})")
        record["text"] = record["text"].replace(old, new)
    return json.dumps(record, ensure_ascii=False)


def badge_sheet(raw, triple):
    """Map the 32x16 cell to the eight consecutive 8x8 tiles used by --tiles."""
    sheet = ncgr.layout(raw)
    if sheet != ncgr.Sheet(8, 1, 8, 4) or zlib.crc32(raw) != BADGE_CRC:
        raise ValueError("expected the original BYYP memory reward badge")
    pixels = bytearray(ncgr.to_pixels(raw, sheet))
    if triple:
        for y, row in enumerate(THREE):
            offset = (y % 8) * 64 + (y // 8) * 32 + 19
            pixels[offset:offset + 12] = bytes(int(value, 16) for value in row)
    return Image.frombytes("P", sheet.size, bytes(pixels))


def prepare(source, output, triple):
    """Write editable inputs in a new directory without changing the extraction."""
    badge = source / "Concentration" / BADGE
    image = badge_sheet(lz.decompress(badge.read_bytes()), triple)
    image.putpalette(ncgr.preview_palette(badge.with_suffix(".lznclr"), 4))
    tables = {}
    for language in WORDS:
        table = Path(f"game_{language}.jsonl")
        pair = [(source / "bin2" / name).read_bytes() for name in game_text.filenames(table)]
        rows = game_text.export_lines(language, *pair)
        if len(rows) <= MESSAGE:
            raise ValueError(f"{table} has no message {MESSAGE}")
        if triple:
            rows[MESSAGE] = triple_message(language, rows[MESSAGE])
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
    parser.add_argument("--triple", action="store_true", help="use with MEMORY_DOUBLE_FACTOR 3")
    args = parser.parse_args()
    try:
        prepare(args.source, args.output, args.triple)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
