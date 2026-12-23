# NMCR sprite groups and NMAR animations

An NMCR group places several [NANR animations](nanr.md) together.
Each placement is a node. An NMAR frame chooses a group to display
and can also move the whole group.

## Edit a group or a frame

Start with the [PAC extraction](pac.md#build-a-rom-from-the-extracted-members).
Export once to a fresh directory, then check the unedited files.

```sh
python tools/multicell.py export extract/eur_pac/Data_arc_pac extract/eur_pac/multicells
python tools/configure.py eur --multicells extract/eur_pac/multicells
ninja pac-sha1
```

Open the two CSVs for `duel2d/effect2d/star_line` in the export.

- In `star_line.lznmcr.csv`, filter for group 1. Nodes 1 and 2 have
  vertical offsets of 48 and −48. Edit their `x` or `y` independently.
  Both use slot 1, so if you change their NANR `sequence`, change it
  to the same value in both rows.
- In `star_line.lznmar.csv`, sequence 1 displays group 1 for 103 ticks.
  Reduce its `duration` to shorten that interval or change `group` to
  select a different arrangement.

Save and run `ninja pac`. For a subset, mirror the paths below
`Data_arc_pac/` and append `.csv` to each selected filename. Either
CSV works alone. Rerun configure when adding or removing inputs.
A [raw override](pac.md#edit-compressed-members) and a CSV cannot
supply the same file. The build processes NANR, NMCR and NMAR in
that order and checks references against the files it packs.

For standalone use, keep the same-name `.lznanr` beside the NMCR
and the `.lznmcr` beside the NMAR. Use fresh output paths.

```sh
python tools/multicell.py export source.lznmcr source.lznmcr.csv
python tools/multicell.py export source.lznmar source.lznmar.csv
python tools/multicell.py build source.lznmcr source.lznmcr.csv build/edited.lznmcr
python tools/multicell.py build source.lznmar source.lznmar.csv build/edited.lznmar
```

### CSV fields

Use decimal integers and zero-based indices. Rows can move freely.

| NMCR column | Rule |
| --- | --- |
| `group`, `node` | Keep each pair exactly once. Empty groups have no rows. |
| `slot` | Keep the original animation slot for this node. |
| `sequence` | Select a valid NANR sequence. Nodes sharing a slot in a group must agree. |
| `x`, `y` | Signed 16-bit offsets for this node |

NMAR uses the [NANR frame columns](nanr.md#edit-a-frame) with `group`
in place of `cell`. Keep each sequence and frame pair exactly once.
A group can be empty. Only sequences with populated `x` and `y` fields
allow translation. Keep all other blank fields empty.

## Verified BYYP layout

All 158 pairs use LZ11. There are 66 in `RPG2D_TI.pac`, 56 in
`duel2d/effect2d.pac`, 19 in `duel2d/BattleEffect.pac` and 17 in
`RPG2D.pac`. Both formats use a 16-byte little-endian header with a
four-byte signature, byte order marker 0xFEFF, version 0x0100,
decompressed size, header size 16 and block count.

### NMCR

The signature is `RCMN`. The only block is `KBCM`. Its size includes
the eight-byte block header. The call at 0x0201D724 reaches 0x0203E46C.
The routine at 0x0203E4B8 resolves both table offsets relative to the
payload at block +8, then adds the node table address to each group's
node offset.

| Payload offset | Type | Field |
| --- | --- | --- |
| +0, +2 | u16 each | Group count, 0xBEEF |
| +4 | u32 | Group table offset, always 20 |
| +8 | u32 | Node table offset, immediately after the groups |
| +12, +16 | u32 each | Both zero |

Each eight-byte group contains a 16-bit node count, a 16-bit slot count
and a 32-bit byte offset into the node table. The 338 groups contain
1,028 nodes in contiguous runs. Group 0 in each of `effect035` through
`effect038` is empty. Twelve groups share slots across nodes.

Each node stores a 16-bit NANR sequence index, signed 16-bit X and Y
offsets and a 16-bit attribute word. At 0x02040794 the game clears
one state record per slot. The loop at 0x020407DC indexes those records
by the high byte of the attributes and initializes each slot just once.
The call at 0x02040814 selects the sequence. Another path at 0x020409B0
reads both offsets as signed halfwords. The low attribute byte is
0x01 or 0x21 and is preserved.

### NMAR

The signature is `RAMN`. The two blocks are `KNBA` and `LBAL`.
The call at 0x0201D750 goes through 0x0203E1DC to the same
[animation reader](nanr.md#verified-byyp-layout) as NANR. The upper
halfword of the sequence mode is 2. At 0x02040B30 the game uses the
first halfword of a frame value to look up an NMCR group via 0x0203E530.

| Mode | Sequences | Frames | Value fields |
| --- | ---: | ---: | --- |
| 0x20000 | 294 | 298 | u16 group |
| 0x20002 | 12 | 234 | u16 group, 0xBEEF, s16 X, s16 Y |

The translation path at 0x02040B60 reads the last two fields.
The writer reuses the NANR rules for sharing values and padding
each sequence to a four-byte boundary.

The [duel field replay](../shift.md#field-position-lists) exercises
`effect027.lznmar` and `effect028.lznmar` in `duel2d/effect2d.pac`.
Each uses one frame selecting group 0 for 33 ticks. Repacking an
in-memory copy of the first sequence with duration 45 adds twelve
renderer submissions and reaches the view's flag threshold.

## Verification and limits

All 316 CSVs reproduced their compressed members. With the other PAC
converters enabled, all 73 archives matched byte for byte and the ROM
passed SHA-1. A separate test reversed both example CSVs, changed
the two nodes sharing slot 1 in group 1 and made sequence 1 use
group 0 for 50 ticks. The NMAR shrank by four bytes as two frames
now shared a group value. Both standalone outputs matched the ROM.
Restoring the NMAR preserved the node edits. Restoring the NMCR then
recovered the original ROM hash.

The [RPG replay](rpg_ws.md#multicells-for-command-0x380) checks the
selected sequences, translated node positions and stopping times of
14 single-frame groups in linked code. A combined edit changed the
first node's sequence and offsets and shortened playback to seven ticks.

The [title replay](nclr.md#title-copyright-palette) follows a different
six-file loader through animation setup, extended palette transfer and
cleanup for the two copyright variants in `RPG2D_TI.pac`.

**Open.** Attribute bit 5, the final on-screen result and the timing
of multi-frame edits still need runtime verification.

## Title bike

**Verified on BYYP.** The [title graphics replay](../../tools/check_title_graphics.py)
runs the menu at 0x0217A4E0 in overlay 31. After [slot 4](nclr.md#title-copyright-palette),
the calls at 0x0217A5C4 and 0x0217A638 both load `/RPG2D_TI/title_bike`.
Each reads the same six members, including 0x9580 bytes of NCGR tile
data destined for sub OBJ offset 0x2000. The palettes have separate
destinations. Addresses below refer to the unshifted build.

| Slot | Extended OBJ palette | Animator offset | NMAR sequence | NMCR group | NANR sequence and node offset |
| --- | ---: | ---: | ---: | ---: | --- |
| 5 | 0xA00 | 0x224 | 1 | 1 | 2 at (64, 46) |
| 6 | 0xC00 | 0x288 | 0 | 0 | 1 at (0, 15), then 0 at (−64, −16) |

Both animators are relative to 0x021CAF8C. Each gets 0xB8 bytes of
work space for two 0x5C-byte entries, even though group 1 uses only
one. At 0x0217B570 a nonzero first word of the context suppresses both
draws. With zero, the code binds each slot's proxies at 0x02166F64,
draws relative to (128, 80) and advances the animation once. The test
checks the translations in 20.12 fixed point and the sequence pointer
at each submission to 0x02041C5C and follows the cells into [OAM](#title-oam-uploads).

With selector 1 and the packed file path, the 27 menu passes lead
into 35 [confirmation draws](#new-game-confirmation). In English the
replay then calls 0x0217B570 for the two bike slots alone through
draw 2,437. Each draw uses the current pose before
advancing. The single-frame NMAR clocks wrap after 360 ticks. The NANR
sequences keep advancing independently. On draw 361, sequences 2, 1
and 0 use zero-based frame indices 24, 12 and 24. Restarting them at
zero would give 45 sub-engine objects where the game submits 44.

The three cycles of 84, 87 and 84 ticks first return to their joint
start at tick 2,436. The test compares both OAM images through that
first repeat. All 19 links passed. The base link also passed with
simulated DMA1. See [moving bikes in melonDS](#moving-bikes-in-melonds)
for the separate pixel comparison.

The replay calls 0x02179288 after the [last two loads](#selection-wing-and-wireless-icon)
or at the missing Korean Wi-Fi request.
It releases the four retained banks for each slot in order. Separate calls
to 0x021672D8 release the work buffers. Both file modes and all seven
selector values passed on 19 links. The test
rejected 16 changes to sequence selection, drawing and cleanup in
`shift-ov031` RAM.

### Try a combined edit

Use the [palette](nclr.md#edit-colors) and [multicell](#edit-a-group-or-a-frame)
exports. Copy the following files under `RPG2D_TI/` in two fresh input
directories. Edit only the copies.

| Input directory | File | Change |
| --- | --- | --- |
| `palettes` | `title_bike.lznclr.csv` | Set red to 31 in bank 0, index 1. |
| `multicells` | `title_bike.lznmcr.csv` | Move node 0 of group 1 to (57, −11). |
| `multicells` | `title_bike.lznmar.csv` | Set the duration of sequence 0, frame 0 to 1. |

With the [shift builds](../shift.md) available, run the replay against
the edited archive. Substitute the paths of the two input directories.

```sh
python tools/configure.py eur --palettes palettes --multicells multicells
ninja pac
python tools/check_title_graphics.py build/eur/mod build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds
```

Only these three of the 402 archive members changed. All menu runs
sent color 1 as 0x001F to both palette destinations. Only slot 5 used
the new coordinates. Slot 6 wrapped to time zero on its first update
while slot 5 reached 0x1000. Restore the original configure options
and run `ninja rpg-refs pac-sha1` to check the script references and ROM.

## Localized title labels

**Verified on BYYP.** After the bike loads, the ARM caller at 0x0217A4E0
reads bits 8–10 of the word at `gSaveProfile + 0x2438` via 0x0217A434.
Values 0–6 select `j`, `EN`, `GE`, `FR`, `IT`, `SP` and `KR`. This is
independent of the [copyright selector](nclr.md#title-copyright-palette).
The caller appends the suffix to each prefix below. The loader replaces
`/data/` with `/RPG2D_TI/` and requests six banks per label.

| Call | Slot | Prefix | Sub OBJ tiles | Extended palette | Animator offset |
| --- | ---: | --- | ---: | ---: | ---: |
| 0x0217A6C0 | 2 | `/data/title_continue_` | 0xB800 | 0x400 | 0xF8 |
| 0x0217A734 | 1 | `/data/title_newgame_ex_` | 0xD400 | 0x200 | 0x94 |
| 0x0217A7A8 | 0 | `/data/title_newgame_` | 0x10800 | 0 | 0x30 |
| 0x0217A820 | 3 | `/data/title_wifi_` | 0x12C00 | 0x600 | 0x15C |

The [replay](../../tools/check_title_graphics.py) compares the NCGR tile
bytes and 512 palette bytes at the transfer calls and checks the
[bank I contents](nclr.md#title-palette-memory). It checks the NCER,
NANR, NMCR and NMAR pointers, the animator relative to 0x021CAF8C and
the work allocation. The menu cleanup at 0x02179288 frees the retained
banks in slot order 4, 5, 6, 2, 1, 0, 3, 8, 9. Work is freed separately.

Only 27 of the 28 label and language combinations have files in
`RPG2D_TI.pac`. With profile value 6 the test checks the first three
labels and stops at the request for `/RPG2D_TI/title_wifi_KR.LZNCER`.
It then invokes cleanup on the populated slots. Whether this language
is reachable in BYYP or the game can recover from the missing file
remains open.

### Selection and drawing

With all four labels loaded, 0x02179768 selects sequence 0 for the
chosen item and 1 for the others. Both sequences loop a single group
for four ticks in the original data. Unselected Japanese and Italian
Wi-Fi labels add one to the node's Y coordinate. The other nodes have
zero offsets. The table gives the Y origins before node offsets.

| Profile | Extra item | New Game | New Game EX | Continue | Wi-Fi |
| --- | --- | ---: | ---: | ---: | ---: |
| Absent | No | 48 | — | — | 120 |
| Present | No | 32 | — | 64 | 120 |
| Present | Yes | 16 | 48 | 80 | 120 |

For each visible choice the test verifies the normal draw and blink
ticks 1 and 4. Tick 1 skips the selected item and tick 4 draws it.
The test checks the cursor, proxies, translations, animation pointers
and first tick. The [wing and icon](#selection-wing-and-wireless-icon)
follow the labels. The [screen check](#title-pixels-in-melonds) covers
the initial two-item layout.

Across 19 links the replay passed 266 standalone copyright cases,
1,596 menu cases with all four labels and 266 Korean cases ending at
the missing request. Each complete menu case checks all nine visible
choices across the three layouts at the three draw states above.
The test caught 15 single-bit changes in separate copies of
`shift-ov031` memory covering the suffix, tile offsets, selection,
blink, positioning and bank cleanup.

### Edit the Spanish New Game label

Use the [combined edit procedure](#try-a-combined-edit) with fresh
input directories. Copy only these files from the exports, preserving
the `RPG2D_TI/` subdirectory.

| Directory | File | Edit |
| --- | --- | --- |
| `palettes` | `title_newgame_sp.lznclr.csv` | Change red from 0 to 31 at bank 0, index 1. |
| `multicells` | `title_newgame_sp.lznmar.csv` | Change the duration of sequence 0, frame 0 from 4 to 1. |
| `multicells` | `title_newgame_sp.lznmcr.csv` | Move node 0 of group 1 from (0, 0) to (5, −3). |

On the mod, shifted overlay 31 and combined handoff links the 42 Spanish
menu runs transferred color 1 as 0x001F. The selected label wrapped to
time zero after its first tick. Only the unselected label used the new
translation. The other 294 replay summaries were unchanged. These
three members alone changed out of 402. Restoring
the original inputs reproduced the ROM SHA-1 and all script references.

## Selection wing and wireless icon

**Verified on BYYP.** The [title replay](../../tools/check_title_graphics.py)
runs the rest of 0x0217A4E0 after the four labels load. Its last two
calls to 0x02167644 take fixed paths under `/data/`. Each requests
six files under `/RPG2D_TI/`. Slot 7's work pointer stays untouched.

| Call | Stem | Slot | Sub OBJ tiles | Palette | Animator relative to 0x021CAF8C |
| --- | --- | ---: | ---: | ---: | ---: |
| 0x0217A8B8 | `title_select_wing` | 8 | 0x16000 | 0x1000 | 0x350 |
| 0x0217A94C | `title_wlink_icon` | 9 | 0x17800 | 0x1200 | 0x3B4 |

Relative to 0x021CAB4C, the wing keeps NCER, NANR, NMCR and NMAR at
+0x20, +0x34, +0x68 and +0x64. The icon uses +0x60, +0, +0x24 and +4.
Cleanup at 0x021793D0 and 0x021793F8 releases those banks in that order.
The loader already released the temporary NCGR and NCLR buffers.
Both original timelines loop a single frame of group 0 for four ticks.
Each group has one node at (0, 0) using sequence 0.

The call at 0x02179E20 runs 0x02179858 before the menu loads. It copies
two coordinate pairs from 0x02181C98 using the profile language. The
icon's Y is always 128. Language 6 copies the Japanese coordinates but
hits the [missing Wi-Fi label](#localized-title-labels) before the icon loads.

| Icon X | Japanese | English | German | French | Italian | Spanish |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Wi-Fi selected | 23 | 0 | 40 | 12 | 9 | 7 |
| Other choice | 31 | 8 | 48 | 24 | 27 | 22 |

The [menu draw passes](#title-menu-draw-order) start with the labels.
They set the row, 0x0217B840 draws the icon and 0x0217B7F0 draws
the wing at X = 0 on that row. Both clocks advance across 27 passes
without a sequence reset. A
nonzero first context word suppresses both draws. Clearing either
cell bank suppresses that sprite. On 19 links, 1,596 menu runs reached
both draws. The replay caught 19 single-bit changes in separate copies
of `shift-ov031` RAM, including swapped bank checks and wrong release
addresses.

### Edit the wing and icon

Use the [combined edit procedure](#try-a-combined-edit) with fresh CSV
directories. For each stem copy its `.lznclr.csv` under `palettes/RPG2D_TI/`
and its `.lznmar.csv` and `.lznmcr.csv` under `multicells/RPG2D_TI/`.
Edit color 1 of bank 0, frame 0 of sequence 0 and node 0 of group 0.

| Stem | RGB components | Duration | Node offset |
| --- | --- | ---: | --- |
| `title_select_wing` | 31, 0, 0 | 1 | (5, −3) |
| `title_wlink_icon` | 0, 31, 14 | 3 | (−4, 2) |

Only these six members changed out of 402 in `RPG2D_TI.pac`. On the
mod, shifted overlay 31 and combined handoff links, 252 runs transferred
colors 0x001F and 0x3BE0 and used separate node translations. The wing
clock wrapped on each draw and the icon clock on every third draw.
The other 84 summaries stayed identical. Restoring the original inputs
reproduced the ROM SHA-1 with no changes to 31,378 script references.

## Title menu draw order

**Verified on BYYP.** The [title replay](../../tools/check_title_graphics.py)
executes three stretches of ARM code inside the overlay 31 update at
0x0217CB64. Each starts with the title context in r4 and ends immediately
after the last call shown. The test supplies the layout, selected item
and blink state. It exercises the call sites independently of the branches
that normally lead to them.

| Draw | Slot | First call site | Second | Third |
| --- | --- | --- | --- | --- |
| Visible labels | 0–3 | 0x0217CC58 | 0x0217CD10 | 0x0217CE50 |
| Wireless icon | 9 | 0x0217CC60 | 0x0217CD18 | 0x0217CE58 |
| Selection wing | 8 | 0x0217CC68 | 0x0217CD20 | 0x0217CE60 |
| Bike | 5 then 6 | 0x0217CC70 | 0x0217CD28 | 0x0217CE68 |
| Copyright | 4 | 0x0217CC78 | 0x0217CD30 | 0x0217CE70 |

For each of the nine visible choices the test runs the first pass with
normal labels, the second at blink tick 1 and the third at tick 4.
The wing retains the selected row when its label is hidden. Label
selection restarts the visible label clocks. The other five animators
advance on every pass, including the blink. Setting the first context
word to 1 suppresses the entire first pass.

At 0x0217B5F0 a null cell bank at 0x021CAB4C +0xB0 also suppresses
slot 4. Otherwise the routine binds the slot, draws the animator at
context +0x1C0 and advances it once. The two position words at
0x021878FC +0x10 are 0x3000 and 0x9C000, giving an origin of (3, 156)
before the node translation. Both [copyright variants](nclr.md#title-copyright-palette)
use sequence 0, group 0 and a single node at (0, 0). The Japanese
clock wraps after four draws and the English clock after five.

Across 19 links, 1,596 menu loads reached all 27 passes. The 266
standalone loads ran the slot 4 draw in isolation. The 266 Korean
cases stopped at the missing Wi-Fi request before the menu draw.
The test detected ten changes in private copies of shifted overlay 31
RAM, including omission of each copyright call and changes to both
position words. The [screen check](#title-pixels-in-melonds) covers
the first menu after the intro. Later selections and transitions remain open.

### Edit both copyright variants

Follow the [combined edit procedure](#try-a-combined-edit) with separate
copies of each stem's palette and multicell CSVs under `RPG2D_TI/`.
Set palette bank 0 color 1, sequence 0 frame 0 and group 0 node 0 as
follows. Keep all other values unchanged.

| Stem | RGB5 | Duration | Node X, Y |
| --- | --- | ---: | --- |
| `title_copyright_en` | 31, 0, 0 | 3 | 6, −5 |
| `title_copyright_j` | 0, 31, 31 | 7 | −2, 4 |

Exactly six of the 402 archive members changed. On the mod, shifted
overlay 31 and combined handoff builds, 288 loads transferred color
0x001F and 48 transferred 0x7FE0. The 252 complete menus and 42
standalone cases also checked the new node translations and clocks.
The other 42 cases reached the missing Korean request after loading
the copyright. No other slot's summary changed.

## Title OAM uploads

The [title replay](../../tools/check_title_graphics.py) runs the linked
tile loader and renderer in Unicorn. The default selects CPU copies by
setting the DMA channel at 0x020AEA38 to −1. With [`--dma`](nclr.md#title-dma)
the linked code programs DMA1 for tiles, palettes, OAM and buffer resets.
Both paths compare each NCGR payload in sub OBJ memory before the
loader frees its buffer, then check the
entire 128 KiB at 0x06600000 in load order. Both bike loads write the
same range. The three Korean labels each write 0x4000 bytes, so later
writes replace parts of earlier ones at offsets 0xD400–0xF7FF and
0x10800–0x113FF. No Korean draw is assumed after the missing request.

The test calls 0x02166B24 to initialize both managers. During drawing,
0x02166FD4 submits cells via 0x02041C5C. The callback at 0x02166B90
passes individual objects to 0x0203F464. An [independent calculation](../../tools/check_title_oam.py)
selects each NANR frame by elapsed ticks and reads the NCER objects in
cell order. It adds the draw origin, node and frame translations to
each object, wrapping X to nine bits and Y to eight. Tile offsets use
128-byte units. The palette index comes from the title slot.

After each draw pass, the replay compares both 128-entry buffers and
calls 0x02179428. This runs 0x02167CC8 first for the sub engine, then
for the main engine. Each copies 1,024 bytes to OAM at 0x07000400 and
0x07000000 respectively. The main buffer stays blank. Initialization
fills halfwords with 192, while the reset after each upload fills
32-bit words with 192. The comparison includes unused entries and the
fourth halfword of each object.

### Edit copyright cells

Use the six [copyright edits](#edit-both-copyright-variants) in
`palettes/RPG2D_TI/` and `multicells/RPG2D_TI/`. Copy the matching
[NCER exports](ncer.md#edit-a-sprite) to `cells/RPG2D_TI/`. Change
only cell 0, object 0 in each file as shown below. The last columns
give the three attribute halfwords at 0x07000400 in the standalone draw.

| File | X, Y | hflip, vflip | Priority | Original | Edited |
| --- | --- | --- | ---: | --- | --- |
| `title_copyright_en.lzncer.csv` | 188, −3 | 1, 0 | 2 | `209C 40C3 4000` | `2094 50C5 4800` |
| `title_copyright_j.lzncer.csv` | −6, 2 | 0, 1 | 1 | `609C C003 4000` | `60A2 E1FB 4400` |

From a default configuration with Unicorn installed, run the base
link with both sets of data and restore the original build.

```sh
ninja sha1
python tools/check_title_graphics.py build/eur
python tools/check_title_graphics.py build/eur --dma
python tools/configure.py eur --cells cells --palettes palettes --multicells multicells
ninja pac
python tools/check_title_graphics.py build/eur --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_title_graphics.py build/eur --dma --rom build/eur/pac/yugioh2011_eur.nds
python tools/configure.py eur
ninja rpg-refs pac-sha1
```

Only eight of the 402 members changed. Across 19 links each data set
passed 266 standalone draws and 1,596 complete menus, each with 27
passes and nine separate label probes during blinking. Another 266
loads stopped at the missing Korean file. The replay detected twelve
individual RAM changes in `shift-ov031`, including skipped submissions,
uploads and resets. The test controls the frame boundaries and checks
[palette memory](nclr.md#title-palette-memory) after every copy.
The screen check below follows the edits into the running game.

## Title pixels in melonDS

On Windows, install Pillow with window capture support and Unicorn
in the project's Python environment. Tested with Pillow 13.0.0,
Unicorn 2.1.4 and standalone melonDS 1.1. Run this after `ninja pac`
in the [eight-member example](#title-oam-uploads), before restoring the
default configuration. Omit the second ROM to check only the base game.

```powershell
python tools/check_melonds_title.py C:\tools\melonDS.exe build/eur/yugioh2011_eur.nds build/eur/pac/yugioh2011_eur.nds --language all
```

The [screen test](../../tools/check_melonds_title.py) copies the executable
and each ROM into a fresh portable directory per language. It starts
with no profile on a private Windows desktop, disables the frame limit
and lets the game play the intro. The default language is `EN`.
Use `--seconds` to change the 60-second timeout per boot.

The test takes the bottom 256 by 192 pixels of the client area. It
compares the upper five bits of each RGB channel with the decoded
palette. It expands 8-bit tiles in OBJ order, applies the node offsets
and flips and skips transparent index zero. The first object at each
pixel wins in these layers. New Game covers part of the selection wing.
Each boot needs three distinct [bike poses](#moving-bikes-in-melonds)
with every predicted opaque pixel matching. The counts below cover
the five static groups and exclude covered pixels.

| Firmware | New Game | Wi-Fi | Icon | Wing | Copyright | Total per image |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 Japanese | 1,500 | 1,670 | 256 | 3,338 | 2,492 | 9,256 |
| 1 English | 1,857 | 1,894 | 256 | 3,080 | 2,492 | 9,579 |
| 2 French | 2,393 | 2,433 | 256 | 2,553 | 2,492 | 10,127 |
| 3 German | 2,337 | 2,118 | 256 | 2,550 | 2,492 | 9,753 |
| 4 Italian | 2,777 | 2,830 | 256 | 2,092 | 2,492 | 10,447 |
| 5 Spanish | 2,757 | 2,794 | 256 | 2,121 | 2,492 | 10,420 |

The localized labels change with the firmware. All six boots use
the English copyright artwork, including the Japanese menu. In the
edited build, the 1,571 pixels using color 1 change from black to
red, matching the [bank I prediction](nclr.md#title-palette-memory)
at 0x068A0802. The first object starts at (197, 148) with horizontal
flip, previously (195, 156). Comparing an original English frame
with the edited prediction or vice versa gave 2,340 mismatches.

The [shifted builds](../shift.md#runtime-checks-and-limits) also exercise
the English menu. The visibility of the Japanese copyright variant
remains open.

### New Game confirmation

An existing profile opens a [warning](../shift.md#existing-profile-warning)
with text and a background frame. The blink and fade test below starts
with an empty save.

On the [no-profile route](../shift.md#follow-the-transition-from-overlay-2-to-16),
number the draw that accepts A as tick 0. Overlay 31 submits New Game
on ticks 0, 4, 8, 12, 16, 20, 21, 25, 29 and 33. When it skips the
label, the wing underneath becomes visible. Wi-Fi, its icon, the wing,
both bike groups and the copyright stay active. The packed selector 1
replay starts just after input and compares both OAM images on each of
the 35 draws in all six complete menus. The bikes keep their clocks.

The timer wraps after draw 20. Both engines start darkening on that
update at level 2, then advance one level per update to black at 16.
This accounts for two consecutive visible draws at levels 2 and 3.
The label also appears at levels 7, 11 and 15.

On Windows, add `--select` to send A to the isolated melonDS window
after the three menu poses match.

```powershell
python tools/check_melonds_title.py C:\tools\melonDS.exe build/eur/yugioh2011_eur.nds --language all --select
```

The upper screen's peak channel gives the fade level independently
of the lower menu. For each opaque static sprite pixel the expected
six-bit channel is `floor(channel5 * (16 - level) / 8)`. The test
recomposes the lower screen with and without the label. A capture
can span two frames, so only complete matches count. Each run needs
two or more disappearances followed by reappearances before the fade,
at least six distinct increasing levels from the range 2–15 (starting
at 6 or earlier and ending at 12 or later), and two black screens
in the same capture. The emulator samples the sequence. The linked
code replay checks every update.

To try a visible edit, copy just `RPG2D_TI/title_newgame_en.lznclr.csv`
from the palette exports into a fresh `palettes/RPG2D_TI/` directory.
Replace `0,25,18,1,1` with `0,25,0,31,0` and run from a default build.

```powershell
python tools/configure.py eur --palettes palettes
ninja pac
python tools/check_melonds_title.py C:\tools\melonDS.exe build/eur/pac/yugioh2011_eur.nds --select
python tools/configure.py eur
ninja pac-sha1
```

The English menu changes 45 pixels while the label is visible and
none while it is hidden. The edited boot matched all 14 intermediate
levels. This test ends at black, before the next scene.

### Moving bikes in melonDS

The same command checks slots 5 and 6. To test the [combined bike
edit](#try-a-combined-edit), use its three input files in place of
the copyright edits and run the screen test before restoring the build.

The [screen test](../../tools/check_melonds_title.py) derives 15 distinct
sets of object attributes per node. Iterating all three sequences at
the same tick gives 273 distinct combinations over the [joint cycle](#title-bike).
Each capture must match one combination across all three bikes.
Matching the nodes independently could accept a pose the game never draws.
The test needs at least one visible opaque pixel from each node.

The static menu covers parts of the bikes. The copyright objects
come last but do not overlap the bikes in either layout. Within the
bikes, slot 5 precedes both nodes in slot 6. A nonzero texel in an
object with attribute 0 bit 10 set masks objects behind it. Palette
index 1 occurs only in those shadow objects. After finding a pose from
the opaque pixels, the test checks the [blended colors](#bike-shadows-and-background-scroll).
The move to (57, −11) is visible in the screen test.

Both layouts passed in all six firmware languages. In English the
predicted opaque pixel counts over all 273 poses are as follows.

| Group and node | Original | Combined edit |
| --- | ---: | ---: |
| 1, 0 | 2,312–2,345 | 1,162–1,233 |
| 0, 0 | 2,678–2,702 | 2,227–2,340 |
| 0, 1 | 1,755–1,846 | 1,755–1,846 |

In an 18-image English sample, seven matched one pose each. In the
other eleven, upper and lower rows matched adjacent ticks with a split
between rows 22 and 43. The test discards mixed captures. It establishes
neither real-time playback speed nor the exact tick of a sampled pose.

### Bike shadows and background scroll

**Verified on BYYP.** The menu setup at 0x0217AA28 calls
`G2x_SetBlendAlpha_` at 0x0217AA84. The [ARM replay](../../tools/check_title_graphics.py)
skips the two preceding sound calls and checks 0x0B080840 at 0x04001050.
The second target is sub BG3. The weights for a translucent object
and the background are 8 and 11. After the menu update, 0x0217D0F0
calls 0x02178F88. It subtracts 20 from the word at 0x021CAB4C +0x54
and writes the low nine bits to 0x0400101C. Starting from zero gives
128 distinct positions. Starting separately from 19 gives 511 after
one update and exercises the two low bits that stay clear in the cycle.

The [screen check](../../tools/check_melonds_title.py) expands both
[NSCR panels](nscr.md#title-background-in-memory) with the NCGR tiles,
flip bits and NCLR colors. It requires a unique horizontal offset that
explains every exposed background pixel across rows 48–191. This band
includes all three shadows. Some captures show the preceding scroll
position on the first few rows, so the test makes no claim about the
background above row 48. A split within the checked band fails if the
visible pixels require different offsets.

For each visible shadow pixel the test compares the high six bits of
each captured channel. With five-bit foreground and background channels
`f` and `b`, the observed melonDS 1.1 result is
`min(63, (8 * f + 11 * b + 4) // 8)`. This describes the tested colors
in the emulator. Physical display timing and rounding remain open.

To reproduce the edit, copy two exported files to fresh input directories.
Keep the `RPG2D_TI/` subdirectory in each.

* In `palettes/RPG2D_TI/title_bike.lznclr.csv`, set bank 0, index 1 to
  (31, 0, 0).
* In `maps/RPG2D_TI/title_bg01.lznscr.map.csv`, set horizontal flip at
  (0, 10) and (32, 10), both flips at (8, 13) and (40, 13), and vertical
  flip at (16, 16) and (48, 16).

```sh
python tools/configure.py eur --palettes palettes --maps maps
ninja pac
python tools/check_title_graphics.py build/eur/mod build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_title.py melonDS.exe build/eur/yugioh2011_eur.nds build/eur/pac/yugioh2011_eur.nds --language all
```

Only the two intended members changed. Both ROMs passed with three
distinct poses per boot in all six firmware languages. In a separate
English sample, eight captures with a single matching pose covered
14,015 visible shadow pixels. Holding each pose and scroll fixed, the
original palette failed on all eight. Reverting only the map prediction
also failed on all eight. Across the sample, all six changed cells had
visible differences outside the sprites. The replay caught eleven
single-bit changes in separate copies of `shift-ov031` RAM.
Restore the original configure options and run `ninja rpg-refs pac-sha1`.

### Change visible bike colors

Start from the default build and copy only `RPG2D_TI/title_bike.lznclr.csv`
from the [palette export](nclr.md#edit-colors) into a fresh `palettes`
directory. In bank 0, replace the RGB5 components at index 68 with
(31, 0, 0), at 13 with (0, 31, 0) and at 184 with (0, 0, 31).

```powershell
python tools/configure.py eur --palettes palettes
ninja pac
python tools/check_melonds_title.py C:\tools\melonDS.exe build/eur/pac/yugioh2011_eur.nds
python tools/configure.py eur
ninja rpg-refs pac-sha1
```

Only the palette changed among the 402 title members. The three
English captures had 90–93 pure red, 263–268 pure green and 221–235
pure blue pixels on the visible bikes. Counts vary with the pose.
None of these captures matched any of the 273 original poses.
Restoring the default configuration reproduced the original ROM.
