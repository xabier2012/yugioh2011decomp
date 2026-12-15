# Model and effect NARC archives

## Edit archive members

The [NARC tool](../../tools/narc.py) extracts the 146 compressed archives
in `monmodel.pac` and 65 in `effect.pac`. Start with the
[PAC extraction](pac.md#build-a-rom-from-the-extracted-members).
Run the export once. It refuses to overwrite an existing member.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs
python tools/configure.py eur --narcs extract/eur_pac/narcs
ninja pac-sha1
```

Open a directory such as `extract/eur_pac/narcs/effect/m4999eff.narc.lz/`.
It contains the individual model and animation binaries. Keep the original
filenames, including case, and the complete set of `.bin` files for each
selected archive. The writer supports changes in size. Each binary must
remain nonempty and a multiple of four bytes, as in BYYP.

Run `ninja pac` after editing. Ninja rebuilds the affected NARC under
`build/eur/pac/narcs/`, then the enclosing PAC and ROM. The original
compressed file in the PAC extraction supplies member names, their order
and the compression mode. The game-specific binary contents are copied
as supplied. The converter does not validate the model or animation data.

To rebuild a subset, give `--narcs` a directory containing only the
selected `<pac>/<name>.narc.lz/` directories. Rerun configure when you
add or remove a directory. Do not supply a [raw override](pac.md#edit-compressed-members)
for the same archive.

For a standalone conversion choose a separate output path. The build
command replaces an existing output file.

```sh
python tools/narc.py export model.narc.lz members
python tools/narc.py build model.narc.lz members build/model.narc.lz
```

## Verified BYYP layout

All 211 archives use [LZ11](pac.md#lz10-and-lz11). The decompressed
archive starts with a 16-byte header. All integers are little-endian.

| Offset | Type | Field |
| --- | --- | --- |
| 0 | 4 bytes | `NARC` |
| 4, 6 | u16 each | Byte order value 0xFFFE and version 0x0100 |
| 8 | u32 | Total decompressed size |
| 12, 14 | u16 each | First block offset 16 and block count 3 |

Each block begins with a four-byte tag and a 32-bit size that includes
the eight-byte block header. The three blocks always occur in this order.

1. **BTAF** contains the file count in a four-byte field followed by
   pairs of 32-bit start and exclusive end offsets relative to the GMIF
   payload. There are 14 archives with one file, 92 with two, 58 with
   three and 47 with four.
2. **BTNF** starts with a single directory record. Its 32-bit name list
   offset is 8, its first file ID is 0 and its directory count is 1.
   The last two fields are 16-bit. Each name is a one-byte length and
   that many ASCII bytes. A zero terminates the list. Zero to three
   bytes of 0xFF align the next block to four bytes.
3. **GMIF** contains the files in name order. The first file starts at
   zero. There are no gaps or trailing bytes. All 560 lengths are
   multiples of four.

## Member names and use

[ScriptObj3d_SetModel and ScriptObj3d_LoadAnims](../../src/main/script_obj3d.c)
mount the archive as `ARC` and look up files by name. The resource suffixes
below match those lookups. The four-byte signature alone cannot distinguish
a material animation from a texture pattern.

| Filename suffix | First four bytes | Little-endian word at +4 | Count |
| --- | --- | --- | ---: |
| `_mdl.bin` | `YIMD` | 0x610B0000 | 211 |
| `_mdlanm.bin` | `YICA` | 0x9F660000 | 197 |
| `_matanm.bin` | `YIMA` | 0x9F670000 | 90 |
| `_texptn.bin` | `YIMA` | 0x9F680000 | 25 |
| `_texanm.bin` | `YITA` | 0x9F670000 | 36 |
| `_visanm.bin` | `YIVA` | 0x60CC0000 | 1 |

Across all 560 BYYP members the first eight bytes distinguish the six
suffixes. In particular, the word at +4 separates the two `YIMA` groups.
All 349 animation members store their full byte length at +8 followed
by 0x00010010 at +12. The 211 models instead contain 0x98765432
and 0x56781234 there. All six groups have the bytes `2211` in ASCII
at +16 and a zero word at +20. The meanings of these constants remain open.

## Verification

Repacking the 560 exported files reproduced all 211 decompressed
archives byte for byte. With the other PAC converters enabled, all
73 PACs matched the originals and the rebuilt ROM passed SHA-1.

Appending four bytes to a test copy of `m4999eff_mdl.bin` shifted
the other three files in `effect/m4999eff.narc.lz` without changing
their contents. The standalone build and the ROM contained the same
compressed archive. No other PAC member changed. Restoring the model
rebuilt just one NARC and one PAC and recovered the original ROM hash.
This tests archive offsets and dependencies. The modified model was
not tested in an emulator.
