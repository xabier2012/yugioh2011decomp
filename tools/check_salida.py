"""Compare Salida Noula's first activation with her original deck and Rossi's.

Run tools/check_salida.py build/eur with an optional --rom for the row 23 edit.
Both deals use the linked story selection, deck loader, recorder and duel AI.
The test fixes the seed and first side and supplies no hand choice.
"""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import ROSSI, SALIDA, prepare_encounter, redirect
from check_display_cells import ARGS, RETURN, expect
from check_duel_ai import ANSWER, DRAW, Decision
from check_last_turn import answer_prompt, instance
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

SEED = 201
PLAYER = (4772, 5505, 8055, 7199, 8440)


def check_materials(duel, first):
    """Compare every linked lookup with a linear scan of the two recipe tables."""
    recipes = {}
    reverse = {}
    for name, count, width in (("gDuelFusionShort", 161, 4), ("gDuelFusionLong", 5, 6)):
        data = duel.cpu.mem_read(duel.addr[name], count * width * 2)
        previous = 0
        for cid, *materials in struct.iter_unpack(f"<{width}h", data):
            expect("sorted unique fusion CID", cid > previous and cid not in recipes, True)
            previous = cid
            if materials[-1] == 0:
                materials.pop()
            expect(f"positive materials for {cid}", min(materials) > 0, True)
            recipes[cid] = materials
            for key in set(materials):
                reverse.setdefault(key, []).append(cid)

    expect("Arcana Knight Joker", recipes[6454], [first, 5559, 5558])
    for cid, materials in recipes.items():
        expect(f"material count for {cid}", duel.call("Duel_GetFusionMaterialCount", cid), len(materials))
        for index, key in enumerate(materials):
            expect(f"material {index} for {cid}", duel.call("Duel_GetFusionMaterial", cid, index), key)
    expect("missing fusion", duel.call("Duel_GetFusionMaterialCount", 0), 0)
    expect("missing material", duel.call("Duel_GetFusionMaterial", 0, 0), 0)
    out = RETURN - 0x400
    for key in reverse.keys() | {0, 5503, 5581, 0x7FFF}:
        expected = reverse.get(key, [])
        duel.store(out + 4 * len(expected), 0xFFFFFFFF)
        expect(f"fusion count for {key}", duel.call("Duel_ListFusionsForMaterial", key, out), len(expected))
        expect(f"fusion list for {key}", [duel.word(out + i * 4) for i in range(len(expected))], expected)
        expect("end of list", duel.word(out + 4 * len(expected)), 0xFFFFFFFF)

    active = duel.addr["data_ov003_0229abfc"] + 0x68
    saved = duel.word(active)
    for cid in (6734, 7403, 8413, 6454, 0):
        duel.store(active, cid)
        expect(f"variable recipe {cid}", duel.call("Duel_IsVariableMaterialFusion"), int(cid in (6734, 7403, 8413)))
    duel.store(active, saved)


def check_resolution(duel, tick, first):
    """Decline the response. Leave both target selection and material choice to the AI."""
    player = duel.players + 0xB3C
    deck = player + 0x304
    counts = player + 12
    before = list(struct.unpack("<34I", duel.cpu.mem_read(deck, 136)))
    hand = bytes(duel.cpu.mem_read(player + 0x124, 20))
    expect("hand, deck, graveyard and extra", struct.unpack("<4I", duel.cpu.mem_read(counts, 16)), (5, 34, 0, 3))
    expect("response prompt", duel.advance(tick + 9)[-1], (tick + 9, (4, 5, 0, 0)))
    duel.call("func_ov003_0224c4cc", 5)
    expect("response", duel.advance(tick + 11), [(tick + 11, (54, 3, 1, 4))])
    answer_prompt(duel, False)
    duel.advance(tick + 25)
    state = duel.addr["data_ov003_0229abfc"]
    expect("fusion CID, instance and count", struct.unpack("<3I", duel.cpu.mem_read(state + 0x68, 12)), (6454, 83, 3))
    materials = duel.addr["data_ov003_0229ac80"]
    expect("selected materials", struct.unpack("<3I", duel.cpu.mem_read(materials, 12)), (first, 5559, 5558))

    events = duel.advance(tick + 56)
    slots = (6, 19, 21) if first == 5503 else (6, 0, 19)
    sent = tuple(before[index] for index in slots)
    expected = (5559, 5558, 5503) if first == 5503 else (5559, 5581, 5558)
    expect("cards sent", tuple(word & 0x3FFF for word in sent), expected)
    expect("material moves", [(t - tick, e[1]) for t, e in events if e[0] == 26],
           [(44 + 4 * i, instance(word)) for i, word in enumerate(sent)])
    expect("graveyard", struct.unpack("<3I", duel.cpu.mem_read(player + 0x55C, 12)), sent)
    expect("final counts", struct.unpack("<4I", duel.cpu.mem_read(counts, 16)), (5, 31, 3, 3))
    expect("unchanged hand", duel.cpu.mem_read(player + 0x124, 20), hand)
    expect("remaining deck", sorted(struct.unpack("<31I", duel.cpu.mem_read(deck, 124))),
           sorted(word for i, word in enumerate(before) if i not in slots))


def check_modes(duel):
    """Probe the call boundary separately, after the real activation."""
    seen = []
    card = RETURN - 0x100
    arg = card + 0x40

    def observe(cpu, pc, size, name):
        seen.append((name, *(cpu.reg_read(reg) for reg in ARGS)))
        cpu.reg_write(ARGS[0], 17 if name == "DuelAI_GetEffectArgument" else 23)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name in ("DuelAI_GetEffectArgument", "func_ov005_023685b0"):
        pc = duel.addr[name]
        duel.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
    for cid, flip in ((5328, 0), (8978, 1)):
        duel.cpu.mem_write(card, struct.pack("<HBB2xB29x", cid, 1, 11, flip))
        for mode in (0, 5, 6, 7, 39, 16383):
            seen.clear()
            expect("forwarded result", duel.call("DuelAI_CheckEffectMode", card, 0, mode), 23)
            expect("default argument", [entry[:2] for entry in seen[:-1]], [("DuelAI_GetEffectArgument", card)])
            expect("effective mode", seen[-1], ("func_ov005_023685b0", 1 ^ flip, max(6, mode), cid, 17))
        seen.clear()
        duel.store(arg, 42)
        expect("explicit argument", duel.call("DuelAI_EvaluateEffectMode", card, 5, arg), 23)
        expect("no lookup or clamp", seen, [("func_ov005_023685b0", 1 ^ flip, 5, cid, 42)])


def check_fusion(duel):
    """Probe the linked callbacks after the real duel. Stop at the two external calls."""
    card = RETURN - 0x100
    other = card + 0x30
    cursor = other + 0x30
    state = duel.addr["data_ov003_0229abfc"] + 0x74
    counts = duel.addr["data_ov003_0229acac"]
    duel.store(duel.addr["data_ov003_022c572c"] + 0x70, cursor)
    duel.store(state, 0xABCD)
    seen = []

    def observe(cpu, pc, size, name):
        if name == "func_ov003_022325b5_unk":
            seen.append(("lookup", cpu.reg_read(ARGS[0]), duel.word(state)))
            value = 7
        else:
            seen.append(("evaluate", *(cpu.reg_read(reg) for reg in ARGS[:3]), duel.word(state)))
            value = result
        cpu.reg_write(ARGS[0], value)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name in ("func_ov003_022325b5_unk", "func_ov005_023139d1_unk"):
        pc = duel.addr[name]
        duel.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)

    # Check the one-based cursor, the per-side bound and the independent limit of 16.
    for indexed, flip, index, count, result, after in (
        (False, 0, 9, 3, 5, 9),
        (True, 0, 0, 3, 0, 2),
        (True, 1, 2, 3, 0, 3),
        (True, 1, 3, 3, 0, 0),
        (True, 0, 15, 20, 0, 16),
        (True, 0, 16, 20, 0, 0),
        (True, 0, 2, 3, 5, 0),
    ):
        seen.clear()
        name = "DuelAI_CheckIndexedFusion" if indexed else "DuelAI_CheckFusion"
        cid = 0x1F06 if indexed else 0x1A7E
        duel.cpu.mem_write(card, struct.pack("<HBB2xB29x", cid, 1, 11, flip))
        duel.store(counts + flip * 0xB3C, 0)
        duel.store(counts + (1 ^ flip) * 0xB3C, count)
        duel.cpu.mem_write(cursor + 6, struct.pack("<H", index))
        flags = (0x10000000 | (max(1, index) - 1)) if indexed else 0
        expect("fusion result", duel.call(name, card, other, 17), result)
        expect("fusion arguments", seen, [("lookup", cid, 0xABCD), ("evaluate", card, other, flags, 7)])
        expect("restored fusion state", duel.word(state), 0xABCD)
        expect("fusion cursor", duel.cpu.mem_read(cursor + 6, 2), struct.pack("<H", after))


def check_activation(root, rom, files, stem, hand, slot, tick, packed_size, *, mode=0, fusion_first=False,
                     first_material=5503):
    _, recorder, decks = prepare_encounter(root, files, SALIDA, stem, first=1, seed=SEED)
    lengths = struct.unpack("<2H", recorder.cpu.mem_read(recorder.log + 0x238, 4))
    expect("packed player and opponent lengths", lengths, (67, packed_size))
    # The first action is three bytes after both variable-length deck records.
    cursor = 0x240 + sum(lengths) + 3
    duel = Decision(root, rom, recorder, extra=cursor - 0x2C8)
    expect("story controllers", (duel.word(duel.modes), duel.word(duel.modes + 4)), (0, 1))
    duel.play(decks, 0, first=1, seed=SEED, expired=False)
    events = duel.advance(64)
    expect("automatic draw", duel.trace, [(ANSWER, DRAW)])
    for side, cards in enumerate((PLAYER, hand)):
        player = duel.players + side * 0xB3C
        expect("hand size", duel.word(player + 12), len(cards))
        words = tuple(duel.word(player + 0x124 + 4 * i) for i in range(len(cards)))
        expect("cards after draw", tuple(word & 0x3FFF for word in words), cards)
    if stem == SALIDA.stem:
        rules = duel.addr["gDuelAIMainRules"]
        row = rules + (84 if fusion_first else 40) * 8
        fusion = rules + (40 if fusion_first else 84) * 8
        expect("Future Fusion rule", duel.word(fusion), 6782 | (15 << 14))
        expect("fusion callback", duel.word(fusion + 4), duel.addr["DuelAI_CheckFusion"] | 1)
        expect("Reinforcement rule", duel.word(row), 5328 | (15 << 14) | (mode << 18))
        expect("mode callback", duel.word(row + 4), duel.addr["DuelAI_CheckEffectMode"] | 1)
    cid = hand[slot]
    events += duel.advance(tick)
    choice = (1, 11, slot, 3)
    expect("first hand decision", [row[1] for row in duel.trace if row[0] == ANSWER], [DRAW, choice])
    spells = [5328, 6782] if mode == 39 else [cid]
    expect("evaluated spells", [row for row in duel.trace if row[0] == "evaluate"],
           [("evaluate", spell, 2) for spell in spells])
    if stem == SALIDA.stem:
        callbacks = [("callback", 6782 if fusion_first else 5328, 40)]
        if mode == 39:
            callbacks.append(("callback", 6782, 84))
        expect("main rules in order", [row for row in duel.trace if row[0] == "callback"], callbacks)
    end = duel.word(duel.game + 0x1C78)
    # The slot-zero activation uses a shorter record in this deal.
    action = bytes.fromhex("83 03 B1") if slot == 0 else struct.pack("<HH", 0x381, 0x17 + 64 * slot)
    stream = bytes.fromhex("88 01 86 88 00 08 00") * 3 + action
    expect("recorded action length", end - duel.cursor, len(stream))
    expect("recorded actions", bytes(duel.cpu.mem_read(duel.cursor, len(stream))), stream)
    events += duel.advance(tick + 14)
    expect("first activation", [(t, e[:3]) for t, e in events if e[0] == 34], [(tick + 14, (34, 16399, cid))])
    if stem == SALIDA.stem:
        if cid == 6782:
            check_resolution(duel, tick + 14, first_material)
        check_materials(duel, first_material)
        check_modes(duel)
        check_fusion(duel)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path, help="PAC build with only row 23 redirected to Rossi")
    edit = parser.add_mutually_exclusive_group()
    edit.add_argument("--mode", type=int, choices=(0, 6, 39), default=0, help="expected Reinforcement rule mode")
    edit.add_argument("--fusion-first", action="store_true", help="expect main rules 40 and 84 swapped")
    parser.add_argument("--dark-blade", action="store_true", help="expect Dark Blade in place of Queen's Knight")
    args = parser.parse_args()
    if args.dark_blade and not (args.fusion_first or args.mode == 39):
        parser.error("--dark-blade requires --fusion-first or --mode 39")
    rom = (args.link / "yugioh2011_eur.nds").read_bytes()
    files = pac.nitrofs_files(rom)
    edited = pac.nitrofs_files(args.rom.read_bytes()) if args.rom else None
    changed = redirect(files, ROSSI, edited, target=SALIDA)
    slot = 0 if args.fusion_first or args.mode == 39 else 1
    tick = 86 if args.mode == 39 else 85
    check_activation(args.link, rom, files, SALIDA.stem, (6782, 5328, 5323, 5503, 5323, 5799),
                     slot, tick, 69, mode=args.mode, fusion_first=args.fusion_first,
                     first_material=5581 if args.dark_blade else 5503)
    check_activation(args.link, rom, changed, ROSSI, (7425, 5355, 5355, 5537, 4965, 6642), 3, 76, 68)
    if slot == 0:
        print("Arcana Knight Joker OK: three cards sent, top", "King's Knight" if args.dark_blade else "Queen's Knight")
    spell = "Future Fusion" if slot == 0 else "Reinforcement of the Army"
    print(f"{args.link} OK: Salida Noula, seed 201, mode {args.mode}, {spell} on update {tick + 14}, "
          "Rossi control Terraforming, same player hand")


if __name__ == "__main__":
    main()
