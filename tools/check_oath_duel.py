"""Follow Narumi's first Archfiend's Oath decision from an edited YDC through the top card transfer."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import DECK, NARUMI, prepare_encounter
from check_display_cells import expect
from check_duel_ai import ANSWER, FOSSIL_DIG, JURASSIC_WORLD, Decision
from check_last_turn import STRIDE, answer_prompt, instance
from check_oath import OATH

SEED = 74
IGUANON = 8239
PLAYER_HAND = (5419, 6601, 6601, 8440, 5505)
NARUMI_HAND = (8097, 8098, OATH, IGUANON, 8398, 6818)


def oath_files(rom, path):
    return spell_files(rom, path, OATH)


def spell_files(rom, path, cid):
    """Check the entire PAC build against the matching mod link with one card replaced."""
    files = pac.nitrofs_files(rom)
    members = dict(pac.parse_pac(files[DECK]))
    name = NARUMI.stem.lower() + ".ydc"
    raw = bytearray(members[name])
    expect("Narumi main count", struct.unpack_from("<H", raw, 8), (40,))
    expect("Fossil Dig in slots 21 and 22", struct.unpack_from("<2H", raw, 52), (FOSSIL_DIG, FOSSIL_DIG))
    struct.pack_into("<H", raw, 52, cid)
    members[name] = bytes(raw)
    edited = pac.pack_pac(list(members.items()))
    expect("same deck archive size", len(edited), len(files[DECK]))
    expect("unique deck archive", rom.count(files[DECK]), 1)
    expect("only Narumi's first Fossil Dig changed", path.read_bytes() == rom.replace(files[DECK], edited), True)
    return {**files, DECK: edited}


def check_link(root, path, outcome, fixed):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    files = oath_files(rom, path)
    encounter = NARUMI._replace(turn_option=1) if fixed else NARUMI
    config, recorder, decks = prepare_encounter(root, files, encounter, NARUMI.stem, first=1, seed=SEED)
    if fixed:
        expect("fixed story seed", struct.unpack_from("<I", config, 0x460), (SEED,))
    lengths = struct.unpack("<2H", recorder.cpu.mem_read(recorder.log + 0x238, 4))
    m = Decision(root, rom, recorder, extra=0x240 + sum(lengths) + 3 - 0x2C8)
    m.play(decks, 0, first=1, seed=SEED, expired=False)
    m.advance(64)
    player = m.players + STRIDE
    deck = player + 0x304
    top = m.word(deck)
    expect("top card", top & 0x3FFF, JURASSIC_WORLD)
    for base, hand in ((m.players, PLAYER_HAND), (player, NARUMI_HAND)):
        expect("hand size", m.word(base + 12), len(hand))
        expect("opening hand", tuple(m.word(base + 0x124 + 4 * i) & 0x3FFF for i in range(len(hand))), hand)
    expect("opponent LP and deck", (m.word(player), m.word(player + 16)), (8000, 34))

    # The AI plays the continuous spell before it decides whether to pay for the effect.
    events = m.advance(108)
    expect("spell announcement", (94, (72, 1, OATH, 1)) in events, True)
    expect("placement", (102, (34, 16399, OATH, 7)) in events, True)
    expect("response to placement", events[-1], (108, (54, 3, 1, 0)))
    answer_prompt(m, False)
    m.advance(154)
    expect("Oath rule evaluated", ("callback", OATH, 765) in m.trace, True)
    accepted = outcome != "pass"
    expect("effect choice", (ANSWER, (1, 7, 0, 3)) in m.trace, accepted)
    if not accepted:
        m.advance(171)
        expect("no cost or movement", (m.word(player), m.word(player + 16), m.word(deck)), (8000, 34, top))
        return

    events = m.advance(168)
    expect("LP payment", (161, (77, 1, 0xFFFFFE0C, 2)) in events, True)
    expect("paid once", (m.word(m.players), m.word(player)), (8000, 7500))
    declared = JURASSIC_WORLD if outcome == "hit" else IGUANON
    expect("declared card", m.word(m.players + 0x3134), declared)
    expect("response to declaration", events[-1], (168, (54, 1, 1, 1)))
    answer_prompt(m, False)
    expect("response to effect", m.advance(171)[-1], (171, (54, 3, 1, 0)))
    answer_prompt(m, False)
    events = m.advance(186)
    expect("reveal", events[-1], (186, (25, 1, 13, 2)))
    expect("same top instance", m.word(deck), top)
    if outcome == "keep":
        expect("no pending transfer", m.word(m.queue + 8), 0)
        expect("kept deck", (m.word(player + 16), m.word(player + 20)), (34, 0))
        return
    events = m.advance(189)
    hit = outcome == "hit"
    expect("transfer", events[-1], (189, (26, instance(top), 27, 343 if hit else 16413)))
    expect("hand, deck and graveyard", struct.unpack("<3I", m.cpu.mem_read(player + 12, 12)), (5 + hit, 33, int(not hit)))
    expect("destination", m.word(player + (0x124 + 5 * 4 if hit else 0x55C)), top)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("rom", type=Path, help="PAC ROM with Oath replacing Narumi's first Fossil Dig")
    parser.add_argument("--outcome", choices=("pass", "miss", "hit", "keep"), default="miss")
    parser.add_argument("--fixed", action="store_true", help="also check the story settings for melonDS")
    args = parser.parse_args()
    check_link(args.link, args.rom, args.outcome, args.fixed)
    print(f"{args.link} Narumi OK: seed {SEED}, Archfiend's Oath in zone 7, {args.outcome}")


if __name__ == "__main__":
    main()
