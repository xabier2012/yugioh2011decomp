# NTBG background maps and embedded NTBG and NTTX palettes

## Edit colors

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Run the following export once. The `--palt` switch selects `.lz5bg` and
`.lz5tx` files when scanning a directory. Their CSVs can share a directory
with the [NCLR palettes](nclr.md). Existing tables are never overwritten.

```sh
python tools/nclr.py export --palt extract/eur_pac/Data_arc_pac extract/eur_pac/palettes
python tools/configure.py eur --palettes extract/eur_pac/palettes
ninja pac-sha1
```

Open a `.lz5bg.csv` or `.lz5tx.csv` file. Each row has a zero-based `index`
and integer `red`, `green` and `blue` channels in the range 0–31. Supply
every original index exactly once, in any order. Keep the original number
of colors. Run `ninja pac` after editing.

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

## Edit background maps

Start with the same extracted PAC tree. The map exporter creates one CSV for
each NTBG member containing a nonempty BGDT map. It skips object graphics and
the mapless `duel2d/battlebgext.lz5bg`. Existing tables are protected.

```sh
python tools/bgmap.py export extract/eur_pac/Data_arc_pac extract/eur_pac/maps
python tools/configure.py eur --maps extract/eur_pac/maps
ninja pac-sha1
```

Open a `.lz5bg.map.csv` file and edit the tile references. Run `ninja pac`
after saving. Every coordinate must occur exactly once. Rows can be reordered.

| Column | Meaning |
| --- | --- |
| `x`, `y` | Zero-based column and row of the cell |
| `tile` | Zero-based index in this member's tile data |
| `hflip`, `vflip` | Horizontal and vertical flip flags, each 0 or 1 |
| `bank` | Palette bank for 4-bit tiles, always 0 for 8-bit tiles |

To edit both the map and its colors, supply both directories when configuring.
The build applies both CSVs to one decompressed template before recompressing.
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

## Verified layout

All 4,493 members in 39 BYYP archives start with a 16-byte header after
[LZ decompression](pac.md#lz10-and-lz11). Offsets and sizes are in bytes.
All integers are little-endian.

| Offset | Type | Field |
| --- | --- | --- |
| +0x00 | 4 bytes | `NTBG` for `.lz5bg`, `NTTX` for `.lz5tx` |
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
| NTBG | PALT, BGDT | 1,107 |
| NTBG | PALT, BGDT, DFPL | 2,782 |
| NTBG | PALT, OBJD | 317 |
| NTBG | PALT, OBJD, DFPL | 238 |
| NTTX | PALT, IMGE | 49 |

### PALT

The first block holds a 32-bit color count at block +8 and a flat array
of 16-bit BGR555 words at block +12. Red occupies bits 0–4, green 5–9
and blue 10–14. Bit 15 is clear in all 1,073,076 original words. The
writer preserves that bit, padding and all subsequent blocks.

The NTBG reader at 0x0201C03C walks blocks by their size at +4. It
dispatches `PALT` to 0x0201B5E0, which uses block +12 as the source
and doubles the word at +8 when no transfer size is supplied. The
texture reader at 0x0201C0B4 compares against `IMGE` and `PALT` and
also doubles the palette count at 0x0201C0F0.

Two files have odd counts. In `duel2d/battlebgext.lz5bg` (233 colors)
and `Password/bg_background.lz5bg` (35 colors), two zero bytes follow
the last color to align the next block. Neither padding halfword
appears in the CSV.

### BGDT maps

Of the 3,889 BGDT blocks, 3,888 contain maps with 1,490,885 entries
in total. The reader at 0x0201BA04 rounds the byte count at block +0x0C
up to a multiple of four. It reads dimensions at +0x10 and +0x12.
The helper at 0x0201B7A0 starts at block +0x1C and skips a zero-length
map. Its row copy at 0x0201B93A multiplies the row by the stored width
before adding the column.

| Block offset | Type | Use in mapped members |
| --- | --- | --- |
| +0x08 | u8 | 0 for 4-bit tiles (2,782 maps), 1 for 8-bit tiles (1,106 maps) |
| +0x09 | u8 | 0xFF except for one zero, meaning open |
| +0x0A | u16 | Always 2 for these maps |
| +0x0C | u32 | Map size in bytes, twice the product of width and height |
| +0x10, +0x12 | u16 each | Map width and height in cells |
| +0x14, +0x16 | u16 each | Additional dimensions, preserved |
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

## Verification and limits

The [block parser](../../tools/ntbg.py) and [color writer](../../tools/nclr.py)
reproduced the 4,444 NTBG and 49 NTTX members. All 73 archives and the ROM
matched byte for byte with the other editable data enabled.

An edit test reversed the CSV rows for both odd-sized palettes and the
2,414-color palette in `duel3d/4023e.lz5tx`. Toggling the low blue bit of
the last color in each table changed exactly those three bits after
decompression. The padding, graphics blocks and all other members stayed
intact.

The [map tool](../../tools/bgmap.py) reproduced all 3,888 maps across
36 archives alongside the color tables. In a copy of
`Common/mojiwaku_small.lz5bg`, reversing the CSV rows and changing
the tile and both flags at (2, 2) affected only the final map entry.
The two alignment bytes stayed intact. An incremental palette edit
retained the new map entry and changed only the selected color bit.

Runtime palette selection, object layout and the display of edited
graphics in-game remain open.
