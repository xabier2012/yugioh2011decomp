# LCFont glyph sheets

Use [lcfont.py](../../tools/lcfont.py) to edit the 14 members of
`Data_arc_pac/LCFont.pac`. Start with [extracted PAC members](pac.md).
The tool exports 16 cells per row, left to right and top to bottom.
Keep the original file names. You can enable a subset of the sheets.

```sh
python tools/lcfont.py export extract/eur_pac/Data_arc_pac/LCFont extract/eur_pac/fonts
python tools/configure.py eur --fonts extract/eur_pac/fonts
ninja pac-sha1
```

Export refuses to replace existing PNGs. Edit the sheets in place, keeping
their dimensions. White sets a bit and black clears it. Save an opaque
one-bit or grayscale PNG with only black and white pixels. The three
unused cells at the end of each 7,117-slot sheet must stay black.
Run `ninja pac` after edits. Use `ninja pac-sha1` again after restoring
the sheets. Rerun configure when adding or removing inputs and include
other editor options you want to keep. A raw LZ source and a PNG for
the same member conflict.

## Locate a glyph

Use an encoded game value. Coordinates refer to the top left of a cell
in pixels, with the origin at the top left of the PNG.

```sh
python tools/lcfont.py locate lc_latin08.lzbin 0x41
python tools/lcfont.py locate lc12.lzbin 0x82A0
```

These select slot 65 at (8, 32) and slot 283 at (176, 204).
The Latin lookup takes one byte. For the wide tables the tool accepts
one double-byte code per slot. Within each range the trailing byte runs
from 0x40 through 0xFC, skipping 0x7F.

| Encoded range | First slot | Last slot |
| --- | ---: | ---: |
| 0x8140–0x84FC | 0 | 751 |
| 0x8754–0x875D | 752 | 761 |
| 0x889F–0x9872 | 762 | 3,726 |
| 0x989F–0x9FFC | 3,727 | 5,136 |
| 0xE040–0xEAA4 | 5,137 | 7,116 |

The lookup covers stored slots, including blank ones. It does not
establish which codes a particular screen accepts. Edit the Korean and
`_s` sheets by position. Their mappings remain open.

## Storage and evidence

All glyphs are consecutive, with no header after decompression. Each
scanline starts with the leftmost pixel in bit 7 of the first byte.
The editor preserves every stored column, including blank margins.
Storage width and character advance can differ.

| Members | Heights | Bytes per row | Slots per sheet |
| --- | --- | ---: | ---: |
| `lc_latinHH.lzbin` | 08, 10, 12, 16 | 1 | 256 |
| `lcHH_s.lzbin` | 08, 10, 12, 16 | 1 | 752 |
| `lc08.lzbin` | 08 | 1 | 7,117 |
| `lcHH.lzbin` | 10, 12, 16 | 2 | 7,117 |
| `lc_korHH.bin` | 10, 12 | 2 | 3,312 |

The 12 compressed templates select LZ10 or LZ11. Both Korean files are
uncompressed. In ARM9, 0x020031AC and 0x020032A8 use the name pairs
at 0x0209B514 and path patterns at 0x020A2798 and 0x020A27A4.
0x02003264 copies only 0x1000 bytes from the loaded LC08 buffer.
The name table mentions LC_KOR14 but this PAC has no such member.
The four `_s` sheets each have 523 nonempty slots under this layout.
Their use by the game is unconfirmed.

In Unicorn 2.1.4, running Thumb code from 0x02003FC0 to 0x02003568
with the sheet pointers at 0x020B258C and the narrow flag at 0x020B2470
confirmed all 29,492 Latin and wide offsets across the four heights.
The non-Korean wide branch starts at 0x02004880. A separate run of
0x02003568 compared the 4-bit tile output with seven slots per sheet
at horizontal offsets 0, 3 and 7. Single-bit probes checked every
column for both row sizes.

All 39,124 slots round-trip through PNG. Changing one pixel in each of
`lc_latin08.lzbin`, `lc10.lzbin` and `lc_kor12.bin` together changed
exactly those three decoded bits and left all other members and other
NitroFS files unchanged. Restoring the sheets reproduced the original
ROM. The edited glyphs still need an in-game check.
For `RPG.pac/font12.lzchar`, use the [RPG font editor](rpg_font.md).
