#!/usr/bin/env python3
"""Fill the two ROM header checksums that `dsd rom build` cannot compute without a BIOS.

* 0x06C Secure area CRC16: keep the encrypted prefix and account for changes to the
  unencrypted tail, including the ARM9 module parameters and relocated calls.
* 0x15E Header CRC16: CRC16 of header bytes 0x000-0x15D, recomputed after the copy.

Usage:
    python tools/fix_header_crc.py build/eur/rom_raw.nds --baserom orig/baserom_eur.nds -o build/eur/yugioh2011_eur.nds
    python tools/fix_header_crc.py build/eur/yugioh2011_eur.nds --baserom orig/baserom_eur.nds   # in place
"""

import argparse
import struct
import sys
from pathlib import Path

ARM9_OFFSET = 0x020
SECURE_AREA_CRC = 0x06C
HEADER_CRC = 0x15E
ENCRYPTED_SIZE = 0x800
SECURE_SIZE = 0x4000


def crc16(data: bytes, crc: int = 0xFFFF) -> int:
    """CRC16 as used by the DS cartridge header (poly 0xA001 reflected, init 0xFFFF)."""
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def secure_crc(base: bytes, rom: bytes) -> int:
    """Apply the CRC difference without needing the BIOS key for the unchanged prefix."""
    start = struct.unpack_from("<I", base, ARM9_OFFSET)[0]
    if start != 0x4000 or struct.unpack_from("<I", rom, ARM9_OFFSET)[0] != start:
        raise ValueError("Expected the BYYP ARM9 at ROM offset 0x4000")
    tail = start + ENCRYPTED_SIZE
    end = start + SECURE_SIZE
    if min(len(base), len(rom)) < end or base[start:tail] != rom[start:tail]:
        raise ValueError("Missing secure area or changed encrypted ARM9 prefix")
    original = struct.unpack_from("<H", base, SECURE_AREA_CRC)[0]
    # CRC is linear with seed zero. The common prefix and initial seed cancel.
    return original ^ crc16(base[tail:end], 0) ^ crc16(rom[tail:end], 0)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom", type=Path)
    ap.add_argument("--baserom", type=Path, required=True)
    ap.add_argument("-o", "--output", type=Path, help="output ROM (default: modify ROM in place)")
    args = ap.parse_args()
    output = args.output or args.rom

    with args.baserom.open("rb") as f:
        base = f.read(0x4000 + SECURE_SIZE)
    rom = bytearray(args.rom.read_bytes())

    struct.pack_into("<H", rom, SECURE_AREA_CRC, secure_crc(base, rom))
    struct.pack_into("<H", rom, HEADER_CRC, crc16(rom[:HEADER_CRC]))
    output.write_bytes(rom)
    return 0


if __name__ == "__main__":
    sys.exit(main())
