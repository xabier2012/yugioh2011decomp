#!/usr/bin/env python3
"""Edit BYYP text duel questions as UTF-8 and binary puzzles as JSON.

    python tools/ydq.py export extract/eur_pac/Data_arc_pac extract/eur_pac/questions
    python tools/ydq.py export --binary extract/eur_pac/Data_arc_pac extract/eur_pac/questions
    python tools/ydq.py export field.lzydq field.lzydq.txt
    python tools/ydq.py build field.lzydq field.lzydq.txt card_intid.bin build/field.lzydq

See docs/formats/ydq.md. Binary YQ puzzles use a separate layout.
"""

import argparse
import re
import sys
from pathlib import Path

import yq
from card_prop import cids_by_index
from lz import compress, decompress

HEADER = "[DUEL QUESTION]"
END = "[END]"
LINE_LIMIT = 255
SUFFIXES = (".lzydq", ".ydq")
PHASES = {"Draw", "DRAW", "Standby", "Main", "MAIN1", "Battle", "End"}
CARD = re.compile(
    r"(?:CardIn(?:Hand|Deck|Fusion|Grave|Exclude|Game)[0-3]_[0-9]{3}|EquipAct[0-9]{3}_SrcCardID)"
)
COUNT = re.compile(r"CardIn(?:Hand|Deck|Fusion|Grave|Exclude)[0-3]")


def decode(template: bytes, compressed: bool) -> str:
    data = decompress(template) if compressed else template
    if data.startswith(b"YQ"):
        raise ValueError("binary YQ puzzle, expected a text question")
    text = data.decode("cp932")
    if not text.startswith(HEADER + "\r\n") or not text.endswith(END + "\r\n"):
        raise ValueError("invalid duel question header or end marker")
    if text.encode("cp932") != data:
        raise ValueError("ambiguous CP932 encoding in template")
    return text.replace("\r\n", "\n")


def validate(key: str, value: str, original: str, cids: set[int]) -> None:
    if key == "Phase":
        if value not in PHASES:
            raise ValueError("unsupported phase")
        return
    if key.endswith("_Type"):
        if value not in {"ONLYFACE", "ONLYINTURN"}:
            raise ValueError("unsupported equipment type")
        return
    if key == "LimitTurn" and value == "-1":
        return
    if not re.fullmatch(r"[0-9]+", value):
        raise ValueError("expected a decimal integer")
    number = int(value)
    if CARD.fullmatch(key):
        if number not in cids:
            raise ValueError(f"unknown card ID {number}")
    elif COUNT.fullmatch(key):
        # Several stock counts disagree with the following indexed lines.
        if value != original:
            raise ValueError("keep the original list count")
    elif key.startswith("PlayerLP") or key in ("Turn", "LimitTurn"):
        if not 1 <= number <= 65535:
            raise ValueError("expected a value from 1 to 65535")
    elif key.endswith(("_Face", "_Turn", "_DstPlayer")):
        if number not in (0, 1):
            raise ValueError("expected 0 or 1")
    elif key.endswith("_DstLocate"):
        if not 0 <= number <= 11:
            raise ValueError("invalid destination location")
    elif key.endswith("_Param"):
        if number > 65535:
            raise ValueError("invalid parameter")
    else:
        raise ValueError(f"unsupported field {key}")


def build_text(original: str, edited: str, cids: set[int]) -> bytes:
    """Check fields in file order. The reader uses fixed character positions."""
    expected = original.removesuffix("\n").split("\n")
    lines = edited.replace("\r\n", "\n").removesuffix("\n").split("\n")
    if len(lines) != len(expected):
        raise ValueError("keep the original line count")
    data = bytearray()
    for line_no, (before, line) in enumerate(zip(expected, lines, strict=True), 1):
        try:
            if "\0" in line or "\r" in line:
                raise ValueError("unexpected control character")
            encoded = (line + "\r\n").encode("cp932")
            if len(encoded) >= LINE_LIMIT:
                raise ValueError("line too long for the game reader")
            if encoded.decode("cp932") != line + "\r\n":
                raise ValueError("ambiguous CP932 text")
            if before.startswith("["):
                if line != before:
                    raise ValueError(f"expected {before}")
            else:
                key, _, old = before.partition("=")
                if not line.startswith(key + "="):
                    raise ValueError(f"expected {key}=")
                value, sep, comment = line[len(key) + 1 :].partition("\t//")
                if sep and (
                    not CARD.fullmatch(key)
                    or (comment and not comment.startswith("\t"))
                ):
                    raise ValueError("invalid card comment")
                validate(key, value, old.partition("\t//")[0], cids)
            data.extend(encoded)
        except ValueError as error:
            raise ValueError(f"line {line_no}: {error}") from error
    return bytes(data)


def export(source: Path, output: Path, *, binary: bool = False) -> None:
    tree = source.is_dir()
    tables = {}
    for path in source.rglob("*ydq") if tree else [source]:
        if tree and (not path.is_file() or path.suffix not in SUFFIXES):
            continue
        template = path.read_bytes()
        if tree and template.startswith(b"YQ") != binary:
            continue
        suffix = ".json" if binary else ".txt"
        dest = (
            output / path.relative_to(source).with_suffix(path.suffix + suffix)
            if tree
            else output
        )
        if dest.exists():
            raise ValueError(f"refusing to overwrite {dest}")
        try:
            tables[dest] = (
                yq.export_json(template)
                if binary
                else decode(template, path.suffix == ".lzydq")
            )
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    if not tables:
        raise ValueError(f"no matching duel questions in {source}")
    for dest, text in tables.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)


def build(template: Path, source: Path, ids: Path, output: Path) -> None:
    if output.exists() and any(
        output.samefile(path) for path in (template, source, ids)
    ):
        raise ValueError("output would overwrite an input")
    cids = set(cids_by_index(ids.read_bytes())) - {0}
    blob = template.read_bytes()
    compressed = template.suffix == ".lzydq"
    try:
        edited = source.read_bytes().decode("utf-8-sig")
        if blob.startswith(b"YQ"):
            data = yq.build_json(edited, cids)
        else:
            data = build_text(decode(blob, compressed), edited, cids)
    except ValueError as error:
        raise ValueError(f"{source}: {error}") from error
    if compressed:
        data = compress(data, blob[0])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="export one question or a directory tree")
    dump.add_argument(
        "--binary", action="store_true", help="select binary YQ puzzles and write JSON"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    writer = commands.add_parser(
        "build", help="build one question with its original compression"
    )
    writer.add_argument("template", type=Path)
    writer.add_argument("source", type=Path)
    writer.add_argument("ids", type=Path)
    writer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output, binary=args.binary)
    else:
        build(args.template, args.source, args.ids, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"ydq: {error}")
