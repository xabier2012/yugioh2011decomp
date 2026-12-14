#!/usr/bin/env python3
"""Hand fixes for things `dsd init` gets wrong, applied to config/<version>/arm9.

merge-function MODULE START END
    Make the function symbol at START cover [START, END) and absorb every function symbol that
    starts inside that range. Use it when dsd split one function into several, or when
    `--allow-unknown-function-calls` left a size-0 placeholder (`func_..._unk`) in front of the
    rest of a function. Known causes in this game:
      * a Thumb `bl` used as a long jump inside a big function (a Thumb `b` only reaches +-2 KB);
      * a Thumb function whose first instructions dsd decoded as ARM, so it only found the
        loop body after the prologue's `b`.
    END is exclusive and includes the function's literal pool, not the alignment padding after it.

    `dsd delink` analyses every function again, so the merged range must still be something
    dsd can parse. It rejects inline jump tables (`add pc, pc, r0` + table of offsets) and
    functions without an epilogue (ending in a call that never returns): leave those split.

    Placeholders are renamed to dsd's default name (func_[ovNNN_]XXXXXXXX). Absorbed functions
    that are still referenced from outside the range become global labels. Branch and call
    relocations that become internal are dropped; address loads (`kind:load`) are kept.

        python tools/dsd_fix.py merge-function main 0x020321d8 0x02032720

fold-symbol MODULE NAME BASE
    Remove the data symbol NAME, which lies inside the data symbol BASE of the same module, and
    rewrite every relocation to it (in all modules) as `to:<BASE> add:<offset>`. Use it when dsd
    made a symbol out of an address that the code only gets as "struct + offset": a field of a
    global struct reached with an index (CodeWarrior folds `&gState.field` into one constant), or
    an offset the compiler split in two because Thumb loads only reach 0x7C bytes (it uses
    `base + 0x1080`, then `#0x30`). The C code can then name the field.

        python tools/dsd_fix.py fold-symbol main data_0211e56c data_0211e564

Always rebuild (`ninja`) after a fix, and record it in docs/dsd_fixes.md.
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FUNCTION_RE = re.compile(
    r"^(?P<name>\S+) kind:function\((?P<args>[^)]*)\) addr:(?P<addr>0x[0-9a-fA-F]+)(?P<rest>.*)$"
)
RELOC_RE = re.compile(r"^from:(?P<from>0x[0-9a-fA-F]+) kind:(?P<kind>\S+) to:(?P<to>0x[0-9a-fA-F]+)")
CONTROL_FLOW_KINDS = {"arm_call", "thumb_call", "arm_call_thumb", "thumb_call_arm", "arm_branch", "thumb_branch"}


def module_dir(version: str, module: str) -> Path:
    base = ROOT / "config" / version / "arm9"
    if module == "main":
        return base
    if module in ("itcm", "dtcm"):
        return base / module
    if re.fullmatch(r"ov\d{3}", module):
        return base / "overlays" / module
    sys.exit(f"Unknown module '{module}' (use main, itcm, dtcm or ovNNN)")


def default_name(module: str, address: int) -> str:
    return f"func_{address:08x}" if module in ("main", "itcm", "dtcm") else f"func_{module}_{address:08x}"


def parse_size(args: str) -> int:
    m = re.search(r"size=(0x[0-9a-fA-F]+)", args)
    if not m:
        raise ValueError(f"no size in '{args}'")
    return int(m.group(1), 16)


def merge_function(version: str, module: str, start: int, end: int, dry: bool) -> int:
    folder = module_dir(version, module)
    symbols_path = folder / "symbols.txt"
    relocs_path = folder / "relocs.txt"
    lines = symbols_path.read_text().splitlines(keepends=True)
    relocs = relocs_path.read_text().splitlines(keepends=True)

    def inside(address: int) -> bool:
        return start <= address < end

    # Addresses referenced from outside the merged range.
    external_targets = set()
    for line in relocs:
        m = RELOC_RE.match(line)
        if m and not inside(int(m.group("from"), 16)):
            external_targets.add(int(m.group("to"), 16) & ~1)

    head_idx = None
    absorbed: list[tuple[int, re.Match]] = []
    for i, line in enumerate(lines):
        m = FUNCTION_RE.match(line.rstrip("\n"))
        if not m:
            continue
        address = int(m.group("addr"), 16)
        size = parse_size(m.group("args"))
        if address == start:
            head_idx = i
        elif start < address < end:
            if address + size > end:
                sys.exit(f"{m.group('name')} ends at {address + size:#010x}, past END {end:#010x}")
            absorbed.append((i, m))
        elif address < start < address + size:
            sys.exit(f"START {start:#010x} is inside {m.group('name')}")
    if head_idx is None:
        sys.exit(f"No function symbol at {start:#010x} in {module}")

    head = FUNCTION_RE.match(lines[head_idx].rstrip("\n"))
    name = head.group("name")
    if name.endswith("_unk"):
        name = default_name(module, start)
    args = re.sub(r"size=0x[0-9a-fA-F]+", f"size={end - start:#x}", head.group("args")).replace(",unknown", "")
    lines[head_idx] = f"{name} kind:function({args}) addr:{start:#010x}{head.group('rest')}\n"
    print(f"{head.group('name')} -> {name}: [{start:#010x}, {end:#010x}), size {end - start:#x}")

    for i, m in reversed(absorbed):
        address = int(m.group("addr"), 16)
        if address in external_targets:
            label_mode = m.group("args").split(",")[0]
            lines[i] = f".L_{address:08x} kind:label({label_mode}) addr:{address:#010x}\n"
            print(f"  {m.group('name')}: referenced from outside, kept as a global label")
        else:
            del lines[i]
            print(f"  {m.group('name')}: absorbed")

    kept, dropped = [], []
    for line in relocs:
        m = RELOC_RE.match(line)
        internal = m and inside(int(m.group("from"), 16)) and inside(int(m.group("to"), 16) & ~1)
        if internal and m.group("kind") in CONTROL_FLOW_KINDS:
            dropped.append(line.strip())
        else:
            kept.append(line)
    for line in dropped:
        print(f"  dropped internal relocation: {line}")

    if dry:
        print("(dry run: nothing written)")
        return 0
    with symbols_path.open("w", newline="\n") as f:
        f.writelines(lines)
    with relocs_path.open("w", newline="\n") as f:
        f.writelines(kept)
    return 0


DATA_RE = re.compile(r"^(?P<name>\S+) kind:(?P<kind>data|bss)\S* addr:(?P<addr>0x[0-9a-fA-F]+)")


def reloc_module_name(module: str) -> str:
    """How relocs.txt names a module in its `module:` field."""
    if module in ("main", "itcm", "dtcm"):
        return module
    return f"overlay({int(module[2:])})"


def fold_symbol(version: str, module: str, name: str, base: str, dry: bool) -> int:
    symbols_path = module_dir(version, module) / "symbols.txt"
    lines = symbols_path.read_text().splitlines(keepends=True)
    found = {}
    for i, line in enumerate(lines):
        m = DATA_RE.match(line)
        if m and m.group("name") in (name, base):
            found[m.group("name")] = (i, int(m.group("addr"), 16))
    for wanted in (name, base):
        if wanted not in found:
            sys.exit(f"No data symbol '{wanted}' in {symbols_path}")
    index, address = found[name]
    base_address = found[base][1]
    offset = address - base_address
    if offset <= 0:
        sys.exit(f"{name} ({address:#010x}) is not after {base} ({base_address:#010x})")
    print(f"{name} = {base} + {offset:#x}")
    del lines[index]

    target = f"to:{address:#010x}"
    field = f"module:{reloc_module_name(module)}"
    changed = {}
    for relocs_path in sorted((ROOT / "config" / version / "arm9").rglob("relocs.txt")):
        relocs = relocs_path.read_text().splitlines(keepends=True)
        count = 0
        for i, line in enumerate(relocs):
            parts = line.split()
            if target not in parts:
                continue
            if field not in parts:
                print(f"  warning: {relocs_path.parent.name}: same address in another module, left alone: {line.strip()}")
                continue
            add = 0
            for part in parts:
                if part.startswith("add:"):
                    add = int(part[4:], 0)
            parts = [p for p in parts if not p.startswith("add:")]
            parts[parts.index(target)] = f"to:{base_address:#010x} add:{offset + add:#x}"
            if not line.split()[1].startswith("kind:load"):
                print(f"  note: not an address load: {line.strip()}")
            relocs[i] = " ".join(parts) + "\n"
            count += 1
        if count:
            changed[relocs_path] = relocs
            print(f"  {relocs_path.relative_to(ROOT)}: {count} relocation(s)")
    if dry:
        print("(dry run: nothing written)")
        return 0
    with symbols_path.open("w", newline="\n") as f:
        f.writelines(lines)
    for path, relocs in changed.items():
        with path.open("w", newline="\n") as f:
            f.writelines(relocs)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="eur")
    ap.add_argument("-n", "--dry-run", action="store_true", help="print the changes without writing them")
    sub = ap.add_subparsers(dest="cmd", required=True)
    mf = sub.add_parser("merge-function", help="make one function symbol cover [START, END)")
    mf.add_argument("module", help="main, itcm, dtcm or ovNNN")
    mf.add_argument("start", type=lambda s: int(s, 0))
    mf.add_argument("end", type=lambda s: int(s, 0))
    fs = sub.add_parser("fold-symbol", help="replace a symbol inside a struct with BASE + offset")
    fs.add_argument("module", help="main, itcm, dtcm or ovNNN")
    fs.add_argument("name", help="the symbol to remove")
    fs.add_argument("base", help="the symbol that contains it")
    args = ap.parse_args()
    if args.cmd == "merge-function":
        return merge_function(args.version, args.module, args.start, args.end, args.dry_run)
    if args.cmd == "fold-symbol":
        return fold_symbol(args.version, args.module, args.name, args.base, args.dry_run)
    return 1


if __name__ == "__main__":
    sys.exit(main())
