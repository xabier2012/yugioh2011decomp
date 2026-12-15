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
[visibility](#edit-visibility-keys), [texture animation](#edit-texture-animation-keys)
and [texture pattern](#edit-texture-patterns) editors validate CSV inputs.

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

Export to a new directory. Using only `--visibility` and `--textures`
produces 36 texture animation CSVs, one visibility CSV and 523 binary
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

## Edit texture patterns

Use `--patterns` to edit the 25 texture patterns in effect archives. The
three export options together produce 62 CSVs and 498 binary members.
Use a fresh destination to avoid overwriting earlier edits.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_all --visibility --textures --patterns
python tools/configure.py eur --narcs extract/eur_pac/narcs_all
ninja pac-sha1
```

In `narcs_all/effect/e0025_all.narc.lz/e0025_all_texptn.csv`, insert
`1,299,3,4,1` between the keys at frames 0 and 5. The file should start
with these rows.

```csv
track,frames,frame,texture,palette
0,0,,,
1,299,0,1,1
1,299,3,4,1
1,299,5,2,1
```

Keep the original track order and inactive rows. Repeat the track length
(`frames`, 1–511) on each active row. Start at frame zero and increase
the absolute frame number on each row, keeping it below the length.
You can add and remove keys. The [writer](../../tools/yima_pattern.py)
recomputes offsets and padding. The archive build accepts texture and
palette indices seen in their respective columns on that original track.
This keeps references within known model resources.

Run `ninja pac`. The [playback test](#texture-pattern-playback) now selects
texture 4 and palette 1 on frames 3 and 4, then texture 2 and palette 1
on frame 5. The pattern grows from 320 to 332 bytes. Only this member
changes in the archive, only this archive changes in `effect.pac` and
only that PAC changes in NitroFS. Remove the new row and run
`ninja pac-sha1` to verify restoration.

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

### Texture pattern playback

**Verified.** The 25 `*_texptn.bin` files use YIMA with 0x9F680000 at +4.
The [model setup](../../src/main/script_obj3d.c) calls 0x01FFB164 at
0x020284DA. The reader takes the track count from +24 and the table
offset from +28, always 32 in BYYP. The 31 entries occupy 24 bytes each.
Six are all zero. Each file has one active track. All array offsets are
relative to the file start. Each array has zero padding to four bytes.

| Entry offset | Type | Use |
| --- | --- | --- |
| +0 | u32 | 1 for an active track |
| +4 | u16 | Number of keys |
| +6 | u16 | Frame at which forward playback loops |
| +8 | u32 | Offset of texture indices, one byte per key |
| +12 | u32 | Offset of palette indices, one byte per key |
| +16 | u32 | Offset of absolute start frames, one u16 per key |
| +20 | u32 | Always zero, meaning open |

The model holds the pattern at +0x98 and an eight-byte state per track
through +0xA0. The second state word stores the key in bits 0–9 and
the frame in bits 20–29. The update sign-extends both fields, hence the
511-frame limit. Operation 6 at 0x01FFF0C0 seeks to the last key whose
start is at or before the requested frame. During forward playback
0x01FFDF68 reads the next start, or 0x01FFDF7C reads the loop boundary.

The two index arrays differ in `e0025_all`, `e0025_all_lt` and
`e0025_high`. At 0x01FFD2F4 the first index selects a 32-byte texture
record. At 0x01FFD328 the second selects a 12-byte palette record.
The offsets at +24 and +8 respectively reach the texture parameter
register at 0x040004A8 and the palette base register at 0x040004AC.

With Unicorn installed, run the original and the current PAC build.

```sh
python tools/check_yima_pattern.py build/eur
python tools/check_yima_pattern.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The [test](../../tools/check_yima_pattern.py) checks loaded pointers,
seeks to key boundaries and runs forward through the first wrap. It
uses synthetic model resources with distinct VRAM offsets and executes
the linked draw path from 0x01FFD29C through 0x01FFD384. It checks both
registers at 6,990 frame positions across the original 1,283 keys and
again after adding a key. The 25 originals and the edited `e0025_all`
also passed as direct inputs to the linked code in all 19 layouts
(base, mod and 17 shifts). Three separate changes in `shift` RAM failed at frame 5
of `e0025_all`. Each index array was independently substituted for the
other, then a separate test skipped the next start time.

**Open.** Shared model resources, reverse playback and the visible
result in game still need verification.

### Material animation survey

The 90 `*_matanm.bin` files also use YIMA, with 0x9F670000 at +4.
They remain binary. The lookup at 0x02028616 calls 0x01FFAF54.
Across the original files the word at +24 counts 288 tracks in total.
The table starts at +32. Each 16-byte entry points at +12 to a block of
13 eight-byte channel records, even for the 75 inactive tracks.

Each record contains a u16 count, a u16 flag and a u32 file offset.
For the 213 active tracks, 2,394 channels contain one byte each and
375 channels contain one byte per frame, using the length at track +4.
The 2,769 arrays occupy 70,209 bytes before four-byte alignment. All
observed values fit in five bits. The channel meanings and the role of
the flags remain open.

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
