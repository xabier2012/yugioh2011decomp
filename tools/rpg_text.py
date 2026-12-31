#!/usr/bin/env python3
"""Edit paired BYYP RPG message indexes and strings as UTF-8 JSON Lines.

Usage:
    python tools/rpg_text.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_text
    python tools/rpg_text.py build bad01_s.jsonl bad01_idx_s.bin build/messages
"""

import argparse
import csv
import re
import sys
from collections.abc import Iterable
from itertools import pairwise
from pathlib import Path

from message_text import (
    LANGUAGES,
    encode_block,
    export_lines,
    offsets,
    pack_blocks,
    read_blocks,
)

INDEX = "RPG_SCRIPT_MES_IDX"
TEXT = "RPG_SCRIPT_MES_TXT"
BUFFER_SIZE = 0x100
# System IDs passed as names to 0x882 and 0x883 in the BYYP scripts.
# Both handlers use the 31-byte area cleared at 0x02176018 before strcpy.
NAME_SIZE = 31
SYSTEM_NAMES = {
    0, *range(7, 12), *range(15, 35), 40, 41, 43, 46, 47, 56, 57, 58, 62, 67, 68, 69,
    103, 104, 105, 107, 108, 110, 111, 120, 123, 124, 125, 128, 129, 132, 134, 138,
    143, 144, 148, *range(151, 162), *range(163, 172), *range(187, 196),
    *range(201, 228), *range(231, 243), *range(245, 250), 300,
    4011, 4019, *range(5007, 5011), *range(5015, 5022), *range(5023, 5035),
    5040, 5041, 5047, 5056, 5057, 5058, 5062, 5067, 5068, 5069, 5103, 5104, 5105,
    5108, 5110, 5111, 5120, 5128, 5129, 5132, 5134, 5138, 5143, 5144, 5148,
    *range(5151, 5161), 5162, 5201, 5202, 5203, 5205, 5206, 5207,
    5211, *range(5213, 5228), *range(5231, 5243), 5245, 5246, 5248, 5249,
}
# System IDs read into 64-byte slots at 0x0214ECB0 in overlay 37.
SYSTEM_LABELS = (
    573,
    575,
    577,
    579,
    581,
    583,
    585,
    587,
    590,
    592,
    595,
    596,
    597,
    599,
    601,
    603,
    605,
    607,
)

# First free local message IDs in the seven BYYP indexes for each verified group.
EXTRA_START = {"hom01": 149, "crs01": 278, "bik01": 45}
HOME_TABLE = "hom01_extra.csv"


def home_lines(path: Path) -> dict[int, dict[str, bytes]]:
    return extra_lines(path, "hom01")


def extra_lines(path: Path, group: str) -> dict[int, dict[str, bytes]]:
    """Encode plain dialogue with an optional leading speed command per translation."""
    if group not in EXTRA_START:
        raise ValueError(f"unsupported dialogue group {group}")
    if path.name.endswith("_extra.csv") and path.name != f"{group}_extra.csv":
        raise ValueError(f"{path} does not match dialogue group {group}")
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != ["id", *LANGUAGES]:
            raise ValueError(f"expected CSV header id,{','.join(LANGUAGES)}")
        for number, row in enumerate(reader, 2):
            index = EXTRA_START[group] + len(result)
            if len(row) != 1 + len(LANGUAGES) or row[0] != str(index) or index >= 5000:
                raise ValueError(f"{path} line {number}: expected consecutive ID {index} below 5000 and seven texts")
            result[index] = {}
            for lang, text in zip(LANGUAGES, row[1:]):
                try:
                    body = re.sub(r"^\\sp[0-9]{2}", "", text)
                    if not body.strip() or not body.isprintable() or "@" in body or "\\" in body:
                        raise ValueError(r"expected one plain line, optionally starting with \sp and two digits")
                    block = encode_block(lang, text, BUFFER_SIZE)
                    if len(block.rstrip(b"\0")) > BUFFER_SIZE - 2:
                        raise ValueError("leave space for confirmation after the terminator")
                    result[index][lang] = block
                except ValueError as error:
                    raise ValueError(f"{path} line {number}, language {lang}: {error}") from error
    return result


def filenames(source: Path) -> tuple[str, str, str]:
    match = re.fullmatch(r"([a-z0-9]+)_([a-z])\.jsonl", source.name)
    if not match or match[2] not in LANGUAGES:
        raise ValueError(f"expected <group>_<language>.jsonl, got {source}")
    group, lang = match.groups()
    return f"{group}_idx_{lang}.bin", f"{group}_txt_{lang}.bin", lang


def caption_glyph(text, offset, language):
    """Return the rendered bytes and the number of source bytes consumed."""
    byte = text[offset]
    width = 2 if language != 1 and byte >= 128 else 1
    glyph = text[offset:offset + width]
    if len(glyph) != width:
        raise ValueError(f"truncated dae05 caption glyph at {offset:#x}")
    if language == 6 and width == 1 and (glyph.isalnum() or glyph == b"-"):
        # The Korean path uses the Shift-JIS full-width Latin repertoire.
        glyph = chr(byte + 0xFEE0).encode("cp932")
    elif language == 1:
        glyph = {0xB7: b"\x95", 0xBC: b"\x8c", 0xBD: b"\x9c"}.get(byte, glyph)
    return glyph, width


def caption_steps(lang, text, **options):
    """Predict the body cursor, column, line, ink and glyph at each update."""
    for frame in caption_frames(lang, text, **options):
        yield frame[:5]


def caption_frames(lang, text, **options):
    """Include the second cursor for inserted names, numbers and system strings."""
    for frame in caption_updates(lang, text, **options):
        yield frame[:6]


def caption_number(value):
    """The four-digit formatter skips every leading zero, even for zero itself."""
    if type(value) is not int or not -1 <= value <= 9999:
        raise ValueError("expected a caption number from 0 to 9999 or the -1 sentinel")
    return str(value).encode("ascii") if value > 0 else b""


def caption_speed(text: bytes) -> int | None:
    """Read the optional five-byte speed prefix without scanning inside wide glyphs."""
    if text.startswith(b"\\sp"):
        if len(text) < 5 or not text[3:5].isdigit():
            raise ValueError("expected two ASCII digits after the speed command")
        return int(text[3:5])
    return None


def caption_updates(lang, text, *, profile=0, controls=None, player=None, system=None, card=None, number=None,
                    wait_cap=0):
    """Include remaining wait ticks after each update, or None outside a wait."""
    pos = 5 if caption_speed(text) is not None else 0
    column = line = 0
    color = 15
    visible = True
    language = original = {"j": 0, "k": 6}.get(lang, 1)
    # A hidden terminator returned by an @ control makes the loop read the
    # next zero from the cleared buffer. Retain the actual cursor in that case.
    data = text + b"\0\0"
    while True:
        byte = data[pos]
        pos += 1
        if byte in (0, 10):
            visible = True
        elif byte == ord("@"):
            tag = data[pos]
            if tag in b"MF":
                visible = tag == (ord("F") if profile else ord("M"))
            elif tag in b"O0":
                visible = True
                language = original
            elif tag in b"JE":
                language = int(tag == ord("E"))
            else:
                raise ValueError(f"unsupported dae05 caption control at {pos - 1:#x} in {lang}")
            # 0x021751FC consumes and returns the following byte. This byte
            # bypasses the caller's LF, NUL and @ tests even if it is hidden.
            byte = data[pos + 1]
            pos += 2
            if controls is not None:
                controls.append((pos, tag, byte, int(visible), language))
        if byte == 13:
            if data[pos] != 10:
                raise ValueError(f"unsupported dae05 caption CR at {pos - 1:#x} in {lang}")
            # CR skips one byte. When visible, the draw call uses cursor - 1.
            pos += 1
        if not visible:
            continue
        if not byte:
            yield pos, column, line, color, None, None, None
            return
        if byte == 10 or (byte == ord("\\") and data[pos] == ord("n")):
            pos += int(byte == ord("\\"))
            column = 40
            glyph = None
        elif byte == ord("\\"):
            command = data[pos:pos + 2]
            if command == b"wa" and data[pos + 2:pos + 5].isdigit():
                ticks = int(data[pos + 2:pos + 5])
                if wait_cap:
                    ticks = min(ticks, wait_cap)
                pos += 5
                # The recursive update already consumes the first tick.
                for remaining in reversed(range(ticks)):
                    yield pos, column, line, color, None, None, remaining
                continue
            is_name = data[pos:pos + 6] == b"Na0001"
            if is_name or (command in (b"It", b"Nd", b"Ig") and data[pos + 2:pos + 4].isdigit()):
                if is_name:
                    if player is None:
                        raise ValueError("player name required for dae05 caption expansion")
                    name_lang, insert = player
                    if name_lang not in LANGUAGES or not insert or b"\0" in insert:
                        raise ValueError("invalid dae05 player name")
                    pos += 6
                    # The @J or @E prefix consumes the first byte of the name.
                    language = int(name_lang != "j")
                    if controls is not None:
                        controls.append((3, ord("E" if language else "J"), insert[0], 1, language))
                elif command == b"Ig":
                    insert = caption_number(number)
                    pos += 4
                else:
                    # The script chooses the entry. The two digits do not select it.
                    label, insert = ("card name", card) if command == b"Nd" else ("system string", system)
                    if insert is None:
                        raise ValueError(f"selected {label} required for caption expansion")
                    if len(insert) >= BUFFER_SIZE or b"\0" in insert:
                        raise ValueError(f"invalid {label} for caption expansion")
                    pos += 4
                prefix = 2 if is_name else 0
                offset = 0
                while offset < len(insert):
                    if insert[offset] == ord("@"):
                        raise ValueError("unsupported control in caption expansion")
                    glyph, width = caption_glyph(insert, offset, language)
                    offset += width
                    column += len(glyph)
                    if column >= 40:
                        column = 0
                        line += 1
                    yield pos, column, line, color, glyph, prefix + offset, None
                    if line == 3:
                        # Confirmation resumes the body and discards any remaining insert.
                        if pos == len(text):
                            return
                        line = 0
                        break
                else:
                    end = len(insert) + 1
                    if is_name:
                        language = original
                        end += 4  # prefix and @O
                        if controls is not None:
                            controls.append((end, ord("O"), 0, 1, language))
                    yield pos, column, line, color, None, end, None
                continue
            if command != b"co" or not data[pos + 2:pos + 4].isdigit():
                raise ValueError(f"unsupported dae05 caption control at {pos - 1:#x} in {lang}")
            color = int(data[pos + 2:pos + 4])
            pos += 4
            continue
        else:
            glyph, width = caption_glyph(text, pos - 1, language)
            pos += width - 1
            column += len(glyph)
        if column >= 40:
            column = 0
            line += 1
        yield pos, column, line, color, glyph, None, None
        if line == 3:
            # At a page break the button handler only peeks at the
            # next byte. An exact fit leaves the terminator unread.
            if pos == len(text):
                return
            line = 0


def check_caption_end(language: str, block: bytes) -> None:
    """Check the extra byte read on confirmation of dae05 system message 451."""
    text = block.rstrip(b"\0")
    # A final @ control can consume the terminator while hidden. A lone
    # trailing @ can also consume the byte following the terminator.
    size = len(text)
    if size < BUFFER_SIZE - 3:
        return
    if size == BUFFER_SIZE - 3 and not text.endswith(b"@"):
        return
    if size == BUFFER_SIZE - 2 and b"@" not in text[-2:] and not text.endswith(b"\r"):
        return
    for profile in (0, 1):
        try:
            steps = caption_steps(language, text, profile=profile)
            if all(pos < BUFFER_SIZE for pos, *_ in steps):
                continue
        except ValueError as exc:
            raise ValueError(f"{language}, system message 451: {exc}. Leave room before byte 254") from exc
        raise ValueError(
            f"{language}, system message 451: confirmation for profile {profile} reads past byte 255. "
            "Use at most 254 encoded bytes with a visible terminator or end on a full page"
        )


def build_files(
    language: str, template: bytes, lines: Iterable[str], *, system: bool = False,
    offer: tuple[str, int] | None = None,
) -> tuple[bytes, bytes]:
    # The ordinary reader clears 256 bytes. Some system strings already
    # exceed that size, so preserve those slots without permitting growth.
    sizes = [b - a for a, b in pairwise(offsets(template))]
    limits = [max(BUFFER_SIZE, size) for size in sizes]
    if system:
        for i in SYSTEM_LABELS:
            if i < len(limits):
                limits[i] = 64
    blocks = read_blocks(language, lines, limits, "RPG")
    if system:
        if len(blocks) > 451:
            check_caption_end(language, blocks[451])
        for i in sorted(SYSTEM_NAMES):
            if i >= len(blocks):
                break
            # Two debug_map_o calls already copy long strings in six languages.
            # Preserve their original storage budget but allow no larger block.
            limit = max(NAME_SIZE, sizes[i]) if i in (4011, 4019) else NAME_SIZE
            if len(blocks[i].rstrip(b"\0")) + 1 > limit:
                raise ValueError(f"{language}, system name {i} exceeds {limit - 1} encoded bytes")
    if offer is not None:
        import rpg_price

        group, amount = offer
        rpg_price.set_quote(blocks, group, language, amount, BUFFER_SIZE)
    return pack_blocks(blocks)


def export(source: Path, output: Path, language: str | None = None, *, group: str | None = None) -> None:
    tables = {}
    pattern = f"*_idx_{language or '?'}.bin"
    for path in sorted((source / INDEX).glob(pattern)):
        if group is not None and path.name.partition("_idx_")[0] != group:
            continue
        dest = output / path.with_suffix(".jsonl").name.replace("_idx_", "_")
        idx, txt, lang = filenames(dest)
        if path.name != idx or dest in tables:
            raise ValueError(f"unexpected RPG index name {path}")
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = export_lines(
                lang, path.read_bytes(), (source / TEXT / txt).read_bytes()
            )
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no matching RPG indexes in {source / INDEX}")
    output.mkdir(parents=True, exist_ok=True)
    for dest, lines in tables.items():
        with dest.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write("\n".join(lines) + "\n")


def build(source: Path, template: Path, output: Path, *, extra: Path | None = None,
          price: Path | None = None) -> None:
    idx, txt, lang = filenames(source)
    if template.name != idx:
        raise ValueError(f"expected template {idx} for {source}")
    paths = [output / idx, output / txt]
    for path in paths:
        if path.exists() and any(path.samefile(p) for p in (source, template, extra, price) if p is not None):
            raise ValueError(f"output would overwrite an input: {path}")
    try:
        offer = None
        if price is not None:
            import rpg_price

            group = idx.split("_")[0]
            amount = rpg_price.read_price(price, group)
            if amount is not None:
                offer = group, amount
        with source.open(encoding="utf-8-sig") as stream:
            files = build_files(
                lang, template.read_bytes(), stream, system=idx.startswith("system_"), offer=offer
            )
        if extra is not None:
            index, data = files
            group = idx.split("_")[0]
            if group not in EXTRA_START or len(offsets(index)) != EXTRA_START[group] + 1:
                raise ValueError(f"extra dialogue requires the original {group} index")
            extended = bytearray(index)
            body = bytearray(data)
            for row in extra_lines(extra, group).values():
                body.extend(row[lang])
                extended.extend(len(body).to_bytes(4, "little"))
            files = bytes(extended), bytes(body)
    except ValueError as error:
        raise ValueError(f"{source}: {error}") from error
    output.mkdir(parents=True, exist_ok=True)
    for path, data in zip(paths, files):
        path.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="create one JSON Lines file per pair")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    dump.add_argument("--language", choices=LANGUAGES)
    dump.add_argument("--group", help="export only this dialogue group, for example hom01")
    writer = commands.add_parser("build", help="rebuild one index and text pair")
    writer.add_argument("source", type=Path)
    writer.add_argument("template", type=Path)
    writer.add_argument("output", type=Path)
    writer.add_argument("--price", type=Path, help="price.csv shared with the offer script")
    writer.add_argument("--extra-lines", "--home-lines", type=Path, help="append localized lines to a supported story group")
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output, args.language, group=args.group)
    else:
        build(args.source, args.template, args.output, extra=args.extra_lines, price=args.price)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"rpg_text: {error}")
