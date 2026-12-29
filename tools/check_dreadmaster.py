"""Graveyard selection and summon requests after the opening in check_salida.py."""

import struct

from check_display_cells import RETURN, expect


def check_dreadmaster(duel, cap, elemental):
    """Supply graveyard cards after the deal. Run the linked filter, chooser and effect loop."""
    cpu = duel.cpu
    player = duel.players + 0xB3C
    header = duel.addr["gDuelTargetList"]
    marks = duel.addr["data_ov003_02299908"]
    answer = duel.addr["gDuelState"] + 0x3134
    saved = bytes(cpu.mem_read(player, 0xB3C))
    expect("before target probe", struct.unpack_from("<2I", saved, 16), (34, 0))
    # Keep owner and serial from the last three deck entries.
    cids = (6311, 5503, 6310) if elemental else (6660, 5503, 6658)
    flexible = min(2, cap or 2)
    for count, mode, accepted, selected in (
        (3, 41, 1, flexible), (3, 8, 1, 2), (3, 72, 1, flexible),
        (2, 41, 1, 1), (2, 8, 0, 0), (0, 41, 0, 0), (0, 72, 1, 0),
    ):
        cpu.mem_write(player, saved)
        duel.store(player + 16, 34 - count)
        duel.store(player + 20, count)
        tail = 0x304 + (34 - count) * 4
        source = struct.unpack_from(f"<{count}I", saved, tail)
        cards = tuple((word & ~0x3FFF) | cid for word, cid in zip(source, cids))
        if count:
            cpu.mem_write(player + tail, bytes(4 * count))
            cpu.mem_write(player + 0x55C, struct.pack(f"<{count}I", *cards))
        label = f"Dreadmaster mode {mode}, {count} in graveyard"
        result = duel.call("DuelAI_RunEffectCheck", 1, mode, 6661, 0, 0, 0, 0, limit=8000000)
        expect(label, result, accepted)
        rows = cards[::2]
        expect("filtered list", struct.unpack("<Hhhh", cpu.mem_read(header, 8)),
               (1, mode, max(0, selected - 1), len(rows)))
        expect("eligible instances", tuple(duel.word(header + 12 + 4 * i) for i in range(len(rows))), rows)
        expect("number chosen", duel.word(answer), selected)
        ranks = tuple(duel.call("func_ov003_0219c8b8", i) for i in range(2))
        expect("selection order", ranks, (int(selected > 0), 2 if selected == 2 else 0))
        expect("exclude first row before second", duel.word(marks) & 0x80008000, 0x8000 if selected == 2 else 0)
    cpu.mem_write(player, saved)
    check_graveyard_rules(duel, elemental, cap)


def check_graveyard_rules(duel, elemental, cap):
    """Use two mixed graveyards and follow the ranked rows into Dreadmaster's summon requests."""
    cpu = duel.cpu
    header = duel.addr["gDuelTargetList"]
    players = (duel.players, duel.players + 0xB3C)
    saved = [bytes(cpu.mem_read(base, 0xB3C)) for base in players]
    phase = duel.addr["gDuelEffectDispatch"] + 0x70
    previous = duel.word(phase)
    answer = duel.addr["gDuelState"] + 0x3134
    request = RETURN - 0x800
    summon = duel.addr["data_ov003_02298a28"]

    def supply(side, cids):
        base = players[side]
        size = duel.word(base + 16)
        expect("empty graveyard", duel.word(base + 20), 0)
        cards = []
        for i, cid in enumerate(cids):
            pos = base + 0x304 + 4 * (size - i - 1)
            card = (duel.word(pos) & ~0x3FFF) | cid
            duel.store(pos, 0)
            duel.store(base + 0x55C + 4 * i, card)
            cards.append(card)
        duel.store(base + 16, size - len(cards))
        duel.store(base + 20, len(cards))
        return cards

    def rows(label, expected):
        count = struct.unpack("<h", cpu.mem_read(header + 6, 2))[0]
        expect(label + " count", count, len(expected))
        expect(label + " instances", [duel.word(header + 12 + i * 4) for i in range(count)], expected)

    # Both sides have Burstinatrix, with a different owner and serial.
    other = supply(0, (6659, 6311))
    own = supply(1, (6660, 5503, 6658, 6310, 6311))
    for side, cards, destiny, heroes in (
        (0, other, other[:1], other[1:]),
        (1, own, [own[0], own[2]], own[3:]),
    ):
        for cid, expected in (
            (6661, heroes if elemental else destiny), (6756, destiny),  # Dreadmaster, Fear Monger
            (7615, destiny), (5250, cards), (4989, cards),  # Destiny End Dragoon, Bazoo, Call of the Haunted
        ):
            label = f"side {side}, CID {cid}"
            expect(label, duel.call("Duel_BuildTargetList", side, cid, 0), len(expected))
            rows(label, expected)

    # The collector appends. Its two-side flag visits the requested side first.
    for flags, expected in ((8, own), (9, other), (10, own + other), (11, other + own)):
        cpu.mem_write(header + 6, bytes(2))
        added = duel.call("Duel_CollectGraveyardTargets", 1, 6661, 0, 0, 2, flags)
        expect("graveyard count", added, len(expected))
        rows(f"graveyard flags {flags}", expected)

    def advance(stage, result):
        duel.store(phase, stage)
        actual = duel.call("func_ov003_022218b9_unk", request, limit=3000000)
        expect(f"Dreadmaster step {stage:#x}", actual, result)

    eligible = own[3:] if elemental else [own[0], own[2]]
    cpu.mem_write(request, struct.pack("<HB", 6661, 1) + bytes(61))
    advance(0x7F, 0x7E)
    rows("offer", eligible)
    duel.store(answer, 0)
    advance(0x7E, 0)
    # Accept and build the list immediately without starting the selection window.
    duel.store(answer, 1)
    duel.store(duel.modes + 4, 4)
    advance(0x7E, 0x7D)
    duel.store(duel.modes + 4, 1)
    rows("accepted", eligible)
    expect("two optional targets", struct.unpack("<h", cpu.mem_read(header + 2, 2))[0], 41)
    expect("AI accepts", duel.call("DuelAI_RunEffectCheck", 1, 41, 6661, 0, 0, 0, 0, limit=8000000), 1)
    rows("AI list", eligible)
    order = eligible[::-1] if elemental else eligible
    chosen = order[:cap or 2]
    expect("AI count", duel.word(answer), len(chosen))
    advance(0x7D, 0x7C)
    for card in chosen:
        advance(0x7C, 0x7C)
        instance = ((card >> 23) & 255) * 2 + ((card >> 14) & 1)
        fields = struct.unpack("<7H", cpu.mem_read(summon + 6, 14))
        expect("graveyard summon request", fields, (1, 2, 14, instance, card & 0x3FFF, 4, 6661))
    advance(0x7C, 0)
    duel.store(phase, previous)
    for base, block in zip(players, saved):
        cpu.mem_write(base, block)
