# NCER sprite cells

## Edit a sprite

A cell groups one or more objects into a sprite pose. Some cells are
empty. Use [NANR animations](nanr.md) to set the pose and duration of
each frame. Start with the [PAC extraction](pac.md#build-a-rom-from-the-extracted-members)
and export once into a fresh directory.

```sh
python tools/ncer.py export extract/eur_pac/Data_arc_pac extract/eur_pac/cells
python tools/configure.py eur --cells extract/eur_pac/cells
ninja pac-sha1
```

Open a `.lzncer.csv` in the export. For example, in
`CALC2D/d_dentaku_coin_obj01.lzncer.csv`, filter for cell 4. It has
a 32×32 object and a 32×16 object. To move just the second one right
by four pixels, change its `x` from −16 to −12. Save and run `ninja pac`.

| Column | Meaning and accepted values |
| --- | --- |
| `cell`, `object` | Zero-based indices. Keep each pair exactly once. Rows can move freely. |
| `x`, `y` | Pixel offsets from the cell origin, −256 to 255 and −128 to 127 respectively |
| `width`, `height` | One of the twelve pixel sizes below |
| `base` | Graphics address in the units below, 0 to 1023 |
| `hflip`, `vflip` | 0 or 1. Both must stay zero for affine objects. |
| `priority` | Two-bit priority field, 0 to 3 |
| `bank` | Palette bank, 0 to 15 for 4-bit objects. Keep zero for 8-bit objects. |

Empty cells have no rows. The [writer](../../tools/ncer.py) keeps the
original cell table, object order, transform modes and labels. It checks
object bounds against the graphics packed with the cell bank, including
[edited NCGR tiles and NCBR images](ncgr.md). It does not check the runtime palette or
recompute cell attributes after a change in size or position.

The [title example](multicell.md#edit-copyright-cells) traces changes
to offsets, flips and priority through the renderer to sub screen OAM.

For a subset, mirror the extracted paths below `Data_arc_pac/` under
`--cells` and append `.csv` to each selected filename. Rerun configure when
adding or removing files. A [raw override](pac.md#edit-compressed-members)
and a CSV cannot supply the same cell bank. For standalone edits, keep
the matching `.lzncgr` or `.lzncbr` next to the template and use fresh outputs.

```sh
python tools/ncer.py export source.lzncer source.lzncer.csv
python tools/ncer.py build source.lzncer source.lzncer.csv build/edited.lzncer
```

## Verified BYYP layout

The 1,390 files in 42 PACs use LZ11 except for `trunk/activateicon`
and `trunk/card_rare`, which use LZ10. All have a 16-byte little-endian
header with signature `RECN`, byte order marker 0xFEFF, version 0x0100,
decompressed size, header size 16 and block count 3. Each block starts
with a four-byte tag and a 32-bit size including that header.

The call at 0x0201D6CC reaches 0x0203E36C, which finds `KBEC` and passes
the payload at block +8 to 0x0203E3D0. The payload begins with these fields.

| Offset | Type | Field |
| --- | --- | --- |
| +0 | u16 | Cell count |
| +2 | u16 | Flags, always zero. Bit 0 selects a longer entry in 0x0203E3A8. |
| +4 | u32 | Cell table offset relative to the payload, always 24 |
| +8 | u32 | Graphics mapping, 1, 2 or 4 |
| +12, +16, +20 | u32 each | Always zero |

Each eight-byte cell record contains a 16-bit object count, a 16-bit
attribute word and a 32-bit offset relative to the **end** of the
cell table. The calculation at 0x0203E340 uses eight bytes per cell
for these flags. The game adds the resulting address to each offset
at 0x0203E408. Of 10,282 cells, 1,047 have zero objects. All object
lists are contiguous, followed by zero or two zero bytes up to the
next four-byte boundary. The writer copies the remaining `LBAL` and
`TXEU` blocks unchanged.

### Object attributes

The loop at 0x02040444 copies three halfwords per object and sign
extends the coordinates at 0x02040490. It distinguishes affine modes
from flips at 0x020404E8. The matrix lookup at 0x0203EF14 uses all
five index bits. There are 491 affine objects in the 47,089 records.

| Halfword | Bits from least significant |
| --- | --- |
| 0 | 0–7 Y, 8 affine, 9–12 preserved, 13 color depth (set for 8-bit), 14–15 shape |
| 1 | 0–8 X, 9–13 matrix index if affine, otherwise 12–13 horizontal and vertical flips, 14–15 size |
| 2 | 0–9 graphics base, 10–11 priority, 12–15 palette bank |

The width table at 0x020A169C and height table at 0x020A1684 match the
following sizes. The lookups around 0x02040508 use both shape and size.

| Shape | Size 0 | Size 1 | Size 2 | Size 3 |
| --- | --- | --- | --- | --- |
| 0 | 8×8 | 16×16 | 32×32 | 64×64 |
| 1 | 16×8 | 32×8 | 32×16 | 64×32 |
| 2 | 8×16 | 8×32 | 16×32 | 32×64 |

### Graphics bounds

These addressing rules fit every original object and its same-name
graphics. They are inferred from the paired files and their sizes.

| Mapping | Files | RAHC mode | Address used for validation |
| --- | ---: | --- | --- |
| 1 | 8 | 0x100010 | `base × 64` bytes |
| 2 | 1,381 | 0x200010 | `base × 128` bytes |
| 4 | 1 | 0 | Tile at column `base % 32`, row `base / 32` rounded down |

For mappings 1 and 2, the entire object must fit after the starting
byte. The color depth matches the graphics in all 47,089 records.
`trunk/activateicon.lzncbr` uses RAHC kind 1 with two 64×64 objects
at bases 0 and 32. These select the top and bottom halves of the
[indexed PNG](ncgr.md#edit-the-activation-icon), respectively.
The other 1,389 companions are NCGR files of kind 0.
Only `RPG2D/multicellanimation` uses mapping 4. All 129 rectangles fit
its 32×32 grid of 4-bit tiles without crossing a row or column boundary.

## Verification and limits

Rebuilding all 1,390 CSVs together with the other PAC converters
reproduced the 73 PACs byte for byte and passed the ROM SHA-1 check.
A separate test reversed the rows and changed the position, base,
horizontal flip and priority of object 1 in cell 4 of the example above.
Only its six-byte record changed after decompression. The standalone
output matched the member in the ROM. Restoring the CSV rebuilt one
PAC and recovered the original ROM hash.

**Open.** Runtime rendering of edits, the use of cell attribute bits,
palette selection and any priority overrides by the game remain untested.
