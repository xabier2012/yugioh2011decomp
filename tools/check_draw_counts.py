"""Check the signed draw table, activation limits and Graceful Charity's discard request."""

import argparse
import struct
from pathlib import Path

import card_prop
import pac
from check_display_cells import expect
from check_duel_opening import MODE, Opening, read_opening
from check_last_turn import STRIDE, instance
from check_replay_turns import WINDOW
from unicorn import UC_HOOK_CODE

CHARITY = 0x12CC
GREED = 0x12EC
SANCTITY = 0x1567
RAGIN = 0x20DF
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


def check_dynamic_counts(m, sanctity):
    """Check all twenty dynamic card IDs without invoking their activation conditions."""
    m.store(m.addr["data_ov003_0229a9fc"] + 0x50, WINDOW)
    for side in (0, 1):
        for flip in (0, 1):
            for reflected in (0, 1):
                player = side ^ flip ^ reflected
                for cid, target in ((SANCTITY, sanctity), (RAGIN, 2), (0x1501, 5), (0x16BD, 7)):
                    source(m, cid, side, flip)
                    if reflected:
                        m.cpu.mem_write(WINDOW + 0x0F, b"\x01")
                        m.store(WINDOW + 0x24, 0x12DA)
                    opposite = cid == 0x16BD
                    recipient = player ^ opposite
                    m.store(m.players + STRIDE * (1 - recipient) + 12, 8)
                    for n in sorted({0, 1, target - 1, target, target + 1}):
                        m.store(m.players + STRIDE * recipient + 12, n)
                        count = max(0, target - n)
                        expected = -count if opposite else count
                        expect(f"{cid:#x} hand {n} side {side} flip {flip} reflected {reflected}",
                               m.call(COUNT, WINDOW), expected & 0xFFFFFFFF)

    # Effect-dependent fields in the request, including both sides packed in Broww's event.
    for cid, offset, cases in (
        (0x14E2, 0x20, ((0, 0), (4, 4))),
        (0x1776, 0x18, ((1, 1), (2, 2))),
        (0x1966, 0x20, ((0, 1), (1 << 18, 2), (1 << 18 | 1 << 9, 1))),
        (0x1BF9, 0x1E, ((0, 2), (1, 3))),
        (0x1CE9, 4, ((6, 1), (7, 2))),
        (0x1CF5, 5, ((2, 1), (3, 2))),
        (0x1E96, 4, ((21, 0), (22, 1))),
        (0x22CC, 0x20, ((0xFFFFFF, 0), (3 << 24, 3))),
        *((cid, 0x1E, ((0, 0), (2, 2))) for cid in (0x1D22, 0x1F78, 0x23A5)),
    ):
        for value, expected in cases:
            source(m, cid, 0)
            size = 1 if offset < 6 else 2 if offset < 0x20 else 4
            m.cpu.mem_write(WINDOW + offset, value.to_bytes(size, "little"))
            expect(f"{cid:#x} parameter {value}", m.call(COUNT, WINDOW), expected)

    source(m, 0x248A, 0)
    for difference in (-4000, -1999, 0, 1999, 2000, 3999):
        m.store(m.players, 8000)
        m.store(m.players + STRIDE, 8000 + difference)
        expect("Hope for Escape", m.call(COUNT, WINDOW), abs(difference) // 2000)
    m.store(m.players + 12, 0)
    for cid, expected in ((0x17D6, 1), (0x1888, 1), (0x1DC3, 0), (0x18F9, 2)):
        source(m, cid, 0)
        m.cpu.mem_write(WINDOW + 12, b"\x01\x00")
        expect(f"{cid:#x} empty field and graveyard", m.call(COUNT, WINDOW), expected)
    m.store(m.players + 12, 1)
    expect("Bubbleman with a card in hand", m.call(COUNT, WINDOW), 0)


def check_exemptions(m, side, free):
    """Distinguish a copied Trap from the card that supplied its instance."""
    index = 100 + side
    registered = m.addr["data_ov003_0229c33c"] + 8 * index
    saved = m.word(registered)
    try:
        def cost(cid, owner, skip, event=0):
            source(m, cid, side)
            m.cpu.mem_write(WINDOW + 4, bytes([event]))
            m.cpu.mem_write(WINDOW + 12, struct.pack("<H", index))
            m.store(registered, 0xC000 | owner)
            expect(f"cost exemption {cid:#x}/{owner:#x}/{event}", m.call("Duel_SkipsActivationCost", WINDOW), int(skip))
            if cid in (0x248A, 0x1935):
                expect("quoted LP cost", m.call("func_ov003_021e48d4", WINDOW), 0 if skip else 1000)

        for event in (0, 0x24, 0x25, 0x26):
            cost(0x248A, 0x248A, event == 0x25, event)
        for owner in (0x1935, 0x201E, 0x219E, 0x1A74, 0x1CB7, 0x1E7E, 0x211B, 0x2150, 0x219C, 0x221D, 0x2309, 0x2385):
            cost(0x248A, owner, True)
            cost(0x1935, owner, False)
            cost(GREED, owner, False)
        cost(SANCTITY, SANCTITY, free)
    finally:
        m.store(registered, saved)

    # Trace the two Speed Spell gates without bypassing the actual checks.
    entry = m.addr["Duel_CheckEffectActivation"]
    trace = []
    hook = m.cpu.hook_add(UC_HOOK_CODE, lambda cpu, pc, size, data: trace.append(pc - entry),
                          begin=entry + 0x44, end=entry + 0x60)
    try:
        expect("opening Speed Counters", m.call("func_ov003_021a3054", side, 11, 14), 0)
        # A zero threshold reaches the callback even without an exemption.
        minimum = m.call("Card_GetSpeedSpellMinimumCounters", 0x0DB2)
        cost_gate = m.call("Card_GetSpeedSpellCounterCost", 0x0DAD)
        for cid, event, branch in ((0x0DB2, 0, 0x44 if minimum else 0x60),
                                   (0x0DAD, 0, 0x5C if cost_gate else 0x60), (0x0DAD, 0x25, 0x60)):
            source(m, cid, side)
            m.cpu.mem_write(WINDOW + 4, bytes([event]))
            trace.clear()
            m.call("Duel_CheckEffectActivation", WINDOW, 0)
            gates = [pc for pc in trace if pc in (0x44, 0x5C, 0x60)]
            expect("minimum, payment or continuation", gates, [branch])
    finally:
        m.cpu.hook_del(hook)


def check_sanctity(m, decks, side, target, *, minimum=2, empty_field=False, free=False):
    """Check the field requirement, then pay the cost and resolve the draw."""
    m.start_deal(decks, side, side, 74, False, MODE)
    for _ in range(25):
        m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
    check_exemptions(m, side, free)
    source(m, SANCTITY, side)
    base = m.players + STRIDE * side
    row = m.call("func_ov003_0224a118", WINDOW)
    expect("Sanctity resolver", m.word(row + 4), m.addr["Duel_ResolveDraw"] | 1)
    pay = "Duel_PaySanctityCost"
    expect("activation callback", m.word(row + 12), m.addr["Duel_CheckSanctityActivation"] | 1)
    expect("cost callback", m.word(row + 16), m.addr[pay] | 1)
    activate = "Duel_CheckEffectActivation"
    # Only the activating player's deck should matter. Probe the count before paying.
    other = m.players + STRIDE * (1 - side) + 16
    saved = m.word(other)
    m.store(other, 0)
    counts = sorted({0, 1, 2, 34, 35, minimum - 1, minimum, min(60, minimum + 1)})
    for n in counts:
        m.store(base + 16, n)
        expect(f"empty field with {n} left", m.call(activate, WINDOW, 0), int((empty_field or free) and n >= minimum))
    slot = base + 0x34 + 5 * 20
    m.cpu.mem_write(slot, struct.pack("<5I", GREED | (side << 14) | (60 << 23), 1, 2, 0, 0))
    for n in counts:
        m.store(base + 16, n)
        expect(f"Sanctity activation with {n} left", m.call(activate, WINDOW, 0), int(n >= minimum))
    m.store(other, saved)
    m.store(base + 16, minimum)
    m.store(base + 12, 0)
    expect("empty hand", m.call(activate, WINDOW, 0), int(free))
    m.store(base + 12, 5)
    # A protected monster must still prevent payment, even with another valid card present.
    monster = base + 0x34
    m.cpu.mem_write(monster, struct.pack("<5I", 0x1A8D | (side << 14) | (61 << 23), 1, 1, 0, 0))
    expect("cannot banish all cards", m.call(activate, WINDOW, 0), int(free))
    if free:
        step = m.addr["gDuelEffectDispatch"] + 0x7C
        before = m.cpu.mem_read(base, 0x138)
        expect("waive payment", m.call(pay, WINDOW, 0), 1)
        expect("no transfer", (m.word(step), m.word(m.players + 0x167C), m.word(m.queue + 8)), (0, 0, 0))
        m.store(m.addr["data_ov003_0229a9fc"] + 0x50, WINDOW)
        expect("resolve above target", m.call("Duel_ResolveDraw", WINDOW, 0), 0)
        expect("no refill", m.word(m.queue + 8), 0)
        expect("keep field and hand", m.cpu.mem_read(base, 0x138), before)
        m.store(base + 12, 1)
        expect("resolve below target", m.call("Duel_ResolveDraw", WINDOW, 0), 0)
        expect("draw only the missing card", m.word(m.queue + 8), 1)
        return
    m.cpu.mem_write(monster, bytes(20))
    if empty_field:
        m.cpu.mem_write(slot, bytes(20))
    expect("payable", m.call(activate, WINDOW, 0), 1)
    # The opening deal only provides 35 real deck entries.
    if minimum > 35:
        return
    check_sanctity_payment(m, side, empty_field)
    cards = bytes(m.cpu.mem_read(base + 0x304, target * 4))
    m.store(m.addr["data_ov003_0229a9fc"] + 0x50, WINDOW)
    expect("finish Sanctity", m.call("Duel_ResolveDraw", WINDOW, 0), 0)
    expect("refill commands", m.word(m.queue + 8), target)
    for _ in range(3 * target + 1):
        m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
    expect("refilled hand", (m.word(base + 12), m.word(base + 16)), (target, minimum - target))
    expect("refilled instances", m.cpu.mem_read(base + 0x124, len(cards)), cards)


def check_sanctity_payment(m, side, empty_field):
    base = m.players + side * STRIDE
    step = m.addr["gDuelEffectDispatch"] + 0x7C
    selection = m.addr["gDuelFieldSelection"]
    mask = m.players + 0x167C
    pay = "Duel_PaySanctityCost"
    m.store(step, 0)
    m.cpu.mem_write(WINDOW + 4, b"\x25")
    expect("skip special cost", m.call(pay, WINDOW, 0), 1)
    expect("skip leaves step and mask", (m.word(step), m.word(mask)), (0, 0))
    m.cpu.mem_write(WINDOW + 4, b"\x00")
    expect("start field transfer", m.call(pay, WINDOW, 0), 0)
    expect("exclude source slot", m.word(mask), (0xFFFF ^ (1 << 7)) << (16 * side))
    expect("banish field", (m.word(step), m.word(selection + 24), m.word(selection + 0x44)), (1, 1, 15))
    expect("cost event", m.cpu.mem_read(selection + 0x24, 1), b"\x24")

    def drain(removed):
        # A dequeued hand command still needs two updates to move the card.
        for _ in range(12):
            m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
            if not m.word(selection + 24) and not m.word(m.queue + 8) and m.word(base + 28) == removed:
                return
        raise SystemExit("unfinished Sanctity transfer")

    start = int(not empty_field)
    drain(start)
    expect("field cost", m.word(base + 28), start)
    hand = struct.unpack("<5I", m.cpu.mem_read(base + 0x124, 20))
    for i, card in enumerate(hand):
        expect("start hand transfer", m.call(pay, WINDOW, 0), 0)
        drain(start + i + 1)
        expect("one card per step", (m.word(step), m.word(base + 12), m.word(base + 28)), (1, 4 - i, start + i + 1))
        expect("banished instance", instance(m.word(base + 0x7B4 + 4 * (start + i))), instance(card))
    expect("empty hand advances", m.call(pay, WINDOW, 0), 0)
    expect("cost complete", (m.word(step), m.call(pay, WINDOW, 0)), (2, 1))


def check_negative(m):
    # Exercise the shared predicate directly. This is not a live activation.
    for side in (0, 1):
        source(m, 0x11B1, side)
        m.store(m.players + STRIDE * side + 16, 0)
        for n in (1, 2):
            m.store(m.players + STRIDE * (1 - side) + 16, n)
            expect("negative two checks the opposite deck", m.call(CHECK, WINDOW, 0), int(n == 2))


def check_permission(m):
    # Callers can ask about restrictions alone, with no cards required.
    node = m.addr["data_ov003_0229d33c"] + 10
    for side in (0, 1):
        m.store(m.players + STRIDE * side + 16, 0)
        expect("permission with an empty deck", m.call("Duel_CanDraw", side, 0), 1)
        head = m.players + STRIDE * side + 0x11A
        m.cpu.mem_write(head, struct.pack("<H", 1))
        for phase in (0, 1):
            m.store(m.players + 0x30C8, phase)
            for cid, value, blocked in ((0x0DBF, 1, True), (0x1885, 0, not phase), (0x1885, 1, False)):
                m.cpu.mem_write(node, struct.pack("<5H", cid, 1, value, 0, 0))
                expect(f"draw restriction {cid:#x}", m.call("Duel_CanDraw", side, 0), int(not blocked))
                expect("other side unaffected", m.call("Duel_CanDraw", 1 - side, 0), 1)
        m.cpu.mem_write(head, bytes(2))
    m.store(m.players + 0x30C8, 0)
    m.cpu.mem_write(node, bytes(10))


def check_activation(m, cid, draw, minimum):
    required = max(draw, minimum) if cid == CHARITY else draw
    for side in (0, 1):
        for flip in (0, 1):
            source(m, cid, side, flip)
            player = side ^ flip
            m.store(m.players + STRIDE * (1 - player) + 16, 0)
            for n in sorted({draw - 1, draw, draw + 1, required - 1, required, required + 1}):
                m.store(m.players + STRIDE * player + 16, n)
                for name in (CHECK, "Duel_CheckEffectActivation"):
                    expect(f"{name} with {n} cards", m.call(name, WINDOW, 0), int(n >= required))

            m.store(m.players + STRIDE * player + 16, required)
            for owner in (player, 1 - player):
                slot = m.players + STRIDE * owner + 0x34
                m.cpu.mem_write(slot, struct.pack("<5I", PROTECTOR, 1, 1, 0, 0))
                for active in (1, 0):
                    m.store(m.players + 0x30C8, active)
                    expect("Protector of the Sanctuary", m.call(CHECK, WINDOW, 0),
                           int(not active or owner == player))
                m.cpu.mem_write(slot, bytes(20))


def check_draw_callbacks(m):
    # The last two effects use a different event table from the spell activation fixture.
    target = m.addr["Duel_ResolveDrawDiscard"] | 1
    for table, count, cids in (("data_ov003_0227e64c", 1307, [0x0DAE, CHARITY, 0x1888, 0x19B7]),
                               ("data_ov003_022860d4", 1334, [0x15DC, 0x187D])):
        rows = m.cpu.mem_read(m.addr[table], count * 24)
        expect("draw callbacks in " + table, [cid for cid, fn in struct.iter_unpack("<II16x", rows) if fn == target], cids)


def check_discard_modes(m):
    selection = m.addr["gDuelFieldSelection"] + 0x6C
    for flags in range(8):
        for count in (0, 1, 0x10002):
            for mode in (1, 2):
                m.cpu.mem_write(selection, bytes(20))
                if mode == 1:
                    m.call("DuelSelection_StartDiscard", 1, count, flags & 1, flags & 2)
                    bits = flags & 3
                else:
                    m.call("DuelSelection_StartDiscardMode2", 1, count, flags & 1, flags & 4, flags & 2)
                    bits = 0x20 | (flags & 3) | ((flags & 4) << 1)
                request = (1, 1, mode, 0, (count & 0xFFFF) | bits << 16)
                if mode == 1 and count == 0:
                    request = (0, 0, 0, 0, 0)
                expect(f"discard mode {mode} flags {flags} count {count}",
                       struct.unpack("<5I", m.cpu.mem_read(selection, 20)), request)


def discard_request(cid, side, reflected, delta, marked, charity_keep):
    empty = (0, 0, 0, 0, 0)
    if cid in (0x1888, 0x15DC):
        # These two effects ask the source side for a card unless all eight are marked.
        if marked == 8:
            return 0, empty
        return 0x7E, (1, side, 7, 0, cid)
    keep = charity_keep if cid == CHARITY else 1
    count = delta - keep - max(0, marked - 1)
    if count <= 0:
        return 0, empty
    mode, flags = (2, 0x20) if cid == 0x0DAE else (1, 0)
    flags |= 2 if reflected else 0
    return 0, (1, side ^ reflected, mode, 0, count | flags << 16)


def check_discard_requests(m, charity_keep=1):
    """Resume stage 0x7F directly with a synthetic hand, including cards marked by Parasite Paracide."""
    dispatch = m.addr["gDuelEffectDispatch"]
    selection = m.addr["gDuelFieldSelection"] + 0x6C
    pool = m.addr["data_ov003_0229d33c"]
    m.store(m.addr["data_ov003_0229a9fc"] + 0x50, WINDOW)
    m.store(dispatch + 0x70, 0x7F)
    # Pairs share the same serial number but differ in bit 14.
    hand = [GREED | ((i // 2 + 1) << 23) | ((i & 1) << 14) for i in range(8)]
    for i, card in enumerate(hand, 1):
        m.cpu.mem_write(pool + 10 * i, struct.pack("<5H", 0x12A1, 0, instance(card), 0, i - 1))

    for side in (0, 1):
        for reflected in (False, True):
            player = side ^ reflected
            base = m.players + player * STRIDE
            m.store(m.players + (1 - player) * STRIDE + 12, 0)
            m.store(base + 12, len(hand))
            m.cpu.mem_write(base + 0x124, struct.pack("<8I", *hand))
            for cid in (CHARITY, 0x19B7, 0x187D, 0x0DAE, 0x1888, 0x15DC):
                source(m, cid, side)
                if reflected:
                    m.cpu.mem_write(WINDOW + 0x0F, b"\x01")
                    m.store(WINDOW + 0x24, 0x12DA)  # Mystical Refpanel
                for delta, marked in ((0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2), (3, 3), (3, 8)):
                    m.store(dispatch + 0x74, len(hand) - delta)
                    m.cpu.mem_write(base + 0x3E + 11 * 20, struct.pack("<H", marked))
                    m.cpu.mem_write(selection, bytes(20))
                    label = f"{cid:#x} side {side} reflected {reflected} gain {delta} marked {marked}"
                    stage, request = discard_request(cid, side, reflected, delta, marked, charity_keep)
                    expect(label, m.call("Duel_ResolveDrawDiscard", WINDOW, 0), stage)
                    expect(label, struct.unpack("<5I", m.cpu.mem_read(selection, 20)), request)


def check_resolution(m, decks, cid, draw, side, charity_keep):
    # Finish the opening deal, then enter the spell directly with five cards.
    m.start_deal(decks, side, side, 74, False, MODE)
    for _ in range(25):
        m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
    base = m.players + side * STRIDE
    expect("opening hand and deck", (m.word(base + 12), m.word(base + 16)), (5, 35))
    top = bytes(m.cpu.mem_read(base + 0x304, draw * 4))
    source(m, cid, side)
    row = m.call("func_ov003_0224a118", WINDOW)
    resolver = "Duel_ResolveDrawDiscard" if cid == CHARITY else "Duel_ResolveDraw"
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
        if draw > charity_keep:
            expect("discard side", m.word(selection + 0x70), side)
    expect("discards", m.word(selection + 0x7C) & 0xFFFF, draw - charity_keep if cid == CHARITY else 0)


def check_transfer_commands(m):
    """Inspect packed commands before the queue consumes them."""
    for side in (0, 1):
        for index in (0, 3):
            for serial in (1, 128, 255):
                for owner in (0, 1):
                    card = GREED | (serial << 23) | (owner << 14)
                    m.store(m.players + STRIDE * side + 0x124 + index * 4, card)
                    for top in (0, 1):
                        m.store(m.queue + 8, 0)
                        m.call("Duel_QueueHandToDeck", side, index, top)
                        src = side | 11 << 1 | (2 * serial + owner) << 6
                        dst = owner | 13 << 1 | (1 - top) << 6
                        expect("one return command", m.word(m.queue + 8), 1)
                        expect("hand to owner deck", struct.unpack("<4H", m.cpu.mem_read(m.commands, 8)),
                               (62, src, dst, 0))
    for value in (0, 1, 31, 32, 1023, 1024, 0x10001):
        m.store(m.queue + 8, 0)
        m.call("Duel_QueueZoneTransfer", value, value, value, 1, 11, 3, value)
        packed = value % 2 + 2 * (value % 32) + 64 * (value % 1024)
        expect("transfer field widths", struct.unpack("<4H", m.cpu.mem_read(m.commands, 8)),
               (62, packed, 1 + 2 * 11 + 64 * 3, value & 0xFFFF))


def check_deck_return(m, decks, side, cid, robo_top):
    """Cancel, select the third card, then verify every instance through the next draw."""
    m.start_deal(decks, side, side, 74, False, MODE)
    for _ in range(25):
        m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
    base = m.players + side * STRIDE
    hand = bytes(m.cpu.mem_read(base + 0x124, 20))
    deck = bytes(m.cpu.mem_read(base + 0x304, 35 * 4))
    source(m, cid, side)
    m.store(m.addr["data_ov003_0229a9fc"] + 0x50, WINDOW)
    m.store(m.addr["gDuelEffectDispatch"] + 0x70, 0x7E)
    for chosen in (0, 1):
        m.cpu.mem_write(m.addr["gDuelSelectionResult"] + 6, struct.pack("<HH", 2, chosen))
        expect("finish hand choice", m.call("Duel_ResolveDrawDiscard", WINDOW, 0), 0)
        expect("queue only a confirmed choice", m.word(m.queue + 8), chosen)
    for _ in range(3):
        m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
    expect("four left in hand", m.word(base + 12), 4)
    expect("remaining instances", m.cpu.mem_read(base + 0x124, 16), hand[:8] + hand[12:])
    expect("one more card in deck", m.word(base + 16), 36)
    chosen_card = hand[8:12]
    top = cid == 0x15DC and robo_top
    expected = chosen_card + deck if top else deck + chosen_card
    label = f"{cid:#x} side {side} return to {'top' if top else 'bottom'}"
    expect(label, m.cpu.mem_read(base + 0x304, 36 * 4) == expected, True)
    m.call("Duel_QueueEffectDraw", side, 1)
    for _ in range(4):
        m.run_arm(m.frame + 0xE8, m.frame + 0x114, limit=2000000)
    expect("draw restores counts", (m.word(base + 12), m.word(base + 16)), (5, 35))
    expect("next card in hand", m.cpu.mem_read(base + 0x124, 20), hand[:8] + hand[12:] + expected[:4])
    expect("deck after draw", m.cpu.mem_read(base + 0x304, 35 * 4) == expected[4:], True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sanctity-free", action="store_true", help="check the cost waiver with the default refill")
    mode.add_argument("--sanctity-field", choices=("required", "optional"),
                        help="run only the Card of Sanctity activation, cost and refill checks")
    parser.add_argument("--sanctity-hand", type=int, choices=(1, 2), default=2,
                        help="hand size after resolving Card of Sanctity")
    parser.add_argument("--sanctity-min", type=int, default=2, metavar="N",
                        help="minimum deck size for Card of Sanctity (above 35 checks activation only)")
    parser.add_argument("--charity-draw", type=int, choices=(2, 3), default=3)
    parser.add_argument("--charity-keep", type=int, choices=(1, 2), default=1)
    parser.add_argument("--charity-min", type=int, default=0, metavar="N",
                        help="minimum deck size for Graceful Charity in addition to the draw count")
    parser.add_argument("--robo-top", action="store_true", help="expect Helping Robo to return the card on top")
    args = parser.parse_args()
    if args.sanctity_free and (args.sanctity_hand != 2 or args.sanctity_min != 2):
        parser.error("--sanctity-free expects the default hand and deck thresholds")
    if (args.sanctity_field or args.sanctity_free) and (args.charity_min or args.robo_top or args.charity_draw != 3 or args.charity_keep != 1):
        parser.error("a focused Sanctity run cannot check unrelated card edits")
    if not args.sanctity_hand <= args.sanctity_min <= 60:
        parser.error("--sanctity-min must be between --sanctity-hand and 60")
    if not 0 <= args.charity_min <= 60:
        parser.error("--charity-min must be between 0 and 60")
    result = f"refill to {args.sanctity_hand}" if args.sanctity_min <= 35 else "activation only"
    _, cards, decks = read_opening(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        if args.sanctity_free:
            for side in (0, 1):
                check_sanctity(Opening(root, cards), decks, side, 2, free=True)
            print(f"{root} Sanctity OK: both sides, no payment, hand and field retained, minimum and target 2")
            continue
        if args.sanctity_field:
            for side in (0, 1):
                check_sanctity(Opening(root, cards), decks, side, args.sanctity_hand, minimum=args.sanctity_min,
                               empty_field=args.sanctity_field == "optional")
            print(f"{root} Sanctity OK: field {args.sanctity_field}, both sides, minimum {args.sanctity_min}, {result}")
            continue
        m = Opening(root, cards)
        check_counts(m, args.charity_draw)
        check_dynamic_counts(Opening(root, cards), args.sanctity_hand)
        check_draw_callbacks(m)
        check_permission(m)
        check_negative(m)
        selection = Opening(root, cards)
        check_discard_modes(selection)
        check_discard_requests(selection, args.charity_keep)
        check_transfer_commands(Opening(root, cards))
        for side in (0, 1):
            check_sanctity(Opening(root, cards), decks, side, args.sanctity_hand, minimum=args.sanctity_min)
            for cid in (0x15DC, 0x1888):
                check_deck_return(Opening(root, cards), decks, side, cid, args.robo_top)
        for cid, draw in ((CHARITY, args.charity_draw), (GREED, 2)):
            check_activation(m, cid, draw, args.charity_min)
            for side in (0, 1):
                check_resolution(Opening(root, cards), decks, cid, draw, side, args.charity_keep)
        print(f"{root} draw counts OK: 189 rows, 20 dynamic IDs, both sides, "
              f"Sanctity minimum {args.sanctity_min} ({result}), Ragin to 2, three draw restrictions, six discard effects, "
              f"Charity needs {max(args.charity_draw, args.charity_min)}, draws {args.charity_draw} and keeps {args.charity_keep}, Greed draws 2, "
              f"Robo {'top' if args.robo_top else 'bottom'}, Housekeeping bottom")


if __name__ == "__main__":
    main()
