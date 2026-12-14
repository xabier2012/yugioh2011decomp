# Card data tables

Card data lives in `Data_arc_pac/bin2.pac` (except where noted). Extract it with
`python tools/pac.py extract orig/baserom_eur.nds extract/eur_pac`.

Grades: **verified** = checked by us against the ROM (how is stated); **community** = taken from
a third-party write-up and not yet checked; **open** = unknown.

| File | Layout | Grade |
| --- | --- | --- |
| `card_prop.bin` | 8-byte header + 4305 records of 8 bytes | verified (size; first cid `0xD48`, last `0x24E8`) |
| `card_indx_<L>.bin` | `{u32 name_offset, u32 desc_offset}` per entry | verified (offsets resolve to names) |
| `card_name_<L>.bin`, `card_desc_<L>.bin` | NUL-terminated strings | verified for `s` (Spanish) |
| `card_intid.bin` | `u16` per cid, indexed by `cid - 0xD48` | community |
| `card_pass.bin` | `u32` passcode per card | community |
| `card_pack.bin` | 8-byte records from offset `0x7A8`: rarity, bonus rarity, pack, bonus pack; 56 packs | community |
| `card_genre.bin`, `card_link.bin`, `card_sort*_<L>.bin`, `card_kana*`, `card_pwcost.bin` | | open |
| `bin.pac`: `limitYYYYMM.bin` | 8-byte header (`u16` count at +0) + `u16` entries: cid in bits 0–13, status in bits 14–15 (0 forbidden, 1 limited, 2 semi-limited) | count verified (`limit201009.bin`: 132); rest community |
| `deck.pac`: `*.ydc` | 8-byte header, then three lists, each a `u16` count followed by that many `u16` cids | verified: the loader `func_02018230` (`src/main/func_02018230.c`) reads them from offset 8 and does not read the header. That the lists are main, extra and side deck in that order is community (the code only shows that the first is checked together with the third) |
| `bin.pac`: `pack_indx<lang>.bin`, `pack_name<lang>.bin`, `pack_desc<lang>.bin` | same index pattern as cards | community |

## `card_prop.bin` record

Two little-endian `u32` words (community layout; word 1 checked on sample records):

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

**Open question:** record *i* of `card_prop.bin` and entry *i* of `card_indx_s.bin` do not
describe the same card (record 2000 has cid `0x19FE` with 300/300, while name entry 2000 is
"Héroe Elemental Neos"). The mapping between the two tables (probably through `card_intid.bin`
or a sort table) still has to be worked out.

## Language suffixes

`e` English, `f` French, `g` German, `i` Italian, `s` Spanish (all Latin-1), `j` Japanese
(CP932), `k` Korean (CP949), `r` Japanese with ruby (furigana) markup (CP932).
