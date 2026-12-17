# NCLR palettes

## Edit colors

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Export the palette tree once. The exporter refuses to overwrite an existing CSV.
For PALT colors in `.5pl`, `.5bg`, `.lz5bg` and `.lz5tx` files, see
[standalone and embedded palettes](ntbg.md).

```sh
python tools/nclr.py export extract/eur_pac/Data_arc_pac extract/eur_pac/palettes
python tools/configure.py eur --palettes extract/eur_pac/palettes
ninja pac-sha1
```

Open a `.lznclr.csv` file, change the colors and run `ninja pac`. For example,
`RPG2D/message.lznclr.csv` contains 12 banks. Its fifth stored bank has the
number 8. Use the existing bank numbers even when there are gaps.

| Column | Meaning |
| --- | --- |
| `bank` | Bank number from the mapping table, or 0 for the single bank without a table |
| `index` | Zero-based color index within the bank |
| `red`, `green`, `blue` | Integer channel values from 0 to 31 |

Rows may be reordered. Each original pair of bank and index must appear
exactly once. The writer changes only the low 15 bits of each color word.
The original PAC member supplies the headers, bank layout and compression
mode. Color edits apply to all graphics sharing the palette. To change
which colors individual pixels use, edit the [NCGR tile indices](ncgr.md).

To work on a subset, mirror the extracted paths under `--palettes` and append
`.csv` to each selected filename. Rerun configure when adding or removing
files. The [raw override option](pac.md#edit-compressed-members) can be used
in the same archive. Supplying both a CSV and a raw override for the same
member is an error.

For a standalone conversion outside Ninja, choose fresh output paths.

```sh
python tools/nclr.py export source.lznclr source.lznclr.csv
python tools/nclr.py build source.lznclr source.lznclr.csv build/edited.lznclr
```

## Layout

**Verified on BYYP.** All 1,661 `.lznclr` members across 43 archives
decompress to the following layout. Numbers are little-endian. The
16-byte file header contains the bytes `RLCN`, two halfwords `0xFEFF`
and `0x0100`, a 32-bit file size, a 16-bit header size and a 16-bit
block count. The block walker at 0x0203E6D8 uses the last two fields
and advances by the size at +4 in each block. Block sizes include the
four-byte tag and four-byte size field.

### TTLP

All files start with this block at file offset 0x10. The call at 0x0201D7A8
reaches the reader at 0x0203E610. It finds `TTLP` and passes the block
payload at +8 to 0x0203E698, which adds the payload address to the offset
at payload +0x0C.

| Block offset | Type | Observed value or use |
| --- | --- | --- |
| +0x08 | u32 | Format 3 has 16 colors per bank (259 files), format 4 has 256 (1,402 files) |
| +0x0C | u32 | 0 or 1, preserved |
| +0x10 | u32 | Color data size in bytes |
| +0x14 | u32 | Offset from the payload to the first color, always 0x10 |
| +0x18 | u16 array | BGR555 words, bits 0–4 red, 5–9 green and 10–14 blue |

Bit 15 is clear in all 368,000 color words. The data ends at the block
boundary. Its length equals the number of banks times the format's bank
size times two bytes.

### PMCP

The second block is present in 1,660 files. Its reader at 0x0203E64C
locates `PMCP` and calls 0x0203E688 to resolve the offset relative to
the payload at +8.

| Block offset | Type | Observed value or use |
| --- | --- | --- |
| +0x08 | u16 | Number of banks |
| +0x0A | u16 | Constant 0xBEEF, preserved |
| +0x0C | u32 | Offset to the index array from the payload, always 8 |
| +0x10 | u16 array | One bank number per stored bank, in storage order |

Three members of `RPG2D.pac` use bank numbers 0–3 and 8–15.
They are `message.lznclr`, `select_p.lznclr` and `select_p01.lznclr`.
The other mappings are consecutive from zero. Only
`trunk/activateicon.lznclr` lacks this block. It contains one 256-color bank.

## Title copyright palette

The [title graphics check](../../tools/check_title_graphics.py) runs the
linked ARM code in Unicorn. Start with the [shift builds](../shift.md)
and install Unicorn in the Python environment used for the replay.

```sh
python tools/check_title_graphics.py build/eur build/eur/shift-ov031
```

In overlay 31, 0x0217919C and the start of 0x0217A4E0 both set up slot 4.
They test the word at `gGameState + 0x30`. Zero selects `title_copyright_j`
and nonzero selects `title_copyright_EN`. The test supplies values 0–6.
The [menu labels](multicell.md#localized-title-labels) use a separate
seven-way profile lookup after [both bike loads](multicell.md#title-bike).
The [wing and wireless icon](multicell.md#selection-wing-and-wireless-icon)
use fixed filenames. Their 512-byte palettes go to offsets 0x1000
and 0x1200. Both color edits reached the corresponding transfers.
The [menu draw order](multicell.md#title-menu-draw-order) places slot 4
after both bike animators. A [combined edit](multicell.md#edit-both-copyright-variants)
checks each copyright color alongside its node translation and clock.

The loader at 0x02167644 requests NCER, NANR, NMCR, NMAR, NCGR and NCLR
in that order under `/RPG2D_TI/`, each with the `.LZ` prefix on its extension.
The replay supplies decoded PAC members at the packed and direct file
boundaries. It checks the tile request, cache flush and all 512 bytes
passed to `GXS_LoadOBJExtPltt` at 0x02167890. The destination is offset
0x800 in the sub engine's extended OBJ palette. The replay runs the
[bank I copy](#title-palette-memory) and the [tile and OAM copies](multicell.md#title-oam-uploads)
through the linked CPU paths. It stubs sound and frame synchronization.

The loader frees the tile and palette buffers and retains four banks.
The test calls 0x02179250 for the standalone sprite and 0x02179288 for
the menu after the label requests. Both release the copyright banks
in request order. The work allocation stays in slot 4 until the
separate call to 0x021672D8. Both callers ran on 19 links with both file
modes and all seven selector values.
Six single-bit changes in a copy of base RAM each failed the replay.
They affected the two selectors, palette offset, timeline store and the
second release in each cleanup routine.

To reproduce the edit, use the [CSV build](#edit-colors). In
`RPG2D_TI/title_copyright_en.lznclr.csv` change the row `0,1,0,0,0`
to `0,1,31,0,0` and run the following commands.

```sh
ninja pac
python tools/check_title_graphics.py build/eur/mod build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds
```

Only the selected member changed among the 402 in the archive. Its
decoded byte at 0x2A changed from 0 to 31. English transfers
reported color 1 as 0x001F and Japanese transfers kept 0x7FFF.
Restore the row and run `ninja rpg-refs pac-sha1` to check the original
ROM hash and script references. The title filenames are literals and
do not appear as script edits in that report.

## Title palette memory

**Verified on BYYP.** The title setup call at 0x02179E3C enters
0x0215EC6C. The [palette check](../../tools/check_title_palettes.py)
runs it from cleared display registers and bank masks through the display
configuration, stopping at 0x0215EE9C before buffer allocation. The
call at 0x0215ECFC assigns bank I to extended OBJ palettes on the sub
engine. For each sprite the loader calls the three `GXS` routines at
0x02167874, 0x02167890 and 0x02167894.

| Observation | Sub DISPCNT | VRAMCNT_I | LCDC mask | Sub OBJ extended mask | Saved bank |
|---|---|---|---|---|---|
| Before Begin | 0xC0210015 | 0x83 | 0 | 0x100 | 0 |
| At Load and End entry | 0x40210015 | 0x80 | 0x100 | 0 | 0x100 |
| At NCLR release | 0xC0210015 | 0x83 | 0 | 0x100 | 0 |

The masks are halfwords at 0x0213E264 and 0x0213E27C. Begin saves
the previous assignment at 0x0213E240. End restores it and clears
that word. The replay selects CPU copies by setting the DMA channel
to −1. Each transfer writes 128 consecutive words at
`0x068A0000 + slot * 0x200` with VRAMCNT_I set to 0x80. The test compares
the entire 16 KiB bank after each copy against the decoded NCLRs and
the initial fill, including unused slot 7 and all earlier loads.

The [combined copyright edits](multicell.md#title-oam-uploads) change
color 1 at 0x068A0802 from 0 to 0x001F for English and from 0x7FFF
to 0x7FE0 for Japanese. Each data set produced 16,226 palette copies
across 19 links. The replay rejected 13 individual bit flips in
`shift-ov031` RAM, including changes to the destination, the saved
bank, a copied color and unused slot 7. Actual DMA timing and the
displayed colors remain open.

## Verification

Rebuilding every CSV with [the palette tool](../../tools/nclr.py) reproduced
the 1,661 compressed members and the full ROM byte for byte. Reversing the
rows of a copy of the message palette and toggling the low red bit of bank
8, index 3 changed just that bit in the decompressed data. No other PAC
member changed.

**Open.** The function of TTLP +0x0C and the reason for the PMCP constant
are unconfirmed. The rendering of edited colors has not been tested in-game.
