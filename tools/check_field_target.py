"""Check field choices, command 40 and Spirit Reaper's source-specific field marker in ARM."""

import argparse
import struct
from collections import Counter
from pathlib import Path

from check_display_cells import ARGS, RETURN, STACK, expect
from check_duel_opening import Opening
from check_field_value import slot
from check_replay_decks import read_slots
from check_shift import destination, overlays
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP

SOURCE = RETURN - 0x900
REAPER, NIGHTMARE, SERVANT = 0x1596, 0x1598, 0x21B2
MONSTER, TRAP = 0x19C9, 0x137D
APPEND = "Duel_AppendFieldTarget"
CHOICE = "Duel_AppendFieldChoice"
IS_MONSTER = "Duel_IsMonsterEffectSource"


def check_links(root, m, ignore, allow_axe, rival_marker):
    """Check external callers and decode the resized routine separately."""
    ai_start = overlays((root / "yugioh2011_eur.nds").read_bytes())["ov005"][1]
    ai = (root / "build/arm9_ov005.bin").read_bytes()
    targets = {0x022347B0: APPEND, 0x02234634: CHOICE, 0x021D2AD8: IS_MONSTER}
    for module, expected in (("ov003", [30, 8, 18]), ("ov005", [0, 16, 2])):
        path = Path("config/eur/arm9/overlays") / module / "relocs.txt"
        counts = dict.fromkeys(targets, 0)
        for line in path.read_text().splitlines():
            if "kind:thumb_call" not in line or "module:overlay(3)" not in line:
                continue
            fields = dict(item.split(":", 1) for item in line.split())
            original = int(fields["to"], 16)
            if original not in targets:
                continue
            site = int(fields["from"], 16)
            if 0x022347B0 <= site < 0x02234880:
                continue
            if module == "ov005":
                # The shift probe pads the text inside the overlay without moving its load address.
                site += m.addr["DuelAI_CheckRivalry"] - 0x02320B38
                word = struct.unpack_from("<I", ai, site - ai_start)[0]
            else:
                word = m.word(site)
            expect(f"{module} call {site:#x}", destination("thumb_call", site, word), m.addr[targets[original]])
            counts[original] += 1
        expect(f"{module} calls", list(counts.values()), expected)

    # The additional guard introduces a second call to the source test.
    start = m.addr[APPEND]
    calls = Counter()
    size = 0xE4 if allow_axe else 0xE0 if ignore else 0xD8 if rival_marker else 0xD0
    for site in range(start, start + size - 2, 2):
        word = m.word(site)
        if word & 0xF800F800 == 0xF800F000:
            calls[destination("thumb_call", site, word)] += 1
    expected = [CHOICE, "Duel_QueueInstanceTarget", "Duel_GetFieldCid", IS_MONSTER, "Duel_QueueSlotEffect",
                "Duel_QueueSlotEffect"]
    if ignore:
        expected.append(IS_MONSTER)
    expect("field target callees", calls, Counter(m.addr[name] for name in expected))


def prepare(m, side, cid, zone, position):
    address = slot(m, side, zone)
    card = cid | side << 14 | 11 << 23
    m.cpu.mem_write(address, struct.pack("<5I", card, 7, position, 0, 0))
    tag = 22 + side
    m.store(m.addr["data_ov003_0229c33c"] + 8 * tag, cid | 2 << 17)
    m.store(m.duel + 0x2C, 5)
    return tag


def check_card_source(m):
    """Observe the temporary source at the shared check without replacing its result."""
    seen = []

    def observe(cpu, pc, size, data):
        address, side, slot, mode = (cpu.reg_read(reg) for reg in ARGS)
        options = struct.unpack("<II", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 8))
        seen.append((bytes(cpu.mem_read(address, 36)), side, slot, mode, options))

    pc = m.addr["func_ov003_021b021c"]
    hook = m.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)
    try:
        for side in (0, 1):
            prepare(m, side, SERVANT, 2, 1)
            for opposing, cid, zone, mode in ((1, MONSTER, 4, 0), (0, TRAP, 5, 1)):
                # Leave nonzero bytes under the stack pointer to check the full clear.
                m.cpu.mem_write(STACK - 64, b"\xA5" * 64)
                result = m.call("Duel_CheckFieldEffectFromCard", side, 2, opposing, cid, zone, mode)
                source = struct.pack("<HBB32x", cid, side ^ opposing, zone)
                expect("source at shared check", seen, [(source, side, 2, mode, (0, 0))])
                expect("field check result", result, 1)
                seen.clear()
    finally:
        m.cpu.hook_del(hook)


def check_target(m, side, cid, source, reacts, *, zone=2, position=1):
    source_side, source_zone, source_cid, registered, monster = source
    tag = prepare(m, side, cid, zone, position)
    instance = 18 + source_side if registered else 0
    if instance:
        m.store(m.addr["data_ov003_0229c33c"] + 8 * instance, registered)
    m.cpu.mem_write(SOURCE, struct.pack("<HBB8xH22x", source_cid, source_side, source_zone, instance))
    label = f"{cid:#x} on {side}/{zone} from {source}"
    expect(f"{label} source", m.call(IS_MONSTER, SOURCE), int(monster))
    m.call(APPEND, SOURCE, side, zone)
    choice = side | zone << 1 | tag << 5 | 2 << 14
    expect("field choice", struct.unpack("<BBHH", m.cpu.mem_read(SOURCE + 16, 6)), (1, 1, 1, choice))
    expect(f"{label} commands", m.word(m.queue + 8), 1 + int(reacts))
    expect("target", struct.unpack("<4H", m.cpu.mem_read(m.commands, 8)), (40 | side << 15, zone, tag, 1))
    if reacts:
        command = struct.unpack("<4H", m.cpu.mem_read(m.commands + 8, 8))
        expect("marker command", command, (53 | side << 15, zone | 0x200, REAPER, instance))

    for _ in range(8):
        if not m.word(m.queue + 8):
            break
        m.call("func_ov003_021c4028")
    expect("queue drained", m.word(m.queue + 8), 0)
    expect("effect head", m.word(slot(m, side, zone) + 8) >> 16, int(reacts))
    if reacts:
        node = m.addr["data_ov003_0229d33c"] + 10
        expect("marker", struct.unpack("<5H", m.cpu.mem_read(node, 10)), (REAPER, 2, instance, 5, 0))
    for value in (instance, instance + 2):
        found = m.call("Duel_HasSlotEffectValue", side, zone, REAPER, value)
        expect("marker for source", found, int(reacts and value == instance))


def check_overflow(m, side, function):
    tag = prepare(m, side, MONSTER, 2, 1)
    m.cpu.mem_write(SOURCE, bytes(36))
    for i in range(7):
        m.store(m.addr["data_ov003_0229a9fc"] + 0x58, 37 + i)
        m.call(function, SOURCE, side, 2)
    inline = side | 4 | tag << 5 | 2 << 14
    count = 7 if function == APPEND else 0
    fields = struct.unpack("<BBH6H", m.cpu.mem_read(SOURCE + 16, 16))
    expect("inline and overflow", fields, (count, 1, 7, *([inline] * 5), 42))
    ordinals = range(1, 8) if function == APPEND else (0xFFFF, 0xFFFF)
    expect("overflow queue", m.word(m.queue + 8), len(ordinals))
    for i, ordinal in enumerate(ordinals):
        command = struct.unpack("<4H", m.cpu.mem_read(m.commands + i * 8, 8))
        expect("overflow command", command, (40 | side << 15, 2, tag, ordinal))


def check_link(root, cards, ignore, axe_side, rival_marker):
    m = Opening(root, cards)
    check_links(root, m, ignore, axe_side is not None, rival_marker)
    # Restore the queue, registry and effect pool between independent positions.
    start = m.addr["data_ov003_02298e58"]
    initial = bytes(m.cpu.mem_read(start, m.addr["data_ov003_0229deac"] - start))

    def reset():
        m.cpu.mem_write(start, initial)
        m.events.clear()

    check_card_source(m)
    for side in (0, 1):
        other = 1 - side
        trap = (other, 5, TRAP, TRAP, False)
        monster = (other, 4, MONSTER, MONSTER, True)
        # Include contradictory CIDs to distinguish slot priority from the off-field fallback.
        for source in (trap, monster, (side, 0, MONSTER, MONSTER, True),
                       (other, 10, MONSTER, MONSTER, False), (other, 11, MONSTER, TRAP, True),
                       (other, 14, TRAP, MONSTER, True), (other, 14, TRAP, 0, False)):
            source_side, _, _, _, is_monster = source
            opposing_monster = source_side != side and is_monster
            for cid, reacts in ((REAPER, not (ignore and opposing_monster)), (NIGHTMARE, True),
                                (SERVANT, not is_monster or (rival_marker and opposing_monster)), (MONSTER, False)):
                reset()
                check_target(m, side, cid, source, reacts)
        for owner in (side, other):
            for target in (SERVANT, REAPER):
                reset()
                reacts = not (axe_side == (owner ^ side) and target == SERVANT)
                check_target(m, side, target, (owner, 7, 0x10D6, 0x10D6, False), reacts)
        for zone, position in ((4, 1), (5, 1), (2, 0)):
            reset()
            check_target(m, side, REAPER, trap, zone == 4, zone=zone, position=position)
        for function in (APPEND, CHOICE):
            reset()
            check_overflow(m, side, function)
    print(f"{root} OK: 4 card sources, 30 target callers, 70 positions, both overflow paths, "
          f"Axe side={axe_side}, ignore={ignore}, rival marker={rival_marker}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    edits = parser.add_mutually_exclusive_group()
    edits.add_argument("--allow-axe", dest="axe_side", action="store_const", const=0, help="allow own Axe")
    edits.add_argument("--allow-rival-axe", dest="axe_side", action="store_const", const=1, help="allow opposing Axe")
    edits.add_argument("--ignore-opposing-monsters", action="store_true", help="expect the Spirit Reaper edit")
    edits.add_argument("--rival-marker", action="store_true", help="mark Servant for opposing monster effects")
    args = parser.parse_args()
    cards, *_ = read_slots(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        check_link(root, cards, args.ignore_opposing_monsters, args.axe_side, args.rival_marker)


if __name__ == "__main__":
    main()
