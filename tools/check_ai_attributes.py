"""Exercise AI attribute votes and a staged DNA Transplant request through command 57."""

import argparse
import struct
from pathlib import Path

import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import RETURN, expect
from check_dna_surgery import FIRE, LAQUARI, TRANSPLANT, WATER, WIND
from check_duel_ai import DEALS, Decision
from check_field_value import slot
from check_last_turn import STRIDE, instance
from unicorn import UC_HOOK_MEM_WRITE

LIGHT = 1
REGISTRY = "data_ov003_0229c33c"


def check_preferences(m, prefer_water, laquari_wind):
    table = m.addr["gDuelAIAttributePreferences"]
    size = 4 * (133 + laquari_wind)
    rows = list(struct.iter_unpack("<hh", m.cpu.mem_read(table, size)))
    expect("strictly increasing CIDs", [cid for cid, _ in rows], sorted(dict(rows)))
    for cid, value in rows:
        expect(f"lookup {cid:#x}", m.call("DuelAI_GetAttributePreference", cid, 0), value)
    expect("Laquari vote", m.call("DuelAI_GetAttributePreference", LAQUARI, 1),
           1 << WIND if laquari_wind else 0)

    def rank(mask=0xFF, count=1, cid=TRANSPLANT, allow_none=0):
        return m.call("DuelAI_RankAttributes", 1, cid, count, mask, allow_none, limit=5000000)

    # Isolate the registry after the field checks. Entry zero is not a card.
    registry = m.addr[REGISTRY]
    m.cpu.mem_write(registry, bytes(512 * 8))
    m.store(registry, 0x16AB)  # Nightmare Penguin
    expect("skip zero", m.call("DuelAI_RankAttributes", 0, 0x183B, 1, 0xFF, 0, limit=5000000), 2)
    expect("empty count", rank(count=0), 0)
    expect("too few bits", rank(2, 2), 0)
    expect("allow no attribute", rank(0xF6, allow_none=1), 0)
    expect("masked WATER", rank(0xF7), 2)
    expect("other effect", rank(cid=0x183B), 2)
    m.store(registry + 8, 0x1242)  # Shine Palace
    m.store(registry + 511 * 8, 0x16AB)
    expect("equal positive votes", rank(), 8 if prefer_water else 2)
    expect("same winner twice", rank(count=2), 8 if prefer_water else 2)
    m.store(registry + 3 * 8, 0x138B)  # Alligator's Sword Dragon
    expect("two WATER votes", rank(), 8)
    expect("EARTH beats DARK", rank(0x24), 0x20)
    expect("FIRE beats DARK", rank(0x14), 0x10)


def place(m, side, zone, cid, order):
    """Reuse a deck instance and keep the field and the AI registry in sync."""
    player = m.players + side * STRIDE
    last = m.word(player + 16) - 1
    tail = player + 0x304 + 4 * last
    card = m.word(tail) & ~0x3FFF | cid
    tag = instance(card)
    expect("instance side", tag & 1, side)
    m.store(player + 16, last)
    m.store(tail, 0)
    row = m.addr[REGISTRY] + 8 * tag
    m.store(row, m.word(row) & ~0x3FFF | cid)
    m.cpu.mem_write(slot(m, side, zone), struct.pack("<5I", card, order, 1, 0, 0))
    return tag


def check_request(m, sides, attribute, mask):
    m.events.clear()
    m.store(m.addr["gDuelControlModes"] + 4, 1)
    for side in sides:
        place(m, side, 2, LAQUARI, side + 1)
    tag = place(m, 1, 7, TRANSPLANT, 7)
    request = RETURN - 0x900
    m.cpu.mem_write(request, struct.pack("<HBB8xH22x", TRANSPLANT, 1, 7, tag))
    # The chooser consults the active effect source for occupied monster zones.
    m.store(m.addr["data_ov003_0229a9fc"] + 0x50, request)
    expect("start selection", m.call("Duel_SelectEffectAttribute", request), 0)
    if mask != 0xFF:
        # Restart job 12 with a restricted menu before the AI sees the request.
        m.call("DuelSelection_StartAttribute", 1, TRANSPLANT, 1, mask)
    m.call("DuelSelection_Update")
    work = m.addr["data_ov003_0229deac"] + 0x5104
    expect("AI job", tuple(m.word(work + i) for i in (0, 4, 44, 48)), (0x3EC, TRANSPLANT, mask, 1))
    reply = m.addr["gDuelState"] + 0x3134
    writes = []
    hook = m.cpu.hook_add(UC_HOOK_MEM_WRITE, lambda cpu, access, addr, size, value, data: writes.append(value),
                          begin=reply, end=reply)
    for _ in range(32):
        if m.call("func_ov003_0226ad8c", limit=5000000):
            break
    else:
        raise SystemExit("AI attribute job timed out")
    m.cpu.hook_del(hook)
    expect("completed AI reply", (m.word(work), writes[-1:], m.word(reply)), (0, [1 << attribute], 1 << attribute))
    m.call("DuelSelection_Update")
    expect("AI skips the manual prompt", m.events, [])
    expect("resume effect", m.call("Duel_SelectEffectAttribute", request), 0)
    expect("logged selection", struct.unpack("<HH", m.cpu.mem_read(request + 18, 4)), (1, attribute))
    expect("command count", m.word(m.queue + 8), 2)
    expect("field value and announcement", struct.unpack("<8H", m.cpu.mem_read(m.commands, 16)),
           (0x8039, 7, attribute, 0, 0x8008, 4, attribute, 0))
    m.call("func_ov003_021c4028")
    expect("applied trap", (m.word(slot(m, 1, 7) + 12), m.word(m.queue + 8)), (attribute, 1))
    expect("field refresh", m.events, [(38, 0, 0, 0)])
    for side in sides:
        order = RETURN - 0x980
        m.store(order, 0)
        expect("base FIRE", m.call("Duel_GetFieldBaseAttribute", side, 2), FIRE)
        expect("effective attribute", m.call("Duel_ResolveFieldAttribute", side, 2, order), attribute)
        expect("winning trap order", m.word(order), 7)
        expect("effective mask", m.call("Duel_GetFieldAttributeMask", side, 2), 1 << attribute)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--prefer-water", action="store_true", help="expect DNA Transplant to break ties with WATER")
    parser.add_argument("--laquari-wind", action="store_true", help="expect an added WIND vote for Laquari")
    args = parser.parse_args()
    deal = next(d for d in DEALS if d.seed == 44967)
    tie = WATER if args.prefer_water else LIGHT
    own = WIND if args.laquari_wind else tie
    for root in args.roots:
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        files = pac.nitrofs_files(rom)
        # Mask 0xB4 excludes LIGHT, WATER and WIND. DARK is the first allowed bit.
        for sides, attribute, mask in (((0,), tie, 0xFF), ((0, 1), own, 0xFF), ((0, 1), 2, 0xB4)):
            _, recorder, decks = prepare_encounter(root, files, NARUMI, NARUMI.stem, first=1, seed=deal.seed)
            m = Decision(root, rom, recorder)
            m.decide(decks, deal, local=True)
            check_request(m, sides, attribute, mask)
        check_preferences(m, args.prefer_water, args.laquari_wind)
        print(f"{root}: AI attribute votes OK, DNA Transplant tie={tie}, own Laquari={own}")


if __name__ == "__main__":
    main()
