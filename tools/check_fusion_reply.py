"""Interrupt Salida's Future Fusion with a spell drawn from the player's deck."""

import struct

import pac
from check_deck_redirect import DECK, PLAYER
from check_display_cells import expect
from check_duel_ai import ANSWER
from check_fusion_choice import JOKER
from check_future_fusion import PROMPT, SPELL, check_registration
from check_last_turn import answer_prompt, instance

TYPHOON, TRUNADE = 4909, 4910
DE_SPELL = 4843


def reply_files(files, rom, path):
    """Require one substitution in the player's saved deck template and no other ROM changes."""
    members = dict(pac.parse_pac(files[DECK]))
    offset = 10 + 27 * 2
    raw = bytearray(members[PLAYER])
    expect("player main count", struct.unpack_from("<H", raw, 8), (40,))
    expect("Insect Imitation", struct.unpack_from("<H", raw, offset), (5131,))
    edited = path.read_bytes()
    start = rom.find(files[DECK])
    expect("unique deck archive", start >= 0 and rom.count(files[DECK]) == 1, True)
    for replacement, draw in ((DE_SPELL, TYPHOON), (TRUNADE, TRUNADE)):
        struct.pack_into("<H", raw, offset, replacement)
        members[PLAYER] = bytes(raw)
        archive = pac.pack_pac(list(members.items()))
        expect("deck archive size", len(archive), len(files[DECK]))
        if edited == rom[:start] + archive + rom[start + len(archive):]:
            return {**files, DECK: archive}, draw
    raise SystemExit("expected only De-Spell or Giant Trunade in player main[27]")


def pile(duel, player, offset, count):
    cards = (duel.word(player + offset + i * 4) for i in range(duel.word(player + count)))
    return [(card & 0x3FFF, instance(card)) for card in cards]


def choose(duel, current, event, draw, activate, inputs, set_only, turn):
    side = duel.word(duel.query + 0x74)
    expect("active player", side, current % 2)
    kind = event[1]
    if kind == 1:
        duel.call(ANSWER, side, 13, 0, 12)
    elif kind == 2:
        if current == 2 and not inputs:
            expect("turn 2 draw", pile(duel, duel.players, 0x124, 12)[5], (draw, 12))
            expect("can activate from hand", duel.call("func_ov003_0224bc40", 0, 11, 5) & 8, 0 if set_only else 8)
            inputs.append(kind)
            if activate:
                duel.call(ANSWER, 0, 11, 5, 3)
                return
        duel.call("func_ov003_0224c4cc", 5)
    elif kind == 8:
        duel.call(ANSWER, side, 11, 4, 11)
    elif kind == 7 and current == 2:
        expect("place drawn spell", event[2], 12)
        expect("own spell zone", duel.call("func_ov003_0224bc40", 0, 7, 0), 0x800)
        duel.call(ANSWER, 0, 7, 0, 11)
        inputs.append(kind)
    elif kind == 9:
        expect("targeting spell", (current, event[2]), (2, TYPHOON))
        for zone, expected in ((6, 0), (7, 0x800)):
            expect("empty zone vs Future Fusion", duel.call("func_ov003_0224bc40", 1, zone, 0), expected)
        duel.call(ANSWER, 1, 7, 0, 11)
        expect("accepted target", [duel.word(duel.query + i) for i in (0x58, 0x64, 0x68, 0x78, 0x7C)],
               [1, SPELL, 71, 1, 7])
        inputs.append(kind)
    else:
        expect("Joker placement", (current, event), (turn, (4, 7, 85, 0xFFFFFFFF)))
        duel.call(ANSWER, side, 2, 0, 11)


def check_reply(duel, draw, activate, set_only, return_target, banish_target, turn):
    """Use local controls after Salida has registered the three materials and Joker."""
    player = duel.players
    rival = player + 0xB3C
    field = rival + 0x34
    spell = field + 7 * 20
    materials = [(5559, 47), (5558, 45), (5503, 31)]
    expect("materials before response", pile(duel, rival, 0x55C, 20), materials)
    check_registration(duel, spell, JOKER, turn - 1)
    copies = [(JOKER, 85), (JOKER, 87), (JOKER, 83)]
    expect("three Jokers", pile(duel, rival, 0x4E4, 24), copies)
    duel.store(duel.modes + 4, 0)
    inputs, events = [], []
    # Watch for a late summon even if the shortened timer was interrupted.
    last_turn = 5 if activate else turn
    while duel.updates < 550:
        step = duel.advance(duel.updates + 1)
        current = duel.word(duel.duel + 0x40) + 1
        for _, event in step:
            if event[0] == 4:
                choose(duel, current, event, draw, activate, inputs, set_only, turn)
            elif event[0] in (34, 37, 57) or (event[0] == 26 and event[1] & 0x7F in (12, 71, 85)):
                events.append((current, event))
        if duel.word(duel.query + 0x2C) == 3:
            answer_prompt(duel, False, window=PROMPT)
        if current == last_turn and any(event == (5, 1, 2, 0) for _, event in step):
            break
    else:
        raise SystemExit(f"Future Fusion did not reach turn {last_turn}")

    expected = [(2, (26, 12, 26, 342))]
    if activate:
        returned = draw == TRUNADE or return_target
        transfer = (26, 0x50047, 16399, 16605)
        if returned:
            transfer = (26, 71, 16399, 343)
        elif banish_target:
            transfer = (26, 71, 16399, 16415)
        expect("spell placement and targeting", inputs, [2, 7, 9] if draw == TYPHOON else [2, 7])
        expected.extend([
            (2, (26, 0x3000C, 16726, 16398)),
            (2, (34, 16398, draw, 12)),
            (2, transfer),
            (2, (26, 12, 16398, 16412)),
        ])
        expect("cleared spell and effect list", (duel.word(spell), duel.word(spell + 8) >> 16), (0, 0))
        expect("empty monster zones", duel.cpu.mem_read(field, 100), bytes(100))
        expect("spent spell", pile(duel, player, 0x55C, 20), [(draw, 12)])
        expect("returned Future Fusion", (SPELL, 71) in pile(duel, rival, 0x124, 12), returned)
        # Returning the spell gives Salida a seventh card on turn 3. Discard slot 4 at the hand limit.
        if returned:
            materials.append((5323, 21) if return_target else (5799, 61))
        elif not banish_target:
            materials.append((SPELL, 71))
    else:
        expect("pass after the draw", inputs, [2])
        expected.extend((n, (37, 0x701, n // 2, 71)) for n in range(3, turn + 1, 2))
        expected.extend([
            (turn, (34, 15, SPELL, 71)), (turn, (26, 0x20055, 25, 0x4005)), (turn, (57, 0x4005, 85, 0)),
        ])
        card = duel.word(field + 2 * 20)
        expect("Joker on field", (card & 0x3FFF, instance(card)), copies.pop(0))
        expect("Future Fusion still active", duel.word(spell) & 0x3FFF, SPELL)
        expect("unused response", (draw, 12) in pile(duel, player, 0x124, 12), True)
    expect("turns and transfers", events, expected)
    removed = [(SPELL, 71)] if banish_target and activate else []
    expect("Salida banished pile", pile(duel, rival, 0x7B4, 28), removed)
    expect("player banished pile", pile(duel, player, 0x7B4, 28), [])
    if removed:
        expect("banished card bit", duel.word(rival + 0x7B4) & (1 << 19), 1 << 19)
    expect("materials and discarded or destroyed cards", pile(duel, rival, 0x55C, 20), materials)
    expect("remaining Extra Deck", pile(duel, rival, 0x4E4, 24), copies)
