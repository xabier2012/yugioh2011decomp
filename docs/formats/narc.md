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
[visibility](#edit-visibility-keys), [texture animation](#edit-texture-animation-keys),
[texture pattern](#edit-texture-patterns), [material](#edit-material-colors-and-alpha),
[model animation](#edit-model-transforms) and [model node](#edit-model-hierarchies)
editors validate CSV inputs, including optional [static transforms](#edit-static-model-transforms),
[initial node visibility](#edit-initial-node-visibility), [model materials](#edit-model-materials)
and [model palettes](#edit-model-palettes).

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

## Edit material colors and alpha

Use `--materials` to export the 90 material animations, 45 each from
`effect.pac` and `monmodel.pac`. Start in a fresh directory. Together the
four editors produce 152 CSV files and leave 408 binary members.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_edit --visibility --textures --patterns --materials
python tools/configure.py eur --narcs extract/eur_pac/narcs_edit
ninja pac-sha1
```

In `narcs_edit/effect/e0022.narc.lz/e0022_matanm.csv`, set the first
track's frame zero to the values below. Fill `diffuseR` with 8 on
frames 1 through 209 of that track. Keep the remaining cells unchanged.

```csv
track,frames,flag8,frame,diffuseR,diffuseG,diffuseB,ambientR,ambientG,ambientB,specularR,specularG,specularB,emissionR,emissionG,emissionB,alpha
0,210,1,0,1,2,3,4,5,6,7,8,9,10,11,12,13
0,210,1,1,8,,,,,,,,,,,,0
```

Each active track has one row per frame, numbered from zero. Repeat
the length (1–511) and `flag8` on every row. Each channel accepts
integers from 0 to 31. Fill only frame zero for a constant or every
frame for a sequence. Leave a constant's later cells empty even if
the value is zero. Filling them with the same number creates an array.
Keep track order, inactive rows and `flag8` unchanged. The
[writer](../../tools/yima_material.py) recomputes offsets and padding.

Run `ninja pac` and use the [material playback check](#material-playback)
on the rebuilt ROM. The example grows the member from 3,072 to 3,280
bytes. Only that member changes within `e0022.narc.lz`, only that
archive changes within `effect.pac` and only that PAC changes in NitroFS.
Restore the original frame zero and clear the added red samples.
Run `ninja pac-sha1` to verify the original ROM.

## Edit model transforms

Use `--transforms` for the 146 model animations in `monmodel.pac` and
51 in `effect.pac`. These commands export all five animation types into
a fresh directory, giving 349 CSV files and 211 binary models.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_transforms --visibility --textures --patterns --materials --transforms
python tools/configure.py eur --narcs extract/eur_pac/narcs_transforms
ninja pac-sha1
```

In `narcs_transforms/effect/e0022.narc.lz/e0022_mdlanm.csv`, replace
`0,210,translationX,0,0` with `0,210,translationX,,4096`. The empty
`start` gives this channel its own storage. Run `ninja pac` and the
[playback check](#model-animation-playback). The first node's local X
translation moves from zero to one unit. The member grows from 8,308
to 8,312 bytes. Only this member changes in the archive, only this
archive in the PAC and only this PAC in NitroFS. Restore the original
row and run `ninja pac-sha1`.

Keep the node order, duration and nine channel names per node. In
`values`, use one decimal integer for a constant or one per frame
separated by spaces. Scale and translation use signed 32-bit values
with 4096 per unit. Rotation uses 0–65535 per turn, with 16384 for a
quarter turn. The matrix lookup ignores the lowest four bits.

The [writer](../../tools/yica.py) interprets `start` as a zero-based
word index within the scale, rotation or translation array. Ranges
may overlap. All references to the same word must agree. Clear
`start` to append independent samples after the explicit ranges.
If moving a channel would leave gaps, clear every start in that
array to repack it without sharing. Each new start must fit in 16 bits.

## Edit model hierarchies

Use `--hierarchy` to replace each `*_mdl.bin` with a CSV of its node
links. The [writer](../../tools/yimd.py) preserves every other byte
from the compressed template. Combining all six options gives 560 CSV
files in a fresh directory.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_hierarchy --visibility --textures --patterns --materials --transforms --hierarchy
python tools/configure.py eur --narcs extract/eur_pac/narcs_hierarchy
ninja pac-sha1
```

Keep the node count and row order. Node zero is the only root. Use
`-1` for an absent link. Starting at the root, `firstChild` descends
one level and `nextSibling` stays under the same parent. The writer
rejects cycles, repeated visits, missing nodes, invalid references
and inconsistent parents. A node keeps its animation channels by index
when moved. The build checks node counts against the paired animation.

For example, move node 2 from node 1 to the front of node 5's children
in `narcs_hierarchy/effect/e0022.narc.lz/e0022_mdl.csv`. Change only
these rows, leaving rows 3 and 4 in place.

| Node | Original row | Edited row |
| ---: | --- | --- |
| 1 | `1,0,2,5` | `1,0,3,5` |
| 2 | `2,1,-1,3` | `2,5,-1,6` |
| 5 | `5,0,6,9` | `5,0,2,9` |

Run `ninja pac`, then the [linked check](#model-node-survey) on the
rebuilt ROM. Four bytes changed in the model. The other resources
in that NARC matched the originals. At frame zero the translation
of node 2 changed from (0, 54886, 819) to (−40903, 25168, 819) in
fixed-point units. Restoring the original rows and running
`ninja pac-sha1` recovered the original ROM.

## Edit static model transforms

Use `--static-transforms` to include node links and nine local transform
values in each `*_mdl.csv`. The four-column files from `--hierarchy`
still work and leave the template transforms intact. Use a fresh
directory for the extended export.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_static --visibility --textures --patterns --materials --transforms --static-transforms
python tools/configure.py eur --narcs extract/eur_pac/narcs_static
ninja pac-sha1
```

Keep the first four columns as described [above](#edit-model-hierarchies).
The remaining columns are `scaleX` through `scaleZ`, `rotationX` through
`rotationZ` and `translationX` through `translationZ`, in that order.
Scale and translation take signed 32-bit integers with 4096 per unit.
Rotation takes unsigned 16-bit integers with 16384 per quarter turn.
The writer preserves the two bytes between rotation and translation.

Try these edits in `narcs_static/effect/`. In each file change node 1
and leave the other fields intact.

| File | Changes |
| --- | --- |
| `detail_base.narc.lz/detail_base_mdl.csv` | Set `scaleX` to 8192, `rotationZ` to 16384 and `translationX` to 4096. |
| `e0022.narc.lz/e0022_mdl.csv` | Set `translationY` to 47104. |

Run `ninja pac` and the [linked check](#model-node-survey) on the rebuilt ROM.
Only these two archives changed in `effect.pac`. Three bytes changed in
`detail_base_mdl.bin`. Before the [matrix slot shift](#model-node-survey),
its node matrix started with rows (0, 8192, 0) and (−4096, 0, 0).
The loaded model shifts those rows to (0, 16384, 0) and (−8192, 0, 0).
X translation stays at 4096. One byte changed in
`e0022_mdl.bin`. Its static Y translation increased from 43008 to 47104.
With the paired animation attached, frame zero still supplied 43008.
To change playback, edit the [animation channels](#edit-model-transforms).
Restore the three values in `detail_base` to 4096, 0 and 0, and the
value in `e0022` to 43008. Running `ninja pac-sha1` then recovered
the original ROM. Both CSV layouts reproduced all 211 models exactly.

## Edit initial node visibility

Use `--node-visibility` to append `visible` to the node links, optionally
with static transforms. The separate `--visibility` option exports YIVA
animation tracks. A CSV without `visible` preserves the initial value.
All four combinations of the two optional node column groups reproduce
all 211 models byte for byte.

Start with a new directory. This example exports all 560 members as CSV.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_visible --visibility --textures --patterns --materials --transforms --static-transforms --node-visibility
python tools/configure.py eur --narcs extract/eur_pac/narcs_visible
ninja pac-sha1
```

Set `visible` to 0 to hide a node's own lists or 1 to show them.
Children and siblings still run. The following edits under `narcs_visible/`
each changed one byte in the corresponding decompressed model.

| File | Node | Change | Visible lists | FIFO requests |
| --- | ---: | --- | --- | --- |
| `effect/detail_base.narc.lz/detail_base_mdl.csv` | 1 | 1 to 0 | 4 to 1 | 5 to 1 |
| `monmodel/m7971.narc.lz/m7971_mdl.csv` | 13 | 0 to 1 | 43 to 44 | 352 to 354 |

```sh
ninja pac
python tools/check_yimd.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The [linked check](#model-draw-lists) needs Unicorn. With both edits in the forced zero alpha pass,
it counted 2,796 visible lists and 51,375 FIFO requests. Only these
two archives changed. Restoring the two values and running `ninja pac-sha1`
recovered the original ROM. To return to binary inputs, run
`python tools/configure.py eur`. A runtime mask or YIVA track can
override the initial value.

## Edit model materials

Use `--model-materials` for static YIMD values and `--materials` for
animated YIMA keys. The first option exports the node CSV and a companion
`*_mdl.materials.csv` for each model, including a header-only file for
`e0025_yure`. The command below produces 771 CSV files for 560 archive
members without exporting palette colors. Start in a new directory.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_model_materials --visibility --textures --patterns --materials --transforms --static-transforms --node-visibility --model-materials
python tools/configure.py eur --narcs extract/eur_pac/narcs_model_materials
ninja pac-sha1
```

Keep the original row order, material index and name. The editor accepts
the following values in the 580 records. Each record occupies 88 bytes
in the table at the file offset stored at +0x24. File +0x20 gives the count.

| Offset | CSV fields | Values |
| --- | --- | --- |
| 0x40–0x43 | `light0` through `light3` | 0 or 1 per light |
| 0x44 | `faces` | 2 or 3, the masks used in BYYP |
| 0x45 | `alpha` | 0–31 |
| 0x49–0x4A | `wrapS`, `wrapT` | 0 clamp, 1 repeat, 2 mirrored repeat |
| 0x4B–0x56 | `diffuse`, `ambient`, `specular`, `emission` with R, G and B suffixes | 0–31 per component |

The template supplies the name, bytes +0x46 and +0x57 and signed palette
and texture indices at +0x47 and +0x48. Both indices are −1 for untextured
materials. Omitting the companion at configuration time keeps the template
materials. Rerun configure when adding or removing a companion.

Try these edits under `narcs_model_materials/effect/`. Run `ninja pac` and
`python tools/check_yimd.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds`.

| File | Changes | Accepted lists | FIFO requests |
| --- | --- | ---: | ---: |
| `detail_base.narc.lz/detail_base_mdl.materials.csv` | Set `under_bar` alpha from 31 to 0. Set `waku` wrapS from 1 to 2 and diffuseR from 25 to 9. | 4 to 3 | 5 to 3 |
| `e0022.narc.lz/e0022_mdl.materials.csv` | Set `exo01` alpha from 0 to 31. | 15 to 16 | 15 to 16 |

Only four decompressed model bytes changed. The edits cancel in the total
accepted list count, so compare the order and ranges per model. The normal
pass submitted 49,725 FIFO requests on each of the 19 links. Restore the four
values and run `ninja pac-sha1` to check the original ROM. Use
`python tools/configure.py eur` to return to binary inputs.

## Edit model palettes

Use `--model-palettes` to export the node CSV and a separate
`*_mdl.palettes.csv` for each model. The [palette editor](../../tools/yimd_texture.py)
uses the original table to locate 1,237,914 little-endian color words in
397 palettes. The three models without palettes have header-only files.
The following combination produces 982 CSV files for the 560 archive members.
Use a fresh directory.

```sh
python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs_model_palettes --visibility --textures --patterns --materials --transforms --static-transforms --node-visibility --model-materials --model-palettes
python tools/configure.py eur --narcs extract/eur_pac/narcs_model_palettes
ninja pac-sha1
```

Keep the header `palette,index,red,green,blue` and exactly one row for
each original pair of zero-based indices. Row order is free. The index
starts at zero for each palette and continues across upload boundaries.
Each channel accepts integers from 0 to 31. Red occupies bits 0–4,
green 5–9 and blue 10–14. The writer preserves bit 15 from the template.
It is clear in all original entries. Without the companion CSV, the build
keeps the original colors. Rerun configure when adding or removing a CSV.

Try changing only the red column in palette 0 of these files under
`narcs_model_palettes/`. The last column gives the byte offset in texture
palette memory for the [isolated upload test](#model-texture-uploads).

| File | Index | Red | Model offset | Destination |
| --- | ---: | --- | --- | --- |
| `effect/detail_base.narc.lz/detail_base_mdl.palettes.csv` | 0 | 15 to 16 | 0x670 | 0x4000 |
| `monmodel/m4790.narc.lz/m4790_mdl.palettes.csv` | 8192 | 8 to 23 | 0xADD4 | 0x8000 |
| `monmodel/m4773.narc.lz/m4773_mdl.palettes.csv` | 6605 | 17 to 16 | 0xA4F2 | 0x739A |

```sh
ninja pac
python tools/check_yimd.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

**Verified.** Ninja rebuilt three NARCs and two PACs. Only three bytes
changed across the decompressed members. The linked loader passed the
edited words 0x6B10, 0x10F7 and 0x4650 to `GX_LoadTexPltt`. These cover
the first color, the first word of a second transfer and the last word
of a 13,212-byte palette. The replay checked all 1,221 transfers on each
of 19 links with the edited ROM. The first save matched the original in
melonDS. The rendered colors remain unverified. Restoring the three red
values and running `ninja pac-sha1` reproduced the ROM byte for byte.
Use `python tools/configure.py eur` to return to binary inputs.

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

### Material playback

**Verified.** The 90 `*_matanm.bin` files use YIMA with 0x9F670000 at
+4. The call at 0x02028616 in [ScriptObj3d_SetModel](../../src/main/script_obj3d.c)
enters 0x01FFAF54. It reads a u32 track count at +24 and a u32 table
offset at +28, always 32. The 288 entries have this layout.

| Offset | Type | Field |
| --- | --- | --- |
| +0 | u32 | Active, 1 for 213 entries and 0 for 75 |
| +4 | u32 | Frames, zero if inactive |
| +8 | u16 | `flag8`, 1 for 148 active tracks and 0 for the other 65 |
| +10 | u16 | 1 if active, otherwise 0 |
| +12 | u32 | File offset of a 104-byte block, present even for inactive entries |

The blocks follow the table in track order. Inactive blocks contain
zeros. Each active block holds 13 records of eight bytes each. A u16
sample count and u16 tick divisor precede a u32 file offset. The divisor
is always 1. Sample arrays follow all blocks in track and channel order,
each padded with zeros to four-byte alignment. Of the 2,769 arrays,
2,394 hold a single byte and 375 hold one byte per frame.

The model stores the animation at +0x90 and the state from 0x01FFB418
at +0x94. Each track gets 56 bytes of state. Control operations 0 and 1
at 0x01FFEEE8 reset and start playback. In the update at 0x01FFD9F4,
each channel wraps at count times divisor with looping enabled.
The signed ten-bit tick must reach the wrap threshold before overflow.
The draw path at 0x01FFC87C divides the tick by the divisor, reads one
byte and packs each RGB triple at bit positions 0, 5 and 10.

| Channels | Field | Destination in the tested draw path |
| --- | --- | --- |
| 0–2, 3–5 | Diffuse, ambient | 0x040004C0 low and high halves, bit 15 set |
| 6–8, 9–11 | Specular, emission | 0x040004C4 low and high halves |
| 12 | Alpha | 0x040004A4 bits 16–20 |

With Unicorn available, run the [linked check](../../tools/check_yima_material.py)
against the original or edited resources.

```sh
python tools/check_yima_material.py build/eur
python tools/check_yima_material.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The check uses one synthetic model, keeps zero-alpha draws and disables
color overrides and alpha scaling. It checks all three register writes
through the first wrap. The originals passed in 19 layouts (base, mod
and 17 shifts), with 70,209 stored samples and 552,435 channel checks
per layout. Synthetic lengths 1 and 511 passed on the base build.
The edited `e0022` from the rebuilt ROM passed in the same 19 layouts.
Its first frame writes 0x18A48C41, 0x316A2507 and 0x000D0000 respectively.
Substituting the adjacent channel for diffuse red, emission red or alpha
in three separate changes to shifted RAM failed at the corresponding write.

**Open.** The meaning of `flag8` and track offset +10, reverse playback,
material overrides and the visible result in game still need verification.

### Model animation playback

**Verified.** Both 0x0202858A and 0x02028C5E call 0x01FFACDC for
`*_mdlanm.bin`. It copies the word at +24, resolves three file offsets
at +32, +40 and +48, then reads the count at +52 and resolves the table
at +56. Across all 197 YICA files, each of the first three offsets is
preceded by a u32 count of four-byte elements. Their arrays begin at
byte 60 and run consecutively to the table.

All 6,088 table entries occupy 56 bytes each. A zero-based u16 node
index precedes nine u16 triples of step, length and start. Step is 1
and length is 1 or the duration at +24. At 0x01FFB500 each lookup uses
`start + (frame * step) % length`. The arrays contain 2,317,044 words
in total, including both shared sequences and constants inside sequences.

| Channels in XYZ order | File count and offset | Sampler output | Matrix helper |
| --- | --- | --- | --- |
| Scale | +28, +32 | s32 at +0x48 | 0x02002234 |
| Rotation | +36, +40 | low u16 at +0x54 | 0x02002274, 0x020022B0, 0x020022EC |
| Translation | +44, +48 | s32 at +0x5C | 0x02002250 |

With Unicorn available, run the [linked check](../../tools/check_yica.py).

```sh
python tools/check_yica.py build/eur --full
python tools/check_yica.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The test calls 0x01FFC288 with identity parent matrices, no child or
sibling and an empty draw list. It supplies the frame at model +0x84
shifted left six bits. It checks the nine samples and the resulting
4×3 matrix independently. The reference applies Z, Y and X rotations
in that order, then scales the rows. It shifts each product right by 12
before adding. The final row contains the translation.

The default checks frame zero, the midpoint, the last frame and the
first frame beyond the duration. These 219,168 channel samples agree
across the mod build and 17 shifted layouts. On the base build,
`--full` checks all 1,150,687 node matrices including wraparound,
for 10,356,183 channel samples. Three changes in base
RAM failed the check. Redirecting rotation X to Y changed the sample.
Reading translation Y for X or scale X for Y changed the matrix.

### Model node survey

**Verified.** In all 211 YIMD files, 0x01FFAAA8 reads the node count
and offset at +48 and +52. The 6,112 records of 104 bytes end at the
offset stored at +68. All 197 associated YICA node counts match.
The signed bytes at +0x41 and +0x42 drive child and sibling recursion
at 0x01FFC458 and 0x01FFC550, with −1 ending a branch. Starting at
node zero reaches every node exactly once. The byte at +0x40 agrees
with the parent index in each traversal, including −1 at the root.
The deepest hierarchy has 25 levels.

The [linked check](../../tools/check_yimd.py) requires Unicorn.

```sh
python tools/check_yimd.py build/eur
python tools/check_yimd.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The test calls the resource loader at 0x01FFAAA8 for all 211 models,
checks its allocation sizes and compares the node records copied by
0x01FFA950 byte for byte. It supplies one active view with identity
matrices and a single model. The initializer at 0x01FFE9B4 sets unit
scale and the draw callback 0x01FFD3CC at +0x54. Once the
[texture queue](#model-texture-uploads) drains, flags at +0x60 equal 5.
The test runs the dispatcher at 0x01FFE5E8 through the callback and
checks the [material requests](#model-draw-lists). With model +0x80 set to
zero, the dispatcher calls 0x01FFBFC4 at 0x01FFE904. It reads scale
from three signed words at node +0x48, rotation from three unsigned
halfwords at +0x54 and translation from three signed words at +0x5C.
The two bytes at +0x5A are zero throughout BYYP.

For the 197 models with a paired animation, the test attaches its handle
at +0x80. With bit 0 of +0x84 clear, the dispatcher leaves the matrices
unchanged and still calls the draw callback. With `(frame << 6) | 1`
at +0x84 it calls 0x01FFC288 at the root before drawing.
The observed visit order must match
the node links. A child inherits the current matrix. A sibling receives the
incoming parent matrix. Each node translates in parent space before
applying its rotations and scale. The reference shifts each product
right by 12 before adding it and stores each result as a signed 32-bit
word.

File +0x38 counts matrix slots. The offset at +0x3C points to one
32-bit node index per slot. There are 5,337 slots across the 211 models.
After visiting the children of a listed node, both paths call 0x02001DD0
with model +0x30, loaded from file +0x5C. A positive value shifts the
first nine matrix entries left by that many bits. The three translations
stay unchanged. The shift is positive in 134 models. For instance, the
first static entry of node 9 in m8917 wraps from 2260485373 to
−2034481923 before the five-bit shift gives −678912096.

All 6,112 static matrices and 24,352 animated matrices matched on
the base, mod and 17 shifted layouts. The animated samples cover
frame zero, the midpoint, the last frame and wraparound.
In separate base RAM tests on e0022, reading the parent byte for the
child or the child byte for the sibling changed the traversal. Reducing
the copy stride from 104 to 100 failed the node comparison. Reading
translation Y instead of X changed the static matrix of node 1.

The dispatcher check also rejected four independent changes in base
RAM on e0022. Skipping the branch at 0x01FFE8D8 updated an inactive
frame. Removing either matrix call at 0x01FFE8EC or 0x01FFE904 skipped
the expected visits. Changing the second callback argument at
0x01FFE910 from zero to one failed the draw check.

**Open.** The test attaches the loaded resource pointers and animation
handle directly. Shared resources, playback timing and drawing in game
still need verification.

## Model texture uploads

**Verified.** The [table reader](../../tools/yimd_texture.py) checks all
211 models. The count and offset at +0x48 and +0x4C locate 32-byte
texture records. The payloads follow the table in order, ending at the
palette table. The count and offset at +0x50 and +0x54 locate pairs of
32-bit file offsets and byte lengths. The palette payloads end exactly
at the display list table from +0x2C. Three models have both counts zero.

| Texture record | Field |
| --- | --- |
| +0x00 | 32-bit format, 1 through 6 in BYYP |
| +0x04, +0x06 | Width and height in pixels, 16 bits each |
| +0x08, +0x0C | Texture offset and length in bytes |
| +0x10, +0x14 | Auxiliary offset and length for format 5, otherwise both zero |
| +0x18 | Word copied to runtime +0x1C. A zero sets bit 29 in the texture register. |
| +0x1C | Preserved by the template. Meaning open. |

The [linked replay](../../tools/check_yimd_uploads.py) checks the resource
conversions at 0x01FFA978 and 0x01FFAA18 before initialization. Both
tables start with VRAM addresses of −1. Each model gets a fresh allocator
using the arguments from overlay 3 at 0x02194C74–0x02194C8C. The replay
calls 0x02000CF0 with 3, 0x10, 0x18000, 0x7000 and 0x4000. It intercepts
the two SDK bank calls. The game places format 5 textures from 0x7000,
other textures from 0x18000 and palettes from 0x4000 in this setup.

The initializer calls 0x02001834 for a non-null texture table. With
empty caches and both skip masks clear, 0x020014F4 queues 24-byte
records. The replay checks every record and calls 0x020019EC once per
request, then once more to verify an empty queue. Model +0x60 holds
the pending count in bits 25–29 and keeps bit 1 set until the last
request completes. Texture addresses appear at runtime record +0x18
and palette addresses at +8.

| Data | Source bytes | Load calls |
| --- | ---: | ---: |
| 407 texture payloads | 2,734,464 | 407 |
| 361 format 5 auxiliary tables | 1,311,504 | 361 |
| 397 palettes | 2,475,828 | 453 |

For these allocations, a format 5 auxiliary table goes to 0x20000
plus half the texture address. The 56 palettes larger than 0x4000
bytes each require two requests. For example, `m4790` sends 0x4000
bytes to 0x4000 and 0x2D90 to 0x8000. Palette lengths are multiples
of four. The 13,212 bytes in `m4773` rule out requiring eight.

On all 19 links, the replay checked the flush, begin, load and end
sequence for every request. It compared each source pointer, destination,
length and payload at `GX_LoadTex` or `GX_LoadTexPltt`. Twelve separate
RAM changes in `shift-shared` failed the checks, including changes to
the split threshold, auxiliary destination, counters and source bytes.

In a temporary copy of `effect/detail_base.narc.lz`, toggling bit 0
at offsets 0x360, 0x460 and 0x670 in `detail_base_mdl.bin` changed
the first texture, its auxiliary table and the first palette. The
rebuilt ROM passed the replay with those bytes at destinations 0x7000,
0x23800 and 0x4000. Its first save in melonDS matched the original.
Reversing the three edits and rebuilding restored the ROM byte for byte.

**Open.** These calls stop at the SDK boundary. Actual bank switching,
DMA completion, reuse between models and the rendered result need
separate tests.

## Model draw lists

**Verified.** The count at file +0x40 gives the number of 32-bit words
starting at the offset stored at +0x44. The table ends at the offset
stored at +0x4C. The loader calls 0x01FFAA80 to narrow each word to a
byte at model +0x14. All original values fit in a signed byte.

| Node offset | Type | Use in 0x01FFD3CC |
| --- | --- | --- |
| +0x43 | s8 | Initial visibility, before masks and visibility animation |
| +0x44 | s16 | Number of material and display list pairs |
| +0x46 | s16 | Starting index in words on disk or bytes after conversion |

Across all 211 models the ranges cover 2,813 pairs exactly once.
The first index selects one of the 88-byte material records counted
at file +0x20. The second selects an eight-byte runtime display list
entry at model +4. In each file the second indices are a permutation
of zero through the count at +0x28 minus one.

The linked check runs the draw callback in child-before-sibling order
with visibility overrides disabled. It checks each node and material
index at 0x01FFC69C. Of 6,112 nodes, 72 start hidden. One pass over all
models requests 2,798 materials and skips the 15 pairs on hidden nodes.
The test calls the linked material routine directly for each record and
also executes it inside the draw callback. It disables automatic polygon
IDs at model +0x7C and uses three conditions.

| Condition | Result on original files |
| --- | --- |
| Static, flags 5 | Alpha zero rejects 352 requests. The remaining 2,446 lists issue 49,726 FIFO requests. |
| Static, bit 5 also set at +0x60 | Force alpha zero and accept all 2,798 visible lists. |
| Animation attached, material mask at +0x70 cleared | Reject every request before submitting geometry. |

After the [linked uploads](#model-texture-uploads), the test predicts
the five register values from the expected allocations for each accepted
record in both static conditions. Rejected calls must leave all five unchanged.

| Register | Checked fields |
| --- | --- |
| 0x040004A4 | Light bits, face mask at bit 6 and alpha at bit 16 |
| 0x040004A8 | Texture address in eight-byte units, repeat and flip bits, dimensions, format, color-zero flag and coordinate mode |
| 0x040004AC | Palette address in eight-byte units for format 2, otherwise 16-byte units |
| 0x040004C0 | RGB555 diffuse with bit 15 set and ambient in the upper half |
| 0x040004C4 | RGB555 specular and emission. Textured records with no lights use 0x7FFF for emission. |

Separate RAM tests in `shift-shared` detected injected faults in mask and
alpha handling, ambient packing and both color registers. With all four
lights enabled on `detail_base`, replacing the OR at 0x01FFC79C with a
no-op dropped bit 3 and failed the polygon register check.
Forcing zero visibility at 0x01FFD400 or skipping the material call at 0x01FFD4A4
failed the e0022 check in separate base RAM tests.

File +0x2C points to the display list table. Each entry holds a file
offset and byte length, both 32-bit and word-aligned. The 2,813 lists
occupy 10,177,676 bytes. Within each model they follow the table
consecutively through EOF. The empty table of `e0025_yure` starts at
EOF. The loader calls 0x01FFA8E4 to add the file base to each offset.
The test checks every resulting pointer and size, including hidden lists.

When the material call succeeds, 0x01FFD4C4 reads the
second index. With the optional model +0x280 table absent and bit 30
of +0x7C clear, the callback takes one of two paths.

| Matrix slots | Models | Visible lists | Submission |
| --- | ---: | ---: | --- |
| Up to 31 | 141 | 1,284 | 0x01FFD588 sends the entire list. |
| More than 31 | 70 | 1,514 | 0x01FFD664 sends spans between matrix commands. |

In the second path model +0x10 points to 96 bytes per slot.
The walker uses the [overlay 49 word counts](../dsd_fixes.md#10-overlays-47-and-49)
to step over command parameters. Opcode 0x14 selects a slot.
Two calls to `G3_LoadMtx43` receive the second 48 bytes in mode 2
and the first 48 bytes in mode 1. The test checks these addresses
and modes in sequence with the remaining spans. A separate scan with
`yimd.commands` walked all 1,153,673 commands, including the hidden
lists. All 66,156 instances of 0x14 referenced slots within the model.

The linked sender at 0x01FF9BEC divides each span into chunks of
at most 472 bytes. The test intercepts 0x01FF9B54 and checks channel 3,
source, FIFO address 0x04000400, control bits and word count.
The forced zero alpha pass issued 51,377 requests on each of the 19 links.
Both [visibility edits](#edit-initial-node-visibility) also produced
the same per-model counts across those links. Seven
separate changes in `shift-shared` RAM failed the replay, covering
pointer rebasing, the shift source, chunk limit, FIFO address,
matrix selection, matrix mode and span length.

**Open.** The editor preserves the command bytes and index pairs.
Material animation overrides and the rendered result remain unverified.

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
