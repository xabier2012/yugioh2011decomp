# NCGR tile graphics and the NCBR bitmap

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

The [memory reward example](rpg_ws.md#match-the-badge-and-captions-to-a-triple-reward)
maps a 32×16 sprite to a 64×8 sheet and updates four tiles while
preserving the palette, animation and prize card face.

## Edit the activation icon

The directory export above includes `trunk/activateicon.lzncbr.png`.
To add just this file to an older export, run the following from the
repository root. The exporter refuses to overwrite an existing PNG.

```sh
python tools/ncgr.py export extract/eur_pac/Data_arc_pac/trunk/activateicon.lzncbr extract/eur_pac/tiles/trunk/activateicon.lzncbr.png
python tools/configure.py eur --tiles extract/eur_pac/tiles
ninja pac-sha1
```

Keep the PNG indexed at **64×128 pixels**. Rows 0–63 hold the image
for cell 0 and rows 64–127 hold the image for cell 1. Edit the indices
and run `ninja pac`. The [NCLR palette](nclr.md) supplies the preview.
The two [NANR sequences](nanr.md) each use one frame of duration 4.
The original [NCER objects](ncer.md#graphics-bounds) select the images
at byte offsets 0 and 4096. If you also edit those objects, the sheet
still shows the original storage order.

**Verified on BYYP.** The only `.lzncbr` uses LZ10. Its 8,240 decoded
bytes include a 48-byte header with the same fields as the tiled files
below. The dimensions are both 0xFFFF, the format is 4, the mapping
is 0x200010 and the word at `RAHC` +0x14 is 1. The two 8-bit images
store consecutive rows. Pixel (x, y) in the PNG maps to file offset
`0x30 + y * 64 + x`. Changing (31, 96) from index 76 to 77 changed
only byte 0x184F after decompression. The standalone build and the PAC
member agreed. Every other member was unchanged and restoring the PNG
recovered the original ROM SHA-1.

At 0x02021106 main passes `/Trunk/ActivateIcon` to
[`CardInfo_LoadAnimation`](../../src/main/card_info_animation.c) at 0x0202051C.
The loader uses `%s.LZncbr` at 0x020AB15C, reads the character block
at 0x0201D7C0 and calls 0x0203FB40 to upload the pixels. In Unicorn,
the CPU copy path at 0x02083B34 transferred all 8,192 bytes to texture
offset 0x38000. Calling `CardInfo_DrawAnimation` for slot 2 at
0x02020638 wrote 0x71B07000 or
0x71B07200 to 0x040004A8 for sequences 0 and 1. The texture addresses
are 0x38000 and 0x39000. Both draws used texture coordinates spanning
64×64 pixels. The isolated test supplied decoded files, a texture bank
and an object buffer, and intercepted hardware setup and palette upload.
The [panel check](../arm9_main.md#card-information-panel) compares both
upload payloads and reproduces a separate filename mismatch for
`card_rare`. In-game appearance remains open.

## Layout

**Verified on BYYP.** The 1,660 `.lzncgr` files in 43 PACs contain 636,618 tiles.
All begin with `RGCN`, byte order marker 0xFEFF, version 0x0101 and the same
size and block fields as [NCLR](nclr.md#layout). Numbers are little-endian.
The calls at 0x0201D77C and 0x0201D7D4 reach the reader at 0x0203E548.
It finds the `RAHC` block and passes the payload at block +8 to 0x0203E584,
which resolves the offset at payload +0x14 relative to that payload.
The [cell resource loader](../code_progress.md#cell-resources-and-palette-uploads)
records the full tile byte count before calling 0x0203FB40. For the
[overlay 38 items](../shift.md#item-graphics-in-overlay-38), the linked
loader sets OBJ mapping bits to 0x200010 and sends 9,216 bytes to the
main engine at offset zero.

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
