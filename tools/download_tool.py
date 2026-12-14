#!/usr/bin/env python3
# Adapted from zeldaret/ph (CC0-1.0).
"""Download one build tool. Called by build.ninja; versions are pinned in tools/configure.py.

Usage:
    python tools/download_tool.py dsd v0.12.1 --path dsd.exe
    python tools/download_tool.py objdiff v3.8.3 --path objdiff-cli.exe
    python tools/download_tool.py mwccarm latest --path tools   # creates tools/mwccarm/<version>/
    python tools/download_tool.py sjiswrap v1.2.2 --path sjiswrap.exe
    python tools/download_tool.py wibo 1.1.0 --path wibo
"""

import argparse
import io
import stat
import sys
import zipfile
from pathlib import Path

import requests
from get_platform import Platform, get_platform


def dsd_url(tag: str, p: Platform) -> str:
    return f"https://github.com/AetiasHax/ds-decomp/releases/download/{tag}/dsd-{p.system}-{p.machine}{p.exe}"


def objdiff_url(tag: str, p: Platform) -> str:
    return f"https://github.com/encounter/objdiff/releases/download/{tag}/objdiff-cli-{p.system}-{p.machine}{p.exe}"


def mwccarm_url(tag: str, p: Platform) -> str:
    # Archive used by decomp.me: mwccarm/<CodeWarrior version>/mwccarm.exe, mwldarm.exe, ...
    return "https://github.com/decompme/compilers/releases/download/compilers/mwccarm.zip"


def sjiswrap_url(tag: str, p: Platform) -> str:
    return f"https://github.com/encounter/sjiswrap/releases/download/{tag}/sjiswrap-windows-x86.exe"


def wibo_url(tag: str, p: Platform) -> str:
    return f"https://github.com/decompals/wibo/releases/download/{tag}/wibo"


TOOLS = {
    "dsd": dsd_url,
    "objdiff": objdiff_url,
    "mwccarm": mwccarm_url,
    "sjiswrap": sjiswrap_url,
    "wibo": wibo_url,
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tool", choices=TOOLS)
    ap.add_argument("tag")
    ap.add_argument("--path", type=Path, required=True, help="output file, or directory for zip archives")
    args = ap.parse_args()

    plat = get_platform()
    if plat is None:
        return 1

    url = TOOLS[args.tool](args.tag, plat)
    print(f"Downloading {args.tool} {args.tag} from {url}", file=sys.stderr)
    response = requests.get(url, timeout=300)
    response.raise_for_status()

    if url.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            archive.extractall(args.path)
    else:
        args.path.parent.mkdir(parents=True, exist_ok=True)
        args.path.write_bytes(response.content)
        args.path.chmod(args.path.stat().st_mode | stat.S_IEXEC)
    return 0


if __name__ == "__main__":
    sys.exit(main())
