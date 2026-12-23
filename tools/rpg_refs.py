#!/usr/bin/env python3
"""Compare RPG script paths with candidate archive members in a BYYP ROM.

Usage:
    python tools/rpg_refs.py orig/baserom_eur.nds
    python tools/rpg_refs.py build/eur/pac/yugioh2011_eur.nds --base orig/baserom_eur.nds --csv build/refs.csv
"""

import argparse
import csv
import struct
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from pac import nitrofs_files, parse_pac
from rpg_ws import BACKGROUND, parse, resource_paths

ROOT = "Data_arc_pac/"
SCRIPTS = "RPG_SCRIPT_J.pac"
GRAPHICS = (
    ("lzncgr", "lznclr", "lzncer", "lznanr"),
    ("lzncgr", "lznclr", "lznscr"),
)


@dataclass(frozen=True)
class Reference:
    path: str
    candidates: tuple[str, ...]

    @property
    def status(self) -> str:
        if not self.candidates:
            return "unmatched"
        return "candidate" if len(self.candidates) == 1 else "ambiguous"


References = dict[tuple[str, int], Reference]


def converted_path(path: str, prefix: str, direct: bool) -> str:
    """Predict the first-dot rule and the three explicit directory overrides."""
    name = path.removeprefix("/")
    if name.startswith("RPG2D_BU/"):
        return name
    if name.startswith("mapdata/"):
        result = "/RPG3D_MAP/" + name.removeprefix("mapdata/")
    elif name.startswith("mapanimdata/"):
        result = "/RPG3D_MAP_ANIM/" + name.removeprefix("mapanimdata/")
    else:
        result = prefix + name.removeprefix("data/")
    stem, dot, extension = result.partition(".")
    if dot and not direct and len(stem) < 255:
        return stem + ".LZ" + extension
    return result


def graphics_stem(path: str, kind: str) -> str:
    stem = path.removeprefix("/")
    if not stem.startswith("data/") or not stem[5:] or "." in stem or "/" in stem[5:]:
        raise ValueError(f"expected a data/ {kind} stem: {path!r}")
    return stem


def background_requests(path: str, direct: bool) -> tuple[str, ...]:
    """Command 0x400 appends the three extensions before directory conversion."""
    stem = path if BACKGROUND.fullmatch(path.encode("ascii") + b"\0") else graphics_stem(path, "background")
    return tuple(converted_path(stem + suffix, "/RPG2D/", direct) for suffix in (".NCLR", ".NCGR", ".NSCR"))


def multicell_requests(path: str) -> tuple[str, ...]:
    """Command 0x380 always appends six compressed extensions after conversion."""
    stem = graphics_stem(path, "multicell")
    return tuple(
        "/RPG2D/" + stem[5:] + ".LZ" + ext
        for ext in ("NCER", "NANR", "NMCR", "NMAR", "NCGR", "NCLR")
    )


def sprite_requests(path: str) -> tuple[str, ...]:
    """Predict command 0x550 requests for a script stem, in load order."""
    stem = graphics_stem(path, "sprite")
    # NPC names pass through the converter twice. The second pass drops the slash.
    prefix = "RPG2D_BU/" if stem.startswith("data/npc") else "/RPG2D/"
    return tuple(prefix + stem[5:] + suffix for suffix in (".LZNCER", ".LZNANR", ".LZNCGR", ".LZNCLR"))


def index_members(archives: dict[str, set[str]]) -> dict[str, list[str]]:
    """Index script and 3D members individually, and complete 2D sets together."""
    index = {}
    for archive, names in sorted(archives.items()):
        for name in sorted(names):
            stem, _, suffix = name.rpartition(".")
            script = archive == SCRIPTS and suffix == "lzws"
            model_or_animation = archive.startswith("RPG3D") and suffix.startswith(
                "lznsb"
            )
            if script or model_or_animation:
                key = f"data/{stem}.{suffix[2:]}"
                index.setdefault(key, []).append(f"{archive}/{name}")
            elif archive.startswith("RPG2D") and suffix == "lzncgr":
                for extensions in GRAPHICS:
                    group = [f"{stem}.{ext}" for ext in extensions]
                    if names.issuperset(group):
                        members = " + ".join(f"{archive}/{item}" for item in group)
                        index.setdefault(f"data/{stem}", []).append(members)
    return index


def analyze(files: dict[str, bytes]) -> References:
    archives = {}
    scripts = {}
    for path, blob in files.items():
        if not path.startswith(ROOT) or not path.endswith(".pac"):
            continue
        archive = path.removeprefix(ROOT)
        if archive != SCRIPTS and not archive.startswith(("RPG2D", "RPG3D")):
            continue
        entries = parse_pac(blob)
        names = {name.lower() for name, _ in entries}
        if len(names) != len(entries):
            raise ValueError(f"{archive}: duplicate member after lowercasing")
        archives[archive] = names
        if archive == SCRIPTS:
            scripts = {
                name: member
                for name, member in entries
                if name.lower().endswith(".lzws")
            }
    if not scripts:
        raise ValueError(f"no scripts in {ROOT}{SCRIPTS}")

    index = index_members(archives)
    result = {}
    for name, blob in scripts.items():
        try:
            data = parse(blob).data
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
        for offset, raw in resource_paths(data).items():
            path = raw.decode("ascii")
            result[name, offset] = Reference(path, tuple(index.get(path.lower(), ())))
    return result


def read_rom(path: Path) -> References:
    try:
        return analyze(nitrofs_files(path.read_bytes()))
    except (ValueError, IndexError, struct.error) as error:
        raise ValueError(f"{path}: invalid RPG data: {error}") from error


def fields(ref: Reference | None) -> tuple[str, str, str]:
    if ref is None:
        return "", "", ""
    return ref.path, ref.status, " | ".join(ref.candidates)


def report(current: References, base: References | None, stream: TextIO | None) -> int:
    """Compare by script and data offset, including paths lost after binary edits."""
    writer = csv.writer(stream, lineterminator="\n") if stream is not None else None
    if writer:
        writer.writerow(
            [
                "script",
                "offset",
                "change",
                "path",
                "status",
                "candidates",
                "base_path",
                "base_status",
                "base_candidates",
            ]
        )
    counts = Counter(ref.status for ref in current.values())
    print(
        f"{len(current)} paths: {counts['candidate']} with one candidate, "
        f"{counts['ambiguous']} ambiguous, {counts['unmatched']} unmatched"
    )
    changes = Counter()
    issues = 0
    previous = base or {}
    for key in sorted(current.keys() | previous.keys()):
        script, offset = key
        now = current.get(key)
        old = previous.get(key)
        change = ""
        if base is not None:
            if old is None:
                change = "added"
            elif now is None:
                change = "removed"
            elif old != now:
                change = "changed"
            else:
                change = "unchanged"
            changes[change] += 1
            if change != "unchanged" and (now is None or now.status != "candidate"):
                issues += 1
                if issues <= 10:
                    detail = f"{now.path} ({now.status})" if now else "removed"
                    print(
                        f"{script} {offset:#06x}: {old.path if old else 'added'} -> {detail}"
                    )
        if writer:
            writer.writerow(
                [script, f"{offset:#06x}", change, *fields(now), *fields(old)]
            )
    if base is not None:
        print(
            f"{changes['added']} added, {changes['changed']} changed, "
            f"{changes['removed']} removed, {issues} to review"
        )
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("rom", type=Path)
    parser.add_argument(
        "--base", type=Path, help="compare with this ROM by script and offset"
    )
    parser.add_argument("--csv", type=Path, help="write one row per path occurrence")
    parser.add_argument(
        "--replace", action="store_true", help="replace an existing CSV report"
    )
    parser.add_argument(
        "--fail-on-new",
        action="store_true",
        help="fail on removed paths or edits without exactly one candidate",
    )
    args = parser.parse_args()
    if args.fail_on_new and not args.base:
        parser.error("--fail-on-new requires --base")
    current = read_rom(args.rom)
    base = read_rom(args.base) if args.base else None
    if args.csv:
        if args.csv.suffix.lower() != ".csv":
            parser.error("report must be a .csv file")
        if args.csv.exists() and any(
            args.csv.samefile(p) for p in (args.rom, args.base) if p
        ):
            parser.error("report would overwrite a ROM")
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open(
            "w" if args.replace else "x", encoding="utf-8", newline=""
        ) as stream:
            issues = report(current, base, stream)
    else:
        issues = report(current, base, None)
    return int(args.fail_on_new and issues > 0)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(f"rpg_refs: {error}")
