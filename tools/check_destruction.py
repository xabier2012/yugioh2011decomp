"""Check destruction callbacks, direct callers and the resulting field transfers in ov003."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import expect
from check_duel_opening import Opening
from check_field_targets import SOURCE
from check_fusion_reply import TYPHOON
from check_shift import EFFECT_TABLES, destination, overlays, word

SINGLE = "Duel_ResolveSingleDestruction"
MULTIPLE = "Duel_ResolveMultipleDestruction"
# Calls from the two table callbacks move with their unit. All other
# callers here stay at their original offsets from the start of ov003.
CALLS = {
    SINGLE: (0x02210784, 0x0221AF94, 0x02222276, 0x02227290, 0x022287B0, 0x022288AA, 0x022297F2,
             0x02229816, 0x0222A56E, 0x0222B58C, 0x0222F96A, 0x0222FBD6),
    MULTIPLE: (0x0220D51E, 0x02211CD2, 0x0221FB84, 0x0221FC90, 0x02229296, 0x0222F4D8),
    "Duel_DestroyFirstTarget": (
        0x02209256, 0x0220C258, 0x0220FE08, 0x022104A4, 0x02211DA8, 0x022127D8, 0x022141F2,
        0x02218EBE, 0x0221DEF2, 0x0221FCC6, 0x02220F96, 0x02221616, 0x0222334C, 0x0222369A,
        0x02223E50, 0x02224146, 0x02224C10, 0x02226880, 0x0222A512, 0x0222C40E, 0x0222C982,
        0x0222DA22, 0x0222F356, 0x0222FBF4, 0x022310E2,
    ),
    "Duel_DestroySelectedTargets": (0x0221EAB8, 0x0222C110),
}


def check_links(root, duel, modules):
    for name, sites in CALLS.items():
        for site in sites:
            address = modules["ov003"][1] + site - 0x02141700
            call = duel.word(address)
            expect(f"{name} BL at {site:#x}", call & 0xF800F800, 0xF800F000)
            expect(f"{name} target at {site:#x}", destination("thumb_call", address, call), duel.addr[name])
    # The AI compares the callback address before deciding which mask to use.
    ai = (root / "build/arm9_ov005.bin").read_bytes()
    literal = duel.addr["func_ov005_0231515d_unk"] + 0x118 - modules["ov005"][1]
    expect("AI single target", word(ai, literal), duel.addr[SINGLE] | 1)
    for i, (name, counts) in enumerate(((SINGLE, (17, 83, 32, 52)), (MULTIPLE, (1, 4, 6, 11)))):
        pointer = duel.addr[name] | 1
        expect(name, duel.word(duel.addr["func_ov003_021a8b60"] + 0x134 + i * 4), pointer)
        for (start, size), count in zip(EFFECT_TABLES, counts):
            base = duel.addr[f"data_ov003_{start:08x}"]
            rows = sum(duel.word(base + row * 24 + 4) == pointer for row in range(size))
            expect(f"{name} rows at {base:#x}", rows, count)


def check_transfers(duel, return_target):
    # A face-up spell on the other side and a set card on our side.
    first, second = 1 << 23, 1 << 5
    for side, slot in ((1, 7), (0, 5)):
        address = duel.players + side * 0xB3C + 0x34 + slot * 20
        duel.cpu.mem_write(address, struct.pack("<I4xH10x", 6782 | side << 14 | 3 << 23, side))
    selection = duel.addr["gDuelFieldSelection"]
    mask = duel.players + 0x167C
    for cid, kind, name in ((TYPHOON, 0, SINGLE), (5655, 3, SINGLE), (8977, 0, MULTIPLE)):
        for count, stale in ((0, False), (1, False), (2, False), (2, True)):
            # An old instance in slot 7 must fail, even though it has the same CID.
            instance = 9 if stale else 7
            choices = (instance << 5 | 7 << 1 | 1, 6 << 5 | 5 << 1)
            source = struct.pack("<HBBBB6xH2xBxHHH12x", cid, 0, 2 if kind else 7, 0, kind, 8, count, 0, *choices)
            duel.cpu.mem_write(SOURCE, source)
            for address in (mask, selection + 24, selection + 0x44, selection + 0x48):
                duel.store(address, 0)
            for offset in (0x1694, 0x1698):
                duel.store(duel.players + offset, 1)
            row = duel.call("func_ov003_0224a118", SOURCE)
            label = f"{cid} count={count} stale={stale}"
            expect(label, duel.word(row + 4) if row else None, duel.addr[name] | 1)
            expect(label, duel.call(name, SOURCE, 0), 0)
            expected = first if count and not stale else 0
            if count == 2 and name == MULTIPLE:
                expected |= second
            expect(f"{label} mask", duel.word(mask), expected)
            expect(f"{label} pending", duel.word(selection + 24), int(bool(expected)))
            expect(f"{label} reset", duel.cpu.mem_read(duel.players + 0x1694, 8), bytes(8))
            if expected:
                transfer = (11, 0) if return_target and cid == TYPHOON else (14, 0x10000002)
                expect(f"{label} destination", (duel.word(selection + 0x44), duel.word(selection + 0x48)), transfer)
                expect(f"{label} source", duel.cpu.mem_read(selection + 0x20, len(source)), source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--return-target", action="store_true", help="expect Typhoon to return its target to hand")
    args = parser.parse_args()
    for root in args.links:
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        files = pac.nitrofs_files(rom)
        duel = Opening(root, dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"])))
        check_links(root, duel, overlays(rom))
        check_transfers(duel, args.return_target)
        print(f"{root} destruction OK: 206 effect rows, 45 external calls, Typhoon return={args.return_target}")


if __name__ == "__main__":
    main()
