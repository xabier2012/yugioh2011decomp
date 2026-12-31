"""Verify a single main card edit in either BYYP starter deck.

Run tools/check_starter_profile.py build/eur build/eur/pac 0 0x22BD
for the first starter or use 3 0x22BD --starter 2 for the second.
Add --melonds C:/tools/melonDS.exe to check New Game and Continue on Windows.
"""

import argparse
import struct
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

import pac
from card_prop import cids_by_index
from check_deck_index import expected_deck
from check_deck_limits import bind_default_limits
from check_display_cells import expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_melonds_new_game import check
from check_rpg_paths import Replay
from check_starter_decks import STARTERS
from check_story_save import PROFILE_SIZE, PROFILES, StorySave
from rpg_ws import UNCOLLECTIBLE
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1

NAMES = tuple(path.removeprefix("deck/") for path in STARTERS)
FIRST_DECK = 0xEC
NAMED_SIZE = 0xDC
ROM = "yugioh2011_eur.nds"


def replace_card(source, slot, cid):
    """Build the expected YDC, keeping its header and all other slots intact."""
    count, = struct.unpack_from("<H", source, 8)
    if not 0 <= slot < count:
        raise SystemExit(f"main index must be between 0 and {count - 1}")
    data = bytearray(source)
    struct.pack_into("<H", data, 10 + slot * 2, cid)
    if data == source:
        raise SystemExit("replacement must change the card")
    return bytes(data)


def check_replacement(before, archive, slot, cid, starter):
    """Distinguish edits to different decks even when their grants are identical."""
    if starter not in (1, 2):
        raise SystemExit("starter must be 1 or 2")
    name = NAMES[starter - 1]
    expected = before.copy()
    expected[name] = replace_card(before[name], slot, cid)
    expect("only the requested card changed", archive == pac.pack_pac(list(expected.items())), True)


def inventory(decks, indices):
    """Grant enough copies for either deck, including the side and extra sections."""
    counts = Counter()
    for deck in decks:
        counts |= Counter(cid for cid in struct.unpack_from("<90H", deck, 12) if cid)
    data = bytearray(COLLECTION_SIZE)
    for cid, copies in counts.items():
        if cid in UNCOLLECTIBLE or cid not in indices:
            raise SystemExit(f"unavailable starter CID {cid:#06x}")
        index = indices[cid]
        data[index // 2] |= min(9, copies) << (4 * (index & 1))
        data[FLAGS + index] = 0x09  # Acquired and new.
    return bytes(data)


def check_saved_cards(data, decks, collection):
    check_profile(data[PROFILES[1]:PROFILES[1] + PROFILE_SIZE], decks, collection)


def check_profile(profile, decks, collection):
    for slot, deck in enumerate(decks):
        offset = FIRST_DECK + NAMED_SIZE * slot
        name = b"\x01Starter Deck".ljust(24, b"\0") + bytes([slot, 0, 0, 0])
        expect(f"starter {slot + 1} name and slot", profile[offset:offset + 28], name)
        expect(f"starter {slot + 1} cards", profile[offset + 28:offset + NAMED_SIZE], deck)
    actual = profile[COLLECTION:COLLECTION + COLLECTION_SIZE]
    expect("collection length", len(actual), len(collection))
    for pos, (got, wanted) in enumerate(zip(actual, collection, strict=True)):
        if got != wanted:
            raise SystemExit(f"collection at profile +{COLLECTION + pos:#x}: got {got:#04x}, expected {wanted:#04x}")


def check_limits(save, decks):
    for slot, deck in enumerate(decks):
        address = save.profile + FIRST_DECK + NAMED_SIZE * slot + 28
        save.cpu.mem_write(address, deck)
        expect(f"starter {slot + 1} Deck_CheckLimits", save.call("Deck_CheckLimits", address, 0), 1)
        expect("unchanged deck", save.cpu.mem_read(address, len(deck)), deck)


def check_initial_cards(save, rows, decks, collection):
    """Run the linked deck loader and card grants with the database already bound."""
    buffer, text = 0x02320000, 0x02321000
    save.cpu.mem_write(text, b"Starter Deck\0")
    save.cpu.mem_write(save.profile, bytes(PROFILE_SIZE))
    save.store(save.profile + 0x2438, 1 << 8)  # English
    loaded = []

    def supply(cpu, pc, size, name):
        arg = cpu.reg_read(UC_ARM_REG_R0)
        if name == "File_Load":
            path = bytes(cpu.mem_read(arg, 32)).split(b"\0", 1)[0].decode("ascii").lower()
            if path not in STARTERS:
                raise SystemExit(f"unexpected starter path: {path}")
            expect("load alignment", cpu.reg_read(UC_ARM_REG_R1), 4)
            loaded.append(path)
            cpu.mem_write(buffer, rows[path.removeprefix("deck/")])
            cpu.reg_write(UC_ARM_REG_R0, buffer)
        elif name == "File_Free":
            expect("released starter", arg, buffer)
        elif name == "GameText_Get":
            expect("starter text", arg, 41)
            cpu.reg_write(UC_ARM_REG_R0, text)
        elif name == "Card_LoadAll":
            expect("starter language", arg, 1)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    with ExitStack() as hooks:
        for name in ("File_Load", "File_Free", "GameText_Get", "Card_InitFiles", "Card_LoadAll", "Card_FreeAll"):
            pc = save.addr[name]
            hook = save.cpu.hook_add(UC_HOOK_CODE, supply, name, begin=pc, end=pc)
            hooks.callback(save.cpu.hook_del, hook)
        save.call("Save_InitStarterDecks")
    expect("loaded starters", tuple(loaded), STARTERS)
    check_profile(bytes(save.cpu.mem_read(save.profile, PROFILE_SIZE)), decks, collection)


def check_deck_edit(reference, files, changed, slot, cid, *, starter=1):
    """Check a single YDC replacement and return both expected profiles."""
    files, changed = files.copy(), changed.copy()
    path = "Data_arc_pac/deck.pac"
    before = dict(pac.parse_pac(files.pop(path)))
    archive = changed.pop(path)
    expect("unchanged files outside deck.pac", files == changed, True)
    del changed
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    indices = {card: i for i, card in enumerate(cids_by_index(cards["card_intid.bin"])) if i}
    if cid not in indices or cid in UNCOLLECTIBLE:
        raise SystemExit(f"unavailable starter CID {cid:#06x}")
    check_replacement(before, archive, slot, cid, starter)
    after = dict(pac.parse_pac(archive))
    original, modified = (
        tuple(bytes(expected_deck(rows[name])) for name in NAMES) for rows in (before, after)
    )
    old_cards = inventory(original, indices)
    new_cards = inventory(modified, indices)
    with ExitStack() as hooks:
        save = StorySave(Replay(reference), hooks)
        bind_default_limits(save, files, cards)
        check_limits(save, original)
        check_limits(save, modified)
        check_initial_cards(save, before, original, old_cards)
        check_initial_cards(save, after, modified, new_cards)
    del files
    print(f"ARM OK: default limits, both decks and grants before and after "
          f"{NAMES[starter - 1]} main[{slot}] = 0x{cid:04X}", flush=True)
    for label, collection in (("original", old_cards), ("edited", new_cards)):
        total = sum((pair >> 4) + (pair & 15) for pair in collection[:FLAGS])
        print(f"Expected {label} collection: {total} copies of {collection[FLAGS:].count(9)} cards", flush=True)

    return (original, old_cards), (modified, new_cards)


def compare(reference, edited, slot, cid, emulator=None, *, starter=1):
    before, after = check_deck_edit(
        reference, pac.nitrofs_files((reference / ROM).read_bytes()),
        pac.nitrofs_files((edited / ROM).read_bytes()), slot, cid, starter=starter,
    )
    if emulator:
        original, old_cards = before
        modified, new_cards = after
        first = check(emulator, reference, 1500)
        check_saved_cards(first, original, old_cards)
        check_saved_cards(check(emulator, edited, 1500), modified, new_cards)
        check_saved_cards(check(emulator, edited, 1500, first), original, old_cards)
        print("melonDS OK: both decks, all copy counts and card flags, original save intact")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="matching build directory")
    parser.add_argument("edited", type=Path, help="PAC build directory")
    parser.add_argument("slot", type=int, help="zero-based main index in the selected starter")
    parser.add_argument("--starter", type=int, choices=(1, 2), default=1, help="deck to change (default: 1)")
    parser.add_argument("cid", type=lambda value: int(value, 0), help="new card ID, e.g. 0x22BD")
    parser.add_argument("--melonds", type=Path, help="standalone Windows melonDS 1.1 executable")
    args = parser.parse_args()
    compare(args.reference, args.edited, args.slot, args.cid, args.melonds, starter=args.starter)
