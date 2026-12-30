"""Check the signed draw table, activation limits and Graceful Charity's discard request."""

import argparse
import struct
from pathlib import Path

import card_prop
import pac
from check_display_cells import expect
from check_duel_opening import MODE, Opening, read_opening
from check_last_turn import STRIDE
from check_replay_turns import WINDOW

CHARITY = 0x12CC
GREED = 0x12EC
PROTECTOR = 0x178B
CHECK = "Duel_CheckDrawActivation"
COUNT = "Duel_GetDrawCount"


def check_charity_rom(link_rom, packed_rom):
    """Require the shorter English description and its new offsets, with the same code and all other data."""
    archive = pac.nitrofs_files(link_rom)["Data_arc_pac/bin2.pac"]
    members = dict(pac.parse_pac(archive))
    cids = card_prop.cids_by_index(members["card_intid.bin"])
    record = cids.index(CHARITY)
    index = bytearray(members["card_indx_e.bin"])
    descriptions = members["card_desc_e.bin"]
    start, _, end = struct.unpack_from("<3I", index, 8 * record + 4)
    expect("original Charity description size", end - start, 72)
    replacement = b"Draw 2 cards, then discard 1 card.\0\0"
    members["card_desc_e.bin"] = descriptions[:start] + replacement + descriptions[end:]
    # Move every later description, including the end offset. Name offsets stay fixed.
    delta = len(replacement) - (end - start)
    for position in range(8 * (record + 1) + 4, len(index), 8):
        struct.pack_into("<I", index, position, pac.u32(index, position) + delta)
    members["card_indx_e.bin"] = bytes(index)
    expected = pac.pack_pac(list(members.items()))
    expect("same bin2 footprint", len(expected), len(archive))
    expect("unique bin2 archive", link_rom.count(archive), 1)
    expect("only Charity text and offsets changed", packed_rom == link_rom.replace(archive, expected, 1), True)


def source(m, cid, side, flip=0):
    m.cpu.mem_write(WINDOW, struct.pack("<HBB2xB29x", cid, side, 7, flip))


def check_counts(m, draw):
    original = Path("extract/eur/arm9_overlays/ov003.bin").read_bytes()
    offset = 0x022704A4 - 0x02141700
    table = bytearray(original[offset:offset + 189 * 4])
    expect("original Charity row", struct.unpack_from("<Hh", table, 26 * 4), (CHARITY, 3))
    struct.pack_into("<h", table, 26 * 4 + 2, draw)
    previous = 0
    for i, (cid, value) in enumerate(struct.iter_unpack("<Hh", table)):
        address = m.addr["gDuelDrawCounts"] + 4 * i
        expect(f"draw row {i}", struct.unpack("<Hh", m.cpu.mem_read(address, 4)), (cid, value))
        expect("strictly increasing CID", cid > previous, True)
        previous = cid
        source(m, cid, 0)
        expect(f"draw count {cid:#x}", m.call(COUNT, WINDOW), value & 0xFFFFFFFF)


def check_negative(m):
    # Exercise the shared predicate directly. This is not a live activation.
    for side in (0, 1):
        source(m, 0x11B1, side)
        m.store(m.players + STRIDE * side + 16, 0)
        for n in (1, 2):
            m.store(m.players + STRIDE * (1 - side) + 16, n)
            expect("negative two checks the opposite deck", m.call(CHECK, WINDOW, 0), int(n == 2))


def check_activation(m, cid, draw):
    for side in (0, 1):
        for flip in (0, 1):
            source(m, cid, side, flip)
            player = side ^ flip
            m.store(m.players + STRIDE * (1 - player) + 16, 0)
            for n in (draw - 1, draw, draw + 1):
                m.store(m.players + STRIDE * player + 16, n)
                for name in (CHECK, "Duel_CheckEffectActivation"):
                    expect(f"{name} with {n} cards", m.call(name, WINDOW, 0), int(n >= draw))

            for owner in (player, 1 - player):
                slot = m.players + STRIDE * owner + 0x34
                m.cpu.mem_write(slot, struct.pack("<5I", PROTECTOR, 1, 1, 0, 0))
                for active in (1, 0):
                    m.store(m.players + 0x30C8, active)
                    expect("Protector of the Sanctuary", m.call(CHECK, WINDOW, 0),
                           int(not active or owner == player))
                m.cpu.mem_write(slot, bytes(20))


def check_resolution(m, decks, cid, draw, side):
    # Finish the opening deal, then enter the spell directly with five cards.
    m.start_deal(decks, side, side, 74, False, MODE)
    for _ in range(25):
        m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
    base = m.players + side * STRIDE
    expect("opening hand and deck", (m.word(base + 12), m.word(base + 16)), (5, 35))
    top = bytes(m.cpu.mem_read(base + 0x304, draw * 4))
    source(m, cid, side)
    row = m.call("func_ov003_0224a118", WINDOW)
    resolver = "func_ov003_0220ca45_unk" if cid == CHARITY else "func_ov003_022065b9_unk"
    expect("effect CID", m.word(row), cid)
    expect("resolver", m.word(row + 4), m.addr[resolver] | 1)
    expect("activation", m.word(row + 12), m.addr[CHECK] | 1)
    dispatch = m.addr["gDuelEffectDispatch"]
    m.store(m.addr["data_ov003_0229a9fc"] + 0x50, WINDOW)
    m.store(dispatch + 0x70, 0x80)
    expect("next stage", m.call(resolver, WINDOW, 0), 0x7F if cid == CHARITY else 0)
    expect("draw commands", m.word(m.queue + 8), draw)
    for _ in range(3 * draw + 1):
        m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
    expect("hand and deck", (m.word(base + 12), m.word(base + 16)), (5 + draw, 35 - draw))
    expect("drawn instances", m.cpu.mem_read(base + 0x124 + 5 * 4, len(top)), top)
    selection = m.addr["gDuelFieldSelection"]
    if cid == CHARITY:
        expect("saved hand size", m.word(dispatch + 0x74), 5)
        m.store(dispatch + 0x70, 0x7F)
        expect("finish Charity", m.call(resolver, WINDOW, 0), 0)
        expect("discard side", m.word(selection + 0x70), side)
    expect("discards", m.word(selection + 0x7C) & 0xFFFF, draw - 1 if cid == CHARITY else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--charity-draw", type=int, choices=(2, 3), default=3)
    args = parser.parse_args()
    _, cards, decks = read_opening(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        m = Opening(root, cards)
        check_counts(m, args.charity_draw)
        check_negative(m)
        for cid, draw in ((CHARITY, args.charity_draw), (GREED, 2)):
            check_activation(m, cid, draw)
            for side in (0, 1):
                check_resolution(Opening(root, cards), decks, cid, draw, side)
        print(f"{root} draw counts OK: 189 rows, both sides, Protector, Charity draws {args.charity_draw}, Greed draws 2")


if __name__ == "__main__":
    main()
