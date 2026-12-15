# Target ROM

Facts below were measured with `tools/rom_info.py` on the base ROM. Regenerate them with:

```sh
python tools/rom_info.py orig/baserom_eur.nds --overlays --files
```

## Identity

| Field | Value |
| --- | --- |
| Title | Yu-Gi-Oh! 5D's World Championship 2011: Over the Nexus |
| Header title / game code | `YUGIOH!WCS11` / `BYYP` (Europe), maker `A4` (Konami), ROM version 0 |
| Size | 134,217,728 bytes (128 MiB, untrimmed); used area `0x7B54800` |
| SHA-1 (full file) | `7617788d197ffd45d2ab2bb6deadbf0f9874e2fa` |
| SHA-1 (trimmed to used area) | `e88f5398af8676f4e48d4aaa42ee17dd763a15b6` |
| CRC32 | `f65389cf` |
| Secure area | decrypted (`FF DE FF E7 ...`) |

Matches the No-Intro entry *Yu-Gi-Oh! 5D's - World Championship 2011 - Over the Nexus (Europe)
(En,Ja,Fr,De,Es,It)* (CRC32 `F65389CF`). There are no revisions of this game.

## Toolchain fingerprints

| Item | Value |
| --- | --- |
| SDK version (ARM9 module params) | `0x05047532` = **TwlSDK 5.4.30002** (RELEASE, patch 2), built in NITRO (DS) mode |
| Middleware tags | `[SDK+NINTENDO:DWC5.3.30003.20100513.2315_TWLDWC_5_3_PATCH3]`, `[SDK+NINTENDO:WiFi3.3.30001.200910291651]`, `[SDK+NINTENDO:BACKUP]`, `[SDK+UBIQUITOUS:CPS]`, `[SDK+UBIQUITOUS:SSL]` |
| Compiler | Metrowerks CodeWarrior for NITRO/TWL (exact `mwccarm` version still to be identified) |

Note: pret/pokeplatinum uses NitroSDK 4.2; this game uses the newer TwlSDK 5.4, so SDK code will
not match those sources byte for byte.

## Main modules

| Module | ROM offset | RAM address | Size | Notes |
| --- | --- | --- | --- | --- |
| ARM9 | `0x4000` | `0x02000000` (entry `0x02000800`) | `0x86E2C` (compressed) | BLZ-compressed, `compressed_static_end = 0x02086E2C` |
| ARM9 module params | arm9 + `0xB88` | | | |
| ARM9 autoloads | list `0x020B6760`–`0x020B6778` | load start `0x020AF120` | 2 entries (ITCM/DTCM) | |
| ARM9 static BSS | | `0x020AF120`–`0x02141700` | | |
| ARM7 | `0x36D400` | `0x02380000` | `0x2378C` | |

## ARM9 overlays

50 overlays, **all compressed**. They are loaded in a tree: each group shares a load address
that starts right after the end (code + BSS) of its parent.

| Load address | Overlays | Parent |
| --- | --- | --- |
| `0x02141700` | 0, 1, 3, 11, 27 | end of ARM9 static BSS |
| `0x0214C840` | 4, 7, 8, 9, 10, 12, 13, 14, 15, 17, 18, 23, 25, 28, 36, 37, 38, 40, 43, 44, 45, 46 | end of overlay 1 |
| `0x02151B00` | 2, 6, 16, 19, 20, 21, 22, 24, 26, 33, 39 | end of overlay 0 |
| `0x0215CA40` | 29, 30, 31, 32, 34, 35, 42 | end of overlay 28 |
| `0x022C5900` | 5, 41 | end of overlay 3 |
| `0x022DC640` | 47, 49 | end of overlay 41 |
| `0x022DE640` | 48 | end of overlay 47 |

Largest overlays: 3 (`0x152CE0` code+data, `0x31520` BSS), 5 (`0xD4820`), 6 (`0x83180`),
8 (`0x30160`), 31 (`0x2BA20`).

Community notes (unverified, see [references.md](references.md)) describe overlay 3 as the card
effect engine, with cid-keyed tables of per-card handlers.

The parent column compares load addresses with the sum of base, loaded
size and BSS size in the ROM's ARM9 overlay table. It describes memory
layout. Actual load sequences need separate evidence.
The [transition dispatcher](code_progress.md#transition-callers) translates
request indices into these ROM IDs. Nine indices differ from their IDs.

All 50 initializer ranges end in a zero word. In 18 overlays that is
the only word. Comparing the ranges with the decompressed binaries
shows that overlays 9, 12, 22, 24, 26, 27 and 48 consist of 32 zero
bytes each with no BSS. Overlay 49 contains a 0x100-byte
[geometry command table](shift.md#separate-overlays-47-and-49)
followed by the terminator and padding, with 0x60C0 bytes of BSS.
Overlay 16 also has a zero-only initializer range but contains a
[32-byte transition function](code_progress.md#overlay-16-transition).

## File system (NitroFS)

77 files: 73 Konami `.pac` archives under `Data_arc_pac/`, `dwc/utility.bin` (Nintendo Wi-Fi
Connection) and `sound/*.sdat` (NitroSystem SDAT sound archives).

Card and game data tables are stored inside the `.pac` archives. Names found in the ROM include:

- Cards: `card_prop.bin`, `card_name_?.bin`, `card_desc_?.bin`, `card_indx_?.bin`, `card_sort_?.bin`,
  `card_sort2_?.bin`, `card_kana*.bin`, `card_pass.bin`, `card_pack.bin`, `card_genre.bin`,
  `card_link.bin`, `card_intid.bin`, `card_pwcost.bin`
- Ban lists: `limit200609.bin`, `limit200703.bin`, `limit200709.bin`, `limit200809.bin`,
  `limit200909.bin`, `limit201009.bin`
- Packs: `pack_name???.bin`, `pack_desc???.bin`, `pack_indx???.bin`
- Decks and text: `deck_fileidx.bin`, `deck_filename.bin`, `deckdiagnosis.bin`, `game_text_?.bin`,
  `game_indx_?.bin`
- Card images: `card_5bg24x32.bin`, `card_5bg24x32_idx.bin`, `card_5bg64x64.bin` (in `card.pac`)

Language suffixes: `e` English, `f` French, `g` German, `i` Italian, `s` Spanish, `j` Japanese,
`k` Korean, `r` Japanese with ruby (furigana) markup. Pack tables use three-letter
codes (`eng`, `fra`, `ger`, `ita`, `jpn`, `kor`, `spa`).

The `.pac` container format is documented in [formats/pac.md](formats/pac.md) and the card tables
in [formats/cards.md](formats/cards.md).
