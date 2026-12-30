"""Check Archfiend's Oath from the AI rule and a staged name request to the top card's destination."""

import argparse
import struct
from pathlib import Path

import pac
from check_ai_attributes import place
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import RETURN, expect
from check_duel_ai import DEALS, Decision
from check_last_turn import STRIDE
from check_salida import check_target_calls
from check_shift import EFFECT_TABLES

OATH = 0x169D
DINO, PTERA, VELO = 8563, 8238, 8097
SELECT = "func_ov003_0223686d_unk"
RESOLVE = "func_ov003_0221939d_unk"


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


def check_scope(m):
    """Keep the original answer for another mode and a different source using mode 77."""
    m.store(m.players + STRIDE + 16, 2)
    for cid, mode, answer in ((OATH, 76, PTERA), (0x16D3, 77, 8029)):
        m.store(m.players + 0x30A8, 15040)
        expect("control accepted", m.call("DuelAI_RunEffectCheck", 1, mode, cid, 0, 0, 0, 0, limit=8000000), 1)
        expect("control answer", m.word(m.players + 0x3134), answer)
        expect("control seed", m.word(m.players + 0x30A8), 0xC000EE83)


def check_request(m, order, seed, preferred):
    """Use three real instances from Narumi's deal and leave only two in the active deck."""
    table = m.addr["data_ov003_02275c04"] - EFFECT_TABLES[0][0] + 0x0227AB3C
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
    m.advance(m.updates + 8, limit=8000000)
    hit = expected == order[0]
    expect("remaining deck", (m.word(player + 16), m.word(deck)), (1, cards[order[1]]))
    expect("hand and graveyard sizes", (m.word(player + 12), m.word(player + 20)), (6 + hit, 1 - hit))
    expect("top card destination", m.word(player + (0x124 + 6 * 4 if hit else 0x55C)), cards[order[0]])
    expect("unchanged random stream", m.word(random), after)


def check_link(root, threshold, preferred):
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)

    def fresh():
        m = Decision(root, rom, recorder)
        m.decide(decks, deal, local=True)
        m.store(m.modes + 4, 1)
        return m

    m = fresh()
    check_random(m)
    check_scope(m)
    check_rule(m, threshold)
    for order, seed in (
        ((DINO, PTERA, VELO), 25074), ((DINO, PTERA, VELO), 15040),
        ((PTERA, DINO, VELO), 25074), ((PTERA, VELO, DINO), 15040),
    ):
        check_request(fresh(), order, seed, preferred)
    check_target_calls(root, rom, m.addr, preferred != 0, 0, False)
    print(f"{root} Oath OK: below {threshold}, preferred ID {preferred}, one draw, hand and graveyard")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--threshold", type=int, default=20)
    parser.add_argument("--prefer-dino", action="store_true", help="expect Jurrac Dino when available")
    args = parser.parse_args()
    if not 1 <= args.threshold <= 120:
        parser.error("threshold must be between 1 and 120")
    for root in args.roots:
        check_link(root, args.threshold, DINO if args.prefer_dino else 0)


if __name__ == "__main__":
    main()
