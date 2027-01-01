"""Exercise overlay 42 between the shop win and its return to the field."""

import struct
from dataclasses import replace

import card_prop
import pac
import rpg_ws
from check_display_cells import expect
from check_rpg_paths import STACK
from check_shift import overlays
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R4,
    UC_ARM_REG_SP,
)

ARCHIVE = "Data_arc_pac/RPG_SCRIPT_J.pac"
ORIGINAL = 5389
BLUE_EYES = 4007
# Independent expectations for the five invitations, including redirected opponents.
BOARDS = {
    760: (10, (5162, 8435, 8490, 7220, 5548, 4969)),
    770: (11, (7570, 8187, 8188, ORIGINAL, 7202, 6963)),
    780: (12, (4866, 8961, 8977, 6350, 7636, 4036)),
    790: (13, (5099, 8095, 8088, 4899, 7018, 6970)),
    800: (14, (6821, 8022, 8023, 4815, 7426, 7107)),
}


def memory_overlay(rom):
    row = overlays(rom)["ov042"]
    start, end = struct.unpack_from("<II", rom, pac.u32(rom, 0x48) + 8 * row[6])
    if not start < end <= len(rom):
        raise ValueError("invalid memory overlay extent")
    return row, rom[start:end]


def prize_files(files, rom, link_rom, *, event=770):
    """Require only the fourth prize edit in Salida's or Richard's record."""
    if rom is None:
        return files
    members = dict(pac.parse_pac(files[ARCHIVE]))
    script = rpg_ws.parse(members["duel01.lzws"])
    data = bytearray(script.data)
    offset = {770: 0x2A6E, 780: 0x2AAA}[event]
    expect("original fourth prize", struct.unpack_from("<H", data, offset), (BOARDS[event][1][3],))
    struct.pack_into("<H", data, offset, BLUE_EYES)
    members["duel01.lzws"] = replace(script, data=bytes(data)).pack()
    edited = rom.read_bytes()
    expect("memory overlay matches link", memory_overlay(edited) == memory_overlay(link_rom), True)
    actual = pac.nitrofs_files(edited)
    expect(f"only event {event} prize in NitroFS", actual == {**files, ARCHIVE: pac.pack_pac(list(members.items()))}, True)
    return actual


def present_files(files, rom, link_rom, factor):
    """Require the selected badge and GAME 4019 in English and Spanish, with no prize edits."""
    import zlib

    import game_text
    import lz
    import memory_present

    edited = rom.read_bytes()
    expect("memory overlay matches link", memory_overlay(edited) == memory_overlay(link_rom), True)
    actual = pac.nitrofs_files(edited)
    text = "Data_arc_pac/bin2.pac"
    art = "Data_arc_pac/Concentration.pac"
    messages = dict(pac.parse_pac(files[text]))
    for lang in ("e", "s"):
        index, data = f"game_indx_{lang}.bin", f"game_text_{lang}.bin"
        rows = game_text.export_lines(lang, messages[index], messages[data])
        rows[4019] = memory_present.reward_message(lang, rows[4019], factor)
        new_index, messages[data] = game_text.build_files("game", lang, messages[index], messages[data], rows)
        expect(f"unchanged GAME offsets ({lang})", new_index == messages[index], True)
    graphics = dict(pac.parse_pac(files[art]))
    name = memory_present.BADGE
    raw = lz.decompress(dict(pac.parse_pac(actual[art]))[name])
    expect(f"x{factor} badge tiles", zlib.crc32(raw), {3: 0x3048B162, 4: 0xA079D09E}[factor])
    graphics[name] = lz.compress(raw, graphics[name][0])
    expected = {**files, text: pac.pack_pac(list(messages.items())), art: pac.pack_pac(list(graphics.items()))}
    expect("only the two captions and reward badge in NitroFS", actual == expected, True)
    return actual


def init_memory_cards(story, game, cards):
    cpu = story.cpu
    db = game + 0x2000
    story.call("Card_InitFiles", db, thumb=True)
    for offset, delta, name in ((4, 0x1000, "card_name_e.bin"), (8, 0x17000, "card_indx_e.bin"),
                                (0x3C, 0x20000, "card_intid.bin")):
        cpu.mem_write(db + offset, struct.pack("<I", db + delta))
        cpu.mem_write(db + delta, cards[name])


def check_board(story, edited, multiplier, clear_pairs=None, fixed=False, hint=None, double_factor=None):
    """Use the linked script's candidates and the real card database."""
    cpu, addr = story.cpu, story.addr
    profile = addr["gSaveProfile"]
    game = 0x02350000
    cards = story.archives.members["bin2"]
    init_memory_cards(story, game, cards)

    selector, prizes = BOARDS[story.encounter.event]
    if edited and story.encounter.event in (770, 780):
        prizes = (*prizes[:3], BLUE_EYES, *prizes[4:])
    expect("script prizes", struct.unpack("<7I", cpu.mem_read(addr["gGameState"] + 0x14C4, 28)),
           (selector, *prizes))
    draws = []
    notices = []

    def intercept(cpu, pc, size, name):
        if name == "func_ov042_02161094":
            notices.append(cpu.reg_read(UC_ARM_REG_R1))
        if name == "rand" and not draws:
            raise SystemExit("extra draw in memory game")
        cpu.reg_write(UC_ARM_REG_R0, draws.pop(0) if name == "rand" else 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    # Substitute only random draws, sound, text and sprite operations.
    for name in ("rand", "MemoryTile_LoadFace", "func_ov042_02161094", "func_02034b80",
                 "func_ov042_0215d4a0", "func_ov042_02160e48", "func_ov042_02161204",
                 "MemoryGame_DrawCell", "func_0203ed70", "func_ov042_0215d418",
                 "Card_GetFrame", "MemoryTile_LoadCard", "func_ov042_0215d394",
                 "Sound_ResetTimer", "Sound_StartTimer"):
        pc = addr[name]
        cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc)

    kinds = (3, 8, 13, 14, 14, 15, 15, 16, 16)
    tiles = [game + 0x470 + 0xA4 * i for i in range(9)]
    saved = profile + 0x28B2

    def deal(random, expected):
        cpu.mem_write(game, bytes(0x1000))  # Level zero.
        draws.extend(random)
        story.call("MemoryGame_DealTiles", game)
        expect("unused draws", draws, [])
        expect("tiles", tuple(map(story.word, tiles)), kinds)
        expect("hidden tiles", story.call("MemoryGame_CountHidden", game, 1), 9)
        expect("DP value", story.word(game + 0x2C4), 200)
        expect("selected prizes", struct.unpack("<4H", cpu.mem_read(saved, 8)), (0xFFFF, *expected))

    cpu.mem_write(saved, b"\xff\xff")
    initial = [0, 0, 1, 0, *range(2, 9), 50]
    deal([*initial, 0, 0, 0], prizes[:3])
    deal([*initial, 99, 99, 99, 0, 1, 2], prizes[3:])

    # Run the profile snapshot loop, then resume without drawing new prizes.
    cpu.reg_write(UC_ARM_REG_R4, game)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    update = addr["MemoryGame_UpdateBoard"]
    story.run(update + 0xC08, update + 0xC60)
    expect("board snapshot", struct.unpack("<22H", cpu.mem_read(saved, 44)), (selector, *prizes[3:], *kinds, *([1] * 9)))
    deal([50], prizes[3:])

    cid = prizes[3]
    index = card_prop.cids_by_index(cards["card_intid.bin"]).index(cid)
    inventory = profile + 0x906
    expected = cpu.mem_read(inventory, 0x2241 - 0x906)
    bit = selector * 6 + 3
    discoveries = profile + 0x28DE + bit // 8
    expect("new board", cpu.mem_read(discoveries, 1), bytes(1))
    cpu.mem_write(game + 0x28, struct.pack("<I", 2))
    for slot, pairs in ((3, 0), (4, 1)):
        cpu.mem_write(game + 4, struct.pack("<I", slot))
        story.call("MemoryGame_FlipTile", game)
        story.call("MemoryTile_Draw", tiles[slot])
        expect("revealed tile", story.word(tiles[slot] + 4), 4)
        expect("pairs", story.word(game + 0x20), pairs)
        expect("remaining flips", story.word(game + 0x28), 1 + pairs)
        expect("discovery", cpu.mem_read(discoveries, 1), bytes([pairs << (bit % 8)]))
        expect("payout", story.call("MemoryGame_AwardPrizes", game), pairs)
        expect("owned", story.call("Card_GetOwnedCount", cid, thumb=True), pairs * multiplier)
        if pairs:
            expected[index // 2] |= multiplier << (4 * (index % 2))
            expected[0x116F - 0x906 + index] |= 9
        expect("only prize count and flags", cpu.mem_read(inventory, len(expected)) == expected, True)

    # A real type 7 flip sets the double-reward flag. Keep the played pair
    # intact for the caller and exercise malformed boards on a separate copy.
    check_payouts(story, game, prizes[3:], multiplier, double_factor or 2)
    if double_factor:
        check_progression(story, game, prizes[3:], multiplier, 1, draws, notices, False, None, double_factor)
    if clear_pairs is not None:
        check_progression(story, game, prizes[3:], multiplier, clear_pairs, draws, notices, fixed, hint)


def check_hint(story, game, tiles, kinds, draws, notices, count, ticks):
    """Follow a resumed Spy card through expiration and the next ordinary draw."""
    cpu, addr = story.cpu, story.addr
    slot = kinds.index(4 if count == 1 else 5)
    cpu.mem_write(game + 4, struct.pack("<I", slot))
    # Reject the spent surrender, the hint itself and (for three) a duplicate.
    draws.extend([kinds.index(8), slot, 3])
    if count == 3:
        draws.extend([3, 5, 7])
    notices.clear()
    story.call("MemoryGame_FlipTile", game)
    expect("hint message", notices, [0xFB0 if count == 1 else 0xFB1])
    expect("hint draws", draws, [])
    selected = (3, 5, 7)[:count]
    expect("hint timers", [story.word(t + 0x18) for t in tiles],
           [ticks if i in selected else 0 for i in range(9)])
    expect("hidden including hints", story.call("MemoryGame_CountHidden", game, 1), 7)
    expect("hidden without hints", story.call("MemoryGame_CountHidden", game, 0), 7 - count)
    expect("six hidden prize cards", story.call("MemoryGame_CountHiddenPrizes", game), 6)
    faces = []

    def observe(uc, pc, size, data):
        faces.append(uc.reg_read(UC_ARM_REG_R0))

    draw = addr["MemoryTile_DrawFace"]
    watch = cpu.hook_add(UC_HOOK_CODE, observe, begin=draw, end=draw)
    try:
        for left in range(ticks, -1, -1):
            faces.clear()
            for i in selected:
                story.call("MemoryTile_DrawHidden", tiles[i])
                expect(f"tile {i} timer", story.word(tiles[i] + 0x18), max(0, left - 1))
            expect(f"face draws at {left}", faces, [tiles[i] for i in selected] if left & 1 else [])
    finally:
        cpu.hook_del(watch)
    expect("hints still hidden", story.call("MemoryGame_CountHidden", game, 0), 7)
    expect("unclaimed prizes", story.call("MemoryGame_CountUnmarkedPrizes", game), 6)


def check_progression(story, game, prizes, multiplier, pairs, draws, notices, fixed, hint, double_factor=None):
    """Play a saved board through the linked update. One pair exits early, two or three clear."""
    cpu, addr = story.cpu, story.addr
    profile = addr["gSaveProfile"]
    saved = profile + 0x28B2
    inputs = addr["gDuelSetup"] + 0x52
    before = bytes(cpu.mem_read(profile, 0x3338))
    keys = bytes(cpu.mem_read(inputs, 6))

    def put(offset, value):
        cpu.mem_write(game + offset, struct.pack("<I", value))

    def update():
        expect("board update", story.call("MemoryGame_UpdateBoard", game, limit=200000), 0)

    def state(phase, ticks):
        expect("phase and timer", (story.word(game + 0xA60), story.word(game + 0x26C)), (phase, ticks))

    def inventory():
        return tuple(story.call("Card_GetOwnedCount", cid, thumb=True) for cid in prizes)

    def clears():
        return struct.unpack("<H", cpu.mem_read(profile + 0x28B0, 2))[0]

    for cid in prizes:
        story.call("Card_SetOwnedCount", cid, 0, thumb=True)
    layout = (14, 14, 8, 15, 15, 16, 16, 7 if double_factor else 3, 13)
    selector, _ = BOARDS[story.encounter.event]
    cpu.mem_write(saved, struct.pack("<22H", selector, *prizes, *layout, *([1] * 9)))
    cpu.mem_write(game, bytes(0x1000))
    put(0xA60, 8)
    draws.append(50)
    update()
    state(11, 0)
    update()
    state(12, 0)
    expect("consumed saved board", cpu.mem_read(saved, 2), b"\xff\xff")
    expect("saved special unchanged", story.word(game + 0x470 + 7 * 0xA4), layout[7])
    initial = clears()
    slots = (0, 1, 3, 4, 5, 6)[:2 * pairs]

    def flip(slot):
        put(4, slot)
        cpu.mem_write(inputs, struct.pack("<3H", 1, 1, 0))
        update()
        cpu.mem_write(inputs, bytes(6))
        tile = game + 0x470 + slot * 0xA4
        story.call("MemoryTile_Draw", tile)
        expect("flipped", story.word(tile + 4), 4)

    def surrender(slot):
        notices.clear()
        flip(slot)
        state(17, 0)
        expect("surrender card", notices, [0xFB4])
        for _ in range(182):
            update()
        state(12, 0)
        update()
        state(24, 0)

    for turn, slot in enumerate(slots, 1):
        flip(slot)
        expect("remaining flips", story.word(game + 0x28), 2 - turn % 2)
        expect("no early award", inventory(), (0, 0, 0))
        if pairs > 1 and turn == len(slots):
            state(22, 0)
        elif turn % 2:
            state(12, 0)
        else:
            state(16, 0)
            for _ in range(32):
                update()
            state(12, 0)

    if pairs == 1:
        # Branch from the same matched pair. Only one path takes the Present 2x Card.
        matched = bytes(cpu.mem_read(game, 0x1000))
        pending = bytes(cpu.mem_read(profile, len(before)))
        for take in (False, True):
            cpu.mem_write(game, matched)
            cpu.mem_write(profile, pending)
            if take:
                notices.clear()
                flip(7)
                state(16, 0)
                expect("Present 2x Card", notices, [0xFB3])
                expect("flip budget preserved", story.word(game + 0x28), 2)
                expect("no instant payout", inventory(), (0, 0, 0))
                for _ in range(32):
                    update()
                state(12, 0)
            expect("reward flag", story.word(game + 0x2C), int(take))
            surrender(2)
            expect("no award on flip", inventory(), (0, 0, 0))
            update()
            awarded = (min(9, multiplier * (double_factor if take else 1)), 0, 0)
            expect("pair paid on exit", inventory(), awarded)
            expect("payout message", notices[-1], 0xFBA)
            for _ in range(60):
                update()
            flags = (0x104, 0x104, 4, 1, 1, 1, 1, 4 if take else 1, 1)
            expect("saved pair and specials", struct.unpack("<22H", cpu.mem_read(saved, 44)),
                   (selector, *prizes, *layout, *flags))
            expect("partial board", clears(), initial)
            draws.append(50)
            story.call("MemoryGame_StartBoard", game)
            expect("reset reward flag", story.word(game + 0x2C), 0)
            expect("hidden on resume", tuple(story.word(game + 0x474 + i * 0xA4) for i in range(9)),
                   (0, 0, 0, 1, 1, 1, 1, int(not take), 1))
            expect("no replay of paid pair", story.call("MemoryGame_AwardPrizes", game), 0)
            expect("single payment", inventory(), awarded)
        cpu.mem_write(profile, before)
        cpu.mem_write(inputs, keys)
        return

    # With no attempts left the exit branch overrides a completed sheet.
    # Run one update without pressing A, then restore the actual winning frame.
    winning = bytes(cpu.mem_read(game, 0x1000))
    if pairs == 2:
        # Keep two tiles hidden but remove the second pair's marks.
        for slot in slots[-2:]:
            put(0x478 + 0xA4 * slot, 0)
        expect("unmarked tiles block early clear", story.call("MemoryGame_CountHiddenPrizes", game), 2)
        cpu.mem_write(game, winning)
    put(0xA60, 12)
    put(0x28, 0)
    update()
    state(24, 0)
    expect("exit before payout", inventory(), (0, 0, 0))
    cpu.mem_write(game, winning)

    notices.clear()
    for _ in range(60):
        update()
    state(22, 60)
    expect("clear count before payout", clears(), initial)
    expect("no early notice", notices, [])
    # Replay the last tick of phase 22 with the real save-event writer.
    from check_story_milestones import EMPTY, fixed_date

    rtc = addr["RTC_GetDate"]
    clock = cpu.hook_add(UC_HOOK_CODE, fixed_date, begin=rtc, end=rtc)
    stamps = profile + 0x2ACC
    tick = bytes(cpu.mem_read(game, 0x1000))
    snapshot = bytes(cpu.mem_read(profile, len(before)))
    for count, occupied in ((98, False), (99, False), (99, True), (100, False),
                            (9998, False), (9999, False), (65535, False)):
        cpu.mem_write(game, tick)
        cpu.mem_write(profile, snapshot)
        cpu.mem_write(profile + 0x28B0, struct.pack("<H", count))
        cpu.mem_write(profile + 0xE0, b"\x81")
        expected = bytearray(EMPTY)
        site = 3 * 344
        if occupied:
            expected[site:site + 3] = b"\x05\x00\x00"
        cpu.mem_write(stamps, bytes(expected))
        update()
        state(23, 0)
        expect("saturated clear count", clears(), min(count + 1, 9999))
        expect("clear 100 flag", cpu.mem_read(profile + 0xE0, 1)[0], 0x85 if count == 99 else 0x81)
        if count == 99 and not occupied:
            expected[site:site + 3] = b"\x01\x00\x00"
        expect("only stamp 344, once", cpu.mem_read(stamps, len(EMPTY)) == expected, True)
    cpu.hook_del(clock)
    cpu.mem_write(game, tick)
    cpu.mem_write(profile, snapshot)
    notices.clear()
    update()
    state(23, 0)
    expect("board clear notice", notices, [0xFB9])
    expect("clear count", clears(), initial + 1)
    awarded = (multiplier,) * pairs + (0,) * (3 - pairs)
    expect("matched prizes", inventory(), awarded)
    for _ in range(240):
        update()
    state(23, 240)
    draws.extend([0, 0, 1, 0, *range(2, 9), 50, 0, 0, 0])
    update()
    expect("fresh board draws", draws, [])
    expect("all tiles hidden", story.call("MemoryGame_CountHidden", game, 1), 9)
    expect("fresh prize tiles", story.call("MemoryGame_CountHiddenPrizes", game), 6)
    expect("new flip budget", story.word(game + 0x28), 2)
    for _ in range(61):
        update()
    state(11, 0)
    update()
    state(12, 0)
    expect("no duplicate award", inventory(), awarded)
    expect("single clear", clears(), initial + 1)

    # Surrender on the new level-zero deal. The controlled draws put type 8
    # in slot 1 before the optional top-left edit.
    special = (4 if hint[0] == 1 else 5) if hint else 3
    first = (8, special) if fixed else (special, 8)
    kinds = (*first, 13, 14, 14, 15, 15, 16, 16)
    tiles = [game + 0x470 + i * 0xA4 for i in range(9)]
    expect("second layout", tuple(map(story.word, tiles)), kinds)
    fresh = tuple(story.word(addr["gGameState"] + 0x14C8 + i * 4) for i in range(3))
    slot = kinds.index(8)
    surrender(slot)
    for _ in range(60):
        update()
    state(24, 60)
    expect("no new prizes", notices[-1], 0xFBB)
    expect("no early snapshot", cpu.mem_read(saved, 2), b"\xff\xff")
    update()
    flags = tuple(4 if i == slot else 1 for i in range(9))
    expect("second snapshot", struct.unpack("<22H", cpu.mem_read(saved, 44)), (selector, *fresh, *kinds, *flags))
    expect("no extra payout on exit", inventory(), awarded)
    expect("one clear after exit", clears(), initial + 1)

    # Reopening the same rival consumes the record and hides the used special tile.
    draws.append(50)
    story.call("MemoryGame_StartBoard", game)
    expect("no redraw on resume", draws, [])
    expect("consumed second sheet", struct.unpack("<4H", cpu.mem_read(saved, 8)), (0xFFFF, *fresh))
    expect("resumed layout", tuple(map(story.word, tiles)), kinds)
    expect("used surrender removed", tuple(story.word(t + 4) for t in tiles),
           tuple(int(i != slot) for i in range(9)))
    if hint:
        # The second deal can use three entirely different prizes from the first.
        collection = cpu.mem_read(profile + 0x906, 0x2241 - 0x906)
        points = story.word(profile + 0x28)
        check_hint(story, game, tiles, kinds, draws, notices, *hint)
        expect("unchanged quantities and flags", cpu.mem_read(profile + 0x906, len(collection)) == collection, True)
        expect("no DP from hints", story.word(profile + 0x28), points)
        expect("first payout retained", inventory(), awarded)
    cpu.mem_write(profile, before)
    cpu.mem_write(inputs, keys)


def check_payouts(story, game, prizes, multiplier, double_factor):
    cpu = story.cpu
    profile = story.addr["gSaveProfile"]
    snapshot = bytes(cpu.mem_read(profile, 0x3338))
    work = game + 0x1000

    def put(site, value):
        cpu.mem_write(site, struct.pack("<I", value))

    def case(label, kinds, expected, dp, *, double=0, initial=0, balance=0):
        cpu.mem_write(work, bytes(0x1000))
        put(work + 0x2C4, 200)
        put(profile + 0x28, balance)
        for cid in prizes:
            story.call("Card_SetOwnedCount", cid, initial, thumb=True)
        for i, kind in enumerate(kinds):
            tile = work + 0x470 + i * 0xA4
            put(tile, kind)
            put(tile + 4, 4)
        if double == 1:
            put(work + 4, 8)
            put(work + 0x470 + 8 * 0xA4, 7)
            story.call("MemoryGame_FlipTile", work)
            expect("double tile", story.word(work + 0x2C), 1)
        else:
            put(work + 0x2C, double)
        result = story.call("MemoryGame_AwardPrizes", work)
        expect(label + " eligible", result, int(any(expected) or dp != 0))
        owned = tuple(story.call("Card_GetOwnedCount", cid, thumb=True) for cid in prizes)
        expect(label + " copies", owned, tuple(min(9, initial + n) for n in expected))
        expect(label + " points", story.word(profile + 0x28), min(9999999, balance + dp))

    normal = multiplier
    doubled = double_factor * normal
    case("all prizes", [14, 14, 15, 15, 16, 16, 13], (doubled,) * 3, 200 * doubled, double=1)
    case("invalid counts", [14, 14, 14, 15, 16, 13, 13], (0, 0, 0), 0)
    case("third duplicate", [14, 14, 14, 13], (0, 0, 0), 200 * normal, double=2)
    case("both caps", [15, 15, 13], (0, doubled, 0), 200 * doubled, double=1, initial=8, balance=9999998)
    case("already full", [16, 16], (0, 0, normal), 0, initial=9)
    cpu.mem_write(profile, snapshot)
