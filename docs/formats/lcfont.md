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

These Latin and wide ranges cover stored slots, including blank ones.
Which codes a particular screen accepts remains open. Edit the `_s`
sheets by position until their mapping is known.

## Preview a letter in dialogue

Change the W at the start of Klaus's English line 52 in `hom01`.
The [preview tool](../../tools/check_story_font.py) exports a modified
`lc_latin12.lzbin.png` and renders the same message twice using the
linked ARM code. The text, speaker and script stay unchanged. The
sheet is shared, so the change also applies wherever this font draws W.

Start with [clean PAC inputs](pac.md#build-a-rom-from-the-extracted-members)
and the default configuration. Choose new output directories.

```sh
ninja mod pac-sha1
python tools/lcfont.py locate lc_latin12.lzbin 0x57
python tools/check_story_font.py build/eur/mod --export extract/eur_pac/klaus_font --preview ../klaus-pages
```

Open `original.png` and `edited.png` in the preview directory. The W
occupies slot 87 starting at (56, 60). The example sets (58, 70) and
(60, 70) to white, extending both lower tips. In the decompressed sheet
only byte 1054 changes, from 0 to 0x28. In the caption, ink appears at
(10, 147) and (12, 147) with shadows at (11, 148) and (13, 148).
The next letter and every other pixel in the 256 × 56 tile area stay
unchanged. The preview uses a high-contrast palette.

For your own design, edit the exported PNG and use `--sheet` to preview
it before building. The tool rejects edits with no visible effect on
this message.

```sh
python tools/check_story_font.py build/eur/mod --sheet extract/eur_pac/klaus_font/lc_latin12.lzbin.png --preview ../my-pages
```

To test the two-pixel example in Windows melonDS 1.1, keep its PNG
unchanged. The ROM check requires that exact edit in NitroFS. For a
custom PNG, pass the same `--sheet` path to the ROM check too.

```sh
python tools/configure.py eur --fonts extract/eur_pac/klaus_font
ninja pac
python tools/check_story_font.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --emulator C:/tools/melonDS.exe
python tools/configure.py eur
ninja pac-sha1
```

The last two commands restore the default configuration and check the
rebuilt ROM. Reapply any previous editor options you want to keep.

The ARM replay supplies the loaded font sheets, intercepts presentation
calls and follows the original dialogue through its return to the script.
The [emulator driver](../../tools/check_melonds_race.py) uses two isolated
saves next to Klaus. It compares ink, shadow and background classes in
the 202 × 48 text area against each ARM page, excluding the animated
prompt. A dismisses both versions and returns to the map. This test
covers one English caption. Edits that change earlier menu or notice
screens can also affect the driver's screen recognition.

## Korean lookup

Use the two bytes of a Korean game code in file order. For example,
the CP949 bytes `B0 A1` select the Hangul syllable 가.

```sh
python tools/lcfont.py locate lc_kor12.bin 0xB0A1
python tools/lcfont.py locate lc_kor10.bin 0xA3B0
python tools/lcfont.py locate lc_kor10.bin 0xA3B0 --alternate
```

These select slot 959 at (240, 708), slot 80 at (0, 50) and slot 499
at (48, 310). Both Korean sheets use the same slot numbers. The 2,350
Hangul codes use lead bytes 0xB0–0xC8 and trailing bytes 0xA1–0xFE.
Each lead covers 94 slots, starting at 959 and ending at 3,308.
The tool rejects gaps between rows even when the reader's arithmetic
would select a valid neighbor.

The [symbol table](../../tools/lcfont.py) adds 110 codes from rows
0xA1–0xA5. The reader tests the word at `gTextState` +0x0C for
the following 12 codes. Use `--alternate` for the nonzero case.

| Code | Zero | Nonzero |
| --- | ---: | ---: |
| 0xA3B0–0xA3B9 | 80–89 | 499–508 |
| 0xA3CC | 108 | 520 |
| 0xA3D0 | 112 | 524 |

The [file-backed FW reader](fw_font.md#file-backed-glyphs) also uses
these mappings. A cache hit can still return the previous digit after
the flag changes. Clear the wide codes when testing the new mapping.

Across `card_name_k.bin`, `card_desc_k.bin`, `dlg_text_k.bin`,
`game_text_k.bin` and the text portion of `tuto_text_k.bin`, 1,059
distinct double-byte values round-trip through CP949. Of these, 999
are Hangul and 37 have explicit symbol mappings. The other 23 all
select fallback slot 360 when passed directly to this reader.
`locate` rejects these codes. Other renderers or text preprocessing
may handle them differently.

### Full-width codes in the Korean reader

**Verified.** The [story caption](rpg_ws.md#minimap-and-dialogue-in-dae05)
converts the ASCII hyphen to 0x817C before lookup. For language 6,
the linked reader also accepts the 607 assigned CP932 codes with
lead bytes 0x81–0x84 and 0x87. Enumerating the valid pairs in byte
order fills slots 352–958 without gaps. The editor uses explicit
runs from the reader and rejects unassigned pairs such as 0x817F,
even where the arithmetic selects an adjacent glyph.

| Lead | Codes | Slots |
| --- | ---: | --- |
| 0x81 | 147 | 352–498 |
| 0x82 | 145 | 499–643 |
| 0x83 | 134 | 644–777 |
| 0x84 | 98 | 778–875 |
| 0x87 | 83 | 876–958 |

```sh
python tools/lcfont.py locate lc_kor12.bin 0x817C
python tools/lcfont.py locate lc_kor12.bin 0x824F
```

These select slots 412 at (192, 300) and 499 at (48, 372).
The full-width zero 0x824F uses 499 with either flag, while 0xA3B0
uses 80 or 499. Slot 360 has an assigned code, 0x8148, and doubles
as the fallback for unsupported codes. Across both flag settings,
3,067 supported codes reach 2,982 distinct slots per sheet. The
other 330 slots can be edited by position. Their use is open.

### Check the Korean reader

With Unicorn 2.1.4 installed, run the linked reader against a build
or supply a rebuilt PAC ROM after editing the sheets.

```sh
python tools/check_lcfont.py build/eur
python tools/check_lcfont.py build/eur --rom build/eur/pac/yugioh2011_eur.nds
```

The [check](../../tools/check_lcfont.py) sets language 6 and wide mode,
supplies the two sheet pointers and starts at 0x02003FC0. The Korean
branch at 0x02004078 selects a slot. The test captures its address at
0x02003F70 and compares every row at the entry to 0x02003568. For
0xA1A4, 0x02002F80 requests a left shift of three pixels at height 10
and four at height 12. The stored slot remains 279.

Together the two heights and two flag values exercise 12,268 lookups
and 1,440 fallback cases per build. The base, mod and 17 shifted builds
passed. Changing one pixel in 0xA1A4 at height 10 and one in 0xB0A1
at height 12 changed exactly two bits in the archive members. Both
changes reached the draw entry in the base and `shift` readers.
Restoring the 14 sheets reproduced the original ROM. The test stops
before drawing. Edit slots outside the checked mappings by position.

### Korean shifts and advances

The [two helpers](../../src/main/text_page.c) use the low 16 bits of
the code. `Font_GetKoreanShift` at 0x02002F80 returns a left shift in
pixels. The [row shift](../../src/main/font_draw.c) at 0x02003F70 reads
each two-byte row in big-endian order and discards bits shifted past
the left edge. LCFont supplies a temporary buffer. The FW cache passes
the same pointer twice. A zero shift returns the source pointer and
leaves the destination untouched.
`Font_GetKoreanAdvance` at 0x02003000 returns the pen advance.
A zero advance selects the caller's default width.

| Code | Shift at 10 / 12 / 14 | Advance at 10 / 12 / 14 |
| --- | --- | --- |
| 0x22 | 3 / 4 / 4 | 5 / 5 / 7 |
| 0x2C | 3 / 4 / 3 | 4 / 4 / 4 |
| 0x2E | 4 / 5 / 3 | 3 / 3 / 4 |
| 0xA1A4 | 3 / 4 / 4 | 5 / 5 / 7 |

Those four codes return zero for both metrics at other heights.
Digits 0x30–0x39 and 0x7E have zero shift and advance by the requested
height. Other codes return zero. The height 14 cases describe the
functions even though the European archive lacks a Korean 14 sheet.

The reader check calls both helpers for 1,848 code and height pairs,
including high bits set and neighboring codes. It then runs the
renderer from 0x020068F6 to 0x02006A4A. The 48 scans compare four
lookahead widths, the sum after removing the first and the current
width. Calls at 0x020069D2 and 0x02006A3C apply the overrides for
language 6. Language 1 bypasses them. The test supplies nine pixels
as the default to distinguish this fallback from the font height.

## Drawing into tiles

The three [LCFont readers and blitters](../../src/main/font_draw.c) link from C.
Codes below 128 always use the single-byte side. Other codes follow
the single-byte flag at `gTextState + 8`. The wide side uses the
[same slot calculation](../../include/font_wide.h) as the Korean
FW cache. Height 8 uses one byte per row on both sides. At 10, 12
and 16 the wide side uses two. Language 6 switches both sides to
the Korean pair only at 10 and 12. Unsupported heights, including
14, and a missing sheet return before calling the blitter.

The [drawing check](../../tools/check_lcfont_draw.py) compares the linked
blitters with a pixel reference that reads each source bit in MSB-first
order. It starts with a patterned background and compares the entire
buffer, including guards. A zero foreground index leaves the background
alone. In all three modes a nonzero word at `gTextState + 4` selects
the shadow at +0x28. Otherwise the foreground comes from +0x18, except
for the [small reading color](../arm9_main.md#card-description-pages)
in the plain four-bit path.

| Reader | Blitter | Destination | Right edge |
| --- | --- | --- | --- |
| 0x02003FC0 | 0x02003568 | 4 bpp | Reaches a third tile when `(x & 7) + height > 16` |
| 0x0200496C | 0x02003840 | 4 bpp widened mask | Reaches a third tile at equality too. Each dot covers three columns, clipped to 16 source columns before placement. |
| 0x02005318 | 0x02003B48 | 8 bpp | At x offsets 5, 6 and 7 the first 3, 2 and 1 source columns disappear. Pixels in the following tiles retain their coordinates. |

For the last case, 128 single-dot probes cover each of 16 source bits
at all eight offsets. Raising the comparison at 0x02003B78 from 4 to 5
changes the output at offset 5. The [page replay](../arm9_main.md#text-drawing-passes)
exercises the same boundary with Latin A and wide 0x82A0 at x = 9 and 13
for all four heights. It checks the pen position and final margins as
well as the tiles.

For transparent rows, comparing tile bytes alone cannot distinguish
a skipped store from writing the original value back. The replay logs
288 cases per link with blank input and patterned destination tiles.
For each positive-height row it checks the two aligned source reads
and every destination word read and written in tile order. Negative
and zero heights skip both. At 4 bpp there are two or three words per
row. At 8 bpp there are five at offsets 0–4 and six at offsets 5–7.
Lowering the comparison at 0x02003B78 to 3 adds a write at offset 4
even when the rendered pixels are identical. The base, `shift` and
`shift-handoff` checks each rejected seven changes in memory to the
comparisons or source alignment.

The check intercepts the three blitters for 216 reader calls per link.
It varies the code, language, height and single-byte flag, including
0x7F and 0x80. It removes one pointer at a time with all other sheets
present and checks the selected address, row stride and destination
arguments on successful calls. Another 30 probes check the row shift,
return value and guard bytes with shared and separate buffers.
The base and `shift` checks each rejected 15 individual changes in
memory, including moving the 128 threshold in either direction.

Per link, 2,880 synthetic draws cover four source alignments, eight x
offsets, six heights including zero and −1, five color settings and
three modes. A further 960 draws run through the three readers with
four codes from each of ten sheets, including Korean 0xA1A4. This
exercise uses resident pointers and leaves the four `_s` sheets open.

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
uncompressed. The [ARM9 loaders](../arm9_main.md#font-sheet-loaders)
use the pairs at 0x0209B514. The pair loaders try the compressed
path first for Korean too. The single-sheet loader uses the raw
path for rows 9–11. The LC08 prefix loader retains just the first
0x1000 expanded bytes. This PAC has no LC_KOR14 member.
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
ROM. A separate [caption edit](rpg_ws.md#minimap-and-dialogue-in-dae05)
checks the resulting foreground and shadow in sub BG memory in all
seven languages. The [multi-page example](rpg_ws.md#page-breaks-in-dae05)
checks the same edits on the last line after one or three partial
clears. The edited glyphs still need an in-game check.
For `RPG.pac/font12.lzchar`, use the [RPG font editor](rpg_font.md).
