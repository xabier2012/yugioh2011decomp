"""Verify a single main card edit in the first BYYP starter deck.

Run tools/check_starter_profile.py build/eur build/eur/pac 0 0x22BD
after replacing Frostosaurus with Gem-Knight Garnet. Add --melonds
C:/tools/melonDS.exe to check both new profiles and Continue on Windows.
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
    profile = data[PROFILES[1]:PROFILES[1] + PROFILE_SIZE]
    for slot, deck in enumerate(decks):
        offset = FIRST_DECK + NAMED_SIZE * slot
        name = b"\x01Starter Deck".ljust(24, b"\0") + bytes([slot, 0, 0, 0])
        expect(f"starter {slot} name and slot", profile[offset:offset + 28], name)
        expect(f"starter {slot} cards", profile[offset + 28:offset + NAMED_SIZE], deck)
    actual = profile[COLLECTION:COLLECTION + COLLECTION_SIZE]
    expect("collection length", len(actual), len(collection))
    for pos, (got, wanted) in enumerate(zip(actual, collection, strict=True)):
        if got != wanted:
            raise SystemExit(f"collection at profile +{COLLECTION + pos:#x}: got {got:#04x}, expected {wanted:#04x}")


def check_limits(save, decks):
    for slot, deck in enumerate(decks):
        address = save.profile + FIRST_DECK + NAMED_SIZE * slot + 28
        save.cpu.mem_write(address, deck)
        expect(f"starter {slot} Deck_CheckLimits", save.call("Deck_CheckLimits", address, 0), 1)
        expect("unchanged deck", save.cpu.mem_read(address, len(deck)), deck)


def check_deck_edit(reference, files, changed, slot, cid):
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
    expected = before.copy()
    expected[NAMES[0]] = replace_card(before[NAMES[0]], slot, cid)
    expect("only the requested card changed", archive == pac.pack_pac(list(expected.items())), True)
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
    del files
    print(f"ARM OK: both starters pass the default list before and after main[{slot}] = 0x{cid:04X}", flush=True)
    for label, collection in (("original", old_cards), ("edited", new_cards)):
        total = sum((pair >> 4) + (pair & 15) for pair in collection[:FLAGS])
        print(f"Expected {label} collection: {total} copies of {collection[FLAGS:].count(9)} cards", flush=True)

    return (original, old_cards), (modified, new_cards)


def compare(reference, edited, slot, cid, emulator=None):
    before, after = check_deck_edit(
        reference, pac.nitrofs_files((reference / ROM).read_bytes()),
        pac.nitrofs_files((edited / ROM).read_bytes()), slot, cid,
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
    parser.add_argument("slot", type=int, help="zero-based main index in the first starter")
    parser.add_argument("cid", type=lambda value: int(value, 0), help="new card ID, e.g. 0x22BD")
    parser.add_argument("--melonds", type=Path, help="standalone Windows melonDS 1.1 executable")
    args = parser.parse_args()
    compare(args.reference, args.edited, args.slot, args.cid, args.melonds)
