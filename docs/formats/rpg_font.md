# RPG font sheet

Use [rpg_font.py](../../tools/rpg_font.py) to edit the 3,563 glyphs in
`Data_arc_pac/RPG.pac/font12.lzchar`. This sheet has a different layout
and code table from [LCFont](lcfont.md).

## Edit a glyph

Start with [extracted PAC members](pac.md). Export creates a new file.
Skip the export step if you already have a sheet.

```sh
python tools/rpg_font.py export extract/eur_pac/Data_arc_pac/RPG/font12.lzchar extract/eur_pac/font12.png
python tools/rpg_font.py locate 0x82A0
python tools/configure.py eur --rpg-font extract/eur_pac/font12.png
ninja pac-sha1
```

Code 0x82A0 selects slot 210. Its top left is at (24, 156) in the PNG.
The 192 × 2,676 sheet has 16 cells per row. Each cell is 12 × 12 pixels.
Only the first 11 cells in the last row contain glyphs. Leave the other
five black. Save one opaque monochrome or grayscale frame with pure black
and white pixels. White sets a bit. Keep a backup of your sheet.

Run `ninja pac` after edits. Restore the original sheet and run
`ninja pac-sha1` to check the original ROM. You can combine `--rpg-font`
with `--fonts extract/eur_pac/fonts`. A `--lz` replacement for the same
member conflicts with the PNG.

## Storage and evidence

**Verified on BYYP.** The 51,559-byte LZ11 member expands to 64,134
bytes with no header. The editor uses 18 bytes per glyph. For pixel
(x, y) within a cell, let `bit = 12 * y + x`. Its mask is
`1 << (bit % 8)` in byte `18 * slot + bit // 8`. Adjacent rows share
a byte. This order gives upright letters and numbers at the corresponding
codes, including 0x8260 and 0x824F. All 513,072 pixels were compared with
the decoded bits, and the PNG reproduced the original compressed member.

Overlay 31 calls 0x0215CA40 from 0x02169AFC with mode 7 and count 0xDEB.
It resolves `data/font12.char` to the compressed member in RPG.pac.
The descriptor at 0x02188460 contains eight 32-bit words.

| Offset | Value at first load |
| --- | --- |
| 0x00 | Decoded bytes at 0x02188560 |
| 0x04 | Mode 7 |
| 0x08 | Reference count 1 |
| 0x0C | Code table at 0x02182EF8 |
| 0x10 | Last index 3,562 |
| 0x14, 0x18 | Width and height, both 12 |
| 0x1C | Pointer to a separate 128-byte allocation |

The code table contains one little-endian 32-bit value per slot in
ascending order. All entries match the two-byte CP932 values from
0x8140 through 0x9872 that decode to one character and encode back
to the same bytes. This excludes nine aliases in the range 0x8790–0x879C.

## Check the ARM loader

With Unicorn 2.1.4 installed, build the links and supply a ROM containing
the data you want to test. Omit `--rom` to use each link's own ROM.

```sh
ninja sha1 shift shift-handoff pac
python tools/check_rpg_font.py build/eur build/eur/shift build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds
```

[The check](../../tools/check_rpg_font.py) runs path conversion, file
loading, LZ decompression and the copy into overlay 31. It substitutes
the file lookup and reads, heap operations and cache maintenance. It
compares the loaded data and every table entry and checks that a second
reference reuses the buffer. With 128 KiB available for the compressed
input, `File_Load` reads the whole member. With 4 KiB, it keeps the
header and streams the payload starting at byte 4. Both paths passed
on the base and mod links and all 15 shifted layouts.

Toggling pixel (35, 157) changed only bit 7 of decoded byte 3,782.
The base, `shift` and `shift-handoff` loaders copied the edited data.
Changing an LCFont pixel as well affected only the two expected members.
Restoring both sheets reproduced the ROM byte for byte.

**Open.** The loader copies a contiguous byte stream. The final drawing
routine, screen usage and the visible effect of an edit remain unverified.
