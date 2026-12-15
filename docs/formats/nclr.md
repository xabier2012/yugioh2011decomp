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

## Verification

Rebuilding every CSV with [the palette tool](../../tools/nclr.py) reproduced
the 1,661 compressed members and the full ROM byte for byte. Reversing the
rows of a copy of the message palette and toggling the low red bit of bank
8, index 3 changed just that bit in the decompressed data. No other PAC
member changed.

**Open.** The function of TTLP +0x0C and the reason for the PMCP constant
are unconfirmed. The rendering of edited colors has not been tested in-game.
