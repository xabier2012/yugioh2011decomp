# FW glyphs and Latin spacing

[fw_font.py](../../tools/fw_font.py) rebuilds the eight uncompressed
members of `Data_arc_pac/font.pac`. Start with [extracted PACs](pac.md).
Keep these sheets separate from the [monochrome LCFont sheets](lcfont.md).

```sh
python tools/fw_font.py export extract/eur_pac/Data_arc_pac/font extract/eur_pac/fw_fonts
python tools/configure.py eur --fw-fonts extract/eur_pac/fw_fonts
ninja pac-sha1
```

Export accepts a single member or a directory and refuses to replace
existing files. A subset of the eight sheets is enough. Keep each
`.bin.png` filename and the matching `.bin.csv` for every Latin sheet.
Rerun configure when adding or removing inputs. Use `ninja pac` after
edits and `ninja pac-sha1` after restoring the originals.

## Editing

The PNG has 16 cells per row in slot order. Preserve the dimensions,
opaque 8-bit grayscale mode and exact levels 0, 17, 34, …, 255. Each
level represents a four-bit value multiplied by 17. Leave unused cells
in the last row black. The CSV has one row per byte code and an integer
advance from 0 to 15. Row order is immaterial.

```sh
python tools/fw_font.py locate fw_r1212l.bin 0x46
python tools/fw_font.py locate fw_r1212a.bin 0x82A0
python tools/fw_font.py build extract/eur_pac/fw_fonts/fw_r1212l.bin.png build/eur/fw-test.bin
```

These lookups return slot 70 at (72, 48) and slot 283 at (132, 204).
Coordinates mark the upper left pixel. The build command reads the
sibling CSV automatically. No original member is needed to encode it.

## Storage and lookup

Both series store consecutive square glyphs of side 8, 10, 12 or 14.
Rows run left to right with the even pixel in the low nibble. A glyph
occupies half the square of the side length in bytes. The drawing path
at 0x02005EA4 passes a half-side byte stride to 0x01FF8244.

* Each Latin (`l`) file starts with 128 bytes of advances. Even byte
  codes use the low nibble. The 256 glyphs follow in byte code order.
  The size-specific cache at 0x020B266C holds the prefix for
  `Font_GetFWLatinAdvance` at 0x02002328. `Font_GetFWLatinGlyph` at
  0x02002384 skips it.
* Wide (`a`) files start directly with glyphs. The non-Korean path at
  0x02002DC4 accounts for the discontinuities below. The 8-pixel file
  ends at slot 690 (0x897C). The other three end at 6,933.

| Representative game codes | Slots |
| --- | ---: |
| 0x8140–0x83D6 | 0–525 |
| 0x8754–0x875D | 526–535 |
| 0x889F–0x9FFC | 536–4,953 |
| 0xE040–0xEAA4 | 4,954–6,933 |

Use trailing bytes 0x40 through 0xFC except 0x7F. The editor accepts
one code per stored slot, including blanks. Some other inputs alias
these slots through the game's arithmetic. Which codes actually reach
these readers depends on the text mode and the caller.

## Verification

The [linked loader replay](../arm9_main.md#font-sheet-loaders) reads
all four pairs directly from this archive and checks both storage
methods through reset. Row 4 names two 16-pixel files absent from
the European archive.

With Unicorn installed, run [check_fw_font.py](../../tools/check_fw_font.py)
against a link directory and a ROM containing the desired archive.

```sh
python tools/check_fw_font.py build/eur --rom build/eur/pac/yugioh2011_eur.nds
```

The check runs the file-backed cases below, then preloads the font
pointers and advance table for all 22,517 slots and 1,024 advances.
The base, mod and 17 shift links agree.

The [duel return check](../shift.md#duel-cleanup-and-return-to-setup)
covers resident sheets in overlays 6, 43 and 46. It checks the Latin
and wide files in the caller's buffer before looking up text again.

### File-backed glyphs

[`Font_GetFWGlyph`](../../src/main/text_page.c) at 0x02002478 delegates
to the Latin reader in single-byte mode or for codes below 0x80.
For Latin and non-Korean wide glyphs, a resident sheet gives a direct
pointer. Otherwise the game reads one glyph into a 128-byte slot.
Only the bytes occupied by the glyph change on a normal FW read.
The Latin advance table reloads separately on a height change.

| Storage in main | Latin | Wide |
| --- | --- | --- |
| Next slot in `gTextState` | +0x10 | +0x14 |
| Codes | 0x020B24B4, bytes | 0x020B24F4, halfwords |
| Tags | 0x020B24D4 | 0x020B2494 |
| 32 glyphs | 0x020B36EC | 0x020B26EC |

Each tag holds the low four bits of the language above the low four
bits of the height. Hits leave the next slot unchanged. Misses advance
it modulo 32. Overlay 31 calls `Font_ClearWideCodes` at 0x0217DB28
after selecting the language. This clears only the 32 wide codes.

Korean wide requests use the same wide ring even with a resident FW
sheet. Bit 16 lets a low code pass the Latin test and is stripped
before lookup. On a miss, the reader selects a [Korean LCFont slot](lcfont.md#korean-lookup),
reads two bytes per row, shifts punctuation and expands each bit to
a four-bit pixel. The alternate digit flag is absent from the key.
For 0xA3B0 the old pixels persist across a flag change until invalidation
or eviction. The two possible slots are 80 and 499.

The check intercepts only `File_ReadPart` for these cases. It compares
paths, ranges, returned pointers, both cursors, keys, tags and all 128
bytes of each slot. Each link has 781 glyph reads and 22 hits, plus
five advance table reads. The replay uses the available Korean heights
10 and 12 and excludes the absent 14-pixel file. It stops before screen
composition.

[`Font_ExpandKoreanGlyph`](../../src/main/font_draw.c) at 0x02005CF4
copies the packed rows aside before clearing the same 128-byte cache
slot. Each set bit contributes a nibble of 15, with the leftmost dot
in the low nibble. Rows advance by half the height in bytes. The
[check](../../tools/check_fw_font.py) also uses 48 synthetic patterns
at heights 10, 12 and 14 to exercise aligned and crossing writes,
including nonzero padding bits and guards on each side.

### Glyph copy and palette indices

The calls at 0x02005CD2 and 0x02005E4E use [Font_CopyFWGlyph](../../src/main/text_page.c)
at 0x02002F60. It asks `Font_GetFWGlyph` at 0x02002478 for a source
pointer, copies 128 bytes with `MI_CpuCopy8` and returns the address
of `sFontFWGlyph` at 0x020B25EC. The draw uses the requested height
and half that many bytes per row. The next glyph replaces this buffer.

At 0x02002F1C, `Font_AdjustFWColors` leaves the bytes alone when
`gTextState[0]` is zero. Otherwise it halves both palette indices
independently, rounding down. The [card name replay](../arm9_main.md#card-names-and-page-indicators)
checks every packed byte and the resulting pixels.

The reader check above also tests the first, middle and last glyph
of all eight sheets with modes 0, 1 and 2. These 72 copies per link
check the return value, all 128 destination bytes, guards and the
unchanged source. The last copy reads past the final glyph by 96,
78, 56 or 30 bytes at heights 8, 10, 12 or 14 respectively. The
test supplies a known tail outside the member. Keep that padding
out of the exported and rebuilt files.

### ITCM glyph drawing

The [FW callbacks](../../src/main/font_draw.c) now link from C. The
[pass check](../arm9_main.md#text-drawing-passes) follows their selection
by the text entry points. The seven [ITCM routines](../../src/itcm/font_blit.c)
also link from C. The
[ownership map](../code_progress.md#current-map) groups these seven
Thumb routines with the game's text renderer. Each call receives a
packed four-bit glyph, x, y and size, followed by the palette bank
for eight-bit output, page width in tiles, destination and source
row stride in bytes. The two banked routines use a value taken from
`gTextState + 0x18` by their callers.

| Entry | Calls from main | Destination | Nonzero output on a cleared page |
| --- | --- | --- | --- |
| 0x01FF8000 | 0x02005CEA, 0x02005E66 | Tiled 4 bpp | Glyph value |
| 0x01FF8244 | 0x02005ECA | Tiled 4 bpp | Mask |
| 0x01FF8520 | 0x02005EFA | Tiled 4 bpp | Mask widened to three pixels |
| 0x01FF884C | 0x02005F30, 0x02005F7C | Tiled 8 bpp | Bank × 16 plus glyph value |
| 0x01FF8DAC | 0x02005FE4 | Tiled 8 bpp | Bank × 16 plus widened mask |
| 0x01FF93BC | 0x02006016 | Linear 4 bpp | Glyph value |
| 0x01FF95EC | 0x02006046 | Linear 4 bpp | Mask |

The mask is 1 for values 4–15. The widened mask covers x through
x + 2. In eight-bit output, transparency depends on the low nibble
alone. A zero glyph pixel leaves the destination byte untouched even
when the bank is nonzero.

The [FW check](../../tools/check_fw_font.py) compares the whole buffer
and four guard bytes on either side. Its 224 original draws cover all
16 values at y = 7 and x = 0–7 for each supported size. Eight-bit draws
use bank 7. Another 896 draws at x = 8–15 use patterned destinations,
all four source alignments, a padding byte of 0xFF after each row
and banks 0, 1, 8 and 15. The source must stay unchanged.

For 336 transparent cases the check records memory accesses. Zero
and negative heights skip the loop. Each positive row reads four
words at offsets 0, 4, 4 and 8 from the aligned source address.
Provide readable padding beyond the final row when calling the ARM
code directly. The third tile is touched only when the size plus
x modulo 8 exceeds 16, counting two extra pixels for widened masks.
Lowering the limit to 15 in any one of the seven routines failed the
check on the base, `shift` and `shift-handoff` links.

The [statistics replay](../arm9_main.md#card-panel-statistics) exercises
the tiled four-bit foreground and widened mask together. For each
outlined run, 0x02006EDC draws the widened mask at x − 1 and three
successive rows starting at y − 1. It then draws the original glyphs
at x, y. Leading spaces in the level format disappear, while the
spaces within ATK and DEF advance by eight pixels. The English panel
uses 12-pixel labels and stats and 10-pixel level digits.

### Editing checks

A separate base-link experiment called 0x02005EA4 with 0x46 for Latin
and 0x82A0 for wide sheets. Start with a cleared four-tile-wide buffer,
draw at (0, 7) and (7, 7), and sweep the pixel at relative (1, 1) from
0 through 15 in each of the eight members. Across all 256 draws, each
source value below 4 yielded pixel value 0 and each value from 4 through
15 yielded 1 in the destination pixel. This threshold applies to this
drawing path. The PNG preserves all 16 levels.

Changing the 12-pixel Latin advance for 0x46 from 7 to 6 alone rebuilt
byte 35 and the cached reader returned 6. Inverting the pixel one
column right and one row down from each example origin changed only
the high nibble at offset 0x1436 in the Latin file and 0x4F9E in
the wide file. The combined edit changed just those three bytes across
the unpacked members. Restoring the inputs recovered the original ROM
SHA-1. Visual spacing and glyph selection in game remain unverified.
