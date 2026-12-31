# `.pac` archives

Konami's container format for everything under `Data_arc_pac/` (73 archives, 15,491 members in
`BYYP`). [`tools/pac.py`](../../tools/pac.py) rebuilds every archive byte for byte.

Status: **verified** on all 73 archives of `BYYP` (2026-12-15). The single-chunk layout and the
table block head were not in the earlier community write-ups.

## Name filter tables

The [New Game name editor](../shift.md#gender-selection-and-name-entry)
calls 0x0214919C in overlay 1. Its binary searches use little-endian
16-bit byte offsets into the corresponding text member of `bin.pac`.
The original files have different end conventions.

| Index member | Offsets | Text member | Bytes | Records |
| --- | ---: | --- | ---: | ---: |
| `bw_indx_e.bin` | 1,447 | `bw_text_e.bin` | 12,437 | 1,446 |
| `bw_indx_j.bin` | 555 | `bw_text_j.bin` | 4,380 | 555 |

Both tables start at zero and follow bytewise sort order. E has one
trailing zero byte per record and ends with the text size as a sentinel
offset. The original has a duplicate at zero-based indices 862 and 863. J has two
trailing zero bytes per record. Its last offset is 4,374, the start of
a six-byte record. All 555 payloads round-trip through Shift JIS.

The upper search indices at 0x02149774 and 0x021497A4 are 554 for J
and 1,445 for E. The CPU test passes the first and last entries from
each build to the validator, uppercasing ASCII letters in E. Each returns
zero and releases both files. This checks the search boundaries. The
[Western byte mapping](#add-a-western-name-prefix) is verified separately.

### Add a Western name prefix

The original Western table has room for **one more distinct prefix**
without changing the game's fixed row count. The editor uses one copy
of a duplicate, keeps the other copy, folds the new prefix and sorts
the rows by encoded bytes. The Japanese files stay intact. The command
requires a new output file and refuses to replace a distinct row when
there are no duplicates left.

Use fresh JSON paths. Start with binary inputs and the extracted PACs.

```sh
ninja sha1
python tools/name_filter.py export extract/eur_pac/Data_arc_pac/bin extract/eur_pac/original_names.json
python tools/name_filter.py add-prefix extract/eur_pac/original_names.json extract/eur_pac/demo_names.json AAA
python tools/configure.py eur --name-filter extract/eur_pac/demo_names.json
ninja pac
python tools/check_name_filter.py build/eur build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
# Restore the binary inputs.
python tools/configure.py eur
ninja pac-sha1
```

Omit `--melonds` and its path for the ARM check alone. With Windows
melonDS 1.1 the [checker](../../tools/check_name_filter.py) starts each
ROM on a fresh English cartridge. The original accepts `aaa`. With
the new row the keyboard displays a rejection. Dismiss it, tap DEL
and confirm `aa` to reach appearance selection. The test stops there.

The Western search compares a prefix at the start of the name and
after each ASCII space. It uses the length of the stored entry.
An existing six-byte exception at 0x021496AC can skip a search.
These direct ARM calls show the boundary for the example.

| Input | Original | Edited |
| --- | --- | --- |
| `aaa`, `AAA`, `AaAb`, `b aaa` | Accept | Reject |
| `aa`, `aab`, `baaa`, `b-aaa` | Accept | Accept |
| Japanese mode, fullwidth `ＡＡＡ` | Accept | Reject |
| Japanese mode, fullwidth `ＡＡＢ` | Accept | Accept |

The editor accepts one Latin-1 prefix of 1 to 20 bytes without spaces
or NULs. Latin-1 preserves byte values. Some bytes may be unavailable
on the keyboard. Starting at 0x02149580, the game adds 0x20 to bytes
41–5A, 8C, C0–C2, C4, C7–CF, D1–D4, D6 and D9–DC (hexadecimal).
All other nonzero bytes stay unchanged. The editor applies this
mapping only to the new entry. The example puts `aaa` at zero-based
index 12 and reduces the E text to 12,435 bytes.

The ARM check runs the linked validator with file loading and release
intercepted. It compares all 255 nonzero input bytes with the normalized
buffer before the first Western read. After reordering, it also repeats
the search for all 1,446 original Western samples. Each keeps its
original result, including index 145. This checks the example. Other
prefixes can overlap existing rows or match more names in Japanese mode.

### Edit the name filter

After extracting the PACs, run the [editor](../../tools/name_filter.py)
once to create a UTF-8 JSON object with two arrays, `e` and `j`. Export
refuses to overwrite a file. Verify the untouched JSON first.

```sh
python tools/name_filter.py export extract/eur_pac/Data_arc_pac/bin extract/eur_pac/name_filter.json
python tools/configure.py eur --name-filter extract/eur_pac/name_filter.json
ninja pac-sha1
```

Replace entries in place. Keep the counts and sort each array by encoded
bytes. Equal records are allowed. The editor uses Latin-1 as a reversible
byte mapping for E, including one escaped `\u0083` whose glyph is uncertain.
J accepts double-byte Shift JIS characters. Neither array accepts empty
strings or embedded NULs. The writer validates both tables before writing
the four members and limits each text file to 65,535 bytes.

For a reproducible experiment, replace the first E string with `!abcde`
and the first J string with `ＡＢＣ` (fullwidth). Run the
[Unicorn transition test](../shift.md#new-game) with the edited filters.

```sh
ninja pac
python tools/check_transition.py build/eur/mod --filter-rom build/eur/pac/yugioh2011_eur.nds
```

Only the four BW files come from the supplied ROM. The link still supplies
the code, symbols and other resources. The two text sizes become 12,439
and 4,376 bytes. Both index sizes stay fixed, with updated offsets.
On the shifted setup link, 0x0214919C returned 1 for `!ABCDE` and `ＡＢＣ`
before the edit, 0 after it and 1 again after restoration. These are direct
ARM calls. The on-screen keyboard may restrict the available characters.
Restore the original JSON and repeat `ninja pac-sha1`. Run
`python tools/configure.py eur` to return to the binary inputs.

To probe every row, run the following command. Add `--filter-rom`
as above to scan an edited build. The scan lists indices without
printing the strings and skips samples longer than 31 bytes to keep
the normalized string and terminator inside the 32-byte buffer.

```sh
python tools/check_transition.py build/eur/shift-setup --scan-filters
```

In the original ROM all 555 J samples and 1,445 of the 1,446 E samples
return zero. The exception is E index 145. Its fourth and fifth bytes
are `C4 83`. The branch at 0x021495A4 maps `C4` to `E4` before the
search. The editor preserves the stored bytes. The two example edits
above leave this exception unchanged.

## Inventory editor coverage

Run `ninja check-progress` to refresh the inventory and check the archive
and code totals in the [README](../../README.md#progress).

Run `ninja pac-inventory` to generate `build/eur/pac-inventory.csv` from the
base ROM. This works before extraction. It describes the available build
options even when no editors are enabled in the current build.

Filter for an empty `child` to count members. Use the full `archive` path
and `member` name together as the key. A mapped background has one row
with `palettes tiles maps` in `options`, corresponding to `--palettes`,
`--tiles` and `--maps` in `tools/configure.py`. Counts by option overlap.

| Access | Members | What the build accepts |
| --- | ---: | --- |
| `editor` | 15,481 | A source format for at least some fields, including tables that generate indexes and data together. Binary templates may still be required. |
| `container` | 0 | All 211 NARCs count under `editor` through their model and animation CSVs. |
| `raw` | 0 | Members with only a decoded byte stream as input. The `--lz` option remains available for compressed members. |
| `binary` | 10 | Direct replacement of the extracted member. |

The [RPG font](rpg_font.md) and [LCFont](lcfont.md) editors accept
monochrome PNG sheets. The [FW editor](fw_font.md) rebuilds all eight
members of `font.pac` from grayscale PNGs and Latin advance CSVs.
The ten binary members comprise three makefiles, three INC files, two INI files,
a PSD and a thumbnail database. Some can already be edited directly.

Rows with a `child` describe a second level of storage. Keep them separate
when summing sizes. The inventory covers these nested resources so far.

| Parent | Children | Meaning of `child` and `format` |
| --- | ---: | --- |
| [NARC](narc.md) | 560 | Original name and four-byte signature. CSV editors cover one [YIVA animation](narc.md#edit-visibility-keys), 36 [YITA animations](narc.md#edit-texture-animation-keys), 25 [YIMA patterns](narc.md#edit-texture-patterns), 90 [YIMA material animations](narc.md#edit-material-colors-and-alpha), 197 [YICA model animations](narc.md#edit-model-transforms) and 211 [YIMD model hierarchies](narc.md#edit-model-hierarchies) with [static transforms](narc.md#edit-static-model-transforms), [initial visibility](narc.md#edit-initial-node-visibility), [580 static materials](narc.md#edit-model-materials) and [397 palettes](narc.md#edit-model-palettes). Other model fields still come from binary templates. |
| [Nitro 3D](nsb.md) | 2,801 | Exported payload name and block type, including 726 TEX0 blocks. See the format guide for editable fields within each payload. |
| [Card pictures](cards.md) | 8,612 | Zero-based record number and NTBG signature for each of the two sizes. |

`size` and `decoded_size` are byte counts before and after the indicated
compression layer. For small pictures the decoded size excludes the shared
palette where it is absent on disk. The inventory checks NARC repacking,
all six resource headers, matching model and animation node counts and
all 982 CSV round trips for 560 members. It also parses
the 3D containers and picture records. The remaining editor
assignments use names, signatures and layout checks. Use `ninja pac-sha1`
with the relevant sources enabled to test the actual conversions.

## Rebuild an archive

Run `python tools/pac.py verify orig/baserom_eur.nds` to parse, repack and
compare all archives in memory. To edit an existing member, extract into a
fresh directory, edit the file there and pack its directory into a new PAC.
For example, the following commands use the original order of `bin2.pac`.

```sh
python tools/pac.py extract orig/baserom_eur.nds extract/eur_pac
python tools/pac.py pack extract/eur/files/Data_arc_pac/bin2.pac extract/eur_pac/Data_arc_pac/bin2 build/bin2.pac
```

The template supplies names and order. The writer reads all member bytes
from the directory, including any compression headers. Missing files fail
the build. Extra files are ignored. Running `extract` again overwrites edits.
The directory workflow also reproduced all 73 original archives exactly.

## Build a ROM from the extracted members

After [setup](../../INSTALL.md), run the extraction command above once
if you do not already have `extract/eur_pac/`. Keep a backup of edits.

```sh
ninja pac-sha1   # check the full ROM before editing
ninja pac        # package intentional edits after changing a member
```

The output is `build/eur/pac/yugioh2011_eur.nds`. This target uses the
[mod link](../shift.md) so you can combine code and data edits. It builds
the 73 archives under `build/eur/pac/files/Data_arc_pac/`, copies the
other four NitroFS files unchanged and points a separate ROM configuration
at that tree. It never writes to the member directories. The regular
`ninja sha1` and `ninja mod` targets still use the original archives.

Ninja tracks the original member list. Changing a member rebuilds its
archive and repackages the ROM. If a member is missing, restore the file
from a separate extraction. The full unedited build passes the same BYYP
SHA-1 check as the regular ROM.

To supply a generated member from an editable table, see
[card properties in CSV](cards.md#edit-card-properties-in-csv). For a single
archive, `pack --replace path/to/card_prop.bin` substitutes that file for
the member with the same name. Repeat `--replace` for additional members.
Each name must occur in the template and may be replaced only once.

To rebuild all 305 members of `deck.pac` together, use
[`--decks` with a JSON Lines file](cards.md#edit-decks).
[`--card-ids`](cards.md#edit-internal-ids-and-flags) rebuilds the CID
mapping in `bin2.pac`. Enabled card tables, decks, lists, tutorial commands
and puzzles use the generated mapping for validation.

For `bin2.pac`, [`--card-sort`](cards.md#edit-card-name-order) rebuilds
both directions of each selected language's name order.
[`--card-kana`](cards.md#edit-card-name-search-keys) builds the two
search keys per card from one JSON Lines file per pair. Use
[`--card-password-costs`](cards.md#edit-password-costs) to change costs independently.
For the 253 filename references in `bin.pac`, use
[`--deck-index` with a CSV](cards.md#deck-filename-index).
The same archive accepts [`--name-filter` with a JSON file](#edit-the-name-filter),
[`--rader-map` with a minimap CSV](rader_map.md),
[`--evalplayer` with a profile adjustment CSV](evalplayer.md),
[`--deck-diagnosis` with a CSV of counter indices and scores](deck_diagnosis.md),
[`--monbattle-index` with a CSV of battle monster slots](monbattle_index.md),
[`--battle-effects` with a CID and effect CSV](battle_effect.md) and
[`--opponents` with a CSV for both character offsets and enemy status](opponents.md).
For tutorial and puzzle scenarios, use `--questions` with
[UTF-8 text](ydq.md) and [binary puzzle JSON](ydq.md#edit-a-binary-puzzle).
For [tutorial dialogue](tutorial.md), use `--tutorial-text` with a
directory of JSON Lines files. For [lesson commands](tutorial.md#edit-lesson-commands),
use `--tutorial-commands` with a directory of CSV files.
For [RPG messages](rpg_text.md), use `--rpg-text` to rebuild both the
index and text archives from one directory of JSON Lines files.
For [Japanese RPG script message lists](rpg_mes.md), use `--rpg-mes`
with `RPG_SCRIPT_J/*.lzmes.jsonl` files.
For [RPG script operands and data](rpg_ws.md), use `--rpg-ws` with
directories containing `code.csv` and `data.bin`. Optional tables edit
[`paths.csv`](rpg_ws.md#edit-resource-paths) and
[`label.csv`](rpg_ws.md#edit-script-labels) strings in place.
Run [`ninja rpg-refs`](rpg_ws.md#check-paths-in-the-rebuilt-rom) to
compare candidate resources in the repacked and original ROMs.
For [game messages and duel dialogue](game_text.md) in `bin2.pac`,
use `--game-text` with a separate directory of JSON Lines files.
For the six lists in `bin.pac`, use
[`--limits` with a directory of JSON files](cards.md#edit-a-list).
For [pack names and descriptions](cards.md#edit-pack-names-and-descriptions)
in the same archive, use `--pack-text` with one JSON Lines file per language.
For [Talk messages](talk.md) in `bin.pac`, use `--talk` to regenerate the
text, offsets, categories and duplicate groups together.
For the small pictures and their offset table in `card.pac`, use
[`--card-pictures` with numbered PNGs and a palette CSV](cards.md#edit-small-card-pictures).
For the 64×64 pictures in the same archive, use
[`--card-pictures64` with numbered PNGs and CSVs](cards.md#edit-64x64-card-pictures).

## Edit compressed members

To edit files inside model and effect archives, see
[NARC extraction and rebuilding](narc.md).
For [Nitro 3D models and animations](nsb.md) stored directly in PACs,
use `--nsb` with the split resource directories.
For [race road tables](race.md), use `--race-roads` with a directory of CSV files.
For [race gimmick tables](race.md#edit-gimmick-tables), use `--race-gimmicks`
with a directory of JSON files. Both options can target the same archive.

Use indexed PNG sheets for [NCGR tiles](ncgr.md#edit-a-tile-sheet),
the [NCBR activation icon](ncgr.md#edit-the-activation-icon),
[NTBG background tiles](ntbg.md#edit-background-tiles),
the [mapless bitmap](ntbg.md#edit-the-mapless-background),
[NTBG object tiles](ntbg.md#edit-object-tiles),
[indexed NTTX textures](ntbg.md#edit-indexed-textures) and
[4×4 NTTX textures](ntbg.md#edit-4x4-textures).
CSV editing covers [NCLR palettes](nclr.md#edit-colors),
[standalone NTPL palettes](ntbg.md#uncompressed-members) and
[embedded palettes in NTBG and NTTX](ntbg.md#edit-colors).
The [NTBG map CSVs](ntbg.md#edit-background-maps) can be combined with
palette edits in the same member. For `.5bg` and `.5pl` the build keeps
the data uncompressed. The same `--maps` option accepts
[NSCR screen maps](nscr.md) alongside NCGR and NCLR edits.
Use [NCER cell CSVs](ncer.md) to reposition or flip individual sprite objects.
Use [NANR animation CSVs](nanr.md) to change frame timing, cells and transforms.
Use [NMCR and NMAR CSVs](multicell.md) to place and animate groups of sprites.
For other changes, edit the decompressed binary as described below.

Run `python tools/lz.py verify orig/baserom_eur.nds` to decompress and recompress
every member with a `.lz*` extension, comparing the compressed bytes with the ROM.
For a single member, start with the extracted files above. For example, to work
on the normal monster frame, run these commands before editing.

```sh
python tools/lz.py decompress extract/eur_pac/Data_arc_pac/duel2d/card_frame48_nomal.lz5bg extract/eur_pac/raw/duel2d/card_frame48_nomal.lz5bg.raw
python tools/configure.py eur --lz extract/eur_pac/raw
ninja pac-sha1
```

Edit the uncompressed binary and run `ninja pac`. Under the `--lz` directory,
mirror the path below `Data_arc_pac/`, including nested directories such as
`duel2d/field/`. Use the extracted spelling of the filename (including escapes
such as `%3F`) and append `.raw`. Rerun configure when you add or remove
files. Ninja tracks these inputs and recompresses them in the mode of the
original member when it rebuilds their archive. All other members use the
usual PAC inputs. Omit `--lz` to disable these overrides.

For standalone compression, run
`python tools/lz.py compress --format lz11 input.raw build/output.lz`.
Use `lz10` for streams starting with `0x10`. Both file conversion commands
refuse to overwrite an existing output.

## Layout

All integers are little-endian. The archive is made of 0x200-byte blocks.

### Name area

Starts at offset 0. Every name block begins with a 3-byte header:

| Case | Header | Meaning |
| --- | --- | --- |
| Names and table share one block | `{u16 used_bytes, u8 0}` | `used_bytes` = header + entries + terminating zero |
| Separate table | `{u16 0, u8 N}`, repeated at the start of each name block | N counts only name blocks and can be 1 |

Five archives, including `CharaMake.pac`, have a single separate name block.
The name entries fit but the table would overflow. Each block reserves a
zero length byte after the last entry. In 14 places the next name would
fit exactly without that byte and starts a new block instead.

```c
struct PacName {
    u8 length;
    u8 check;          // XOR of all name bytes
    char name[length]; // not NUL-terminated
};
```

### Offset table

Starts at `used_bytes` (single-block case) or at `N * 0x200` (multi-block case). It is a series
of blocks, each ending on a 0x200 boundary:

```c
struct PacTableBlock {
    u16 zero;
    u16 count;   // 0xFFFF when another block follows, otherwise the final count
    u32 zero2;
    struct { u32 offset; u32 size; } entries[count];
};
```

Entries are in the same order as the names. Each nonfinal block holds 63
entries. `Pac_GetIndex` checks the continuation marker at 0x020244b6 and
substitutes 63 at 0x020244e2. The writer uses a literal 63 for a full
final block, a boundary case that does not occur in BYYP.

### Data

Starts at the first 0x200 boundary after the last table block. Offsets are relative to that
point. Members appear in table order, zero-padded to the next 0x200 boundary,
including the last member. This padding is outside each member's stored size.

### LZ10 and LZ11

**Verified on BYYP.** [The codec](../../tools/lz.py) reproduces all 13,796
`.lz*` members byte for byte. Of these, 619 use LZ10 and 13,177 use LZ11.
The same extension can use either mode. The check excludes streams embedded
inside other formats. Changing one byte in a decompressed frame and rebuilding
the ROM changed only that PAC member. Rendering edited graphics is untested.

`File_Load` calls `MI_UncompressLZ8` at 0x02016990. The ARM decoder at
0x02089EF0 reads a mode byte and a little-endian 24-bit output length.
Zero means empty, as seen in 93 four-byte LZ10 members. Each flag byte
describes up to eight tokens, most significant bit first. A clear bit
copies one literal. A set bit copies from the output, allowing overlap.
Read the reference as a **big-endian** integer. The low 12 bits give
the backward distance minus one. The other bits encode the copy length.

| Mode | First nibble | Reference bytes | Length |
| --- | --- | ---: | --- |
| LZ10 (`0x10`) | any | 2 | nibble + 3 |
| LZ11 (`0x11`) | 2–15 | 2 | nibble + 1 |
| LZ11 | 0 | 3 | next 8 bits + 17 |
| LZ11 | 1 | 4 | next 16 bits + 273 |

The stream ends as soon as the declared byte count is reached. None of the
members has trailing bytes. A greedy search reproduces the original streams
using distances 2 through 4,096 inclusive. Choose the longest match of at least
three bytes, breaking ties in favor of the largest distance. The decoder also
accepts distance one. The writer emits zeroes in unused flag bits.

## How the game reads them

[RomFile_Lookup](../../src/main/pac_init.c) and `Pac_Init` link from C
in a unit with 368 bytes of code and the [cache storage](#cache-storage-and-replacement).
`Pac_GetIndex` and `Pac_TakeBlock` still use the original ARM9 objects.
The replay below exercises all four routines together.

- A path is normalized first (`Pac_NormalizePath`): at most 0x7F characters, lower case (the
  MSL map, ASCII only), `\` turned into `/`, no leading or trailing `/`.
- Everything before the last `/` is the directory. It selects the archive
  `Data_arc_pac/<dir>.pac`; with no directory the name is `Data_arc_pac/root`, which does not
  exist in `BYYP`, so every path the game looks up has a directory. The directory is lower
  case by then, so the file system lookup is case-insensitive (`CALC2D.pac`).
- The directory is hashed (`Pac_HashDir`): 0 for none or `/`; otherwise start at `0xFFFFFFFF`
  and, for each signed character `c`, `hash ^= c << shift; shift = (shift + 7) % 24`.
- Indexes are cached in memory: 32 slots `{hash, lastUse, names, table}` and a pool of 64
  blocks of 0x200 bytes for their name and table areas, read straight from the archive.
  The first field of each cached block is rewritten to chain the blocks of one archive
  (0xFF ends the chain). When the pool is full, the least recently used index is dropped.
- When an index is loaded, every entry offset is turned into an absolute ROM offset: the
  archive's ROM offset plus 0x200 (single-block case) or `(table blocks + name blocks) * 0x200`.
- A lookup compares the XOR of the full normalized filename first. It then
  compares only the stored number of name bytes. A zero length ends the
  current block. The ordinal continues across name blocks. Entry `n` is
  in table block `n / 63`, slot `n % 63`. On a hit, the game increments
  the cache counter and copies it into the index's `lastUse` field.

## Cache storage and replacement

The [cache declarations](../../include/pac.h) describe the four objects
that [pac_init.c](../../src/main/pac_init.c) contributes to ARM9 BSS.
Their 33,556 bytes are reserved in RAM. They add no bytes to the PACs.

| Object | Base address | Bytes | Effect of `Pac_Init` |
| --- | --- | ---: | --- |
| `sPacCache` | 0x02112488 | 20 | Zero the counter at +0 and set the pool pointer at +8 |
| `sPacBlockUsed` | 0x0211249C | 256 | Clear 64 word-sized flags |
| `sPacIndexes` | 0x0211259C | 512 | Write 0xFFFFFFFF to the first word of each of 32 records |
| `sPacBlocks` | 0x0211279C | 32,768 | Keep the previous contents |

In the main `shift` build all four addresses increase by 128 bytes.
Changing one bit in each of the 17 cache pointers, one at a time,
triggered the static check in all 17 shifted builds.
The two references to `sPacCache` in the compiled unit, at text offsets
+0x34 and +0x16C, target the start of its BSS section. The cache words
at +4, +12 and +16 have no confirmed role.

`Pac_TakeBlock` at 0x020241E4 takes the lowest free block. When the pool
is full it chooses the occupied slot with the smallest unsigned `lastUse`,
releases **both** chains, invalidates the hash and clears the other
three fields. It then searches for a free block again. Unused slots
after initialization can therefore contain stale pointers. Check the
hash before interpreting them.

Three direct calls to `Pac_TakeBlock` in a full test pool checked the
comparison at 0x0202421E. With the other timestamps above 0x80000000,
equal minima in slots 5 and 9 selected slot 5. The value 0x7FFFFFFF
won over 0x80000000. With the counter set to zero, a timestamp of zero
won over 0xFFFFFFFE. The comparison uses the stored numbers directly.
These synthetic cases passed on the base, `shift` and `shift-handoff`
links. They do not establish that the counter wraps in normal play.

A shared on-disk block occupies two separate [pool blocks](../../src/main/pac_block.c).
The first holds the name area. The copy at 0x02024406 moves the suffix
starting at `used_bytes` into the second block, leaving its last
`used_bytes` bytes unchanged. The name link is a halfword and the
table link is a byte. Both use 0xFF for the last block.

## Verify the linked index cache

Build the desired links, then run [the index replay](../../tools/check_pac_io.py)
with Unicorn available.

```sh
python tools/check_pac_io.py build/eur build/eur/mod build/eur/shift
```

The archive sweep runs `Pac_Init` once per link. The game reads 512-byte index
blocks from the built archives through simulated SDK file calls. Each PAC
has a distinct test cartridge base. For every path, `RomFile_Lookup` must
return that base plus the index size and the aligned sizes of all previous
members. The test also checks the member length and that the file position
stays untouched. This covers 15,491 members of 73 archives in BYYP,
including subdirectories of `duel2d`.

A separate trace through [RomFile_Open](../../src/main/rom_file.c)
on the base and `shift` links opened the first member of all 73 archives.
It passed uppercase paths with a leading slash, backslashes between
components and a trailing slash. After `RomFile_Init`, the offset and
size matched the direct lookup and the position stayed zero.

For the first member of each PAC, appending `!` changes the XOR. The
lookup fails and leaves the output untouched. Appending `!!` restores
the XOR, and the same entry matches at 0x02024616–0x0202463A despite
the longer query. This is a property of the original lookup. Keep using
the stored spelling for asset paths.

Two more probes keep the XOR unchanged. Reversing the first name
in each archive fails the byte comparison at 0x0202462C. In 62 archives
a shorter prefix has the same XOR and reaches the earlier terminator
test at 0x0202461C. For example, `ta` and `talkcat_e.bin` both give
0x15. The shorter query fails. All 208 misses on loaded indexes leave
the output, use counter and index timestamp unchanged.

A directory of 48 lowercase `a` bytes cancels two cycles of the hash
and leaves 0xFFFFFFFF, the free-slot marker. The replay verifies that
`RomFile_Lookup` returns before calling `Pac_GetIndex`. A free slot
could otherwise look like an empty archive.

Each archive opens once during the sweep. Reloading the first member
reopens its evicted index. Both the load and the hit increment the
counter. On the base and `shift` links, the replay rejected eight
independent in-memory changes to the reserved hash branch, XOR test,
short and reversed name handling, counter and timestamp writes, and
the two output fields.

The [background replay](../shift.md#script-backgrounds-on-both-engines)
follows two of these reads through decompression and graphics transfers.

### Cache checks

The replay prefills all four objects with 0xA5. It compares all 33,556
bytes after initialization, after each archive and after reloading the
first. Expected locations come from the archive headers, member counts
and a separate first-free allocator. The comparison includes the bytes
left behind by evicted indexes. On the 73 original archives, 13 share
one disk block between names and offsets. The sweep and reload evict
70 indexes. A direct `Pac_GetIndex` hit returns the predicted slot
without changing its timestamp. A successful member lookup updates it.

A separate run starts with a fresh cache and synthetic archives.

1. Fill all 32 slots using one shared disk block per archive. Read slot
   zero again, then load a new archive ending in a full table of 63
   entries. Slot one is evicted first, even though zero was loaded first.
2. Load 240 members with 110-byte names. Four names fit per block.
   The 60 name blocks and four table blocks replace every resident
   index. The last member must still resolve to the right ROM offset.
3. Reopen the first small archive. Both chains of the large index must
   be released, leaving just two occupied blocks.

Across the two runs each link checks 112 complete cache snapshots.
On the base, `shift` and `shift-handoff` links, the capacity test also
detected 13 individual instruction changes per link. These included
skipping initialization stores, dropping chain terminators, relocating
only 62 entries in a continuation block and leaving a stale timestamp
on eviction. These are controlled ARM9 calls with simulated SDK I/O.

## Notes

- Member names may contain characters that Windows forbids (`wifi_record_obj_?.lzncgr` in
  `WiFiRanking.pac`); `tools/pac.py` writes them as `%3F`.
- The writer rejects indexes larger than the game's 64-block pool. The
  original reader allocates separate cache blocks even for a shared on-disk block.
