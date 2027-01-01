"""Check both AI type votes and a staged DNA Surgery request through the field update."""

import argparse
import struct
from pathlib import Path

import pac
from check_ai_attributes import REGISTRY, place
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import RETURN, expect
from check_dna_surgery import LAQUARI
from check_duel_ai import DEALS, Decision
from check_field_value import DNA, OVERRIDE, command, consume, slot
from check_last_turn import STRIDE, instance

DRAGON, ZOMBIE, DINOSAUR, BEAST_WARRIOR, DIVINE_BEAST = 1, 2, 9, 12, 22
SOLIDARITY = 0x2098
BUSTER_BLADER, VAMPIRE_GENESIS = 0x1377, 0x1895
LORD_OF_D, TAIL_SWIPE, BIG_EVOLUTION_PILL = 0x128B, 0x1AA6, 0x1AA3


def stage_tie(m):
    """Replace four Dinosaur votes and two abstentions with six Dragon votes."""
    player = m.players + STRIDE
    deck = [player + 0x304 + 4 * i for i in range(m.word(player + 16))]
    voters = [p for p in deck if m.word(p) & 0x3FFF in (TAIL_SWIPE, BIG_EVOLUTION_PILL)]
    expect("Dinosaur votes in main deck", len(voters), 4)
    others = [p for p in deck if not m.call("DuelAI_GetFieldRacePreference", m.word(p) & 0x3FFF, 1)]
    for p, cid in zip(voters + others[:2], [BUSTER_BLADER] * 3 + [LORD_OF_D] * 3, strict=True):
        card = m.word(p)
        row = m.addr[REGISTRY] + instance(card) * 8
        expect("registered deck card", m.word(row) & 0x3FFF, card & 0x3FFF)
        m.store(p, card & ~0x3FFF | cid)
        m.store(row, m.word(row) & ~0x3FFF | cid)
    votes = []
    for i in range(1, 512, 2):
        cid = m.word(m.addr[REGISTRY] + 8 * i) & 0x3FFF
        if cid and (vote := m.call("DuelAI_GetFieldRacePreference", cid, 1)):
            votes.append(vote)
    expect("registered votes including the extra deck", sorted(votes), [1 << DRAGON] * 6 + [1 << DINOSAUR] * 6)


def check_request(m, high):
    m.events.clear()
    m.store(m.addr["gDuelControlModes"] + 4, 1)
    place(m, 0, 2, LAQUARI, 2)
    tag = place(m, 1, 7, DNA, 7)
    stage_tie(m)
    choice = DINOSAUR if high else DRAGON
    request = RETURN - 0x900
    m.cpu.mem_write(request, struct.pack("<HBB8xH22x", DNA, 1, 7, tag))
    m.store(m.addr["data_ov003_0229a9fc"] + 0x50, request)
    expect("start request", m.call("Duel_SelectEffectRace", request), 0)
    m.call("func_ov003_0225cd44")
    work = m.addr["data_ov003_0229deac"] + 0x5104
    expect("type job", tuple(m.word(work + i) for i in (0, 4, 44)), (0x3EB, DNA, 0xFFFFFFFF))
    for _ in range(32):
        if m.call("func_ov003_0226ad8c", limit=5000000):
            break
    else:
        raise SystemExit("AI type job timed out")
    expect("completed AI reply", (m.word(work), m.word(m.addr["gDuelState"] + 0x3134)), (0, choice))
    m.call("func_ov003_0225cd44")
    expect("no manual prompt", m.events, [])
    expect("resume trap", m.call("Duel_SelectEffectRace", request), 0)
    expect("logged type", struct.unpack("<HH", m.cpu.mem_read(request + 18, 4)), (1, choice))
    command(m, 0x8039, 7, choice, 0)
    consume(m, slot(m, 1, 7), choice)
    expect("announcement", m.call("Duel_SelectEffectRace", request), 0)
    command(m, 0x8008, 3, choice, 0)
    expect("complete", m.call("Duel_SelectEffectRace", request), 1)
    expect("printed Laquari", m.call("Card_GetRace", LAQUARI), BEAST_WARRIOR)
    expect("opposing Laquari", m.call("Duel_GetFieldRace", 0, 2), choice)


def check_votes(m, high):
    registry = m.addr[REGISTRY]

    def dna(mask=6, side=1, allow_none=0):
        return m.call("DuelAI_ChooseDnaRace", side, DNA, mask, allow_none, limit=5000000)

    def grave(mask=6):
        return m.call("DuelAI_ChooseGraveyardRace", 1, OVERRIDE, mask, 0, limit=5000000)

    m.cpu.mem_write(registry, bytes(512 * 8))
    tie = ZOMBIE if high else DRAGON
    expect("empty vote", dna(), tie)
    expect("no eligible type", dna(0), 0xFFFFFFFF)
    expect("zero outside the mask", dna(0, allow_none=1), 0)
    expect("zero can tie", dna(6, allow_none=1), ZOMBIE if high else 0)
    expect("ignore Spell and Trap bits", dna(0x1800000), 0xFFFFFFFF)
    expect("last type", dna(1 << DIVINE_BEAST), DIVINE_BEAST)
    m.store(registry, BUSTER_BLADER)
    m.store(registry + 2 * 8, 0x0FF9)  # Castle of Dark Illusions
    expect("skip instance zero", dna(side=0), ZOMBIE)
    m.store(registry + 8, 0xC000C000 | BUSTER_BLADER)
    expect("Dragon majority", dna(), DRAGON)
    m.store(registry + 511 * 8, 0x0FF9)
    expect("equal positive votes", dna(), tie)
    expect("one eligible type", dna(1 << ZOMBIE), ZOMBIE)
    m.store(registry + 3 * 8, 0x0FF9)
    expect("Zombie majority", dna(), ZOMBIE)
    expect("exclude winner", dna(1 << DRAGON), DRAGON)
    m.store(registry + 511 * 8, VAMPIRE_GENESIS)
    expect("independent graveyard tie", grave(), DRAGON)
    m.store(registry + 3 * 8, VAMPIRE_GENESIS)
    expect("graveyard majority", grave(), ZOMBIE)

    # Solidarity looks at the acting player's graveyard before counting votes.
    m.cpu.mem_write(slot(m, 1, 6), struct.pack("<5I", SOLIDARITY, 8, 1, 0, 0))
    player = m.players + STRIDE
    m.store(player + 0x14, 2)
    m.store(player + 0x55C, LAQUARI)
    m.store(player + 0x560, DNA)
    mask = 6 | (1 << BEAST_WARRIOR)
    expect("one monster type and a trap", dna(mask), BEAST_WARRIOR)
    expect("only type excluded", dna(), DRAGON)
    m.store(player + 0x560, BUSTER_BLADER)
    expect("mixed graveyard", dna(mask), DRAGON)
    m.store(player + 0x14, 1)
    m.cpu.mem_write(slot(m, 1, 6), bytes(20))
    expect("no Solidarity", dna(mask), DRAGON)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--high-tie", action="store_true", help="expect the highest eligible type on ties")
    args = parser.parse_args()
    deal = next(d for d in DEALS if d.seed == 44967)
    for root in args.roots:
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        files = pac.nitrofs_files(rom)
        _, recorder, decks = prepare_encounter(root, files, NARUMI, NARUMI.stem, first=1, seed=deal.seed)
        m = Decision(root, rom, recorder)
        m.decide(decks, deal, local=True)
        check_request(m, args.high_tie)
        check_votes(m, args.high_tie)
        winner = "Dinosaur" if args.high_tie else "Dragon"
        print(f"{root}: DNA Surgery ARM OK, 6-6 tie -> {winner}, Solidarity and graveyard controls OK")


if __name__ == "__main__":
    main()
