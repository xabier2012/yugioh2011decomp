"""Follow Future Fusion after the AI has selected and sent its materials."""

import struct

from check_display_cells import RETURN, expect
from check_duel_ai import ANSWER
from check_fusion_choice import DRAGON, JOKER
from check_last_turn import answer_prompt, instance

# The replay harness's usual window overlaps overlay 5 during story duels.
PROMPT = RETURN - 0x800
SPELL = 6782


def check_registration(duel, spell, target, delay):
    """Follow the material nodes and the final record that stores a CID, not an instance."""
    index = duel.word(spell + 8) >> 16
    materials = (53, 55) if target == DRAGON else (47, 45, 31)
    records = [(3, card) for card in materials]
    records.append((1 | (delay << 4), target))
    for effect, value in records:
        expect("effect node present", index != 0, True)
        node = duel.addr["data_ov003_0229d33c"] + 10 * index
        cid, flags, stored, _, index = struct.unpack("<5H", duel.cpu.mem_read(node, 10))
        expect("Future Fusion registration", (cid, flags, stored), (SPELL, effect, value))
    expect("end of effect list", index, 0)
    return node


def cancel_registration(duel, spell):
    """Inject command 54 at the first phase choice. Leave the spell itself in play."""
    expect("empty queue", duel.word(duel.queue + 8), 0)
    duel.call("func_ov003_021c3bc8", 0x8000 | 54, 0x107, SPELL, 1)
    duel.call("func_ov003_021c4028")
    expect("registration cleared", duel.word(spell + 8) >> 16, 0)
    expect("queue drained", duel.word(duel.queue + 8), 0)


def check_ai_placement(duel, dragon, turn):
    """Leave Salida in control after the reveal. Only answer the player's prompts."""
    player = duel.players + 0xB3C
    field = player + 0x34
    spell = field + 7 * 20
    target = DRAGON if dragon else JOKER
    check_registration(duel, spell, target, turn - 1)
    expect("AI controller", duel.word(duel.modes + 4), 1)
    expect("initial Extra Deck", duel.word(player + 24), 3)
    placements = []
    while duel.updates < 1500:
        # Choosing the zone can take more than eight million instructions in one update.
        step = duel.advance(duel.updates + 1, limit=48000000)
        current = duel.word(duel.duel + 0x40) + 1
        for _, event in step:
            if event[0] == 4:
                expect("player prompt", duel.word(duel.query + 0x74), 0)
                if event[1] == 1:
                    duel.call(ANSWER, 0, 13, 0, 12)  # Draw.
                elif event[1] in (2, 5):
                    duel.call("func_ov003_0224c4cc", 5)  # Pass or decline.
                elif event[1] == 8:
                    expect("discard turn", current, 4)
                    duel.call(ANSWER, 0, 11, 6, 11)  # Discard the seventh card.
                else:
                    raise SystemExit(f"unexpected player prompt on turn {current}: {event}")
            elif event[0] == 57 and event[2] in (83, 85, 87):
                placements.append((current, event[2]))
            elif event == (5, 1, 2, 0) and current == 3 and turn == 5:
                expect("Extra Deck before the second standby", duel.word(player + 24), 3)
        if duel.word(duel.query + 0x2C) == 3:
            answer_prompt(duel, False, window=PROMPT)
        if current == turn and any(event == (5, 1, 2, 0) for _, event in step):
            break
    else:
        raise SystemExit(f"Salida did not reach Main Phase 1 of turn {turn}")

    expect("AI controller after placement", duel.word(duel.modes + 4), 1)
    expect("active spell", (duel.word(spell) & 0x3FFF, instance(duel.word(spell))), (SPELL, 71))
    expect("Extra Deck after placement", duel.word(player + 24), 2)
    cards = [duel.word(field + i * 20) for i in range(5)]
    tags = [instance(card) for card in cards if card & 0x3FFF == target]
    expect("chosen monster on the field", tags, [83 if dragon else 87])
    expect("AI placement turn and instance", placements, [(turn, tags[0])])


def check_summon(duel, dragon, turn, *, cancel=False):
    """Pass with both sides until Main Phase 1 of the expected turn."""
    player = duel.players + 0xB3C
    field = player + 0x34
    spell = field + 7 * 20
    target, tag, index = (DRAGON, 83, 2) if dragon else (JOKER, 87, 1)
    extra = player + 0x4E4
    before = list(struct.unpack("<3I", duel.cpu.mem_read(extra, 12)))
    expect("Extra Deck after material selection", [(card & 0x3FFF, instance(card)) for card in before],
           [(JOKER, 85), (JOKER, 87), (DRAGON, 83)] if dragon else [(DRAGON, 83), (JOKER, 87), (JOKER, 85)])
    expect("empty monster zones", duel.cpu.mem_read(field, 100), bytes(100))
    expect("extra count", duel.word(player + 24), 3)
    node = check_registration(duel, spell, target, turn - 1)
    duel.store(duel.modes + 4, 0)
    removed = False
    counters, events = [], []
    while duel.updates < 550:
        step = duel.advance(duel.updates + 1)
        current = duel.word(duel.duel + 0x40) + 1
        for _, event in step:
            if event[0] == 4:
                side = duel.word(duel.query + 0x74)
                kind = event[1]
                expect("active player", side, current % 2)
                if kind == 1:
                    duel.call(ANSWER, side, 13, 0, 12)  # Draw.
                elif kind == 2:
                    if cancel and current == 1:
                        cancel_registration(duel, spell)
                        removed = True
                    duel.call("func_ov003_0224c4cc", 5)  # End phase.
                elif kind == 8:
                    duel.call(ANSWER, side, 11, 4, 11)  # Discard.
                else:
                    expect("placement prompt", (current, event), (turn, (4, 7, tag, 0xFFFFFFFF)))
                    duel.call(ANSWER, side, 2, 0, 11)
            elif event[0] == 37:
                counters.append((current, event))
            elif event[0] in (34, 57) or (event[0] == 26 and event[1] & 0x20000):
                events.append((current, event))
            elif not removed and event in ((5, 1, 0, 0), (5, 0, 0, 0)):
                expect("remaining turn changes", duel.word(node) >> 16, 1 | ((turn - current) << 4))
        if duel.word(duel.query + 0x2C) == 3:
            answer_prompt(duel, False, window=PROMPT)
        if current == turn and any(event == (5, 1, 2, 0) for _, event in step):
            break
    else:
        raise SystemExit(f"Future Fusion did not reach Main Phase 1 of turn {turn}")

    expect("cancellation", removed, cancel)
    expect("spell still on field", (duel.word(spell) & 0x3FFF, instance(duel.word(spell))), (SPELL, 71))
    expect("standby counter", counters, [] if cancel else [
        (n, (37, 0x701, n // 2, 71)) for n in range(3, turn + 1, 2)
    ])
    expect("activation, transfer and placement", events, [] if cancel else [
        (turn, (34, 15, SPELL, 71)),
        (turn, (26, 0x20000 | tag, 25 + 64 * index, 0x4005)),
        (turn, (57, 0x4005, tag, 0)),
    ])
    expected = [0] * 5
    if not cancel:
        expected[2] = before.pop(index) | 0x8000
        before.append(0)
    expect("monster zones", [duel.word(field + 20 * i) for i in range(5)], expected)
    expect("extra count after standby", duel.word(player + 24), 3 if cancel else 2)
    expect("remaining copies", list(struct.unpack("<3I", duel.cpu.mem_read(extra, 12))), before)
