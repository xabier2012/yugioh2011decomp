# Card data tables

Card data lives in `Data_arc_pac/bin2.pac` (except where noted). Extract it with
`python tools/pac.py extract orig/baserom_eur.nds extract/eur_pac`.

Grades: **verified** = checked by us against the ROM (how is stated); **community** = taken from
a third-party write-up and not yet checked; **open** = unknown.

| File | Layout | Grade |
| --- | --- | --- |
| `card_prop.bin` | 4306 records of 8 bytes, indexed by internal id; record 0 is empty (all zero) | verified: the code reads record *i* at offset `8 * i` (`CardCache_ReadRecord`) or indexes the whole file (`Card_GetCid`), see "Internal ids" |
| `card_indx_<L>.bin` | `{u32 name_offset, u32 desc_offset}` per entry, indexed by internal id; entry 0 is an empty name | verified (offsets resolve to names; entry *i* names the card of `card_prop.bin` record *i*, see "Internal ids") |
| `card_name_<L>.bin`, `card_desc_<L>.bin` | NUL-terminated strings | verified for `s` (Spanish) |
| `card_intid.bin` | `u16` per cid, indexed by `cid - 0xD48`: bits 0–13 internal id (0: no card with that cid), bits 14 and 15 flags | verified: `Card_GetInternalId`, `Card_GetPropIndex`, `Card_GetInternalIdBit15` and `Card_GetInternalIdBit14` (`src/main/card.c`), and the data (see "Internal ids"). What the flags mean is open |
| `card_pass.bin` | `u32` passcode per card | community |
| `card_pack.bin` | 8-byte records from offset `0x7A8`: rarity, bonus rarity, pack, bonus pack; 56 packs | community |
| `card_genre.bin`, `card_link.bin`, `card_sort*_<L>.bin`, `card_kana*`, `card_pwcost.bin` | | open |
| `bin.pac`: `limitYYYYMM.bin` | 8-byte header (`u16` count at +0) + `u16` entries: cid in bits 0–13, status in bits 14–15 (0 forbidden, 1 limited, 2 semi-limited) | count verified (`limit201009.bin`: 132); rest community |
| `deck.pac`: `*.ydc` | 8-byte header, then three lists, each a `u16` count followed by that many `u16` cids | verified: the loader `Deck_Load` (`src/main/deck.c`) reads them from offset 8 and does not read the header. That the lists are main, extra and side deck in that order is community (the code only shows that the first is checked together with the third) |
| `bin.pac`: `pack_indx<lang>.bin`, `pack_name<lang>.bin`, `pack_desc<lang>.bin` | same index pattern as cards | community |

## `card_prop.bin` record

Two little-endian `u32` words (community layout; word 1 checked on sample records, and its
cid field by the code: `CardProp` in `include/card.h`):

| Word | Bits | Field |
| --- | --- | --- |
| 1 | 0–13 | cid |
| 1 | 14–22 | ATK / 10 |
| 1 | 23–31 | DEF / 10 |
| 2 | 0–5 | card type |
| 2 | 6–8 | attribute |
| 2 | 9 | monster / spell-trap flag |
| 2 | 10–13 | level |
| 2 | 14–16 | spell/trap subtype |
| 2 | 17–21 | race |

Yu-Gi-Oh! Legacy of the Duelist (PC) uses the same word 1 but a different word 2, and Tag Force
uses a 13-bit cid. Do not reuse decoders from those games for word 2.

## Internal ids

A card id (cid, `0xD48`–`0x24E8`) is what decks, banlists and packs store. The game turns it
into an **internal id** through `card_intid.bin`, and the internal id indexes the per-card
tables. Verified two ways:

- **Code** (`src/main/card_load.c`, `card.c`; card database in `include/card.h`):
  `Card_GetInternalId` returns `intid[cid - 0xD48]` (0 for a cid out of range), `Card_GetPropIndex`
  keeps bits 0–13 of it, and that value is the record number in `card_prop.bin`, read at
  offset `8 * id` (`CardCache_ReadRecord`) or indexed in the whole file (`Card_GetCid`).
- **Data** (`BYYP`): of the 6049 cids, 4305 have a non-zero internal id; those ids are all
  different, run from 1 to 4305, and record *i* of `card_prop.bin` holds the same cid. The
  other 1744 cids have internal id 0 and no card. Entry *i* of `card_indx_s.bin` names the
  same card as record *i* (2000: "Héroe Elemental Neos", 2500/2000; 300: "Kuriboh", 300/200).

So the first 8 bytes of `card_prop.bin` are not a header but the empty record 0, and
`card_indx_<L>.bin` starts with an empty entry 0 the same way (it has 4307 entries, one more
than `card_prop.bin`; the last is open).

Flags of `card_intid.bin`: bit 14 is set on 65 cards and bit 15 on 2550 (`Card_GetInternalIdBit14` and
`Card_GetInternalIdBit15` test them); their meaning is open.

## Language suffixes

`e` English, `f` French, `g` German, `i` Italian, `s` Spanish (all Latin-1), `j` Japanese
(CP932), `k` Korean (CP949), `r` Japanese with ruby (furigana) markup (CP932).
