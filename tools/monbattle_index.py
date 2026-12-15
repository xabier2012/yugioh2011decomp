#!/usr/bin/env python3
"""Convert the BYYP battle monster index to CSV and compare it with the graphics.

    python tools/monbattle_index.py export monbattle_index.bin card_intid.bin index.csv
    python tools/monbattle_index.py build index.csv card_intid.bin monbattle_index.bin
    python tools/monbattle_index.py audit orig/baserom_eur.nds
"""

import argparse
import csv
import re
import struct
from pathlib import Path

import card_prop
import pac

ARCHIVE = "Data_arc_pac/bin.pac"
MEMBER = "monbattle_index.bin"
COUNT = 2560
TABLE = struct.Struct(f"<H{COUNT}H")
COLUMNS = ["slot", "cid"]
GRAPHICS = "Data_arc_pac/duel2d/BattleMonster{}.pac"


def decode(raw, cids=None):
    if len(raw) != TABLE.size:
        raise ValueError(f"{MEMBER}: expected {TABLE.size} bytes")
    count, *slots = TABLE.unpack(raw)
    if count != COUNT or slots[0] != 0:
        raise ValueError(f"expected count {COUNT} and slot zero set to 0")
    for i, cid in enumerate(slots[1:], 1):
        if not card_prop.CID_FIRST <= cid < card_prop.CID_END or cid < slots[i - 1]:
            raise ValueError(f"slot {i}: expected a CID in nondecreasing order, got {cid}")
        if cids is not None and cid not in cids:
            raise ValueError(f"slot {i}: CID {cid} missing from card_intid.bin")
    return slots


def export(slots, stream):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(enumerate(slots))


def build(stream, cids):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != COLUMNS:
        raise ValueError("expected CSV header slot,cid")
    slots = []
    for i, row in enumerate(reader):
        if i >= COUNT or len(row) != 2 or row[0] != str(i):
            raise ValueError(f"line {reader.line_num}: expected consecutive slots 0..{COUNT - 1} and a CID")
        if not re.fullmatch(r"[0-9]{1,4}", row[1]):
            raise ValueError(f"slot {i}: expected a decimal CID")
        slots.append(int(row[1]))
    if len(slots) != COUNT:
        raise ValueError(f"expected {COUNT} slots, got {len(slots)}")
    raw = TABLE.pack(COUNT, *slots)
    decode(raw, cids)
    return raw


def graphics_slots(files):
    """Count a standalone image and a complete L/R pair independently."""
    slots = []
    for group in range(1, 4):
        variants = {}
        for name, _ in pac.parse_pac(files[GRAPHICS.format(group)]):
            match = re.fullmatch(r"([0-9]{4})(_[lr])?\.lz5bg", name)
            if not match:
                raise ValueError(f"unexpected battle graphic {name}")
            cid = int(match[1])
            if group != 1 + (cid >= 6400) + (cid >= 8000):
                raise ValueError(f"{name} in wrong BattleMonster archive")
            suffixes = variants.setdefault(cid, set())
            if match[2] in suffixes:
                raise ValueError(f"duplicate battle graphic {name}")
            suffixes.add(match[2])
        for cid, suffixes in variants.items():
            if ("_l" in suffixes) != ("_r" in suffixes):
                raise ValueError(f"CID {cid}: incomplete L/R pair")
            if None in suffixes:
                slots.append(cid)
            if "_l" in suffixes:
                slots.append(cid)
    return sorted(slots)


def audit(rom):
    files = pac.nitrofs_files(rom)
    ids = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))["card_intid.bin"]
    raw = dict(pac.parse_pac(files[ARCHIVE]))[MEMBER]
    slots = decode(raw, set(card_prop.cids_by_index(ids)))
    images = graphics_slots(files)
    if len(images) != COUNT:
        raise ValueError(f"graphics yield {len(images)} slots, expected {COUNT}")
    for i, (actual, expected) in enumerate(zip(slots, images)):
        if actual != expected:
            raise ValueError(f"slot {i}: index has {actual}, graphics yield {expected}")
    print(f"{COUNT} slots match BattleMonster1..3, {len(set(slots)) - 1} distinct nonzero CIDs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("audit").add_argument("rom", type=Path)
    for action in ("build", "export"):
        command = actions.add_parser(action)
        command.add_argument("source", type=Path)
        command.add_argument("ids", type=Path, help="card_intid.bin from bin2.pac")
        command.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "audit":
            audit(args.rom.read_bytes())
            return
        if args.output.resolve() in (args.source.resolve(), args.ids.resolve()):
            raise ValueError("use a separate output file")
        cids = set(card_prop.cids_by_index(args.ids.read_bytes()))
        if args.action == "export":
            slots = decode(args.source.read_bytes(), cids)
            with args.output.open("x", encoding="utf-8", newline="") as stream:
                export(slots, stream)
        else:
            with args.source.open(encoding="utf-8-sig", newline="") as stream:
                raw = build(stream, cids)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(raw)
    except (OSError, KeyError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
