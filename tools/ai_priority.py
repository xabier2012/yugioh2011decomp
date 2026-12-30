"""Find AI rules and preview changes to scan order, target counts or extra priority cards."""

import argparse
import re
from pathlib import Path
from typing import NamedTuple

import card_text
from card_prop import cids_by_index

SOURCE = Path("src/ov005/duel_ai_main_rules.c")
EXTRA = Path("src/ov005/duel_ai_extra_priority_cids.c")
CARDS = Path("extract/eur_pac/Data_arc_pac/bin2")
HEADER = "const DuelAIRule gDuelAIMainRules[] = {"
ROW = re.compile(
    r"\s*\{\s*(0x[0-9A-Fa-f]+),\s*(0x[0-9A-Fa-f]+),\s*(0|[1-9][0-9]*),\s*(\w+)\s*\},\s*(?://.*)?"
)


class Rule(NamedTuple):
    line: int
    cid: int
    callback: str
    param: int


def parse(lines, count=1240):
    """Only accept one complete initializer per line, including its optional comment."""
    start = lines.index(HEADER + "\n") + 1
    end = lines.index("};\n", start)
    # Reordering a conditional row into the original table would disable a different rule.
    # Only the 1,240 unconditional rows participate in this editor.
    if lines[end - 3:end] == [
        "#if AI_PLAY_DD_DESIGNATOR\n",
        "    { 0x16D3, 0xF, 0, func_ov005_023107c1_unk }, // D.D. Designator\n",
        "#endif\n",
    ]:
        end -= 3
    rules = []
    for i in range(start, end):
        match = ROW.fullmatch(lines[i].rstrip("\n"))
        if not match:
            raise ValueError(f"unrecognized rule on line {i + 1}")
        cid, flags, param, callback = match.groups()
        if int(cid, 16) >= 1 << 14 or int(flags, 16) >= 16 or int(param) >= 1 << 14:
            raise ValueError(f"field overflow on line {i + 1}")
        rules.append(Rule(i, int(cid, 16), callback, int(param)))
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


def unique(rules, cid):
    matches = [rule for rule in rules if rule.cid == cid]
    if len(matches) != 1:
        raise ValueError(f"CID {cid:#06x} has {len(matches)} main rules, expected exactly one")
    return matches[0]


def minimum(lines, rules, cid, count):
    """Only the effect-target predicate is known to use this count here."""
    rule = unique(rules, cid)
    if rule.callback != "DuelAI_HasEnoughEffectTargets":
        raise ValueError(f"CID {cid:#06x} does not use the effect-target predicate")
    if not 0 <= count < 1 << 14:
        raise ValueError("the target minimum must be in 0..16383")
    return set_parameter(lines, rule, count)


def effect_mode(lines, rules, cid, mode):
    """Limit edits to the default, its explicit equivalent and the immediate rejection mode."""
    rule = unique(rules, cid)
    if rule.callback != "DuelAI_CheckEffectMode":
        raise ValueError(f"CID {cid:#06x} does not use the effect-mode predicate")
    if mode not in (0, 6, 39):
        raise ValueError("supported effect modes are 0, 6 and 39")
    return set_parameter(lines, rule, mode)


def set_parameter(lines, rule, value):
    line = lines[rule.line]
    start, end = ROW.fullmatch(line.rstrip("\n")).span(3)
    edited = lines.copy()
    edited[rule.line] = line[:start] + str(value) + line[end:]
    return edited


def preferred(lines, rules, first, second):
    if first == second:
        raise ValueError("choose two different cards")
    a, b = unique(rules, first).line, unique(rules, second).line
    edited = lines.copy()
    if a > b:
        edited[a], edited[b] = edited[b], edited[a]
    return edited


def replace_target(lines, old, new, labels):
    """Replace one extra priority CID and preserve the binary search order."""
    header = "const s16 gDuelAIExtraPriorityCids[] = {\n"
    if lines.count(header) != 1:
        raise ValueError("expected one extra priority list")
    start = lines.index(header) + 1
    end = lines.index("};\n", start)
    rows = lines[start:end]
    if len(rows) != 14 or not all(re.fullmatch(r"    0x[0-9A-F]{4},\n", line) for line in rows):
        raise ValueError("expected 14 priority rows in the original format")
    cids = [int(line.strip()[:-1], 16) for line in rows]
    if sorted(set(cids)) != cids:
        raise ValueError("expected unique ascending priority CIDs")
    if old not in cids or new in cids:
        raise ValueError("the list must contain OLD and exclude NEW")
    if not 0 < new < 0x4000 or new not in labels or old not in labels:
        raise ValueError("choose two known card IDs")
    cids[cids.index(old)] = new
    return lines[:start] + [f"    0x{cid:04X},\n" for cid in sorted(cids)] + lines[end:]


def apply_preview(source, raw, newline, edited, preview, write):
    if not write:
        print(f"Would {preview}. Add --write to apply.")
        return
    if raw != source.read_bytes():
        raise ValueError("source changed during preview")
    source.write_bytes("".join(edited).replace("\n", newline).encode())
    print(f"Updated {source}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--find", help="name substring or hexadecimal CID starting with 0x")
    action.add_argument("--prefer", nargs=2, type=lambda s: int(s, 0), metavar=("FIRST", "SECOND"),
                        help="swap two unique rows only if FIRST follows SECOND")
    action.add_argument("--minimum", nargs=2, type=lambda s: int(s, 0), metavar=("CID", "COUNT"),
                        help="set the effect-target minimum for one unique row (0 also requires one)")
    action.add_argument("--effect-mode", nargs=2, type=lambda s: int(s, 0), metavar=("CID", "MODE"),
                        help="set one effect mode to 0 (default), 6 (equivalent) or 39 (reject this rule)")
    action.add_argument("--replace-target", nargs=2, type=lambda s: int(s, 0), metavar=("OLD", "NEW"),
                        help="replace a CID in the shared extra priority list and sort it")
    parser.add_argument("--write", action="store_true", help="apply the preview to the C source")
    parser.add_argument("--language", choices=card_text.LANGUAGES, default="e")
    parser.add_argument("--cards", type=Path, default=CARDS)
    args = parser.parse_args()
    if args.write and args.find is not None:
        parser.error("--write requires --prefer, --minimum, --effect-mode or --replace-target")
    try:
        source = EXTRA if args.replace_target else SOURCE
        raw = source.read_bytes()
        newline = "\r\n" if b"\r\n" in raw else "\n"
        lines = raw.decode("utf8").replace("\r\n", "\n").splitlines(keepends=True)
        if "".join(lines).replace("\n", newline).encode() != raw:
            raise ValueError("mixed line endings")
        labels = names(args.cards, args.language)
        if args.replace_target:
            old, new = args.replace_target
            edited = replace_target(lines, old, new, labels)
            preview = f"replace {labels[old]} ({old:#06x}) with {labels[new]} ({new:#06x}) in the shared priority list"
            apply_preview(source, raw, newline, edited, preview, args.write)
            return
        rules = parse(lines)
        query = (args.find or "").casefold()
        parameter = args.minimum or args.effect_mode
        ids = parameter[:1] if parameter else args.prefer
        if query.startswith("0x"):
            ids = [int(query, 16)]
        for row, rule in enumerate(rules):
            name = labels.get(rule.cid, "")
            if (rule.cid in ids if ids else query in name.casefold()):
                print(f"row {row:4}  line {rule.line + 1:4}  0x{rule.cid:04X}  {rule.callback}  param={rule.param}  {name}")
        if args.prefer or parameter:
            if args.effect_mode:
                edited = effect_mode(lines, rules, *args.effect_mode)
                preview = f"set the effect mode to {args.effect_mode[1]}"
            elif args.minimum:
                edited = minimum(lines, rules, *args.minimum)
                preview = f"set the target minimum to {args.minimum[1]}"
            else:
                edited = preferred(lines, rules, *args.prefer)
                preview = "swap the two rows"
            if edited == lines:
                print("Already at requested setting")
            else:
                apply_preview(source, raw, newline, edited, preview, args.write)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
