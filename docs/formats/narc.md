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
and the compression mode. Binary inputs are copied as supplied. The
[visibility](#edit-visibility-keys) and [texture animation](#edit-texture-animation-keys)
editors validate CSV inputs.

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

## Edit visibility keys

The only BYYP visibility animation is `monmodel/m6639.narc.lz/m6639_visanm.bin`.
To export its keys, start in a fresh directory. This example exports all
211 archives and substitutes one CSV for the visibility binary.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_csv --visibility
python tools/configure.py eur --narcs extract/eur_pac/narcs_csv
ninja pac-sha1
```

In `narcs_csv/monmodel/m6639.narc.lz/m6639_visanm.csv`, keep the header
`track,frame,visible`. Use decimal integers. Keep all 31 tracks in order
from 0 through 30. Each starts at frame 0. Frames must increase strictly
within a track and end at or before 180. A value of 1 enables drawing
from that frame through the frame before the next key. A value of 0
disables it. The last key remains in effect through frame 180.

Change `30,86,1` to `30,82,1` to make track 30 visible four frames
earlier. Run `ninja pac`. Add or remove rows to change the number of
keys. The [writer](../../tools/yiva.py) rebuilds the size and offsets.
Keep only one source per resource. The build rejects a CSV alongside
the corresponding binary. Rerun configure when switching sources.
Restore the exported rows and run `ninja pac-sha1` to check the original.

## Edit texture animation keys

Export to a new directory. The two switches work independently. Together
they produce 36 texture animation CSVs, one visibility CSV and 523 binary
files. Keep only one source for each member.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_anim --visibility --textures
python tools/configure.py eur --narcs extract/eur_pac/narcs_anim
ninja pac-sha1
```

In each `*_texanm.csv` keep the track groups in export order. Track IDs
are zero-based and can appear out of order. Keep the track count and
leave empty tracks such as `1,0,0,,,,` intact. Repeat the same `frames`
and `flag4` on each row of a track. The [writer](../../tools/yita.py)
accepts 1–32,767 frames on active tracks and 0 or 1 for `flag4`.
Keep channels 0 through 4 in order. Number keys from zero within each
channel. Values are finite single-precision numbers. Durations are
positive integer frame counts. They must sum to `frames` for each
multi-key channel. A constant channel has one key with duration 1.

For example, open `monmodel/m8129.narc.lz/m8129_texanm.csv` under the
export root. Replace the two rows for track 0, channel 1 with these three.

```csv
0,181,1,1,0,0.12695300579071045,90
0,181,1,1,1,0.5,60
0,181,1,1,2,0.0,31
```

Run `ninja pac`. The [playback test](#texture-animation-playback) reads
0.5 for frames 90 through 149, then zero until the loop restarts at 181.
The file grows from 444 to 452 bytes. Only this member changes inside
m8129, only m8129 changes inside monmodel.pac and only that PAC changes
in NitroFS. Restore the original two rows and run `ninja pac-sha1`.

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
The [PAC inventory](pac.md#inventory-editor-coverage) validates the suffix
and first 24 bytes of every resource against this layout.

### Visibility tracks

The YIVA word at +24 counts tracks. The word at +28 points to their
table at byte 32. Each entry occupies 16 bytes. Offsets are relative
to the start of YIVA. The original arrays appear in track order with
zero padding to four bytes after each array.

| Entry offset | Type | Verified use |
| --- | --- | --- |
| +0 | u32 | Active flag. All 31 entries have value 1. |
| +4 | u16 | Key count. Tracks 0–29 have one key each and track 30 has three. |
| +6 | u16 | Frame limit, 181 for every track. |
| +8 | u32 | Offset of one visibility byte per key. |
| +12 | u32 | Offset of one u16 start frame per key. |

[ScriptObj3d_SetModel](../../src/main/script_obj3d.c) uses descriptor
bit 0x40 to load the file at 0x020286B2. The ITCM routine at 0x01FFB2CC
loads the table and resolves both offsets for each active entry.
0x01FFB4C8 allocates eight bytes of playback state per track.
Mode 6 at 0x01FFF26C selects the last key whose start is at most the
requested frame. The forward update at 0x01FFE30C uses the limit at
+6 after the last key. The draw routine reads the selected byte at
0x01FFD450 and skips the node if the byte is zero. The visible geometry
of each node and the timing of the effect in a duel remain open.

With Unicorn installed, run the [linked reader test](../../tools/check_yiva.py)
against a regular build or use the mod link with a rebuilt PAC ROM.

```sh
python tools/check_yiva.py build/eur
python tools/check_yiva.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The test substitutes heap allocation and supplies one draw item per
synthetic node. It runs the loader and explicit frame selection, then
stops at the draw or skip branch for every node and frame. It does
not submit polygons or run automatic playback. All 19 links agreed
on 5,439 visible cases out of 5,611. Track 30 is visible on frames
86–94. Tracks 0–29 stay visible throughout.

Moving the start to 82 changed only byte 774 of the decoded member
and raised the visible count to 5,443. In a separate build, adding
`0,4,0` and `0,16,1` after the first key grew the member from 780
to 784 bytes and reduced the count to 5,427. In each build only
`monmodel.pac` changed in NitroFS, only m6639 changed in the PAC,
and only the visibility animation changed inside the archive.
Restoring the CSV reproduced the original ROM byte for byte.

### Texture animation playback

Calls at 0x02028664 and 0x02028CDC lead to the ITCM reader at
0x01FFAD58. The following layout is verified across all 36 files.
Offsets are relative to the file start. The word at +24 counts tracks
and +28 points to their table at 32.

| Structure | Fields in order |
| --- | --- |
| Track, 12 bytes | u32 frames, u16 flag4, u16 active, u32 channel table offset |
| Channel, 16 bytes | u32 key count, zero word, u32 values offset, u32 durations offset |
| Key arrays | One binary32 per key, then one u16 duration per key, then zero padding to four bytes |

Five channel records per track follow the complete track table. Of
169 tracks, 83 have zero frames, both flags clear and five zeroed
records. All four tracks in m8018 are empty. The other 86 tracks have
the active field set to 1. Their arrays follow all the channel tables
in groups of five. For example, e6009 stores track 4 before track 3.
Across the 430 channels, 317 are constant and 113 have multiple keys.

[ScriptObj3d_SetModel](../../src/main/script_obj3d.c) stores the
animation at model offset +0x88 and allocates 24 bytes per track at
+0x8C. The linked test uses control operations 0 and 1 at 0x01FFED94
with looping enabled. For a unit step, 0x01FFD780 increments the
elapsed halfword in each channel. At 0x01FFDCF8 it reads the duration
of the current key. Reaching the duration resets elapsed time and
advances the key. After the last key it returns to key zero.

With Unicorn installed, run the base test and repeat after the edit.

```sh
python tools/check_yita.py build/eur
python tools/check_yita.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The test checks every resolved pointer, then runs the linked update
on a single synthetic model per file. For each active track it compares
elapsed times, key indices and the five values sampled at 0x01FFCE50
through 0x01FFCF04 on every frame including the first frame of the
next loop. The original 9,659 keys and the edited 9,660 keys both
produce 81,710 checked samples. The original also passed in `shift`
and `shift-ov049`. Two independent changes in emulated RAM failed
on the original m8129. Advancing one tick late failed at frame 1.
Reading the value array with a byte stride failed at frame 150.

The test stops before matrix setup.
The meaning of `flag4`, exact channel units, reverse playback and
the visible result in game remain open.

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
