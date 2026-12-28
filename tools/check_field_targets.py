"""Exercise the three field filters through all 23 effect records in ov003."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import RETURN, expect
from check_duel_opening import Opening
from check_fusion_reply import TRUNADE, TYPHOON

SOURCE = RETURN - 0x800
RIOT = 4955
# Each effect kind selects a different CID table. Two more Thumb literals
# refer directly to the destruction callback outside these tables.
FILTERS = {
    "Duel_CheckSpellTrapDestructionTarget": {
        0: (TYPHOON, 4940, 4941, 5345, 6906, 8977, 9000),
        1: (5662, 6114, 6741, 7543, 8655),
        2: (6975,),
        3: (5655, 6392, 6498, 6643, 7211, 7299),
    },
    "Duel_CheckSpellTrapReturnTarget": {0: (TRUNADE,), 1: (6704,), 3: (7840,)},
    "Duel_CheckMajorRiotTarget": {0: (RIOT,)},
}


def check(root, cards, set_only):
    duel = Opening(root, cards)
    for symbol, offset in (("func_ov003_021d9189_unk", 0x6D4), ("func_ov003_021de309_unk", 0x1F4)):
        expect(f"{symbol} destruction filter", duel.word(duel.addr[symbol] + offset),
               duel.addr["Duel_CheckSpellTrapDestructionTarget"] | 1)
    for name, tables in FILTERS.items():
        pointer = duel.addr[name] | 1
        for kind, ids in tables.items():
            for cid in ids:
                duel.cpu.mem_write(SOURCE, struct.pack("<HBBBB6xH22x", cid, 0, 2 if kind else 7, 0, kind, 8))
                row = duel.call("func_ov003_0224a118", SOURCE)
                expect(f"{cid} callback", duel.word(row + 8) if row else None, pointer)
                for side in (0, 1):
                    for slot in (0, 4, 5, 9, 10):
                        address = duel.players + side * 0xB3C + 0x34 + slot * 20
                        card = (5503 if slot < 5 else 6782) | side << 14
                        for index, state in ((0, 0), (3, 0), (3, 1), (3, 256), (4, 0)):
                            packed = card | index << 23 if index else 0
                            duel.cpu.mem_write(address, struct.pack("<I4xH10x", packed, state))
                            allowed = index != 0 and (slot < 5) == (cid == RIOT)
                            if cid != RIOT and side == 0 and index == 4:
                                allowed = False  # Source instance 8.
                            if set_only and cid == TYPHOON and state:
                                allowed = False
                            label = f"{cid} side {side} slot {slot} card {packed:#x} state {state}"
                            for entry in (name, "Duel_CheckEffectTarget"):
                                expect(f"{entry} {label}", duel.call(entry, SOURCE, side, slot), int(allowed))
                        duel.cpu.mem_write(address, bytes(20))
    print(f"{root} field targets OK: 23 effect rows, both sides, Typhoon set-only={set_only}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--set-only", action="store_true", help="expect Typhoon to reject face-up cards")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    for root in args.links:
        check(root, cards, args.set_only)


if __name__ == "__main__":
    main()
