"""Deal a filtered download's opening hands, then save a supplied result and reload it."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

import pac
from check_deck_index import expected_deck
from check_deck_redirect import (
    DECK_SIZE,
    DECK_START,
    PLAYER,
    SETUP_SIZE,
    StoryOpening,
    record_setup,
)
from check_display_cells import expect
from check_download_results import (
    COUNTS,
    DATA,
    TAG,
    cartridge,
    confirm_download,
    filter_downloads,
    record,
    reload_records,
    resolve,
    seed,
)
from check_shift import overlays
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

FIRST = 12


def load_decks(save, archives):
    """Use the ROM's deck, card tables and September 2010 list for Deck_CheckLimits."""
    decks = dict(pac.parse_pac(archives["Data_arc_pac/deck.pac"]))
    cards = dict(pac.parse_pac(archives["Data_arc_pac/bin2.pac"]))
    limits = dict(pac.parse_pac(archives["Data_arc_pac/bin.pac"]))["limit201009.bin"]
    files, ids, props = 0x02300000, 0x02310000, 0x02340000
    save.store(save.addr["sCardDb"] + 0x10, files)
    save.store(files + 0x38, props)
    save.store(files + 0x3C, ids)
    save.cpu.mem_write(ids, cards["card_intid.bin"])
    save.cpu.mem_write(props, cards["card_prop.bin"])
    # The default list has cache key (0, 0) and code 0x100 after loading.
    cache = bytearray(0x284)
    cache[:len(limits)] = limits
    struct.pack_into("<H", cache, 4, 0x100)
    save.cpu.mem_write(save.addr["sLimitCache"], bytes(cache))
    deck = expected_deck(decks["rpg024_8_narumi.ydc"])
    expect("Narumi counts and first CID", struct.unpack_from("<IIIH", deck), (40, 0, 9, 8396))
    controls = tuple(bytes(expected_deck(decks[name])) for name in (PLAYER, "rpg026_8_sarida.ydc", "wcs053_sinparadox.ydc"))
    return bytes(deck), controls, cards


def check_pages(save, view):
    # Intercept only the redraw. The original code decides when to scroll.
    calls = []

    def redraw(cpu, pc, size, user):
        calls.append(cpu.reg_read(UC_ARM_REG_R0))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    pc = save.addr["func_ov007_0215bb24"]
    hook = save.cpu.hook_add(UC_HOOK_CODE, redraw, begin=pc, end=pc)
    try:
        for page, first in ((2, 2), (3, 3), (8, 3), (9, 4), (14, 9)):
            calls.clear()
            save.cpu.mem_write(view + 0xEFA0, struct.pack("<HH", 3, page))
            changed = save.call("DuelistList_ScrollToPage", view, thumb=False)
            expect("scrolled", changed, int(first != 3))
            expect("first page", save.word(view + 0xEFA0) & 0xFFFF, first)
            expect("page redraw", calls, [view] if changed else [])
    finally:
        save.cpu.hook_del(hook)


def download(slot, deck):
    data = bytearray(record(slot, slot + 1, 123 + slot, (8, 9, 10), identifier=189 if slot else 0))
    data[DATA + 0x11:DATA + 0x26] = b"Rival".ljust(21, b"\0")
    data[DATA + 0x65:DATA + 0x7A] = b"Sample".ljust(21, b"\0")
    data[DATA + 0x10] = data[DATA + 0x64] = 1
    struct.pack_into("<H", data, DATA + 0x7A, 8099)
    data[DATA + 0x80:TAG] = deck
    return bytes(data)


def check_selection(save, view, deck, *, swap=False, slot=1, action=0x2001, identifier=189, keep=False, count=1,
                    controls=None):
    """Check all four deck buffers and the selection passed to the confirmation code."""
    control = save.addr["data_ov007_02160a68"]
    setup = save.addr["gDuelSetup"]
    decks = setup + 0x48C
    cpu = save.cpu
    if controls is None:
        save.store(setup + 0x7B0, action)
        save.store(control + 0x14, int(keep))
        cpu.mem_write(view + 0x54, struct.pack("<H", count))
        cpu.mem_write(view + 0x5C, bytes([identifier]))
        cpu.mem_write(view + 0x11C + 0x80, deck)
    cpu.mem_write(view + 0xEE9E, b"\x01\0")
    cpu.mem_write(view + 0xEFB8, bytes(2))
    save.store(view + 0xEFC0, 0)
    source = cpu.mem_read(view + 0x11C, TAG - DATA)
    if controls is None:
        before = b"".join(bytes([0xA0 + i]) * DECK_SIZE for i in range(4))
    else:
        # The real player deck must come from the profile after confirmation.
        _, left, right = controls
        before = left + right + left + right
    cpu.mem_write(decks, before)
    save.call("DuelistList_ApplySelection", view, slot, thumb=False)
    expect("selection", cpu.mem_read(control + 0xC, 6), struct.pack("<HHH", 1, 0, count))
    expect("duelist identity", cpu.mem_read(setup + 0x2E4 + slot * 12, 12), source[:12])
    expect("list copy", cpu.mem_read(view + 0x11C, len(source)) == source, True)
    expected = bytearray(before)
    start = slot * DECK_SIZE
    if keep:
        expect("null-deck label", cpu.mem_read(setup + 0x222, 57), source[0x65:0x9E])
    else:
        expected[start:start + DECK_SIZE] = deck
        if swap:
            struct.pack_into("<H", expected, start + FIRST, 4096)
    actual = cpu.mem_read(decks, len(expected))
    expect("first CID", struct.unpack_from("<H", actual, start + FIRST), struct.unpack_from("<H", expected, start + FIRST))
    expect("all four decks", actual == expected, True)


def check_openings(root, save, cards, controls, opponent, swap):
    """Continue the confirmation, then pass the actual menu setup to overlay 3."""
    # The earlier block left r9 pointing to the action and r7 set to zero.
    # Run SetPlayer and InitMode0 up to the first resource teardown call.
    confirm = save.addr["func_ov007_02156b88"]
    save.replay.run(confirm + 0x308, confirm + 0x3C0, limit=2000000)
    save.check_io("initialize download duel")
    config = bytes(save.cpu.mem_read(save.addr["gDuelSetup"], SETUP_SIZE))
    expect("single duel mode", struct.unpack_from("<I", config, 0x80)[0], 0)
    expect("four players", struct.unpack_from("<I", config, 0xBC)[0], 0)
    expect("player and slot options", struct.unpack_from("<3I", config, 0x464), (0, 0, 1))
    expect("pending download", struct.unpack_from("<I", config, 0x7E0)[0], 190)
    expected = bytearray(opponent)
    if swap:
        struct.pack_into("<H", expected, FIRST, 4096)
    decks = [controls[0], bytes(expected)]
    expect("player and opponent from menu", config[DECK_START:DECK_START + 2 * DECK_SIZE] == b"".join(decks), True)
    unused = b"".join(controls[1:])
    expect("inactive menu slots", config[DECK_START + 2 * DECK_SIZE:DECK_START + 4 * DECK_SIZE] == unused, True)

    # Fixed seeds put the changed card in the opening hand in either turn order.
    for first, shuffle_seed, player_hand, original, edited in (
        (0, 84, (6601, 5505, 8055, 8742, 8682), (8352, 4909, 8098, 5127, 8396), (8352, 4096, 8098, 4909, 8352)),
        (1, 82, (8453, 8029, 8055, 8593, 8453), (4909, 8096, 8396, 9139, 9139), (4096, 8096, 8352, 9139, 9139)),
    ):
        recorder, ordered = record_setup(root, cards, config, decks, first, shuffle_seed)
        duel = StoryOpening(root, cards, recorder)
        duel.play(ordered, 0, first=first, seed=shuffle_seed, expired=False)
        hands = []
        for side, hand in enumerate((player_hand, edited if swap else original)):
            packed = duel.cpu.mem_read(duel.players + side * 0xB3C + 0x124, 20)
            actual = tuple(value & 0x3FFF for value, in struct.iter_unpack("<I", packed))
            expect(f"first {first}, side {side} opening", actual, hand)
            hands.append(actual)
        inactive = duel.setup + 0x2C + 2 * DECK_SIZE
        expect("inactive decks", duel.cpu.mem_read(inactive, len(unused)) == unused, True)
        print(f"{root} seed {shuffle_seed}, first {first}: player {hands[0]}, opponent {hands[1]}")


def verify(root, swap):
    image = (root / "yugioh2011_eur.nds").read_bytes()
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        save.cpu.mem_write(overlays(image)["ov007"][1], (root / "build/arm9_ov007.bin").read_bytes())
        view = save.addr["data_ov007_021610a0"]
        check_pages(save, view)
        deck, controls, cards = load_decks(save, pac.nitrofs_files(image))
        player = controls[0]
        marker, = struct.unpack_from("<H", player, FIRST)
        profile_deck = struct.pack("<B21sHB3x", 1, b"My Deck", marker, 0) + player
        save.cpu.mem_write(save.profile + 0xEC, profile_deck)
        records = [download(i, deck) for i in range(2)]
        seed(save, records)
        before = save.backup.copy()

        # Isolate each guard. The artificial counts test the branch only.
        filter_downloads(save, 0x2001, [(1, records[1])])
        for options in ({"slot": 0}, {"slot": 2}, {"action": 0x2002}, {"identifier": 188}, {"keep": True}, {"count": 0}):
            check_selection(save, view, deck, **options)
        other = bytearray(deck)
        struct.pack_into("<H", other, FIRST, 8397)
        check_selection(save, view, bytes(other))
        for size in (39, 60, 61):
            sample = struct.pack("<I", size) + deck[4:]
            check_selection(save, view, sample, swap=swap and size == 60)

        # Rebuild from the cartridge and apply the actual filtered row.
        filter_downloads(save, 0x2001, [(1, records[1])])
        expect("original limits", save.call("Deck_CheckLimits", view + 0x19C, 0), 1)
        check_selection(save, view, deck, swap=swap, controls=controls)
        expect("opponent limits", save.call("Deck_CheckLimits", save.addr["gDuelSetup"] + 0x54C, 0), 1)
        confirm_download(save, 189)
        check_openings(root, save, cards, controls, deck, swap)
        expect("selection preserved save", save.backup == before, True)
        resolve(save, 1, 7, 189)
        updated = bytearray(records[1])
        updated[COUNTS] += 1
        reload_records(root, save.backup, [records[0], bytes(updated)], 5, profile_deck=profile_deck)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--swap-card", action="store_true", help="expect CID 4096 in the opponent's duel deck")
    args = parser.parse_args()
    for link in args.links:
        verify(link, args.swap_card)
        print(f"{link} OK: pages, download 189, duel CID {4096 if args.swap_card else 8396}, "
              "limits, both turn orders, saved CID 8396")
