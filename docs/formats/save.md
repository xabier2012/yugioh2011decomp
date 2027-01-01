# Cartridge saves

The offsets below are byte addresses in the European game's cartridge backup.
They come from `sSaveCopies` at 0x020abd1c and the readers and writers in
[`src/main/save.c`](../../src/main/save.c). All multibyte values are little-endian.
The layout was checked against the code, without writing to a cartridge.

## Signature and fixed sections

At offset 0, `Save_WriteSignature` writes seven bytes of `wcs2011`, five bytes of
`00002` and a CRC32 over those twelve bytes. The fixed sections have two copies each.

| Section | Copy 0 | Copy 1 | Bytes per copy |
| --- | ---: | ---: | ---: |
| `FAT_` directory | 0x0080 | 0x0680 | 0x600 |
| Block links inside the directory | 0x0480 | 0x0A80 | 0x1E4 plus CRC32 |
| `SYS_` profile | 0x8500 | 0xB838 | 0x3338 |
| `HIST` A | 0xEB70 | 0xEF60 | 0x3F0 |
| `HIST` B | 0xF350 | 0xF4E8 | 0x198 |
| `RPG_` story | 0xF680 | 0xFB2C | 0x4AC |

The profile and story start with the tag and end with the CRC32 over the preceding
bytes. Each history has an eight-byte trailer with the payload CRC32 followed by
the tag. `Save_WriteDirectory` increments the generation and uses its low bit to
select the directory copy. The directory selects each of the four other copies
independently. `Save_Load` at 0x0202d818 checks both directories. If both are
valid, it tries copy 1 first only when its generation is exactly one greater
than that of copy 0. This test does not wrap at 15. A bad profile can trigger
a retry with the other valid directory.

## Duel records

The [record readers](../code_progress.md#interrupt-setup-and-duel-records)
access the first byte of four-byte entries at profile offsets 0x02EC
and 0x075C. The second array uses ordered pairs. Its 49 entries end
exactly where the deck flags start at 0x0820. A separate bitset at
0x2848 uses the same pair lookup during profile initialization.

The [story pack rules](rpg_ws.md#unlock-pack-6-earlier-in-story-pickups)
read six additional single records at indices 113–118 for pack 46.
The startup check still scans 113 entries. Pack 39 counts any nonzero
byte among the first three of a record. The other opponent lists test
only the first byte against a minimum.

When the [required results](../code_progress.md#interrupt-setup-and-duel-records)
are present, post-duel selectors 0 and 5 set bit 0x10 at profile offset
0xDD and request event 0x142. Its three-byte stamp at 0x2E92 gets the
next order and current day if unset. Story slots 4 and 8 are separate
signed halfwords at offsets 0x2C and 0x34 of `gStorySave`.

## Change the price of Dragon's Roar

Set `SHOP_DRAGONS_ROAR_PRICE` to **1000** in
[shop_list.c](../../src/ov010/shop_list.c). This changes shop ID 61
only. Keep RISE OF DESTINY at 150 DP. The test starts with 3,000 DP
and an empty collection in an isolated English save.

```sh
python tools/check_shop_list.py build/eur
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur --deck-price 2000
# Change SHOP_DRAGONS_ROAR_PRICE to 1000.
ninja mod
python tools/check_shop_list.py build/eur/mod --deck-price 1000
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --deck-price 1000
# Restore 2000.
ninja sha1 mod
```

| One booster and one deck | Original | Edited |
| --- | ---: | ---: |
| RISE OF DESTINY | 150 DP | 150 DP |
| DRAGON'S ROAR | 2,000 DP | 1,000 DP |
| Cart | 2,150 DP | 1,150 DP |
| Saved balance | 850 DP | 1,850 DP |

In Get Cards, [select one booster](#change-the-price-of-rise-of-destiny).
Press B to return to the list, move right four times and press A twice
to select the structure deck. Press X to buy both, A to open the
booster, X to inspect the deck and B to return. The deck is sold out.
The [melonDS check](../../tools/check_melonds_purchase.py) reads the
displayed deck price and total. It checks all 40 deck copies against
`sd01_dragon.ydc` in the ROM's `deck.pac`, including duplicates, then
checks the five remaining cards against pack 6. The linked ARM loader
reloads the resulting save. Both story slots stay intact.

[ShopDraw_LoadStructureDeck](../../src/ov010/shop_structure_deck.c)
takes the shop ID minus 61. The main program supplies the filename
stem. The [ARM check](../../tools/check_shop_list.py) intercepts file
I/O and compares all 21 loaded decks with their YDC records. The
purchase loop at 0x021555A8 adds each main deck entry once per copy.
Only ID 81 also processes the extra deck at 0x02155650.

In the saved profile the first deck's row at +0x2354 changes from
`04 00 00 01` to `01 00 00 00`. The selection at +0x2815 and stock
at +0x3326 clear. The previous choice and age at +0x3324 and +0x3325
stay at 1 and 0. The [rotation rule](#unlock-pack-6-earlier-in-the-shop)
uses the age. An isolated ARM check of the duel exit at 0x02144BE8
in overlay 3 increments it up to 255.

## Add an extra card to Starter Deck

Shop ID 81 uses `sd_starter10.ydc`. The English shop calls it **STARTER
DECK**. Its 40 main cards and three extra cards cost 2000 DP together.
To add a second Junk Destroyer, [export the decks](cards.md#edit-decks)
and configure with `--decks`. Check the original before editing.

```sh
python tools/check_shop_list.py build/eur
```

In `decks.jsonl`, change only the two `extra` arrays below. The second
row is a control. Leave the main and side lists alone.

| Member | Original extra | Edited extra |
| --- | --- | --- |
| `sd_starter10.ydc` | `["0x229C", "0x1E10", "0x1E11"]` | `["0x229C", "0x1E10", "0x1E11", "0x229C"]` |
| `sd01_dragon.ydc` | `[]` | `["0x229C"]` |

```sh
ninja pac
python tools/check_shop_list.py build/eur --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur --starter --rom build/eur/pac/yugioh2011_eur.nds
```

[The ARM test](../../tools/check_shop_list.py) loads all 21 records.
It enters the purchase loop after counting one selected deck, with file
access intercepted, and stops before presentation. The loader uses the
row ID. The extra loop tests `gShopList.structureDeck` at +0x10DC.
The edited deck delivers 44 cards instead of 43. Dragon's Roar still
delivers 40. Keeping the same Starter Deck row but setting the global
selection to 61 also gives 40 in this isolated control.

[The melonDS test](../../tools/check_melonds_purchase.py) prepares a
private save with 3000 DP, 50 cards toward the unlock and previous
choice 21 at profile +0x3324. Buy one RISE OF DESTINY booster and the
last deck as in the [mixed order](#change-the-price-of-dragons-roar).
Press X after opening the booster. Scroll down to see the four extra
cards. Junk Destroyer appears at both ends of the last row. Press B
to return. The shop shows 850 DP and the deck is sold out.

The test checks the save and reloads it through the linked ARM loader.
Expect 49 copies including the booster and two copies at internal index
3884. Profile +0x23A4 changes from `04 00 00 01` to `01 00 00 00`.
The previous choice stays at 21. Starter Deck includes CID 6213 from
pack 6. Six distinct pack cards give 11% coverage, or 9% if the
booster repeats that card. Count the copies separately for delivery.

This example covers 40 main cards and three or four extra cards in
Starter Deck. The YDC format limits alone do not establish how many
cards the shop can display. Restore both arrays and run `ninja pac-sha1`.

## Set different rarities for two boxes

In [shop_draw.c](../../src/ov010/shop_draw.c), set `SHOP_PACK_6_TIER`
to 2 and `SHOP_PACK_32_TIER` to 3. Buy one RISE OF DESTINY booster,
one Synchro Awaken!! booster and Dragon's Roar. The fifth cards now
have rarity bytes 3 and 2 respectively. Zero restores the distribution
for that box. The two overrides together add 32 bytes to `ShopDraw_GetTier`.

```sh
# Start with both settings at zero.
python tools/check_shop_draw.py build/eur
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur --split
# Set the tiers to 2 and 3.
ninja mod
python tools/check_shop_draw.py build/eur/mod --tier 2 --tier32 3
python tools/check_shop_list.py build/eur/mod
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --split --tier 2 --tier32 3
# Restore both settings to zero.
ninja sha1 mod
```

The ARM test selects slots 1 and 50 in separate rows with seed 1.
Both offsets are zero even with the deck selected. The fifth CIDs
change from 6223 to 4823 and from 7547 to 7549. Each box keeps its
four commons. The second draw continues from the first and ends at
seed 0x6DF109FD. Opening a slot clears only that slot's tier.

In melonDS, select the first booster in each box with A and return
with B. Add the deck, pay 2,300 DP with X, open both rows and inspect
the deck. Expect 700 DP, 49 boosters in each box and the deck sold out.
The original random draw can also give this rarity pair. Use the fixed
seed above to distinguish the edit from a lucky draw.

After subtracting the 40 deck cards, match five copies per booster in
`card_pack.bin`. Pack 6 uses the first pack and rarity fields, pack 32
the second. The two original pools are disjoint. The verifier rejects
draws with ambiguous membership. Coverage at profile +0x227A is 9%
(5 of 53). Dragon's Roar contributes CID 4088 to pack 32, so +0x22E2
is 12% (6 of 50) or 10% if the booster repeats it. The linked ARM
loader checks both rows and all 50 copies again from the melonDS save.

## Change one rarity for a card in two boxes

Harpie Lady 1 (CID 6186) is the only card shared by RISE OF DESTINY
(pack 6) and Invasion of Worms!! (pack 33). To keep it common in
the first box and move it to the fifth card pool in the second, edit
`rarity_1` in the [pack table](cards.md#edit-pack-slots-and-card-passwords).
Leave `rarity_0` and both pack IDs alone.

```sh
python tools/card_prop.py export --table pack extract/eur_pac/Data_arc_pac/bin2/card_pack.bin ../packs.csv
python tools/configure.py eur --card-packs ../packs.csv
ninja pac-sha1
python tools/check_shop_overlap.py build/eur
```

Change the fourth field of row 1644 from 0 to 3. This selects the
tier 2 pool in pack 33. It does not guarantee a particular draw.

```csv
internal_id,cid,rarity_0,rarity_1,unk_2,pack_0,pack_1,unk_5
1644,0x182A,0,3,0,6,33,0
```

```sh
ninja pac
python tools/check_shop_overlap.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --promoted
```

The [linked ARM test](../../tools/check_shop_overlap.py) starts with
an empty collection, the first slot in each of rows 4 and 6, Dragon's Roar in row 8
and seed 49. Pack 6 uses tier 1 and pack 33 uses tier 2. Both draws
use the same random stream. The state after each booster stays at
0x58DD71F4 and 0x5ECD31DB respectively.

| Box | Four commons in draw order | Fifth card |
| --- | --- | --- |
| 6, both builds | 6220, 6195, 6199, **6186** | 6227 |
| 33, original | **6186**, 7702, 4889, 7811 | 7831 |
| 33, edited | 4889, 7817, 7829, 7830 | **6186** |

**Reproduce the purchase in Windows melonDS 1.1.** To remove random
variation, temporarily set `SHOP_PACK_6_TIER` to 1 in
[shop_draw.c](../../src/ov010/shop_draw.c). In `ShopDraw_GetTier`,
insert this override just before the `tier == 0` check.

```c
if (list->rows[row].pack == 33) {
    return 2;
}
```

In `ShopDraw_FillBooster` insert the following before the five-card loop.

```c
if (list->rows[row].pack == 6) {
    list->seed = 49;
}
```

```sh
# Keep the edited CSV configured. The mod link still uses the original pack table.
ninja mod pac
python tools/check_shop_overlap.py build/eur/mod --melonds C:/tools/melonDS.exe
python tools/check_shop_overlap.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --promoted --melonds C:/tools/melonDS.exe
```

The isolated save starts with 3,000 DP. Buy one booster from each
box and Dragon's Roar for 2,300 DP. Both boxes have 49 boosters left.
The save pools the cards. After subtracting the deck's 40 copies, the
check compares the ten remaining copies with the two ARM draws. Both
builds give two copies of Harpie Lady 1. Each box counts the card
once toward completion. Pack 6 reaches 9% (5 of 53) and pack 33
reaches 12% (6 of 50 including Mystical Space Typhoon from the deck).
The ARM loader verifies the saved counts and coverage. Only the ARM
draw establishes which slot delivered each copy.

Restore the CSV value to zero, remove both temporary blocks and reset
`SHOP_PACK_6_TIER` to zero. Run `ninja sha1 mod pac-sha1`, restore
your previous configure options and run `ninja sha1 pac-sha1`.

## Edit one of eight shared cards

DARK BEGINNING 1 (pack 1) and Synchro Awaken!! (pack 32) share
eight cards. Blue-Eyes White Dragon (CID 4007) has rarity 2 in
the first box and 3 in the second. To move it into the tier 1 pool
of pack 32, change only `rarity_1` from 3 to 4. Start from the
original table and keep the previous build options for restoration.

```sh
python tools/card_prop.py export --table pack extract/eur_pac/Data_arc_pac/bin2/card_pack.bin ../packs.csv
python tools/configure.py eur --card-packs ../packs.csv
ninja pac-sha1
python tools/check_shop_overlap.py build/eur --multiple
```

Replace the CSV row with `internal_id` 245 with the following line.

```csv
245,0x0FA7,2,4,0,1,32,0
```

```sh
ninja pac
python tools/check_shop_overlap.py build/eur/mod --multiple --rom build/eur/pac/yugioh2011_eur.nds --promoted
```

The only changed byte in the unpacked members of `bin2.pac` is at
offset 1961 in `card_pack.bin`. The [ARM test](../../tools/check_shop_overlap.py)
checks both rarities of all eight shared cards. It selects the first
slot of rows 0 and 5 with Dragon's Roar in row 8. Starting at seed
12630, both runs reach 0x71CA2FD5 after pack 1 and 0x9EE50948 after
pack 32. The edit changes the pool, so other seeds can give other draws.

| Box | Four commons in draw order | Fifth card before | Fifth card after |
| --- | --- | --- | --- |
| 1, tier 3 | 4327, 4078, 4917, 5221 | 4007 | 4007 |
| 32, tier 1 | 4327, 7555, 4988, 7542 | 7556 (Evolution Burst) | 4007 |

To reproduce these draws in Windows melonDS 1.1, temporarily set
`SHOP_PACK_32_TIER` to 1 in [shop_draw.c](../../src/ov010/shop_draw.c).
Insert this block before the `tier == 0` check in `ShopDraw_GetTier`.

```c
if (list->rows[row].pack == 1) {
    return 3;
}
```

Set the seed only for pack 1, just before the five-card loop in
`ShopDraw_FillBooster`.

```c
if (list->rows[row].pack == 1) {
    list->seed = 12630;
}
```

```sh
ninja mod pac
python tools/check_shop_overlap.py build/eur/mod --multiple --melonds C:/tools/melonDS.exe
python tools/check_shop_overlap.py build/eur/mod --multiple --rom build/eur/pac/yugioh2011_eur.nds --promoted --melonds C:/tools/melonDS.exe
```

One booster from each box and Dragon's Roar leave 700 of 3,000 DP.
The save and the ARM reload contain two copies of Malevolent Nuzzler
(4327) in both cases. Blue-Eyes goes from one copy to two. Completion
counts distinct cards, including those from the deck. Pack 1 stays at
15/238 (6%). Pack 32 drops from 7/50 (14%) to 6/50 (12%) because the
second Blue-Eyes replaces a new card. The save records totals across
both boosters. Use the ARM draw to identify the source of each copy.

Restore `rarity_1` to 3, remove both temporary blocks and reset
`SHOP_PACK_32_TIER` to zero. Run `ninja sha1 mod pac-sha1`, restore
your previous configure options and run `ninja sha1 pac-sha1`.

## Keep booster slots in box order

Set `SHOP_BOOSTER_OFFSETS_ONLY` to `TRUE` in
[shop_draw.c](../../src/ov010/shop_draw.c) to ignore structure decks
when locating a booster within its row. The original game counts only
boosters for the draw list and `ShopDraw_GetRowIndex`, but subtracts
deck quantities too when `ShopDraw_GetRowOffset` walks backwards.
Both lookups scan only the first 60 rows.

With two RISE OF DESTINY boosters in row 4 and Dragon's Roar in row 8,
both draws use row 4. The original offsets are 1 then 0. The edit
selects offsets 0 then 1 in box order, regardless of button order.
The [ARM test](../../tools/check_shop_draw.py) selects slots 1 and 50
with tiers 2 and 1, an empty collection and seed 1. The first draw
keeps commons 6196, 6218, 5803 and 6186. Its fifth card changes from
6223 to 4823. The test checks both tiers as each slot clears, plus
a single booster with a deck and a separate order without a deck.

Try the order edit together with the [deck discount](#change-the-price-of-dragons-roar).

```sh
python tools/check_shop_draw.py build/eur
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur --deck-price 2000 --boosters 2
# Set SHOP_BOOSTER_OFFSETS_ONLY to TRUE and SHOP_DRAGONS_ROAR_PRICE to 1000.
ninja mod
python tools/check_shop_draw.py build/eur/mod --booster-only
python tools/check_shop_list.py build/eur/mod --deck-price 1000
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --deck-price 1000 --boosters 2
# Restore FALSE and 2000.
ninja sha1 mod
```

The discount adds 8 bytes to `ShopList_UpdateCompletion` and the
offset edit adds 20 bytes to `ShopDraw_GetRowOffset`. Together they
move `ShopDraw_UpdateCursor` from 0x02157B5C to 0x02157B78.

In the box, press Right and A after selecting the first booster.
Add the deck as above. After opening the first booster, press Down
and A to open the second. Inspect the deck and return to the list.
The original cart costs 2,300 DP and leaves 700 DP. The discount
reduces the total to 1,300 DP and leaves 1,700 DP. Both leave 48
boosters and no deck in stock. The linked ARM loader checks the
melonDS save again after purchase. Subtract the 40 deck copies
before counting the ten booster cards. Repeats between boosters
count twice for delivery and once for collection coverage. The save
pools both draws, so use the fixed ARM case to check their order.

## Choose the fifth card rarity in RISE OF DESTINY

Set `SHOP_PACK_6_TIER` to **2** in [shop_draw.c](../../src/ov010/shop_draw.c).
The first four cards stay distinct commons. The fifth comes from the
six cards with rarity byte 3 in pack 6. The game still chooses the
card and charges 150 DP. Leave the price and unlock threshold at their
original values for this test.

| Setting | Fifth card pool in the original pack 6 | Candidates |
| --- | --- | ---: |
| 0 | Use the box distribution | Varies by slot |
| 1 | Rarity byte 4 | 14 |
| 2 | Rarity byte 3 | 6 |
| 3 | Rarity bytes 1 or 2 | 4 |

```sh
python tools/check_shop_draw.py build/eur
# Change SHOP_PACK_6_TIER from 0 to 2.
ninja mod
python tools/check_shop_draw.py build/eur/mod --tier 2
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --tier 2
# Restore 0.
ninja sha1 mod
```

The [ARM test](../../tools/check_shop_draw.py) compares selection bits
in both words, all four stored tiers, pack 32 as a control, the two
card database slots and the counters for previously acquired cards.
With seed 1 and stored tier 1, the first four CIDs are 6196, 6218,
5803 and 6186 in both versions. The fifth changes from 6223 to 4823.
The [purchase test](#change-the-price-of-rise-of-destiny) uses the
game's own seed in melonDS. It checks the rarity mix of the saved
cards against the ROM and reloads the profile in ARM.

`ShopDraw_GetTier` finds the selected box slot and reads its two
distribution bits. A stored zero normally maps to tier 1. The
override applies by pack ID after any requested clearing of those bits.
`ShopDraw_FilterCards` uses slot 1 for packs 32–42 and slot 0 otherwise.
The [mask constants](../../include/ov010/shop_draw.h) select one or
more rarity groups. Adding 0x10 excludes acquired cards.

`ShopDraw_FillBooster` retries duplicate commons. Card four can draw
from the missing commons when all three earlier cards were previously
acquired. Card five uses the selected tier. Both decisions consult the
same two-bit counter for that tier. When the counter reaches two and
a missing candidate exists, the corresponding draw can favor a new
card. An empty missing list still allows previously acquired cards.

When [editing the pack data](cards.md#card_packbin-record), keep at
least four distinct commons and at least one candidate for each tier
that can occur. Otherwise the draw can retry indefinitely or divide
by zero.

## Save booster counters by pack ID

Set `SHOP_SAVE_COUNTERS_BY_PACK` to `TRUE` in
[shop_purchase.c](../../src/ov010/shop_purchase.c). This changes which
[draw counters](#choose-the-fifth-card-rarity-in-rise-of-destiny)
survive a purchase. It keeps the original card pools, prices and
structure deck rules.

```sh
# Start with FALSE.
python tools/check_shop_list.py build/eur
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur --counters row
# Enable the edit.
ninja mod
python tools/check_shop_list.py build/eur/mod --by-pack
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --counters pack
# Restore FALSE.
ninja sha1 mod
```

The shop builds a compact list. The availability mask uses bit
`pack ID - 1`. The original function at 0x0214DA10 tests the bit for
the zero-based row instead. It writes the low byte of the row's
counters to profile +0x2265 + 4 × (ID − 1). Selection controls a
separate update of the state and new marker.

| Pack 5 | Rows of packs 6 and 32 | Original saves | Edit saves |
| --- | --- | --- | --- |
| Locked | 4 and 5 | 32 only | 6 and 32 |
| Available | 5 and 6 | 6 only | 6 and 32 |

The [ARM test](../../tools/check_shop_list.py) stages distinct counters
after building each list. It compares the entire profile and rebuilds
the rows without resetting the save. The original also visits empty
rows. A set mask bit there can write to the opaque byte at +0x2261
because the row ID is zero. The edit ignores unused rows, checks the
ID before shifting and writes counters only for available boosters.
Buying Dragon's Roar still clears its stock and the high byte at +0x2814.

The [melonDS test](../../tools/check_melonds_purchase.py) starts with
pack 5 locked and an empty collection. It seeds one miss per tier in
pack 6 (0x54) and two per tier in pack 32 (0xA8). Buy a single
RISE OF DESTINY booster for 150 DP. Expect 350 DP, five new cards
and 9% coverage. The original leaves 0x54 at +0x2279. The edit clears
only the drawn tier. Fifth-card rarity 4 gives 0x50, rarity 3 gives
0x44 and rarity 2 gives 0x14. Pack 32 stays at 0xA8. The linked ARM
loader checks these bytes again from the emulator's save. In
melonDS the original kept 0x54 with rarity 3. The edit saved 0x14
with rarity 2. The cards vary between runs. The ARM test uses
identical counter inputs on both links to isolate the writeback.
The edit grows this function from 256 to 288 bytes and moves the
purchase call from 0x02155770 to 0x02155790.

## Check the fifth card on the next purchase

With pack 5 locked, the choice of counter slot changes which card
you can get on your **next** visit. The [repeat purchase test](../../tools/check_shop_repeat.py)
starts with 52 of the 53 RISE cards, all commons acquired, and one
miss at tier 2 (0x10). CID 6190 is the only missing card. Both draws
use tier 2 and seed 1. The commons are 6196, 6218, 5803 and 6186.
The first fifth card is CID 4823, already owned. This advances the
live counter to two misses (0x20).

| Pack 5 | Counter policy | Saved after first purchase | Next fifth CID | Saved after second purchase | RISE collected |
| --- | --- | ---: | ---: | ---: | ---: |
| Locked | Original | 0x10 | 4823 | 0x10 | 98% |
| Locked | By pack ID | 0x20 | 6190 | 0x00 | 100% |
| Available | Either | 0x20 | 6190 | 0x00 | 100% |

Run the ARM check with the stock draw code. It builds the global
shop list twice from the same profile. It sets the selected slot,
tier and seed each time, leaving the rebuilt counter untouched.
It calls the linked draw, card delivery, writeback and completion
functions with heap, clock and icon handling intercepted. The final
RNG state is 0x2CD60A1E in every draw. At two misses the fifth card
comes from the missing pool. With a missing common the fourth card
can change the counter first, so the table is specific to this setup.

```sh
python tools/check_shop_repeat.py build/eur
# Enable SHOP_SAVE_COUNTERS_BY_PACK only.
ninja mod
python tools/check_shop_repeat.py build/eur/mod --by-pack
```

**Windows melonDS 1.1.** Keep pack 5 locked. To reproduce the two
draws, temporarily set `SHOP_PACK_6_TIER` to 2 in
[shop_draw.c](../../src/ov010/shop_draw.c). In `ShopDraw_FillBooster`
insert this assignment just before the loop over `SHOP_DRAW_CARDS`.

```c
if (list->rows[row].pack == 6) {
    list->seed = 1;
}
```

```sh
# Both controls on, SHOP_SAVE_COUNTERS_BY_PACK set to FALSE.
ninja mod
python tools/check_shop_repeat.py build/eur/mod --melonds C:/tools/melonDS.exe
# Set SHOP_SAVE_COUNTERS_BY_PACK to TRUE and keep both controls.
ninja mod
python tools/check_shop_repeat.py build/eur/mod --by-pack --melonds C:/tools/melonDS.exe
# Remove the seed assignment, restore tier 0 and set the counter option to FALSE.
ninja sha1 mod
```

Each run buys one 150 DP booster, restarts on the resulting save
and buys a second one. The balance falls from 500 to 350 to 200 DP.
Pack 32 keeps 0xA8. On the second boot, dismiss the new pack list
notice. The menu publishes generation 4, profile 0. Checkout writes
generation 5, profile 1. Both keep story 1. The verifier compares
all copy counts and checks the profile with the linked ARM loader
after each purchase. The save records quantities. Only the ARM draw
check reads the five CIDs in order.

## Change when a booster gets a Card List

Set `CARD_LIST_MIN_PERCENT` to 79 instead of 80 in
[menu_unlocks.c](../../src/ov018/menu_unlocks.c). Choose a whole
percent from 1 to 100. This changes when packs 1 through 59 unlock
their lists. [Shop availability](#unlock-pack-6-earlier-in-the-shop)
and [prices](#discount-a-booster-as-the-collection-grows) are separate.

For RISE OF DESTINY, 42 of 53 different cards give 79% and 43 give 81%.
[ShopList_UpdateCompletion](../../src/ov010/shop_list.c) rounds down
and writes byte 2 of each [pack row](#pack-records-and-the-rotating-slot).
The main menu reads that saved byte without recounting the collection.

```sh
ninja sha1 shift-setup shift-menu
python tools/check_menu_unlocks.py build/eur build/eur/shift-setup build/eur/shift-menu
python tools/check_melonds_menu_save.py C:/tools/melonDS.exe build/eur --card-list 80
# Set CARD_LIST_MIN_PERCENT to 79.
ninja mod
python tools/check_menu_unlocks.py build/eur/mod --card-list 79
python tools/check_melonds_menu_save.py C:/tools/melonDS.exe build/eur/mod --card-list 79
# Restore 80.
ninja sha1 mod
```

The two melonDS runs use an isolated English save with pack 6 available
and its percentage set to 79. Both keep the same card collection. With
80 the structure deck notice appears alone. With 79 the Card List notice
comes first. The new profile has bit 5 set at +0x23A8 and a stamp for
event 212. The pack row, collection and story stay unchanged. The only
changed byte in overlay 18 is the comparison at 0x0215B674.

For a zero-based pack index `i`, the menu tests flag `i` and sets it
through [Save_SetEventFlag](../../src/main/save.c), which requests
event `207 + i`. The caller queues notice 16 once for any number of new
lists, then notice 26 to save. The same rows produce neither on a
repeat visit. Raising the threshold does not revoke a list. Pack 60
and the structure decks do not qualify.

Bit 14 of the word at profile +0x2444 can also request notice 16.
The caller clears this bit even if no list changes. The ARM check
exercises this path separately. It runs the relevant parts of menu
initialization with prepared registers and a fixed date, skipping
unrelated reward checks.

## Move a card out of an unlocked list

Open **Duelist Menu → Card List**. The menu uses the saved completion
percentage to unlock each pack. Once unlocked, the list counts acquired
cards against the current pack table. That means a pack edit can change
the displayed percentage before the shop rewrites the saved percentage.

To move Harpie Girl from RISE OF DESTINY (6) to SOUL OF THE DUELIST (5),
start with the original build and export the [pack CSV](cards.md#edit-pack-slots-and-card-passwords).
Keep your previous configure options for restoration.

```sh
ninja sha1
python tools/card_prop.py export --table pack extract/eur_pac/Data_arc_pac/bin2/card_pack.bin ../packs.csv
python tools/configure.py eur --card-packs ../packs.csv
ninja pac-sha1
python tools/check_card_list.py build/eur
```

Set [`CARD_LIST_MIN_PERCENT`](../../src/ov018/menu_unlocks.c) to 79 so the
same profile unlocks RISE. Change only `pack_0` from 6 to 5 at internal
ID 1636. The CSV row becomes

```csv
1636,0x181F,0,0,0,5,0,0
```

```sh
ninja mod pac
python tools/check_card_list.py build/eur/mod --minimum 79
python tools/check_card_list.py build/eur/mod --minimum 79 --moved-rom build/eur/pac/yugioh2011_eur.nds
```

Add `--melonds C:/tools/melonDS.exe` to each check on Windows to see
the English menu in melonDS 1.1. Run the first check before editing.
The [test](../../tools/check_card_list.py) stages one copy of each of
the first 42 RISE cards in internal ID order after skipping Harpie Girl
and Woodborg Inpachi. All three profiles retain 79% in the shop row and
42 cards under All Cards.

| Minimum | Pack table | RISE in Card List | First card on screen |
| --- | --- | --- | --- |
| 80% | Original | Hidden | — |
| 79% | Original | 42/53 (79%) | Harpie Girl |
| 79% | Edited | 42/52 (80%) | Woodborg Inpachi |

Both first cards are unowned. The pack list shows their names and card
backs. Moving one card changes the shop pool too. This test checks the
list, leaving purchases and the next shop update outside its scope.

In the original European build, overlay 8 at `0x0216AD10` builds the
selector. It tests event flag `pack - 1` for packs 1 through 59, calls
`Card_ListPackCards` and counts `Card_WasAcquired` results. Each 16-byte
row at context +0x9C holds the pack ID, completion in thousandths,
acquired count and total. RISE goes from 792 to 807. The row count at
+0x470 includes All Cards. The ARM check also enables pack 32 as a
control and intercepts temporary allocation and release.

The separate builder at `0x02154570` writes card IDs and copy counts at
context +0xDA00 before display sorting. Pack 0 uses acquisition flags.
Specific packs include missing cards. Calling the builder directly also
checks the destination pack, even when its menu row is locked.

Restore `pack_0` to 6 and the minimum to 80. Run `ninja sha1 mod pac-sha1`,
restore your configure options and run `ninja sha1 pac-sha1`.

## Discount a booster as the collection grows

In [shop_list.c](../../src/ov010/shop_list.c), set `SHOP_PACK_6_PRICE`
to 100 and `SHOP_PACK_6_MIN_PERCENT` to 9. Leave both tier overrides
at zero. RISE OF DESTINY costs 150 DP until the player has acquired
five different cards from its pool of 53. The shop rounds down to a
whole percent. Four cards give 7%, five give 9% and six give 11%.
Extra copies of the same card do not increase the percentage.

The threshold accepts 0 to 100. Zero applies the chosen price at any
coverage. The check runs on the newly computed percentage when the
shop builds the rows and after it charges the current order. A discount
earned by that order applies to later purchases. The conditional price
adds 28 bytes to `ShopList_UpdateCompletion` and uses the existing save
format.

```sh
# Start with price 150 and minimum 0.
python tools/check_shop_list.py build/eur
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur --split --reopen-price 150
# Set price 100 and minimum 9.
ninja mod
python tools/check_shop_list.py build/eur/mod --price 100 --min-percent 9
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --split --reopen-price 100
# Restore price 150 and minimum 0.
ninja sha1 mod
```

Buy [one booster from each box and Dragon's Roar](#set-different-rarities-for-two-boxes).
Start the game again with the same save. Choose Continue, Duelist Menu
and Get Cards. Both boxes refill from 49 to 50. Dragon's Roar stays
sold out, the cart is empty and the player still has 700 DP. Select
the first booster from each box and pay with X.

| Second purchase | Original | Edited |
| --- | ---: | ---: |
| RISE OF DESTINY | 150 DP | 100 DP |
| Synchro Awaken!! | 150 DP | 150 DP |
| Cart | 300 DP | 250 DP |
| Saved balance | 400 DP | 450 DP |

The [melonDS check](../../tools/check_melonds_purchase.py) starts a
second emulator process. It checks the unit prices and cart, opens both
boosters and verifies 49 remain in each box. The save advances from
generation 3 to 4, with profile 0 and story 1. Both story slots and the
previous profile stay intact. The linked ARM loader reads this pair.
The verifier counts ten additional copies, including duplicates, and
checks coverage against the whole collection. The deck selection byte
at +0x2815 returns to 1 while stock at +0x3326 stays zero.

## Set separate discounts for two boosters

In [shop_list.c](../../src/ov010/shop_list.c), each pack has its own
price and minimum collection percentage. The shop counts acquired
cards in that pack, rounds down to a whole percent and applies the
price at or above the minimum. Below it, the price returns to 150 DP.
Zero makes the new price immediate. The compiler checks that the price
fits in the unsigned 16-bit field and the percentage is within 0–100.
The example uses prices that fit the shop display.

| Setting | Original | Example |
| --- | ---: | ---: |
| `SHOP_PACK_6_PRICE` | 150 | 100 |
| `SHOP_PACK_6_MIN_PERCENT` | 0 | 12 |
| `SHOP_PACK_32_PRICE` | 150 | 100 |
| `SHOP_PACK_32_MIN_PERCENT` | 0 | 10 |

Buy one RISE OF DESTINY booster, one Synchro Awaken!! booster and
Dragon's Roar. The first order costs 2,300 DP. Restart with the same
save and buy one booster from each box again.

| Box | Acquired after the first order | Minimum | Second price |
| --- | --- | ---: | ---: |
| RISE OF DESTINY (6) | 5/53 (9%) | 12% | 150 DP |
| Synchro Awaken!! (32) | 5/50 or 6/50 (10% or 12%) | 10% | 100 DP |

The deck and Synchro share card ID 4088. Drawing it in the booster
gives two copies but counts only once. Either draw unlocks the discount.
The second order costs 250 DP and leaves 450 DP.

```sh
ninja mod
python tools/check_shop_list.py build/eur/mod --price 100 --min-percent 12 --price32 100 --min-percent32 10
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --split --reopen-price 150 --reopen-price32 100
# Restore both prices to 150 and both minimums to zero.
ninja sha1 mod
```

The ARM check crosses each threshold separately and tests both together.
It checks both row prices and saved percentages, the cart total, an
exact balance and a balance one DP short. The English melonDS route
checks both unit prices because swapping the discounts would give the
same total. Both overrides together add 56 bytes to
`ShopList_UpdateCompletion` in the mod build.

## Reprice a booster after a pack edit

Moving an acquired card out of a pack can remove a collection discount
even though the player still owns the card. The shop recalculates
coverage from the current pack table when it builds the rows. The
percentage in the existing save can be out of date.

Try the [9% discount](#discount-a-booster-as-the-collection-grows) with
the [Harpie Girl edit](#move-a-card-out-of-an-unlocked-list). Leave the
Card List threshold at 80. Start with the original build and a fresh CSV.

```sh
ninja sha1
python tools/card_prop.py export --table pack extract/eur_pac/Data_arc_pac/bin2/card_pack.bin ../packs.csv
# In shop_list.c set SHOP_PACK_6_PRICE to 100 and SHOP_PACK_6_MIN_PERCENT to 9.
# In the CSV change only pack_0 for internal ID 1636 from 6 to 5.
python tools/configure.py eur --card-packs ../packs.csv
ninja mod pac
python tools/check_shop_reprice.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
# Restore price 150, minimum 0 and pack_0 = 6.
ninja sha1 mod pac-sha1
# Restore any previous configure options.
python tools/configure.py eur
ninja sha1
```

The [check](../../tools/check_shop_reprice.py) uses the same prepared
English save twice. RISE is already open and its profile row at +0x2278
stores 9% in byte 2. The collection contains one copy each of internal
IDs 634, 1635, 1636, 1638 and 1641.

| Harpie Girl belongs to | Saved before opening | RISE in Get Cards | One booster | Balance after purchase |
| --- | ---: | ---: | ---: | ---: |
| RISE OF DESTINY (6) | 9% | 5/53 (9%) | 100 DP | 400 DP |
| SOUL OF THE DUELIST (5) | 9% | 4/52 (7%) | 150 DP | 350 DP |

Both ROMs use the same price rule. Only one byte of `card_pack.bin`
changes. The ARM check runs the row builder with allocation and icon
drawing intercepted. It checks the percentage in memory and keeps
Synchro Awaken!! at 0% and 150 DP. In melonDS, Continue saves the old
9% before entering the shop. Get Cards shows the new percentage and
charges the corresponding price. The purchase saves coverage again
after adding the five drawn cards. The ARM loader checks that value
against the resulting collection, including duplicate draws. The
percentage after purchase varies with the draw.

## Move the shop price label

In [shop_dp.c](../../src/ov010/shop_dp.c), set `SHOP_UNIT_PRICE_X_OFFSET`
to `(-4)`. This moves the selected item's price and DP suffix four
pixels left. It applies to the price row for all items. To change
what the player pays, [edit the row price](#change-the-price-of-rise-of-destiny).

```sh
python tools/check_shop_list.py build/eur --single-price 150 --price-offset 0
# Set SHOP_UNIT_PRICE_X_OFFSET to (-4).
ninja mod
python tools/check_shop_list.py build/eur/mod --single-price 150 --price-offset -4
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --price-offset -4
# Restore the offset to 0.
ninja sha1 mod
```

`ShopList_DrawDP` draws on the lower screen. The unit price has a DP
suffix and shares y=5 with the balance, which has no suffix. The cart
has a suffix at y=172. The following x positions are sprite origins.

| Sprite | Original | Edited |
| --- | ---: | ---: |
| Price suffix | 88 | 84 |
| Last price digit | 74 | 70 |
| Last balance digit | 220 | 220 |
| Last cart digit | 86 | 86 |

The ARM check intercepts heap allocation and reads the sprite queue
before transfer. It covers prices of 150 and 10,000 DP, a zero cart,
the selected total and the balance display cap of 9,999,999. The cap
only affects drawing. In melonDS the [single booster route](#change-the-price-of-rise-of-destiny)
checks the shifted 150 DP label, the fixed 500 DP balance and 150 DP
cart, then verifies five cards and 350 DP on ARM reload. Larger offsets
can overlap adjacent artwork.

## Move large cart totals

In [shop_dp.c](../../src/ov010/shop_dp.c), set `SHOP_LARGE_TOTAL_X_OFFSET`
to `(-4)` and leave `SHOP_UNIT_PRICE_X_OFFSET` at zero. This moves the
digits and DP suffix four pixels left for any cart worth at least
1,000 DP, including a single expensive item. The balance and selected
item price keep their original positions.

```sh
python tools/check_shop_list.py build/eur --total-offset 0
# Set SHOP_LARGE_TOTAL_X_OFFSET to (-4).
ninja mod
python tools/check_shop_list.py build/eur/mod --total-offset -4
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --deck-price 2000 --boosters 2 --total-offset -4
# Restore the offset to 0.
ninja sha1 mod
```

The ARM check inspects the sprite queue at 999 and 1,000 DP and at
the display cap. It then runs the three drawing calls in the original
shop routine together. The cart suffix moves from x=100 to 96 and the
last digit from x=86 to 82. The mixed order costs 2,300 DP. Checkout
rejects 2,299 DP and accepts 2,300 DP.

In melonDS, select two RISE OF DESTINY boosters. The 150 and 300 DP
totals stay in place. Add Dragon's Roar at 2,000 DP. The check reads
the four digits of 2,300 four pixels to the left, then verifies an empty
cart and 48 boosters left. Reloading the save in ARM confirms 700 of
the original 3,000 DP remain.

## Check a five-digit booster price

In [shop_list.c](../../src/ov010/shop_list.c), set `SHOP_PACK_6_PRICE`
to 9999, then 10000. Leave both collection thresholds at zero and
pack 32 at 150. Run these commands for each price, substituting 10000
in both checks for the second build.

```sh
ninja mod
python tools/check_shop_list.py build/eur/mod --single-price 9999
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --price 9999
# After both trials, restore SHOP_PACK_6_PRICE to 150.
ninja sha1 mod
```

The ARM check builds the rows with pack 5 locked, verifies pack 32
and selects one RISE OF DESTINY booster. The X handler rejects a
balance one DP short and accepts the exact price. It stops before
confirmation. The [single purchase](#change-the-price-of-rise-of-destiny)
in melonDS starts with 10,000 DP for these two prices.

| Label and cart | Rejected on ARM | Accepted on ARM | Balance in the shop and on ARM reload |
| ---: | ---: | ---: | ---: |
| 9,999 | 9,998 | 9,999 | 1 |
| 10,000 | 9,999 | 10,000 | 0 |

In the original overlay 10, calls at 0x0214F758, 0x0214F788 and
0x0214F7A8 pass the balance, row price and cart total to 0x0214DD6C.
Digits extend left by 11 pixels each. The fifth digit starts at x=30
for the price and x=42 for the total. Check the full amounts since
the last three digits of 10,000 alone would read 000. The row stores
an unsigned 16-bit price. This example tests the transition to five
digits with one booster. It leaves the balance limit unchanged.

## Change the price of RISE OF DESTINY

In [shop_list.c](../../src/ov010/shop_list.c), change `SHOP_PACK_6_PRICE`
from 150 to 100. This override runs after the original shop has built
its rows and before the icons appear. It changes the price by pack ID.
It does not unlock the pack. Keep the [shop threshold](#unlock-pack-6-earlier-in-the-shop)
at 50 for this example.

```sh
python tools/check_shop_list.py build/eur
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur
# Set SHOP_PACK_6_PRICE to 100.
ninja mod
python tools/check_shop_list.py build/eur/mod --price 100
python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --price 100
# Restore 150.
ninja sha1 mod
```

In melonDS, continue with 500 DP, packs 1–4 and 6 unlocked and 5
locked. Open Duelist Menu, choose Get Cards and move right four times.
Check the title RISE OF DESTINY, press A to open the box and A again
to select one booster. The label and cart both read 150 DP on the
original and 100 DP on the edit. Press **X** to buy the booster.
The game saves before showing the opening animation. Press A to open
the booster, then B after the five cards appear to return to the shop.
The cart resets to zero. The remaining balance is 350 DP on the
original and 400 DP on the edit.

The [purchase check](../../tools/check_melonds_purchase.py) runs this
route with an isolated English save in Windows melonDS 1.1. Continue
publishes directory generation 2 with profile 0 and story 1. The
purchase publishes generation 3 with profile 1 and the same story.
The test checks both profile checksums and keeps both story slots
byte-identical. It reloads the emulator's save through the linked ARM
`Save_Load` with cartridge I/O intercepted. This checks the selected
copies without a second emulator boot.

The starting collection is empty. Verify the five copies against
slot 0 of [card_pack.bin](cards.md#card_packbin-record) in the tested
ROM. The card IDs vary. Repeated cards count toward the five copies
but only once toward the percentage at profile +0x227A. Five distinct
cards out of 53 give 9%. The pack's new marker at +0x227B clears.

In the original overlay 10, the X path at 0x0215003C branches to
0x0214FD24. The call at 0x0214FD28 enters the purchase routine. The booster loop at 0x021553FC calls `Card_AddCopies`
and `Card_SetFlag4`. The store at 0x02155764 updates profile +0x28
from the cart total. The game refreshes coverage and pack state,
then calls `Save_CommitProfile` at 0x02155798.

The [ARM test](../../tools/check_shop_list.py) runs the linked builder
at 0x0214DE78 in overlay 10 with a fixed date, a temporary card buffer
and an intercepted icon draw. It checks that pack 6 is absent at 49,
then appears in row five or six at 50 depending on variable 0x4E40.
Other boosters stay at 150 DP and the structure deck stays at 2,000 DP.
Selecting boosters 1 and 50 exercises both selection words. The edited
total is 200 DP, or 2,200 DP with the deck. The button path at
0x0214FCFC rejects an empty cart and a balance one DP short. It accepts
the exact total. This ARM check stops before the purchase call.

The [rows](../../include/ov010/shop_list.h) start at work +0x30.
The builder compacts available boosters in ascending ID order, then
appends the structure deck. `ShopList_UpdateCompletion` counts acquired
cards and writes the percentage to profile +0x2264 + 4 × (ID − 1) + 2.
Deck rows have −1 instead of a percentage. `ShopList_UpdateTotal`
checks all 81 slots, including unused ones, and writes work +0x10A8.
Keep the row order intact. The original [purchase writeback](#save-booster-counters-by-pack-id)
tests a mask bit by position before it indexes a profile record by ID.

## Unlock pack 6 earlier in the shop

Change `SHOP_PACK_6_MINIMUM` in [shop_packs.c](../../src/ov001/shop_packs.c)
from 50 to 49. This changes the shop and the notice on Continue. Keep
the [story pickup threshold](rpg_ws.md#unlock-pack-6-earlier-in-story-pickups)
at 50. Both read `STAT_REMAINDER`, the total at profile +0x2A4 minus the
three results at +0x2AC, +0x2AE and +0x2B0.

```sh
python tools/check_shop_packs.py build/eur
python tools/check_melonds_menu_save.py C:/tools/melonDS.exe build/eur --pack6 50
# Lower SHOP_PACK_6_MINIMUM to 49.
ninja mod
python tools/check_shop_packs.py build/eur/mod --pack6 49
python tools/check_story_pack.py build/eur/mod --pack6 50
python tools/check_melonds_menu_save.py C:/tools/melonDS.exe build/eur/mod --pack6 49
```

The [ARM check](../../tools/check_shop_packs.py) fixes the date and
runs the linked event writer. It covers the boundaries for packs 6,
10 and 14, including a total of 50 with one deduction. It runs the
menu caller at 0x0215B4CC in overlay 18 and the shop caller at
0x0214DE78 in overlay 10 through the second mask at work +0x10AC.
Each caller uses its own overlay image at the same address.

The [melonDS check](../../tools/check_melonds_menu_save.py) uses a
temporary English save with stat 1 at 49. Packs 32–34 are already
registered. A structure deck remains available to trigger the profile
write in both runs. The test checks the notices, profile checksum,
directory generation and unchanged story data.

| Observation | Minimum 50 | Minimum 49 |
| --- | --- | --- |
| New pack notice | Absent | Before the structure deck notice |
| Structure deck notice | Present | Present |
| Pack 6 record at +0x2278 | `00 00 00 00` | `04 00 00 01` |
| Event 132 at +0x2C58 | Empty | Stamped |

This confirms registration and the saved notification state. The
test stops before a purchase. Restore the threshold to 50 and run
`ninja sha1 mod` after testing.

### Pack records and the rotating slot

`ShopPack_AddAvailable` adds bits to a three-word mask. For packs
1–60 it requests event 126 plus the pack number, except for the
unconditional packs 1–4 and 32–34. Mode zero also checks collection
completion for pack 60. Each four-byte profile row starts at
`0x2264 + 4 * (pack - 1)`. The first registration changes byte 0
from 0 to 4. It sets byte 3 to 1 for packs above 4 except 28–30.
Later calls to `ShopPack_AdvanceState` take 4 to 3 and 3 to 2.
Registration alone leaves a nonzero state unchanged.

The last 21 slots use a separate list of profile flags. The game
skips rows in state 1. Negative entries have no flag requirement.
With candidates available, a zero previous choice at +0x3324 or
a counter of at least 10 at +0x3325 triggers a new draw seeded by
`gGameState` +0x38. Otherwise the previous choice is reused.
For one-based choice `k`, the game writes +0x2815, sets bit
`59 + k` and requests event `185 + k`. The first choice shares
event 186 with pack 60. The low byte at +0x2814 becomes 1 even
when there are no candidates.

## New Game EX story reset

The [title replay](../shift.md#new-game-ex) watches all writes to both
synthetic save sections. Opening the prompt clears bit 3 at profile
+0x32E5 even on cancellation. Confirming Yes reaches 0x0217CFB4 in
overlay 31 after the fade. It copies `data/crs01.ws` and its terminator
from 0x02187FC8 to story +0x04 in seven byte pairs, odd byte first.
The remaining 18 bytes of the path field survive.

| Section | Offset | Effect of the reset |
| --- | --- | --- |
| Story | 0x24–0xC3 | Clear all 80 signed variables |
| Story | 0xC4–0x127 | Clear flags 10000–10799, then set 10200 at +0xDD bit 0 |
| Story | 0x128–0x163 | Keep flags 10800–11279, including the EX unlock bit |
| Profile | 0x28A5–0x28AB | Clear flags 20200–20249, preserving the top six bits of the last byte |

The predicate at 0x0217CFAC returns zero for all 80 variables and
1,280 story flags. The caller separately skips IDs from 10800 onward
in the flag loop. The [test](../../tools/check_title_ex.py) checks all
931 calls to [Save_SetVariable](../../src/main/save_variables.c), the
945 writes including the path, and both resulting buffers. The card
collection and the first 200 profile flags survive. These observations
end in RAM before any backup commit or checksum update.

## New Game profile fields

During [New Game](../shift.md#home-region), overlay 13 writes the home
region index to the 16-bit field at offset 0x2C in the in-memory profile.
Index zero denotes an unspecified region. The other indices depend on
the country. The ARM test stops before writing this choice to backup memory.

[Gender selection](../shift.md#gender-selection-and-name-entry) stores
its choice in the separate setup buffer at 0x02154104 + 0x2C. The region
at `gSaveProfile + 0x2C` survives. At 0x0214EA58, overlay 13 reads two
five-bit indices from bits 0–4 and 10–14 of the appearance word at
profile offset 0x54. The [color readers](../code_progress.md#duelist-colors)
`Duelist_GetFacePartColor` and `Duelist_GetThirdPartColor` return 0x4210
for index zero. Otherwise they read halfword number `13 * choice + index - 1`
from [gFacePartColors and gThirdPartColors](../../src/main/duelist_tables.c)
at 0x0209B6BA and 0x0209B6EE respectively.
The results go to profile offsets 0x58 and 0x5A. The CPU test supplies
indices 0, 1 and 13. [Save_InitProfileBytes](../../src/main/save.c)
fills offsets 0x5C through 0x78 inclusive with 6 for choice 0 or 0x44
for choice 1.

At [appearance confirmation](../shift.md#appearance-and-confirmation)
the New Game route copies the edited name to +0x0D and writes the packed
appearance at +0x54. Overlay 13 expands the following fields at 0x02151A3C
and packs them again at 0x021519B8. The four five-bit parts and the
two-bit part default to 1 when read as zero. Gender and country come
from the setup buffer instead.

| Bits at +0x54 | Source when packing |
| --- | --- |
| 0–4, 5–9, 10–14, 15–19 | First four bytes at 0x021D42B0, in order |
| 20 | Gender at 0x02154130 |
| 21–26 | Country index at 0x02154134 |
| 28–29 | Fifth byte at 0x021D42B0 |

The packer leaves bits 27 and 30–31 clear. The CPU test compares the
whole word after the fade and again after cleanup. It checks RAM only.

## Directory and files

| Offset | Contents |
| ---: | --- |
| 0x000 | `FAT_` |
| 0x004 | Last block (bits 0-9), last slot (10-19), generation (20-23), copy selectors for profile, histories A and B and story (24-27), profile present (28) |
| 0x008 | 241 four-byte `SaveEntry` records |
| 0x3CC | CRC32 over [0, 0x3CC) |
| 0x400 | One 16-bit link per block, followed by two more bytes included in the checksum |
| 0x5E4 | CRC32 over [0x400, 0x5E4) |

A free entry reads as 0xFFFFFFFF. The other entries have the following fields.

| Bits | Meaning |
| --- | --- |
| 0-5 | File kind |
| 6 | Checksum width, 1 for CRC32 and 0 for CRC16 |
| 7-14 | File id |
| 15-23 | First block |
| 24-31 | Number of payload bytes in the last payload block |

Both directories refer to the same 241 blocks of 128 bytes at 0x0C80-0x84FF.
Block `i` starts at `0xC80 + i * 0x80`. A link with bit 15 clear gives the
next block. 0xFFFF means free. A final link of 0xFFFE leaves the checksum at
the end of the last payload block. A link of `0x8000 + i` puts the checksum
at the end of a separate block `i`. `Save_ReadEntryData` checks only the payload
bytes. The reflected CRC32 uses polynomial 0xEDB88320, an initial value of all
ones and a final complement. The CRC16 call passes 0x01020304 to `GetCRC16`.

Kinds 0, 1 and 2 hold decks, [limit lists](cards.md#forbidden-and-limited-lists)
and downloads. Kinds 1, 3, 4 and 5 also have ordered lists of directory indices.
`Save_RepairDirectory` (0x0202d4d4) removes invalid entries, unreferenced links
and duplicate or missing indices. It recovers orphaned records of kind 3 and
discards orphans of kinds 1, 4 and 5. Kinds 3 and 4 remain open.

### Replay records

Kind 5 holds duel replays. The [save prompt](../shift.md#duel-cleanup-and-return-to-setup)
passes the log to `Save_WriteList5`. The [list](../shift.md#replay-list-in-overlay-46)
uses `Save_GetList5EntrySize` (0x0202F680) to allocate each buffer.
The corresponding kind 4 routine at 0x0202F508 also returns the
payload length. Both call `Save_GetListEntrySize` and return zero at
the end of the list. Overlay 17 at 0x0214CA9C passes the result to
`Save_WriteList4` as its byte count. Overlay 40 at 0x0214E44C uses it
for allocation.

The list check keeps the six 3,832-byte managed records and writes
seven separate test records for phase 19. The following three sizes
exercise the boundary where the checksum moves to another block.

| Payload bytes | Blocks charged | Payload requests after four full blocks | Final 128-byte checksum read |
| ---: | ---: | --- | --- |
| 636 | 5 | 124 bytes from block 5 | Block 5 |
| 637 | 6 | 125 bytes from block 5 | Block 6 |
| 640 | 6 | 128 bytes from block 5, zero bytes from block 6 | Block 6 |

Block numbers in the table start at one within each record. With
640 bytes the last link is 0xFFFE and the tail size is zero.
`Save_ReadEntryData` still calls `Save_ReadBackup` for that tail. The
test counts the request and treats it as a successful no-op. It
checks every subsequent byte and transfer. Hardware behavior for
a zero-length request remains unverified.

The other four payloads have 760, 764, 884 and 900 bytes. Each link
checks 186 reads from the manager cartridge and 50 from phase 19.
An empty list in phase 17 makes no reads. These synthetic records
test storage and display. Their contents do not represent playable
duels.

When [starting playback](../shift.md#starting-a-replay-from-the-list),
overlay 46 rounds the payload size up to a multiple of four. The
three test copies are 637 → 640, 640 → 640 and 900 → 900 bytes.
For the first one, filling the three padding bytes in the allocated
buffer with 0x69 makes all three visible in the log. The stored
length stays 637. The padding comes from RAM outside the payload.

#### Decks and actions in a replay

The [overlay 3 check](../shift.md#recording-and-reading-replay-decks)
uses offsets from the **start of the record**, including its length
word. The list detail routine at 0x0214F308 instead adds four to the
record pointer before reading fields. Integers are little-endian.

| Offset | Size | Contents |
| --- | ---: | --- |
| 0x000 | 4 | Length written by `DuelSetup_Update` after the duel |
| 0x004 | 4 | Offset to the first action, relative to this word |
| 0x008 | 4 | Bytes from game state +0xF58 and +0xF88, then the halfword at +0x12AA |
| 0x00C | 4 | Original duel mode |
| 0x010 | 0xEC | Four languages and four 58-byte player names from setup +0xF8 |
| 0x0FC | 0x76 | Two languages and two 58-byte team names from setup +0x314 |
| 0x174 | 0xA4 | Setup +0x38C through +0x42F |
| 0x218 | 8 | Initial seed and player selector, each a word |
| 0x220 | 4 | Initial LP of players 0 and 1, each an unsigned halfword |
| 0x224 | 16 | Month, day, hour and minute, each a word |
| 0x234 | 4 | Zero-based turn at cleanup |
| 0x238 | 8 | Four unsigned 16-bit lengths, one per deck slot |
| 0x240 | Variable | [Packed decks](#packed-decks) in slot order, with no gaps between them |

If the lengths sum to *n*, the word at +0x004 is 0x23F + *n*.
The first action therefore starts at +0x243 + *n*. Three zero
bytes separate the packed decks from the actions, even when the
first action is unaligned. For lengths 93, 108, 105 and 108 the
first action is at +0x3E1. Two two-byte phase changes bring the
length to 997 bytes. The two-player example uses just the first
two lengths and reaches 784 bytes. The list rounds the 997-byte
copy to 1,000 bytes in memory.

The list counts nonzero lengths. With at most two it shows the
second player for a zero word at +0x21C and the first otherwise.
With more than two it shows the second team for an even value and
the first for an odd value. These selectors use the stored header,
independently of the names inside the compressed decks.

In the two-player [surrender example](../shift.md#first-replay-actions-and-the-end-of-the-log),
the first action is at +0x30C and the length is 782. The game writes
`11 12` for player 0 or `91 12` for player 1. Playback consumes the
surrender but leaves action 18 at the cursor. The reader can continue
past the recorded length if a malformed stream prompts another request.
A parser should bound each action by both the entry size and the stored
length. Exclude the heap padding added by the list copy.

The [five-turn recording](../shift.md#five-turns-and-the-duel-clock)
uses the same two decks. It ends at 883 bytes with a zero-based turn of
4 and 51 actions in 103 bytes. Each tagged action has the player's
index in bit 7 of the first byte. The end marker here is always 0x12.

| Action | Count | Bytes per action | Payload in this recording |
| ---: | ---: | ---: | --- |
| 8 | 42 | 2 | Zero declines inspection |
| 7 | 4 | 2 | Slot 5 ends the turn |
| 16 | 1 | 1 | Extra Turns at the start of turn 2 |
| 1 | 2 | 4 | Request 11, then the little-endian position 0x0116 or 0x0117 for index 4 in hand |
| 17 | 1 | 1 | Surrender |
| 18 | 1 | 1 | End marker |

The [list controls](../shift.md#recorded-list-choices) produce the
following separate sequence for player 0. For player 1 only the tag
bytes change. Indices are zero-based, ranks start at one.

| Bytes | Result in request mode 9 |
| --- | --- |
| `09 03` | Row 3 is selected and has rank 1. |
| `0A 03 0B 07 0C 05` | Rows 3, 7 and 5 have ranks 1, 2 and 3. Action 12 closes the list. |
| `06` | The selection count is zero. |
| `0D 1E 15` | The answer is the little-endian CID 0x151E. |

#### Field returns in a replay

The [return editor](../../tools/replay_returns.py) takes one unpacked
entry including its length word. It walks the stream from the
[deck boundary](#decks-and-actions-in-a-replay) to the end marker.
A byte sequence inside a deck, another action or trailing list padding
is never an edit location. Offsets are relative to the entry start.
An invalid length, unknown record width or missing end marker stops
the edit. Outputs are new files. The tool does not update a save slot.

| Offset within action | Meaning |
| --- | --- |
| 0 | Tag `04` written by the field dispatcher at 0x0219DC4C |
| 1 | Action 3 requests the hand and 4 requests the deck |
| 2–3 | Little-endian position. Bit 0 selects the side, bits 1–5 the zone and bits 6–15 the subindex. |

The editor limits changes to direct field slots (zone 0–10, subindex
zero). Use `--side 0` or `--side 1` to change the addressed side.
Other type 4 actions and indirect positions remain opaque. The
editor cannot tell which card occupies a slot, or whether the rest
of the replay will still make sense after an edit.

`--list-actions` prints each action's offset and bytes, including
the end marker. `--insert-before` accepts only these boundaries.
It adds four to the length word, shifts the suffix including any
padding and leaves the deck lengths and first action offset intact.
The new length must stay below `0xEFC`. List allocation and checksums
belong to the save writer.

The [two-turn example](../shift.md#return-laquari-before-the-second-summon)
inserts `04 03 05 00` or `04 04 05 00` at `0x337` for side 1, zone 2.
Changing the side to 0 targets an empty slot and playback stalls before
surrender. A valid action boundary alone cannot guarantee playback.

In the [worked example](../shift.md#edit-a-recorded-field-return),
`04 03 0A 00` requests a hand return from side 0, zone 5. The reader
at 0x0219E684 ignores this record in request mode 0. In mode 1
it takes the side from the position even when player 1 requests
playback. Changing the position to `0B 00` selects the empty slot on
side 1. This consumes four bytes and increments the action count
without queuing a transfer. Directly requesting an empty slot during
recording writes nothing. Playback leaves the end marker at the cursor.

#### Publishing a replay deletion

The [deletion cases](../shift.md#replay-deletion-and-return-to-the-duel)
start with `Save_CommitStory` so that a fresh `Save_Load` can validate
the profile, story and both directory copies. Each case uses a new
cartridge. The addresses below are offsets for these fixtures.

| Action | Transfers | Latest directory | Records | Free blocks |
| --- | ---: | --- | ---: | ---: |
| Delete the last of seven in phase 19 | 9 | Copy 1, generation 9 | 6 | 154 |
| Delete the first of six in the manager | 0 | Copy 1, generation 7 | 6 | 10 |
| Decline the pending save | 199 reads | Copy 1, generation 7 | 6 | 10 |
| Accept the pending save | 40 | Copy 0, generation 8 | 6 | 10 |

Each publication probes the signature with a four-byte read. The
direct case writes four blocks of list metadata at 0x3100, updates
the checksum at +508 and writes three dirty directory ranges.
In save mode 1 the deletion only changes RAM. Returning to the duel
puts the save in mode 2. B runs `Save_Reload`, which keeps the live
story and restores the original six records. A calls `Save_WriteList5`
from 0x02148224 in overlay 3. It writes 30 blocks at 0x7300 and
their checksum, then four list blocks at 0x8200 and their checksum,
then three directory ranges. The first five records retain tag 3.
The new last record has tag 0.

A fresh reader loads profile 1 and story 1 in all five checks
(after the direct deletion and before and after each pending
decision). It checks the repaired list, each payload and tag,
the byte beyond each buffer and the absence of repair writes.

On [timer expiry](../shift.md#replay-timer-expiry), overlay 43 calls
`Save_Reload` in mode 1 before returning to setup. The retry clears
bit 16 of the request, leaving 0x1E05 (type 5, 30 blocks). It resets
the save mode to zero and sets `gSaveRetry` only during `Save_Load`.
The 199 reads skip the story. Even if the list already removed the
first entry in RAM, the retry restores all six with ten free blocks.
All seven cartridges remain byte-identical. Fresh loads select
generation 7 and recover the original records and tags.

## Profile

The in-memory `SYS_` copy starts at 0x0212406c. See
[`SaveProfile`](../../include/save.h) for the known fields.

| Offset | Use |
| ---: | --- |
| 0x0022–0x0026 | Five [evaluation weights](../code_progress.md#duel-profile-weights-and-status-reads) initialized to 20. [EvalPlayer](evalplayer.md) adjusts all five together if the new values stay in 5–40. |
| 0x0028 | [Duel Points](#duel-points-across-saves-and-retries), a four-byte balance initialized to 1,500 |
| 0x00EC, 0x01C8 | Two `NamedDeck` records selected by mode |
| 0x0906, 0x116F | [Collection counts and per-card flags](cards.md#collection-and-text-lookups) |
| 0x23B4 | List flags, including bit 2 set by the collection check |
| 0x23F4 | Bit 0 selects a saved limit list |
| 0x2438 | Language in bits 8-10 and Japanese furigana in bit 14 |
| 0x2444 | Bit 0 records reaching the collection threshold in overlay 18 |
| 0x28B0 | [Memory boards cleared](rpg_ws.md#place-the-surrender-card-and-save-the-next-board), a halfword capped at 9,999. Reaching 100 sets bit 2 at +0xE0 and requests event 344. |
| 0x28B2, 0x28B4 | Pending memory board selector (0xFFFF when consumed) and three prize CIDs, all halfwords |
| 0x28BA, 0x28CC | Nine tile kinds and nine packed states. Each state halfword stores the tile state in the low byte and the pair mark in the high byte. |
| 0x29B4, 0x29CC | Two 20-entry histories, each followed by a word of base-three results |
| 0x2AC2 | Ten-entry history |
| 0x2ACC | 665 three-byte `EventStamp` values |
| 0x3299, 0x329A | Limit list index and tag |
| 0x3334 | CRC32 |

[Main menu initialization](../shift.md#main-menu-initialization) counts
acquired cards at 0x0214D404 using [flag bit 0](cards.md#collection-and-text-lookups).
Of 4,305 nonempty BYYP records, 13 explicit CIDs and 72 tokens are
excluded. The integer percentage reaches 90 at 3,798 of 4,220 eligible
cards. At 3,797 the two bits above remain clear. Crossing the threshold
sets both bits and queues IDs 7, 15 and 26 with other reward checks
disabled. An existing bit 0 at +0x2444 suppresses the award.

The [overlay 18 dialog test](../shift.md#main-menu-input-and-exits)
checks text IDs 0xC98, 0xC8D and 0x2E for these three notifications.
Only the last one calls `Save_CommitProfile`. The harness intercepts the
call and checks that the pending flag clears when the dialog closes.
It does not write to the cartridge.

`SaveEvent_GetDay` and `SaveEvent_GetOrder` read a stamp as a 14-bit day number
from 2000 and a 10-bit order in bits 14-23. `Save_InitProfile` sets the order
to 0x3FF for unused entries. These short histories are separate from the two
`HIST` sections on the cartridge.

### Starter decks and collection

The [starter deck check](cards.md#change-a-starter-card) compares the
two named decks in the first profile at +0xEC and +0x1C8 with their YDC files. The
packed counts start at +0x906, with even internal IDs in the low nibble.
The 4,306 flag bytes start at +0x116F. The 62 distinct starter cards in
the English test have flags 0x09 (acquired and new).

### Change starting Duel Points

Set `SAVE_INITIAL_DP` in [save.c](../../src/main/save.c) to an integer
from 0 to 9,999,999. The original amount is 1,500. This sets the balance
at profile initialization, including a reset. The
[replacement balance](#set-dp-after-a-corrupt-profile-notice) follows
this value by default. A valid profile supplies its own balance. A
[retry](#duel-points-across-saves-and-retries) keeps the live balance.
The edit leaves transaction limits, prices and rewards alone.

Build the original first. Keep that ROM for the comparison.

```sh
ninja sha1
python tools/check_story_save.py build/eur
# Change SAVE_INITIAL_DP to 5000.
ninja mod
python tools/check_story_save.py build/eur/mod --initial-dp 5000
python tools/check_deck_index.py build/eur/mod
python tools/check_melonds_new_game.py C:/tools/melonDS.exe build/eur build/eur/mod
# Restore SAVE_INITIAL_DP to 1500.
ninja sha1 mod
```

The ARM test starts with both directories erased and a sentinel in the
balance field. It runs `Save_Load`, `Save_Reset` and `Save_InitProfile`,
commits the story and reloads it. It skips starter deck setup, limit
selection and the call at 0x02010134 during reset. The separate deck
check follows the actual return address from `Save_InitStarterDecks`.
With zero DP the return moves two bytes earlier.

The [Windows melonDS 1.1 test](../../tools/check_melonds_new_game.py)
uses three temporary directories. New Game creates English profiles
with GBR, no region, the first avatar and the name `a`. The test reads
the four digits on the main menu and checks the first directory,
profile copy, name, CRC and saved DP. The original shows 1,500 and the
edit shows 5,000. Continue in the edited ROM with the original profile
still shows 1,500 and leaves the entire 64 KiB save unchanged. The
screen check covers this pair of amounts. Use `--initial-dp` in the
ARM test for other amounts.

### Set DP after a corrupt profile notice

In [save.c](../../src/main/save.c), leave `SAVE_INITIAL_DP` at 1500
and change `SAVE_RECOVERY_DP` from `SAVE_INITIAL_DP` to 5000 after
building the original ROM. Valid amounts range from 0 to 9,999,999.
This applies when a valid directory lists a profile and both copies
fail the startup check. The game still deletes the
damaged save. This changes the balance of the replacement profile
without recovering lost progress.

[Startup](../../src/main/game_startup.c) calls `Save_IsProfileCorrupt`
before `Save_Load`. The [notice](../../src/main/save_notice.c) rewrites
the signature and clears the directory tags. The mod remembers the
failed probe in RAM across repeated profile resets. The first successful
directory write with a profile clears that flag. Restarting before
saving also loses it. An empty cartridge or a signature error alone
does not set it.

```sh
ninja sha1
python tools/check_profile_recovery.py build/eur
# Set SAVE_RECOVERY_DP to 5000.
ninja mod
python tools/check_profile_recovery.py build/eur/mod --recovery-dp 5000 --melonds C:/tools/melonDS.exe
# Restore SAVE_RECOVERY_DP to SAVE_INITIAL_DP.
ninja sha1 mod
```

The [check](../../tools/check_profile_recovery.py) creates its own
64 KiB cartridge with two generations. It flips a checksum bit in
each selected profile and leaves both directories intact.
A separate blank cartridge starts with 1,500 DP in both builds.

| Damaged profiles | Original DP | Edited DP |
| --- | ---: | ---: |
| Neither | 1,410 | 1,410 |
| Newest only | 1,510 | 1,510 |
| Both, then New Game | 1,500 | 5,000 |
| Another reset after saving | 1,500 | 1,500 |

The ARM test runs the probe, loading, saving and retry logic with
simulated cartridge transfers. It calls the two notice writes directly
and skips display, starter deck and limit setup. The Windows melonDS
1.1 check uses only the two damaged copies. It waits for the English
deletion confirmation, starts New Game and checks the menu and first
saved profile. Omit `--melonds` for ARM alone.

### Duel Points across saves and retries

Run the [save check](../../tools/check_story_save.py) with Unicorn.

```sh
python tools/check_story_save.py build/eur build/eur/shift-ov031 build/eur/shift-handoff
```

After checking the [initial balance](#change-starting-duel-points),
the test starts a separate cartridge with a fixed 1,500 DP, independent
of the edited default. Starting with an empty directory, it
dispatches [0x601](rpg_ws.md#card-and-dp-rewards) in overlay 31, calls
`Save_CommitStory`, then loads the result twice. Each normal load supplies
the starting balance for the next operation.

| Change | Stored DP | Profile, story and directory copy |
| ---: | ---: | ---: |
| +10 | 1,510 | 1 |
| −100 | 1,410 | 0 |
| +9,999,999 | 9,999,999 | 1 |
| −9,999,999 | 0 | 0 |

**Observed in all 19 builds.** The writer reads four bytes at offset
zero, then writes the profile, story and directory in that order. The
test checks every transfer, the section tags, the profile and story
CRC32 values and the entire 64 KiB image. Starting at the second commit,
a separate load uses the new data with the previous directory bytes.
All three snapshots still select the previous profile and story. This
models an interruption between complete transfers.

Both load paths read the two directories and the selected profile.
With mode 1, `Save_Reload` switches to mode 0 and sets `gSaveRetry` for
the call to `Save_Load`. The test supplies 789 DP and 3,333 at profile
+0xD6. Those values survive the retry while the halfword at +0xD4
comes from the saved copy. The retry skips the story read. A direct
`Save_Load` in mode 0 restores the saved DP, both halfwords and the
story marker at +0x24. Neither path writes to the backup.

The test uses a memory buffer for the cartridge and supplies successful
locks, readiness, ticks and heap allocations. It skips milestone,
deck and limit list updates and reports the card tables as loaded.
It does not simulate a partial device write or run a playable scene.
The test caught nine injected faults per build in the base,
`shift-ov031` and `shift-handoff` builds. Four changed a byte in the
written sections or the other profile. One changed the transfer order.
Four replaced the normal balance, retry balance, retry halfword or
story marker after loading.

### Automatic save after the credits

The [credits check](rpg_ws.md#credits-and-the-return-to-the-title)
starts with an empty directory on a 64 KiB memory cartridge. The
ending loads the panel from `Common.pac`, requests GAME entry 46 in
the profile language and installs the VBlank callback at 0x0217D8C8.
The check calls it once per update from the panel's appearance through
the title request. It checks the 64-tick color cycle at 0x05000424
against the starting RGB555 value 0x28C0.

The panel moves from offset 120 to zero in steps of four. At zero,
the call at 0x0217E314 runs [Save_CommitStory](../../src/main/save.c)
once. The card tables and GAME files load again for the commit.
The linked code writes the profile at 0xB838, story at 0xFB2C and
directory at 0x680. The check compares all three sections, the two
payload CRCs and every other cartridge byte. It then clears the
story in RAM and runs a normal `Save_Load`.

All 1,196 story bytes return, including the path `data/dae05.ws`,
flags 0x2960 and 0x27E0 and variable 13 set to 51. Profile events
296 and 318 retain their order. Flags 0x2711 and 0x2730 stay clear
in this fixture. The test supplies the date, cartridge transfers,
lock calls, readiness and ticks. It does not open a player's save.

#### Ending and Continue in melonDS

On Windows run the [ending test](../../tools/check_melonds_credits.py)
with standalone melonDS 1.1, Pillow and Unicorn 2.1.4.

```powershell
python tools/check_melonds_credits.py C:\tools\melonDS.exe build/eur build/eur/shift-ov031 build/eur/shift-handoff
```

The test creates a signed English save in a temporary directory on a
private desktop. By default it starts at `data/pit01.ws` and supplies flags
0x2959–0x295F and 0x271F–0x2725. It checks that 0x2960 and 0x27E0
are clear before boot. The emulator runs the unedited script.

To start at `std04` and compare the original and edited maps, run

```powershell
python tools/check_melonds_credits.py C:\tools\melonDS.exe build/eur build/eur/shift-ov031 build/eur/shift-handoff --map-changes
```

This option sets only 0x2959 in the range 0x2959–0x2960 and keeps
0x271F–0x2725 set. Each build runs twice with separate saves. The
second run applies [four background and four actor path edits](rpg_ws.md#six-map-changes-and-four-background-edits)
to a temporary ROM copy. The rebuilt script PAC has the same size
and replaces the original at its existing offset.

**Why the rider matters.** Leaving the model index at zero gives two
black screens in `std04`. The call at 0x9320 supplies actor 4 and a
model name to command 0x303. Overlay 31 calls 0x0216CE84 in the
handler at 0x021637C0. For this actor the branch at 0x0216D154 takes
the profile path through overlay 28 at 0x02152408. Profile byte
+0x2E indexes the pointer table at 0x02158704. It is also the first
of the seven [equipped part IDs](race.md#change-life-by-equipment).
A separate replay
checks the argument to 0x02151B98 for indices 0, 1 and 2. They give
a null pointer, `DwA.nsbmd` and `DwA2.nsbmd`, respectively. Changing
the name in the script alone left the screens black. Setting the
byte to 1 in the prepared save makes the rider visible with the
original script.

**Checking the route.** The test follows
`std04 → dae05 → sta01 → std03 → pit01 → std03 → pit01`
without loading another save. It identifies the rider in a 12 × 16
area of the lower screen and checks the first 44 rows for the later
views. The time caption distinguishes the first `dae05` view from a
blank frame. For each view it compares the upper left 40 × 80 pixels of
the top screen to the background decoded from `RPG2D.pac`. The two
`std03` visits share a camera angle. The two pit visits use different
angles. The opening `std04` background stays the same in both runs.
These regions identify the views and backgrounds. The separate
[VM check](rpg_ws.md#six-map-changes-and-four-background-edits)
verifies individual model and animation bindings.
Removing a view, changing a lower screen checksum or substituting
another background broke the sequence in captured frames. The check
also rejected a changed time caption and single-pixel changes at
three positions in each reference area.

After Continue the test dismisses any remaining unlock notices and
selects Story. For Misaki's final portrait it waits for each complete
page before pressing A. Advancing while the last character is still
printing can skip the full caption between samples. The test stops
sending keys during the credits. The test compares both logos and at least two
different pages in order against complete 256 × 192 RGB555 images
decoded from the ROM. It samples pages 01–07 because the later pages
scroll. It checks the outline of the saving notice while its color
changes, then selects Continue on the title screen with New Game EX
available. The field background and Toru's name confirm arrival in
`dae05`.

Replaying sampled frames with skipped or repeated notices still
reached the final check. Removing the last caption, second logo,
save notice, second Continue screen or Toru frame failed the check.
Changing one color component at three positions in each of six
reference images also failed the full-screen comparison.

The linked save reader opens the emulator's 64 KiB output. Generation 3
selects profile 1 and story 0. Generation 4 keeps story 0 and selects
profile 0 after the menu unlocks. The loaded story points to `dae05`,
with 0x2959–0x2960 and 0x27E0 set, variable 13 at 51 and 0x2711
and 0x2730 clear. The longer route also checks the saved rider
model. Both runs begin from prepared saves. Reaching `std04` by
playing the preceding duels remains open.

### Card exchange and directory publication

Run the [exchange replay](../../tools/check_exchange_return.py) with
Unicorn. The [save check](../../tools/check_exchange_save.py) starts
with a blank 64 KiB cartridge and calls `Save_CommitStory` once before
the offer. That writes copy 1 with the original collection, variable
48 set to 123 and flags 0x272E and 0x2730 set to one. The 123 is
a test value to detect a missed write. The [walk up to Helio](rpg_ws.md#opening-the-trade-menu)
reaches the menu with variable 48 still zero. The menu,
[reward](rpg_ws.md#card-exchange-and-scene-cleanup) and save run on
the same CPU with the same cartridge.

```sh
python tools/check_exchange_return.py build/eur build/eur/shift-handoff
```

**Finding the prompt.** The script returns at 0x19 without writing.
From player position (−61440, 0, 98304) in raw field units, hold
Right for 43 field ticks and Down for 27. Release for one tick and
press A. The player at (42347, 1023, 164670) is within the 0xF000
interaction radius of actor 5 at (86016, 0, 159744). In overlay 31,
0x0216EF40 selects a target. The player record at +0x134 holds
0xC8 + 5. The code at 0x02169744 consumes the request at +0x138
and reads slot 12 at 0x021BCB78 + 12 × 4. The call at 0x021697F4
starts action (0x48EF, 5, 1). The replay supplies buttons through
KEYINPUT and observes the slot read and action arguments.

Command 0x886 at script offset 0x1C77 opens the choice. B returns
at 0x33DA with the story, cards and cartridge intact. Press A again
after releasing B, then confirm with A when the menu reaches phase 4.
Command 0x800 at 0x1A20 calls the [actor save handler](#story-actors-and-variable-1).
The call at 0x02164530 reaches `Save_CommitStory`. Commands 0x980
and 0x882 follow. The replay checks system message 635 in the selected
language and dismisses it with A.

**Publication.** After a four-byte read at zero the writer makes three
transfers. The check compares the section tags, both data CRCs and
the entire cartridge, taking a snapshot after each complete write.
Only the cartridge image passes to a separate load replay.

| Last write to copy 0 | Offset | Size | What a normal load reads |
| --- | ---: | ---: | --- |
| Profile | 0x8500 | 0x3338 | Copy 1 of both sections |
| Story | 0xF680 | 0x4AC | Copy 1 of both sections |
| Directory | 0x80 | 0x600 | Copy 0 of both sections |

After publication, a retry reads the new collection and keeps the
supplied story variable 48 at 321. A normal load restores the full
saved story, including 20 positions and angles, variable 1 set to one
and variable 48 cleared. Both trade flags clear on a grant and stay
set for the empty German list. All four loads compare the entire
collection and leave the cartridge unchanged.

Across 19 links, each of the four walks covers a refusal, a confirmed
save, two interrupted loads, a retry and a normal load. The writer
runs the linked milestone update. The reader runs the allocator,
deck and limit checks with the card tables loaded. Each case keeps
the current language through the profile read. The checks cover
interruptions between transfers. Partial device writes remain untested.

The base, `shift-ov031` and `shift-handoff` checks each rejected ten
injected faults. Four changed loaded cards, three changed the story,
one replaced variable 48 on retry and two substituted the published
image for an earlier snapshot.

### Restarting car02 after a trade

After the normal load the replay requests overlays 31 and 28 directly
on the reader's CPU. It runs the field callback through map setup and
the first script dispatch. Both this path and the initial return from
the exchange call [the restore routine](#story-actors-and-variable-1)
at 0x0216AFBC from 0x0216BCE8. The call at 0x0216B33C belongs to a
map change. On the first visit variable 1 is zero and the routine
leaves the player at the exchange return point.

| Loaded case | Player before restoration | Actor 2 angle before restoration | Flags 0x272E and 0x2730 |
| --- | --- | ---: | --- |
| Card granted | (0, 0, 0) | 0xC000 | Both clear |
| Empty offer list | (−61440, 0, 98304) | 0 | Both set |

Both cases restore the player to (42347, 1023, 164670) with angle
17520. The test compares all 20 positions and angles with the saved
story, the second copy of the player position and seven model
transforms on actors 0 and 2 through 7. Two writes clear variable 1.
The rest of the story stays intact. At tick 20, slot 3 reads variable
48 once and returns without adding a card or opening a caption.
A reaches actor 5 without walking. B closes the prompt without a
cartridge transfer.

All four restarts pass on 19 links. On the base, `shift-ov031` and
`shift-handoff`, ten further faults per link tested the restore checks.
These changed the player position, actor 2 angle, last record, model
position or matrix, player position copy, either of two story variables
or the entry gate, or skipped one of the two clears in emulated RAM.

#### Continue in melonDS

On Windows with standalone melonDS 1.1, Pillow and Unicorn, run

```sh
python tools/check_exchange_return.py build/eur build/eur/shift-handoff build/eur/shift-ov031 --melonds path/to/melonDS.exe
```

The [emulator check](../../tools/check_melonds_exchange.py) takes the
stock English case. It calls `Save_WriteSignature` on a copy before
booting. With the first 16 bytes still erased, `Save_InitBackup`
invalidates the section tags and the title offers New Game only.
The emulator, ROM and save use a temporary directory on a private
desktop. The check matches RGB rectangles before sending each button.
Wait for the selected story icon and the 5D's Story title together.
The icon alone can appear during the menu's automatic save.

Continue opens three unlock notices. After dismissing them, select
5D's Story. The check waits for the radar, presses A without moving,
declines the save with B, opens it again and confirms. After the
Data saved message it checks both directory headers and runs
`Save_Load` on the resulting 64 KiB image.

| Generation | Directory | Profile | Story |
| --- | ---: | ---: | ---: |
| 2, input to melonDS | 0 | 0 | 0 |
| 3, menu update | 1 | 1 | 0 |
| 4, field save | 0 | 0 | 1 |

The reader selects profile 0 and story 1. The entire collection and
all 0x4AC story bytes match the original field save. Other profile
fields change during play. Six negative checks on the base build
rejected an unchanged cartridge, two incorrect directory fields, a
bad story CRC and two changes with valid CRCs (cards and angle).

#### Trading with Helio in melonDS

To trade, save, restart the emulator and save again, run

```sh
python tools/check_exchange_entry.py build/eur build/eur/shift-handoff build/eur/shift-ov031 --melonds path/to/melonDS.exe
```

The [entry check](rpg_ws.md#opening-the-trade-menu) walks to Helio in
Unicorn and calls the field save handler at 0x021644D8 directly. The
English input has a controlled collection, empty decks, 0x27E0 and
0x2730 set and no pending card or return flag. The emulator uses the
original dialogue. After Continue, the notices and the story menu,
press A at the radar. Check the highlight on Talk, Duel and Trade
before choosing the third row.

Acknowledge Helio's question and offer the first card, Hydro Pressure
Cannon (index 3421). Confirm Exit Card Selection, wait for the reward
message and dismiss Helio's reply. Walk right and down to actor 5 and
confirm the save. The reward can vary with timing.

After Data saved, the check reads the resulting 64 KiB image with the
linked `Save_Load` in Unicorn. The two directories follow the same
sequence as above. In profile 0 the offered count drops from five to
four and exactly one other count increases by one. The check verifies
the acquisition flags and allows only the picture bit to be set on
other cards. Story 1 names `data/car02.ws`. Variables 1 and 0x27E0
are set while 48, 0x272E and 0x2730 are clear.

The second boot uses those same 64 KiB without signing them again.
Continue goes to the menu without repeating the three notices.
Select the story icon. Walking time can change the player's position
slightly, so the check compares the upper part of the radar and
locates the pink marker near actor 5. Decline the save with B and
check that the marker returns to the same pixel. Press A to open
the prompt again and confirm.

The second field save publishes generation 5 in directory 1. The
reader selects profile 1 and story 0. The generation 4 directory and
both sections it selects remain intact. All 6,459 collection bytes
and 0x4AC story bytes match the first field save. There is no second
payment or reward. This still starts with a prepared collection and
both menu flags set.

Replaying a captured pair of saves through the reader on the base,
`shift-handoff` and `shift-ov031` builds rejected nine faults per link.
They included a missing second save, a wrong generation, changes to
each of the three older sections, a bad story checksum and changes to
the payment, a story flag and the player angle with valid checksums.

### Story actors and variable 1

The [save prompt replay](rpg_ws.md#purchases-and-the-save-prompt)
checks three exits from the linked choice menu. Confirming the first
option with A enters the 0x800 handler through the VM. Tapping the
second option twice or pressing B leaves both the story and backup
unchanged. The call at 0x021665CC
reaches 0x021644D8 in overlay 31. Before calling `Save_CommitStory`
at 0x02164530, the handler calls `Story_SaveActorPositions` (0x02164ED0) with argument 1.
Other callers pass 2 or 3. Preserve the mode when editing the
[copy loops](../../src/ov031/story_commands.c).

| Source in each 0x3F4-byte actor at 0x021BD348 | Destination in `gStorySave` for actor i (0–19) |
| --- | --- |
| +0x00, +0x04, +0x08, three position words | +0x390 + 12 × i |
| +0x0C, one angle halfword | +0x480 + 2 × i |

The copy sets variable 1 at +0x26 to one. The writer includes that
value in the story CRC and writes the profile, story and directory.
The call at 0x02164558 then clears variable 1 in RAM. The test
compares the entire emulated cartridge, clears the live story and
runs `Save_Load`. The loaded bytes include the original one at +0x26.

**Restoration.** The test calls [`Story_RestoreActorModels`](../../src/ov031/story_restore.c)
(0x0216AFBC) separately after loading.
Its two callers are at 0x0216B33C and 0x0216BCE8. A nonzero variable 1
enables `Story_LoadActorPositions` (0x02164F40) to copy the 20 positions
and angles back. Both the
helper and its caller clear the variable. The caller also copies the
position to +0x24 of each model referenced at actor +0x98. Overlay 28
at 0x0215162C drops the low four angle bits before looking up sine
and cosine for the Y rotation at model +0x30. Finally actor 0 gets
a second copy of its position at +0x100.

Four synthetic model buffers on actors 0, 1, 2 and 19 exercise the
four quarter turns. The other model pointers are null. A second call
with variable 1 clear leaves a changed coordinate intact. The replay
uses the same in-memory cartridge as the [direct save test](#duel-points-across-saves-and-retries)
and skips scene, card and text setup and cleanup. It does not render
models or run a complete scene transition.

**Negative checks.** On the base, `shift-ov031` and `shift-handoff`
links the test rejected three independent script changes in `bik01`.
They saved on cancellation, changed 0x800 to 0x801 or requested a
save in place of the first wait after paying. It also rejected 13
single ARM instruction omissions per link covering dispatch, capture,
commit, variable updates, actor restoration and model updates.

### Set a fixed direction when resuming bik01

In [story_restore.c](../../src/ov031/story_restore.c), change
`BIK01_RESUME_FACING` from -1 to 1 to face sideways when resuming
at the fortune counter. The default -1 keeps the saved angle. Values
0, 1, 2 and 3 set actor 0 to 0x0000, 0x4000, 0x8000 and 0xC000.
This replaces all 16 bits, including the four ignored by the model.
The compiler rejects values below -1 or above 3.

```sh
ninja sha1
python tools/check_story_facing.py build/eur
# Set BIK01_RESUME_FACING to 1.
ninja mod
python tools/check_story_facing.py build/eur/mod --bik01-facing 1
python tools/check_story_save_menu.py build/eur/mod --script bik01 --player-turn 1
```

The save menu fixture starts at angle zero. The
[fixed direction check](../../tools/check_story_facing.py) starts at
0xC00F to distinguish an absolute direction from an added quarter turn.
Use the matching `--bik01-facing` value for other directions. Restore
-1 and run `ninja sha1 mod` after testing.

**Scope.** The C rule requires both restore mode 1 and the exact
saved path `data/bik01.ws`. It applies anywhere on that map. Read
variable 1 before calling `Story_LoadActorPositions`, which clears it.
The field save handler at 0x021644D8 passes 1. Five activity handlers
pass 2 and the call at 0x0217D7F8 passes 3. These values describe
restoration and are independent of the requested activity number.
The check calls the capture helper directly for modes 2 and 3.
It also tests mode 1 with `data/bik02.ws` and a synthetic path
ending in `.ws.bak`. All four controls retain 0xC00F.

**Saving again.** The ARM replay calls the field save handler and
loads twice with a simulated cartridge. It skips scene and resource
work. The first restore changes only the live player angle and model
relative to the original behavior. The cartridge keeps the first angle
until the next save. Without intervening movement the second save
records 0x4000 at story +0x480. Loading again keeps that direction.
The check verifies both story copies, their checksums, all 20 actors
and the four attached model matrices.

The position at actor +0x100 is a movement target. The update at
0x0216E8AC compares it with the current position in the XZ plane and
can copy it back at the end of a step. Restoration initializes this
target from the player's position. The replay overwrites it before
the second save and verifies that capture still uses +0x00 through
+0x08. It does not run movement between the two saves.

**Visual check.** Repeat the [melonDS procedure below](#turn-the-player-on-resume)
with the fixed setting 1 and a zero-angle save. In melonDS 1.1 eight
of twelve player crops matched the sideways reference exactly and none
matched the original pose. Both story slots stayed unchanged during
each resume. The second manual save was checked in ARM only.

### Turn the player on resume

To rotate actor 0 by a quarter turn, add this line immediately after
`Story_LoadActorPositions();` in [story_restore.c](../../src/ov031/story_restore.c).

```c
    data_ov031_021bd348[0].angle += 0x4000;
```

The [actor](../../include/ov031/story_actor.h) holds a 16-bit angle.
Addition wraps at one full turn. This changes the live angle before
the model update. The stored angle in [SaveStory](../../include/save.h)
stays intact. A later manual save can capture the new direction.
The edit applies whenever the restore path sees a nonzero variable 1,
including other maps.

```sh
ninja mod
python tools/check_story_save_menu.py build/eur/mod --script bik01 --player-turn 1
```

The ARM test expects a rotated model for slot 0, unchanged positions
for all 20 actors and unchanged angles for the other 19. It checks
the entire simulated cartridge, skips scene setup and calls the
restore function again with variable 1 clear. Omitting `--player-turn 1`
must fail on the edit. Remove the line, run `ninja sha1 mod` and
repeat the command without that option.

**Visual check in Windows melonDS 1.1.** Use the English `bik01`
[fixture](../../tools/check_melonds_offer.py) with 100 DP. Select
Continue and Story, then stop before pressing Up. Compare the player
on the lower screen with two runs of the original build. Leave the
saved angle at zero for the first. For the second, write
`b"\x00\x40"` to `cart.story + 0x480` before `Save_CommitStory` in
the fixture. This gives a reference pose with a valid checksum.

With the edit and the zero-angle save, the player stood sideways.
Seven of twelve RGB crops at (109, 262, 147, 322) on the stacked
screens matched a frame of the quarter-turn reference exactly.
None matched the zero-angle control. Both story slots were unchanged
in all three runs. The title menu also saves profile data. The final
base and edited cartridges differed at 11 bytes in the first profile,
including its CRC.

## Packed decks

`Save_PackDeck` (0x0202e66c) sorts the main, extra and side cards together by
property index. The first word contains a type bit, a flag bit, a seven-bit
marker, a seven-bit count, the first 14-bit index and two special bits, in
that order from the low bit. Twenty bytes of name follow.

Each subsequent index is a delta. Bytes 250-255 add 250, 500, 750, 1000, 1250
or 1500 and continue the delta. A byte below 250 adds its value and finishes it.
For example, `FA 03` advances by 253. A trailing bitmap marks side cards, low
bit first, with trailing zero bytes omitted. The writer rounds lengths 125-127
up to 128. `Save_UnpackDeck` (0x0202e968) puts non-side Fusion and Synchro
cards in the extra deck.

The pairwise swaps can reorder a main and a side copy with the same
index. This affects the bitmap. The writer stores the last matching
zero-based position for the marker. For a nonzero marker the reader
returns the property index at the **previous** position.
A zero marker decodes as zero. The writer also reads the first index
when packing an empty deck. The [replay writer](#decks-and-actions-in-a-replay)
skips a slot whose main deck is empty.

## Downloads

`Save_WriteDownload` (0x020307a8) searches up to 190 slots by code (payload
+0x33) or by a 12-byte identity when the code is zero. Each 0x154-byte record
stores an id at +0, an eight-byte expiry at +4, the 0x140-byte payload at +0xC
and a tag at +0x14C. Modes 0 and 1 add 86,400 seconds to the current RTC time.
Mode 2 leaves the expiry unchanged and mode 3 sets it to the last second of
2099. Bit 31 of the word at payload +0x34 hides a record from normal listings.

### Limit downloaded duel results

To stop each counter at 99, change `DIALOG_DOWNLOAD_COUNT_LIMIT` from
255 to 99 in [duel_dialog.c](../../src/ov007/duel_dialog.c). This affects
the save dialog in overlay 7. The separate dialog in overlay 18 at
0x02156DDC still increments 99 to 100 and 254 to 255. Existing counts
above the new limit in overlay 7 stay intact. The three counters are
bytes, so keep the limit within 0–255.

```sh
ninja mod
python tools/check_download_results.py build/eur/mod --limit 99
```

The check supports the original limit and the example above. Each row
below starts from the previous row's saved state. The three numbers are
`Duelist.resultCounts` at payload offsets 0x5E through 0x60.

| Result in `gDuelSetup` | Original | Limit 99 |
| --- | --- | --- |
| Starting record | 98, 99, 254 | 98, 99, 254 |
| 1 | 99, 99, 254 | 99, 99, 254 |
| 2 | 99, 100, 254 | 99, 99, 254 |
| 3 | 99, 100, 255 | 99, 99, 254 |
| 1 | 100, 100, 255 | 99, 99, 254 |
| 3 | 100, 100, 255 | 99, 99, 254 |

Only the immediate operands of three comparisons change in overlay 7,
at 0x02154F10, 0x02154F24 and 0x02154F38 in the standard layout.
Restore 255 and check the original behavior again.

```sh
ninja sha1 mod
python tools/check_download_results.py build/eur/mod
```

#### Change only the main menu limit

The main menu in overlay 18 has its own save dialog. To change it
independently, leave overlay 7 at 255 and set
`DIALOG_DOWNLOAD_COUNT_LIMIT` in
[menu_dialog.c](../../src/ov018/menu_dialog.c) to 99.

```sh
ninja mod
python tools/check_download_results.py build/eur/mod --menu-limit 99
python tools/check_overlay18.py build/eur/mod
```

The same table now applies with the roles reversed. After five results,
the main menu reloads 99, 99, 254 and the duel dialog reloads
100, 100, 255. Only three comparisons change in overlay 18, at 0x02156F74,
0x02156F88 and 0x02156F9C in the standard layout. The main program
and overlay 7 stay byte-identical. The
[menu check](../shift.md#main-menu-input-and-exits) also runs the
notification queue and the save indicator without a real download.

Restore 255, run `ninja sha1 mod` and repeat the download check without
`--menu-limit`. For a link that moves only the main menu, use
`--menu-only` to skip overlay 7 and its duplicate-key cases.

#### How a list selection becomes a request

In overlay 7, the block at 0x02158D1C lists downloads including hidden
entries. With the control word at 0x02160A68 + 0x14 clear, it keeps
records whose `NamedDeck.unk_18` (payload +0x7C) is 0 for action 0x2001
or 1 for 0x2002. It compacts three arrays together, the payloads,
their save IDs and their original zero-based positions.

[`DuelistList_GetSelectedIndex`](../../src/ov007/duelist_list.c) returns
`firstRow + row` in mode 1 and `page * 5 + row` otherwise. It indexes
the filtered list. The confirmation branch at 0x02156DC0 uses the
position table at 0x02160E98 to recover the original position, adds
one and calls `Save_GetDownloadId` with hidden entries included.
It stores the ID plus one at `gDuelSetup.pendingDownload`
(`gGameState + 0x12E0`).

For example, seed IDs 0 and 189 with deck bytes 1 and 0 respectively.
Action 0x2001 leaves only ID 189. Visible row 0 maps to original
position 1, so the lookup for position 2 yields ID 189 and the dialog
receives request 190. Action 0x2002 keeps the first record instead.

#### Skip capped results in the main menu

The stock main menu writes the downloaded record even when the
counter is already at 255. This can overwrite a [different record
with the same code](#which-download-gets-updated). To avoid that
write, set `DIALOG_SKIP_CAPPED_RESULTS` to 1 in
[menu_dialog.c](../../src/ov018/menu_dialog.c). Leave both limits
at 255 and other download edits disabled for this comparison.

```sh
ninja mod
python tools/check_menu_results.py build/eur
python tools/check_menu_results.py build/eur/mod --skip-capped
```

| Selected counter before the result | Original main menu | With the edit |
| --- | --- | --- |
| 254 | Commit profile and write 255 | Commit profile and write 255 |
| 255 | Commit profile and rewrite the download | Commit profile only |

The [ARM replay](../../tools/check_menu_results.py) checks wins, losses
and draws. It reloads both records from a simulated cartridge. The
duplicate-code case still replaces the first record below the limit.
The overlay 7 dialog still writes at 255 in both builds.

The replay follows the [selected ID](#how-a-list-selection-becomes-a-request)
from overlay 7. It supplies the end of a mode 0 duel, including the
outcome and the request to return to the menu. The exit in overlay 3
calls 0x02143A34, which sets `gGameState.pendingSave`. The replay skips
the rest of settlement, resumes at the callback installation and runs
`Game_RunFrame` to check the request for overlays 7 and 18.

The test loads the overlays itself and intercepts frame services, text,
dialog drawing and sound. With no unlocks, the main menu queues notice
26. For ID 189 the request stays at 190 through eight opening updates.
Update 9 consumes it, and update 17 clears the save flag. Running the
queue check again yields no notice. A complete duel in the emulator
remains unverified.

Restore `DIALOG_SKIP_CAPPED_RESULTS` to 0 and run `ninja sha1 mod`.
Repeat the check on `build/eur/mod` without `--skip-capped`.

#### Change one card for the duel only

Set `DUELIST_LIST_SWAP_CARD` to 1 in
[duelist_selection.c](../../src/ov007/duelist_selection.c). The example
changes the first main-deck card from CID 8396 to 4096 for download
ID 189 in action 0x2001. It applies to opponent slot 1 after the
[deck transfer](../code_progress.md#duelist-transfers). The selection
must refer to an existing row and the main deck must contain 40–60
cards. A selection that keeps the current deck skips the edit.

```sh
ninja mod
python tools/check_download_deck.py build/eur/mod --swap-card
python tools/check_deck_index.py build/eur/mod
```

The [ARM check](../../tools/check_download_deck.py) puts the ROM's
`rpg024_8_narumi.ydc` into two synthetic records with distinct keys.
It filters out ID 0, selects ID 189 at visible row 0 and checks all
four deck buffers. Both the original and the edited decks pass the
linked `Deck_CheckLimits` with the September 2010 list. The example
changes one of 40 main cards and keeps all nine extra cards.

Overlay 7 continues from 0x02156E90 to 0x02156F48. For action 0x2001,
`DuelSetup_SetPlayer(0)` loads the profile deck (Uryu in this test)
and `DuelSetup_InitMode0` prepares a two-player duel. The test passes
the resulting 0x7E8 bytes of `gDuelSetup` to overlay 3 on a fresh CPU.
It runs the recording path, which packs the two active decks, and checks
the 0x338-byte copy from setup +0x460. The two inactive decks stay intact.
The [opening draw](../shift.md#opening-draw-and-clock-request) uses this
copy. Expected decks are used only for comparison.

| First to play | Seed (decimal) | Original opponent hand | Edited opponent hand |
| --- | ---: | --- | --- |
| Player | 84 | 8352, 4909, 8098, 5127, **8396** | 8352, **4096**, 8098, 4909, 8352 |
| Opponent | 82 | 4909, 8096, **8396**, 9139, 9139 | **4096**, 8096, 8352, 9139, 9139 |

The game sorts by internal card index before shuffling. Replacing
a single card can therefore change several draws with the same seed.
The player's five cards stay identical for each comparison. The check
compares both hands and the remaining piles across 28 updates per deal.
With the opponent first, the check continues through the automatic draw
and first hand action. The menu sets local and AI control to 0 and 1.
Overlay 5 evaluates the cards and overlay 3 records the order. The test
checks the recorded bytes, the field placement of the selected instance
and both remaining hands. It supplies neither the draw nor the choice.

| Seed 82 | Sixth card | First action (zero-based hand slot) |
| --- | --- | --- |
| Original | Hunting Instinct (6817) | Place Jurrac Protops (8096) from slot 1 |
| Edited | Cold Wave (5127) | Activate Fossil Dig (8352) from slot 2 |

Gyakutenno Megami (4096) stays in hand. The other changes to the draw
matter here. To isolate the [AI threshold](../shift.md#change-the-target-minimum),
keep the edited deck and compare the same six cards with two settings.
The rule in overlay 5 applies to Fossil Dig across opponents.

```sh
python tools/ai_priority.py --minimum 0x20A0 18 --write
ninja mod
python tools/check_download_deck.py build/eur/mod --swap-card --minimum 18
python tools/ai_priority.py --minimum 0x20A0 19 --write
ninja mod
python tools/check_download_deck.py build/eur/mod --swap-card --minimum 19
```

With 18 eligible targets, a minimum of 18 allows activation at update 85.
At 19 the AI rejects the spell twice and chooses Protops at update 137.
The check follows the rules reached in these deals through the first
placement and, for Fossil Dig, the search and shuffle. The save test
then supplies a result on the menu CPU. A fresh load finds the
incremented counter, the original CID 8396 and the unchanged profile deck.

Reset the minimum with
`python tools/ai_priority.py --minimum 0x20A0 0 --write` before
testing another preference.

Change `SWAP_DOWNLOAD_ID`, `SWAP_FROM_CID` and `SWAP_TO_CID` to adapt
the rule. Update the fixture, expected CID, hands and expected action as well. The game
does not run a new legality check at the point of substitution. The
39, 60 and 61 count probes exercise the size guard with synthetic
counts. Only the 40-card example goes through the legality check.
The check supplies menu state, seeds, first turns and a result. It runs
linked ARM blocks with simulated cartridge and file access, skips display
rendering and checks the first play only when the opponent starts.

The example grows the selection function by 124 bytes. To restore it, set
`DUELIST_LIST_SWAP_CARD` back to 0 and verify the original deck.

```sh
ninja sha1 mod
python tools/check_download_deck.py build/eur/mod
```

#### Give one downloaded opponent an extra priority card

Set `DUELIST_LIST_SWAP_CARD` to 1 for the [edited hand above](#change-one-card-for-the-duel-only)
and restore the Fossil Dig minimum to zero. First leave
`DUEL_AI_DOWNLOAD_PRIORITY` at 0 in
[duel_ai_priority_card.c](../../src/ov005/duel_ai_priority_card.c).

```sh
ninja mod
python tools/check_download_deck.py build/eur/mod --swap-card
```

Set `DUEL_AI_DOWNLOAD_PRIORITY` to 1, keeping the same deck and seed.

```sh
ninja mod
python tools/check_download_deck.py build/eur/mod --swap-card --download-priority
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 6
```

Both versions activate Fossil Dig. The local player passes the response
window. The AI sees the same 18 card instances in the same order and
chooses a row on update 117. The game records that row, moves the card
into hand and shuffles the remaining 33 cards by update 126.

| Extra priority | Row (from zero) | Instance | Sixth card |
| --- | ---: | ---: | --- |
| Off | 7 | 49 | Jurrac Ptera (8238) |
| On | 1 | 65 | Jurrac Stauriko (8398) |

The option adds `PRIORITY_DOWNLOAD_CID` to the cards accepted by
`DuelAI_IsPriorityCard` when the action is 0x2001 and the pending
request equals `PRIORITY_DOWNLOAD_ID + 1`. It can affect other decisions
that use this predicate in the same duel. Ptera retains priority, so a
different list order can still put it first. The shared
[extra list](../shift.md#change-the-extra-priority-list) stays unchanged.
The story control still takes Ptera. Direct checks cover the preceding
ID, no pending request and action 0x2002.

The edit adds 32 bytes to the priority unit and exercises
[six calls across it](../dsd_fixes.md#download-priority-in-overlay-5).
Restore both switches to 0 and run `ninja sha1 mod`, then repeat
`python tools/check_download_deck.py build/eur/mod` without flags.

#### Hide marked opponents

Set `SAVE_HIDE_MARKED_OPPONENTS` to 1 in [save.c](../../src/main/save.c)
to exclude downloads with bit 31 of `Duelist.appearance` set in actions
0x2001 and 0x2002. The same bit selects NPC portraits. This edit
changes the list, leaving the stored records and direct ID reads intact.

```sh
ninja mod
python tools/check_download_visibility.py build/eur/mod --hide-marked
```

Overlay 7 passes true for `includeHidden`. The edit checks the action
at `gDuelSetup + 0x7B0` once per operation. It applies the same rule to
`Save_ListDownloads`, `Save_CountDownloads` and `Save_GetDownloadId`.
The original position table now counts only unmarked entries, before
the deck filter runs. Changing just the list would make the confirmation
resolve a different ID. The three functions and shared helper together
grow by 52 bytes.

The [ARM check](../../tools/check_download_visibility.py) seeds IDs 0,
4 and 189 with different codes. Only ID 0 is marked. The deck filter
bytes are 0, 1 and 0 respectively.

| Action | Original IDs | Edited IDs | Edited request for the first row |
| --- | --- | --- | --- |
| 0x2001 | 0, 189 | 189 | 190 |
| 0x2002 | 4 | 4 | 5 |

The check supplies a duel result for the first row of 0x2001. After
reloading the simulated cartridge, only ID 189 gains a result with
the edit, compared with ID 0 originally. With all three marked, both
edited lists are empty. In that case the test skips confirmation.
It also checks two other uses of the same functions.

- Action 0x2003 still lists all three for a four-player duel. The
  partner lookup reaches `DuelSetup_SetDuelist` with slot 2 and the
  marked ID 0 chosen in the profile. The check stops at the call.
- Overlay 25 already requests unmarked entries. Its list keeps IDs
  4 and 189 with their expiry dates. Selecting the second row stores
  0x80BD in the low halfword of the profile at +0x2440.

The check runs linked ARM blocks with supplied inputs and simulated
cartridge I/O. It does not navigate the menus or play a duel.
Restore the macro to 0 and check the original requests.

```sh
ninja sha1 mod
python tools/check_download_visibility.py build/eur/mod
```

#### Which download gets updated?

Both `DuelDialog_Update` and `MainMenuDialog_Update` commit the profile
and consume the one-based
`pendingDownload` request. They read the requested ID with
`Save_ReadDownload`. When writing the changed record,
[`Save_StoreDownload`](../../src/main/save.c) ignores its ID argument.
It passes the payload to `Save_WriteDownload` with tag zero, mode 2
and preservation of the old counters disabled.

The writer scans IDs in ascending order. **The first matching record
receives the entire payload, including the deck.** Its own tag and expiry
survive. For example, when the request reads ID 1, the writer can still
replace ID 0. Keep keys distinct when preparing test saves.

| Incoming key from ID 1 | ID 0 | Destination |
| --- | --- | --- |
| Code 20 | Code 10, same identity key | ID 1 |
| Code 20 | Code 20, different identity key | ID 0 |
| Code zero | Code zero, different identity key | ID 1 |
| Code zero | Code zero or 10, same identity key | ID 0 |

These fixtures use type 3 identities. Bits 11–12 of the first word
select the type. The comparator at 0x0205ADB0 compares the second word
for this type, even when the third words differ. The test deliberately
seeds duplicate keys through `Save_WriteFile`. The next check creates
mixed keys through the peer loop instead.

#### List one opponent first

To put code 10 at the top of the opponent tab, change
`DOWNLOAD_LIST_FIRST_CODE` from 0 to 10 in
[download_files.c](../../src/ov006/download_files.c). Keep the alias
settings at zero for this check.

```sh
ninja mod
python tools/check_download_order.py build/eur
python tools/check_download_order.py build/eur/mod --first-code 10
```

The edit runs after the game fills the table and attaches saved names.
It moves the first matching row to the front and preserves the relative
order of all other rows. A missing code leaves the list unchanged. The
edit skips an existing table, a pending row or a nonempty drawing queue.
Restore the setting to 0 and run `ninja sha1 mod` after testing.

The [ARM check](../../tools/check_download_order.py) supplies five
directory records with different lengths. Two Right inputs open the
opponent tab. It checks the rendered labels and supplies each selection
and confirmation result. The request dispatcher uses the file index at
row offset 0. The number in the filename at +4 and the opponent index
at +8 travel with it.

| Display order | Opponent codes | File indices | First filename |
| --- | --- | --- | --- |
| Original | 7, 8, 9, 10, 11 | 0, 1, 2, 3, 4 | `di0050` |
| Code 10 first | 10, 7, 8, 9, 11 | 3, 0, 1, 2, 4 | `di0053` |

For each position the check stops at the provider entry with the
expected file descriptor, length and destination. It also checks
cancellation, an unavailable provider, duplicate codes and a match in
the last of 32 rows. The in-memory save stays unchanged. The test
skips tab sounds and does not receive a network response.

#### Protect a saved opponent

Set `DOWNLOAD_PROTECT_CODE` in
[download_dialog.c](../../src/ov006/download_dialog.c) to a one-based
opponent code. The default is 0. For a saved row in the opponent tab
(status 1), accepting its replacement now takes the cancel path before
the file request. This leaves first downloads, other opponents and the
separate delete prompt alone.

To check code 10 after moving it to the front, first enable only
[the order edit](#list-one-opponent-first). Then enable protection too.

```sh
python tools/check_download_confirmation.py build/eur
ninja mod
python tools/check_download_confirmation.py build/eur/mod --first-code 10
# Now set DOWNLOAD_PROTECT_CODE to 10.
ninja mod
python tools/check_download_confirmation.py build/eur/mod --first-code 10 --protect-code 10
```

The [ARM replay](../../tools/check_download_confirmation.py) supplies
a directory, selects a row and presses A. Code 7 has the same saved
tag and stays in the list. For codes 10 and 11, stage 5 waits 32
updates before message 0x1199. Choice 1 cancels. An accepted request
runs stage 6 and opens message 0x119A. The replay intercepts sound and
message display, supplies the choice and returns a 0x160-byte file
with a synthetic completion event. It uses no live connection.

| Response | Expected result after loading the in-memory save again |
| --- | --- |
| Code 10 first, protection off | File 3 updates slot 3, even from position 0. All five records load at generation 7. |
| Code 10 first, protection on | No request for the saved row. Generation 6 and the entire save stay unchanged. |
| Code 11, either setting | File 4 updates slot 4 and preserves the counters. |
| Code 11 with a damaged signature | No write or refresh. The pending position survives. |

The delete check stops at stage 16 with no active connection.
Restore both settings to 0 and run `ninja sha1 mod`.

#### Show a temporary download alias

To show `Rival 10` in the list after refreshing code 10, set
`DOWNLOAD_LIST_ALIAS_CODE` to 10 in
[download_list.h](../../include/ov006/download_list.h). Leave
`DOWNLOAD_LIST_ALIAS_ON_DRAW` and the counter setting below at zero.
Run the check on both builds.

```sh
ninja mod
python tools/check_download_refresh.py build/eur
python tools/check_download_refresh.py build/eur/mod --alias
```

The game saves the incoming name first. On a successful mode 2 table
update, the edit changes the in-memory label for row field +8 equal
to 9. Rebuilding the table from the save restores the received name.
Use up to 20 ASCII bytes in `DOWNLOAD_LIST_ALIAS`. The edit skips
built-in names (appearance bit 31), languages outside 1–5 and other
codes. The test expects the example string and code.

The [queue](../../src/ov006/download_queue.c) clears and redraws each
visible row with 26 × 3 tiles. Five tile slots cycle independently of
the 32 × 64 background map. A row starts at pixel 45 plus 31 times
its index. The starting map line wraps, but subsequent lines advance
linearly. At index 31 both operations reach 52 bytes beyond the map
at offsets 0x1004 through 0x1037. This reproduces the original writes.
The [page check](#reapply-an-alias-on-redraw) reaches that row from
supplied records and a simulated Up input.

The ARM check supplies the table and display registers, loads the
Latin font from the ROM and compares the entire sub-screen background
memory against expected pixels and map entries for all 32 indices.
It also follows a two-row refresh through the command loop, checks the
other name and reads both saved records on a fresh CPU. Live network
reception and the final composited screen remain unverified.

Restore `DOWNLOAD_LIST_ALIAS_CODE` to 0 and run `ninja sha1 mod`.

#### Reapply an alias on redraw

To keep showing `Rival 10` after rebuilding the list, set
`DOWNLOAD_LIST_ALIAS_CODE` to 10 and `DOWNLOAD_LIST_ALIAS_ON_DRAW`
to 1 in [download_list.h](../../include/ov006/download_list.h).
This moves the label change from the status update to the point where
a row enters the drawing queue. It applies to both scrolling and a
[whole page refresh](../../src/ov006/download_page.c). The save still
contains the original name.

```sh
ninja mod
python tools/check_download_page.py build/eur
python tools/check_download_page.py build/eur/mod --alias
python tools/check_download_refresh.py build/eur/mod --alias
```

The [page check](../../tools/check_download_page.py) supplies file
records and five saved opponents. The linked table builder reads
their names from the in-memory cartridge. Pressing Up from the initial
selection takes the cursor to the last row. A separate refresh starts
again with the original names and expands one page command into five
draws. Both paths compare all background bytes and the entire save.

| Supplied records | Accepted | Visible indices | Bytes written past the map |
| ---: | ---: | --- | ---: |
| 31 | 31 | 26–30 | 0 |
| 32 | 32 | 27–31 | 52 |
| 33 | 32 | 27–31 | 52 |

The ARM test skips sound and runs only part of the frame update. The original build
and both alias settings give the same map boundaries. The test does
not establish which records a live service would send or whether those
52 bytes affect another visible layer. Restore both options to zero
and run `ninja sha1 mod`.

#### Reset one download's counters

When overlay 6 receives a replacement for a coded download, the original
writer keeps all three previous result counts. To start fresh for code 10,
run the baseline check, change `SAVE_RESET_DOWNLOAD_CODE` from 0 to 10
in [save.c](../../src/main/save.c), then build and test the edit.

```sh
python tools/check_download_refresh.py build/eur
ninja mod
python tools/check_download_refresh.py build/eur/mod --reset-code 10
```

The setting accepts a nonzero byte. The check uses code 10 with code 11
as a control. Only a replacement in mode 3 with preservation requested
clears the counts. New entries keep incoming counts. Peer imports pass
preservation off. Result dialogs write in mode 2. Restore the setting to
0 and run `ninja sha1 mod` after testing.

The [ARM check](../../tools/check_download_refresh.py) supplies a table
row and a buffer beginning with `BYYJDLDTDIMG` to 0x0216FFD8. The game
builds the payload. Row field +8 holds 9, so the code byte becomes 10
and identity word 2 becomes 0x107. The writer receives the low byte of
the row tag (0x34) while the row keeps 0x1234. A changed signature
prevents the write. A separate state 4 path in 0x021749D4 uses a zero
code, mode 1 and a fixed test clock. Fresh loads compare both full
records, including deck, tag, counts and expiry.

On success [DownloadList_SetStatus](../../src/ov006/download_list.c)
marks the pending row as 1. It queues a clear and redraw only inside
the five visible rows. Each command needs one free slot in the 16-entry
queue. The caller also requests a refresh of the selected row. The
[alias check](#show-a-temporary-download-alias) follows both commands
through the drawing loop.

#### Save peer name changes on close

Set `PEER_SAVE_RENAMES` to 1 in
[peer_import.c](../../src/ov006/peer_import.c) to save a new name even
if the peer keeps the same appearance. The original value is 0.
This applies to the type 3 peer table. Downloaded decks use a
[separate import path](#reject-conflicting-peer-imports).

```sh
python tools/check_peer_records.py build/eur --profiles-only
ninja mod
python tools/check_peer_records.py build/eur/mod --profiles-only --save-renames
```

The [ARM test](../../tools/check_peer_records.py) starts with one
record in slot 63 and no pending write. It supplies a message to main
at 0x0201448C. Overlay 6 compacts the table and updates slot 0 in RAM.
Closing the table writes that slot only if a save was requested.

| Change | Original after reload | With the edit after reload |
| --- | --- | --- |
| Name only, short or 20 bytes | Old name in slot 63 | New name in slot 0 |
| Appearance or either color | Updated slot 0 | Updated slot 0 |
| Language byte only | Original slot 63 | Original slot 63 |
| Same name with different padding | Original slot 63 | Original slot 63 |

The [message](../../include/ov006/peer_records.h) holds a 0x30-byte
profile and its size at +0x100. The language and name at +0x14 and
+0x16 map to +0x10 and +0x11 in the [saved record](../../include/save_lists.h).
Appearance and colors at +8, +0xC and +0xE map to +0x34, +0x38 and
+0x3A. A change that requests a save also sets connection bit 0x100.
A later [save](#leave-space-after-saving-peer-records) includes other
in-memory updates, even if they did not request a save themselves.

Names have room for 20 bytes plus a zero terminator. The edit rejects
a missing terminator before copying the name into the record. The
original assumes valid input. A rejected update can still leave main
with the incoming profile. Check the returned options at +0x2B through
+0x2E to distinguish the saved record from the supplied message.

Restore 0, run `ninja sha1 mod` and repeat the mod check without
`--save-renames`. The test uses simulated cartridge transfers and a
supplied connection. It does not establish a wireless session.

#### Leave space after saving peer records

Set `PEER_RECORDS_MARGIN` to 1 in
[peer_records.c](../../src/ov006/peer_records.c) to leave one available
block when the type 3 table grows. The original value is 0.
The margin applies once per save. It does not reserve space against
other writers or change the [download threshold](#require-more-space-for-a-new-peer).

```sh
python tools/check_peer_records.py build/eur
ninja mod
python tools/check_peer_records.py build/eur/mod --margin 1
```

Each of the 64 slots holds a 128-byte payload. An active slot
uses two blocks on the cartridge because the CRC32 needs another
block. The cost of growth is twice the increase in active slots.
Updates and removals bypass the space check.

| Change | Available before | Original | Margin 1 |
| --- | ---: | --- | --- |
| Add one | 2 | Save, 0 left | Reject, 2 left |
| Add one | 3 | Save, 1 left | Save, 1 left |
| Add two | 4 | Save, 0 left | Reject, 4 left |
| Add two | 5 | Save, 1 left | Save, 1 left |
| Update one | 0 | Save, 0 left | Save, 0 left |
| Remove one | 0 | Save, 2 left | Save, 2 left |

`PeerRecords_Save` can compact slots before checking space. With a
connection and no identity changes, a lone record in slot 63 moves
to slot 0 even on rejection. Without a connection it stays in slot 63.
A capacity rejection leaves the cartridge unchanged and preserves
the pending flag. After calling `Save_WriteRecords3`, the routine
clears that flag and connection bit 0x100 if present, then checks
for an I/O error.

**Closing loses unsaved changes.** `PeerRecords_Close` tries to save
only if pending, ignores the result and releases the table either way.
Handle a rejected direct save before closing if the player should retry.

The [ARM check](../../tools/check_peer_records.py) fills a simulated
cartridge through the replay writer and checks every slot, block usage
and directory generation on a fresh CPU. Restore 0, run
`ninja sha1 mod` and repeat the mod check without `--margin 1`.

#### Require more space for a new peer

Set `PEER_IMPORT_MIN_BLOCKS` to 4 in
[peer_import.c](../../src/ov006/peer_import.c) to require an extra
available block before importing an unfamiliar identity. The original
minimum is 3. Leave the two code guards off for this example.

```sh
python tools/check_peer_import.py build/eur --space-only
ninja mod
python tools/check_peer_import.py build/eur/mod --space-only --min-blocks 4
```

A new download takes three 128-byte blocks with either setting.
`Save_CountAvailableBlocks` subtracts the outstanding space reserved
for lists from the physical free count and clamps the result at zero.
A fresh directory has 190 available blocks. The threshold applies to
the identity lookup in overlay 6. The [writer in main](../../src/main/save.c)
chooses the destination separately and still requires three available
blocks for a new record. Replacing a record has zero net block cost.

| Incoming peer | Available | Minimum 3 | Minimum 4 |
| --- | ---: | --- | --- |
| New identity, code zero | 2 | Reject | Reject |
| New identity, code zero | 3 | Create, 0 left | Reject, 3 left |
| New identity, code zero | 4 | Create, 1 left | Create, 1 left |
| Known identity, same code | 0 | Update | Update |
| Known identity, new nonzero code | 3 | Create | Create |
| New identity, another peer's code | 3 | Replace by code | Reject |

To prevent a known identity creating another record under a new code,
see [code matching](#reject-conflicting-peer-imports). To prevent
a code collision replacing another identity, see
[owner protection](#protect-the-owner-of-a-peer-code).

The [ARM replay](../../tools/check_peer_import.py) fills the simulated
cartridge through `Save_WriteList5` and checks capacity and complete
records after a fresh load. A rejected import must issue no cartridge
writes. With six available blocks the four-slot loop below saves peers
0, 1 and 3 in order, leaving two records and zero available blocks.
With the minimum at four it saves only peer 0 and leaves three blocks.
The calls at 0x0215DE60 and 0x021640D4 ignore the return value.
The check runs the second loop with supplied profiles, simulated radio
and the prompt skipped. It does not verify a live wireless session.

The separate `Duelist_CommitPeerProfile` step copies 64 bytes from
connection context +0xB0 to profile +0x84 when the context exists.
It commits the profile even without a context, clears the pending save
flag and returns the inverse of `Save_HasIoError`. The test supplies the
SDK console type and reloads the identity bytes after both commits.

Restore 3, run `ninja sha1 mod` and repeat the edited link check
without `--min-blocks 4`.

#### Reject conflicting peer imports

[Overlay 6](../../src/ov006/peer_import.c) looks up the first matching
identity before calling `Save_WriteDownload` in mode 3. It rejects the
local identity, copies the peer's duelist and named deck, and replaces
the received counters with the previous three counts or zeros for a
new identity. The writer then chooses the destination independently.
A nonzero code can point to a different record.

Run the [peer check](../../tools/check_peer_import.py) with the original
settings. Then set `PEER_IMPORT_REQUIRE_SAME_CODE` to 1 in
`src/ov006/peer_import.c` and rebuild.

```sh
python tools/check_peer_import.py build/eur
ninja mod
python tools/check_peer_import.py build/eur/mod --same-code
```

With the option enabled, a code mismatch on the first identity match
returns −1 before copying counters or writing. This includes a change
between two nonzero codes. Equal codes, including two zeros, still
allow updates. A code match alone can still replace a different identity
when the initial lookup finds nothing. This option only affects callers
of `Duelist_ImportPeer`.

The ARM check starts with an empty download directory. It decodes four
supplied profiles and receives four [pairs of decks](#clear-unused-cards-on-peer-import)
from the linked sender. The import loop at 0x021640A0 skips local slot 2.
A and B are distinct type 3 identity keys.

| Peer | Code | Key | Original import | With the option |
| --- | ---: | --- | --- | --- |
| 0 | 10 | A | Create ID 0 | Create ID 0 |
| 1 | 0 | B | Create ID 1 | Create ID 1 |
| 3 | 10 | B | Replace ID 0 by code | Reject the mismatch with ID 1 |

With the original importer, both records now have key B. The overlay 7
filter shows ID 1. After a supplied win, mode 2 reads ID 1 and writes
the updated deck and counters to ID 0. With the import guard, ID 0
still has key A and the win goes to ID 1.

For a separate comparison, restore the import guard to 0 and enable
only [result separation](#keep-coded-downloads-separate) in main.

```sh
ninja mod
python tools/check_peer_import.py build/eur/mod --separate-coded
```

All three imports succeed in that build. The win goes to ID 1 even
though the two records share key B. Fresh loads check both records
before and after the win. Five direct code pairs also check self
rejection, tags, nonzero counters and the mode 3 expiry. The test
supplies peer data and skips radio reception and UI. Whether a live
session can deliver this combination remains open.

Restore both switches to 0 and run `ninja sha1 mod`.

#### Protect the owner of a peer code

Suppose ID 0 holds code 10 for A and a new peer B sends code 10.
The identity check above finds no B. The writer would replace A and
reset the counters. To keep A, set `PEER_IMPORT_PROTECT_CODE_OWNER`
to 1 in [peer_import.c](../../src/ov006/peer_import.c).

```sh
ninja mod
python tools/check_peer_import.py build/eur/mod --protect-owner
```

For a nonzero code, the importer now checks the first readable record
with that code, the same one the writer would replace. If the identities
differ, it returns −1 and leaves the cartridge unchanged. This also
protects A when a second record already contains 10/B. A zero code
still uses the identity lookup. To reject code changes for an existing
identity as well, enable both guards and pass both `--protect-owner`
and `--same-code`. Restore both definitions to 0 and run `ninja sha1 mod`.

The [ARM test](../../tools/check_peer_import.py) distinguishes two paths.

- [Local setup](../../src/ov006/peer_setup.c) waits for a positive
  connection result. It prepares slot 0 or 1 and sends a profile with
  code zero. The test supplies connection replies, intercepts player
  setup and captures the send with no saved limit list.
- The four-slot sender at 0x02158458 also builds a zero code. The test
  keeps its message framing and supplies four 100-byte profiles to
  `Link_Receive`. The receiver at 0x0215A350 copies byte 0x34 of each
  message to offset 0x33 of the corresponding duelist. The guard keeps
  A at ID 0 and B at ID 1 through the win and reload.

These tests simulate radio traffic. The nonzero codes are test inputs.
Whether a live peer sends them remains open.

#### Clear unused cards on peer import

Set `PEER_IMPORT_CLEAR_UNUSED_MAIN` to 1 in
[peer_import.c](../../src/ov006/peer_import.c) to clear the unused main
card IDs in the copy sent to the download writer. A full 60-card deck
keeps every card. Neither received deck changes.

```sh
ninja mod
python tools/check_peer_import.py build/eur/mod --clear-unused
```

[Message 4](../../src/ov006/peer_deck.c) carries a slot and two
[named decks](../../include/ov006/peer_deck.h). Each deck sends 21 name
bytes, two bytes per active main card and all 30 bytes of each side
and extra array. The receiver reuses its two buffers. After 60 cards
followed by 40, the last 20 IDs still belong to the previous deck.
They lie outside the active count, but the importer copies the whole
first deck into the save.

The ARM test sends slots 0 through 3 from 0x021580C0 and delivers the
packets in order 3, 1, 0, 2 at 0x0215A350. It checks both received
tables, each write and two reloads around a win. Slot 1 keeps its
40 cards and clears bytes +0x78 through +0x9F of the saved named deck.
Slot 0 has 59 cards and clears just +0x9E and +0x9F. Check its first
write because slot 3 replaces it unless a code guard intervenes.
Side and extra arrays keep even the unused entries.

The trailer remains opaque. Its size is 24 plus eight times the
16-bit value at +2. The original reader calls the block **writer**
for continuations past 127 bytes. The test does not establish how
live peers handle a long trailer.

Restore the definition to 0, run `ninja sha1 mod` and repeat the check
without `--clear-unused`.

#### Keep coded downloads separate

Set `SAVE_SEPARATE_CODED_RESULTS` to 1 in [save.c](../../src/main/save.c).
In mode 2, an incoming record with code zero will now skip stored
records with nonzero codes when comparing identities. Both dialogs
use this rule. Other modes and standalone identity searches keep the
original behavior.

```sh
ninja mod
python tools/check_download_results.py build/eur/mod --keys-only --separate-coded
```

For codes 10 and zero with the same type 3 identity key, the original
writer replaces ID 0 with the updated payload of ID 1. With the edit,
ID 0 keeps its deck and counters (8, 9, 10). ID 1 goes from
(98, 99, 254) to (99, 99, 254). Two identical nonzero codes or two
uncoded records sharing an identity still update the first match.
The edit grows `Save_WriteDownload` from 624 to 636 bytes.
Restore the macro to 0 and run the original check.

```sh
ninja sha1 mod
python tools/check_download_results.py build/eur/mod --keys-only
```

The ARM check runs the list filter and confirmation blocks in overlay 7
with a supplied cursor. It supplies the request directly in overlay 18.
It sets the result and opens each save dialog without playing a duel.
It uses a simulated 64 KiB cartridge and intercepts hardware and unrelated
profile updates. For direct writes in modes 0, 1 and 3, it also fixes the
clock to check both expiry rules, tags and counter preservation.
After each result, a fresh CPU receives only the cartridge bytes.
It runs `Save_Load` and checks both full records, including the other
deck. Withholding the final directory update after the first result
restores the previous counters on load. The live download route and
physical cartridge writes remain untested.
