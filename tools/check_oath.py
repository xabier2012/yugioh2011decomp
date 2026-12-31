"""Check Archfiend's Oath from the AI rule and a staged name request to the top card's destination."""

import argparse
import struct
from pathlib import Path

import pac
from check_ai_attributes import place
from check_deck_redirect import NARUMI, SALIDA, prepare_encounter
from check_display_cells import RETURN, expect
from check_duel_ai import DEALS, Decision
from check_last_turn import STRIDE, instance
from check_salida import check_target_calls
from check_shift import EFFECT_TABLES
from check_traps import FORTRESS

OATH = 0x169D
MAGICIAN, ART_2, ART_4 = 0x0FC9, 0x142D, 0x0F0B
DINO, PTERA, VELO = 8563, 8238, 8097
SELECT = "Duel_SelectEffectName"
RESOLVE = "Duel_ResolveArchfiendsOath"


def check_rule(m, threshold):
    row = m.addr["gDuelAIMainRules"] + 765 * 8
    expect("Oath rule", m.word(row), OATH | 3 << 14)
    expect("rule pointer", m.word(row + 4), m.addr["DuelAI_CheckArchfiendsOath"] | 1)
    entry = RETURN - 0x900
    for side in (0, 1):
        m.cpu.mem_write(entry, struct.pack("<HBB2xB29x", OATH, side, 7, 1))
        for count in (0, 19, 20, threshold - 1, threshold, 120):
            m.store(m.players + STRIDE * side + 16, count)
            m.store(m.players + STRIDE * (1 - side) + 16, 0 if count >= threshold else 120)
            expect(f"side {side}, {count} left", m.call("DuelAI_RunRule", entry, 0, row), int(count < threshold))


def check_random(m):
    state = m.players + 0x30A8
    for seed, value in ((20057, 0), (25074, 16383), (15040, 16384), (30091, 32767)):
        after = (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
        for bound in (0, 1, 2, 120):
            m.store(state, seed)
            expect("scaled draw", m.call("Duel_RandomBelow", bound), value * bound >> 15)
            expect("exactly one draw", m.word(state), after)


def check_scope(m, designator, row):
    """Keep the original answer for another mode and a different source using mode 77."""
    m.store(m.players + STRIDE + 16, 2)

    def check(cid, mode, answer, *, side=1, accepted=True):
        m.store(m.players + 0x30A8, 15040)
        result = m.call("DuelAI_RunEffectCheck", side, mode, cid, 0, 0, 0, 0, limit=8000000)
        expect("control accepted", result, int(accepted))
        expect("control answer", m.word(m.players + 0x3134), answer)
        expect("control seed", m.word(m.players + 0x30A8), 0xC000EE83 if accepted else 15040)

    check(OATH, 76, PTERA)
    check(0x15DE, 77, 8029)
    check(0x16D3, 76, 8029)
    check(0x16D3, 77, 5419 if designator or row == NARUMI.row else 8029)
    if row is None:
        return

    # Keep Narumi's deal and participant ID. Change only the resolved row,
    # then vary one field at a time around the matching setup.
    setup = m.addr["gDuelSetup"]
    expect("Narumi row", m.word(setup + 0xEC), NARUMI.row)
    m.store(setup + 0xEC, SALIDA.row)
    check(0x16D3, 77, 5419 if row == SALIDA.row else 8029)
    m.store(setup + 0xEC, row)
    check(0x16D3, 77, 8098, side=0)
    check(0x1803, 77, 0, accepted=False)
    check(0x15DE, 77, 8029)
    check(0x16D3, 76, 8029)
    for offset in (0x80, 0xBC, 0x464, 0xE8):
        expect("standard duel setup", m.word(setup + offset), 0)
        m.store(setup + offset, 1)
        check(0x16D3, 77, 8029)
        m.store(setup + offset, 0)
    m.store(setup + 0xEC, NARUMI.row)


def check_guards(m):
    """Neither an empty deck nor a blocked transfer can start a reveal, even on a hit."""
    entry = RETURN - 0x900
    for side in (0, 1):
        player = m.players + STRIDE * side
        top = m.word(player + 0x304)
        m.cpu.mem_write(entry, struct.pack("<HBB16xH14x", OATH, side, 7, top & 0x3FFF))
        m.store(player + 16, 0)
        m.call("Duel_QueueDeckReveal", side)
        expect("empty deck", m.call(RESOLVE, entry), 0)
        expect("empty queue", m.word(m.queue + 8), 0)
        m.store(player + 16, 1)
        for owner in (0, 1):
            slot = m.players + STRIDE * owner + 0x34
            m.cpu.mem_write(slot, struct.pack("<5I", FORTRESS, 1, 1, 0, 0))
            expect("blocked Oath", m.call(RESOLVE, entry), 0)
            expect("no reveal", m.word(m.queue + 8), 0)
            expect("unchanged deck", (m.word(player + 16), m.word(player + 0x304)), (1, top))
            m.cpu.mem_write(slot, bytes(20))


def check_request(m, order, seed, preferred, keep, artwork_hit=None):
    """Use three real instances from Narumi's deal and leave only two in the active deck."""
    table = m.addr["data_ov003_02275c04"] - EFFECT_TABLES[0][0] + 0x0227AB3C
    delta = m.addr["Duel_QueueDeckReveal"] - 0x021D2624
    expect("next callback stays in place", m.addr["func_ov003_0221943d_unk"], 0x0221943C + delta)
    expect("selector pointer", m.word(table + 20), m.addr[SELECT] | 1)
    expect("resolver pointer", m.word(table + 4), m.addr[RESOLVE] | 1)
    tag = place(m, 1, 7, OATH, 7)
    entry = RETURN - 0x900
    m.cpu.mem_write(entry, struct.pack("<HBB8xH22x", OATH, 1, 7, tag))
    m.store(m.addr["data_ov003_0229a9fc"] + 0x50, entry)
    player = m.players + STRIDE
    deck = player + 0x304
    cards = {card & 0x3FFF: card for card in struct.unpack("<3I", m.cpu.mem_read(deck, 12))}
    expect("first cards", tuple(cards), (DINO, PTERA, VELO))
    if artwork_hit is not None:
        # Supply raw artwork IDs without passing through the deck loader's normalization.
        for original, cid in zip((DINO, PTERA), order[:2]):
            card = cards[original] & ~0x3FFF | cid
            cards[cid] = card
            row = m.addr["data_ov003_0229c33c"] + 8 * instance(card)
            m.store(row, m.word(row) & ~0x3FFF | cid)
    m.cpu.mem_write(deck, struct.pack("<3I", *(cards[cid] for cid in order)))
    m.store(player + 16, 2)
    random = m.players + 0x30A8
    m.store(random, seed)

    # Enter the effect after the initial prompt. Let it choose the mode and queue the AI job.
    response = m.addr["gDuelResponse"]
    m.store(response, 1)
    expect("request", m.call(SELECT, entry), 0)
    expect("waiting", m.word(response), 2)
    job = m.addr["data_ov003_0229deac"] + 0x5104
    expect("AI job", [m.word(job + offset) for offset in (0, 4, 44, 48)], [0x3F1, OATH, 77, 0])
    for _ in range(32):
        if m.call("func_ov003_0226ad8c", limit=5000000):
            break
    else:
        raise AssertionError("AI declaration timed out")
    expect("job consumed", m.word(job), 0)
    after = (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
    expected = preferred if preferred in order[:2] else order[after >> 30 & 1]
    expect("one random choice", m.word(random), after)
    expect(f"declared ID for {order[:2]}", m.word(m.players + 0x3134), expected)
    expect("resume", m.call(SELECT, entry), 0)
    expect("logged name", struct.unpack("<HH", m.cpu.mem_read(entry + 18, 4)), (1, expected))
    expect("field value", struct.unpack("<4H", m.cpu.mem_read(m.commands, 8)), (0x8039, 7, expected, 0))

    # Resolve the staged effect and let the normal command dispatcher move the top instance.
    expect("resolve", m.call(RESOLVE, entry), 0)
    top = cards[order[0]]
    expect("reveal and instance", struct.unpack("<8H", m.cpu.mem_read(m.commands + 8, 16)),
           (0x8059, 13, 0, 0, 0x8028, 13, instance(top), 0xFFFE))
    hit = expected == order[0] if artwork_hit is None else artwork_hit
    stays = keep and not hit
    expect(f"queued commands for {order[0]:#x} vs {expected:#x}", m.word(m.queue + 8),
           3 if stays else 5 if hit else 4)
    # A kept card ends the effect at the reveal. Another update would start the next AI decision.
    events = m.advance(m.updates + (5 if stays else 8), limit=8000000)
    expect("reveal event", events[2][1], (25, 1, 13, 2))
    if stays:
        expect("no transfer", (len(events), m.word(m.queue + 8)), (3, 0))
        expect("kept both cards", struct.unpack("<2I", m.cpu.mem_read(deck, 8)), (top, cards[order[1]]))
    else:
        expect("new top", m.word(deck), cards[order[1]])
        expect("top card destination", m.word(player + (0x124 + 6 * 4 if hit else 0x55C)), top)
    expect("hand, deck and graveyard sizes", struct.unpack("<3I", m.cpu.mem_read(player + 12, 12)),
           (6 + hit, 1 + stays, int(not hit and not stays)))
    expect("unchanged random stream", m.word(random), after)


def check_link(root, threshold, preferred, keep, alternate, designator=False, fixed=False, row=None):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    deal = next(d for d in DEALS if d.seed == 44967)
    encounter = NARUMI._replace(turn_option=1) if fixed else NARUMI
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), encounter, NARUMI.stem, first=1, seed=deal.seed)

    def fresh():
        m = Decision(root, rom, recorder)
        m.decide(decks, deal, local=True)
        m.store(m.modes + 4, 1)
        return m

    m = fresh()
    check_random(m)
    check_scope(m, designator, row)
    check_rule(m, threshold)
    check_guards(m)
    for order, seed in (
        ((DINO, PTERA, VELO), 25074), ((DINO, PTERA, VELO), 15040),
        ((PTERA, DINO, VELO), 25074), ((PTERA, VELO, DINO), 15040),
    ):
        check_request(fresh(), order, seed, preferred, keep)
    for art, hit in ((ART_2, True), (ART_4, alternate)):
        check_request(fresh(), (MAGICIAN, art, VELO), 15040, preferred, keep, hit)
    check_target_calls(root, rom, m.addr, preferred != 0 or designator or row is not None, 0, False)
    print(f"{root} Oath OK: below {threshold}, preferred ID {preferred}, one draw, keep={keep}, alternate={alternate}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--threshold", type=int, default=20)
    parser.add_argument("--prefer-dino", action="store_true", help="expect Jurrac Dino when available")
    parser.add_argument("--keep-miss", action="store_true", help="expect a miss to leave the card on top")
    parser.add_argument("--alternate-art", action="store_true", help="compare base IDs before following name rings")
    designator = parser.add_mutually_exclusive_group()
    designator.add_argument("--designator-row", type=int, choices=(NARUMI.row, SALIDA.row),
                            help="expect the 0x152B guess only for this opponent deck list row")
    designator.add_argument("--designator-hit", action="store_true", help="expect only D.D. Designator to guess 0x152B")
    parser.add_argument("--fixed", action="store_true", help="expect Narumi to start the story duel")
    args = parser.parse_args()
    if not 1 <= args.threshold <= 120:
        parser.error("threshold must be between 1 and 120")
    for root in args.roots:
        check_link(root, args.threshold, DINO if args.prefer_dino else 0, args.keep_miss, args.alternate_art,
                   args.designator_hit, args.fixed, args.designator_row)


if __name__ == "__main__":
    main()
