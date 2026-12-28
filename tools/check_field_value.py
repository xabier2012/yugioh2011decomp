"""Run field value commands from the race prompt to Dragon Ravine scoring in linked ARM code."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import ARGS, RETURN, expect
from check_dragon_ravine import DARKSPEAR, RAVINE, check_pair_choice, observe_scores
from check_duel_ai import DEALS, Decision
from check_duel_opening import Opening
from duel_state import query_state

OVERRIDE, DNA, VIRUS, WORLD = 0x0EB4, 0x1357, 0x161C, 0x1EB1
TRAP_CHOICE = 7


def slot(duel, side, zone):
    return duel.players + side * 0xB3C + 0x34 + 20 * zone


def command(duel, *expected):
    expect("one pending command", duel.word(duel.queue + 8), 1)
    expect("command", struct.unpack("<4H", duel.cpu.mem_read(duel.commands, 8)), expected)


def consume(duel, address, value):
    duel.events.clear()
    duel.call("func_ov003_021c4028")
    expect("effect value", duel.word(address + 12), value)
    expect("display event", duel.events, [(38, 0, 0, 0)])
    expect("queue drained", (duel.word(duel.queue + 8), duel.word(duel.queue + 12)), (0, 0))


def check_commands(duel):
    for side in (0, 1):
        flag = side << 15
        address = slot(duel, side, 5)
        guards = [slot(duel, side, 6), slot(duel, 1 - side, 5)]
        for guard in guards:
            duel.store(guard + 12, 0x12345678)
        duel.call("Duel_QueueFieldValue", side, 0x405, 0x1234FFFF)
        command(duel, flag | 57, 5, 0xFFFF, 0x1234)
        consume(duel, address, 0x1234FFFF)
        duel.call("Duel_QueueFieldValueAdd", side, 0x405, 0xFFEE0002)
        command(duel, flag | 57, 0x105, 2, 0xFFEE)
        consume(duel, address, 0x12230001)
        # Any nonzero upper byte requests addition.
        duel.call("func_ov003_021c3bc8", flag | 57, 0x8005, 1, 0)
        consume(duel, address, 0x12230002)
        for guard in guards:
            expect("untouched slot", duel.word(guard + 12), 0x12345678)
    duel.store(duel.setup + 8, 3)
    duel.call("Duel_QueueFieldValue", 0, 5, 1)
    expect("mode 3", duel.word(duel.queue + 8), 0)
    duel.store(duel.setup + 8, 0)
    duel.store(duel.queue + 8, 256)
    duel.call("Duel_QueueFieldValueAdd", 0, 5, 1)
    expect("full queue", duel.word(duel.queue + 8), 256)


def check_selection(duel, side, cid, trigger):
    """Supply a controlled effect request and local answer. Execute the real table callback."""
    monster = cid == VIRUS
    choice = 14 if monster else TRAP_CHOICE
    zone = 0 if monster else 5
    request = RETURN - 0x900
    address = slot(duel, side, zone)
    duel.cpu.mem_write(address, struct.pack("<5I", cid, 7, 1, 0, 0))
    duel.cpu.mem_write(request, struct.pack("<HBBxB6xH22x", cid, side, zone, 3 if monster else 0, 3))
    row = duel.call("func_ov003_0224a118", request)
    table = "data_ov003_02279d74" if monster else "data_ov003_0227e64c"
    expect("effect row", row, duel.addr[table] + 24 * {OVERRIDE: 91, DNA: 230, VIRUS: 138}[cid])
    entry = duel.word(row + 20)
    expect("race callback", entry, duel.addr["func_ov003_02236619_unk"] | 1)

    def phase():
        duel.cpu.reg_write(ARGS[0], request)
        return duel.call_entry(entry)

    duel.events.clear()
    expect("request", phase(), 0)
    prompt = duel.addr["gDuelFieldSelection"] + 0x4C
    expect("selection", struct.unpack("<5I", duel.cpu.mem_read(prompt, 20)), (0, 1, side, 6, 0))
    duel.call("func_ov003_0225cd44")
    expect("local prompt", duel.events, [(54, 6, 241, 0x4000 if monster else 0xFFFFFFFF)])
    duel.store(query_state(duel.addr) + 0x34, choice)
    duel.call("func_ov003_0225cd44")
    expect("record", phase(), 0)
    expect("answer", struct.unpack("<2H", duel.cpu.mem_read(request + 0x12, 4)), (1, choice))
    expect("before dispatch", duel.word(address + 12), 0)
    flag = side << 15
    if monster:
        expect("monster skips field write", duel.word(duel.queue + 8), 0)
    else:
        command(duel, flag | 57, zone, choice, 0)
        consume(duel, address, choice)
    expect("announce", phase(), 0)
    command(duel, flag | 8, 3, choice, 0)
    expect("finish", phase(), 1)
    expect("graveyard race", duel.call("Duel_GetGraveyardRace", DARKSPEAR), choice if cid == trigger else 1)
    expect("spell", duel.call("Duel_GetGraveyardRace", RAVINE), 23)


def run(root, dna_graveyard):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    files = pac.nitrofs_files(rom)
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    check_commands(Opening(root, cards))
    trigger = DNA if dna_graveyard else OVERRIDE
    check_selection(Opening(root, cards), 0, VIRUS, trigger)
    for cid in (OVERRIDE, DNA):
        duel = Opening(root, cards)
        check_selection(duel, 1, cid, trigger)
        for order in (7, 8):
            duel.cpu.mem_write(slot(duel, 0, 10), struct.pack("<5I", WORLD, order, 1, 0, 0))
            race = TRAP_CHOICE if order == 7 and cid == trigger else 2
            expect("Zombie World", duel.call("Duel_GetGraveyardRace", DARKSPEAR), race)

        deal = next(d for d in DEALS if d.seed == 44967)
        _, recorder, decks = prepare_encounter(root, files, NARUMI, NARUMI.stem, first=1, seed=deal.seed)
        duel = Decision(root, rom, recorder)
        duel.decide(decks, deal, local=True)
        check_selection(duel, 0, cid, trigger)
        check_pair_choice(duel, observe_scores(duel), RAVINE, DARKSPEAR, special=cid != trigger)
    print(f"{root} OK: command 57, race selection, graveyard key {trigger:#06x} and Dragon Ravine scores")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--dna-graveyard", action="store_true", help="expect DNA Surgery as the graveyard key")
    args = parser.parse_args()
    for root in args.links:
        run(root, args.dna_graveyard)


if __name__ == "__main__":
    main()
