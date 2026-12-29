"""Check destruction callbacks, direct callers and the resulting field transfers in ov003."""

import argparse
import re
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
# Calls from resizable units can move. Track the hand action separately.
CALLS = {
    # Fixed callers of the transfer queue and its four wrappers. Omit calls
    # from the two resizable target and destruction units.
    "Duel_QueueFieldTransfer": (
        0x021CDDFA, 0x021CDE3C, 0x021CF316, 0x021CF352, 0x021CF434, 0x021CF448, 0x021CF4AC, 0x021CF4FC,
        0x021CF51E, 0x021CF532, 0x021CF58A, 0x021CF59E, 0x021CF5B4, 0x021CF5C2, 0x021CF60A,
        0x021CF64A, 0x021CF682, 0x021CF6B0, 0x021CF6C8, 0x021CF6D8, 0x021CF722, 0x021CF73A, 0x021CF754,
        0x021CF762, 0x021CF774, 0x021CF796, 0x021E9F34, 0x0220983A, 0x0220DC7C, 0x02214B20, 0x02215B46,
        0x02217AFE, 0x0221A322, 0x02221286, 0x0222135E, 0x02221FEA, 0x0222AA7E, 0x0222D00A, 0x02230D1C,
        0x0223332E, 0x022344DC, 0x0225334A, 0x02255132, 0x02255204,
    ),
    "Duel_QueueTargetToGraveyard": (
        0x02206280, 0x02209D9A, 0x0220A434, 0x0220BFC8, 0x0220C198, 0x02212F9C, 0x02213472, 0x022136B6,
        0x02215130, 0x02215730, 0x0221577A, 0x02217572, 0x0221902E, 0x02219346, 0x0221ACBE, 0x0221ACF8,
        0x0221AE40, 0x0221D068, 0x0221D132, 0x02221F04, 0x02224480, 0x022254C2, 0x02225FF4, 0x0222627C,
        0x02227120, 0x022271DC, 0x02227818, 0x02228220, 0x02228E0A, 0x0222B0AE, 0x0222B828, 0x0222E1D8,
        0x02231152, 0x022314DA, 0x02245766, 0x02246278, 0x02246C2C,
    ),
    "Duel_QueueTargetDestruction": (
        0x0220AB06, 0x0220AB52, 0x0220BD8A, 0x02212036, 0x0221360C, 0x02224016, 0x02225F7E, 0x0222D286,
        0x02230582,
    ),
    "Duel_QueueTargetToDeck": (
        0x0221D058,
    ),
    "Duel_QueueFieldSlotToGraveyard": (
        0x02206274, 0x0220DC8E,
    ),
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


def check_hand_call(root, duel):
    """Find the transfer call even when the hand action grows and moves."""
    name = "Duel_QueueHandReturnAction"
    start = duel.addr[name]
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    sizes = re.findall(rf"^\s*{start:08X} ([0-9A-F]{{8}}) \.text\s+{name}\s", symbols, re.MULTILINE)
    expect("hand action range", len(sizes), 1)
    target = duel.addr["Duel_QueueFieldTransfer"]
    calls = []
    for pc in range(start, start + int(sizes[0], 16) - 3, 2):
        call = duel.word(pc)
        if call & 0xF800F800 == 0xF800F000 and destination("thumb_call", pc, call) == target:
            calls.append(pc)
    expect("hand action transfer call", len(calls), 1)
    if start == 0x021CF538:
        expect("original transfer site", calls[0], 0x021CF57A)


def check_links(root, duel, modules):
    check_hand_call(root, duel)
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


def check_queue(duel, banish):
    """Use the linked wrappers with a complete pending request and both response states."""
    selection = duel.addr["gDuelFieldSelection"]
    mask = duel.players + 0x167C
    response = duel.addr["gDuelResponse"] + 0x28
    source = struct.pack("<H", TYPHOON) + bytes(range(2, 36))
    duel.cpu.mem_write(SOURCE, source)
    for side, slot in ((0, 0), (1, 10)):
        bit = 1 << (side * 16 + slot)
        field = duel.players + side * 0xB3C + 0x34 + slot * 20
        for name, cid, target, flags in (
            ("Duel_QueueTargetToGraveyard", 6782, 14, 2),
            ("Duel_QueueTargetDestruction", 6782, 15 if banish else 14, 0 if banish else 0x10000002),
            ("Duel_QueueTargetToDeck", 6782, 13, 2),
            ("Duel_QueueTargetToDeck", 6454, 12, 2),
            ("Duel_QueueFieldSlotToGraveyard", 6782, 14, 10),
        ):
            card = cid | side << 14 | 7 << 23
            duel.store(field, card)
            for active in (0, 1):
                duel.store(response, active)
                duel.store(mask, 1 << 5)
                duel.store(selection + 24, 0)
                duel.call(name, SOURCE, side, slot)
                label = f"{name} side={side} cid={cid} response={active}"
                expect(label, duel.word(mask), bit | (1 << 5))
                expect(f"{label} pending", duel.word(selection + 24), 1)
                expect(f"{label} source", duel.cpu.mem_read(selection + 0x20, 36), source)
                expect(f"{label} destination", duel.word(selection + 0x44), target)
                expect(f"{label} flags", duel.word(selection + 0x48), flags | active << 27)
                expect(f"{label} field unchanged", duel.word(field), card)
        duel.store(field, 0)
    duel.store(response, 0)
    for name, args in (("Duel_QueueFieldTransfer", (0, 11, 0)), ("Duel_QueueFieldSlotToGraveyard", (1, 11))):
        before = duel.cpu.mem_read(selection, 0x4C)
        previous = duel.word(mask)
        for offset in (0x1694, 0x1698):
            duel.store(duel.players + offset, 1)
        duel.call(name, SOURCE, *args)
        expect(f"{name} reset", duel.cpu.mem_read(duel.players + 0x1694, 8), bytes(8))
        expect(f"{name} mask preserved", duel.word(mask), previous)
        expect(f"{name} request preserved", duel.cpu.mem_read(selection, 0x4C), before)


def check_transfers(duel, return_target, banish):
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
                if banish and cid == TYPHOON:
                    transfer = (15, 0)
                expect(f"{label} destination", (duel.word(selection + 0x44), duel.word(selection + 0x48)), transfer)
                expect(f"{label} source", duel.cpu.mem_read(selection + 0x20, len(source)), source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--banish-target", action="store_true", help="expect Typhoon to banish its target")
    mode.add_argument("--return-target", action="store_true", help="expect Typhoon to return its target to hand")
    args = parser.parse_args()
    for root in args.links:
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        files = pac.nitrofs_files(rom)
        duel = Opening(root, dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"])))
        check_links(root, duel, overlays(rom))
        check_queue(duel, args.banish_target)
        check_transfers(duel, args.return_target, args.banish_target)
        target = "banish" if args.banish_target else "hand" if args.return_target else "graveyard"
        print(f"{root} destruction OK: 206 effect rows, {sum(map(len, CALLS.values()))} fixed calls plus hand action, Typhoon {target}")


if __name__ == "__main__":
    main()
