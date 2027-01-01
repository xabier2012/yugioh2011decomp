"""Check name order or an initial spell filter in the All Cards list."""

import argparse
import struct
import time
import zlib
from pathlib import Path

import card_sort
import pac
from check_card_list import cartridge
from check_display_cells import SCRATCH, expect
from check_shop_packs import Shop
from check_story_save import PROFILE_SIZE, PROFILES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

INDICES = (2334, 2503, 2242, 245)
CIDS = (7128, 7315, 6994, 4007)
SPEED_INDEX = 134
SPEED_CID = 3574  # Speed Spell - Gold Sarcophagus
SPANISH_INDICES = (3391, 1387, 1848, 245)
SPANISH_CIDS = (8315, 5839, 6443, 4007)
CONTEXT = 0x02370000
RANKS = 0x02350000


def tables(rom):
    files = pac.nitrofs_files(rom.read_bytes())
    return dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))


def prepare_menu(link, save, ranks):
    menu = Shop(link)
    menu.reset(50)
    cpu = menu.cpu
    cpu.mem_write(menu.profile, save[PROFILES[1]:PROFILES[1] + PROFILE_SIZE])
    cpu.mem_write(menu.table["ov008"][1], (link / "build/arm9_ov008.bin").read_bytes())
    cpu.ctl_flush_tb()
    for name in ("Heap_Alloc", "Heap_Free"):
        pc = menu.addr[name]
        cpu.hook_add(UC_HOOK_CODE, menu.hook, name, begin=pc, end=pc)
    menu.allocation = 0x02360000
    cpu.mem_write(RANKS, ranks)
    cpu.mem_write(SCRATCH + 0x0C, struct.pack("<I", RANKS))

    # Stop row formatting from reading the names and icons after the sort.
    def skip_formatting(cpu, pc, size, data):
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    pc = menu.addr["func_ov008_0215524c"]
    cpu.hook_add(UC_HOOK_CODE, skip_formatting, begin=pc, end=pc)
    return menu


def check_order(link, save, ranks, expected, frame, *, frame_mask=0x8002):
    menu = prepare_menu(link, save, ranks)
    cpu = menu.cpu
    before = cpu.mem_read(menu.profile, PROFILE_SIZE)
    expect("build All Cards", menu.call("CardList_BuildPackRows", CONTEXT, 0, thumb=False, limit=8000000), 1)
    records = CONTEXT + 0xDA00
    count, = struct.unpack("<H", cpu.mem_read(CONTEXT + 0x12948, 2))
    expect("row count", count, len(expected))

    def rows(records):
        return list(struct.iter_unpack("<HBx", cpu.mem_read(records, count * 4)))

    expect("before sorting", rows(records), [(cid, 1) for cid in sorted(expected)])

    # Disable the list filters so every acquired card stays visible.
    cpu.mem_write(menu.addr["gCardListFilters"], b"\xff" * 14)
    visible = CONTEXT + 0x16D18
    # Exercise both pure name order and the frame-first comparison used at entry.
    for mode, mask, order in ((0, 1, expected), (1, frame_mask, frame)):
        cpu.mem_write(menu.addr["gCardListSortModes"], struct.pack("<H", mode))
        expect("sort All Cards", menu.call("CardList_SortVisibleRows", CONTEXT, 0, thumb=False), 1)
        expect("sort mask", int.from_bytes(cpu.mem_read(menu.addr["gCardListMasks"], 2), "little"), mask)
        expect("visible count", int.from_bytes(cpu.mem_read(CONTEXT + 0x1D46A, 2), "little"), count)
        expect(f"mode {mode}", rows(visible), [(cid, 1) for cid in order])
    menu.call("func_020948e8", visible, count, 4, menu.addr["CardList_CompareRowCid"])
    expect("CID order", rows(visible), [(cid, 1) for cid in sorted(expected)])
    expect("unchanged profile", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)


def initial_rows(link, save, ranks, pack, mode, *, collection=CIDS):
    menu = prepare_menu(link, save, ranks)
    cpu = menu.cpu
    modes = menu.addr["gCardListSortModes"]
    filters = menu.addr["gCardListFilters"]
    cpu.mem_write(modes, struct.pack("<5h", *([2] * 5)))
    cpu.mem_write(filters, b"\x22" * 70)
    before = cpu.mem_read(menu.profile, PROFILE_SIZE)
    expect("open list", menu.call("CardList_InitView", CONTEXT, pack, thumb=False, limit=8000000), 1)
    expect("sort slots", struct.unpack("<5h", cpu.mem_read(modes, 10)), (mode, 2, 2, 2, 2))
    expect("filter slots", cpu.mem_read(filters, 70), b"\xff" * 14 + b"\x22" * 56)
    expect("pack", int.from_bytes(cpu.mem_read(CONTEXT + 0xD8E0, 4), "little"), pack)
    expect("grouping", int.from_bytes(cpu.mem_read(CONTEXT + 0xD9FC, 4), "little"), int(pack != 0))
    expect("unchanged profile", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)
    count = int.from_bytes(cpu.mem_read(CONTEXT + 0x1D46A, 2), "little")
    expect("visible count", count, 50 if pack else len(collection))
    return list(struct.iter_unpack("<HBx", cpu.mem_read(CONTEXT + 0x16D18, count * 4)))


def check_masks(link, save, ranks, *, cid):
    menu = prepare_menu(link, save, ranks)
    cpu = menu.cpu
    masks = menu.addr["gCardListMasks"]
    for slot in range(5):
        for grouped in (0, 1):
            cpu.mem_write(CONTEXT + 0xD9FC, struct.pack("<I", grouped))
            for mode in range(10):
                menu.call("CardList_SetSortMode", CONTEXT, slot, mode, thumb=False)
                cpu.mem_write(masks, b"\x55" * 4)
                expect("build mask", menu.call("CardList_BuildSortMask", CONTEXT, slot, thumb=False), 1)
                expected = (1 << mode) | (0 if mode == 0 else 0x8000 if mode in (1, 7) else 0xC000)
                if cid and slot == 0 and not grouped and mode == 1:
                    expected = 2
                expect(f"slot {slot}, grouping {grouped}, mode {mode}",
                       struct.unpack("<HH", cpu.mem_read(masks, 4)), (expected, 0x5555))

    cpu.mem_write(CONTEXT, struct.pack("<4H", *CIDS))
    menu.call("func_020948e8", CONTEXT, len(CIDS), 2, menu.addr["CardList_CompareDeckCid"])
    expect("deck CID order", struct.unpack("<4H", cpu.mem_read(CONTEXT, 8)), tuple(sorted(CIDS)))


def check_frame_cid(link, mod, save):
    original = tables(link / "yugioh2011_eur.nds")
    expect("unchanged card tables", tables(mod / "yugioh2011_eur.nds") == original, True)
    ranks = original["card_sort_e.bin"]
    check_masks(link, save, ranks, cid=False)
    check_masks(mod, save, ranks, cid=True)
    check_order(link, save, ranks, CIDS, (4007, 7128, 7315, 6994))
    check_order(mod, save, ranks, CIDS, (4007, 6994, 7128, 7315), frame_mask=2)
    # The English example alone would also pass if all four rows were sorted by CID.
    spanish = cartridge(link, SPANISH_INDICES, language=5)
    for root, mask in ((link, 0x8002), (mod, 2)):
        check_order(root, spanish, original["card_sort_s.bin"], SPANISH_CIDS,
                    (4007, 8315, 5839, 6443), frame_mask=mask)
    expect("pack 32", initial_rows(mod, save, ranks, 32, 1), initial_rows(link, save, ranks, 32, 1))
    print("All Cards ARM OK: CID within frames, ABC, Spanish frame priority, deck and pack 32")


def check_initial(link, mod, save):
    original = tables(link / "yugioh2011_eur.nds")
    expect("unchanged card tables", tables(mod / "yugioh2011_eur.nds") == original, True)
    ranks = original["card_sort_e.bin"]
    frame = (CIDS[-1], *CIDS[:-1])
    expect("initial frame order", initial_rows(link, save, ranks, 0, 1), [(cid, 1) for cid in frame])
    expect("initial ABC order", initial_rows(mod, save, ranks, 0, 0), [(cid, 1) for cid in CIDS])
    original_pack = initial_rows(link, save, ranks, 32, 1)
    expect("pack 32", initial_rows(mod, save, ranks, 32, 1), original_pack)
    print("All Cards ARM OK: initial ABC order, seven cleared filters and all 50 pack 32 rows unchanged")


def check_title(menu, view, enabled):
    cpu = menu.cpu
    result = CONTEXT + 0x800

    def hit(x, y):
        cpu.mem_write(result, bytes(12))
        menu.call("func_ov008_0215de2c", view, x, y, 1, 0, result, thumb=False)
        return struct.unpack("<3i", cpu.mem_read(result, 12))

    for point in ((80, 2), (220, 22), (145, 14)):
        expect(f"title {point}", hit(*point), (1, 6, 0) if enabled else (0, 0, 0))
    for point in ((79, 14), (221, 14), (145, 1), (145, 23)):
        expect(f"outside title {point}", hit(*point), (0, 0, 0))
    expect("sort button", hit(40, 14), (1, 3, 0))
    expect("back button", hit(236, 173), (1, 0, 0))
    expect("unused action", hit(180, 175), (0, 0, 0) if enabled else (1, 32, 0))


def check_collection_builders(root, save, ranks):
    """The two other builders total copies, including multiple copies in a single row."""
    menu = prepare_menu(root, save, ranks)
    cpu = menu.cpu
    menu.call("Card_AddCopies", CIDS[0], 1)
    rows = [(SPEED_CID, 1), (4007, 0), (6994, 1), (7128, 2), (7315, 1)]
    for mode, expected in ((0, rows[1:]), (1, rows[:2]), (0x80000001, rows), (None, rows)):
        builder = "CardList_BuildCollectionRows"
        if mode is not None:
            builder = "CardList_BuildModeRows"
            cpu.mem_write(menu.addr["gSaveProfileMode"], struct.pack("<I", mode))
        expect(builder, menu.call(builder, CONTEXT, thumb=False, limit=8000000), 1)
        counts = struct.unpack("<H8xH", cpu.mem_read(CONTEXT + 0x12948, 12))
        expect("rows and copies", counts, (len(expected), sum(n for _, n in expected)))
        actual = list(struct.iter_unpack("<HBx", cpu.mem_read(CONTEXT + 0xDA00, 4 * len(expected))))
        expect("mode selection", actual, expected)


def check_owned(link, mod, save):
    data = tables(link / "yugioh2011_eur.nds")
    expect("unchanged card tables", tables(mod / "yugioh2011_eur.nds") == data, True)
    ranks = data["card_sort_e.bin"]
    spells = [(cid, 1) for cid in CIDS[:3]]
    spent = (CIDS[-1], 0)
    history = [spent, *spells]

    def check_view(menu, rows):
        cpu = menu.cpu
        before = cpu.mem_read(menu.profile, PROFILE_SIZE)
        expect("open All Cards", menu.call("CardList_InitView", CONTEXT, 0, thumb=False, limit=8000000), 1)
        expect("no active filters", cpu.mem_read(menu.addr["gCardListFilters"], 14), b"\xff" * 14)
        count = len(rows)
        expect("source counts", struct.unpack("<H8xH", cpu.mem_read(CONTEXT + 0x12948, 12)), (count, count))
        for mode in (1, 0):
            if mode == 0:
                menu.call("CardList_SetSortMode", CONTEXT, 0, mode, thumb=False)
                expect("ABC sort", menu.call("CardList_SortVisibleRows", CONTEXT, 0, thumb=False), 1)
            counts = struct.unpack("<H8xH", cpu.mem_read(CONTEXT + 0x1D460, 12))
            expect("filtered and visible counts", counts, (count, count))
            if count:
                actual = list(struct.iter_unpack("<HBx", cpu.mem_read(CONTEXT + 0x16D18, count * 4)))
                order = rows if mode else sorted(rows, key=lambda row: CIDS.index(row[0]))
                expect("current copies in sorted rows", actual, order)
        expect("profile preserved", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)

    mixed = cartridge(link, (*INDICES, SPEED_INDEX), spent=(INDICES[-1],))
    empty = cartridge(link, ())
    for root, expected in ((link, history), (mod, spells)):
        check_collection_builders(root, mixed, ranks)
        menu = prepare_menu(root, save, ranks)
        expect("Blue-Eyes acquisition", menu.call("Card_WasAcquired", spent[0]), 1)
        expect("last copy spent", menu.call("Card_GetOwnedCount", spent[0]), 0)
        check_view(menu, expected)
        menu.call("Card_AddCopies", spent[0], 2)
        check_view(menu, [(spent[0], 2), *spells])
        for cid in CIDS:
            menu.call("Card_RemoveCopies", cid, 2)
        check_view(menu, [(cid, 0) for cid, _ in history])

        menu = prepare_menu(root, empty, ranks)
        for pack, total in ((6, 53), (0, 0), (6, 53)):
            expect("empty profile", menu.call("CardList_InitView", CONTEXT, pack, thumb=False, limit=8000000), 1)
            for offset in (0x12948, 0x1D460):
                counts = struct.unpack("<H8xH", menu.cpu.mem_read(CONTEXT + offset, 12))
                expect("list counts after switching views", counts, (total, total))
    print("All Cards ARM OK: spent copy, two copies, all spent, frame and ABC order")


def check_speed_spells(link, save, ranks, *, separate):
    menu = prepare_menu(link, save, ranks)
    cpu = menu.cpu
    before = cpu.mem_read(menu.profile, PROFILE_SIZE)

    def select(frame):
        menu.call("CardList_SetFilter", CONTEXT, 0, 1, frame, thumb=False)
        expect("apply frame", menu.call("CardList_SortVisibleRows", CONTEXT, 0, thumb=False), 1)
        count, = struct.unpack("<H", cpu.mem_read(CONTEXT + 0x1D46A, 2))
        if not count:
            return []
        rows = cpu.mem_read(CONTEXT + 0x16D18, count * 4)
        return [cid for cid, in struct.iter_unpack("<Hxx", rows)]

    expect("open collection", menu.call("CardList_InitView", CONTEXT, 0, thumb=False, limit=8000000), 1)
    spells = list(CIDS[:3])
    expect("spell selection", select(7), spells if separate else [*spells, SPEED_CID])
    # Speed World is a Spell in the same ID range but the archetype excludes it.
    expect("Speed World is a spell", menu.call("CardList_MatchesFilters", 0, 3500, thumb=False), 1)
    expect("Speed Spells", select(20), [SPEED_CID])
    expect("Speed World is not a Speed Spell", menu.call("CardList_MatchesFilters", 0, 3500, thumb=False), 0)
    expect("mixed selection", select(0xF1), [*spells, SPEED_CID])
    menu.call("CardList_SetFilter", CONTEXT, 0, 5, 4, thumb=False)
    expect("spell icon intersection", select(7), spells[:2])

    # The first booster mixes frames. The second consists entirely of Speed Spells.
    for pack, total, regular, speed, combined in ((6, 53, 12, 0, 24), (57, 50, 0 if separate else 50, 50, 50)):
        expect("open booster", menu.call("CardList_InitView", CONTEXT, pack, thumb=False, limit=8000000), 1)
        expect("unfiltered booster", int.from_bytes(cpu.mem_read(CONTEXT + 0x1D46A, 2), "little"), total)
        expect("spell count", len(select(7)), regular)
        expect("Speed Spell count", len(select(20)), speed)
        expect("spell/trap count", len(select(0xF1)), combined)
    expect("profile preserved", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)


def check_spells(link, mod, save, *, tap_clear=False, separate=False):
    original = tables(link / "yugioh2011_eur.nds")
    expect("unchanged card tables", tables(mod / "yugioh2011_eur.nds") == original, True)
    ranks = original["card_sort_e.bin"]
    spells = [(cid, 1) for cid in CIDS[:3]]
    all_cards = [(CIDS[-1], 1), *spells]
    if separate:
        all_cards.append((SPEED_CID, 1))
        check_speed_spells(link, save, ranks, separate=False)
        check_speed_spells(mod, save, ranks, separate=True)
        print("Speed Spell ARM OK: separate frame choices, icon intersection, packs 6 and 57")
    expect("original collection", initial_rows(link, save, ranks, 0, 1, collection=all_cards), all_cards)
    expect("pack 32", initial_rows(mod, save, ranks, 32, 1), initial_rows(link, save, ranks, 32, 1))

    menu = prepare_menu(mod, save, ranks)
    cpu = menu.cpu
    context = menu.addr["data_ov008_021fe2c4"]
    filters = menu.addr["gCardListFilters"]
    before = cpu.mem_read(menu.profile, PROFILE_SIZE)
    cpu.mem_write(filters, b"\x22" * 70)
    expect("open All Cards", menu.call("CardList_InitView", context, 0, thumb=False, limit=8000000), 1)
    expect("initial order", menu.call("CardList_GetSortMode", context, 0, thumb=False), 1)

    def verify(frame, expected):
        slots = struct.pack("<7h", -1, frame, -1, -1, -1, -1, -1)
        expect("filter slots", cpu.mem_read(filters, 70), slots + b"\x22" * 56)
        menu.call("CardList_UpdateFilterState", view, thumb=False)
        expect("filter active", int.from_bytes(cpu.mem_read(view + 0x15C, 4), "little"), int(frame >= 0))
        expect("frame filter", menu.call("CardList_GetFilter", context, 0, 1, thumb=False), frame & 0xFFFFFFFF)
        expect("unfiltered count", int.from_bytes(cpu.mem_read(context + 0x12948, 2), "little"), len(all_cards))
        count = int.from_bytes(cpu.mem_read(context + 0x1D46A, 2), "little")
        expect("visible count", count, len(expected))
        rows = list(struct.iter_unpack("<HBx", cpu.mem_read(context + 0x16D18, count * 4)))
        expect("visible cards", rows, expected)
        # An extra trap distinguishes spells alone from the combined spell/trap filter.
        expect("trap frame", menu.call("Card_GetFrame", 4335), 8)
        expect("trap eligibility", menu.call("CardList_MatchesFilters", 0, 4335, thumb=False), int(frame == -1))
        expect("unchanged profile", cpu.mem_read(menu.profile, PROFILE_SIZE) == before, True)

    view = menu.addr["data_ov008_0221bc1c"]
    cpu.mem_write(view + 0x10C, struct.pack("<I", 6))
    original_areas = bytes(cpu.mem_read(menu.addr["gCardListTouchAreas"], 84))
    check_title(menu, view, False)
    verify(7, spells)
    check_title(menu, view, tap_clear)

    def skip_redraw(cpu, pc, size, data):
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name in ("func_ov008_0215c8b0", "func_02034b80"):
        pc = menu.addr[name]
        cpu.hook_add(UC_HOOK_CODE, skip_redraw, begin=pc, end=pc)
    # Dispatch the menu's clear-all and set-frame commands on a separate view.
    for index, value, frame, rows in ((-1, -1, -1, all_cards), (1, 7, 7, spells)):
        command = struct.pack("<iii", 5, index, value)
        if tap_clear and index == -1:
            # Feed the detected press to the release handler, bypassing touch timing.
            menu.call("func_ov008_0215de2c", view, 145, 14, 1, 0, CONTEXT, thumb=False)
            cpu.mem_write(view + 0x120, bytes(cpu.mem_read(CONTEXT + 4, 4)))
            menu.call("func_ov008_0215a68c", view, thumb=False)
            expect("clear requested", cpu.mem_read(view + 0x178, 12), command)
        else:
            cpu.mem_write(view + 0x178, command)
        expect("filter command", menu.call("func_ov008_0215d074", view, thumb=False), 1)
        verify(frame, rows)
        check_title(menu, view, tap_clear and frame >= 0)
    # Reach the last filter of the last list and read back the signed sentinel.
    active = cpu.mem_read(filters, 14)
    expect("last filter write", menu.call("CardList_SetFilter", context, 4, 6, 0xFFFFFFFF, thumb=False), 1)
    expect("last filter read", menu.call("CardList_GetFilter", context, 4, 6, thumb=False), 0xFFFFFFFF)
    expect("other list filters", cpu.mem_read(filters, 70), active + b"\x22" * 54 + b"\xff\xff")
    # Reuse the same overlay and keep a filter active on a booster list.
    cpu.mem_write(context + 0xD8E0, struct.pack("<I", 32))
    menu.call("CardList_UpdateFilterState", view, thumb=False)
    check_title(menu, view, False)
    expect("restored touch areas", cpu.mem_read(menu.addr["gCardListTouchAreas"], 84), original_areas)
    print("All Cards ARM OK: spells, trap rejection, clear and reapply, 50 unchanged pack 32 rows")


def check(link, edited, save, *, language="EN"):
    spanish = language == "SP"
    indices, cids = (SPANISH_INDICES, SPANISH_CIDS) if spanish else (INDICES, CIDS)
    original = tables(link / "yugioh2011_eur.nds")
    changed = tables(edited)
    ranks, inverse = card_sort.filenames("s" if spanish else "e")
    expect(f"only {language} sort tables changed",
           {name for name in original.keys() | changed.keys() if original.get(name) != changed.get(name)},
           {ranks, inverse})
    order = card_sort.unpack(original[ranks], original[inverse])
    expect("original first three rows", order[:3], indices[:3])
    moved = card_sort.unpack(changed[ranks], changed[inverse])
    expect("only first two rows exchanged", moved == (order[1], order[0], *order[2:]), True)
    swapped = (cids[1], cids[0], *cids[2:])
    frame = (cids[-1], *cids[:-1])
    # The Spanish pair crosses frames (Effect Monster and Spell). The English pair is two Spells.
    check_order(link, save, original[ranks], cids, frame)
    check_order(link, save, changed[ranks], swapped, frame if spanish else (swapped[-1], *swapped[:-1]))
    print(f"All Cards ARM OK: {language} ranks, inverse order, name and frame modes, CID control")


# Match the white lettering independently of the color behind each row.
BREEDING = 0x9DD047FC
INCUBATOR = 0x457296B5
SCATTER = 0xE9B71686
DRAGON = 0xEC542AEB
EMPTY_ROW = 0x9E7A8660


def row_names(screen):
    def name(y):
        red = screen.crop((27, y, 185, y + 14)).getchannel("R")
        return zlib.crc32(red.point(lambda value: int(value > 200)).tobytes())

    return tuple(name(y) for y in range(232, 329, 32))


def play(root, *, initial_abc=False, spells=False, tap_clear=False, frame_cid=False, booster=None, language="EN"):
    from check_melonds_exchange import STEPS, STORY, press
    from check_melonds_purchase import HELP, TITLE
    from check_melonds_shop import tap_screen
    from check_melonds_title import HEIGHT, WIDTH, run_window

    spanish = language == "SP"
    list_title = 0xC146AB98 if spanish else 0x5D4D23CD
    frame_title = 0x0FFA9961 if spanish else 0xF190D7B5
    steps = [
        ("Continue", STEPS[0][1], 0x88E3EAAE if spanish else STEPS[0][2], "A"),
        ("structure deck", STEPS[2][1], 0x2A06D983 if spanish else STEPS[2][2], "A"),
        ("Story", STORY, STEPS[4][2], "Down"),
        ("Duelist Menu", (55, 197, 196, 211), 0x8538F903 if spanish else 0x738047C9, "A"),
        ("deck", HELP, 0xBE13D5E3 if spanish else 0x3B6241BA, "Down"),
        ("turbo deck", HELP, 0x5D19B369 if spanish else 0xB6134BEB, "Down"),
        ("Get Cards", HELP, 0x5312F75E if spanish else 0x5763B792, "Down"),
        ("Card List", HELP, 0x24858D3E if spanish else 0xE03CB2ED, "A"),
        ("All Cards", TITLE, 0xEB6E5BB5 if spanish else 0xDF67C575, "A"),
    ]
    if booster:
        frame_title = 0x77FDF3A1
        woodborg, harpie, trap_unit, astral, chain = 0xD4F6D24F, 0x2C316ACB, 0xBE55BD3C, 0x9587035A, 0x1A4F4938
        if booster == "missing-only":
            frame = (woodborg, trap_unit, astral, chain)
            abc = (astral, trap_unit, chain, 0x84421A3D)
            second_title = 0x6183AC1F  # A-Team: Trap Disposal Unit
        else:
            frame = (woodborg, harpie, trap_unit, 0xA591C847)
            abc = (astral, trap_unit, 0x3E6C6932, 0xADB84FB4)
            second_title = 0x0EAA8FD5  # Harpie Girl
        steps[-1] = ("All Cards", TITLE, 0xDF67C575, "Down")
        steps.extend([
            ("RISE", TITLE, 0xD40262D9, "A"),
            ("frame order", TITLE, 0x6F1FBD98, (112, 81)),
            ("second booster card", TITLE, second_title, (40, 14)),
            ("sort menu", (32, 223, 52, 241), 0xA3192279, (42, 39)),
            ("ABC order", TITLE, 0x69FD3686, None),
        ])
    elif spanish:
        # White letter masks in the Spanish list, independent of the selected row.
        dragon, black_c, hurricane, rival = 0x33C9A693, 0x40623A7A, 0xF46108CA, 0x313F902F
        frame = (dragon, black_c, hurricane, rival)
        abc = (hurricane, black_c, rival, dragon)
        steps.extend([
            ("frame order", TITLE, 0x05801053, (40, 14)),
            ("sort menu", (32, 223, 52, 241), 0xA3192279, (42, 39)),
            ("ABC order", TITLE, 0xDB545553, (112, 81)),
            ("second card", TITLE, 0x468EFAFB, None),
        ])
    elif spells:
        abc = (BREEDING, INCUBATOR, SCATTER, DRAGON if tap_clear else EMPTY_ROW)
        steps.append(("spells only", TITLE, 0x82F87AB9, (145, 14) if tap_clear else (40, 14)))
        if tap_clear:
            steps.append(("cleared", TITLE, 0x5CCDB588, (40, 14)))
        steps.extend([
            ("sort menu", (32, 194, 51, 221), 0x5E137E7A, (42, 39)),
            ("ABC order", (32, 194, 51, 221), 0x89EEA562, (112, 81)),
            ("second card", TITLE, 0x148F3702, None),
        ])
    elif initial_abc or frame_cid:
        abc = (BREEDING, INCUBATOR, SCATTER, DRAGON)
        if frame_cid:
            frame = (DRAGON, SCATTER, BREEDING, INCUBATOR)
            steps.extend([
                ("frame order", TITLE, 0x5CCDB588, (40, 14)),
                ("sort menu", (32, 223, 52, 241), 0xA3192279, (42, 39)),
            ])
        steps.extend([
            ("ABC order", TITLE, 0x82F87AB9, (112, 81)),
            ("second card", TITLE, 0x148F3702, None),
        ])
    else:
        frame = (DRAGON, INCUBATOR, BREEDING, SCATTER)
        abc = (INCUBATOR, BREEDING, SCATTER, DRAGON)
        steps.extend([
            ("frame order", TITLE, 0x5CCDB588, (40, 14)),
            ("sort menu", (32, 223, 52, 241), 0xA3192279, (42, 39)),
            ("ABC order", TITLE, 0x148F3702, (112, 81)),
            ("second card", TITLE, 0x82F87AB9, None),
        ])
    moved = 0

    def inspect(user, hwnd, image):
        nonlocal moved
        if time.monotonic() - moved < 0.7:
            return
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        name, box, expected, button = steps[0]
        if crc(box) != expected:
            return
        if name == "All Cards" and crc((96, 196, 157, 209)) != list_title:
            return
        if name in ("frame order", "ABC order", "spells only", "cleared") and crc((82, 199, 245, 214)) != frame_title:
            return
        if name in ("Continue", "Story", "Duelist Menu", "All Cards", "RISE"):
            time.sleep(1.3)
        if name in ("frame order", "second booster card"):
            expect(name, row_names(screen), frame)
        if name == "spells only":
            expect(name, row_names(screen), (BREEDING, INCUBATOR, SCATTER, EMPTY_ROW))
        if name == "cleared":
            expect(name, row_names(screen), (DRAGON, BREEDING, INCUBATOR, SCATTER))
        if name in ("ABC order", "second card"):
            expect(name, row_names(screen), abc)
        if button is None:
            return True
        if isinstance(button, tuple):
            tap_screen(user, hwnd, *button)
        else:
            press(user, hwnd, button, 0.12)
        moved = time.monotonic()
        steps.pop(0)

    if not run_window(root, 125, inspect):
        raise SystemExit(f"timeout waiting for {steps[0][0]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path, help="original link with main and overlay 8")
    case = parser.add_mutually_exclusive_group(required=True)
    case.add_argument("edited", type=Path, nargs="?", help="PAC ROM with the first two name rows swapped")
    case.add_argument("--frame-cid", type=Path, metavar="LINK", help="break frame ties by CID in the collection")
    case.add_argument("--initial-abc", type=Path, metavar="LINK", help="mod link with All Cards opening in ABC order")
    case.add_argument("--owned-only", type=Path, metavar="LINK", help="hide spent cards in All Cards")
    case.add_argument("--spells", type=Path, metavar="LINK", help="mod link with All Cards filtered to spells")
    parser.add_argument("--melonds", type=Path, help="also open All Cards in Windows melonDS 1.1")
    parser.add_argument("--separate-speed-spells", action="store_true", help="exclude Speed Spells with --spells")
    parser.add_argument("--tap-clear", action="store_true", help="clear the initial spell filter by tapping All Cards")
    parser.add_argument("--language", choices=("EN", "SP"), default="EN", help="language of the PAC row swap")
    args = parser.parse_args()
    if args.language == "SP" and not args.edited:
        parser.error("--language SP requires the edited PAC ROM")
    if args.tap_clear and not args.spells:
        parser.error("--tap-clear requires --spells")
    if args.separate_speed_spells and (not args.spells or args.tap_clear):
        parser.error("--separate-speed-spells requires --spells without --tap-clear")
    spanish = args.language == "SP"
    indices = SPANISH_INDICES if spanish else INDICES
    if args.separate_speed_spells:
        indices = (*indices, SPEED_INDEX)
    spent = (INDICES[-1],) if args.owned_only else ()
    save = cartridge(args.link, indices, language=5 if spanish else 1, spent=spent)
    if args.owned_only:
        check_owned(args.link, args.owned_only, save)
        rom = args.owned_only / "yugioh2011_eur.nds"
    elif args.spells:
        check_spells(args.link, args.spells, save, tap_clear=args.tap_clear, separate=args.separate_speed_spells)
        rom = args.spells / "yugioh2011_eur.nds"
    elif args.frame_cid:
        check_frame_cid(args.link, args.frame_cid, save)
        rom = args.frame_cid / "yugioh2011_eur.nds"
    elif args.initial_abc:
        check_initial(args.link, args.initial_abc, save)
        rom = args.initial_abc / "yugioh2011_eur.nds"
    else:
        check(args.link, args.edited, save, language=args.language)
        rom = args.edited
    if args.melonds:
        from check_melonds_exchange import field_session

        with field_session(args.melonds, args.link, save, trade=True, resume=True,
                           rom=rom, language=args.language) as (_, root, _):
            # Removing the last Blue-Eyes leaves the same three rows as the spell filter.
            play(root, initial_abc=bool(args.initial_abc), spells=bool(args.spells or args.owned_only),
                 tap_clear=args.tap_clear, frame_cid=bool(args.frame_cid), language=args.language)
        print(f"All Cards melonDS OK: {args.language} row order and selected card titles")


if __name__ == "__main__":
    main()
