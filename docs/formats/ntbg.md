# NTBG backgrounds and objects, NTTX textures and NTPL palettes

## Edit colors

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Run the following export once. The `--palt` switch selects `.5bg`, `.5pl`,
`.lz5bg` and `.lz5tx` files when scanning a directory. Their CSVs can share a directory
with the [NCLR palettes](nclr.md). Existing tables are never overwritten.

```sh
python tools/nclr.py export --palt extract/eur_pac/Data_arc_pac extract/eur_pac/palettes
python tools/configure.py eur --palettes extract/eur_pac/palettes
ninja pac-sha1
```

Open a palette CSV. Each row has a zero-based `index`
and integer `red`, `green` and `blue` channels in the range 0–31. Supply
every original index exactly once, in any order. Keep the original number
of colors. Run `ninja pac` after editing.

**Duel palettes.** Overlay 3 can overwrite the last 32 colors at runtime.
In the 16-way selector at 0x02183D1C, cases 0–9, 14 and 15 load 256-color
`duel2d_pc_dw*.lz5bg` files from `duel2d.pac`. At 0x02183E2C the game
applies a [gradient](../code_progress.md#main-frame-helpers) to indices
224–255. Cases 10–13 load `duel2d_npc_dw01`, `02`, `07` and `23`
respectively, each with 224 colors, and skip the call.

To work on a subset, mirror the extracted paths below `Data_arc_pac/`
and append `.csv` to each selected filename. Rerun configure when adding
or removing tables. A [raw override](pac.md#edit-compressed-members) and
a CSV cannot supply the same member.

For a single file, the tool detects the format from the decompressed
header. The template supplies the original layout and compression mode.

```sh
python tools/nclr.py export source.lz5bg source.lz5bg.csv
python tools/nclr.py build source.lz5bg source.lz5bg.csv build/edited.lz5bg
```

## Uncompressed members

The same export commands cover nine `.5bg` backgrounds and seven `.5pl`
palettes. The build preserves the storage mode of each PAC member. A
standalone NTPL palette has one PALT block, with 16 or 256 colors starting
at file offset 0x1C. Its total size is 28 plus twice the color count.
Keep the archive directory in each path. Both `DCustom` and `Getpack`
contain a `tanka.5pl` with its own CSV.

To try a subset without changing existing exports, use fresh directories.
The first three commands select the same 4-bit background. The fourth adds
an independent palette from another archive.

```sh
python tools/bgtiles.py export extract/eur_pac/Data_arc_pac/cpuduel/graph_frame.5bg extract/demo/tiles/cpuduel/graph_frame.5bg.png
python tools/bgmap.py export extract/eur_pac/Data_arc_pac/cpuduel/graph_frame.5bg extract/demo/maps/cpuduel/graph_frame.5bg.map.csv
python tools/nclr.py export extract/eur_pac/Data_arc_pac/cpuduel/graph_frame.5bg extract/demo/colors/cpuduel/graph_frame.5bg.csv
python tools/nclr.py export extract/eur_pac/Data_arc_pac/DCustom/tanka.5pl extract/demo/colors/DCustom/tanka.5pl.csv
python tools/configure.py eur --tiles extract/demo/tiles --maps extract/demo/maps --palettes extract/demo/colors
ninja pac-sha1
```

In `logo.pac` all seven plain backgrounds initially equal their decoded
`.lz5bg` counterparts. These are separate members. The [startup
sequence](../code_progress.md#overlay-2-startup-logos) requests compressed
logos. Editing `nintendo.5bg.png` leaves `nintendo.lz5bg` unchanged.

After editing, check the rebuilt data with [Unicorn](../shift.md)
and the [ARM9 graphics test](../../tools/check_plain_graphics.py).

```sh
ninja pac shift shift-handoff
python tools/check_plain_graphics.py build/eur build/eur/shift build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds
```

The test passes each member directly to `Display_LoadGraphics`. It checks
the palette and tile source offsets and transfer sizes at the SDK boundary.
It also compares the map copied into RAM, including untouched cells in
each 32-cell destination row. Heap, cache and VRAM services are intercepted.
Which scenes request each plain file and how the edits look on screen remain open.

## Edit background maps

Start with the same extracted PAC tree. The map exporter creates one CSV for
each NTBG member containing a nonempty BGDT map. It skips object graphics and
the mapless `duel2d/battlebgext.lz5bg`. Existing tables are protected.

```sh
python tools/bgmap.py export extract/eur_pac/Data_arc_pac extract/eur_pac/maps
python tools/configure.py eur --maps extract/eur_pac/maps
ninja pac-sha1
```

Open a `.5bg.map.csv` or `.lz5bg.map.csv` file and edit the tile references. Run `ninja pac`
after saving. Every coordinate must occur exactly once. Rows can be reordered.

| Column | Meaning |
| --- | --- |
| `x`, `y` | Zero-based column and row of the cell |
| `tile` | Zero-based index in this member's tile data |
| `hflip`, `vflip` | Horizontal and vertical flip flags, each 0 or 1 |
| `bank` | Palette bank for 4-bit tiles, always 0 for 8-bit tiles |

To edit both the map and its colors, supply both directories when configuring.
The build applies both CSVs to one template and preserves its compression mode.
A raw override for the same member conflicts with either CSV.

```sh
python tools/configure.py eur --maps extract/eur_pac/maps --palettes extract/eur_pac/palettes
ninja pac
```

For a single member use the following commands. Omit the optional
`--palette` argument to keep the original colors.

```sh
python tools/bgmap.py export source.lz5bg source.lz5bg.map.csv
python tools/bgmap.py build source.lz5bg source.lz5bg.map.csv build/edited.lz5bg --palette source.lz5bg.csv
```

## Edit background tiles

Install the [Python requirements](../../INSTALL.md) including Pillow.
Export all 3,898 backgrounds from a PAC extraction into indexed PNGs.
These can share a directory with [NCGR sheets](ncgr.md). Object blocks
have a [separate export](#edit-object-tiles). The one background without
a map is a [bitmap](#edit-the-mapless-background).

```sh
python tools/bgtiles.py export extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
python tools/configure.py eur --tiles extract/eur_pac/tiles
ninja pac-sha1
```

Open a `.5bg.png` or `.lz5bg.png` in an indexed image editor. For mapped backgrounds the
PNG shows the stored 8×8 tiles in order. The map can reuse, flip and recolor
a tile at different locations. Changing a tile affects every cell that
references it.

- Keep indexed mode, the original dimensions and the palette order. Disable
  palette optimization. The writer reads indices only. Edit the PALT CSV to
  change colors.
- In a 4-bit background, each stored tile uses a group of 16 PNG indices.
  For example, a tile in bank 2 accepts indices 32–47. Stay within that
  group even when other banks contain the same color. To switch the bank
  used by a particular cell, edit its map CSV.
- In an 8-bit background, indices refer directly to the stored palette.
  Indices beyond its last color are rejected.
- Unused slots at the end of the sheet must stay at index zero. Some
  sheets have whole unused rows. The number of stored tiles is fixed.

Run `ninja pac` after saving. To combine tile, map and palette edits in
one build, enable all three directories together. The build recompresses
LZ members once. A raw override cannot also supply that member.

```sh
python tools/configure.py eur --tiles extract/eur_pac/tiles --maps extract/eur_pac/maps --palettes extract/eur_pac/palettes
ninja pac
```

To edit a subset, mirror the paths under `Data_arc_pac/` and append `.png`
to each selected member name. Rerun configure when adding or removing
files. For a standalone conversion choose fresh output paths. Both CSV
arguments are optional.

```sh
python tools/bgtiles.py export source.lz5bg source.lz5bg.png
python tools/bgtiles.py build source.lz5bg source.lz5bg.png build/edited.lz5bg --map source.lz5bg.map.csv --palette source.lz5bg.csv
```

## Edit the mapless background

The background export includes `duel2d/battlebgext.lz5bg.png`. If you already
exported the other backgrounds, add this file on its own and rerun configure.

```sh
python tools/bgtiles.py export extract/eur_pac/Data_arc_pac/duel2d/battlebgext.lz5bg extract/eur_pac/tiles/duel2d/battlebgext.lz5bg.png
python tools/configure.py eur --tiles extract/eur_pac/tiles
ninja pac-sha1
```

Edit the 256×256 image directly in indexed mode. Keep the palette order
and use indices 0–232. Each pixel has its own byte. There is no map CSV.
Use `--palettes` alongside `--tiles` to change the colors in the same build.

## Edit object tiles

Run a separate export for objects. This can add the object PNGs to a
directory that already contains background and NCGR sheets. Existing object
PNGs are protected. For a single input file the exporter detects the block
type automatically.

```sh
python tools/bgtiles.py export --objects extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
python tools/configure.py eur --tiles extract/eur_pac/tiles --palettes extract/eur_pac/palettes
ninja pac-sha1
```

The PNG groups adjacent 8×8 tiles into objects. Each stored object appears
once, including objects with multiple references. Keep the dimensions and
index order. All 4-bit objects use indices 0–15 in the preview. For 8-bit
objects use indices below the PALT color count. The game may choose a
different palette bank at runtime.

Edit the palette CSV separately for color changes. Omit `--palettes` if
you only need to edit pixels. Run `ninja pac` after saving. Object sheets
do not accept a background map CSV.

The [New Game EX replay](../shift.md#new-game-ex) checks two Common
members. In a Spanish test on `shift-ov031`, changing pixel (0, 0) from
index 0 to 1 with `bgtiles.build_tiles` changed just byte 0x6C of the
decoded `yesnobutton_obj_s.lz5bg` and byte 0x64 of `dialog_cursor.lz5bg`.
After recompression, the linked loader delivered the changed bytes in
the 0x1000-byte and 0x200-byte sub OBJ transfers at offsets 0 and
0x1000 respectively. Restoring index 0 reproduced both compressed members.

## Edit indexed textures

The [texture converter](../../tools/nttx.py) exports 26 indexed textures
from `duel3d.pac`. It skips the 23 block-compressed textures in directory
mode. Existing PNGs are protected. These files can share a directory with
NCGR and NTBG images.

```sh
python tools/nttx.py export extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
python tools/configure.py eur --tiles extract/eur_pac/tiles --palettes extract/eur_pac/palettes
ninja pac-sha1
```

Keep the original dimensions, indexed mode and palette order. Disable
palette optimization, including removal of fully transparent entries.
The writer uses the PNG indices. Edit the corresponding PALT CSV for
color changes. Omit `--palettes` to keep the original colors.

- In the 22 `suji_*` textures, choose index `32 * alpha + color` with
  alpha from 0 to 7 and color from 0 to 31. For example, indices 1 and
  225 use color 1 at zero and full opacity. Changing the PNG transparency
  table alone has no effect on the game data.
- The four `cursor_*` images all use indices 0–15. This includes
  `cursor_a.lz5tx`, which stores a full byte per pixel but has 16 colors.

Run `ninja pac` after saving. For a single texture use the following
commands. The palette argument is optional.

```sh
python tools/nttx.py export source.lz5tx source.lz5tx.png
python tools/nttx.py build source.lz5tx source.lz5tx.png build/edited.lz5tx --palette source.lz5tx.csv
```

## Edit 4x4 textures

The 23 format 5 textures have a separate set of four choices for every
4×4 block. Export the local indices as a grayscale **indexed PNG** and
the palette assignments as a **block CSV**. The exporter selects only
these textures when scanning a directory with `--blocks`. Existing
background maps and other texture PNGs can stay in the same directories.

```sh
python tools/nttx.py export --blocks extract/eur_pac/maps extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
python tools/configure.py eur --tiles extract/eur_pac/tiles --maps extract/eur_pac/maps --palettes extract/eur_pac/palettes
ninja pac-sha1
```

For each texture, the build accepts any combination of these inputs.
Omit a file to keep that part of the original member. Rerun configure
when adding or removing inputs and run `ninja pac` after edits.

| File | Edit |
| --- | --- |
| `.lz5tx.png` | Select local indices 0–3. Keep the 128×128 dimensions, indexed mode and palette order. |
| `.lz5tx.map.csv` | Set the mode and first palette index for each block. Include every coordinate exactly once in any order. |
| `.lz5tx.csv` | Change the colors in [PALT](#edit-colors). Multiple blocks can use the same colors. |

In the block CSV, `x` and `y` run from 0 to 31. The `base` column is
an even color index. Let A, B, C and D be consecutive colors starting
at that index. The editor checks that the colors required by `mode`
exist. This table describes the [preview](../../tools/txblocks.py).

| Mode | Index 0 | Index 1 | Index 2 | Index 3 | Colors required |
| --- | --- | --- | --- | --- | ---: |
| 0 | A | B | C | Transparent | 3 |
| 1 | A | B | (A+B)/2 | Transparent | 2 |
| 2 | A | B | C | D | 4 |
| 3 | A | B | (5A+3B)/8 | (3A+5B)/8 | 2 |

For one member the following commands export both planes, apply edits
and render a color preview. Supply fresh output paths. The RGBA preview
is for inspection only. Keep it outside the build inputs. The preview
rounds down each mixed 5-bit channel before scaling to 8 bits. Exact
hardware color and transparency behavior still need an in-game check.

```sh
python tools/nttx.py export source.lz5tx indices.png --blocks blocks.csv
python tools/nttx.py build source.lz5tx indices.png build/edited.lz5tx --blocks blocks.csv
python tools/nttx.py preview build/edited.lz5tx build/preview.png
```

### Preview an RPG reward frame

For the eight `RPG2D_BU/rpgcard_frame128_*.lz5tx` members, use the
[software decoder's blend](rpg_ws.md#reward-graphics-in-command-0x556).
Mode 3, index 3 uses **(3A+4B)/8** for each channel. The other entries
follow the table above. This option only affects preview colors.

```sh
python tools/nttx.py preview --rpg-frame extract/eur_pac/Data_arc_pac/RPG2D_BU/rpgcard_frame128_sync.lz5tx build/frame.png
```

All 16,384 pixels per frame matched the decoded bitmap after conversion
to RGBA. The two preview modes differ at 643 pixels in `sync` and 897
in `mahou`. Keep the default preview for the separate 3D texture path.

## Verified layout

All 4,509 members in 40 BYYP archives start with a 16-byte header after
[LZ decompression](pac.md#lz10-and-lz11) where applicable. Offsets and sizes are in bytes.
All integers are little-endian.

| Offset | Type | Field |
| --- | --- | --- |
| +0x00 | 4 bytes | `NTBG` for `.5bg` and `.lz5bg`, `NTTX` for `.lz5tx`, `NTPL` for `.5pl` |
| +0x04 | u16 | Byte order marker 0xFEFF |
| +0x06 | u16 | Version 0x0100 |
| +0x08 | u32 | Decompressed file size |
| +0x0C | u16 | First block offset, always 0x10 |
| +0x0E | u16 | Block count |

Each block starts with a four-byte tag and a 32-bit size that includes
the eight-byte block header and padding. All sizes are multiples of four.
The last block ends at the declared file size.

| Container | Blocks in order | Files |
| --- | --- | ---: |
| NTBG | PALT, BGDT | 1,115 |
| NTBG | PALT, BGDT, DFPL | 2,783 |
| NTBG | PALT, OBJD | 317 |
| NTBG | PALT, OBJD, DFPL | 238 |
| NTTX | PALT, IMGE | 49 |
| NTPL | PALT | 7 |

### Block lookup

The [ARM9 accessors](../code_progress.md#ntbg-block-lookup) expect a
decoded file. The caller passes a tag in reading order, for example
0x50414C54 for PALT. The lookup reverses the four bytes before comparing
with the little-endian word at each block. It follows the header offset
and count, returning the first match. Only the lookup and palette size
handle absent blocks. Check the file layout before calling the pointer
accessors. The game trusts the lengths.

```sh
python tools/check_plain_graphics.py build/eur --all-blocks
```

The [test](../../tools/check_plain_graphics.py) runs the linked Thumb
functions on all 4,509 members above. It compares block locations with
the Python reader and checks tile starts independently by subtracting
the tile byte count from the end of each BGDT or OBJD block. This
includes the mapless bitmap. It also checks the palette lengths and
the pointers to the first color and map entry where present.

Without `--all-blocks` it uses the 16 uncompressed members. Both modes
test a first block at 0x18, a decoy before it, repeated tags, a reversed
key, a zero block count and table lengths from zero through eight.
The synthetic palette has one color and two bytes of padding.
Nine single-bit changes in ARM9 RAM were detected across the six routines.

### PALT

The first block holds a 32-bit color count at block +8 and a flat array
of 16-bit BGR555 words at block +12. Red occupies bits 0–4, green 5–9
and blue 10–14. Bit 15 is clear in all 1,076,452 original words. The
writer preserves that bit, padding and all subsequent blocks.

The [startup loader](../code_progress.md#overlay-2-startup-logos) uses five
members of `logo.pac`. Each has PALT at 0x10 and BGDT at 0x21C. The
[ARM transition test](../shift.md#follow-the-transition-from-overlay-2-to-16)
checks both handler calls for every pair in the regional sequences.

The NTBG reader `Display_LoadGraphics` at 0x0201C03C walks blocks by their size at +4. It
dispatches `PALT` to [Display_LoadPalette](../code_progress.md#palette-and-screen-transfers),
which uses block +12 as the source. A nonzero byte count at target
+0x20 overrides twice the color count at block +8. The signed 16-bit
offset at target +0x10 and the signed three-bit slot at bits 14–16
of +0x18 must both be nonnegative, even for an ordinary palette.
Bit 4 at +0x14 selects an extended palette and adds 0x2000 bytes per
slot to the destination offset. The [CPU replay](../shift.md#palette-and-screen-copies)
checks both engines.

The texture reader at 0x0201C0B4 compares against `IMGE` and `PALT` and
also doubles the palette count at 0x0201C0F0.

Two files have odd counts. In `duel2d/battlebgext.lz5bg` (233 colors)
and `Password/bg_background.lz5bg` (35 colors), two zero bytes follow
the last color to align the next block. Neither padding halfword
appears in the CSV.

### IMGE

All 49 NTTX files have an IMGE block after PALT. The reader loads the
byte count at 0x0201C116 and advances the source to block +0x14.
At 0x0201C126 it checks the format byte against 5. For other formats the
call at 0x0201C192 transfers the full byte count in one operation.

| Block offset | Type | Field |
| --- | --- | --- |
| +0x08 | u8 | Format 1, 3, 4 or 5 |
| +0x09, +0x0A | u8 each | Width and height exponents, each dimension equals 8 shifted left by the exponent |
| +0x0B | u8 | 0, 1 or 255, meaning open |
| +0x0C, +0x0E | u16 each | Width and height in pixels |
| +0x10 | u32 | Image data size in bytes |
| +0x14 | byte array | Image data |

| Format | Members | Dimensions | Bytes per image |
| --- | ---: | --- | ---: |
| 1 | 22 | 32×32 | 1,024 |
| 3 | 2 | 32×32 | 512 |
| 3 | 1 | 32×256 | 4,096 |
| 4 | 1 | 32×32 | 1,024 |
| 5 | 23 | 128×128 | 6,144 |

The editor uses row order for formats 1, 3 and 4. Format 1 uses the
A3I5 convention. The low five bits select a color, and the preview
scales the high three bits to 0–255. All 256 indices remain distinct.
Format 3 stores the left pixel in the low nibble. Format 4 stores
one palette index per byte. The byte counts and index ranges agree
with all 26 members. The visual interpretation still needs an in-game check.

To compare layouts, count adjacent horizontal and vertical pairs with
different alpha levels for format 1 or different indices for formats 3
and 4. Row order gives 5,871, 2,712 and 336 differences respectively.
Rearranging each image as consecutive 8×8 tiles gives 16,109, 3,288 and
554. Swapping the two nibbles of every format 3 byte in row order gives
2,840 differences.

For format 5 the loader computes the pixel count from the exponents
at 0x0201C12C. It transfers one quarter of that count in bytes at
0x0201C158 and half as many bytes again at 0x0201C192. This gives
4,096 bytes of local indices followed by 2,048 bytes of block descriptors
in each of the 15 files in `duel3d.pac` and eight in `RPG2D_BU.pac`.

Both planes store 1,024 blocks in row order. Each block has four bytes
of indices, one per row, with the leftmost pixel in bits 0–1. Its
little-endian descriptor uses bits 14–15 for the mode and bits 0–13
for half the palette base. The 23,552 descriptors split into 263,
9,625, 10,105 and 3,559 blocks in modes 0 through 3 respectively.
The [preview rules](#edit-4x4-textures) stay within PALT in every case.

The pixel order is inferred from continuity across block boundaries.
Summing absolute differences over all four RGBA preview channels for
neighboring pixels across those boundaries gives 10,020,088. Reversing
the four pixels in each row gives 14,872,790. Reversing the four rows
of each block gives 14,709,247.

### Texture transfers

The [ARM9 graphics test](../../tools/check_plain_graphics.py) runs the
[linked texture loader](../code_progress.md#nttx-texture-loading) with
GX DMA disabled. With `--all-blocks`, it submits each of the 49 decoded
members through both queues. The test supplies the loaded file and
intercepts cache flushes and file releases. The linked GX routines copy
the bytes into emulated LCDC memory.

| Queue | Texture offset | Format 5 descriptor offset | Palette offset |
| --- | --- | --- | --- |
| Script, apply only | 0x80 | 0x20040 | 0x20 |
| Display, file transfer | 0x40100 | 0x30080 | 0x40 |

These are test destinations. Banks A–D hold the texture slots and E
holds the palette. The test compares all 0x90000 bytes against the
expected planes and untouched space. It also checks the restored bank
masks, unchanged member, flush ranges, release, cleared handle and queue
position. Rendering and DMA remain untested here.

Nine controls run even without `--all-blocks`. Seven vary the block
count, destination signs and payload lengths with IMGE before PALT and
an unknown leading block. Two place an 8×16 format 5 image at 0x1FFE0
and 0x40000. Its 16 descriptor bytes land at 0x2FFF0 and 0x30000,
on opposite sides of the midpoint of slot 1.

#### Duel texture requests

A separate Unicorn probe ran overlay 3 from 0x02193044, just after
`Script_Resume`, to 0x021930AC. Set R7 to a zeroed state buffer with
room for the path array at +0x938 and R5 to zero. The loop formats
`/duel3d/%04d#.LZ5tx`, calls `File_Load` with alignment 4 and group 0,
calls `Display_LoadTexture` at 0x02193090 and releases each buffer
through `Heap_Free`. The ID, texture and palette tables start at
0x02293BB0, 0x02293B9C and 0x02293BC4 respectively.

| ID | Texture | Descriptors | Palette |
| --- | --- | --- | --- |
| 4027 | 0x2000 | 0x21000 | 0x9A70 |
| 4026 | 0x3000 | 0x21800 | 0xAEC0 |
| 4024 | 0x4000 | 0x22000 | 0xC310 |
| 4023 | 0x5000 | 0x22800 | 0xD760 |
| 4025 | 0x6000 | 0x23000 | 0xEBB0 |

For each of the 19 links, the probe supplied the decoded members from
`duel3d.pac` at the file boundary, once per suffix (`e`, `j`, `k`).
It intercepted heap releases and cache flushes and compared banks A–E
after all five transfers. The call site moves to 0x02193110 in `shift`.
This isolates the loop from language selection and scene setup.

### BGDT maps

Of the 3,898 BGDT blocks, 3,897 contain maps with 1,497,129 entries
in total. The reader at 0x0201BA04 rounds the byte count at block +0x0C
up to a multiple of four. It reads dimensions at +0x10 and +0x12.
The helper at 0x0201B7A0 starts at block +0x1C and skips a zero-length
map. Its row copy at 0x0201B93A multiplies the row by the stored width
before adding the column.

In [Display_LoadBackground](../code_progress.md#ntbg-graphics-loading)
−1 at target +8 disables map copies. Tile uploads are independent.
They require a nonzero tile size, a character offset other than −1 at
target +0x0C and bit 15 clear at +0x16. Modes below 10 select character
memory or OBJ. At 10 and above only BG2 and BG3 on each engine receive
the data, through their screen loaders.

| Block offset | Type | Use in mapped members |
| --- | --- | --- |
| +0x08 | u8 | 0 for 4-bit tiles (2,783 maps), 1 for 8-bit tiles (1,114 maps) |
| +0x09 | u8 | 0xFF except for one zero, meaning open |
| +0x0A, +0x0B | u8 each | Always 2 and 0 for these maps. The map loader tests only +0x0A. |
| +0x0C | u32 | Map size in bytes, twice the product of width and height |
| +0x10, +0x12 | u16 each | Map width and height in cells |
| +0x14, +0x16 | u16 each | Tile sheet columns and rows used for export |
| +0x18 | u32 | Tile data size in bytes |
| +0x1C | u16 array | Map entries in row-major order |

The tile data starts immediately after the aligned map. In 19 files
two zero bytes follow the last cell. The tool uses the tile byte count
divided by 32 or 64 to check references. Multiplying the two additional
dimensions does not reliably give the number of stored tiles.

Each entry uses bits 0–9 for the tile index, bits 10 and 11 for the two
flip flags and bits 12–15 for the palette bank. The loader at 0x0201B88C
reads a halfword, adds the tile base and adds the palette base shifted
left by 12. All original tile indices fit the corresponding tile data.
The bank field is zero throughout the 8-bit maps. The flip names follow
the DS text background convention. Their visual effects remain untested.

#### Background map transfers

The [matching helper](../../src/main/display_ntbg.c) returns immediately
for an empty map. Otherwise it allocates 0x2000 bytes, even when it
copies directly from the source. It divides the character offset by
32 or 64 bytes per tile and the palette offset by 32 or 512 bytes per
bank. In the ordinary two-byte format the addition can carry into the
flip bits. A full uncropped 32-column map uses one halfword transfer.
Other ordinary maps use rows with a destination pitch of 64 bytes.

The [load target](../../include/display_target.h) holds the crop at
+0x24 as left, top, right and bottom bytes. Right and bottom are
exclusive. At 0x0201BA04 the caller can split a crop between four
0x800-byte screen blocks. On a 64×64 screen, placing a 5×4 crop at
(31, 31) puts the first two spans at byte offsets 2046 and 4032.
For the lower-left slice the code at 0x0201BC38 clears X and keeps Y.
The next three rows start at 6080, 6144 and 6208. The lower-right
slice starts at 6144 and overwrites two of those cells. The [CPU test](../shift.md#palette-and-screen-copies)
checks this order against BYYP. A crop ending exactly at X = 32
also submits zero-byte rows in the next block.

Two other branches were exercised with synthetic input. With byte
+0x0A equal to 4, the loader masks the adjusted index to ten bits,
combines it with the upper halfword and adds the palette bank. Bit 26
of target +0x18 instead packs consecutive tile indices into bytes and
uses the target map width as the row pitch. The odd-count test supplies
a padding halfword for the last pair. These inputs establish loader
behavior only. The mapped BYYP members use the two-byte format above.

#### Alternate background loading

Bit 16 at target +0x1C selects [Display_LoadExpandedGraphics](../code_progress.md#ntbg-tile-expansion).
For BGDT it divides the tile byte count by the product of the tile
columns and rows at block +0x14 and +0x16. A quotient above 32 takes
the ordinary background path. Otherwise the loader sets the target's
`skipTiles` flag and writes mode 1 into the BGDT header **in place**.
It calls the normal loader to prepare the map before expanding pixels.

This division tests the capacity of the sheet. Use the mode byte for
file editing. All 2,783 mapped mode 0 members give a quotient of 32 or
less, but so do 87 of the 1,114 mode 1 members. For example, the
832 tile bytes of `Closet.pac/closetbg_02.lz5bg` give 26 when divided
by the 32 slots in its one row. The file stores 13 eight-bit tiles.

The expansion pass reads one halfword per cell from the first BGDT
map in the file. Bits 0–9 select a 32-byte source tile and a 64-byte
destination tile relative to the character offset. The lower nibble
of each byte comes first. A nonzero pixel becomes `16 * palette + pixel`,
where the palette comes from bits 12–15 of the source cell. Zero stays
transparent. Reusing an index with another palette overwrites the same
tile, so the last occurrence wins.

At 0x0201CC80 the writer also replaces the top four bits of the
**destination** cell with the low four bits of `paletteOffset / 512`.
It preserves the adjusted index and both flip bits and advances 32
halfwords per screen row. A null destination selects the tile-only
call at 0x0201CC9A. Bit 17 at target +0x1C suppresses both expansion
and bank replacement for index zero, even when its flip bits are set.
The [controlled tests](../shift.md#palette-and-screen-copies) check
the final map with and without this flag. The ordinary copy can still
change the destination cell before the expansion pass skips it.

A separate replay used the decoded `duel2d/BattleMonster3.pac/9201.lz5bg`
member with a main BG0 target at (0, 0), zero character and palette
offsets and bit 16 set. Its 32×12 map selects all 16 palettes and
references tile zero 254 times. With bit 17 clear and set, all 128
destination tiles and the screen block matched the calculation above
on the base, `mod`, `shift` and `shift-handoff` links. This exercises
the reader with a controlled target. The in-game choice of target
for this member remains unknown.

### BGDT tiles and DFPL

The 3,897 mapped backgrounds store 684,210 tiles. The loader reads
the byte count at block +0x18 at 0x0201BD82. At 0x0201BD8E it adds
the aligned map length to the address of the first map cell to locate
the tiles. For 4-bit tiles the left pixel of each pair uses the low
nibble. An 8-bit tile uses one byte per pixel.

The two dimensions at +0x14 and +0x16 provide a sheet with enough
slots for the tile data in every mapped background. They yield 793,417
slots in total. The exporter fills the unused slots with index zero.
In 152 sheets the difference includes at least one full row.

All 2,783 mapped 4-bit backgrounds have a `DFPL` block. Its 32-bit count
at block +8 equals the number of sheet slots. Starting at +12, one byte
per slot ranges from 0 to 15. Unused slots contain zero. The block is
padded to a multiple of four bytes. None of the 1,114 mapped 8-bit
backgrounds has this block.

**Preview convention.** The [tile tool](../../tools/bgtiles.py) uses the
DFPL byte as the upper four bits of each 4-bit tile's PNG indices. The
writer checks that bank and stores only the low four bits. This keeps
the DFPL block intact. Of 446,607 stored 4-bit tiles, 446,453 are used
with a single map bank matching DFPL. Nine use a different bank, two
use multiple banks and 143 are unreferenced. DFPL is therefore useful
for a preview. Its runtime role remains open.

#### Card panel palette replay

The [card panel test](../arm9_main.md#card-panel-icons) checks 72
2 × 2 BGDT icons and two OBJD sheets in `duel2d.pac`. Each icon
has an eight-byte map and 128 tile bytes. Its loader sets the screen
destination to −1 and transfers only characters and palette. The
extra icon helper writes its own four map entries after the load.

For a separate [CSV edit](#edit-colors), set the red channel at
index 1 to the value below and leave green and blue at zero.
Rebuild all four files with the original LZ templates, then repack
the archive. Read a halfword at the indicated address immediately
after the call. Use main BG2/BG3 for the first three calls.

| Duel2D member | Red | Call | Palette address |
| --- | ---: | --- | --- |
| `type16_dragon.lz5bg` | 1 | `CardInfo_LoadRaceIcon(1)` | 0x05000042 |
| `attr16_light.lz5bg` | 2 | `CardInfo_LoadAttributeIcon(1)` | 0x05000022 |
| `eff16_36.lz5bg` | 3 | `CardInfo_LoadGenreIcon(5, 34)` | 0x05000102 |
| `info_icons_31.lz5bg` | 4 | `CardInfo_LoadInfoSprites()` | 0x050007c2 |

With the edited archive supplied at the cartridge boundary, the
base, `shift` and `shift-ov003` links produced 1, 2, 3 and 4 in
Unicorn. The last call loads two sheets into the same palette bank.
The second sheet supplies the final value. Restoring the four CSV
rows reproduced the four compressed members and all 2,110,976 bytes
of the 745-member PAC. This experiment checks memory before display.

### Mapless BGDT bitmap

In `duel2d/battlebgext.lz5bg`, bytes +8 and +9 are 0x10 and 1.
The stride and map length are zero. Both dimension pairs are 32×32.
The 65,536 bytes at block +0x1C hold indices 2–232 into the 233-color
palette. The map helper skips the empty map at 0x0201B7B0. The reader
at 0x0201BD94 selects a separate transfer path for modes at least 0x0A.
For example, the call at 0x0201BDC8 passes the original data address
and byte count to 0x02083558.

The tool interprets the bytes as a 256×256 bitmap in row order. This
layout is inferred from color continuity. For each adjacent pixel pair
crossing an eight-pixel boundary, sum the absolute differences in the
three 5-bit channels. There are 7,936 such pairs along each axis.
The mean horizontal and vertical differences are 1.65 and 2.82 in row
order. Interpreting the same bytes as 8×8 tiles gives 12.41 and 4.64.
The editor maps pixel (x, y) to offset `524 + 256*y + x` in the
decompressed member. In-game placement still needs confirmation.

### OBJD tiles

The [face and hair loaders](../code_progress.md#portrait-tiles-and-npc-ids)
call `Ntbg_GetObjectTiles` at 0x0201B5B4. It returns block +0x20 plus
the length at +0x0C rounded up to four bytes. With a five-byte table
in a synthetic OBJD block following PALT, the copy starts at offset
0x28 within OBJD. The loaders choose a fixed copy size for each layer.

The NTBG reader calls `Display_LoadObject` at 0x0201C08A. It takes the table pointer
from block +0x20, divides the table byte count by the stride and saves
the low nibble of the shape byte. A zero table length leaves the target
metadata intact. The tile transfer uses the size at +0x1C and starts
after the table rounded up to four bytes. A character offset of −1
skips the upload. The BGDT skip bit has no effect here. Both OBJ
layers and main BG0–3 accept the data.

| Block offset | Type | Observed value or use |
| --- | --- | --- |
| +0x08 | u8 | 0x20 for 4-bit tiles (238 files), 0x21 for 8-bit tiles (317 files) |
| +0x09 | u8 | 0x80 plus a shape and size code |
| +0x0A | u8 | Table stride, always 4. The division at 0x0201BF74 reads only this byte. |
| +0x0B | u8 | Zero across the 555 members. A synthetic nonzero byte leaves the divisor unchanged. |
| +0x0C | u32 | Table length in bytes |
| +0x10, +0x12 | u16 each | Table columns and rows |
| +0x14 | u32 | Zero |
| +0x18, +0x1A | u16 each | Stored object columns and rows |
| +0x1C | u32 | Tile data size in bytes |
| +0x20 | u32 array | Table followed by the tile data |

The exporter uses the following dimensions in 8×8 tiles. Code 5 and code
9 do not occur in BYYP. The shape and size convention yields the exact
tile byte count for every file when multiplied by the stored object
dimensions and 32 or 64 bytes per tile. The 238 DFPL blocks contain a
zero byte for each of the 18,235 stored 4-bit tiles. The other 12,616
tiles use direct 8-bit indices.

| Shape | Size 0 | Size 1 | Size 2 | Size 3 |
| --- | --- | --- | --- | --- |
| Square, codes 0–3 | 1×1 | 2×2 | 4×4 | 8×8 |
| Wide, codes 4–7 | 2×1 | 4×1 | 4×2 | 8×4 |
| Tall, codes 8–11 | 1×2 | 1×4 | 2×4 | 4×8 |

In 551 files the table lists one offset per stored object in order,
measured in 32-byte units.
`obj_num_dp.lz5bg` and `arrowkey_obj_2011.lz5bg` have different table
and storage dimensions. The tables of `duel_obj16_up.lz5bg` and
`duel_obj01_up.lz5bg` contain repeated offsets. The exporter uses
storage order for all 555 files and preserves the entire table.

## LP bar palette

The decoded `lp_bar.lz5bg` in `Data_arc_pac/duel2d/MOBJ.pac` is 1,288
bytes long. PALT declares 206 colors at file offset 28. They occupy
412 bytes and end immediately before OBJD at offset 440. Both overlay
21 loaders copy 448 bytes starting at offset 28, so the last 36 bytes
of that copy come from OBJD. Keep the PALT count at 206 when editing.

The [LP bar replay](../code_progress.md#duelist-colors) checks the copy
before accounting for the optional 16-byte gradients. The first gradient
at destination offset 0x1A0 replaces part of the copied OBJD bytes.
The second at 0x1C0 starts just beyond the copy. Neither changes the
source file.

## Verification and limits

The [block parser](../../tools/ntbg.py) and [color writer](../../tools/nclr.py)
reproduced all 4,453 NTBG, 49 NTTX and seven NTPL color tables. All 73 archives and the ROM
matched byte for byte with the other editable data enabled.

An edit test reversed the CSV rows for both odd-sized palettes and the
2,414-color palette in `duel3d/4023e.lz5tx`. Toggling the low blue bit of
the last color in each table changed exactly those three bits after
decompression. The padding, graphics blocks and all other members stayed
intact.

The [map tool](../../tools/bgmap.py) reproduced all 3,897 maps across
37 archives. In a copy of
`Common/mojiwaku_small.lz5bg`, reversing the CSV rows and changing
the tile and both flags at (2, 2) affected only the final map entry.
The two alignment bytes stayed intact. An incremental palette edit
retained the new map entry and changed only the selected color bit.

All 3,888 compressed mapped backgrounds rebuilt byte for byte with the map and color
CSVs enabled. A combined edit to a copy of the same member changed only
the intended palette bit, map entry and pixel index in tile 4. Restoring
the PNG alone rebuilt just that archive and kept both CSV edits.

All 4,444 compressed NTBG members rebuilt byte for byte from PNGs with the other
editable inputs enabled. In a copy of the mapless background, changing
pixels (8, 0), (0, 1) and (255, 255) and the last color's blue channel
affected only those four bytes. Restoring the PNG kept the palette edit
and the two alignment bytes after the palette.

For the 16 uncompressed members, the build combined tile, flip and
palette edits in `cpuduel/graph_frame.5bg` and `logo/nintendo.5bg`
with palette changes in `DCustom/tanka.5pl` and `duel2d/common.5pl`.
Only the selected bytes changed. Restoring the logo PNG preserved
the map and color edits. Restoring all sources reproduced the ROM.

All 555 object PNGs rebuilt byte for byte alongside the other editable
inputs. Editing a pixel and a palette channel in copies of
`Common/touch_obj.lz5bg` and `CharaMake/flag_obj.lz5bg` changed only
the expected bits after decompression. Restoring the second PNG kept
both palette edits and the first pixel edit.

All 26 indexed NTTX textures rebuilt byte for byte with their PALT CSVs
and the other editable data enabled. An edit at (9, 2) in copies of
`cursor_red.lz5tx`, `cursor_a.lz5tx` and `suji_1.lz5tx` changed one
high nibble, one byte index and one alpha bit respectively. Each file
also had one color bit changed. Restoring the last PNG kept all three
palette edits and both cursor edits.

Each of the 23 format 5 files rebuilt byte for byte from the index PNG
alone, the block CSV alone and both together. The complete ROM matched
with all 49 texture PNGs, the 23 block tables and the other editable
inputs enabled. In copies of `duel3d/4025e.lz5tx` and
`RPG2D_BU/rpgcard_frame128_gisiki.lz5tx`, editing pixel (9, 6), the
descriptor at (31, 31) and a palette channel changed only those fields.
Restoring one block CSV rebuilt only its archive and kept its other edits.

Runtime palette selection, object placement and the display of edited
graphics in-game remain open.
