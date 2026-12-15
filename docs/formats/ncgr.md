# NCGR tile graphics

## Edit a tile sheet

For tiles embedded in `.lz5bg` files, see [NTBG backgrounds](ntbg.md#edit-background-tiles).

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
If your Python environment predates the tile tool, install the updated requirements
to add Pillow. Export once into a fresh directory.

```sh
python -m pip install -r tools/requirements.txt
python tools/ncgr.py export extract/eur_pac/Data_arc_pac extract/eur_pac/tiles
python tools/configure.py eur --tiles extract/eur_pac/tiles
ninja pac-sha1
```

Open a `.lzncgr.png` in an editor that preserves indexed PNGs. Draw with
existing indices, save at the original dimensions and run `ninja pac`.
Keep the index order and disable palette optimization. Converting to RGB
or merging duplicate colors can lose the original indices.

- Each 8×8 tile occupies 32 bytes (indices 0–15) or 64 bytes (indices 0–255).
  The low nibble of a packed byte holds the left pixel.
- Sheets with explicit dimensions use the stored width and height in tiles.
  For linear streams the exporter wraps after 16 tiles, using a narrower
  sheet for fewer than 16. Unused tiles at the end must stay at index 0.
- The PNG palette previews the first stored bank in the adjacent
  `.lznclr` when its depth matches. Otherwise the exporter uses gray levels.
  The build reads pixel indices only. Use [palette CSVs](nclr.md) for color
  changes. Re-export to a fresh path to preview a different binary palette.
- These sheets show storage order. Sprite cells and screen maps can rearrange
  tiles, flip them or select other palette banks when drawing. See
  [NCER sprite cells](ncer.md) and [NSCR screen maps](nscr.md).

To work on a subset, mirror the extracted paths below `Data_arc_pac/`
under `--tiles` and append `.png` to each selected filename. Rerun configure
when adding or removing inputs. A [raw override](pac.md#edit-compressed-members)
and an indexed PNG cannot supply the same member. Other raw members and
palette CSVs may share the same archive with tile sheets.

For a single compressed member, use fresh output paths. The original
supplies the header, layout, optional second block and compression mode.

```sh
python tools/ncgr.py export source.lzncgr source.lzncgr.png
python tools/ncgr.py build source.lzncgr source.lzncgr.png build/edited.lzncgr
```

## Layout

**Verified on BYYP.** The 1,660 files in 43 PACs contain 636,618 tiles.
All begin with `RGCN`, byte order marker 0xFEFF, version 0x0101 and the same
size and block fields as [NCLR](nclr.md#layout). Numbers are little-endian.
The calls at 0x0201D77C and 0x0201D7D4 reach the reader at 0x0203E548.
It finds the `RAHC` block and passes the payload at block +8 to 0x0203E584,
which resolves the offset at payload +0x14 relative to that payload.

The first block starts at 0x10. The following offsets are relative to its tag.

| Offset | Type | Observed value or use |
| --- | --- | --- |
| +0x00 | 4 bytes | `RAHC` |
| +0x04 | u32 | Block size including the header |
| +0x08, +0x0A | u16 each | Height, then width in tiles, or both 0xFFFF |
| +0x0C | u32 | 3 for 4-bit indices (258 files), 4 for 8-bit indices (1,402 files) |
| +0x10 | u32 | 0 for explicit dimensions, 0x100010 or 0x200010 for linear streams |
| +0x14 | u32 | Always zero |
| +0x18 | u32 | Tile data size in bytes |
| +0x1C | u32 | Tile data offset from the payload, always 0x18 |
| +0x20 | bytes | Complete 8×8 tiles, ending at the block boundary |

The 272 explicit rectangles all fit their stated tile counts. The remaining
1,388 files have unspecified dimensions. In 25 files a 16-byte `SOPC` block
follows the tiles. It contains the tag, block size, a zero word, then two
halfwords repeating width and height in that order. The writer preserves it.

## Verification and limits

[The converter](../../tools/ncgr.py) reproduced all 1,660 members from their
indexed PNGs. All 73 archives and the ROM matched byte for byte with the
palette, card, deck and limit inputs enabled. In a separate test, changing
the low bit of the pixel index at (9, 10) in a 32-tile-wide sheet changed
one bit in the high nibble of a byte in tile 33. The `SOPC` block and all
other members stayed intact.

Five same-name palettes have a different format from their tile data.
These are `title_copyright01` and `title_reset` in `RPG2D_TI.pac`, plus
`hadapal_01`, `hadapal_02` and `hadapal_03` in `CharaMake/skin.pac`.
All five use the grayscale fallback.

**Open.** The correct runtime palettes for those five sheets, the exact
meaning of the mapping flags and in-game rendering of edits remain unverified.
