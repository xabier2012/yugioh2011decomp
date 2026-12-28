"""Find main AI rules by card name or CID and preview a change in scan order."""

import argparse
import re
from pathlib import Path
from typing import NamedTuple

import card_text
from card_prop import cids_by_index

SOURCE = Path("src/ov005/duel_ai_main_rules.c")
CARDS = Path("extract/eur_pac/Data_arc_pac/bin2")
HEADER = "const DuelAIRule gDuelAIMainRules[] = {"
ROW = re.compile(
    r"\s*\{\s*(0x[0-9A-Fa-f]+),\s*(0x[0-9A-Fa-f]+),\s*(\d+),\s*(\w+)\s*\},\s*(?://.*)?"
)


class Rule(NamedTuple):
    line: int
    cid: int
    callback: str


def parse(lines, count=1240):
    """Only accept one complete initializer per line, including its optional comment."""
    start = lines.index(HEADER + "\n") + 1
    end = lines.index("};\n", start)
    rules = []
    for i in range(start, end):
        match = ROW.fullmatch(lines[i].rstrip("\n"))
        if not match:
            raise ValueError(f"unrecognized rule on line {i + 1}")
        cid, flags, param, callback = match.groups()
        if int(cid, 16) >= 1 << 14 or int(flags, 16) >= 16 or int(param) >= 1 << 14:
            raise ValueError(f"field overflow on line {i + 1}")
        rules.append(Rule(i, int(cid, 16), callback))
    if len(rules) != count:
        raise ValueError(f"expected {count} main rules, found {len(rules)}")
    return rules


def names(folder, language):
    ids = cids_by_index((folder / "card_intid.bin").read_bytes())
    index, text, _ = card_text.filenames(language)
    offsets = (folder / index).read_bytes()
    blob = (folder / text).read_bytes()
    result = {}
    for i, cid in enumerate(ids):
        if cid:
            start, _ = card_text.INDEX.unpack_from(offsets, i * 8)
            end, _ = card_text.INDEX.unpack_from(offsets, (i + 1) * 8)
            result[cid] = card_text.read_string(blob, start, end, language, card_text.NAME_BUFFER)
    return result


def preferred(lines, rules, first, second):
    if first == second:
        raise ValueError("choose two different cards")
    positions = []
    for cid in (first, second):
        matches = [rule.line for rule in rules if rule.cid == cid]
        if len(matches) != 1:
            raise ValueError(f"CID {cid:#06x} has {len(matches)} main rules, expected exactly one")
        positions.append(matches[0])
    a, b = positions
    edited = lines.copy()
    if a > b:
        edited[a], edited[b] = edited[b], edited[a]
    return edited


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--find", help="name substring or hexadecimal CID starting with 0x")
    action.add_argument("--prefer", nargs=2, type=lambda s: int(s, 0), metavar=("FIRST", "SECOND"),
                        help="swap two unique rows only if FIRST follows SECOND")
    parser.add_argument("--write", action="store_true", help="apply the preview to the C source")
    parser.add_argument("--language", choices=card_text.LANGUAGES, default="e")
    parser.add_argument("--cards", type=Path, default=CARDS)
    args = parser.parse_args()
    if args.write and not args.prefer:
        parser.error("--write requires --prefer")
    try:
        raw = SOURCE.read_bytes()
        newline = "\r\n" if b"\r\n" in raw else "\n"
        lines = raw.decode("utf8").replace("\r\n", "\n").splitlines(keepends=True)
        if "".join(lines).replace("\n", newline).encode() != raw:
            raise ValueError("mixed line endings")
        rules = parse(lines)
        labels = names(args.cards, args.language)
        query = (args.find or "").casefold()
        ids = args.prefer
        if query.startswith("0x"):
            ids = [int(query, 16)]
        for row, rule in enumerate(rules):
            name = labels.get(rule.cid, "")
            if (rule.cid in ids if ids else query in name.casefold()):
                print(f"row {row:4}  line {rule.line + 1:4}  0x{rule.cid:04X}  {rule.callback}  {name}")
        if args.prefer:
            edited = preferred(lines, rules, *args.prefer)
            if edited == lines:
                print("Already in requested order")
            elif args.write:
                if raw != SOURCE.read_bytes():
                    raise ValueError("source changed during preview")
                SOURCE.write_bytes("".join(edited).replace("\n", newline).encode())
                print(f"Updated {SOURCE}")
            else:
                print("Would swap the two rows. Add --write to apply.")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
