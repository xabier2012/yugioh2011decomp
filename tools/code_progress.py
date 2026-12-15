"""Reconcile the BYYP objdiff report with ARM9 symbols and ownership ranges."""

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

MODULES = ("main", "itcm", "dtcm", *(f"ov{i:03}" for i in range(50)))
GROUPS = ("game", "library", "unclassified", "metadata")

# Half-open ranges from docs/code_progress.md. Leave the slot-2 and ad-hoc
# blocks open, along with startup, .init, ITCM and the unmapped overlays.
RANGES = {
    "main": (
        (0x02000C5C, 0x02007D24, "game"),
        (0x020096B8, 0x02009CC4, "game"),
        (0x0200CA40, 0x020310E4, "game"),
        (0x020310E4, 0x0209B288, "library"),
    ),
    "ov016": ((0x02151B00, 0x02151B20, "game"),),
}


@dataclass(frozen=True)
class Symbol:
    address: int
    unknown_size: bool = False
    metadata: bool = False


def read_symbols(root: Path) -> dict[tuple[str, str], Symbol]:
    symbols = {}
    for module in MODULES:
        folder = root
        if module.startswith("ov"):
            folder = root / "overlays" / module
        elif module != "main":
            folder = root / module
        path = folder / "symbols.txt"
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(r"(\S+)\s+kind:(\S+)\s+addr:(0x[0-9a-fA-F]+)\b", line)
            if not match:
                if "kind:function(" in line:
                    raise ValueError(f"{path}: malformed function symbol {line}")
                continue
            name, kind, address = match.groups()
            key = module, name
            # objdiff includes this data symbol in the executable section.
            metadata = key == ("main", "BuildInfo") and kind.startswith("data(")
            if not metadata and not kind.startswith("function("):
                continue
            if key in symbols:
                raise ValueError(f"{path}: ambiguous symbol {name}")
            symbols[key] = Symbol(int(address, 16), ",unknown" in kind, metadata)
    return symbols


def module_name(unit: str) -> str:
    gap = re.fullmatch(r"_dsd_gap@(\w+)_\d+", unit)
    if gap:
        return gap[1]
    # Source directories may have a descriptive suffix after the module ID.
    source = re.match(r"src/(main|itcm|dtcm|ov\d{3})(?:_[^/]+)?/", unit)
    if source:
        return source[1]
    raise ValueError(f"cannot identify module for {unit}")


def ownership(module: str, symbol: Symbol, size: int) -> str:
    if symbol.metadata:
        return "metadata"
    start = symbol.address
    end = start + size
    for low, high, group in RANGES.get(module, ()):
        if low <= start < high and end <= high:
            return group
        if start < high and end > low:
            raise ValueError(
                f"{module}: entry at {start:#x} crosses ownership boundary"
            )
    return "unclassified"


def check_counts(name: str, counts: Counter, measures: dict) -> None:
    for key in (
        "total_functions",
        "matched_functions",
        "total_code",
        "matched_code",
        "complete_code",
    ):
        expected = int(measures.get(key, 0))
        if counts[key] != expected:
            raise ValueError(f"{name}: {key} {counts[key]} != objdiff {expected}")


def summarize(report: dict, symbols: dict[tuple[str, str], Symbol]) -> dict:
    by_module = {module: {g: Counter() for g in GROUPS} for module in MODULES}
    remaining = symbols.copy()
    for unit in report["units"]:
        name = unit["name"]
        module = module_name(name)
        if module not in by_module:
            raise ValueError(f"unknown module {module}")
        complete = unit["metadata"]["complete"]
        subtotal = Counter()
        for function in unit.get("functions", []):
            key = module, function["name"]
            symbol = remaining.pop(key, None)
            if symbol is None:
                raise ValueError(f"{name}: missing or duplicate symbol {key[1]}")
            size = int(function["size"])
            if size < 0:
                raise ValueError(f"{name}: negative size for {key[1]}")
            group = ownership(module, symbol, size)
            matched = function.get("fuzzy_match_percent") == 100
            counts = Counter(total_functions=1, total_code=size)
            if symbol.unknown_size:
                counts["unknown_size"] = 1
            if matched:
                counts.update(matched_functions=1, matched_code=size)
            if complete:
                counts.update(complete_functions=1, complete_code=size)
            by_module[module][group].update(counts)
            subtotal.update(counts)
        check_counts(name, subtotal, unit["measures"])
    missing = [key for key, symbol in remaining.items() if not symbol.metadata]
    if missing:
        raise ValueError(
            f"{len(missing)} functions absent from report, first {missing[0]}"
        )
    totals = {g: sum((row[g] for row in by_module.values()), Counter()) for g in GROUPS}
    check_counts("report", sum(totals.values(), Counter()), report["measures"])
    return {"all": totals, **by_module}


def display(summary: dict, modules: bool) -> None:
    print("BYYP ARM9 code by ownership (partial map)")
    print(
        "Module  Group           Entries  Matched  Linked     Bytes  Matched  Linked  Unknown sizes"
    )
    for module, groups in summary.items():
        if module != "all" and not modules:
            continue
        if not any(groups.values()):
            print(f"{module:7} No reported code")
            continue
        for group, c in groups.items():
            if c["total_functions"]:
                print(
                    f"{module:7} {group:14} {c['total_functions']:8} {c['matched_functions']:8}"
                    f" {c['complete_functions']:7} {c['total_code']:9} {c['matched_code']:8}"
                    f" {c['complete_code']:7} {c['unknown_size']:14}"
                )
    game = summary["all"]["game"]
    if game["total_code"]:
        print(
            f"Classified game bytes only: {game['matched_code'] / game['total_code']:.2%} matched,"
            f" {game['complete_code'] / game['total_code']:.2%} linked from source."
        )
    print(
        "Unclassified code remains outside this denominator. See docs/code_progress.md."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modules", action="store_true", help="include all 53 modules")
    args = parser.parse_args()
    try:
        report = json.loads(Path("build/eur/report.json").read_text(encoding="utf-8"))
        symbols = read_symbols(Path("config/eur/arm9"))
        display(summarize(report, symbols), args.modules)
    except (OSError, ValueError, KeyError) as error:
        parser.error(f"{error}. Check the symbol map and run ninja report.")


if __name__ == "__main__":
    main()
