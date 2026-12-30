"""Graveyard selection and monster placement after the opening in check_salida.py."""

import struct

from check_display_cells import RETURN, expect
from check_last_turn import instance


def place_target(duel, summon, card, graveyard, field, position):
    """Run normal duel updates until the summon ends, including AI position and zone selection."""
    player = duel.players + 0xB3C
    tag = instance(card)
    index = graveyard.index(card)
    events = []
    expect("active summon", duel.word(summon + 0x1E) & 0xFFFF, 1)
    for _ in range(64):
        step = duel.advance(duel.updates + 1, limit=48000000)
        events.extend(event for _, event in step if event[0] in (26, 57))
        if (duel.word(summon + 0x1E) & 0xFFFF) == 0:
            break
    else:
        raise SystemExit(f"summon still active for instance {tag}")

    expect("transfer and placement", [event[0] for event in events], [26, 57])
    dest = events[0][3]
    slot = (dest >> 1) & 0xF
    expect("open monster zone", slot < 5 and not field[slot], True)
    if position == 2:
        position = dest >> 15
        expect("AI position", position in (0, 1), True)
    target = 0x4001 | slot << 1 | position << 15
    source = 0x401D | index << 6
    expect("graveyard transfer", events[0], (26, 0x20000 | tag, source, target))
    expect("placed instance", events[1], (57, target, tag, 0))

    graveyard.pop(index)
    expect("remaining graveyard count", duel.word(player + 20), len(graveyard))
    cards = [duel.word(player + 0x55C + j * 4) for j in range(len(graveyard) + 1)]
    expect("compacted graveyard", cards, graveyard + [0])
    field[slot] = card
    cards = [duel.word(player + 0x34 + j * 20) for j in range(5)]
    expect("field instances", cards, field)
    expect("battle position", duel.word(player + 0x38 + slot * 20) >> 16 & 1, position)
    expect("remaining zones", duel.call("Duel_CountAvailableMonsterZones", 1), field.count(0))
    return slot, position


def check_dreadmaster(duel, cap, elemental, maximum, position, copies):
    """Supply graveyard cards after the deal. Run the linked filter, chooser and effect loop."""
    cpu = duel.cpu
    player = duel.players + 0xB3C
    header = duel.addr["gDuelTargetList"]
    marks = duel.addr["gDuelTargetMarks"]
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
        ranks = tuple(duel.call("Duel_GetTargetRank", i) for i in range(2))
        expect("selection order", ranks, (int(selected > 0), 2 if selected == 2 else 0))
        expect("exclude first row before second", duel.word(marks) & 0x80008000, 0x8000 if selected == 2 else 0)
    cpu.mem_write(player, saved)
    if copies:
        check_copies(duel, player, saved, header, answer, copies == "distinct")
    check_graveyard_rules(duel, elemental, cap, maximum, position, copies)


def check_copies(duel, player, saved, header, answer, distinct):
    """Keep both instances legal and test the optional, mandatory and alternate choices."""
    cpu = duel.cpu
    for mode, cids in ((41, (6660, 6660)), (72, (6660, 6660)), (8, (6660, 6660)), (41, (6660, 6660, 6658))):
        cpu.mem_write(player, saved)
        count = len(cids)
        tail = 0x304 + (34 - count) * 4
        cards = tuple((duel.word(player + tail + 4 * i) & ~0x3FFF) | cid for i, cid in enumerate(cids))
        expect("distinct instances", len({instance(card) for card in cards}), count)
        duel.store(player + 16, 34 - count)
        duel.store(player + 20, count)
        cpu.mem_write(player + tail, bytes(count * 4))
        cpu.mem_write(player + 0x55C, struct.pack(f"<{count}I", *cards))
        result = duel.call("DuelAI_RunEffectCheck", 1, mode, 6661, 0, 0, 0, 0, limit=8000000)
        expect("accepted duplicate list", result, 1)
        expect("all copies legal", struct.unpack("<h", cpu.mem_read(header + 6, 2))[0], count)
        expect("ordered instances", tuple(duel.word(header + 12 + i * 4) for i in range(count)), cards)
        ranks = [duel.call("Duel_GetTargetRank", i) for i in range(count)]
        blocked = [duel.call("Duel_IsTargetBlocked", i) for i in range(count)]
        print(f"Mode {mode} {cids}: {ranks}, blocked {blocked}, count {duel.word(answer)}")
        filtered = distinct and mode != 8
        expected = [1, 0] if filtered else [1, 2]
        if count == 3:
            expected.append(2 if filtered else 0)
        expect("ranked copies", ranks, expected)
        expect("blocked copies", blocked, [1, int(filtered)] + [0] * (count - 2))
        expect("chosen copies", duel.word(answer), 1 if filtered and count == 2 else 2)
    cpu.mem_write(player, saved)


def check_graveyard_rules(duel, elemental, cap, maximum, position, copies):
    """Use two mixed graveyards and follow ranked instances onto the field."""
    cpu = duel.cpu
    header = duel.addr["gDuelTargetList"]
    players = (duel.players, duel.players + 0xB3C)
    saved = [bytes(cpu.mem_read(base, 0xB3C)) for base in players]
    phase = duel.addr["gDuelEffectDispatch"] + 0x70
    previous = duel.word(phase)
    answer = duel.addr["gDuelState"] + 0x3134
    request = RETURN - 0x800
    summon = duel.addr["data_ov003_02298a28"]
    handler = duel.addr["Duel_ResolveDreadmaster"]
    expect("effect pointer", duel.word(duel.addr["data_ov003_0226d840"] + 0x18), handler | 1)
    expect("second effect pointer", duel.word(duel.addr["data_ov003_022860d4"] + 0x3214), handler | 1)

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
    own = supply(1, (6660, 5503, 6660 if copies else 6658, 6310, 6311))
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
        actual = duel.call("Duel_ResolveDreadmaster", request, limit=3000000)
        expect(f"Dreadmaster step {stage:#x}", actual, result)

    eligible = own[3:] if elemental else [own[0], own[2]]
    cpu.mem_write(request, struct.pack("<HB", 6661, 1) + bytes(61))
    # Move deck instances onto the field after the mixed graveyards are ready.
    player = players[1]
    field = player + 0x34
    deck = player + 0x304
    size = duel.word(player + 16)
    initial = bytes(cpu.mem_read(player, 0xB3C))
    expect("empty monster zones", [duel.word(field + i * 20) & 0x3FFF for i in range(5)], [0] * 5)

    def occupy(count):
        cpu.mem_write(player, initial)
        for i, cid in enumerate((6660, 5503, 6659, 6658, 6310)[:count]):
            pos = deck + 4 * (size - i - 1)
            card = (duel.word(pos) & ~0x3FFF) | cid
            duel.store(pos, 0)
            cpu.mem_write(field + i * 20, struct.pack("<5I", card, 7, 1, 0, 0))
        duel.store(player + 16, size - count)
        expect("available zones", duel.call("Duel_CountAvailableMonsterZones", 1), 5 - count)

    # A full field stops the offer before it replaces the previous target list.
    occupy(5)
    before = bytes(cpu.mem_read(header, 12))
    advance(0x7F, 0)
    expect("skipped list", bytes(cpu.mem_read(header, 12)), before)
    occupy(0)
    advance(0x7F, 0x7E)
    rows("offer", eligible)
    duel.store(answer, 0)
    advance(0x7E, 0)
    expect("declined summon", duel.word(summon + 0x1E) & 0xFFFF, 0)
    expect("graveyard after refusal", duel.word(player + 20), len(own))

    # Controller 4 builds the list immediately without a window. Fill another
    # zone after the offer to check that acceptance uses the new field.
    duel.store(duel.modes + 4, 4)
    for filled, after in ((3, 3), (3, 4), (0, 0)):
        occupy(filled)
        advance(0x7F, 0x7E)
        occupy(after)
        duel.store(answer, 1)
        advance(0x7E, 0x7D)
        rows("accepted", eligible)
        mode = 39 + min(maximum, 5 - after)
        expect("accepted mode", struct.unpack("<h", cpu.mem_read(header + 2, 2))[0], mode)
    duel.store(duel.modes + 4, 1)

    # Let the AI consume the queued mode without supplying a target or a rank.
    work = duel.addr["data_ov003_0229deac"] + 0x5104
    if maximum > 2:
        # Keep distinct instances when extending the list past the stock maximum.
        for i in range(maximum - 2):
            pos = deck + 4 * (size - i - 1)
            cid = (6310, 6311, 6310)[i] if elemental else (6659, 6660, 6658)[i]
            card = (duel.word(pos) & ~0x3FFF) | cid
            duel.store(pos, 0)
            duel.store(player + 0x55C + 4 * len(own), card)
            eligible.append(card)
            own.append(card)
        duel.store(player + 16, size - (maximum - 2))
        duel.store(player + 20, len(own))

    # The AI looks up the CID by instance again when choosing a position.
    registry = duel.addr["data_ov003_0229c33c"]
    originals = {}
    for card in own + other:
        addr = registry + 8 * instance(card)
        originals[addr] = duel.word(addr)
        duel.store(addr, (originals[addr] & ~0x3FFF) | (card & 0x3FFF))
    advance(0x7F, 0x7E)
    duel.store(answer, 1)
    advance(0x7E, 0x7D)
    expect("queued request", tuple(duel.word(work + i) for i in (0, 4, 0x2C, 0x30)), (0x3F1, 6661, 39 + maximum, 0))
    for _ in range(32):
        result = duel.call("func_ov003_0226ad8c", limit=5000000)
        if result:
            break
    expect("AI completed", result, 1)
    expect("request consumed", duel.word(work), 0)
    rows("AI list", eligible)
    count = 1 if copies == "distinct" else min(maximum, cap or maximum)
    expect("AI count", duel.word(answer), count)
    ranks = [duel.call("Duel_GetTargetRank", i) for i in range(len(eligible))]
    expect("distinct ranks", sorted(rank for rank in ranks if rank), list(range(1, count + 1)))
    chosen = [eligible[ranks.index(rank)] for rank in range(1, count + 1)]
    if maximum <= 2:
        order = eligible[::-1] if elemental else eligible
        expect("AI order", chosen, order[:count])
    advance(0x7D, 0x7C)
    placed = [0] * 5
    choices = []
    for i, card in enumerate(chosen):
        advance(0x7C, 0x7C)
        expect("summon cursor", struct.unpack("<HH", cpu.mem_read(request + 20, 4)), (i + 1, len(chosen)))
        fields = struct.unpack("<7H", cpu.mem_read(summon + 6, 14))
        expect("graveyard summon request", fields, (1, position, 14, instance(card), card & 0x3FFF, 4, 6661))
        choices.append(place_target(duel, summon, card, own, placed, position))
        expect("opposing graveyard size", duel.word(players[0] + 20), len(other))
        expect("opposing graveyard", [duel.word(players[0] + 0x55C + j * 4) for j in range(len(other))], other)
    advance(0x7C, 0)
    if maximum <= 2 and not elemental and not copies:
        expected = [(2, 0), (3, 1)] if position == 2 else [(2, position), (3, position)]
        expect("Salida's zones and positions", choices, expected[:count])
    for addr, value in originals.items():
        duel.store(addr, value)

    # Separate first-stage probe. Only Queen's Knight and Avian get transfer requests.
    occupy(5)
    mask = duel.addr["gDuelState"] + 0x167C
    selection = duel.addr["gDuelFieldSelection"]
    old_selection = bytes(cpu.mem_read(selection, 0x4C))
    expect("no transfer", duel.word(mask), 0)
    advance(0x80, 0x7F)
    expect("non-Destiny monsters", duel.word(mask), 0x12 << 16)
    expect("pending graveyard transfer", tuple(duel.word(selection + i) for i in (0x18, 0x44, 0x48)), (1, 14, 2))
    duel.store(mask, 0)
    cpu.mem_write(selection, old_selection)
    duel.store(phase, previous)
    for base, block in zip(players, saved):
        cpu.mem_write(base, block)
