#!/usr/bin/env python3
# Adapted from zeldaret/ph (CC0-1.0).
"""Verify a file against the first hash in a `sha1sum`-style checksum file.

Usage:
    python tools/sha1.py build/eur/yugioh2011_eur.nds -c yugioh2011_eur.sha1
"""

import argparse
import hashlib
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("-c", dest="checksum_file", type=Path, required=True)
    args = ap.parse_args()

    expected = args.checksum_file.read_text().split()[0].lower()
    actual = hashlib.sha1(args.file.read_bytes()).hexdigest()
    if actual != expected:
        print(f"{args.file}: SHA1 FAILED (got {actual}, expected {expected})", file=sys.stderr)
        return 1
    print(f"{args.file}: SHA1 OK", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
