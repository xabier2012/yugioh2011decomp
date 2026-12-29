"""Verify Salida's two legal Future Fusion targets in the linked duel and edited PAC."""

import struct
from pathlib import Path

import pac
from check_deck_redirect import DECK, SALIDA
from check_display_cells import ARGS, expect
from check_shift import (
    check_ai_fusion_calls,
    check_ai_score_calls,
    check_ai_turn_calls,
    overlays,
)
from unicorn import UC_HOOK_CODE

DRAGON, JOKER = 6204, 6454


def fusion_files(files, link_rom, path):
    """Require the same executable and just two substitutions in one YDC."""
    members = dict(pac.parse_pac(files[DECK]))
    name = SALIDA.stem.lower() + ".ydc"
    raw = bytearray(members[name])
    expect("Salida deck counts", struct.unpack_from("<H", raw, 8), (40,))
    expect("Dark Blade in slot 9", struct.unpack_from("<H", raw, 28), (5581,))
    expect("original extra deck", struct.unpack_from("<4H", raw, 90), (3, JOKER, JOKER, JOKER))
    struct.pack_into("<H", raw, 92, DRAGON)
    members[name] = bytes(raw)
    missing = {**files, DECK: pac.pack_pac(list(members.items()))}
    struct.pack_into("<H", raw, 28, 5582)
    members[name] = bytes(raw)
    edited = pac.pack_pac(list(members.items()))
    start = link_rom.find(files[DECK])
    expect("unique deck archive", start >= 0 and link_rom.count(files[DECK]) == 1, True)
    expect("deck archive size", len(edited), len(files[DECK]))
    expected = link_rom[:start] + edited + link_rom[start + len(edited):]
    expect("only Salida's two substitutions", path.read_bytes() == expected, True)
    return {**files, DECK: edited}, missing


def observe_choice(duel):
    """Record both the dry run in overlay 5 and the selection during resolution."""
    trace = []
    info = duel.addr["gDuelTargetList"]
    score = duel.addr["DuelAI_ScoreTarget"]
    select = duel.addr["Duel_SetTargetIndex"]

    def capture(cpu, pc, size, data):
        if duel.updates not in (84, 122):
            return
        value = cpu.reg_read(ARGS[0])
        if pc == score:
            work = cpu.reg_read(ARGS[2])
            expect("scoring mode", cpu.reg_read(ARGS[1]), 0)
            expect("effect CID", duel.word(work + 12) & 0xFFFF, 6782)
            trace.append((duel.updates, "row", value))
        elif pc == select:
            count = duel.word(info + 4) >> 16
            rows = tuple(duel.word(info + 12 + i * 4) for i in range(count))
            trace.append((duel.updates, "choice", value, rows))
        else:
            trace.append((duel.updates, "score", value))

    for pc in (score, score + 0x36, select):
        duel.cpu.hook_add(UC_HOOK_CODE, capture, begin=pc, end=pc)
    return trace


def check_scores(trace, prefer_dragon, missing):
    expected = []
    for tick in (84, 122):
        rows = (0x15005936, 0x15805936)
        if not missing:
            rows = (0x1480583C, *rows)
            expected.extend([(tick, "row", 0), (tick, "score", 204200 if prefer_dragon else 202200)])
        # Only the first copy of Joker is scored in this deal.
        expected.extend([(tick, "row", 0 if missing else 1), (tick, "score", 203800),
                         (tick, "choice", 0 if missing or prefer_dragon else 1, rows)])
    expect("Future Fusion scores and choices", trace, expected)


def check_growth(root, rom, prefer_dragon):
    start = overlays(rom)["ov005"][1]
    image = (root / "build/arm9_ov005.bin").read_bytes()
    growth = 36 if prefer_dragon else 0
    # Growing overlay 3 can move the entire AI overlay before its own score edit.
    base_delta = start - 0x022C5900
    original = Path("extract/eur/arm9_overlays/ov005.bin").read_bytes()
    check_ai_turn_calls(original, image, growth, base_delta=base_delta)
    check_ai_fusion_calls(start, image, growth, base_delta=base_delta)
    check_ai_score_calls(start, image, growth, wrapper_growth=growth, base_delta=base_delta)
