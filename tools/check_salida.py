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
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

SEED = 201
PLAYER = (4772, 5505, 8055, 7199, 8440)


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


def check_activation(root, rom, files, stem, hand, slot, tick, packed_size, *, mode=0):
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
        row = duel.addr["gDuelAIMainRules"] + 40 * 8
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
        callbacks = [("callback", 5328, 40)]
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
        check_modes(duel)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path, help="PAC build with only row 23 redirected to Rossi")
    parser.add_argument("--mode", type=int, choices=(0, 6, 39), default=0, help="expected Reinforcement rule mode")
    args = parser.parse_args()
    rom = (args.link / "yugioh2011_eur.nds").read_bytes()
    files = pac.nitrofs_files(rom)
    edited = pac.nitrofs_files(args.rom.read_bytes()) if args.rom else None
    changed = redirect(files, ROSSI, edited, target=SALIDA)
    slot, tick = (0, 86) if args.mode == 39 else (1, 85)
    check_activation(args.link, rom, files, SALIDA.stem, (6782, 5328, 5323, 5503, 5323, 5799),
                     slot, tick, 69, mode=args.mode)
    check_activation(args.link, rom, changed, ROSSI, (7425, 5355, 5355, 5537, 4965, 6642), 3, 76, 68)
    spell = "Future Fusion" if args.mode == 39 else "Reinforcement of the Army"
    print(f"{args.link} OK: Salida Noula, seed 201, mode {args.mode}, {spell}, Rossi control Terraforming, same player hand")


if __name__ == "__main__":
    main()
