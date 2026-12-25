# NSCR screen maps

## Edit a screen

The [screen tool](../../tools/nscr.py) exports 271 maps from five BYYP
archives. Start with the [PAC extraction](pac.md#build-a-rom-from-the-extracted-members).
Every `.lznscr` has a matching [NCGR](ncgr.md) tile sheet and
[NCLR](nclr.md) palette in the same archive. Keep the three extracted
files together. The exporter protects existing CSVs and can share a
directory with the [NTBG maps and NTTX block tables](ntbg.md).

```sh
python tools/nscr.py export extract/eur_pac/Data_arc_pac extract/eur_pac/maps
python tools/configure.py eur --maps extract/eur_pac/maps
ninja pac-sha1
```

Open a `.lznscr.map.csv` in a text or spreadsheet editor. Keep the
header and every coordinate exactly once. Rows can be reordered.
Coordinates start at (0, 0) in the top left. Run `ninja pac` after
saving. To edit a subset, mirror the paths under `Data_arc_pac/`
and append `.map.csv` to each selected member. Rerun configure when
adding or removing inputs.

| Column | Meaning |
| --- | --- |
| `x`, `y` | Column and row in 8×8 cells |
| `tile` | Zero-based NCGR tile index, at most 1,023 |
| `hflip`, `vflip` | Horizontal and vertical flip flags, each 0 or 1 |
| `bank` | Palette bank ID from NCLR, always zero for color mode 1 |

Use `--tiles` and `--palettes` alongside `--maps` to change the companion
files. The PAC writer checks tile and bank references against the versions
being packed, including companion replacements. A raw override and a CSV
cannot supply the same screen. For a single member use fresh output paths.

```sh
python tools/nscr.py export menu.lznscr menu.lznscr.map.csv
python tools/nscr.py build menu.lznscr menu.lznscr.map.csv build/edited.lznscr
```

## Verified BYYP layout

After [LZ decompression](pac.md#lz10-and-lz11) every file has the
following little-endian fields. The ARM9 routine at 0x0203E6A8 looks up
the `NRCS` block through 0x0203E6D8 and returns its payload address at
block +8. Calls include 0x0215D50C in overlay 29 and 0x02167E68 in
overlay 31.

| Offset | Type | Field |
| --- | --- | --- |
| 0 | 4 bytes | `RCSN` |
| 4, 6 | u16 each | Byte order 0xFEFF, version 0x0100 |
| 8 | u32 | File size |
| 12, 14 | u16 each | First block offset 16, block count 1 |
| 16 | 4 bytes | `NRCS` |
| 20 | u32 | Block size including its header |
| 24, 26 | u16 each | Width and height in pixels |
| 28, 30 | u16 each | Color mode and map format, the latter always zero |
| 32 | u32 | Byte count of the cell array |
| 36 | u16 array | One word per 8×8 cell |

The 209,920 words use bits 0–9 for the tile, 10 and 11 for the two
flip flags and 12–15 for the bank. Every tile index fits the companion
sheet. The writer preserves the original 36-byte header.

| Color mode | Maps | NCGR depth | Observed palette use |
| --- | ---: | --- | --- |
| 0 | 22 | 4 bits | Bank numbers can be sparse |
| 1 | 248 | 8 bits | Bank 0 |
| 2 | 1 | 8 bits | `RACE/r01_radar` has 16 banks and uses bank 0 |

In `RPG2D/mess_w`, twelve cells select bank 3 although the matching
NCLR contains only banks 0 and 1. The writer lets a cell retain its
original bank when the local palette lacks it. It rejects assigning
a missing bank to another cell. In `RPG2D_TI/title_reset` the NCGR uses
4-bit tiles and the NCLR holds one 256-color bank. All cells select
bank 0. Runtime palette selection in `title_reset` remains open.

## Message layers on field return

On [return from the exchange menu](rpg_ws.md#card-exchange-and-scene-cleanup)
the field loads three sets of NCLR, NCGR and NSCR files. The
[graphics check](../../tools/check_field_graphics.py) compares the
decoded tiles, maps and palette bytes in the following locations.

| Set | Tiles | Map | Palette |
| --- | --- | --- | --- |
| `message` | 0x06200000 | 0x0620D800 | 12 consecutive banks from 0x05000400 |
| `mess_w` | 0x06208000 | 0x0620E000 | Overwrites the first two banks at 0x05000400 |
| `select_p02` | 0x06000000 | 0x06003800 | Three banks at 0x05000000 |

At this point sub BG1 control reads 0x1C09. The loader saves the
first five columns of the first three `mess_w` rows in column order
at 0x021BCB24 + 0x7BC and clears those cells in VRAM. All twelve bank-3
cells reference transparent tiles in the original NCGR. The cell at
(1, 1) is among the fifteen saved cells.

Run `python tools/check_exchange_return.py build/eur build/eur/shift-ov031`
on stock builds with Unicorn installed. One English case makes two CSV
edits in memory, repacks `RPG2D.pac` and loads the edited layers.

| File under RPG2D | Original row | Edited row |
| --- | --- | --- |
| `mess_w.lznscr.map.csv` | `17,15,17,0,0,3` | `17,15,35,0,0,3` |
| `message.lznclr.csv` | `3,2,2,8,6` | `3,2,31,0,0` |

The cell changes from 0x3011 to 0x3023. The first pixel of tile 35
selects color 2. The value at 0x05000464 changes from 0x1902 to
0x001F, confirming that bank 3 still comes from `message`. Rebuilding
with the original rows restores the entire PAC byte for byte. This
checks VRAM before screen composition.

## Panel order

The 266 screens of 256×192 pixels and four of 256×256 use row order.
The 512×192 `RPG2D_TI/title_bg01` stores the left 32×24 cells followed
by the right 32×24 cells. In the CSV, (32, 0) refers to stored word 768
and (0, 1) to word 32.

Color continuity first suggested this layout. For the wide screen,
decode the companion tiles and palette, then sum the absolute differences
in the three 5-bit channels between adjacent pixels across tile boundaries.
The two-panel interpretation gives 16,673 horizontally and 21,006
vertically. Using 64 consecutive cells per row gives 17,335 and 79,377.
The [title replay](#title-background-in-memory) confirms the layout and
[melonDS captures](multicell.md#bike-shadows-and-background-scroll) verify both flip bits.

## Title background in memory

**Verified on BYYP.** The call at 0x02179FB8 reaches 0x02168434 in
overlay 31. At 0x02168498 the loader receives `/RPG2D_TI/` and
`title_bg01`. The [background replay](../../tools/check_title_graphics.py)
enters after scene allocation at 0x02168480 and stops at 0x021684D0.
It supplies decoded members for packed and direct requests. The game
releases the three buffers after the call to 0x02043DA4 with layer 7.

| Resource | Source offset | Bytes | Destination |
| --- | ---: | ---: | --- |
| NCLR | 0x28 | 0x200 | 0x05000400 |
| NCGR | 0x30 | 0xE000 | 0x06210000 |
| NSCR left | 0x24 | 0x600 | 0x0620F000 |
| NSCR right | 0x624 | 0x600 | 0x0620F800 |

The test checks the palette and tile payloads at the DMA boundary.
The linked code writes both panels to emulated memory with sub BG3
control 0x5E90. The last 0x200 bytes of each 0x800-byte screen block
retain their guard values. A row-major copy of the entire 0xC00-byte
payload would overwrite the first gap and misplace the right panel.

## Rebuild checks

All 271 CSVs reproduced the compressed members byte for byte. The 73
archives and the ROM also matched with the other editable data enabled.
In copies of `mess_w` and `title_bg01`, reversing the CSV rows and
editing cells (0, 0) and (32, 0) respectively changed only the intended
words. Restoring the second CSV rebuilt just its archive and kept the
first edit.

The [std04 background replay](rpg_ws.md#backgrounds-for-command-0x400)
checks every cell in the sub BG3 map at 0x0620F800. Redirecting a script
row to `evbg13` and changing its first tile and horizontal flip flag
produced the expected word 0x0401 in emulated memory.
