# Card data tables

Card data lives in `Data_arc_pac/bin2.pac` (except where noted). Extract it with
`python tools/pac.py extract orig/baserom_eur.nds extract/eur_pac`.

Grades: **verified** = checked by us against the ROM (how is stated); **community** = taken from
a third-party write-up and not yet checked; **open** = unknown.

| File | Layout | Grade |
| --- | --- | --- |
| `card_prop.bin` | 4306 records of 8 bytes, indexed by internal id; record 0 is empty (all zero) | verified: the code reads record *i* at offset `8 * i` (`CardCache_ReadRecord`) or indexes the whole file (`Card_GetCid`), see "Internal ids" |
| `card_indx_<L>.bin` | `{u32 name_offset, u32 desc_offset}` per entry, indexed by internal id; entry 0 is an empty name. A text ends where the next entry's text starts | verified: the text getters read words `2 * id` and `2 * id + 2` for a name, `2 * id + 1` and `2 * id + 3` for a description (`Card_GetName`, `Card_GetDesc`, `src/main/card.c`), and the offsets resolve to names (entry *i* names the card of `card_prop.bin` record *i*, see "Internal ids") |
| `card_name_<L>.bin`, `card_desc_<L>.bin` | NUL-terminated strings padded to four bytes | verified for all eight suffixes, including ruby text |
| `card_indx_r.bin`, `card_name_r.bin`, `card_desc_r.bin` | The same for Japanese with furigana; read instead of `_j` by `Card_GetRubyName` (when the names' language is Japanese) and `Card_GetRubyDesc` (Japanese and bit 14 of the language settings, see "Language suffixes") | verified (code) |
| `card_intid.bin` | `u16` per CID at index `cid - 0xD48`. Bits 0–13 hold the internal ID (zero for a gap), bit 14 marks a field spell and bit 15 a monster | [verified against the readers and all BYYP properties](#internal-ids). [Edit as CSV](#edit-internal-ids-and-flags) |
| `card_pass.bin` | `u32` password per internal id; 0 for record 0 and 234 cards (Speed Spells, tokens, the Egyptian Gods) | verified: `Card_FindByPassword` (`src/main/card.c`) looks a password up there and skips cids below 0xFA0, the alternate artworks that share their base card's password; the data (Blue-Eyes White Dragon 89631139, Kuriboh 40640057) |
| `dlg_indx_<L>.bin`, `dlg_text_<L>.bin` | The index holds a `u32` offset per text. Consecutive offsets delimit a NUL-terminated string including padding. IDs 204 and 206 form the [field check prompt](../shift.md#field-check-prompt) and are read again [on return](../shift.md#leaving-field-inspection) and for [both sides after the phase banner](../shift.md#response-order-after-the-banner). The [effect prompt after a draw](../shift.md#draw-and-effect-prompts) pairs 205 with 206. IDs 500–579 name races (500 + race), attributes (530 + attribute), types (550 + type, see below) and spell/trap icons (570 + icon). | Verified by `Text_ReadDialog`, `Card_LoadDialogTexts`, the name getters in `src/main/card.c` and the prompt replay in seven languages. |
| `card_sort_<L>.bin` | `u16` per internal id: the card's place in name order | verified: `Card_GetSortIndex` (`src/main/card.c`), and the data: all eight suffixes give permutations of 0–4305 with 0 in the first position |
| `card_sort2_<L>.bin` | `u16` per place in name order: the internal id at that place, so the inverse of `card_sort_<L>.bin` | verified: `Card_GetSortedCid`, and the data: `sort2[sort[i]] == i` for every *i* across all eight suffixes. The `_j` and `_r` pairs are identical |
| `card_genre.bin` | 8 bytes per internal id: 64 genre bits (two `u32`, bit *n* of the pair is genre *n*) | verified: `Card_GetGenres` reads `8 * id`, `Card_HasGenre` tests bit *n*; the file has 4306 records. What each genre is, is open |
| `card_pack.bin` | 8 bytes per internal id, from offset 0 (see "`card_pack.bin` record") | verified: `Card_GetRarity`, `Card_GetSlotRarity`, `Card_GetPack`, `Card_GetSlotPack` read record `8 * id`; the file has 4306 records. A third-party write-up has the records start at `0x7A8`, which the code does not do |
| `card_link.bin` | 1903 records `{u16 cid, u16 target}` (see "`card_link.bin`") | verified: `Card_FindLinkedCards` and the data |
| `bin.pac/battleeffect.bin` | One byte per CID from 0x0ED9 through 0x24E8 | [Verified against the battle effect reader and graphics paths](battle_effect.md) |
| `bin.pac/deckdiagnosis.bin` | 4,305 records with a CID, eight counter indices and a score | [CSV editor and search limit in overlays 44 and 45](deck_diagnosis.md) |
| `card_pwcost.bin` | One little-endian `u16` cost per internal ID | verified by [Card_GetPasswordCost](#edit-password-costs) at 0x0202B5E4 |
| `card_kana*` | two parallel `u16` arrays indexed by internal ID | [search groups in overlay 3](#edit-card-name-search-keys) for eight suffixes. No confirmed reader for the unsuffixed pair |
| `bin.pac`: `limitYYYYMM.bin` | 8-byte header (`u16` count at +0) + `u16` entries: cid in bits 0–13, status in bits 14–15 (0 forbidden, 1 limited, 2 semi-limited) | verified against all six files and `Card_GetLimitInList` (see below) |
| `deck.pac`: `*.ydc` | 8-byte header, then three lists, each a `u16` count followed by that many `u16` cids | verified: the loader `Deck_Load` (`src/main/deck.c`) reads them from offset 8 and does not read the header. The three lists are main, extra and side in that order. The save decoder at 0x0202e968 sends marked side cards to +0x84 and other Fusion and Synchro Monsters to +0xA2 |
| `bin.pac`: `pack_indx<lang>.bin`, `pack_name<lang>.bin`, `pack_desc<lang>.bin` | 97 pairs of name and description offsets per language | verified in [the pack text reader and all seven languages](#edit-pack-names-and-descriptions) |

## Edit small card pictures

The [picture tool](../../tools/card_picture.py) reads two members of
`card.pac`. Start with the [PAC extraction](pac.md#build-a-rom-from-the-extracted-members)
and install the Python requirements including Pillow. Export once into a
fresh directory. Existing picture files are protected.

```sh
python tools/card_picture.py export extract/eur_pac/Data_arc_pac/card extract/eur_pac/pictures
python tools/configure.py eur --card-pictures extract/eur_pac/pictures
ninja pac-sha1
```

Choose the **internal ID** from the [property CSV](#edit-card-properties-in-csv).
File names use four decimal digits, from `0000.png` through `4305.png`.
Keep the 24×32 dimensions, indexed mode and palette order. Disable palette
optimization. The original picture area uses indices 1–255. Index 0 fills
the hidden margins. The effect of using index 0 inside a picture is open.

The PNG colors preview the 256 entries in record 0. Edit `palette.csv`
to change those colors, keeping all indices and RGB values in the
[PALT format](ntbg.md#edit-colors). Changing a PNG's color table alone
has no effect. How the game selects colors at runtime still needs checking.

Run `ninja pac` after saving. For a subset, point `--card-pictures` at a
directory containing only the desired numbered PNGs or palette CSV.
Rerun configure when adding or removing inputs. The build reuses untouched
compressed records and recalculates the entire offset table. Keep the two
extracted binaries as templates. To build just the pair, use a separate
output directory.

```sh
python tools/card_picture.py build extract/eur_pac/Data_arc_pac/card build/card --pictures extract/eur_pac/pictures
```

### Picture records

`Card_LoadPicture24` in [card.c](../../src/main/card.c) masks the internal
ID and reads two consecutive little-endian 32-bit offsets. Their difference
is the compressed size. In BYYP, `card_5bg24x32_idx.bin` contains 4,307
strictly increasing offsets from zero to 3,144,957, the length of
`card_5bg24x32.bin`. The latter contains 4,306 consecutive LZ10 streams
without alignment padding.

| Internal ID | Decompressed size | Contents |
| --- | ---: | --- |
| 0 | 1,600 | 16-byte NTBG header, 524-byte PALT, 1,060-byte OBJD |
| 1–4,305 | 1,076 | The same 16-byte header followed immediately by OBJD |

Every header declares two blocks and 1,600 bytes even when PALT is absent.
The converter inserts record 0's PALT in memory for the regular
[object reader](ntbg.md#objd-tiles) and removes it before recompression
for every other ID. The first 36 bytes of OBJD are identical throughout.
Each object stores sixteen 8×8 tiles with 8-bit indices in a 32×32 square.
Columns 0–3 and 28–31 contain only zeros in all 4,306 records. Export
crops those margins. Import places the edited image at (4, 0) in the
original square.

All 4,306 exported PNGs and the palette CSV reproduced the picture data
and index byte for byte. The full ROM matched with the other editable
inputs enabled. In a separate build, six pixel changes in `0001.png`
increased the second compressed record by six bytes. Every subsequent
offset moved by six, including the end position. The remaining records
stayed byte-identical. Restoring a simultaneous palette edit kept the
pixel changes and restoring the PNG recovered the original ROM.

The [field replay](../shift.md#field-card-pictures) verifies that
the linked loader passes a short record straight to
[`Display_LoadGraphics`](../../src/main/display_graphics.c). After the
OBJD transfer, the second iteration reads a tag and size at offsets
1,076 and 1,080. Both words lie beyond the requested allocation.
The test supplies eight zero bytes there and checks both reads.
Those bytes are outside the LZ10 record. The original heap contents
at that point in a live duel remain unknown.

In an in-memory edit of picture 2,736 (CID 0x1DA5), toggling bit 0
of tile bytes 4–7, 64 and 65 grew the compressed stream from 751 to
761 bytes. After adjusting the following offsets, exactly those six
bytes changed in main OBJ memory. The indicators and both OAM images
stayed identical. Restoring the original members restored the tiles
in the base and `shift-ov003` replays.

## Edit 64x64 card pictures

These are separate from the [small pictures](#edit-small-card-pictures).
Start with the same extracted `card.pac` members and a separate output
directory. Both sizes use the [picture tool](../../tools/card_picture.py)
and four-digit decimal internal IDs.

```sh
python tools/card_picture.py export --large extract/eur_pac/Data_arc_pac/card extract/eur_pac/pictures64
python tools/configure.py eur --card-pictures64 extract/eur_pac/pictures64
ninja pac-sha1
```

Each picture has its own indexed PNG and [palette CSV](ntbg.md#edit-colors).
For example, `0001.png` selects pixels and `0001.csv` supplies the 256 colors
for internal ID 1. Keep the 64×64 dimensions and the palette order. Disable
palette optimization. Color edits in the PNG palette are ignored.

Each 8×8 tile uses one bank of 16 consecutive indices. For example, an
entire tile can use indices 16–31 or 32–47. Mixing both ranges in one
tile fails the build. To switch banks, move **every pixel** of the tile
into the new range. The tool updates both the map and the DFPL byte.
BYYP uses banks 0–14. Bank 15 contains only zeros in the originals and
its use in-game is untested.

Run `ninja pac` after saving. For a subset, supply only the numbered
PNGs or CSVs you want to change. Rerun configure when adding or removing
files. To use both sizes together or build only the 64×64 binary, use
the following commands.

```sh
python tools/configure.py eur --card-pictures extract/eur_pac/pictures --card-pictures64 extract/eur_pac/pictures64
ninja pac
python tools/card_picture.py build --large extract/eur_pac/Data_arc_pac/card build/card --pictures extract/eur_pac/pictures64
```

### Fixed-size picture records

`Card_LoadPicture64` in [card.c](../../src/main/card.c) seeks to the
internal ID multiplied by 0xB04 and reads one record of that size.
`card_5bg64x64.bin` contains 4,306 uncompressed [NTBG](ntbg.md) records
totaling 12,142,920 bytes. All offsets below are relative to the record.

| Byte offset | Contents |
| ---: | --- |
| 28 | 256 little-endian BGR555 words in PALT |
| 568 | 64 little-endian map entries in BGDT |
| 696 | 64 tiles of 32 bytes each, with the left pixel in the low nibble |
| 2,756 | One DFPL bank byte per tile |

Across all 275,584 cells, map entry `i` equals `i | (bank << 12)` and
the bank matches DFPL. Every tile is used once without flips. The
[64×64 writer](../../tools/card_picture64.py) checks this before applying
bank changes. The same assumption would fail for general NTBG backgrounds.

The two picture sizes and their palettes reproduced all three members
of `card.pac`, the archive and the ROM byte for byte with the other
editable inputs enabled. In a copy of record 1, moving tile (1, 1)
to a different bank, changing pixel (11, 10) and editing one color
affected only the expected map entry, DFPL byte, pixel nibble and color
word. Restoring the CSV kept the bank and pixel edits.

In the [hand preview replay](../shift.md#hand-card-previews), the frame
supplies colors 240–255. To check this boundary, toggle the low red bit
of colors 7 and 247 in a copy of `0001.csv` and apply it to record 1.
The record differs at bytes 42 and 522. With CID 0x0D48 only byte 14
of the 512-byte palette changes in RAM and at bank F +0x1800. The
frame replaces color 247 before either copy. Both tile ranges stay
identical. This held in the base, `shift-ov003` and `shift-handoff`
links. Reapplying the original CSV restores the record exactly.
On-screen display of the edit in a live duel remains untested.

The [story reward replay](rpg_ws.md#reward-graphics-in-command-0x556)
checks both 512-byte copies of the picture palette into sub OBJ bank I.
It follows edits to records 3344 and 3420 through tile expansion. In
this path a pixel with index 208 (bank 13, local color zero) becomes
transparent index zero in OBJ memory.

**Other card texture paths.** The strings at 0x020AB874 and 0x020AB888
name `card/CARD_5tx64.bin` and `card/CARD_5tx32.bin`. They are referenced
by `Card_LoadTexture64` and `Card_LoadTexture32`. Neither filename occurs
in the BYYP NitroFS or in the 73 PAC member lists, including a case-insensitive
search. Whether those script paths are used remains open.

## Edit decks

After [extracting the PAC members](pac.md#build-a-rom-from-the-extracted-members),
export the original `deck.pac` once. The exporter refuses to overwrite an existing file.

```sh
python tools/deck.py export extract/eur/files/Data_arc_pac/deck.pac extract/eur_pac/Data_arc_pac/bin2/card_intid.bin extract/eur_pac/decks.jsonl
python tools/configure.py eur --decks extract/eur_pac/decks.jsonl
ninja pac-sha1
```

Edit `decks.jsonl` in UTF-8 and run `ninja pac`. Each line contains a unique
`name` (the original filename including `.ydc`) and three arrays, `main`, `extra`
and `side`. Use the hexadecimal CID strings from the card tables, including the
`0x` prefix and four uppercase digits. Repeat a CID for each copy. An empty
array encodes a zero count. The writer preserves card order and recomputes
the counts. It checks IDs against `card_intid.bin` and enforces the array
capacities in [Deck](../../include/deck.h) (60, 15 and 15). It does not check
deck legality or card types.

With `--decks`, the PAC build takes every deck from JSON Lines. The original
archive supplies the member order and the eight header bytes for each name.
Edits in the extracted binary deck directory only apply without this option.
If you already edited those binaries, pack the directory into a separate
[archive](pac.md#rebuild-an-archive) and use that archive for export.

**Verified on BYYP.** All 305 members follow the list order read by
[Deck_Load](../../src/main/deck.c). Every file ends immediately after the side
list, so its size is `14 + 2 * (mainCount + extraCount + sideCount)` bytes.
Main decks contain 40–42 cards, extra and side decks 0–15 each. All 2,131
distinct CIDs resolve to nonzero internal IDs. The 305 members, archive
and full ROM rebuild byte for byte. Adding one main card in a temporary
copy changed only the intended member and left both following lists intact.

**Open.** The header has four distinct values. The first four bytes are
always `01 CC CC CC`. The loader skips the entire header. The meaning of the
bytes remains unknown. The [starter card check](#change-a-starter-card)
stops at the main menu, before the first duel.

### Change a starter card

Follow [Edit decks](#edit-decks) through `ninja pac-sha1`. Build the
matching reference with `ninja sha1`. In `decks.jsonl`, find the row
named `rpg001_0_syoki.ydc`. Replace only the first entry in its `main`
array, `0x1B31` (Frostosaurus), with `0x22BD` (Gem-Knight Garnet).
Leave `rpg002_0_rd.ydc` intact. The [initializer](../../src/main/starter_decks.c)
opens these two names directly, so changing the filename index has no
effect on these slots.

```sh
ninja pac
python tools/check_starter_profile.py build/eur build/eur/pac 0 0x22BD --melonds C:/tools/melonDS.exe
```

The last two positional arguments are the zero-based main index and
new CID. Omit `--melonds` for the file and ARM checks alone. The
[checker](../../tools/check_starter_profile.py) accepts one or more
replacements in the selected deck (default 1). It compares the rebuilt
archive byte for byte and checks both decks before and after the edit
with [Deck_CheckLimits](../code_progress.md#deck-limits) using the
cached September 2010 list. A fourth copy of `0x2393` fails the list
check. The checker also calls
[Card_IsExtraDeckMonster](../../src/main/card_lists.c) for each main
and extra replacement. Main rejects Extra Deck monsters and extra
requires one. Side accepts either kind because
[Save_UnpackDeck](../../src/main/save.c) reads the side bit first.

The ARM check also runs `Save_InitStarterDecks`, `Deck_Load` and
`Card_AddCopies`. It supplies the two YDC files, English name and
preloaded card database in memory. It checks both deck records and
the entire collection before opening melonDS.

**Verified in English on Windows melonDS 1.1.** Both New Game runs reach
the main menu with 1,500 DP. The first saved profile holds two decks
named Starter Deck, each with 40 main, 15 side and four extra cards.
The check compares both complete deck records, including unused slots,
and all 6,459 bytes of counts and flags. It uses the higher copy count
across the two decks for each CID, including side and extra cards.

| Card | First deck | Second deck | Collection |
| --- | ---: | ---: | ---: |
| Frostosaurus | 1 → 0 | 1 | 1 |
| Gem-Knight Garnet | 2 → 3 | 2 | 2 → 3 |

The collection grows from 75 to 76 copies of the same 62 CIDs.
Continue in the edited ROM with the original save keeps both original
decks, the 75 copies and the entire 64 KiB image intact. The test
reads the first save after the pack and structure deck notices.
An edit that changes the unlock sequence needs a separate menu check.
Restore the first card to `0x1B31` and run `ninja pac-sha1`.

**Change the second starter instead.** Keep the first deck intact.
In `rpg002_0_rd.ydc`, replace `main[3]` (the fourth card) from
`0x1B31` to `0x22BD`.

```sh
ninja pac
python tools/check_starter_profile.py build/eur build/eur/pac 3 0x22BD --starter 2 --melonds C:/tools/melonDS.exe
```

The first deck keeps one Frostosaurus and two Garnets. The second now
has no Frostosaurus and three Garnets. Both examples give the player
the same 76 copies, so collection counts alone cannot identify which
deck changed. New Game saves the change in the second slot only.
Continue with the original save preserves all 64 KiB here too.
Restore `main[3]` to `0x1B31` and run `ninja pac-sha1`.

### Change Extra and Side together

Start with the unmodified [deck export](#edit-decks) and a matching
`ninja sha1` build. In `rpg002_0_rd.ydc`, make just these two edits.

| Slot | Original CID | New CID | Copies in the new collection |
| --- | --- | --- | --- |
| `extra[0]` | `0x1E9B` | `0x1E11` (Synchro) | 2 |
| `side[0]` | `0x1E09` | `0x137C` (Trap) | 3 |

```sh
ninja pac
python tools/check_starter_profile.py build/eur build/eur/pac --starter 2 --replace extra 0 0x1E11 --replace side 0 0x137C --melonds C:/tools/melonDS.exe
```

Repeat `--replace SECTION INDEX CID` once per changed slot in `main`,
`extra` or `side`. Indices start at zero. Keep the section sizes fixed.
Omit `--melonds` to check the archive and ARM code alone.

The second deck already holds `0x137C` at `main[35]` and `side[12]`.
The first deck keeps both removed cards. In English melonDS 1.1, New
Game saves 77 copies of the same 62 cards and leaves the first deck
intact. Continue preserves the original 64 KiB save.

Swapping the two new CIDs gives identical counts but puts a Trap in
Extra. The checker compares each slot because the YDC stores Extra
before Side and the profile stores Side before Extra. Adding `0x2393`
at `side[0]` instead fails the list check with three copies in Main.

Restore both original CIDs and run `ninja pac-sha1`.

### Follow a starter into a duel

Use a fresh directory and the [project environment](../../INSTALL.md).
Save your current configure options so you can restore them afterwards.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/duel01.lzws ../starter-test/scripts/RPG_SCRIPT_J/duel01.lzws
python tools/deck.py export extract/eur/files/Data_arc_pac/deck.pac extract/eur_pac/Data_arc_pac/bin2/card_intid.bin ../starter-test/decks.jsonl
python tools/configure.py eur --decks ../starter-test/decks.jsonl --rpg-ws ../starter-test/scripts
ninja sha1 pac-sha1
```

Make the [Frostosaurus to Garnet edit](#change-a-starter-card) in
`../starter-test/decks.jsonl`. In
`../starter-test/scripts/RPG_SCRIPT_J/duel01.lzws/shop_duels.csv`,
[set the opening](rpg_ws.md#choose-who-starts-a-shop-duel) for Narumi
to `760,Narumi,memory,opponent,48`. Leave Salida's row alone.

```sh
ninja pac
python tools/check_starter_duel.py C:/tools/melonDS.exe build/eur build/eur/pac
```

The [check](../../tools/check_starter_duel.py) starts two English New Games
in Windows melonDS 1.1, one per ROM. It checks both saved decks and the
collection, then uses the game's ARM save routines to stage a shop visit
in each temporary save. Both duels use the same edited ROM. The saved
profile determines which deck reaches the table. This skips the story
route to the shop and does not test the campaign's first duel.

The game sorts by internal card index before shuffling. With seed 48
the first visible card changes from Intercept Wave (`0x2279`) to
Gem-Knight Garnet (`0x22BD`). The next four cards stay the same and
both decks show 35 remaining. The ARM check also compares Narumi's
five hidden cards and checks the script's seed and turn option before
running the deal with Narumi as the starting side.

Restore `0x1B31` and `760,Narumi,memory,default,0`, run
`ninja pac-sha1`, then rerun configure with your original options.

### Borrow Narumi's deck for one duel

Set `STORY_MIRROR_NARUMI` to 1 in [story_duel.c](../../src/main/story_duel.c)
and run `ninja mod`. Challenge Narumi in the shop. The player borrows
her current deck for that encounter, including its marker, name and
language. Both duelists keep their own names, appearances and controls.
The normal turn selection and shuffle still apply.

For a reproducible hand, start with the original code and configure
only the [shop script](rpg_ws.md#choose-who-starts-a-shop-duel).
Keep the original deck files. Save your existing configure options.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/duel01.lzws ../mirror-test/RPG_SCRIPT_J/duel01.lzws
python tools/configure.py eur --rpg-ws ../mirror-test
ninja sha1
```

Set the switch to 1 and change Narumi's row in
`../mirror-test/RPG_SCRIPT_J/duel01.lzws/shop_duels.csv` to
`760,Narumi,memory,opponent,48`. Leave Salida's row alone.

```sh
ninja mod pac
python tools/check_shop_mirror.py C:/tools/melonDS.exe build/eur build/eur/mod build/eur/pac
```

The [check](../../tools/check_shop_mirror.py) creates an English New Game
and stages a shop visit as in the [starter test](#follow-a-starter-into-a-duel).
It runs the same script and profile against both ARM links. The original
hand starts with Intercept Wave. With the switch enabled, the player's
deck changes from Starter Deck (40 main, 15 side, four extra) to
Colorful Jurrac (40 main, no side, nine extra). Narumi keeps her five
cards. Salida's entire setup, both saved deck slots and the active
profile mode stay unchanged. These checks cover setup and the deal,
not post-duel saves.

In Windows melonDS 1.1 the modified PAC build shows Jurrac Stauriko,
Jurassic World, Hunting Instinct, Cold Wave and Heat Wave in that order.
Both decks show 35 remaining. Even with identical decks, the two
players receive different hands.

Reset the switch to 0 and restore `760,Narumi,memory,default,0`.
Run `ninja sha1 mod pac-sha1`, then restore your configure options.

### Deck filename index

**Verified on BYYP.** The deck editor changes the contents of the 305
members of `deck.pac`. The lookup in [deck_list.c](../../src/main/deck_list.c)
uses a separate pair in `bin.pac`. The literals at 0x0201818C and 0x02018190
point to the paths for `deck_fileidx.bin` and `deck_filename.bin`.
The 508-byte index holds 254 little-endian 16-bit offsets. Splitting
the name file at consecutive offsets yields 253 distinct NUL-terminated
ASCII stems. Appending `.ydc` and folding case finds every one in `deck.pac`.
The longest stem has 21 bytes, which fits the 32-byte path buffer with
`Deck/`, the extension and the terminating NUL.

**Edit the references.** After extracting the PAC members, export once.
The [editor](../../tools/deck_index.py) refuses to overwrite an existing CSV.

```sh
python tools/deck_index.py export extract/eur_pac/Data_arc_pac/bin extract/eur/files/Data_arc_pac/deck.pac extract/eur_pac/deck_index.csv
python tools/configure.py eur --deck-index extract/eur_pac/deck_index.csv
ninja pac-sha1
```

Keep the `index,stem` header and all 253 rows in index order, starting at
zero. Change only the stem. For example, set row 252 to `252,RTL015`
and run `ninja pac`. The loader now requests `Deck/RTL015.ydc` for that
index. Stems can repeat. Use ASCII letters, digits and underscores,
up to 22 bytes. The build preserves case and checks membership against
the rebuilt `deck.pac`, including when `--decks` is enabled on the same
configure command. It regenerates both binary tables and the final offset.
Restore the CSV and run `ninja pac-sha1` to verify the original image.

With Unicorn 2.1.4 installed, check the edited PACs against the mod link.

```sh
python tools/check_deck_index.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

[The CPU test](../../tools/check_deck_index.py) runs the linked path
formatter and `Deck_Load` for every CSV row. It supplies file bytes and
existence checks from the given ROM, then compares all three counts,
card lists and unused slots. It checks the missing-file fallback and
the [fixed paths](#names-shared-with-the-deck-list) for 286–300 separately.
The [starter deck replay](../code_progress.md#starter-decks-and-display-names)
uses two literal YDC paths independent of the filename index. It checks
the number of copies requested for each card across both decks.
Changing rows 0 and 252 in a combined build with `--decks` changed only
the two filename members. Restoring them reproduced the original ROM.
The [Narumi example](#change-narumis-opening-hand) follows a different
row through the first ten draws.

**Caller limits.** `DeckList_GetCount` returns 301. There are also 301
12-byte records in [`bin.pac/enemystatus.bin`](opponents.md), each starting with its
zero-based row number. The reader at 0x0201AE84 uses 12 times the mapped
index as a byte offset. The filename index instead ends at entry 253
with the text size 3,889. It has no entries for 254–285.

The two calls to `DeckList_GetFilePath` are at 0x0201804E and 0x02018AF4.
Overlay 7 splits the 49 pairs at 0x0209B760 into halfwords and maps each
with 0x02019CA4. All 98 mapped IDs have bit 15 clear. They take the
[`DuelSetup_SetOpponent`](../code_progress.md#partner-and-opponent-slots)
branch at 0x02018BD8 and map back to their original file indices, at most
252. The alternative at 0x0215AE68 and 0x0215AEC4 calls
[`Duelist_BuildOpponentWithDeck`](../code_progress.md#duelist-records)
at 0x02017FF8 with the low 15 bits of the ID. That value selects the
filename directly. The display name uses a separate mapping.

For comparison, the test feeds synthetic indices 253–285 through
0x02019CA4 and 0x02018BD8 with name and appearance setup stubbed.
Index 277 maps to zero. Indices 280 and 281 skip file lookup. The other
30 reach the path function with their original indices. The test stops
at function entry before reading a filename. It remains open whether
normal play supplies any of these 30 indices. Keep them out of the CSV.

#### Change Narumi's opening hand

To change one card in the same deck, [replace the first Fossil Dig
with Archfiend's Oath](../shift.md#play-archfiends-oath-from-the-shop)
and follow the AI decision on turn 1. To swap the whole deck, use
the filename index below.

Start from an unmodified [deck filename index](#deck-filename-index) CSV
with `--deck-index` configured and `ninja pac-sha1` passing. Change only
`22,RPG024_8_Narumi` to `22,WCS053_SinParadox`. This redirects every use of
row 22. The card contents in `deck.pac` and the opponent profile stay intact.

```sh
ninja pac
python tools/check_deck_index.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_deck_redirect.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The [deal check](../../tools/check_deck_redirect.py) compares the original
link with the edited NitroFS files. It rejects the original ROM as the edit,
a different target and any other file change. The longer stem adds two
bytes to `deck_filename.bin`. It also moves the offsets for row 23 onward
in `deck_fileidx.bin`. The control checks the next row after that move.

| Side | Original opening CIDs | Edited opening CIDs |
| --- | --- | --- |
| Player in both encounters | 8682, 8029, 8314, 6117, 8453 | unchanged |
| Narumi, row 22 | 9139, 8563, 8398, 8397, 6822 | 9232, 9041, 9041, 9041, 4930 |
| Salida Noula, row 23 | 7821, 6278, 6129, 5799, 5323 | unchanged |

For a second example set row 22 to `22,RPG026_8_Sarida`, run `ninja pac`
and add `--stem RPG026_8_Sarida` to the deal check. Both opponents now
draw the same hand. This test assumes 40 main cards, no alternate artwork
and a changed opening under the fixed seed. The CSV editor supports more
decks than this particular test. Restore the original row, run
`ninja pac-sha1`, then restore your original configuration options.

**What runs in ARM.** Both encounters start at the actor interaction
in `car01`. The VM checks flag 0x27E0. The test supplies Cancel or Duel
to the menu and acknowledges presentation commands. Cancel leaves the
story save unchanged. Duel writes variable 3 and requests `duel01`.
The [presentation and its shortcuts](rpg_ws.md#the-shop-duel-presentation)
lead to the same [command 0xA81](rpg_ws.md#deck-selection-in-0xa81).
The full presentation path runs the handler. The linked code reads
the player deck from a prepared profile, resolves the opponent, loads the
status and filename tables and reads the selected YDC through the PAC index.
The test supplies cartridge bytes and skips a cache sweep. It compares all
192 bytes per deck and checks that every other byte of the captured setup
stays the same, including the opponent and deck labels.

In overlay 3 the [recording stages](../shift.md#recording-and-reading-replay-decks)
pack and sort the decks by internal index before the shuffle. The check
compares that order and the full 0x338-byte setup copy. It follows 28
updates through ten draws and the start of the first turn, checking
both hands and remaining piles at each step. For a quick run without a PAC build,
`python tools/check_deck_redirect.py build/eur` makes the edit in memory.

**Limits.** The player profile uses `rpg003_4_uryu.ydc` in memory. The test
supplies the script entry points, transfers snapshots between stages and
sets seed `0x12345678` with the player going first. It skips menu input,
graphics setup and parts of the overlay transition.

#### Duel Narumi from the shop

This example makes the deck change visible without fixing the shuffle.
Start with the [deck filename index](#deck-filename-index) configured
and a clean `ninja pac-sha1`. Change only row 22 from `22,RPG024_8_Narumi`
to `22,RPG023_4_Rossi`. The two decks have 40 main cards each, with no
main card IDs in common. Narumi normally has nine extra cards. Rossi has
none.

```sh
ninja mod pac
python tools/check_deck_redirect.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --stem RPG023_4_Rossi
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

With the ARM check's fixed seed, row 22 now opens with 8358, 6999, 6999,
6642 and 4965. The player's hand and row 23 stay unchanged. Restore the
original row and run `ninja pac-sha1` after the comparison.

**Verified in standalone Windows melonDS 1.1.** The [driver](../../tools/check_melonds_shop.py)
signs an isolated English save at the return from shopping in `car01`.
It runs the appearance and option initializers, names the player and
installs the same player deck as the ARM test. Flags 0x27E0 and 0x2797
are set. Variable 3 and flag 0x2728 are clear. This bypasses earlier
story progression.

1. Choose Continue and Story. Close the shopkeeper's line with A.
2. Press A at the counter, move down twice to Duel and accept Narumi's
   invitation. Allow the pre-duel button challenge to finish without input.
3. Check Narumi's name, deck label and the number 1330 beside the trophy.
   On turn 1 after both opening hands, the upper-right extra deck on the
   lower screen shows a card back with a 9 in the original. The edited
   field shows an empty zone. The test requires the turn indicator and
   both main piles after the deal.
   A stall during field setup fails the test.

The live check leaves the seed and first turn to the game. It does not
identify hidden cards, verify an AI decision or finish the duel. To
change the trophy number independently, use the
[opponent status example](opponents.md#change-the-number-beside-narumis-trophy).

#### Change Salida Noula's deck in the shop

Start from the original [deck filename index](#deck-filename-index)
with `--deck-index` enabled and `ninja pac-sha1` passing. Leave Narumi
on row 22. Replace `23,RPG026_8_Sarida` with `23,RPG023_4_Rossi`.
This affects every use of row 23. Both decks have 40 main cards with
no main CIDs in common. Salida's original has three extra cards.
Rossi's has none.

```sh
ninja pac
python tools/check_deck_redirect.py build/eur --salida --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_salida.py build/eur --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --salida --rom build/eur/pac/yugioh2011_eur.nds
```

**Linked ARM check.** The [actor 4 menu](rpg_ws.md#the-shop-duel-presentation)
selects event 770 and participant 1031. The shorter filename moves
the start of row 24 from byte 387 to 386. Only the name and index
tables change in `bin.pac`. The loader reads the new YDC from the
original `deck.pac`. Only the opponent deck at `gDuelSetup + 0x54C`
can differ in the 0x7E8-byte setup. With seed `0x12345678`, Salida's
opening CIDs change from 7821, 6278, 6129, 5799, 5323 to 8358, 6999,
6999, 6642, 4965. The player's hand and Narumi's complete setup and
opening hand stay the same.

**First AI activation in ARM.** The [decision check](../../tools/check_salida.py)
gives Salida the first turn and fixes the seed to 201. After the draw
the original hand contains Future Fusion in slot 0 and Reinforcement of
the Army in slot 1. Salida activates Reinforcement of the Army. With
Rossi's deck she activates Terraforming from slot 3. The test checks the
six opponent cards, the same five player cards, the recorded choice and
the first activation event. This compares decks under the same AI rules.
To keep the deck fixed and change the first spell, [edit the AI rule](../shift.md#change-the-effect-mode-for-one-card).

**Windows melonDS 1.1.** The driver signs an isolated English save in
`car01` with 0x27E0 and 0x2728 set, 0x2797 clear and variable 3 set to
770. This starts at the counter facing Salida, bypassing the preceding
duel. Choose Continue and Story. Press A, move down once to Duel and
accept Salida's invitation. Let the turn order contest time out.
Both versions show Salida Noula, Picture Musketeers and 1240 beside
the trophy. On turn 1 the three-card extra deck becomes an empty zone.
The game chooses the seed and starting side. The live test stops after
the deal and cannot identify the hidden hand.

Restore `23,RPG026_8_Sarida`, run `ninja pac-sha1` and restore your
previous configuration options.

## Edit card properties in CSV

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Export once, then enable the CSV for the PAC build. The exporter refuses to
overwrite an existing CSV.

```sh
python tools/card_prop.py export extract/eur_pac/Data_arc_pac/bin2/card_prop.bin extract/eur_pac/card_prop.csv
python tools/configure.py eur --card-props extract/eur_pac/card_prop.csv
ninja pac-sha1
```

Edit the UTF-8 CSV and run `ninja pac`. The output ROM is
`build/eur/pac/yugioh2011_eur.nds`. Ninja generates
`build/eur/pac/generated/card_prop.bin` and uses it for this member of
`bin2.pac`. The extracted binary stays untouched. Run
`python tools/configure.py eur` to return to the binary inputs.

- Keep the header and all 4,305 rows. You may sort the rows. The writer
  places each record by `internal_id`, checks its `cid` against
  `card_intid.bin` and supplies the empty record 0.
- Enter ATK and DEF as displayed values in steps of 10 from 0 to 5100,
  or use `?`. The CSV keeps 46 unknown ATK and 35 unknown DEF values
  separate from zero in the original table.
- Type, attribute, icon and race use the enum suffixes in
  [card.h](../../include/card.h), such as `TUNER_EFFECT` and `QUICK_PLAY`.
  Numeric codes also work. Width checks cannot establish whether a
  particular combination is supported by the game.
- Leave `unk_04_0` and `unk_04_22` unchanged to preserve the unknown bits.

**Verified on BYYP.** Exporting and rebuilding the complete table produced
the original 34,448 bytes, and the repacked ROM passed SHA-1.

### Change a battle result with one ATK edit

In the [Last Turn battle](../shift.md#last-turn-with-a-defender), row 0
summons Gem-Knight Garnet (CID `0x22BD`, internal ID 3894). Its 1900 ATK
beats the local player's 1800 ATK defender. Lowering Garnet to 1800
changes **YOU LOSE** to **Draw** with the same signed save.

1. With the original build options, run `ninja sha1 mod`. Follow
   [the CSV steps](#edit-card-properties-in-csv) through `ninja pac-sha1`.
   Use a fresh CSV path if you already have edits. Keep the unmodified
   `build/eur/mod` link for the ARM code and the control ROM.
2. Run the control. Use the path to standalone Windows melonDS 1.1.

```sh
python tools/check_last_turn_battle.py build/eur/mod
python tools/check_melonds_replays.py C:/tools/melonDS.exe build/eur/mod --last-turn
```

3. In the exported CSV, change only `atk` from `1900` to `1800` on
   the row with CID `0x22BD`. Keep the IDs and all other columns intact.

```sh
ninja pac
python tools/check_last_turn_battle.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --garnet-atk 1800
python tools/check_melonds_replays.py C:/tools/melonDS.exe build/eur/mod --last-turn --rom build/eur/pac/yugioh2011_eur.nds --garnet-atk 1800
```

4. Restore 1900, run `ninja pac-sha1` and repeat the ARM check with
   `--rom` and without `--garnet-atk`. Restore your previous configure
   options and run `ninja pac-sha1` again on the original inputs.

`--rom` selects the card and deck data for recording and the ROM to play.
`--garnet-atk` sets the expected value. Omitting it on the edited build
fails at the current and base ATK check. The emulator test compares
the entire 65,536-byte save against the one prepared with the control
ROM before opening Records. Both recordings are 891 bytes. This makes
the example sensitive to the rules and data of the playback ROM.

| Garnet ATK | Winner against 1800 | Recording updates | Verified in |
| ---: | --- | ---: | --- |
| 1790 | Defender | 377 | ARM |
| 1800 | Draw | 375 | ARM and melonDS |
| 1810 | Attacker | 369 | ARM |
| 1900 | Attacker | 369 | ARM and melonDS |

To try the adjacent values, rebuild after each CSV edit and use the
same value for the ARM check. The screen check supports 1900 and 1800
for Garnet. Ryko still loses and Ranshin still draws in both control
battles. The 1800 edit changed only bytes `0x79B1` and `0x79B2` of
`card_prop.bin` in the ROM. It did not rebuild the sort order.
The test supplies the choices and deck setup. It does not test AI play.

## Edit pack slots and card passwords

The same converter reads `card_intid.bin` next to the input table to supply
the CID for each row. Neither of these two tables stores CIDs. Keep both
ID columns intact when editing or sorting.

```sh
python tools/card_prop.py export --table pack extract/eur_pac/Data_arc_pac/bin2/card_pack.bin extract/eur_pac/card_pack.csv
python tools/card_prop.py export --table pass extract/eur_pac/Data_arc_pac/bin2/card_pass.bin extract/eur_pac/card_pass.csv
python tools/configure.py eur --card-packs extract/eur_pac/card_pack.csv --card-passwords extract/eur_pac/card_pass.csv
ninja pac-sha1
```

You can select either table alone or combine both with `--card-props` in
one configure command. Use `ninja pac` after editing. Omitted options use
the corresponding binary members. The editable CSV files stay local.

- **Packs.** The suffixes in `rarity_0`, `pack_0`, `rarity_1` and `pack_1`
  identify the two [slots](#card_packbin-record). Keep `unk_2` and `unk_5`
  unchanged. The latter preserves bytes 5–7 as one little-endian integer.
  The converter checks byte widths. Pack selection also depends on the
  slot and the lookup rules below.
- **Passwords.** Use up to eight decimal digits. The exporter pads with
  leading zeros. In BYYP, 405 nonzero values need this padding.
  `00000000` disables the lookup. `Card_FindByPassword` returns the first
  match in internal ID order with a CID of at least `0xFA0`. The original
  table has 4,071 nonzero entries and 4,058 distinct values. Filtering by
  that CID threshold leaves one eligible entry per distinct value.

**Verified on BYYP.** Rebuilding the three CSV files together reproduced
every byte of `card_prop.bin`, `card_pack.bin` and `card_pass.bin` and passed
the full ROM SHA-1 check.

### Edit password costs

The cost table is independent of the password digits. Export its 4,305
nonzero internal IDs, change the `cost` column and keep both ID columns
intact. Record zero is implicit. The writer accepts unsigned 16-bit
values. BYYP uses 0, 150, 300, 600 and 1,000.

```sh
python tools/card_prop.py export --table pwcost extract/eur_pac/Data_arc_pac/bin2/card_pwcost.bin extract/eur_pac/card_pwcost.csv
python tools/configure.py eur --card-password-costs extract/eur_pac/card_pwcost.csv
ninja pac-sha1
```

After an edit, run `ninja pac`. The [ARM9 check](#check-card-table-lookups)
calls `Card_GetPasswordCost`, which loads the table, masks the high bits
of the internal ID, reads one halfword and frees the buffer.
Changing internal ID 245 (CID `0x0FA7`) from 1,000 to 1,234 changed one
halfword. The shifted ARM9 reader returned 1,234 and then 1,000 after
restoring the CSV. The full check covered all 4,306 records including zero.

### Buy a card at the edited price

Start with the [cost CSV](#edit-password-costs) and an unmodified build.
In the CSV change only `245,0x0FA7,1000` to `245,0x0FA7,1234`. Keep the
password and pack tables unchanged.

```sh
ninja pac
python tools/check_password_purchase.py build/eur build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
```

In **Duelist Menu → Password**, enter `89631139` and touch **OK**.
Use a test profile with Blue-Eyes White Dragon previously acquired,
zero copies and 1,234 DP. Check the price before accepting. After the
purchase, dismiss the message and touch the return arrow to save.
The [checker](../testing.md#check-a-password-purchase) creates that
profile, reads the offer and verifies one copy and zero DP on disk.

To test the same price with one DP missing, add `--case short` to the
command above. The message shows the full 1,234 DP price. Dismiss it,
check that the keypad still shows 1,233 DP and return to the menu.
The save should contain the original balance and collection.

To follow the decision in overlay 11, start at `Password_Submit` (`02144424`). It converts
the keypad digits, calls `Card_FindByPassword` and checks `Password_IsAvailable` before
`Password_GetPrice` at `021445F8` passes the CID to `Card_GetPasswordCost`. The update at
`02143D74` handles the [copy limit](#lower-the-password-copy-limit). The dialog setup at `02141708`
checks the balance. Calling the confirmation handler at `02141850`
alone would bypass that check.

Restore the original row and run `ninja pac-sha1`. To stop using the CSV,
rerun your original configure command without `--card-password-costs`.

### Recolor the password selection frame

Edit `PASSWORD_BUTTON_COLOR_1` and `PASSWORD_BUTTON_COLOR_2` in
[password_message.c](../../src/ov011/password_message.c). They set the
two base colors for the password dialog. Keep the indices at 1 and 2.
The main menu uses a different palette.

Each color packs three five-bit channels as `red | green << 5 | blue << 10`.
For a magenta pulse, replace `0x3DE0` and `0x7FE0` with `0x3C1F` and
`0x7C1F` respectively. The routine blends toward white at tick 16,
wraps at 32 and writes the base colors while closing.

```sh
ninja sha1
python tools/check_password_purchase.py build/eur --default-choice yes --cursor-y 0 --toggle --melonds C:/tools/melonDS.exe
# Apply both magenta colors.
ninja mod
python tools/check_password_purchase.py build/eur/mod --default-choice yes --cursor-y 0 --magenta --toggle --melonds C:/tools/melonDS.exe
# Restore 0x3DE0 and 0x7FE0.
ninja sha1 mod
```

Use the [same offer](#move-the-password-selection-frame) in both runs.
Look for a pink inner stripe on Yes and press Right to move it to No.
The outer edge stays cyan and the height stays the same. Decline the 1,000 DP offer and
check that the balance and collection stay intact.

### Move the password selection frame

Set `PASSWORD_CHOICE_CURSOR_Y` in
[password_message.c](../../src/ov011/password_message.c) to 3 to move
the cyan frame down three pixels. The default is 0. This adjusts the
three cursor sprites together. It leaves the Yes and No labels, touch
targets and the single OK button in place.

```sh
ninja sha1
python tools/check_password_purchase.py build/eur --default-choice yes --cursor-y 0 --toggle --melonds C:/tools/melonDS.exe
# Set PASSWORD_CHOICE_CURSOR_Y to 3.
ninja mod
python tools/check_password_purchase.py build/eur/mod --default-choice yes --cursor-y 3 --toggle --melonds C:/tools/melonDS.exe
# Restore 0.
ninja sha1 mod
```

With the [original initial choice](#start-password-offers-on-no),
enter `89631139` with 1,000 DP and Blue-Eyes White Dragon already
acquired. Check Yes first, then press Right to highlight No. The
frame should move horizontally without changing its height. Press A
to decline and check that all 1,000 DP remain. The cursor hides during
touch contact and on the hidden part of the confirmation blink.

Keep the frame within the dialog. The hardware stores only eight bits
of the vertical coordinate. Large offsets can wrap. The
[screen check](../testing.md#check-a-password-purchase) supports 0 and 3.

### Start password offers on No

In [password_dialog.c](../../src/ov011/password_dialog.c), set
`PASSWORD_DEFAULT_NO` to `TRUE`. The original value is `FALSE`.
This changes the highlighted button on an affordable offer. The game
still checks access, price, copy count and balance before opening it.
`Password_SetupMessage` clears the dialog, so `Password_OpenDialog`
sets the selection after that call.

```sh
ninja sha1
python tools/check_password_purchase.py build/eur --default-choice yes
# Set PASSWORD_DEFAULT_NO to TRUE.
ninja mod
python tools/check_password_purchase.py build/eur/mod --default-choice no --melonds C:/tools/melonDS.exe
python tools/check_password_purchase.py build/eur/mod --default-choice no --toggle --melonds C:/tools/melonDS.exe
# Restore FALSE.
ninja sha1 mod
```

With 1,000 DP and Blue-Eyes White Dragon already acquired but no copies
held, enter `89631139`. The price stays at 1,000 DP. Press A to decline
and keep the balance. In a separate run, press Right and then A to buy
one copy and finish with 0 DP. B alone cancels. Touching a button
selects it directly. See the [confirmation checks](../testing.md#check-a-password-purchase)
for input boundaries and save verification.

### Reserve DP after a password purchase

Set `PASSWORD_DP_RESERVE` in [password_keypad.h](../../include/ov011/password_keypad.h)
to 1. The default is 0. The value must be between 0 and 9,999,999.
`Password_OpenDialog` offers the card only when the player has at least
the listed price plus the reserve. It reads the price already loaded by
the keypad. The confirmation routine still charges just the listed price.
The copy limit and access checks run first.

```sh
ninja mod
python tools/check_password_purchase.py build/eur/mod --reserve 1 --melonds C:/tools/melonDS.exe
python tools/check_password_purchase.py build/eur/mod --reserve 1 --surplus --melonds C:/tools/melonDS.exe
```

Enter `89631139` in Password with Blue-Eyes White Dragon already acquired
and no copies held. At 1,000 DP the refusal now asks for 1,001 DP.
[Password_OpenDialog](../../src/ov011/password_dialog.c) and
[Password_SetupMessage](../../src/ov011/password_message.c) both use
`Password_RequiredDP()`. GAME 450 displays this minimum while GAME 449
still quotes the price. Neither message changes the stored price.
At 1,001 DP accept the 1,000 DP offer, leave the keypad and reload to
find one copy and 1 DP.
The [checks](../testing.md#check-a-password-purchase) use separate saves.
Restore 0 and run `ninja mod` again to remove the edit.

### Lower the password copy limit

In [password_keypad.c](../../src/ov011/password_keypad.c), set
`PASSWORD_COPY_LIMIT` to 3. It accepts 1 through `CARD_OWNED_MAX`
(default 9). This affects purchases by password only. Existing copies
stay in the collection. A player with two copies can buy a third.
At three or more, `Password_UpdateKeypad` opens message 13 before
the price and balance checks. A lower limit also applies to cards
acquired before the edit.

The original English and Spanish messages say nine even when the
limit changes. To avoid quoting a wrong count, edit GAME ID 7576
in a fresh [game text export](game_text.md#edit-a-table). The dialog
reads the ID at `02142380` through `GameText_Get` at `02142010`.

```sh
python tools/game_text.py export extract/eur_pac/Data_arc_pac/bin2 extract/password_notice --table game --language e
python tools/game_text.py export extract/eur_pac/Data_arc_pac/bin2 extract/password_notice --table game --language s
```

Replace only the `text` of ID 7576 in each file.

| File | Replacement |
| --- | --- |
| `game_e.jsonl` | You cannot buy any more copies of this card. |
| `game_s.jsonl` | No puedes comprar más copias de esta carta. |

```sh
python tools/configure.py eur --game-text extract/password_notice
ninja pac
python tools/check_password_purchase.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --limit 3 --melonds C:/tools/melonDS.exe
```

The [test](../testing.md#check-a-password-purchase) supplies three
Blue-Eyes White Dragons and 1,000 DP. Enter `89631139` to see the
refusal. The original offers the card at this count. Both canceling
that offer with B and acknowledging the refusal leave the saved
balance and collection unchanged. The English screen was checked
in melonDS. Spanish was checked in the rebuilt table. Other languages
retain their original text.

Restore `PASSWORD_COPY_LIMIT` to `CARD_OWNED_MAX`, rerun the previous
configure command without the notice directory, then run `ninja mod sha1`.

### Disable a password purchase

Set the price of ID 245 to `0` in the [cost CSV](#edit-password-costs)
and leave its password unchanged. Start with the same profile as the
[paid example](#buy-a-card-at-the-edited-price).

```sh
ninja pac
python tools/check_password_purchase.py build/eur build/eur/pac/yugioh2011_eur.nds --case zero --melonds C:/tools/melonDS.exe
```

Enter `89631139`. Eight crosses replace the digits and the game reports
that the card is unavailable even though Blue-Eyes is already known.
No copy is added and the 1,234 DP balance stays intact. The card's
pack data and password remain unchanged.

Restore `245,0x0FA7,1000` and run `ninja pac-sha1`.

### Require prior acquisition for passwords

By default, the password machine accepts a card if you have ever
acquired it or unlocked the [Card List](save.md#change-when-a-booster-gets-a-card-list)
of either associated pack. A pack being on sale does not unlock its list.
The default list threshold is 80%.

To make passwords a way to replace cards you once had, set
`PASSWORD_REQUIRE_ACQUIRED` to `TRUE` in
[password_access.c](../../src/ov011/password_access.c). This changes
`Password_IsAvailable` at `02144530`. A card with zero copies can still
qualify. Price, balance and copy limits still apply.

Keep the original data. Build the change and compare the two ROMs.

```sh
ninja mod
python tools/check_password_purchase.py build/eur --access original --melonds C:/tools/melonDS.exe
python tools/check_password_purchase.py build/eur/mod --access restricted --melonds C:/tools/melonDS.exe
python tools/check_password_purchase.py build/eur/mod --access known --melonds C:/tools/melonDS.exe
```

Each [test](../testing.md#check-a-password-purchase) enters `89631139`
with Card List 32 unlocked, zero copies and 1,000 DP. The original
offers Blue-Eyes White Dragon even on first acquisition. The edit
refuses that purchase. With the acquired flag set, the edited game
offers the card again and saves one copy and zero DP.

Restore `PASSWORD_REQUIRE_ACQUIRED` to `FALSE` and run `ninja mod sha1`.

## Edit pack names and descriptions

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Export the seven languages from `bin.pac` into a fresh directory, then
check the unmodified ROM.

```sh
python tools/pack_text.py export extract/eur_pac/Data_arc_pac/bin extract/eur_pac/pack_text
python tools/configure.py eur --pack-text extract/eur_pac/pack_text
ninja pac-sha1
```

Append `--language s` to the export command for Spanish alone. Open
`pack_text_s.jsonl` as UTF-8. Edit the `name` and `description` fields of
an existing row. For example, a synthetic row could read

```json
{"id": 1, "name": "Pack A", "description": "First line\nSecond line"}
```

Run `ninja pac`. For this edit Ninja rebuilds `pack_indxspa.bin`,
`pack_namespa.bin` and `pack_descspa.bin` under `build/eur/pac/generated/`,
then repacks `bin.pac` and the ROM. Keep all 97 IDs (0–96) exactly once,
including empty slots. The tool sorts by ID. Configure accepts a subset
of languages. Run it again when adding or removing files. Include
[`--card-packs`](#edit-pack-slots-and-card-passwords) in the same command
to edit which cards appear in each pack.

**Verified layout.** Each `pack_indx<suffix>.bin` is 776 bytes. The 97
pairs of little-endian 32-bit offsets start at (0, 0). The first word
indexes `pack_name<suffix>.bin`, the second `pack_desc<suffix>.bin`.
ID 96 has its own pair. The two file lengths give the ends of its
strings. Each string has a NUL terminator and zero padding to a multiple
of four bytes. Empty strings occupy four bytes.

[PackText_Load](../../src/main/card.c) loads all three files.
`PackText_LoadNames` loads just the first two. `PackText_GetName` and
`PackText_GetDesc` add the corresponding [PackIndexEntry](../../include/card.h)
offset to the loaded base. In order, the suffix table at `0x0209D2F8`
maps `j e g f i s k` to `jpn eng ger fra ita spa kor`. It also lists
`RUBI`, for which BYYP has no pack files. The [tutorial codecs](tutorial.md#binary-layout)
reproduce all 21 original members.

### Names shared with the deck list

ID 0 has empty strings. IDs 82–96 have empty descriptions in every
language. Their names match 15 [GAME strings](game_text.md) in all
seven languages, including empty Korean entries. To rename one in
both places, edit the corresponding IDs below and configure with both
`--pack-text` and `--game-text`. The two sources remain independent.

| Pack ID | Deck list index | GAME ID | Pack ID | Deck list index | GAME ID | Pack ID | Deck list index | GAME ID |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 82 | 286 | 2466 | 87 | 291 | 2474 | 92 | 296 | 2468 |
| 83 | 287 | 2473 | 88 | 292 | 2467 | 93 | 297 | 2479 |
| 84 | 288 | 2469 | 89 | 293 | 2471 | 94 | 298 | 2478 |
| 85 | 289 | 2472 | 90 | 294 | 2470 | 95 | 299 | 2476 |
| 86 | 290 | 2465 | 91 | 295 | 2475 | 96 | 300 | 2477 |

**Verified on BYYP.** In overlay 23, the code at `0x0214E870` obtains
a deck filename using `func_020180e8(i)`, calls `Deck_Load` and requests
pack name `82 + i` at `0x0214E89C`. [DeckList_GetFilePath](../../src/main/deck_list.c)
uses the same file table at `0x020A9FDC` for indices 286–300.
`DeckList_GetName` uses the 15 GAME IDs in
[gDeckNameIds286To300](../../src/main/duelist_tables.c) at `0x0209B724`. Comparing the
strings at these offsets verified the mapping.

The overlay checks the name length against 56 bytes at `0x0214E8A8`
and shortens longer names with two periods. Keep names within that
budget for this screen, especially in multibyte encodings. Other
screen limits remain open. Check wrapping and truncation in-game.

## Edit genres and links

Export both tables from the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
The converter reads `card_intid.bin` from the same directory.

```sh
python tools/card_prop.py export --table genre extract/eur_pac/Data_arc_pac/bin2/card_genre.bin extract/eur_pac/card_genre.csv
python tools/card_prop.py export --table link extract/eur_pac/Data_arc_pac/bin2/card_link.bin extract/eur_pac/card_link.csv
python tools/configure.py eur --card-genres extract/eur_pac/card_genre.csv --card-links extract/eur_pac/card_link.csv
ninja pac-sha1
```

These options work independently and alongside the other three card CSVs.
After editing, run `ninja pac`. Run `python tools/configure.py eur` to
switch back to the extracted binaries.

**Genres.** Keep `internal_id` and `cid` intact. The `genres` column lists
distinct bit numbers separated by spaces. Leave it empty for no flags.
For example, `0 31 32 63` sets the lowest and highest bits of each of the
two words read by `Card_GetGenres`. `Card_HasGenre` selects the word with
integer division by 32 and the bit with the low five bits of the number.
In BYYP, 3,910 cards have at least one flag. Only bits 0–44 occur.
The meanings of the individual flags are open.

The [card panel](../arm9_main.md#card-panel-icons) scans only 35
of the 64 bits. In background mode, read 35 little-endian words at
0x0209b984. For each set bit, the **position** of that word plus two
selects the `eff16` filename. Stop after six icons. In sprite mode
this part of the function sets slots 7 and 8 instead.

A separate Unicorn replay ran 0x020220a6–0x020221a8 in
`CardInfo_DrawStats` with the CID in r5. It used the linked
`Card_GetGenres` and supplied the eight requested bytes at
`File_ReadPart`. It compared each loader request and the two map rows
starting at screen offset 0x500, including the cleared unused cells.
Individual probes of all 64 bits and a sweep of 4,305 CIDs gave the
same result on the base, `shift` and `shift-ov003` links. Across the
real records, 467 cards select no icons, 24 exceed the six-slot limit
and the loop makes 8,278 requests covering every file from 02 to 36.

The [full statistics replay](../arm9_main.md#card-panel-statistics)
now follows these requests through the actual loaders. It also checks
the entire map, level tiles, text arguments and sprite slots.

For a reproducible edit, add bit 2 to internal ID 3598 (CID 0x215B).
In the exported CSV, replace the row with the following one.

```csv
3598,0x215B,2 1 10 20 33 37 39 40 41 42 43 44
```

This changes one byte at offset 0x7070 in `card_genre.bin`.
In the same three links, running the loop with the actual icon loader
changed the six `eff16` numbers from 05, 08, 09, 19, 31, 32 to
02, 05, 08, 09, 19, 31. The six tile and palette destinations stayed
fixed. Removing the added bit and repacking reproduced the original
99-member `bin2.pac`. These checks cover the isolated loop in memory.

**Links.** Keep one row per `index` from 0 to 1902. The game scans a fixed
number of records. Sorting the CSV preserves the original lookup order.
The source `cid` and any direct target CID must exist in the ID table.
Set `kind` and `target` together according to the [lookup ranges](#card_linkbin).

| Kind | CSV target | Example |
| --- | --- | --- |
| `name` | Suffix of a `Card_IsNamed` function in `sNameChecks`, or its index 0–12 | `BlueEyesWhiteDragon` |
| `archetype` | Suffix of an `ARCHETYPE_` constant, or its index 0–111. The writer adds 13. | `TOON` |
| `group` | Shared group number 125–158 | `139` |
| `cid` | Card ID in decimal or hexadecimal | `0x0FA7` |

Names come from [card.c](../../src/main/card.c) and
[card_archetype.h](../../include/card_archetype.h). A numeric index
also works for unnamed archetypes. The converter validates the layout
and IDs. The [Incubator example](#link-incubator-to-blue-eyes-white-dragon)
also checks the resulting list in Deck Construction.

**Verified on BYYP.** The 1,903 links have 1,523 distinct source CIDs.
Rebuilding all five CSVs together reproduced the original binaries,
including the 34,448 genre bytes and 7,612 link bytes. The ROM passed
SHA-1.

### Link Incubator to Blue-Eyes White Dragon

Use `add-link` to connect two base CIDs without dropping an existing
group. One direct record works in both directions. Start with the
[extracted members](pac.md#build-a-rom-from-the-extracted-members),
stock code and fresh CSV filenames. Run from the repository root.

```sh
python tools/card_prop.py export --table link extract/eur_pac/Data_arc_pac/bin2/card_link.bin extract/eur_pac/links.csv
python tools/configure.py eur --card-links extract/eur_pac/links.csv
ninja pac-sha1
python tools/card_prop.py add-link extract/eur_pac/links.csv extract/eur_pac/Data_arc_pac/bin2/card_intid.bin extract/eur_pac/linked.csv 7315 0x0FA7
python tools/configure.py eur --card-links extract/eur_pac/linked.csv
ninja pac
python tools/check_card_links.py build/eur --blue-eyes build/eur/pac/yugioh2011_eur.nds
```

The [editor](../../tools/card_link.py) writes a new CSV. Use decimal or
hexadecimal CIDs. For another pair, pass the last output as the next
input and choose a new output file. The example check expects exactly
one edit on the stock ROM.

**How the slot is chosen.** Incubator (7315) belongs to group 152 with
25 other cards. Keep that row. The [lookup](../../src/main/card.c) skips
the current record when finding peers in a group. A group with a single
record therefore returns no peers. BYYP has 18 such groups. The command
takes the lowest available record index, even if the CSV was sorted.
For this example, only three bytes change in the entire ROM.

| Index | Original row | Edited row |
| --- | --- | --- |
| 945 | `945,0x1C10,group,128` | `945,0x1C93,cid,0x0FA7` |
| 1028 | `1028,0x1C93,group,152` | Unchanged |

The editor rejects self-links, unknown CIDs, alternate artwork, direct
pairs in either direction and cards already in the same group. It stops
when no single-member groups remain. Name and archetype rules can still
make a pair appear together. The game removes duplicate CIDs before
display. Check the [buffer and row limits](#card_linkbin) before adding
links to a large list.

**Verified on BYYP.** The [ARM check](../../tools/check_card_links.py)
compares the ROM byte for byte with the expected record change. Incubator
gains Blue-Eyes (4007) and keeps all three earlier links in the test
profile. Blue-Eyes and its alternate artwork 0x0ED8 both find Incubator.
Clearing discovery bit 0 for Blue-Eyes hides it again. The list for
Scatter Burst stays unchanged. With its two peers enabled, CID 7184
still finds 7169 and 7189 after giving up its single-member group.

On Windows, append `--melonds path/to/melonDS.exe` to the last command
to check the edited ROM with a temporary English save. In Deck
Construction, select "A" Cell Incubator in the collection, press A and
choose the third action. Blue-Eyes appears first and pressing Down
selects Alien Grey. The reverse lookup was checked in ARM.

To restore the original build, run `python tools/configure.py eur`
and `ninja pac-sha1`. Both CSVs remain available for further edits.

## Edit card names and descriptions

Start from the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Export into a fresh directory. This writes one UTF-8 JSON Lines file per
language and refuses to overwrite an existing export.

```sh
python tools/card_text.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/text
python tools/configure.py eur --card-text extract/eur_pac/text
ninja pac-sha1
```

For just Spanish, add `--language s` to the export command. Configure
uses the `card_text_<L>.jsonl` files present in that directory. Run it
again when adding or removing languages. You can combine `--card-text`
with the CSV options above. Use `ninja pac` after editing and
`python tools/configure.py eur` to return to the binary inputs.

Each file has 4,305 lines. Edit `name` and `description` inside each JSON
object. Keep `internal_id` and `cid` unchanged. The writer builds the index
in internal ID order even if you sort the lines. Preserve escaped line
breaks (`\r\n` and occasional `\r`), special bytes and Japanese ruby markup.
To change the order after renaming a card, edit the [sort CSV](#edit-card-name-order) too.
`Card_GetName` takes the names of Terrorking Salmon, D.D. Trainer and Abare
Ushioni from [game text IDs 0xC58–0xC5A](game_text.md#which-file-to-edit).

**Verified layout.** Each text file starts with four zero bytes. Entry 0
starts at offset 4 and contains another four zero bytes. Card 1 starts at
offset 8. Every string has a terminator and zero padding up to the next
four-byte boundary. The last index pair holds the lengths of both files.
`Card_GetName`, `Card_GetDesc`, `Card_GetRubyName` and `Card_GetRubyDesc`
subtract adjacent offsets to get the padded read size. The converter
checks those sizes against the corresponding buffers in `include/card.h`.

| Field | Buffer | Largest padded read in BYYP |
| --- | ---: | ---: |
| Name except ruby | 80 bytes | 68 bytes |
| Ruby name | 2,048 bytes | 112 bytes |
| Description except ruby | 2,048 bytes | 832 bytes |
| Ruby description | 2,048 bytes | 1,200 bytes |

The eight sets of names, descriptions and indexes reproduced all 24
files byte for byte. The full ROM passed SHA-1 with all five card CSVs
enabled at the same time. Buffer checks do not test how edited text
wraps or which characters the game can display.

### Shorten one description and check the next offsets

The [Graceful Charity example](../shift.md#match-the-description-to-the-draw-count) changes
one English description along with the rule in overlay 3. The padded
record for internal ID 625 at byte 84,264 shrinks from 72 to 36 bytes.
All later description offsets, including the final length, decrease by
36. For example, Pot of Greed (ID 649) moves from 87,936 to 87,900
with its text intact. All name offsets and the other languages stay
unchanged. The outer `bin2.pac` still fits in the same space.

## Edit card name search keys

Export the [extracted members](pac.md#build-a-rom-from-the-extracted-members)
to a fresh directory. The nine JSON Lines files each rebuild two tables
without binary templates. To export Spanish alone, append `--language s`
to the first command.

```sh
python tools/card_kana.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/kana
python tools/configure.py eur --card-kana extract/eur_pac/kana
ninja pac-sha1
```

In `card_kana_s.jsonl`, find the row for card 245.

```json
{"internal_id": 245, "cid": "0x0FA7", "first": "D", "second": "r"}
```

Change `first` and `second` to `Z` and `a` and run `ninja pac`.
Keep IDs 1 through 4,305 in order and retain the CID strings checked
against `card_intid.bin`. Each key occupies a little-endian 16-bit word
at twice the internal ID in its own file. Both tables start with a
reserved zero word. An empty string encodes zero.

* The Western tables accept printable ASCII. The keys can differ from
  the name. For instance, Spanish ID 342 starts with “Má” and uses “Ma”.
* Japanese, ruby and `base` accept hiragana (CP932 0x829F–0x82F1) and
  the long vowel mark (0x815B). Read the high byte first to decode a word.
* The Korean table accepts printable ASCII and preserves two other
  observed words as literal strings `0x8145` and `0x83B6`.

The eight [suffixes](#language-suffixes) select `card_kana1_<L>.bin`
and `card_kana2_<L>.bin`. The `base` file controls `card_kana.bin` and
`card_kana2.bin`. They match the Japanese and ruby pairs in BYYP but
can be edited independently. Omitted pairs use extracted files. Rerun
configure after adding or removing JSON Lines files. Combine the option
with `--card-text` and `--card-sort` to edit names and order separately.
Restore the original keys and run `ninja pac-sha1` to check the result.

### How the game groups keys

Overlay 3 loads both localized tables at 0x021751CC. In case 0x51
at 0x021752DC, it compares the first group with the byte at offset
0x148 and counts matching cards by second group in the halfword array
at 0xD4. Both readers (0x021745BC and 0x02174638) use
`Card_GetPropIndex` to index the tables and call 0x021744DC.

ASCII letters map to groups 1 through 26 regardless of case via
0x0226C7B0. The two-byte lookup searches 178 entries via 0x02292338.
Japanese applies another mapping at 0x02292344. Korean uses 16
thresholds at 0x0226C6AC instead. Overlay 8 also loads the explicit
Japanese first table at 0x02155C2C. No reader for `base` is confirmed.

**Verified on BYYP.** Building all 18 files together with the 16 name
order tables reproduced the ROM exactly. The Spanish edit changed only
word 245 in the two Spanish search tables in `bin2.pac`. The
[ARM check](#check-card-table-lookups) returned groups 26 and 1
instead of 4 and 18 on the base, `shift` and `shift-ov003` links.
Restoring the JSON restored the original groups and ROM.

### Find a card in Duel Puzzle

To put Blue-Eyes White Dragon under **Za** in two languages, export
both English and Spanish using the [search key editor](#edit-card-name-search-keys).
Use the same directory for both exports. Configure the build after both
files are present. In row 245, set `first` to `Z` and `second` to `a`
in both files. The original pair is `Bl` in `card_kana_e.jsonl` and
`Dr` in `card_kana_s.jsonl`. Leave the name and sort order unchanged.

```sh
ninja pac
python tools/check_card_tables.py build/eur --selection original --melonds C:/tools/melonDS.exe
python tools/check_card_tables.py build/eur --selection edited --rom build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
```

For Spanish, use the same ROMs and add `--language SP` to the emulator
commands. The test sets the firmware and the temporary profile to
Spanish. It opens **Menú de Duelista → Duelo de Puzle → Mi proyecto →
Nuevo** and chooses **Selec. carta** on the empty hand.

```sh
python tools/check_card_tables.py build/eur --selection original --melonds C:/tools/melonDS.exe --language SP
python tools/check_card_tables.py build/eur --selection edited --rom build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe --language SP
```

| Spanish search | Original | Edited |
| --- | --- | --- |
| Dr | Dragón Blanco de Ojos Azules | No cards |
| Du | Duende Místico | Duende Místico |
| Za | Zanki | Dragón Blanco de Ojos Azules, Zanki |
| Zo | Zoa | Zoa |

The ARM test checks these lists with five acquired cards. The Spanish
melonDS test follows **Za** and confirms that the first card enters
the hand. The card still has its original Spanish name.

On the English test save, open **Duelist Menu → Duel Puzzle → My Edit →
NEW**. Press A on the empty hand, choose **Select Card**, then select
**Z** and **A**, confirming each letter. The original ROM shows only
Zanki. The edit adds Blue-Eyes before Zanki. Confirm the first result
to put it in the hand. The [test](../testing.md#check-duel-puzzle-search)
stops before saving the puzzle.

Restore both original pairs and run `ninja pac-sha1`. Reconfigure
without `--card-kana` to use the extracted members again.

## Edit card name order

The CSV row order sets the order displayed by the two name lookups.
Export from the [extracted members](pac.md#build-a-rom-from-the-extracted-members)
into a fresh directory. Check an untouched export first.

```sh
python tools/card_sort.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/sort
python tools/configure.py eur --card-sort extract/eur_pac/sort
ninja pac-sha1
```

Move whole rows in `card_sort_s.csv` for Spanish. Each row contains
the decimal `internal_id` and `cid` from the corresponding
[card text record](#edit-card-names-and-descriptions). The first row
after the header is position 1. Keep each of the 4,305 pairs exactly
once. Position 0 stays reserved. Run `ninja pac` after edits.

The exporter checks that both tables are exact inverses before writing.
The build checks the pairs against `card_intid.bin` and emits
`card_sort_<L>.bin` (ID to position) and `card_sort2_<L>.bin` (position
to ID). Neither binary sort table is needed as a template. The game has
eight [suffixes](#language-suffixes). Japanese and ruby start identical
but can be edited independently. No collation rules are inferred.

Use `--language s` on export to select Spanish alone. Configure picks
up supported CSV files in the chosen directory. Run it again after
adding or removing a language. Omitted languages use the original
extracted tables. Combine `--card-sort` with `--card-text` to edit the
names and their order together. Run `python tools/configure.py eur`
to restore the default binary inputs.

### Change the order in All Cards

Use a fresh export directory and the original build. To edit just
the English order, export one language.

```sh
python tools/card_sort.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/sort-e --language e
```

In `sort-e/card_sort_e.csv`, swap the first two data rows. Keep
the header and all later rows in place. The file should now start with

```csv
internal_id,cid
2503,7315
2334,7128
2242,6994
```

```sh
python tools/configure.py eur --card-sort extract/eur_pac/sort-e
ninja pac
python tools/check_card_order.py build/eur build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
```

Open **Duelist Menu → Card List → All Cards**. The
[check](../testing.md#check-the-all-cards-order) supplies an English
profile with four acquired cards. The initial setting groups cards by
frame and uses name order within a frame. Tap the sort icon above
the rows and select **ABC** to use name order alone.

| Setting | Original | Edited |
| --- | --- | --- |
| Initial | Dragon, Breeding Device, Incubator, Scatter Burst | Dragon, Incubator, Breeding Device, Scatter Burst |
| ABC | Breeding Device, Incubator, Scatter Burst, Dragon | Incubator, Breeding Device, Scatter Burst, Dragon |

Here Dragon means Blue-Eyes White Dragon. The other three names start
with `"A" Cell`. Tap the second row in ABC order to verify its detail
panel now shows Breeding Device. Changing a card's name in the text
files does not automatically move it in this list.

Undo the swap and run `ninja pac-sha1`, or restore the original
configure options and run `ninja pac-sha1` to use the binary tables.

### Swap Spanish rows across frames

Export only the Spanish tables to a separate directory.

```sh
python tools/card_sort.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/sort-s --language s
```

Swap the first two data rows in `sort-s/card_sort_s.csv`. Keep both
columns together and leave all later rows in place.

```csv
internal_id,cid
1387,5839
3391,8315
1848,6443
```

```sh
python tools/configure.py eur --card-sort extract/eur_pac/sort-s
ninja pac
python tools/check_card_order.py build/eur build/eur/pac/yugioh2011_eur.nds --language SP --melonds C:/tools/melonDS.exe
```

In **Menú de Duelista → Lista Cartas → Todas las cartas**, the initial
order stays the same. `"C" Negra Brillante` is an Effect Monster and
`¡¡Huracán Ojama Delta!!` is a Spell, so frame order takes precedence
over their name ranks. The English example swaps two Spells.

Select **ABC**. The original list starts with `"C" Negra Brillante`.
The edited list starts with `¡¡Huracán Ojama Delta!!`. Tap the second
row to see `"C" Negra Brillante` in the detail panel. In both ABC lists,
`¡Aparece un Rival!` and `Dragón Blanco de Ojos Azules` remain third
and fourth. Undo the swap, run `ninja pac-sha1` and restore your
previous configure options.

### Open All Cards in ABC order

To start in alphabetical order without changing any ranks, edit
[card_list_view.c](../../src/ov008/card_list_view.c). Set
`ALL_CARDS_SORT_MODE` to `SORT_BY_NAME` and leave the sort CSVs alone.
Use an original build in `build/eur` as the control.

```sh
ninja mod
python tools/check_card_order.py build/eur --initial-abc build/eur/mod --melonds C:/tools/melonDS.exe
```

Open **Duelist Menu → Card List → All Cards** on the English test
profile. The three "A" Cell spells now precede Blue-Eyes White Dragon
without touching the sort icon. Breeding Device comes first and
tapping the second row shows Incubator. Individual booster lists
still start in frame order.

`CardList_InitView` builds the rows, sets the initial order and clears
the seven filters for the Card List slot. It keeps acquisition grouping
enabled for booster lists. The [ARM check](../testing.md#check-the-all-cards-order)
also compares all 50 rows of pack 32 before and after the edit.
Restore `SORT_BY_FRAME` and run `ninja mod sha1`.

### Hide spent cards in All Cards

Set `ALL_CARDS_OWNED_ONLY` to `TRUE` in
[card_list_build.c](../../src/ov008/card_list_build.c). Leave the initial
frame filter off. The original **All Cards** view lists every card
marked as acquired, including cards whose last copy was spent. The edit
keeps rows with at least one copy before sorting and filtering.

```sh
ninja mod
python tools/check_card_order.py build/eur --owned-only build/eur/mod --melonds C:/tools/melonDS.exe
```

The English profile has three "A" Cell Spells and a history entry for
Blue-Eyes White Dragon with zero copies. Open **Duelist Menu → Card List
→ All Cards**. The first three rows show the Spells and the fourth is
blank. Switching to ABC preserves the set. Acquiring two copies of
Blue-Eyes brings it back as a single row in the [ARM test](../testing.md#check-the-all-cards-order).

If no copies remain in the entire collection, the edit keeps the
original history so the player can still browse it. A profile without
any history still has zero rows. The edit leaves booster lists and
the two other row builders unchanged.

| Function | Which cards it lists | Second counter |
| --- | --- | --- |
| `CardList_BuildPackRows` | Acquisition history for pack 0 or the contents of a specific booster | Rows |
| `CardList_BuildCollectionRows` | Owned or previously acquired cards | Copies |
| `CardList_BuildModeRows` | The same collection with profile mode restrictions | Copies |

Mode 0 excludes Speed Spells. Mode 1 excludes other Spells. The high
bit of the profile mode bypasses these restrictions. All three paths
still run the original cleanup for the 74 excluded IDs. To restore
the original view, set `ALL_CARDS_OWNED_ONLY` to `FALSE` and run
`ninja mod sha1`.

### Show only missing cards in a booster

Set `CARD_LIST_MISSING_ONLY` to `TRUE` in
[card_list_filter.c](../../src/ov008/card_list_filter.c).
Leave the other list options at their defaults. Use an original
build in `build/eur` as the control.

```sh
ninja mod
python tools/check_booster_order.py build/eur build/eur/mod --missing-only --melonds C:/tools/melonDS.exe
```

Open **Duelist Menu → Card List → RISE OF DESTINY**. The test unlocks
this list in a temporary English profile with 42 of its 53 cards
acquired. In frame order the first two rows are Woodborg Inpachi and
A-Team: Trap Disposal Unit. The list omits Harpie Girl. Switch to
**ABC** to sort the same 11 missing cards by name.

The game first applies the player's filters. The option then copies
only cards never acquired into the visible list. If the current result
has no missing cards, it stays intact. A complete booster still shows
all 53 cards in this example. With the Normal Monster filter active,
it shows the two matching monsters instead.

`Card_WasAcquired` checks acquisition history. Using up the last copy
does not put a card back on the missing list. The [ARM check](../testing.md#check-missing-cards-in-a-booster)
covers that case, the complete booster and All Cards. Restore
`FALSE` and run `ninja mod sha1`.

### Show missing cards first in a booster

Set `CARD_LIST_MISSING_FIRST` to `TRUE` in
[card_list_settings.c](../../src/ov008/card_list_settings.c). Keep
the default sort mode and card data. Start with a matching base.

```sh
ninja mod
python tools/check_booster_order.py build/eur build/eur/mod --melonds C:/tools/melonDS.exe
```

Open **Duelist Menu → Card List → RISE OF DESTINY**. The temporary
English profile has acquired 42 of the 53 cards in this booster.

| View | Original | Edited |
| --- | --- | --- |
| First Normal Monster | Harpie Girl | Woodborg Inpachi |
| Second Normal Monster | Woodborg Inpachi | Harpie Girl |
| First card in ABC | Astral Barrier | Astral Barrier |

The original frame order uses name ranks within each frame, even for
missing cards. The edit moves cards never acquired to the front of
**each frame**. Woodborg Inpachi shows a card back. Tap the second
row to see Harpie Girl, then select **ABC**. All Cards keeps its
original order.

The switch uses `Card_WasAcquired`. A card with zero copies still
counts as acquired if its acquisition flag is set. The normal booster
comparison handles different frames and ties within each subgroup.
The [test](../testing.md#check-missing-cards-in-a-booster) enables
the booster in a temporary save. The game still uses the original
unlock rules. Restore `FALSE` and run `ninja mod sha1`.

### Break frame ties by CID

Set `CARD_LIST_FRAME_THEN_CID` to `TRUE` in
[card_list_sort.c](../../src/ov008/card_list_sort.c). Keep the original
sort CSVs and the default frame setting. Start from a matching base.

```sh
ninja mod
python tools/check_card_order.py build/eur --frame-cid build/eur/mod --melonds C:/tools/melonDS.exe
```

Open **Duelist Menu → Card List → All Cards**. Blue-Eyes White Dragon
stays first. The three `"A" Cell` Spells now follow in ascending CID
order, Scatter Burst (6994), Breeding Device (7128) and Incubator (7315).
Choose **ABC** to see Breeding Device, Incubator and Scatter Burst
followed by the Dragon, just as on the original ROM.

The switch skips the name comparison in frame mode for the Card List
slot when acquisition grouping is off. Other screens using this slot
with the same settings can also see the change. Booster lists turn
grouping on before the first sort. The pack number is only stored
afterwards, so it cannot identify that first sort reliably.
The [ARM check](../testing.md#check-the-all-cards-order) compares all
50 rows of pack 32 and checks the other four slots. Restore `FALSE`
and run `ninja mod sha1`.

### Open All Cards with spells only

Set `ALL_CARDS_FRAME_FILTER` to `CARD_FRAME_SPELL` in
[card_list_view.c](../../src/ov008/card_list_view.c). Leave
`ALL_CARDS_SORT_MODE` at `SORT_BY_FRAME`. This changes the initial
selection in **Duelist Menu → Card List → All Cards**. The collection
and individual booster lists stay intact. Use the original build as
the control and leave the card tables unchanged.

```sh
ninja mod
python tools/check_card_order.py build/eur --spells build/eur/mod --melonds C:/tools/melonDS.exe
```

On the English test profile the three "A" Cell spells fill the first
three rows. The fourth row is empty. Select ABC and tap the second row.
Incubator appears and Blue-Eyes White Dragon stays hidden. To show
all cards on entry again, restore `FILTER_OFF` and run `ninja mod sha1`.

[CardList_SetFilter](../../src/ov008/card_list_settings.c) writes one
signed halfword per filter. Each of five lists has seven slots. Slot 1
selects the frame. The spell frame is 7 and the disabled value is -1.
The [ARM test](../testing.md#check-the-all-cards-order) clears the
filters and applies the spell filter again through the internal menu
command. To clear the filter in game, enable the optional shortcut below.

### Separate Speed Spells from other Spells

Set `CARD_LIST_SEPARATE_SPEED_SPELLS` to `TRUE` in
[card_list_match.c](../../src/ov008/card_list_match.c). This changes the
Spell filter wherever the game uses `CardList_MatchesFilters`. It keeps
Speed World in the Spell results because the game excludes that card
from [the Speed Spell group](../../src/main/card_archetype.c).

For the example, also [open All Cards with spells only](#open-all-cards-with-spells-only)
by setting `ALL_CARDS_FRAME_FILTER` to `CARD_FRAME_SPELL` in
[card_list_view.c](../../src/ov008/card_list_view.c).

```sh
ninja mod
python tools/check_card_order.py build/eur --spells build/eur/mod --separate-speed-spells --melonds C:/tools/melonDS.exe
```

The test profile adds Speed Spell - Gold Sarcophagus to the four cards
in the previous example. In All Cards, the three "A" Cell Spells fill the
first three rows and the fourth stays blank, including after switching
to ABC. Clearing the filter restores all five cards in the ARM test.

Each selected filter must pass. Slot 1 accepts frame numbers and four
extra choices. The table shows which results change for CID 3574.

| Slot 1 value | Choice | Original | Edited |
| --- | --- | --- | --- |
| 7 | Spell | Included | Hidden |
| 20 | Speed Spell | Included | Included |
| 0xF0 | Normal or Effect Monster | Hidden | Hidden |
| 0xF1 | Spell or Trap | Included | Included |
| 0xF2 | Monster frames 0 through 6 and 10 | Hidden | Hidden |

Slots 2 through 6 select level, attribute, race, icon and genre. The
first three level choices cover 1–4, 5–6 and 7 or higher. Choices 3–14
match levels 1–12 individually. Spell and Trap icons use different
lookup tables. The predicate does not read slot 0.

Restore `CARD_LIST_SEPARATE_SPEED_SPELLS` to `FALSE` and
`ALL_CARDS_FRAME_FILTER` to `FILTER_OFF`, then run `ninja mod sha1`.

### Tap the title to clear filters

Keep the [spells-only setting](#open-all-cards-with-spells-only) and
set `CARD_LIST_TAP_TO_CLEAR` to `TRUE` in
[card_list_touch.c](../../src/ov008/card_list_touch.c).

```sh
ninja mod
python tools/check_card_order.py build/eur --spells build/eur/mod --tap-clear --melonds C:/tools/melonDS.exe
```

Open **All Cards** and tap the title on the lower screen. Blue-Eyes
White Dragon returns above the three spells on the English test profile.
Choose ABC to move it to fourth place. Tap the second row to inspect
"A" Cell Incubator.

The shortcut uses the existing clear-all action. While a filter is active
in All Cards, the title takes the place of an unused touch target in
the Card List table. Its bounds are x = 80–220 and y = 2–22, inclusive.
Clearing the filters or opening a booster list restores the original
target. The shortcut adds no icon and cannot reapply the filter.

Restore `CARD_LIST_TAP_TO_CLEAR` to `FALSE` and `ALL_CARDS_FRAME_FILTER`
to `FILTER_OFF`, then run `ninja mod sha1`.

### Check card table lookups

With Unicorn 2.1.4 installed, use the rebuilt ROM for data and one or
more linked ARM9 images for code. Without `--rom`, each link supplies
its own data. The default samples five positions per suffix and five
costs, five CIDs plus both out-of-range boundaries and both search
keys for five cards per suffix. Add `--all` for all 6,049 CIDs, all
positions and costs including zero and all 68,880 localized search
keys for nonzero IDs.

```sh
python tools/check_card_tables.py build/eur build/eur/shift --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_card_tables.py build/eur/shift --all --rom build/eur/pac/yugioh2011_eur.nds
```

The test executes the language substitution at 0x0201686C, PAC index
loader and lookup, seeks, `Card_GetSortIndex` with and without cached
ranks, and `Card_GetSortedCid`. It substitutes filesystem and cartridge
reads, cache maintenance and heap allocation. It runs the overlay 3
loader up to `Card_ReloadProps`, then calls each key reader directly
and checks its result against a separate lookup. It does not render a list.

**Verified on BYYP.** Rebuilding all 16 tables reproduced the ROM.
Swapping the first two Spanish rows changed only the two Spanish sort
members of `bin2.pac`. Positions 1 and 2 changed from CIDs 8315 and
5839 to 5839 and 8315. The shifted ARM9 completed all 68,896 uncached
sort reads across the eight suffixes. Restoring the rows recovered
the original first CID and ROM SHA-1.

## `card_prop.bin` record

Two little-endian `u32` words (`CardProp` and the enums in `include/card.h`). Verified: the
getters of `src/main/card.c` (`Card_GetAtk`, `Card_GetRace`, ...) read each field with
these bits, the values fit every record, and the dialog texts give each value its name.

| Word | Bits | Field |
| --- | --- | --- |
| 1 | 0–13 | cid |
| 1 | 14–22 | ATK / 10; 0x1FF is "?" (`Card_GetAtk` returns 0 for it, `Card_GetShownAtk` 0xFFFF) |
| 1 | 23–31 | DEF / 10, the same way |
| 2 | 0 | 1 in every nonempty record, 0 in record 0. Meaning open |
| 2 | 1–5 | type: 0 normal, 1 effect, 2 fusion, 3 fusion effect, 4 ritual, 5 ritual effect, 6 toon, 7 spirit, 8 union, 9 gemini, 10 token, 13 spell, 14 trap, 15 and 16 tuner, 17 synchro, 18 synchro effect, 19 synchro tuner, 20 dark tuner, 21 dark synchro (11 and 12 in no record) |
| 2 | 6–9 | attribute: 1 LIGHT, 2 DARK, 3 WATER, 4 FIRE, 5 EARTH, 6 WIND, 7 DIVINE, 8 spell, 9 trap |
| 2 | 10–13 | level |
| 2 | 14–16 | spell/trap icon: 0 none, 1 counter, 2 field, 3 equip, 4 continuous, 5 quick-play, 6 ritual |
| 2 | 17–21 | race: 1 Dragon, 2 Zombie, 3 Fiend, 4 Pyro, 5 Sea Serpent, 6 Rock, 7 Machine, 8 Fish, 9 Dinosaur, 10 Insect, 11 Beast, 12 Beast-Warrior, 13 Plant, 14 Aqua, 15 Warrior, 16 Winged Beast, 17 Fairy, 18 Spellcaster, 19 Thunder, 20 Reptile, 21 Psychic, 22 Divine-Beast, 23 spell, 24 trap |
| 2 | 22–31 | 0, 2, 3 or 4; open |

The type texts are not in type order: types 15-21 use texts 61-66 (both tuners share
"/Tuner"), and 11-14 show as "/Effect" (`Card_GetTypeText`).

Yu-Gi-Oh! Legacy of the Duelist (PC) uses the same word 1 but a different word 2, and Tag Force
uses a 13-bit cid. Do not reuse decoders from those games for word 2.

## Internal ids

A card id (cid, `0xD48`–`0x24E8`) is what decks, banlists and packs store. The game turns it
into an **internal id** through `card_intid.bin`, and the internal id indexes the per-card
tables. Verified two ways:

- **Code** (`src/main/card.c`; card database in `include/card.h`):
  `Card_GetInternalId` returns `intid[cid - 0xD48]` (0 for a cid out of range), `Card_GetPropIndex`
  keeps bits 0–13 of it, and that value is the record number in `card_prop.bin`, read at
  offset `8 * id` (`CardCache_ReadRecord`) or indexed in the whole file (`Card_GetCid`).
- **Data** (`BYYP`): of the 6049 cids, 4305 have a non-zero internal id; those ids are all
  different, run from 1 to 4305, and record *i* of `card_prop.bin` holds the same cid. The
  other 1744 cids have internal id 0 and no card. Entry *i* of `card_indx_s.bin` names the
  same card as record *i* (2000: "Héroe Elemental Neos", 2500/2000; 300: "Kuriboh", 300/200).

So the first 8 bytes of `card_prop.bin` are not a header but the empty record 0, and
`card_indx_<L>.bin` starts with an empty entry 0 the same way (it has 4307 entries, one more
than `card_prop.bin`). Entry 4306 gives the end offsets for card 4305.

**Verified flags in BYYP.** Join each nonzero internal ID to its
[`card_prop.bin` record](#card_propbin-record). The two flags agree
with the following classification for every card.

| Bit 14 | Bit 15 | Cards | Property fields |
| --- | --- | --- | --- |
| 1 | 0 | 65 | `SPELL` with icon `FIELD` |
| 0 | 1 | 2,550 | All types other than `SPELL` and `TRAP`, including 72 tokens |
| 0 | 0 | 1,690 | 959 other spells and 731 traps |

The raw lookup at 0x02029E1C checks the full argument against the CID
bounds. The index and flag readers at 0x02029E4C, 0x02029E80 and
0x02029E60 first mask it with 0x3FFF. The [ARM check](#check-card-table-lookups)
tests both forms with the upper bits set and checks the reverse mapping
through `Card_GetCid`. It reports differences from the flag convention
even when sampling the ARM readers.

**Duel effect keys.** The entry for 0x0EB7 is zero in BYYP. Overlay 3
still checks this key during [phase selection](../shift.md#phase-selection-and-playback).
0x021A1430 retrieves the list head for slot 11 on the queried side.
0x021A1238 walks ten-byte records at 0x0229D33C, following the index at
+8. It accepts a matching key at +0 only if the low nibble at +2 is
below 6. A synthetic record changes the available buttons at that
boundary. Its presence in a normal duel remains unverified.

The [draw effect replay](../shift.md#resolving-the-field-effect)
exercises the writer for the same list. Command 0x35 adds key 0x1FA5
with kind 1 after the response to CID 0x1DA5. The key and the card ID
are separate fields in this sequence.

## Edit internal IDs and flags

Export the [extracted table](pac.md#build-a-rom-from-the-extracted-members)
once and check the untouched CSV.

```sh
python tools/card_ids.py export extract/eur_pac/Data_arc_pac/bin2/card_intid.bin extract/eur_pac/card_ids.csv
python tools/configure.py eur --card-ids extract/eur_pac/card_ids.csv
ninja pac-sha1
```

Keep all CIDs from 0x0D48 through 0x24E8 exactly once, in any order.
Each internal ID from 1 through 4,305 must occur once. Leave the 1,744
unused rows at ID zero with both flags clear. The editor writes
`field_spell` and `monster` independently as 0 or 1. It never infers
them from edited properties.

Ninja checks the mapping against the extracted property records. With
[`--card-props`](#edit-card-properties-in-csv), the property builder
checks each CSV row against the generated IDs instead. This allows a
coordinated change without a circular dependency. Enabled editors for
card tables, text, sort order, search keys, decks, limits, tutorial
commands and puzzles also read the generated IDs. Changing an ID does
not reorder other tables or migrate a save. Update dependent records
together and use a separate test save.

**Reproduce the flag test.** In a copy of the original CSV, change
`0x0D48,1,1,0` to `0x0D48,1,0,0` and `0x131D,696,0,0` to
`0x131D,696,0,1`. Configure with the copy and run the following
with Unicorn installed.

```sh
ninja pac shift-menu
python tools/check_card_tables.py build/eur/shift-menu --all --rom build/eur/pac/yugioh2011_eur.nds
```

Only those two words changed in the archive. The ARM readers returned
the original indices for all 6,049 CIDs. The Gravekeeper monster
predicate now accepted Gravekeeper's Servant alongside Gravekeeper's
Spy (`[1, 1]` instead of `[0, 1]`). Restoring the original CSV and
running `ninja pac-sha1` restored the exact ROM and cleared both
flag differences. This test exercises the predicate outside a duel.

## `card_pack.bin` record

Read by `src/main/card.c` (`CardPack` in `include/card.h`). A card has two slots: slot 0
is what `Card_GetRarity`/`Card_GetPack` return, slot 1 is reached with `Card_GetSlotRarity`/
`Card_GetSlotPack`.

| Byte | Field | Values in `BYYP` |
| --- | --- | --- |
| 0, 1 | rarity of slot 0 and slot 1 | 0, 2, 3, 4 |
| 2 | (unused) | always 0 |
| 3, 4 | pack of slot 0 and slot 1 | slot 0 uses 0–81 except 60. Slot 1 uses 0 or 32–42 |
| 5-7 | (unused) | always 0 |

`Card_GetRarity` returns 2 when slot 0 has no pack (0). Layout verified (code and data: 4233 of
the 4306 records are not all zero, record 0 is); that the values are rarities and pack numbers
comes from the community write-up and from the function names, and what each value is, is open.

`Card_ListPackCards` looks up packs 32–42 in slot 1. Pack 60 is the special
`CARD_PACK_ALL` query. Across all BYYP records, 578 cards have a nonzero
second slot. All 369 cards with a first slot in the 32–42 range repeat
that pack in the second slot.

## `card_link.bin`

1903 records of two `u16`: a cid and a target. `Card_FindLinkedCards` (`src/main/card.c`)
lists, for a card (taken through `Card_GetBaseCid`, so alternate artworks count as the card),
the cards its own records point to and the cards whose records point to it. The target says
what is pointed to (constants in `include/card.h`):

| Target | Meaning | Records |
| --- | --- | --- |
| 0-12 | a name check: every card for which `sNameChecks[target]` is true (Blue-Eyes White Dragon, Skull Servant, Dark Magician, Harpie Lady, Umi, Polymerization, Cyber Dragon, Elemental HERO Bubbleman, Des Frog, Elemental HERO Neos, Neo-Spacian Aqua Dolphin, Neo-Spacian Glow Moss, Genex Controller; some also accept cards whose text treats them as that name, such as The Lady in Wight for Skull Servant or Proto-Cyber Dragon for Cyber Dragon) | 107 |
| 13-124 | an archetype: every card in archetype `target - 13` (`Card_IsInArchetype`, a table of 112 functions; the numbers are the `ARCHETYPE_*` of `include/card_archetype.h`) | 803 |
| 125-158 | a group: the other records with the same target | 268 |
| 0xD48 and up | that cid | 725 |

Only cards with bit 0 of `Card_TestFlag` set are listed. The counts above
come from BYYP. Deck Construction uses this table for related cards.
[CardList_FindLinks](../../src/ov008/card_list_sort.c) first probes with a null
output pointer to decide whether to offer the action. When opened, it sorts
16-bit CIDs, removes adjacent duplicates and adds one row per distinct card.
[CardList_CompareLinkCid](../../src/ov008/card_list_match.c) compares just the
CIDs. The menu then filters and sorts the visible rows separately.

The original buffer holds 4,306 raw links. The display loop stops at 256,
but both source counters keep the full unique count. Keep custom data
within both limits. The game does not clamp these counts for later readers.

### Prioritize owned links in Deck Construction

Set `CARD_LINKS_OWNED_FIRST` to `TRUE` in
[card_list_settings.c](../../src/ov008/card_list_settings.c). This affects
the related view in frame order with acquisition grouping off. Every link
row has a quantity of one, so the comparator reads the collection with
`Card_GetOwnedCount`. Within each frame, cards with copies come first.
Ties keep the original comparison. ABC order and booster lists stay unchanged.

```sh
ninja mod
python tools/check_card_links.py build/eur --owned-first build/eur/mod
```

The [ARM check](../../tools/check_card_links.py) supplies the link file and
heap, skips row formatting and checks the profile after release. For
"A" Cell Scatter Burst (6994), two links to Alien Grey (6800) produce
one row. Blue-Eyes White Dragon (4007) has no available links in this
profile. The test checks the empty count after displaying a nonempty list.

Add `--melonds path/to/melonDS.exe` on Windows to open the edited
Deck Construction menu with an isolated English save. For the original
screen, omit `--owned-first build/eur/mod`. Select "A" Cell Incubator in
the collection, press A and choose the third action. The last copy of
"A" Cell Breeding Device has been spent, but its acquisition flag remains.

| Related row | Original | Owned first |
| --- | --- | --- |
| 1 | Alien Grey | Alien Grey |
| 2 | "A" Cell Breeding Device | "A" Cell Scatter Burst |
| 3 | "A" Cell Scatter Burst | "A" Cell Breeding Device |

Press Down once to check the second card's title. Both orders were
observed in melonDS. The ABC control runs in ARM. The edited settings
unit moves to the end of the code section and grows overlay 8 by 512
bytes after alignment. Restore `FALSE` and run `ninja mod sha1`.

## Language suffixes

The game picks the letter from bits 8-10 of the language word in its settings (0x0212406c +
0x2438): 0 `j`, 1 `e`, 2 `g`, 3 `f`, 4 `i`, 5 `s`, 6 `k`, 7 `r`, from the table at 0x020a9cd8
that `File_OpenLocalized` puts in place of the `#` of a path such as `bin2/CARD_Name_#.bin`
(verified, code). The table of language names in the card file (0x0209d2f8: `JPN`, `ENG`,
`GER`, `FRA`, `ITA`, `SPA`, `KOR`, `RUBI`) has the same order.

The converter uses CP932 for Japanese (`j`) and its ruby variant
(`r`), and CP949 for Korean (`k`). English, French, German, Italian
and Spanish (`e`, `f`, `g`, `i`, `s`) use a Latin-1 byte mapping with
CP1252 punctuation and ligatures at 0x84, 0x8C, 0x92, 0x93, 0x95 and
0x9C. These are reversible editing conventions. The exact glyph mapping
is open. The converter preserves 0x8F, 0x90 and 0x9D as JSON escapes
`\u008f`, `\u0090` and `\u009d`.

## Card tables in ARM9

`src/main/card_lists.c` defines 39 tables and `src/main/card_archetype.c` defines 109,
including the 112 function pointers of `sArchetypeChecks`. Together they occupy
0x0209ba10-0x0209d298. The tables account for 6,268 bytes, plus 12 bytes of
[section alignment](../toolchain.md#data-verified-with-dsi12p1-and-the-flags-above).
The twelve sorted cids at 0x0209bacc have no known reference. The preceding table has
exactly six Guardian/Equip pairs as shown by `Card_GetGuardianEquipCid`.

To change membership of a list-based archetype, follow its slot in `sArchetypeChecks`
to the predicate. Insert the **cid** in the corresponding array in increasing order.
The predicate uses `ARRAY_COUNT` so its search length follows the initializer.
For example, the Toon predicate searches `sToonCids`. Some other predicates combine
groups or test a range instead. An intentional change to membership changes the ROM
hash. Keep the reference hash for the unmodified game.

The four bytes of each `SpeedSpellRecord` are a signed minimum counter balance,
a signed counter cost and the underlying Spell's 16-bit cid. Overlay 3 tests both
thresholds and debits only the cost (see [ARM9 names](../arm9_main.md#names)).
Shift Down has 0/6, Final Attack 5/2, Accelerator Draw 12/0 and Raigeki 0/12.
The text of The Shallow Grave mentions removing three counters but its entry is 2/0.
The 158 slots run from 0xDAD through 0xE10, then 0xD49 through 0xD82. The forward
lookup checks the type and cid range first, excluding Traps, Speed World and gaps.

## Forbidden and Limited Lists

### Edit a list

After [extracting the PAC members](pac.md#build-a-rom-from-the-extracted-members),
export the six lists once. The exporter checks each binary round trip and
refuses to overwrite existing JSON files.

```sh
python tools/card_limit.py export extract/eur_pac/Data_arc_pac extract/eur_pac/limits
python tools/configure.py eur --limits extract/eur_pac/limits
ninja pac-sha1
```

Edit `limit201009.json` for the built-in choices, then run `ninja pac`.
The JSON contains three unsigned 16-bit header fields (`textIndex`, `code`,
`flags`) and an ordered `entries` array. Use the base card's hexadecimal
`cid` string as shown in the card tables. Set `limit` to 0 for forbidden,
1 for limited or 2 for semi-limited. Remove the entry to lift the restriction.
The writer also accepts the two-bit value 3, which never occurs in the six
originals. A listed card is still subject to the flag override below.

The tool checks CIDs against `card_intid.bin` and rejects duplicate cards
and alternate artworks. [Card_GetBaseCid](../../src/main/card_lists.c)
maps CIDs `0x0ED8`–`0x0F13`, `0x1303` and `0x142D` before the lookup.
The writer derives the count from the array and enforces the 248-entry
capacity of [CardLimitList](../../include/card.h).

To edit only selected lists, point `--limits` at a directory containing
just those JSON files. Ninja uses the extracted binaries for the others.
Rerun configure when adding or removing JSON files. Omit `--limits` to
return to binary inputs for all six.

**Verified on BYYP.** The 675 entries across all six lists, their headers,
`bin.pac` and the full ROM rebuilt byte for byte. Adding one limited card
to a copy of the September 2010 list changed only that member, increasing
the count from 132 to 133 and appending one halfword. The effects of edits
in a running game remain untested.

### Layout and lookup

`LimitList_Load` reads `Bin/limit201009.bin` for the built-in choices. The first
four little-endian halfwords hold the entry count, game text offset (add 1300),
code and flags. The six files in `bin.pac` have zero code and flags and end exactly
after the last two-byte entry.

| Date | Entries | Text offset |
| --- | ---: | ---: |
| 2006-09 | 95 | 12 |
| 2007-03 | 100 | 13 |
| 2007-09 | 110 | 14 |
| 2008-09 | 113 | 16 |
| 2009-09 | 125 | 18 |
| 2010-09 | 132 | 20 |

`Card_GetLimitInList` converts artwork variants to their base cid and searches the
low 14 bits of each entry. A miss allows three copies. A hit returns bits 14-15
unless flag bit 0 forces zero. Built-in choice 1 sets that bit and selects text
1383 ("Treat Ltd as Forb"). Choice 2 sets bit 1 and selects text 1384 ("Up to 1
Forb Card"). The [deck validator](../code_progress.md#deck-limits) applies
bit 1 once across the main, extra and side decks. The getter still returns
zero for the forbidden card.
The code becomes `0x100 + 0x10 * index`. A saved list instead uses the cartridge
record and its tag. The cache key is the source and index pair.

The copy size in the original loader is `0x280 - (248 - count) * 2`, which exceeds
the file size by 0x88 bytes. That discrepancy is preserved. The extra bytes are
not part of the verified file layout.

## Collection and text lookups

The [save profile](save.md#profile) at 0x0212406c stores two counts per byte from +0x906, even internal
indices in the low nibble. Adding copies caps the count at nine and skips both
Speed Worlds and 72 tokens. Removing copies stops at zero. From +0x116F there is
one flag byte per record. First acquisition sets bits 0 and 3. Clearing all new
markers clears only bit 3, so a card can still count towards collection progress
after the last copy is removed. Picture loaders set bit 1. `Deck_ApplyLimits`
checks the count of owned copies. Password cost comes from the internal index's
halfword in `bin2/CARD_PwCost.bin`.

`GameText_Get` uses consecutive 32-bit offsets in `GAME_Indx_#` for a string in
`GAME_Text_#`. Pack indexes (`bin/PACK_IndxENG.bin` and six other languages) have
97 pairs of name and description offsets. `Talk_GetMessage` indexes `TalkMsg_#`
with the 32-bit offsets in `TalkOst_#`. Group entries start at
`(group + 2) * 28`, while the category getter adds the second halfword in
`TalkCat_#`. The game and talk getters can read a single string when the full
tables are absent.
