#!/usr/bin/env python3
"""Rename a function, a variable, a type or a source file everywhere it is written down.

A name lives in several places at once: `config/<version>/arm9/**/symbols.txt` (the record of
every symbol), the sources and headers that use it, the docs that mention it, and, for a file,
`delinks.txt`. This tool changes all of them in one go, so that naming something costs one
command.

    python tools/rename_symbol.py OLD NEW            # one name
    python tools/rename_symbol.py --map renames.txt  # many: one "OLD NEW" pair per line
    python tools/rename_symbol.py -n ...             # dry run: report, write nothing

What OLD can be:

  * a symbol of `symbols.txt` (`func_02029e1c`, `data_02121a5c`): its line is renamed, and so is
    every use of the name in the text files below;
  * any other identifier (`UnkStruct_02121a5c`, a macro): only the text files change;
  * a file path relative to the repository (`src/main/func_02029744.c`): the file is moved (with
    `git mv` when it is tracked), its `delinks.txt` entry is renamed, and mentions of the path
    or of the bare file name are rewritten. A function keeps its name when its file is renamed,
    and the other way round: they are separate renames.

Text files: everything under `src/`, `include/`, `libs/` and `docs/`, plus the Markdown files at
the root. `--also PATH` adds a file or a directory (for example private notes kept outside the
repository). Names are matched as whole identifiers.

Two kinds of line are never rewritten, because the old name is there on purpose:

  * a line that records a `tools/dsd_fix.py` command in `docs/dsd_fixes.md`: it has to keep the
    names the symbols had when the command was run, which are the ones a fresh `dsd init` gives
    them;
  * a line of a Markdown file that shows a `tools/rename_symbol.py` command: an example such as
    `rename_symbol.py func_02029e9c Card_GetCid` would otherwise end up renaming a name to itself.

Renaming a function also renames the function-local statics that carry its name in their
mangled symbol (`_ZZ13func_02018108iE4path` became `_ZZ20DeckList_GetFilePathiE4path`); the compiled
object must agree with `symbols.txt`, and `dsd check symbols` fails otherwise.

The tool refuses to go on when NEW is not a valid identifier, when it is already a symbol or is
already used in the code (two things would silently become one; `--force` skips the code part
of that check), or when OLD is not found anywhere.

Afterwards: `python tools/configure.py eur` if a file was renamed, then `ninja sha1`,
`ninja check` and `ninja report`. Renames never change the generated code.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_SUFFIXES = {".c", ".cpp", ".h", ".hpp", ".inc", ".s"}
TEXT_SUFFIXES = SOURCE_SUFFIXES | {".md", ".txt"}
TEXT_DIRS = ["src", "include", "libs", "docs"]
IDENT = r"[A-Za-z0-9_]"
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
# A name followed by a source extension is a file name, not a use of the symbol.
NOT_A_FILE_NAME = r"(?!\.(?:c|cpp|h|hpp|inc|s)(?!" + IDENT + "))"
# Lines that keep an old name on purpose (see the docstring).
RECORDED_FIXES = "docs/dsd_fixes.md"


def is_frozen(path, line):
    """Whether `line` of the text file `path` must be left as it is."""
    if path.suffix == ".md" and "tools/rename_symbol.py" in line:
        return True
    return path == ROOT / RECORDED_FIXES and "tools/dsd_fix.py" in line


def fail(message):
    sys.exit(f"error: {message}")


def read_text(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def is_path(name):
    return "/" in name or "\\" in name or Path(name).suffix in SOURCE_SUFFIXES


def read_pairs(args):
    """The (old, new) pairs asked for, in order."""
    pairs = []
    if args.map:
        for number, line in enumerate(read_text(args.map).splitlines(), 1):
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            fields = line.split()
            if len(fields) != 2:
                fail(f"{args.map}:{number}: expected 'OLD NEW', got {line!r}")
            pairs.append(tuple(fields))
    if args.names:
        if len(args.names) != 2:
            fail("give OLD and NEW, or --map FILE")
        pairs.append(tuple(args.names))
    if not pairs:
        fail("nothing to rename: give OLD and NEW, or --map FILE")
    pairs = [(old, new) for old, new in pairs if old != new]
    olds = [old for old, _ in pairs]
    news = [new for _, new in pairs]
    for name in set(olds):
        if olds.count(name) > 1:
            fail(f"{name} is renamed twice")
    for name in set(news):
        if news.count(name) > 1:
            fail(f"two names would become {name}")
        if name in olds:
            fail(f"{name} is both an old and a new name; do chained renames in separate runs")
    return pairs


def load_symbols(config_dir):
    """symbols.txt files as {path: lines}, and {name: [(path, line index)]}."""
    files = {}
    index = {}
    for path in sorted(config_dir.rglob("symbols.txt")):
        lines = read_text(path).split("\n")
        files[path] = lines
        for i, line in enumerate(lines):
            name = line.split(" ", 1)[0]
            if name:
                index.setdefault(name, []).append((path, i))
    return files, index


def mangled_renames(old, new, index):
    """Renames of the mangled symbols that embed `old` as a length-prefixed name."""
    piece = re.compile(r"(?<![0-9])" + re.escape(f"{len(old)}{old}"))
    derived = []
    for name in index:
        if name.startswith("_Z") and piece.search(name):
            derived.append((name, piece.sub(f"{len(new)}{new}", name)))
    return derived


def text_files(extra):
    paths = []
    for directory in TEXT_DIRS:
        base = ROOT / directory
        if base.is_dir():
            paths += [p for p in base.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES]
    paths += [p for p in ROOT.glob("*.md") if p.is_file()]
    for item in extra:
        item = Path(item).resolve()
        if item.is_dir():
            paths += [p for p in item.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES]
        elif item.is_file():
            paths.append(item)
        else:
            fail(f"--also {item}: no such file or directory")
    return sorted(set(paths))


def build_pattern(ident_map, literal_map):
    """One regex for every rename. Longer alternatives first, so that a struct name wins over a
    shorter name it starts with and a full path wins over its file name."""
    parts = []
    if literal_map:
        alternatives = sorted(literal_map, key=len, reverse=True)
        parts.append("(?:" + "|".join(re.escape(a) for a in alternatives) + ")")
    if ident_map:
        alternatives = sorted(ident_map, key=len, reverse=True)
        parts.append("(?:" + "|".join(re.escape(a) for a in alternatives) + ")" + NOT_A_FILE_NAME)
    return re.compile(f"(?<!{IDENT})(?:" + "|".join(parts) + f")(?!{IDENT})")


def is_tracked(path):
    result = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)], cwd=ROOT,
                            capture_output=True, text=True)
    return result.returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("names", nargs="*", metavar="NAME", help="OLD NEW")
    parser.add_argument("--map", help="file with one 'OLD NEW' pair per line ('#' starts a comment)")
    parser.add_argument("--version", default="eur", help="game version under config/ (default: eur)")
    parser.add_argument("--also", action="append", default=[], metavar="PATH",
                        help="extra file or directory whose text files are rewritten too")
    parser.add_argument("--force", action="store_true",
                        help="allow a new name that already appears in the text files")
    parser.add_argument("-n", "--dry-run", action="store_true", help="report only, write nothing")
    args = parser.parse_args()

    config_dir = ROOT / "config" / args.version / "arm9"
    if not config_dir.is_dir():
        fail(f"{config_dir} does not exist")

    pairs = read_pairs(args)
    symbol_files, symbol_index = load_symbols(config_dir)
    files = text_files(args.also)
    contents = {path: read_text(path) for path in files}

    ident_map = {}    # identifiers, matched as whole words
    literal_map = {}  # paths, file names and mangled names, matched as they are
    symbol_renames = []  # (old, new) present in symbols.txt
    file_moves = []      # (old path, new path), relative to ROOT

    for old, new in pairs:
        if is_path(old):
            old_rel, new_rel = Path(old).as_posix(), Path(new).as_posix()
            if not (ROOT / old_rel).is_file():
                fail(f"{old_rel}: no such file")
            if (ROOT / new_rel).exists():
                fail(f"{new_rel} already exists")
            if Path(old_rel).suffix != Path(new_rel).suffix:
                fail(f"{old_rel} -> {new_rel}: the extension changes")
            file_moves.append((old_rel, new_rel))
            literal_map[old_rel] = new_rel
            literal_map[Path(old_rel).name] = Path(new_rel).name
            continue
        if not IDENT_RE.match(new):
            fail(f"{new!r} is not a valid identifier")
        if new in symbol_index:
            fail(f"{new} is already a symbol ({symbol_index[new][0][0].relative_to(ROOT).as_posix()})")
        ident_map[old] = new
        places = symbol_index.get(old, [])
        if len(places) > 1:
            fail(f"{old} is defined {len(places)} times in symbols.txt")
        if places:
            symbol_renames.append((old, new))
            for mangled_old, mangled_new in mangled_renames(old, new, symbol_index):
                symbol_renames.append((mangled_old, mangled_new))
                literal_map[mangled_old] = mangled_new

    # Guard: a new name that is already in use would merge two different things. Only code is
    # checked: the same word in the prose of a document is not a clash.
    new_idents = sorted(set(ident_map.values()), key=len, reverse=True)
    if new_idents and not args.force:
        taken = re.compile(f"(?<!{IDENT})(?:" + "|".join(map(re.escape, new_idents)) + f")(?!{IDENT})")
        for path, text in contents.items():
            if path.suffix not in SOURCE_SUFFIXES:
                continue
            match = taken.search(text)
            if match:
                line = text.count("\n", 0, match.start()) + 1
                fail(f"{match.group(0)} is already used in {path}:{line} (--force to rename anyway)")

    pattern = build_pattern(ident_map, literal_map)
    replacements = {**ident_map, **literal_map}
    used = dict.fromkeys(replacements, 0)

    def substitute(match):
        used[match.group(0)] += 1
        return replacements[match.group(0)]

    # Text files.
    changed = []
    for path, text in contents.items():
        if path.suffix == ".md":
            lines = text.split("\n")
            count = 0
            for i, line in enumerate(lines):
                if not is_frozen(path, line):
                    lines[i], n = pattern.subn(substitute, line)
                    count += n
            new_text = "\n".join(lines)
        else:
            new_text, count = pattern.subn(substitute, text)
        if count:
            changed.append((path, count, new_text))

    # symbols.txt.
    for old, new in symbol_renames:
        path, i = symbol_index[old][0]
        line = symbol_files[path][i]
        symbol_files[path][i] = new + line[len(old):]
        used[old] = used.get(old, 0) + 1
    touched_symbol_files = {symbol_index[old][0][0] for old, _ in symbol_renames}

    # delinks.txt.
    delinks_changes = []
    for path in sorted(config_dir.rglob("delinks.txt")):
        lines = read_text(path).split("\n")
        count = 0
        for i, line in enumerate(lines):
            for old_rel, new_rel in file_moves:
                if line == old_rel + ":":
                    lines[i] = new_rel + ":"
                    used[old_rel] += 1
                    count += 1
        if count:
            delinks_changes.append((path, count, "\n".join(lines)))

    missing = [old for old in ident_map if not used[old]]
    if missing:
        fail("not found in symbols.txt or in any text file: " + ", ".join(missing))

    def rel(path):
        try:
            return path.relative_to(ROOT).as_posix()
        except ValueError:
            return str(path)

    for old, new in symbol_renames:
        print(f"symbol  {old} -> {new}")
    for old_rel, new_rel in file_moves:
        print(f"file    {old_rel} -> {new_rel}")
    for path, count, _ in delinks_changes:
        print(f"delinks {rel(path)}: {count}")
    for path, count, _ in changed:
        print(f"text    {rel(path)}: {count}")
    total = sum(count for _, count, _ in changed)
    print(f"{len(symbol_renames)} symbols, {len(file_moves)} files, {total} replacements in "
          f"{len(changed)} text files" + (" (dry run, nothing written)" if args.dry_run else ""))
    if args.dry_run:
        return

    for path, _, new_text in changed:
        write_text(path, new_text)
    for path in touched_symbol_files:
        write_text(path, "\n".join(symbol_files[path]))
    for path, _, new_text in delinks_changes:
        write_text(path, new_text)
    for old_rel, new_rel in file_moves:
        (ROOT / new_rel).parent.mkdir(parents=True, exist_ok=True)
        if is_tracked(old_rel):
            subprocess.run(["git", "mv", old_rel, new_rel], cwd=ROOT, check=True)
        else:
            (ROOT / old_rel).rename(ROOT / new_rel)
    if file_moves:
        print("files were renamed: run tools/configure.py before ninja")


if __name__ == "__main__":
    main()
