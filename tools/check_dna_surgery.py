"""Set DNA Surgery or DNA Transplant, declare a type or attribute and replay the duel."""

import argparse
import struct
from pathlib import Path

import card_prop
import pac
from check_deck_redirect import NARUMI, prepare_encounter
from check_display_cells import RETURN, expect
from check_duel_ai import DEALS, Decision
from check_duel_opening import Opening
from check_field_value import DNA, OVERRIDE, check_selection, command, slot
from check_last_turn import STRIDE, answer_prompt, instance
from check_last_turn_battle import TrapDuel, battle_slots, trap_opening
from check_replay_actions import START
from check_replay_decks import Recorder, check_log, position, read_slots, restore
from check_replay_turns import PROFILE, WINDOW
from unicorn import UC_MEM_READ

TRANSPLANT = 0x171F
WATER, FIRE, WIND = 3, 4, 6
MACHINE, ZOMBIE = 7, 2
LAQUARI, DARIUS = 0x1C76, 0x1D08


def check_card_names(cards):
    for cid, name in ((LAQUARI, b"Gladiator Beast Laquari"), (DARIUS, b"Gladiator Beast Darius")):
        record = struct.unpack_from("<H", cards["card_intid.bin"], 2 * (cid - card_prop.CID_FIRST))[0]
        offset = 8 * (record & card_prop.INDEX_MASK)
        start, _, end = struct.unpack_from("<III", cards["card_indx_e.bin"], offset)
        expect("English name", cards["card_name_e.bin"][start:end].rstrip(b"\0"), name)


def check_shared_rows(m):
    """Check all six entry pointers, including records that have no playable source here."""
    for table, rows in (
        ("data_ov003_02279d74", (138,)),
        ("data_ov003_0227e64c", (91, 230, 231, 333)),
        ("data_ov003_022860d4", (197,)),
    ):
        for index in rows:
            entry = m.addr[table] + index * 24 + 20
            expect(f"{table} row {index}", m.word(entry), m.addr["Duel_SelectEffectRace"] | 1)


def check_capacity(m):
    """Five inline choices, then a marker and one command per extra choice."""
    state = m.addr["data_ov003_0229a9fc"]
    m.store(state + 0x58, 0x12345678)
    m.cpu.mem_write(WINDOW, bytes(32) + b"END!")
    for choice in range(1, 8):
        m.call("Duel_AppendEffectChoice", WINDOW, choice)
        expect("choice count", m.word(WINDOW + 0x10) >> 16, choice)
        if choice <= 5:
            expect("inline", m.word(m.queue + 8), 0)
        else:
            command(m, 40, 0xFFFF, choice, 0xFFFF)
            m.store(m.queue + 8, 0)
            m.store(state + 0x58, 0)
    expect("inline choices and marker", struct.unpack("<6H", m.cpu.mem_read(WINDOW + 20, 12)),
           (1, 2, 3, 4, 5, 0x5678))
    expect("event data untouched", m.cpu.mem_read(WINDOW + 32, 4), b"END!")


def select_race(m, race):
    expect("available races", m.events, [(54, 6, 241, 0xFFFFFFFF)])
    # Supply the display state and a zero-based cursor. The ARM handler converts it to a race.
    m.cpu.mem_write(WINDOW, bytes(1024))
    m.store(WINDOW + 4, 6)
    m.store(WINDOW + 8, m.events[0][3])
    m.store(WINDOW + 0x24, 22)
    m.store(WINDOW + 0x20, race - 1)
    expect("enabled", m.call("func_ov003_02157c34", WINDOW, race - 1, thumb=False), 1)
    m.call("func_ov003_0215c0c4", WINDOW, thumb=False)
    expect("recorded answer", m.word(m.query + 0x34), race)


def select_attribute(m, attribute, mask):
    expect("available attributes", m.events, [(54, 7, 242, mask << 16 | 1)])
    m.cpu.mem_write(WINDOW, bytes(1024))
    m.store(WINDOW + 4, 7)
    m.store(WINDOW + 8, m.events[0][3])
    m.store(WINDOW + 0x24, 7)
    m.store(WINDOW + 0x20, attribute - 1)
    enabled = [m.call("func_ov003_02157c34", WINDOW, i, thumb=False) for i in range(7)]
    expect("seven cursors", enabled, [mask >> i & 1 for i in range(1, 8)])
    expect("enabled", enabled[attribute - 1], 1)
    m.call("func_ov003_0215c0c4", WINDOW, thumb=False)
    expect("recorded attribute bit", m.word(m.query + 0x34), 1 << attribute)
    expect("cannot select twice", m.call("func_ov003_02157c34", WINDOW, attribute - 1, thumb=False), 0)


def check_transplant(m, effective):
    expect("printed FIRE", m.call("Card_GetAttribute", LAQUARI), FIRE)
    expect("base attribute", m.call("Duel_GetFieldBaseAttribute", 1, 2), FIRE)
    expect("field attribute", m.call("Duel_GetFieldAttribute", 1, 2), effective)
    expect("field mask", m.call("Duel_GetFieldAttributeMask", 1, 2), 1 << effective)
    expect("still Beast-Warrior", m.call("Duel_GetFieldRace", 1, 2), 12)


def check_ai_request(root, mask):
    """Initialize the AI with a deal, then inspect its queued request before it chooses."""
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    deal = next(d for d in DEALS if d.seed == 44967)
    _, recorder, decks = prepare_encounter(root, pac.nitrofs_files(rom), NARUMI, NARUMI.stem, first=1, seed=deal.seed)
    m = Decision(root, rom, recorder)
    m.decide(decks, deal, local=True)
    m.events.clear()
    request = RETURN - 0x900
    m.store(m.addr["gDuelControlModes"] + 4, 1)
    m.cpu.mem_write(request, struct.pack("<HBB8xH22x", TRANSPLANT, 1, 7, 1))
    m.cpu.mem_write(slot(m, 1, 7), struct.pack("<5I", TRANSPLANT | 0x4000, 7, 1, 0, 0))
    expect("start AI attribute job", m.call("Duel_SelectEffectAttribute", request), 0)
    m.call("DuelSelection_Update")
    work = m.addr["data_ov003_0229deac"] + 0x5104
    expect("AI job, card, mask and count", tuple(m.word(work + i) for i in (0, 4, 44, 48)),
           (0x3EC, TRANSPLANT, mask, 1))
    expect("no AI window", m.events, [])


def check_multiple_attributes(m):
    """Supply two legal bits to job 12. It keeps both and reports the lowest index."""
    m.call("DuelSelection_StartAttribute", 0, TRANSPLANT, 2, 0xC2)
    m.call("DuelSelection_Update")
    expect("two picks", m.events, [(54, 7, 242, 0xC20002)])
    m.store(m.addr["gDuelState"] + 0x3134, 0xC0)
    m.call("DuelSelection_Update")
    result = m.addr["gDuelSelectionResult"] + 6
    expect("WIND and DIVINE", struct.unpack("<2H", m.cpu.mem_read(result, 4)), (0xC0, WIND))


def check_field_choices(m):
    """The other caller filters single-attribute monsters before asking the player."""
    state = m.addr["gDuelFieldSelection"] + 0x5C
    result = m.addr["data_ov003_0229de54"] + 0x24
    for side in (0, 1):
        for cid in (0x1EFE, 0x20AD):  # Gozen Match and Battle of the Elements
            for zone in range(5):
                m.cpu.mem_write(slot(m, side, zone), bytes(20))
            m.store(state, 0)
            m.events.clear()
            for zone, card, pose, flags in (
                (0, 0x1E5A, 1, 0),  # Dark Simorgh has two attributes.
                (1, LAQUARI, 0, 0),
                (2, LAQUARI, 1, 1 << 21),
            ):
                m.cpu.mem_write(slot(m, side, zone), struct.pack("<5I", card, 1, pose, 0, flags))
            for zone, expected in ((None, 0), (3, 1 << FIRE)):
                if zone is not None:
                    m.cpu.mem_write(slot(m, side, zone), struct.pack("<5I", LAQUARI, 1, 1, 0, 0))
                m.cpu.mem_write(result, b"\xff\xff")
                expect("automatic choice", m.call("DuelSelection_ChooseFieldAttribute", side, cid), 1)
                expect("automatic mask", m.word(result) & 0xFFFF, expected)
                expect("no window", m.events, [])
            m.cpu.mem_write(slot(m, side, 4), struct.pack("<5I", 0x0FA7, 1, 1, 0, 0))  # LIGHT
            expect("multiple choices", m.call("DuelSelection_ChooseFieldAttribute", side, cid), 0)
            expect("LIGHT or FIRE", m.events, [(54, 7, 356, 0x00120001)])
            m.store(m.addr["gDuelState"] + 0x3134, 1 << FIRE)
            expect("accept FIRE", m.call("DuelSelection_ChooseFieldAttribute", side, cid), 1)
            expect("chosen bit", m.word(result) & 0xFFFF, 1 << FIRE)


def check_attribute_rows(m, water_wind, mask):
    request = RETURN - 0x900
    address = slot(m, 0, 5)
    for table, index, cid in (
        ("data_ov003_02279d74", 504, 0x1FAC),
        ("data_ov003_0227e64c", 509, TRANSPLANT),
        ("data_ov003_022860d4", 500, 0x197D),
    ):
        row = m.addr[table] + index * 24
        expect("CID", m.word(row) & 0xFFFF, cid)
        expect("callback", m.word(row + 20), m.addr["Duel_SelectEffectAttribute"] | 1)
        m.cpu.mem_write(request, struct.pack("<HBB8xH22x", cid, 0, 5, 0x101))
        # A stale instance or a disabled source must not open the window.
        m.store(m.addr["gDuelResponse"], 0)
        for tag, flags in ((1, 0), (0x101, 1 << 26)):
            card = cid | (tag & 1) << 14 | (tag >> 1) << 23
            m.cpu.mem_write(address, struct.pack("<5I", card, 7, 1, 0, flags))
            expect("ignored source", m.call("Duel_SelectEffectAttribute", request), 1)
            expect("step unchanged", m.word(m.addr["gDuelResponse"]), 0)
        m.store(address + 16, 0)
        expect("matching nine-bit instance", m.call("Duel_SelectEffectAttribute", request), 0)
        expect("ready for reply", m.word(m.addr["gDuelResponse"]), 1)
        allowed = mask if cid == TRANSPLANT else 0xFF
        packed = m.word(m.addr["gDuelFieldSelection"] + 0x7C)
        expect("request parameters", packed, allowed << 24 | 1 << 16 | cid)
        # Supply a result independently of the cursor test to isolate the effect callback.
        m.store(m.addr["gDuelSelectionResult"] + 8, WATER)
        expect("process answer", m.call("Duel_SelectEffectAttribute", request), 0)
        value = WIND if water_wind and cid == TRANSPLANT else WATER
        expect("stored choice", struct.unpack("<2H", m.cpu.mem_read(request + 18, 4)), (1, value))
        if cid == TRANSPLANT:
            expect("field write and announcement", m.word(m.queue + 8), 2)
            expect("two commands", struct.unpack("<8H", m.cpu.mem_read(m.commands, 16)),
                   (57, 5, value, 0, 8, 4, value, 0))
        else:
            command(m, 8, 4, WATER, 0)
        expect("finish", m.call("Duel_SelectEffectAttribute", request), 1)
        m.store(m.queue + 8, 0)


def run_duel(m, choice, effective, laquari_machine, mask):
    transplant = m.cid == TRANSPLANT
    # Playback skips the local prompts. The gap is eight updates at activation.
    offset = 8 if m.replay else 0
    while m.updates < (202 if m.replay else 203):
        m.step(end=m.replay and m.updates == 201)
        tick = m.updates + offset
        if m.replay and transplant:
            expect("no attribute window on playback", [e for e in m.events if e[:2] == (54, 7)], [])
        if not m.replay:
            if m.word(m.query + 0x2C) == 3:
                answer_prompt(m, tick == 138)
            if tick == 154:
                if transplant:
                    select_attribute(m, choice, mask)
                else:
                    select_race(m, choice)
            for event in list(m.events):
                if event == (6, 0, 0, 0):
                    m.check_turn()
                    player = m.players + STRIDE
                    expect("Laquari on field", m.call("Duel_GetFieldCid", 1, 2), LAQUARI)
                    expect("Darius still in hand", m.word(player + 0x124 + 8) & 0x3FFF, DARIUS)
                    if transplant:
                        check_transplant(m, FIRE)
                    if laquari_machine is not None:
                        expect("before activation", m.call("Duel_HasFieldRace", 1, 2, MACHINE), int(laquari_machine))
                if event[0] == 4 and tick < 203:
                    m.respond(event[1])
        if tick == 144:
            expect("activation", m.events, [(75, 1, 7, 1)])
            expect("registered by controller", m.registrations, [
                (m.addr["func_ov003_0224b094"] + 0xC5, (0x80070000 | m.cid, instance(m.trap), 0)),
            ])
        elif tick == 151:
            expect("trap", m.events, [(34, 16399, m.cid, instance(m.trap))])
        elif tick == 156 and transplant:
            result = m.addr["gDuelSelectionResult"] + 6
            expect("reply mask and first attribute", struct.unpack("<2H", m.cpu.mem_read(result, 4)),
                   (1 << choice, choice))
            expect("two commands", m.word(m.queue + 8), 2)
            expect("store and announce", struct.unpack("<8H", m.cpu.mem_read(m.commands, 16)),
                   (0x8039, 7, effective, 0, 0x8008, 4, effective, 0))
        elif tick == 156:
            command(m, 0x8039, 7, effective, 0)
        elif tick == 157 and transplant:
            expect("stored attribute", m.word(slot(m, 1, 7) + 12), effective)
        elif tick == 157:
            command(m, 0x8008, 3, effective, 0)
        elif tick == 160:
            expect("chain", m.events, [(51, 1, 7, 1)])
        elif tick == 196:
            player = m.players + STRIDE
            expect("same trap", m.word(player + 0xC0), m.trap)
            expect("stored choice", m.word(player + 0xCC), effective)
            expect("still active", m.call("Duel_IsFieldCardActive", 1, 7, m.cid), 1)
            if transplant:
                check_transplant(m, effective)
                continue
            expect("printed Beast-Warrior", m.call("Card_GetRace", LAQUARI), 12)
            expect("base race", m.call("Duel_GetFieldBaseRace", 1, 2), 12)
            expect("effective field race", m.call("Duel_GetFieldRace", 1, 2), effective)
            expect("field race mask", m.call("Duel_GetFieldRaceMask", 1, 2), 1 << effective)
        elif tick == 207 and m.replay:
            expect("surrender result", m.events, [(2, 1, 13, 0)])
    if not m.replay:
        expect("main phase", m.events, [(4, 2, 0, 0)])
        expect("surrendering player", m.word(m.query + 0x74), 0)
        m.call("func_ov003_0224c4f4")
        m.call("func_ov003_0219cf38", 0)
        m.finish(0)


def record_dna(root, cards, archives, slots, choice, effective, *, laquari_machine=None, cid=DNA,
               mask=0xFF, record_root=None):
    check_card_names(cards)
    # Keep the trap at index 15 after sorting and preserve both packed deck lengths.
    pair = battle_slots(cards, archives, slots, cid, fillers=(0x0D49, 0x10DF, 0x0D48, 0x0DE7))
    source = Recorder(record_root or root, cards)
    header, offset = source.header(pair, turn=1, profile=PROFILE)
    expect("first action", offset, START)
    handler = "Duel_SelectEffectAttribute" if cid == TRANSPLANT else "Duel_SelectEffectRace"
    answer = 1 << choice if cid == TRANSPLANT else choice
    for replay in (False, True):
        link = root if replay else record_root or root
        m = TrapDuel(link, cards, source, replay=replay, life=None, cid=cid, gate=None, handler=handler)
        run_duel(m, choice, effective, laquari_machine, mask)
        if replay:
            if cid == TRANSPLANT:
                expect("consume declaration", (147, UC_MEM_READ, 48, 2) in m.reads, True)
            position(m, START + 63, 29)
            check_log(m, m.initial)
        else:
            position(m, START + 64, 30)
            actions = trap_opening() + bytes([0x88, answer]) + bytes([8, 0, 0x88, 0]) * 3 + bytes([17, 18])
            struct.pack_into("<HH", header, 0x220, 8000, 8000)
            header[START:START + len(actions)] = actions
            check_log(m, header)
            record = bytes(m.cpu.mem_read(m.log, START + len(actions)))
            if record_root:
                # Restore only the recorded bytes using the playback build.
                source = Recorder(root, cards)
                source.header(pair, turn=1, profile=PROFILE)
            source.cpu.mem_write(source.log, record)
            source.store(source.config + 0x80, 13)
            restore(source, pair, record)
    return record, m.word(m.duel + 0x40)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="+", type=Path)
    parser.add_argument("--machine-zombie", action="store_true", help="expect DNA Surgery to map Machine to Zombie")
    parser.add_argument("--transplant", action="store_true", help="test DNA Transplant instead of DNA Surgery")
    edits = parser.add_mutually_exclusive_group()
    edits.add_argument("--exclude-water", type=Path, metavar="BASE",
                       help="expect WATER disabled, then replay WATER recorded with BASE")
    edits.add_argument("--water-wind", action="store_true", help="expect DNA Transplant to map WATER to WIND")
    args = parser.parse_args()
    if (args.water_wind or args.exclude_water) and not args.transplant:
        parser.error("--water-wind and --exclude-water require --transplant")
    if args.transplant and args.machine_zombie:
        parser.error("--machine-zombie requires DNA Surgery")
    cards, _, archives, slots = read_slots(args.links[0] / "yugioh2011_eur.nds")
    for root in args.links:
        control = Opening(root, cards)
        if args.transplant:
            mask = 0xF7 if args.exclude_water else 0xFF
            check_attribute_rows(control, args.water_wind, mask)
            check_ai_request(root, mask)
            check_multiple_attributes(Opening(root, cards))
            check_field_choices(Opening(root, cards))
            effective = WIND if args.water_wind else WATER
            for choice in (1, 7):
                record_dna(root, cards, archives, slots, choice, choice, cid=TRANSPLANT, mask=mask)
            record_dna(root, cards, archives, slots, WATER, effective, cid=TRANSPLANT, record_root=args.exclude_water)
            print(f"{root} OK: DNA Transplant, mask {mask:#x}, AI request, field choices, "
                  f"LIGHT, DIVINE and WATER -> {effective} on playback")
            continue
        check_shared_rows(control)
        check_capacity(control)
        check_selection(Opening(root, cards), 0, OVERRIDE, OVERRIDE)
        effective = ZOMBIE if args.machine_zombie else MACHINE
        for choice in (1, MACHINE, 22):
            record_dna(root, cards, archives, slots, choice, effective if choice == MACHINE else choice)
        print(f"{root} OK: five inline choices, DNA Surgery, races 1, 7 -> {effective}, 22 and three replays")


if __name__ == "__main__":
    main()
