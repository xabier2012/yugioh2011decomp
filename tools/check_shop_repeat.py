"""Trace a saved RISE OF DESTINY counter through the next booster purchase."""

import argparse
import struct
import zlib
from pathlib import Path

import pac
from card_ids import TABLE
from card_prop import CID_FIRST, CID_MASK, INDEX_MASK
from check_display_cells import expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_melonds_exchange import field_session
from check_melonds_purchase import BUTTONS, play
from check_melonds_shop import start
from check_shop_draw import DRAW, DRAWS, OUT
from check_shop_list import STRIDE, ShopList
from check_shop_packs import PACKS
from check_story_save import DIRECTORIES, DUEL_POINTS, PROFILE_SIZE, PROFILES

COMMONS, FIFTH, FINAL_SEED = DRAWS[6]
DUPLICATE = FIFTH[1]
MISSING = 6190
RISE = PACKS + (6 - 1) * 4
SYNCHRO = PACKS + (32 - 1) * 4


def repeat_draw(link, fifth, by_pack):
    shop = ShopList(link)
    shop.reset(50)
    cpu = shop.cpu
    work = shop.addr["gShopList"]
    profile = shop.profile
    row = shop.addr["gShopRows"] + (4 + int(fifth)) * STRIDE
    if fifth:
        shop.call("Save_SetVariable", 0x4E40, 1)
    cpu.mem_write(profile + RISE + 1, b"\x10")
    cpu.mem_write(profile + SYNCHRO + 1, b"\xa8")
    source = DRAW + 0x88BC
    size = shop.call("Card_ListPackCards", 6, source, 4306, limit=3000000)
    expect("RISE pool", size, 53)
    pool = struct.unpack("<53I", cpu.mem_read(source, 53 * 4))
    expect("missing card in pool", MISSING in pool, True)
    expect("missing card rarity", shop.call("Card_GetSlotRarity", MISSING, 0), 3)
    for cid in pool:
        if cid != MISSING:
            shop.call("Card_AddCopies", cid, 1)
    retain = fifth or by_pack
    for purchase in (1, 2):
        # Populate the actual global used by FillBooster. Never write the row counter here.
        cpu.mem_write(work, bytes(0x10E0))
        shop.icons = []
        shop.call("func_ov010_0214de78", work, thumb=False, limit=12000000)
        expect("visible pack", shop.read(row, 2), 6)
        expect("reopened count", shop.read(row + 0x28), 0x20 if purchase == 2 and retain else 0x10)
        cpu.mem_write(row + 0x10, struct.pack("<3I", 1, 0, 2))
        cpu.mem_write(work + 0x10BC, struct.pack("<I", 1))
        cpu.mem_write(DRAW + 0xCC10, struct.pack("<h", 1))
        shop.call("ShopDraw_FillBooster", DRAW, OUT, 0, thumb=False, limit=2000000)
        cards = struct.unpack("<5H", cpu.mem_read(OUT, 10))
        forced = purchase == 2 and retain
        expect("cards", cards, (*COMMONS, MISSING if forced else DUPLICATE))
        expect("next seed", shop.read(work + 0x10BC), FINAL_SEED)
        expect("live counter", shop.read(row + 0x28), 0 if forced else 0x20)
        for cid in cards:
            shop.call("Card_AddCopies", cid, 1)
        shop.call("ShopList_SavePurchases", work, thumb=False)
        shop.call("ShopList_UpdateCompletion", work, thumb=False, limit=12000000)
        saved = (0 if forced else 0x20) if retain else 0x10
        expect("saved counter", shop.read(profile + RISE + 1, 1), saved)
        expect("coverage", shop.read(profile + RISE + 2, 1), 100 if forced else 98)
        expect("other pack", shop.read(profile + SYNCHRO + 1, 1), 0xA8)
        expect("missing copies", shop.call("Card_GetOwnedCount", MISSING), int(forced))
        expect("duplicate copies", shop.call("Card_GetOwnedCount", DUPLICATE), 1 + purchase - int(forced))
        print(f"pack 5 available={fifth}, purchase {purchase}: {cards}, saved {saved:#04x}")


def seeded_save(link, indices):
    """Use one acquired copy of each RISE card except the target, with one tier-2 miss."""
    deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
    data = bytearray(start(link, deck, salida=True, pack_total=50, balance=500, structure_deck=1,
                           pack_counters={6: 0x10, 32: 0xA8}))
    base = PROFILES[1]
    for index in indices:
        data[base + COLLECTION + index // 2] |= 1 << (4 * (index % 2))
        data[base + COLLECTION + FLAGS + index] = 0x19
    end = base + PROFILE_SIZE - 4
    struct.pack_into("<I", data, end, zlib.crc32(data[base:end]))
    return bytes(data)


def check_order(cart, data, purchase, by_pack, indices):
    """Check the published copy, both story slots and the linked loader's view."""
    # Each boot posts a notice and saves profile 0 before checkout saves profile 1.
    before = cart.backup
    previous = bytearray(data)
    for slot in (0, 1):
        for offset, size, tag in ((DIRECTORIES[slot], 0x3D0, b"FAT_"), (PROFILES[slot], PROFILE_SIZE, b"SYS_")):
            section = data[offset:offset + size]
            expect("section", section[:4], tag)
            expect("section CRC", int.from_bytes(section[-4:], "little"), zlib.crc32(section[:-4]))
            previous[offset:offset + size] = before[offset:offset + size]
        directory = DIRECTORIES[slot]
        extra = data[directory + 0x400:directory + 0x5E8]
        expect("secondary CRC", int.from_bytes(extra[-4:], "little"), zlib.crc32(extra[:-4]))
        previous[directory + 0x400:directory + 0x5E8] = before[directory + 0x400:directory + 0x5E8]
        word, = struct.unpack_from("<I", data, directory + 4)
        expect("published save", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1), (2 * purchase + slot, slot, 1))
    expect("unchanged stories and other data", previous == before, True)
    source, profile = (data[p:p + PROFILE_SIZE] for p in PROFILES)
    start = PROFILES[1] + COLLECTION
    expect("collection before checkout", source[COLLECTION:COLLECTION + COLLECTION_SIZE] ==
           before[start:start + COLLECTION_SIZE], True)
    forced = purchase == 2 and by_pack
    expected = (*COMMONS, MISSING if forced else DUPLICATE)
    balance = 500 - 150 * purchase
    expect("starting DP", struct.unpack_from("<I", source, DUEL_POINTS)[0], balance + 150)
    expect("starting counter", source[RISE + 1], 0x20 if forced else 0x10)
    expect("pack 5 locked", source[RISE - 4], 0)
    expect("payment", struct.unpack_from("<I", profile, DUEL_POINTS)[0], balance)
    counter = (0 if forced else 0x20) if by_pack else 0x10
    expect("RISE row", profile[RISE:RISE + 4], bytes([1, counter, 100 if forced else 98, 0]))
    expect("Synchro counter", profile[SYNCHRO + 1], 0xA8)
    counts = bytearray(source[COLLECTION:COLLECTION + FLAGS])
    for cid in expected:
        index = indices[cid]
        counts[index // 2] += 1 << (4 * (index % 2))
        expect("acquisition", profile[COLLECTION + FLAGS + index] & 0x19, 0x19)
    expect("all card counts", profile[COLLECTION:COLLECTION + FLAGS] == counts, True)
    cart.backup[:] = data
    cart.load_copy(1, balance, False, language=1, story_index=1)
    for offset, size in ((COLLECTION, COLLECTION_SIZE), (RISE, 4), (SYNCHRO, 4)):
        expect("reload", cart.cpu.mem_read(cart.profile + offset, size) == profile[offset:offset + size], True)
    print(f"Purchase {purchase}: {expected}, saved {counter:#04x}, {balance} DP")


def repeat_purchase(link, emulator, by_pack):
    cards = dict(pac.parse_pac(pac.nitrofs_files(
        (link / "yugioh2011_eur.nds").read_bytes())["Data_arc_pac/bin2.pac"]))
    ids = TABLE.unpack(cards["card_intid.bin"])
    indices = {cid: ids[(cid & CID_MASK) - CID_FIRST] & INDEX_MASK for cid in (*COMMONS, DUPLICATE, MISSING)}
    pool = {i for i, value in enumerate(cards["card_pack.bin"][3::8]) if value == 6}
    expect("RISE pool", len(pool), 53)
    expect("controlled CIDs in RISE", set(indices.values()) <= pool, True)
    save = seeded_save(link, pool - {indices[MISSING]})
    with field_session(emulator, link, save, trade=True, resume=True, keys=BUTTONS) as (cart, root, path):
        for purchase in (1, 2):
            play(root, 150, reopen=purchase == 2)
            check_order(cart, path.read_bytes(), purchase, by_pack, indices)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--by-pack", action="store_true", help="expect SHOP_SAVE_COUNTERS_BY_PACK")
    parser.add_argument("--melonds", type=Path, help="run the controlled tier 2, seed 1 build on Windows")
    args = parser.parse_args()
    if args.melonds:
        repeat_purchase(args.link, args.melonds, args.by_pack)
    else:
        for fifth in (False, True):
            repeat_draw(args.link, fifth, args.by_pack)


if __name__ == "__main__":
    main()
