#!/usr/bin/env python3
"""Inspect a Nintendo DS ROM: header, checksums, ARM9 module params (SDK version),
overlay table, SDK middleware tags and the NitroFS file list.

Usage:
    python tools/rom_info.py orig/baserom_eur.nds            # summary
    python tools/rom_info.py orig/baserom_eur.nds --files    # also list NitroFS
    python tools/rom_info.py orig/baserom_eur.nds --overlays # also list overlays
"""

import argparse
import hashlib
import re
import struct
import sys
import zlib
from pathlib import Path


def u16(b: bytes, o: int) -> int:
    return struct.unpack_from("<H", b, o)[0]


def u32(b: bytes, o: int) -> int:
    return struct.unpack_from("<I", b, o)[0]


MODULE_PARAM_NAMES = [
    "autoload_list_start",
    "autoload_list_end",
    "autoload_start",
    "static_bss_start",
    "static_bss_end",
    "compressed_static_end",
    "sdk_version",
    "nitro_code_be",
    "nitro_code_le",
]


def sdk_version_str(v: int) -> str:
    major, minor, relstep = v >> 24, (v >> 16) & 0xFF, v & 0xFFFF
    kind = {1: "PR", 2: "RC", 3: "RELEASE"}.get(relstep // 10000, "?")
    return f"{major}.{minor}.{relstep} ({kind} {relstep % 10000})"


def nitrofs_files(rom: bytes):
    fnt_off, fnt_size = u32(rom, 0x40), u32(rom, 0x44)
    fat_off = u32(rom, 0x48)
    fnt = rom[fnt_off : fnt_off + fnt_size]
    out = []

    def walk(dir_id: int, prefix: str) -> None:
        base = (dir_id & 0xFFF) * 8
        p = u32(fnt, base)
        fid = u16(fnt, base + 4)
        while True:
            t = fnt[p]
            p += 1
            if t == 0:
                break
            name = fnt[p : p + (t & 0x7F)].decode("latin-1")
            p += t & 0x7F
            if t & 0x80:
                sub = u16(fnt, p)
                p += 2
                walk(sub, prefix + name + "/")
            else:
                start, end = u32(rom, fat_off + fid * 8), u32(rom, fat_off + fid * 8 + 4)
                out.append((fid, prefix + name, end - start))
                fid += 1

    walk(0xF000, "")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom", type=Path)
    ap.add_argument("--files", action="store_true", help="list NitroFS files")
    ap.add_argument("--overlays", action="store_true", help="list ARM9 overlays")
    args = ap.parse_args()

    rom = args.rom.read_bytes()
    used = u32(rom, 0x80)
    print(f"file            {args.rom.name}")
    print(f"title / code    {rom[0:12].decode('ascii', 'replace')} / {rom[12:16].decode('ascii', 'replace')}  maker={rom[16:18].decode('ascii', 'replace')}  romver={rom[0x1E]}")
    print(f"size            {len(rom)} bytes (used {used:#x})")
    print(f"sha1            {hashlib.sha1(rom).hexdigest()}")
    print(f"sha1 (trimmed)  {hashlib.sha1(rom[:used]).hexdigest()}")
    print(f"crc32           {zlib.crc32(rom) & 0xFFFFFFFF:08x}")

    a9o, a9e, a9r, a9s = (u32(rom, 0x20 + i * 4) for i in range(4))
    a7o, a7e, a7r, a7s = (u32(rom, 0x30 + i * 4) for i in range(4))
    print(f"arm9            rom={a9o:#x} entry={a9e:#010x} ram={a9r:#010x} size={a9s:#x}")
    print(f"arm7            rom={a7o:#x} entry={a7e:#010x} ram={a7r:#010x} size={a7s:#x}")
    secure = rom[a9o : a9o + 8]
    state = "decrypted" if secure == bytes.fromhex("ffdeffe7ffdeffe7") else "encrypted/other"
    print(f"secure area     {state} ({secure.hex(' ')})")

    footer_magic = u32(rom, a9o + a9s)
    if footer_magic == 0xDEC00621:
        params_off = u32(rom, a9o + a9s + 4)
        params = struct.unpack_from("<9I", rom, a9o + params_off)
        print(f"module params   at arm9+{params_off:#x}")
        for name, value in zip(MODULE_PARAM_NAMES, params):
            print(f"  {name:22s} {value:#010x}")
        print(f"  -> SDK version {sdk_version_str(params[6])}")
        print(f"  -> arm9 compressed: {'yes' if params[5] else 'no'}")

    tags = sorted({m.group(0).decode("latin-1") for m in re.finditer(rb"\[SDK\+[^\]\x00]{1,80}\]", rom)})
    print("SDK tags        " + ("\n                ".join(tags) if tags else "(none)"))

    ovt_off, ovt_size = u32(rom, 0x50), u32(rom, 0x54)
    fat_off = u32(rom, 0x48)
    overlays = []
    for i in range(ovt_size // 32):
        ov_id, ram, size, bss, sinit_s, sinit_e, fid, flags = struct.unpack_from("<8I", rom, ovt_off + i * 32)
        fsz = u32(rom, fat_off + fid * 8 + 4) - u32(rom, fat_off + fid * 8)
        overlays.append((ov_id, ram, size, bss, sinit_s, sinit_e, fid, flags, fsz))
    compressed = sum(1 for o in overlays if o[7] & 0x01000000)
    print(f"arm9 overlays   {len(overlays)} ({compressed} compressed)")
    if args.overlays:
        print("  id  ram        size     bss      sinit                  file  romsize  flags")
        for ov_id, ram, size, bss, s0, s1, fid, flags, fsz in overlays:
            print(f"  {ov_id:02d}  {ram:08x}  {size:7x}  {bss:7x}  {s0:08x}-{s1:08x}  {fid:4d}  {fsz:7x}  {flags:08x}")

    files = nitrofs_files(rom)
    print(f"nitrofs files   {len(files)}")
    if args.files:
        for fid, name, size in files:
            print(f"  {fid:4d} {size:10d}  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
