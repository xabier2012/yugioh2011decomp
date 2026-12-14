#!/usr/bin/env python3
"""List or extract Konami `.pac` archives (Data_arc_pac/*.pac) from the base ROM.

Format (verified on BYYP, see docs/formats/pac.md):
  * Name area: chunks of 0x200 bytes, each starting with a 3-byte header:
      - `{u16 used_bytes, u8 0}` when the names fit in a single chunk
        (used_bytes counts the header, the entries and the terminating zero);
      - `{u16 0, u8 chunk_count}` in every chunk when the names need several chunks.
    Entries are `{u8 len, u8 xor_of_name_bytes, char name[len]}` until a zero length byte.
  * Table: right after the names (offset used_bytes) in single-chunk archives, otherwise at
    the next 0x200 boundary. Blocks of an 8-byte head `{u16 0, u16 count, u32 0}`
    (count 0xFFFF = full block of 63) followed by `count` pairs `{u32 offset, u32 size}`;
    each block ends on a 0x200 boundary.
  * Data starts at the first 0x200 boundary after the table; offsets are relative to it.
    Many members are LZ10-compressed (first byte 0x10).

Usage:
    python tools/pac.py list    orig/baserom_eur.nds [--pac bin2.pac]
    python tools/pac.py extract orig/baserom_eur.nds extract/eur_pac
"""

import argparse
import struct
import sys
from pathlib import Path

CHUNK = 0x200
PAIRS_PER_CHUNK = 63


def u16(b: bytes, o: int) -> int:
    return struct.unpack_from("<H", b, o)[0]


def u32(b: bytes, o: int) -> int:
    return struct.unpack_from("<I", b, o)[0]


def nitrofs_files(rom: bytes) -> dict[str, bytes]:
    """Return {path: data} for every NitroFS file."""
    fnt_off, fnt_size = u32(rom, 0x40), u32(rom, 0x44)
    fat_off = u32(rom, 0x48)
    fnt = rom[fnt_off : fnt_off + fnt_size]
    out: dict[str, bytes] = {}

    def walk(dir_id: int, prefix: str) -> None:
        base = (dir_id & 0xFFF) * 8
        p = u32(fnt, base)
        fid = u16(fnt, base + 4)
        while (t := fnt[p]) != 0:
            p += 1
            name = fnt[p : p + (t & 0x7F)].decode("latin-1")
            p += t & 0x7F
            if t & 0x80:
                walk(u16(fnt, p), prefix + name + "/")
                p += 2
            else:
                start, end = u32(rom, fat_off + fid * 8), u32(rom, fat_off + fid * 8 + 4)
                out[prefix + name] = rom[start:end]
                fid += 1

    walk(0xF000, "")
    return out


def parse_pac(data: bytes) -> list[tuple[str, bytes]]:
    """Return [(name, bytes)] in archive order. Raises ValueError on malformed input."""
    if len(data) < CHUNK:
        raise ValueError("not a .pac archive (too small)")
    name_chunks = data[2] if data[2] else 1
    names: list[str] = []
    for c in range(name_chunks):
        if data[c * CHUNK : c * CHUNK + 3] != data[0:3]:
            raise ValueError(f"name chunk {c}: header mismatch")
        p = c * CHUNK + 3
        end = (c + 1) * CHUNK
        while p < end and (length := data[p]) != 0:
            raw = data[p + 2 : p + 2 + length]
            check = 0
            for b in raw:
                check ^= b
            if check != data[p + 1]:
                raise ValueError(f"bad name checksum for {raw!r}")
            names.append(raw.decode("latin-1"))
            p += 2 + length

    # The table follows the names directly when they fit in one chunk (used_bytes != 0),
    # otherwise it starts at the next chunk. Each table block: 8-byte head whose u16 at +2 is
    # the pair count (0xFFFF = full block of 63), then the pairs; blocks end on 0x200 boundaries.
    used = u16(data, 0)
    pos = used if used else name_chunks * CHUNK
    pairs: list[tuple[int, int]] = []
    while len(pairs) < len(names):
        count = u16(data, pos + 2)
        count = PAIRS_PER_CHUNK if count == 0xFFFF else count
        if count == 0:
            raise ValueError("empty table block")
        for k in range(count):
            pairs.append(struct.unpack_from("<II", data, pos + 8 + k * 8))
        pos = (pos + 8 + count * 8 + CHUNK - 1) // CHUNK * CHUNK
    if len(pairs) != len(names):
        raise ValueError(f"{len(names)} names but {len(pairs)} table entries")
    data_start = pos

    files = []
    for name, (off, size) in zip(names, pairs):
        start = data_start + off
        if start + size > len(data):
            raise ValueError(f"{name}: out of range")
        files.append((name, data[start : start + size]))
    return files


def safe_name(name: str) -> str:
    """Escape characters that Windows does not allow in file names (e.g. `?` -> `%3F`)."""
    return "".join(f"%{ord(ch):02X}" if ch in '<>:"/\\|?*%' or ord(ch) < 0x20 else ch for ch in name)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list", help="list archive contents")
    ls.add_argument("rom", type=Path)
    ls.add_argument("--pac", help="only this archive (file name, e.g. bin2.pac)")
    ex = sub.add_parser("extract", help="extract every archive")
    ex.add_argument("rom", type=Path)
    ex.add_argument("out", type=Path)
    args = ap.parse_args()

    rom = args.rom.read_bytes()
    archives = {path: data for path, data in nitrofs_files(rom).items() if path.endswith(".pac")}
    total = 0
    for path, data in archives.items():
        if args.cmd == "list" and args.pac and Path(path).name != args.pac:
            continue
        files = parse_pac(data)
        total += len(files)
        if args.cmd == "list":
            print(f"{path}: {len(files)} files")
            for name, blob in files:
                print(f"  {len(blob):9d}  {name}")
        else:
            dest = args.out / Path(path).with_suffix("")
            dest.mkdir(parents=True, exist_ok=True)
            for name, blob in files:
                (dest / safe_name(name)).write_bytes(blob)
    print(f"{len(archives)} archives, {total} files", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
