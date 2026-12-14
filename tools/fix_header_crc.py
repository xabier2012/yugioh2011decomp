#!/usr/bin/env python3
"""Fill the two ROM header checksums that `dsd rom build` cannot compute without a BIOS.

* 0x06C Secure area CRC16: it is computed over the *encrypted* secure area, which needs the
  ARM7 BIOS key. The secure area bytes are identical to the base ROM, so its CRC is copied
  from there. (With `--arm7-bios`, dsd writes the same value itself.)
* 0x15E Header CRC16: CRC16 of header bytes 0x000-0x15D, recomputed after the copy.

Usage:
    python tools/fix_header_crc.py build/eur/rom_raw.nds --baserom orig/baserom_eur.nds -o build/eur/yugioh2011_eur.nds
    python tools/fix_header_crc.py build/eur/yugioh2011_eur.nds --baserom orig/baserom_eur.nds   # in place
"""

import argparse
import struct
import sys
from pathlib import Path

SECURE_AREA_CRC = 0x06C
HEADER_CRC = 0x15E


def crc16(data: bytes, crc: int = 0xFFFF) -> int:
    """CRC16 as used by the DS cartridge header (poly 0xA001 reflected, init 0xFFFF)."""
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom", type=Path)
    ap.add_argument("--baserom", type=Path, required=True)
    ap.add_argument("-o", "--output", type=Path, help="output ROM (default: modify ROM in place)")
    args = ap.parse_args()
    output = args.output or args.rom

    with args.baserom.open("rb") as f:
        base_header = f.read(0x200)
    rom = bytearray(args.rom.read_bytes())

    rom[SECURE_AREA_CRC : SECURE_AREA_CRC + 2] = base_header[SECURE_AREA_CRC : SECURE_AREA_CRC + 2]
    struct.pack_into("<H", rom, HEADER_CRC, crc16(rom[:HEADER_CRC]))
    output.write_bytes(rom)
    return 0


if __name__ == "__main__":
    sys.exit(main())
