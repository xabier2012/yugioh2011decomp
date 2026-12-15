# Nitro 3D models and animations

The [3D resource tool](../../tools/nsb.py) handles the 2,075 compressed
`.lznsb*` members stored directly in eight BYYP PAC archives. The
container and its single-entry dictionary can be rebuilt from a name
and separate binary sections. The 2,532 embedded textures can be edited
as [indexed PNGs](#edit-indexed-textures), [4×4 blocks](#edit-4x4-model-textures)
or [direct-color PNGs](#edit-direct-color-textures). Models with palettes
also support [color edits in CSV](#edit-model-colors). All 1,009 models
support [material color and alpha edits](#edit-materials). In 122 models
you can also [edit texture transforms](#edit-texture-transforms).
The [geometry editor](#edit-vertex-colors-and-texture-coordinates) covers
vertex colors and texture coordinates in 728 models. All 1,009 models
support [vertex position edits](#edit-vertex-positions), and 762 have
[editable normals](#edit-normals). You can also [edit the local translations
of scene nodes](#edit-node-translations) in 622 models,
[node rotations](#edit-node-rotations) in 191 models and
[node scales](#edit-node-scales) in 58 models. All models support
[static visibility edits](#edit-static-visibility).
You can [preview the edited shapes
in OBJ format](#preview-a-mesh), [include materials and textures](#preview-materials-and-textures)
or [assemble the static scene](#preview-the-static-scene).
You can [edit and preview visibility frames](#edit-visibility-animations)
and [edit texture and palette keys](#edit-texture-patterns) for
[single-frame previews](#preview-a-texture-pattern-frame).
You can also [edit animated material colors and alpha](#edit-material-animations)
and [preview the result](#preview-a-material-frame).
You can [edit animated texture transforms](#edit-animated-texture-transforms)
and [preview the resulting UVs](#preview-a-texture-transform-frame).
[Joint translations](#edit-joint-translations) are editable in 986
animations and [joint scales](#edit-joint-scales) in 58. You can also
[edit rotation matrices](#edit-joint-rotation-matrices) in 847 animations
and [reassign rotation keys](#edit-joint-rotation-keys) in 819 of them.

## Edit a resource

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Export once to a new directory and check the unedited build.

```sh
python tools/nsb.py export extract/eur_pac/Data_arc_pac extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

Open a member directory under `extract/eur_pac/nsb/RPG3D/`. Each directory
keeps the original member name, including the compression suffix.

* `name.txt` contains the internal resource name. Use one line of 1–16
  printable ASCII characters. A UTF-8 BOM and one final line ending are
  optional. This field is separate from the filename and the paths in
  [RPG scripts](rpg_ws.md#edit-resource-paths).
* The primary binary, such as `MDL0.bin`, starts at the dictionary's
  entry offset. It excludes the block header and dictionary.
* `TEX0.bin`, when present, contains the entire second block, including
  its tag and size. Keep it with the matching model.
* Optional `palette.csv` supplies the colors for that block.
* Optional `textures.csv` identifies the indexed PNGs for that model.
* Optional `blocks.csv` identifies the 4×4 PNG and CSV pairs.
* Optional `direct.csv` identifies the direct-color RGBA PNGs.
* Optional `materials.csv` supplies lighting colors and polygon alpha.
* Optional `transforms.csv` supplies stored texture scales, rotations and translations.
* Optional `translations.csv` supplies local positions of scene nodes.
* Optional `rotations.csv` supplies local rotation matrices of scene nodes.
* Optional `scales.csv` supplies local scale factors and their stored inverses.
* Optional `visibility.csv` selects which groups of shapes are visible by default.
* Optional `visibility_frames.csv` in a `.lznsbva` directory supplies animated visibility.
* Optional `patterns.csv` in a `.lznsbtp` directory supplies texture and palette keys.
* Optional `material_keys.csv` in a `.lznsbma` directory supplies animated colors and alpha.
* Optional `transform_keys.csv` in a `.lznsbta` directory supplies animated texture transforms.
* Optional `joint_translations.csv` in a `.lznsbca` directory supplies joint translations.
* Optional `joint_scales.csv` in a `.lznsbca` directory supplies scales and inverses.
* Optional `joint_rotation_keys.csv` in a `.lznsbca` directory selects stored rotations.
* Optional `joint_rotation_matrices.csv` edits the records selected by those keys.
* Optional `vertex_colors.csv` and `texcoords.csv` supply shape display list parameters.
* Optional `vertices.csv` supplies the stored components of each vertex.
* Optional `normals.csv` supplies the normal vectors used for lighting.

Run `ninja pac` after editing. Ninja tracks the files inside each directory
and rebuilds the affected archives. To work on a subset, pass a directory
with only the selected members and the same archive subdirectories to
`--nsb`. Rerun configure when adding or removing member directories.
A single member cannot also have a `--lz` override.

The writer uses the original archive to check which blocks belong to
each resource. It recomputes block sizes and offsets, so a replacement
record may have a different size. The tool checks the outer layout,
the model's leading offsets and the animation record signature. It
does not check references inside the records or compatibility between
models, textures and animations. Changing an internal name can affect
lookups. Test such edits in the game.

## Edit materials

After splitting the models, export the material tables once. The command
also accepts one model directory. It reads the current `MDL0.bin`, even
for models without textures, and refuses to replace existing tables.

```sh
python tools/nsb.py materials extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `materials.csv`, keep one row per material. The rows can be reordered.
Keep `index`, `name` and `source` unchanged. The last of these records the
four original RGB555 values and the original alpha in hexadecimal, so the
build detects conflicting edits in the binary. Unrelated bits are preserved.

Edit the decimal red, green and blue channels of `diffuse`, `ambient`,
`specular` and `emission` in the range 0–31. The `alpha` column also
accepts 0–31. For example, set `diffuse_r` to 31, `diffuse_g` and
`diffuse_b` to 0 and `alpha` to 31 for full red diffuse lighting and
maximum polygon alpha. Lighting, textures, animation and game code
can affect the final appearance. An alpha of zero skips the normal
material submission path described below.

Run `ninja pac` after edits. To return to the binary values, move the
model's `materials.csv` aside and rerun configure.

## Edit texture transforms

Export the stored transforms from the split models or a single model
directory. This skips models without stored pairs and refuses to
overwrite existing tables. The material color export is independent.

```sh
python tools/nsb.py transforms extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `transforms.csv`, keep each exported row once, in any order. Keep
`index`, `name` and `source` unchanged. The source combines the low flag
nibble and the original bytes at 0x2C in hex to detect conflicting binary
edits. Leave empty fields empty. The writer preserves the record size.

* `scale_s` and `scale_t` are multipliers. Use 1 for unit scale.
* `sin` and `cos` store the two rotation coefficients directly. For a
  quarter turn enter 1 and 0, respectively. The writer does not normalize them.
* `translate_s` and `translate_t` are fractions of the texture width and
  height. For example, 0.25 represents a quarter of that dimension.

Use plain decimal numbers with a period for the decimal point. The writer
rounds to the nearest multiple of 1/4096, with ties to even. Rounded values
must be at least −8 and below 8 for rotation, or at least −524288 and
below 524288 for the other fields. Run `ninja pac` after editing. Move
`transforms.csv` aside and rerun configure to use the binary values again.

## Edit node translations

Export the stored node positions from a split model or the whole tree.
The command skips models without stored translations and refuses to
overwrite existing tables.

```sh
python tools/nsb.py translations extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `translations.csv`, edit `x`, `y` and `z` in the node's local frame.
For example, increasing `y` from 1 to 1.5 adds half a unit along that
axis before parent transforms. Decimal values round to the nearest
multiple of 1/4096, with ties to even. The rounded range is −524288
through 524287.999755859375.

Keep each row once, in any order. Keep `index`, `name` and `source`
unchanged. Indices can have gaps because nodes with implicit zero
translation have no row. The source is the original 12 bytes in hex.
The build detects conflicting edits to these bytes in `MDL0.bin`.

Run `ninja pac` after edits. To use the binary values again, move the
CSV aside and rerun configure. Use [the scene preview](#preview-the-static-scene)
to inspect placement. Check it in the game too, where animation
can also override the stored values.

## Edit node rotations

Export the stored rotation matrices from one split model or the whole
tree. Nodes with implicit identity rotation have no row. The command
skips models without stored rotations and refuses to replace a CSV.

```sh
python tools/nsb.py rotations extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `rotations.csv`, keep each row once, in any order. Keep `index`,
`name`, `source` and `layout` unchanged. The source records the original
rotation bytes in hex, prefixed by the relevant flags for compact
rotations. Edits to `translations.csv` can coexist with these changes.

Edit `m00` through `m22` in row order. The first digit selects the row
and the second selects the column. A `full` layout stores all nine
coefficients. In a compact layout such as `m00/-B/A`, keep the pivot
(`m00` here) at its original +1 or −1. The rest of its row and column
must remain zero. Read the other four cells in row order. The first two
are A and B. The last two must match the signed expressions in the layout.
For example, with a positive pivot and `m00/-B/A`, set A to 0 and B to 1
for this quarter turn.

```text
 1   0   0
 0   0   1
 0  -1   0
```

Stored values round to the nearest multiple of 1/4096, with ties to
even, and must fit −8 through 7.999755859375. Derived cells can reach
+8 by negation. The writer checks compact constraints after rounding.
It preserves the layout and does not normalize the matrix. Use
`ninja pac` after edits. The [scene preview](#preview-the-static-scene)
includes the edited rotations. In-game rendering remains unverified.

## Edit node scales

Export the stored scale factors from one split model or the whole tree.
This skips nodes with implicit unit scale and refuses to replace an
existing table.

```sh
python tools/nsb.py scales extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `scales.csv`, keep each row once, in any order. Keep `index`, `name`
and `source` unchanged. The source contains the original 24 bytes in
hex. You can edit translations and rotations independently.

* `x`, `y` and `z` multiply the corresponding local axes. Use 1 for
  unit scale.
* `inverse_x`, `inverse_y` and `inverse_z` are independent stored values.
  Leave the exported numbers intact to preserve them exactly. To recalculate
  an inverse from its scale on every build, enter `auto` in that cell.
  For example, set `x` to 2 and `inverse_x` to `auto` to store 2 and 0.5.

Decimals round to the nearest multiple of 1/4096, with ties to even.
The rounded range is −524288 through 524287.999755859375. The `auto`
option takes the reciprocal after rounding the scale and rounds the
result again. A scale that rounds to zero gets a zero inverse. Using
`auto` on unedited data can change [the original inverse](#node-scale-encoding).

Run `ninja pac` after edits. Use [the scene preview](#preview-the-static-scene)
to inspect the effect of the scale factors on the model.
In-game rendering remains unverified.

## Edit static visibility

Export the visibility commands from a split model or the entire tree.
This reads the current `MDL0.bin` and refuses to replace existing tables.

```sh
python tools/nsb.py visibility extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `visibility.csv`, set `visible` to 1 to show the listed shapes or
0 to hide them. Keep one row per command, in any order. Keep the other
columns unchanged.

* `offset` is the decimal byte offset from the start of the scene
  command stream. A node can occur in more than one command.
* `node` and `name` identify the node used for the visibility lookup.
* `shapes` lists the affected shape indices in draw order, separated
  by spaces. One flag controls the entire group.
* `source` is the original low bit. The build rejects stale rows and
  preserves all other bits.

Run `ninja pac` after edits. To use the binary flags again, move the
CSV aside and rerun configure. Use [the scene preview](#preview-the-static-scene)
with `--visible-only` to inspect the result. Animation or game code can
override these defaults at runtime.

## Edit visibility animations

Export the visibility frames from a split `.lznsbva` animation or the
entire tree. The command reads `VIS0.bin` and refuses to replace existing
tables. The five BYYP animations are in `RPG3D_TI`.

```sh
python tools/nsb.py visibility-frames extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `visibility_frames.csv`, set a node column to 1 to show its shapes
or 0 to hide them for that frame. For example, `node_3` controls every
group with `node` equal to 3 in the model's [static visibility table](#edit-static-visibility).
Keep one row per frame in any order. Keep the zero-based `frame` and
the original hexadecimal mask in `source` unchanged. The build checks
each mask against the binary and preserves the padding bits.

Run `ninja pac` after edits. To use the binary frames again, move the
CSV aside and rerun configure.

### Preview a visibility frame

Pass the split model directory first and its companion animation
directory after `--visibility-animation`. For example, to inspect
frame 30 of the title logo, run

```sh
python tools/nsb.py preview-textured extract/eur_pac/nsb/RPG3D_TI/title_logo01.lznsbmd build/logo30 --apply-scene --visibility-animation extract/eur_pac/nsb/RPG3D_TI/title_logo01.lznsbva --frame 30
```

The preview uses frame 0 by default. It checks the frame range and
requires equal node counts. Choose a pair with the same node order.
The five original animations each have a model with the same filename
stem and matching node count. The selected frame overrides static
visibility, including when `--visible-only` is present. Every shape group
for a given node uses the same bit. The OBJ shows a single snapshot
with static geometry. You can also select a [texture pattern](#preview-a-texture-pattern-frame).

## Edit texture patterns

Each track switches a material's texture and palette at specific frames.
Export one split `.lznsbtp` directory or the entire tree. The exporter
reads `PAT0.bin` and refuses to overwrite existing tables.

```sh
python tools/nsb.py patterns extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `patterns.csv`, keep one row per key. Leave `track`, `material`, `key`
and `source_sha256` unchanged. The digest identifies the original binary.
Rows can appear in any order.

* Set `frame` to the first frame that uses this pair. In key order, each
  track must start at zero and advance strictly within the range below.
  The last key stays active through the end of the animation.
* Choose `texture` and `palette` by their exact names in the original
  table for this animation. Copying both values from the same row
  keeps the original color mapping. The tool checks the names but
  cannot guarantee that a new combination will display correctly.

| Archive | Animation stem | Frame range |
| --- | --- | --- |
| RACE | `race_ef07` | 0–16 |
| RACE | `race_ef10` | 0–29 |
| RACE | `race_gim23_1` | 0–15 |
| RACE | `race_gim23_2` | 0–25 |
| RACE | `race_gim23_3` | 0–5 |
| RACE | `race_gim24`, `race_gim25` | 0–6 |
| RPG3D_MAP_ANIM | `dm_lan03_i8_ef` | 0–21 |
| RPG3D_TI | `title_main01` | 0–7 |

For example, in `RACE/race_ef07.lznsbtp/patterns.csv`, change the
frame of key 1 from 2 to 3 to hold the first image for one more frame.
Run `ninja pac` to rebuild. To revert to binary keys, move the CSV aside
and rerun configure.

### Preview a texture pattern frame

Use the model directory as the first argument and pass the animation
directory to `--pattern-animation`. To inspect the timing change above,
compare frame 2 before and after the edit, using a fresh output directory
for each preview.

```sh
python tools/nsb.py preview-textured extract/eur_pac/nsb/RACE/race_ef07.lznsbmd build/ef07-frame2 --apply-scene --pattern-animation extract/eur_pac/nsb/RACE/race_ef07.lznsbtp --frame 2
```

Open `model.obj` with its MTL and PNG files. The preview reads the
current `patterns.csv` if present and applies the last key at or before
the selected frame to each animated material. Other materials keep
their static bindings. The default frame is zero. If you also supply
`--visibility-animation`, the frame must be valid for both animations.

* For RACE, choose the model with the same stem. All three
  `race_gim23_*` animations use `race_gim23.lznsbmd`.
* For `dm_lan03_i8_ef`, choose the model from `RPG3D_MAP` and the
  animation from `RPG3D_MAP_ANIM`.
* `title_main01` remains editable. Its material and four texture names
  are absent from the split models, so the preview cannot bind it.

The preview resolves texture and palette names independently. It
rejects missing bindings and incompatible palette addressing, including
switching between four-color palettes and larger palettes without
changing the texture format. If the image size changes, the new size
also applies to UV normalization and `--apply-transforms`.

## Edit material animations

Export one split `.lznsbma` directory or the entire tree. This reads
`MAT0.bin` in each animation and refuses to replace existing tables.
Check the unedited build before changing any values.

```sh
python tools/nsb.py material-keys extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `material_keys.csv`, keep the first four columns unchanged. Together
they identify the material, channel, sample and source binary. Keep
every row exactly once, in any order.

| Channel | Editable cells | Values |
| --- | --- | --- |
| `diffuse`, `ambient`, `specular`, `emission` | `r`, `g`, `b` | 0–31 per component |
| `alpha` | `alpha` | 0–31 |

Leave unused cells blank. A `constant` in the frame column applies to
the whole animation. Numbered frames start at zero. Most tracks store
one alpha value per frame. In `race_ef10` and `emp01_cir`, the game
interpolates between samples four frames apart, then reads each
remaining frame directly. Edit the existing endpoints to change the fade.

For example, in `RACE/race_ef10.lznsbma/material_keys.csv`, set the
alpha of `race_ef10_m1` at frame 20 to 10. Frame 16 has alpha 30, so
the value at frame 18 becomes 20. This also affects frames 21–23 on
the way to the next sample. Run `ninja pac` after edits. To use the
binary again, move the CSV aside and rerun configure.

### Preview a material frame

Pass the split model first and its `.lznsbma` directory after
`--material-animation`. For example, to inspect the fade above together
with the texture switches in the same effect, run

```sh
python tools/nsb.py preview-textured extract/eur_pac/nsb/RACE/race_ef10.lznsbmd build/ef10-frame18 --apply-scene --material-animation extract/eur_pac/nsb/RACE/race_ef10.lznsbma --pattern-animation extract/eur_pac/nsb/RACE/race_ef10.lznsbtp --frame 18
```

Open `model.obj` with its MTL and PNG files. The preview reads the
current `material_keys.csv` if present. In `model.mtl`, the edited
`race_ef10_m1` material above has opacity `d` equal to 20/31. The
viewer controls how it blends the material with the texture.

The preview matches tracks to materials by exact name. Each track
overrides the four colors and alpha of its material. Other materials
keep their [static values](#edit-materials). A missing name stops the
export. Shared material names can match multiple models, so choose
the corresponding asset and language variant.

* For RACE and RPG3D_TI, look in the same archive as the animation.
  For RPG3D_MAP_ANIM, look in RPG3D_MAP.
* Use the same filename stem where available. For `rdev02_ani` and
  `title_op01`, select a localized model such as `rdev02_ani_en` or
  `title_op01_en`.

You can omit `--pattern-animation` or add
[`--visibility-animation`](#preview-a-visibility-frame). The same
zero-based `--frame` applies to every selected animation and defaults
to 0. The frame must be in range for each one.

## Edit animated texture transforms

Export one split `.lznsbta` directory or the entire tree. The command
reads `SRT0.bin` and refuses to overwrite existing tables. Check the
unedited build before changing any values.

```sh
python tools/nsb.py transform-keys extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `transform_keys.csv`, keep the first five columns unchanged. They
identify the material, channel, frame, component width and source
binary. Keep each row once, in any order. Leave unused cells blank.

| Channel | Editable cells | Meaning |
| --- | --- | --- |
| `scale_s`, `scale_t` | `value` | Scale along one texture axis, with 1 for unit scale |
| `rotation` | `sin`, `cos` | Rotation coefficients, with 0 and 1 for no rotation |
| `translate_s`, `translate_t` | `value` | Translation in fractions of the texture width or height |

Use plain decimals with a period. Values round to multiples of 1/4096,
with ties to even. Rounded 16-bit components must be at least −8 and
below 8. The 32-bit range starts at −524288 and ends just below 524288.
The writer stores the two rotation coefficients as supplied.

A `constant` applies to the whole track. Numbered frames start at zero.
Some translation curves store a sample every two or four frames.
The game interpolates between those samples and reads the remaining
frames after the last interval individually. Edit the existing samples
to change the motion. The writer preserves the timing and storage width.

For example, in `RACE/dwp_fa02.lznsbta/transform_keys.csv`, change
the `scale_s` value for `lambert43` from 1 to 2 to double the S scale
throughout the animation. Run `ninja pac` after edits. To use the binary
again, move the CSV aside and rerun configure.

### Preview a texture transform frame

Pass the split model first and its `.lznsbta` directory after
`--transform-animation`. For example, export frame 1 before and after
the scale edit above, choosing a new output directory each time.

```sh
python tools/nsb.py preview-textured extract/eur_pac/nsb/RACE/dwp_fa02.lznsbmd build/fa02-frame1 --apply-scene --transform-animation extract/eur_pac/nsb/RACE/dwp_fa02.lznsbta --frame 1
```

The preview reads `transform_keys.csv` if present and writes the
transformed UVs to the `vt` lines in `model.obj`. Open the OBJ with
its MTL and PNG files. Texture wrapping depends on the viewer.

* Each track replaces the named material's scale, rotation and translation.
  The option implies `--apply-transforms`, so other materials retain
  their [static transforms](#edit-texture-transforms).
* You can also pass `--pattern-animation`, `--material-animation` and
  `--visibility-animation`. All selected animations use the same
  zero-based frame, which defaults to 0 and must be valid for each one.
  A texture switch also updates the dimensions used by the UV matrix.
* Choose a model with a textured material for every track. Of the 49
  animations, 46 have at least one match among the split models.
  `dwp_fs01`, `race_gim09` and `duel_bg01` remain editable, but their
  material names are absent from those models. The preview rejects
  missing bindings.

## Edit joint translations

Export one split `.lznsbca` directory or the entire tree. The command
reads `JNT0.bin`, skips the six animations without stored translations
and refuses to overwrite existing tables. Check the unedited build first.

```sh
python tools/nsb.py joint-translations extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `joint_translations.csv`, edit only `value`. Keep each row once,
in any order. The other columns describe where the value applies.

* `targets` lists the zero-based node index and local axis. A vertical
  bar joins targets that share one array. For example, changing a
  sample for `1.y|4.y` in `RACE/race_gim19.lznsbca` moves both nodes
  along their local Y axes. Keep the targets together.
* `frame` is either `constant` for the whole animation or the zero-based
  frame of a stored sample. The game interpolates gaps of two or four
  frames. Edit the existing endpoints to change the motion.
* `bits` gives the signed storage width. Use plain decimal numbers with
  a period. After rounding to the nearest multiple of 1/4096, ties to
  even, values must lie in [−8, 8) for 16 bits or [−524288, 524288)
  for 32 bits.
* `source_sha256` identifies the original animation payload. Changing
  the binary invalidates its table.

For example, set the constant `0.x` in
`D_race_result/r_result_bg01.lznsbca/joint_translations.csv` from 0 to
1 to shift node 0 by one local unit along X. Run `ninja pac` after
edits. To use the binary again, move the CSV aside and rerun configure.
The [static scene preview](#preview-the-static-scene) uses the model's
own node transforms. It does not evaluate joint animations.

## Edit joint scales

Export the 58 animations with stored scale pairs. Existing CSV files
are protected against overwrites. Run configure again after adding or
removing a table so Ninja tracks the correct inputs.

```sh
python tools/nsb.py joint-scales extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `joint_scales.csv`, edit `scale` and `inverse` independently. The
game stores both numbers. Of the 17,467 pairs, 3,105 are zero in both
columns. Another 452 have a nonzero scale whose reciprocal rounded to
the nearest 1/4096 differs from the stored inverse. The builder keeps
each value as supplied, using the same signed ranges, rounding and row
identifiers as [joint translations](#edit-joint-translations).

For example, open `RACE/race_ef01.lznsbca/joint_scales.csv`. The two
rows target `1.x|1.y|1.z|2.x|2.y|2.z`. Set the frame 4 pair to `2`
and `0.5` to double the scale on all three axes of both nodes at that
frame. Leave frame 0 at `1` and `1`. Run `ninja pac` to build the edit.
You can edit both CSVs in the 55 animations that also store translations.
Both tables must refer to the same unchanged `JNT0.bin`.

## Edit joint rotation keys

Each rotation key selects a record in one of two tables inside the
animation. You can reuse any rotation from the same animation, including
one used by another node. Export the keys once after splitting the files.
The command skips animations without rotation keys and protects existing
CSVs against overwrites.

```sh
python tools/nsb.py joint-rotation-keys extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `joint_rotation_keys.csv`, copy **both** `bank` and `index` from the
rotation you want. The bank is `matrix` or `pivot`. The index is a
zero-based decimal integer within that bank. The same index in the
other bank selects a different record. Keep the remaining columns and
include every row once, in any order.

For example, in `RPG3D/ma05a.lznsbca`, change the constant for `4.r`
from `matrix,0` to `pivot,0` to give node 4 the local rotation of node 5.
Run `ninja pac` to rebuild. Changing one key leaves the referenced record
intact. If `targets` lists several nodes separated by `|`, those nodes
share the key and all receive the change.

As with [translations](#edit-joint-translations), a numeric `frame`
identifies a stored sample. A `constant` applies for the whole animation.
All four joint CSVs can be edited together against the same original
`JNT0.bin`. Of the 847 files with rotation keys, 28 have just one
rotation record and no alternative to select. You can still edit that
record in the matrix CSV.

## Edit joint rotation matrices

After splitting the animations, export the records once. The command
skips the 145 animations without stored rotations and refuses to overwrite
existing tables. It also accepts a single animation directory.

```sh
python tools/nsb.py joint-rotation-matrices extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `joint_rotation_matrices.csv`, find the `bank` and `index` from the
[rotation key](#edit-joint-rotation-keys). Every key that selects this
record receives the change. Keep those two columns and `source_sha256`
intact and include each record once, even if it is unused. Values are
decimal multiples of 1/4096. Import rounds to the nearest step, ties
to even. Use a period for the decimal point.

| Bank | Layout | Cells to fill |
| --- | --- | --- |
| `matrix` | `rows` | Enter `m00` through `m12` in row order. Each value must fit −1 through 0.999755859375. Leave `m20`, `m21` and `m22` empty. |
| `pivot` | For example `m00/-B/A` | Fill all nine cells. The named pivot is +1 or −1. Other cells in its row and column must be zero. Read the remaining four cells in row order as A, B and their two signed copies specified by the layout. |

For example, in `RPG3D/ma05a.lznsbca`, node 5 uses `pivot,0`.
Keep its layout `m00/-B/A` and set the nine values to
`1,0,0,0,1,0,0,0,1` for the identity rotation. Node 4 uses `matrix,0`.
Try `0,-1,0,0,0,-1` in the first two rows. Run `ninja pac` after
editing. The importer checks representability and pivot symmetry but
does not normalize the rows or check that they are orthogonal.

To compare the stored components in a rebuilt ROM with the original
ARM9 reader, install Unicorn (tested with `unicorn==2.1.4`) and run
the following from the repository root after building the matching ROM.

```sh
python tools/check_joint_rotations.py build/eur/pac/yugioh2011_eur.nds
```

## Edit vertex colors and texture coordinates

After splitting the models, export the two tables once. The command also
accepts one model directory. It only creates a table when the corresponding
commands are present and refuses to overwrite existing files.

```sh
python tools/nsb.py geometry extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

Each row edits one command. A command can affect several vertices before
another command changes the same setting. Keep each row once, in any
order. Preserve `shape` (zero-based index), `name`, `offset` (byte offset
of the parameter within that shape's display list) and `source` (original
32-bit word in hex). These columns let the writer detect conflicting edits
in `MDL0.bin`.

* In `vertex_colors.csv`, set `r`, `g` and `b` to integers from 0 to 31.
  For example, 31, 0, 0 sets the vertex color to red. Lighting and the
  material can affect the final color.
* In `texcoords.csv`, set `s` and `t` in texels before texture transforms.
  For example, adding 0.5 to S moves the sampling point half a texel along
  that axis. Use plain decimals. Values round to the nearest 1/16, with
  ties to even. The rounded range is −2048 through 2047.9375.

Run `ninja pac` after edits. To use the binary values again, move either
table aside and rerun configure. The other table still applies.

## Edit vertex positions

Export the positions from one split model or the whole tree. This step
is independent of the color and texture coordinate tables and refuses
to overwrite an existing `vertices.csv`.

```sh
python tools/nsb.py vertices extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `vertices.csv`, keep one row per command. Leave `shape`, `name`,
`offset`, `source` and `command` unchanged. The source contains the
original parameter word in hex, or both words separated by a dash for
`XYZ16`. You can reorder rows. The game processes vertices in the original
display list order, which you can recover by sorting numerically by shape
and then by offset.

Edit `x`, `y` and `z` in local coordinates before matrix transforms.
Use plain decimals. Values round to the nearest step, with ties to even.
The limits below apply after rounding.

| Command | Meaning | Step | Inclusive range |
| --- | --- | --- | --- |
| XYZ16 | All three coordinates | 1/4096 | −8 to 7.999755859375 |
| XYZ10 | All three coordinates | 1/64 | −8 to 7.984375 |
| XY, XZ, YZ | Two coordinates, third inherited | 1/4096 | −8 to 7.999755859375 |
| DELTA | Change from the previous vertex on each axis | 1/4096 | −0.125 to 0.124755859375 |

Leave inherited fields empty. For example, an `XY` row with X = 1 and
Y = 2 keeps the previous Z. A following `DELTA` row with 0.0625, 0, 0
puts the next vertex at X = 1.0625 with the same Y and Z. Changing an
earlier vertex can therefore move later vertices. The writer checks
stored components only. It does not recompute bounds, normals or
accumulated positions.

Run `ninja pac` after edits. To use the binary positions again, move
the table aside and rerun configure.

## Edit normals

Export the normal vectors from one split model or the whole tree.
This skips models without normal commands and refuses to overwrite
an existing `normals.csv`. The other geometry tables are independent.

```sh
python tools/nsb.py normals extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In `normals.csv`, edit `x`, `y` and `z` to change the direction used
for lighting. One command can affect several vertices. Keep each row
once, in any order. Preserve `shape`, `name`, `offset` and `source`.
The offset identifies the parameter within the shape's display list.
The source is its original 32-bit value in hex.

Enter plain decimal components. They round to the nearest 1/512 with
ties to even. Rounded components must be between −1 and 0.998046875
inclusive. For example, use 0, 0, −1 for a normal pointing along
negative Z. The writer preserves the supplied magnitude, including
zero, subject to component rounding. Moving a vertex does not update
the normal automatically.

Run `ninja pac` after edits. To use the binary normals again, move
the table aside and rerun configure.

## Preview a mesh

Run the following on one split model, replacing the example directory
with your own. Choose a new output filename each time.

```sh
python tools/nsb.py preview-obj edits/model.lznsbmd build/preview.obj
```

Open the Wavefront OBJ file in a 3D viewer. Each shape appears as a
separate object with its zero-based index and a sanitized name. To
compare edits, change `vertices.csv` or `normals.csv` and export again.
The [preview tool](../../tools/mesh.py) reads `MDL0.bin`, applies the
geometry tables in memory and checks the vertex and face counts. It
refuses an accumulated coordinate outside the signed 16-bit range.
You can inspect the mesh without rebuilding the ROM. OBJ files are
for inspection only. The build still reads the split model and CSVs.

The preview shows untextured triangles and quads in local coordinates.
It omits colors, UVs, scene transforms and animation. Parts may overlap
or appear displaced. For the 144 models with additional matrix commands
inside their display lists, the tool also warns in the terminal and
the OBJ header. If any corner of a face lacks a nonzero normal, the
preview leaves that face's normals to the viewer.

## Preview materials and textures

Choose a split model directory and a new output directory. The preview
uses the same model, material, geometry, palette and texture edits as
the ROM build. It works with models that have no texture block too.

```sh
python tools/nsb.py preview-textured edits/model.lznsbmd build/preview
```

Open `build/preview/model.obj` with material loading enabled. Keep
`model.mtl` and the numbered RGBA PNGs in the same directory as the OBJ.
Each shape selects its material by index. Static materials that use
the same texture share one PNG. Animated bindings add the palette's
first color index to the filename so one texture can appear in multiple
colors. The preview writes only the selected images and leaves the
split files untouched.

The MTL maps diffuse, ambient, specular and emission colors to `Kd`, `Ka`,
`Ks` and `Ke`. Polygon alpha becomes `d` and the diffuse image becomes
`map_Kd`. The texture coordinates use U = S / width and V = 1 − T / height,
where S and T are in texels. Coordinates outside 0–1 are preserved.

By default the OBJ uses UVs **before** texture transforms. To see the
effect of [`transforms.csv`](#edit-texture-transforms), export a second
preview with the static material matrices applied.

```sh
python tools/nsb.py preview-textured edits/model.lznsbmd build/transformed --apply-transforms
```

For example, setting a stored S scale to 2 with no rotation or translation
doubles U. The option changes the UVs in the OBJ and leaves the MTL and
PNGs alone. Materials without a texture matrix keep their original UVs.
Lighting, texture wrapping and transparency depend on the viewer.

## Preview the static scene

The default previews show each shape in local coordinates. To see the
parts in place, run `preview-textured` with `--apply-scene`. This applies
the current node translations, rotations and scales, including any edits
in the CSV files. The option works independently of `--apply-transforms`,
which affects texture coordinates. To apply both, run

```sh
python tools/nsb.py preview-textured edits/model.lznsbmd build/scene --apply-scene --apply-transforms
```

Open `build/scene/model.obj` with its MTL and textures alongside it.
By default the exporter keeps each shape as a separate object, including hidden
parts and alternate poses. These may overlap. The 17 models with
camera-facing parts use a fixed, axis-aligned camera for those parts.
The OBJ header identifies this approximation.

Add `--visible-only` to omit objects hidden by the current
[`visibility.csv`](#edit-static-visibility) or the binary flags if the
CSV is absent. This also works in local coordinates.

```sh
python tools/nsb.py preview-textured edits/model.lznsbmd build/visible --apply-scene --visible-only
```

The filter keeps the placements computed for the complete scene and
leaves the MTL and textures intact. If every group is hidden the OBJ
contains no geometry. To override the static flags, [select a visibility
frame](#preview-a-visibility-frame). The preview omits vertex colors and
game-specific placement. It uses floating-point coordinates and does
not reproduce hardware rounding at every matrix operation. Use the game
to check the final appearance.

## Edit model colors

After splitting the models, run the following once. The first command
also accepts a single model directory. It reads the **current** TEX0
blocks, skips models without colors and refuses to overwrite a table.

```sh
python tools/nsb.py palettes extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In the model's `palette.csv`, edit `red`, `green` and `blue` in the
range 0–31. Keep one row per `index`, starting at zero. Rows may be
reordered. The `source_rgb555` column records the original low 15 bits
as a decimal integer. Leave it unchanged so the writer can detect a
stale table if the underlying colors in `TEX0.bin` change. The writer
preserves bit 15 and all bytes outside the color array. For example,
changing a row to `0,1,31,0,0` replaces a source value of 1 at index
zero with full red.

Run `ninja pac` after editing. Rerun configure when adding or removing
tables. Without a CSV, the model uses its binary block directly. When
replacing a block, move the old CSV aside and export the new model's
palette before reapplying any intended edits.

The table covers the whole color array, including possible padding.
Several names can reference the same range. Editing such a color
affects every reference to it. Which colors a material uses and how
changes look in game still need runtime checks.

## Edit indexed textures

After splitting the models, export the images once. The command accepts
the whole tree or one split model directory. Existing files are protected.

```sh
python tools/nsb.py textures extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In each supported model, open `textures.csv` to find the image by its
internal name. Each `texture_NNN.png` uses its zero-based texture
dictionary slot, so the numbers can have gaps. Keep the table unchanged.
It records the source pixel hash, dimensions, format, palette and usable
index range. The build rejects stale tables and missing or extra PNGs.
To return a model to binary pixels, move its table and all its
`texture_*.png` files aside and rerun configure.

Edit the PNG in indexed mode at the original size. Disable palette
optimization and index remapping. The writer reads the indices only.
To change the colors, edit `palette.csv` separately. The preview uses
the colors at export time, including any edits in that CSV. Run
`ninja pac` after changing either file.

| Format | Images | PNG index |
| --- | ---: | --- |
| 1 | 40 | Color in bits 0–4, alpha in bits 5–7 |
| 2 | 84 | Color in bits 0–1 |
| 3 | 47 | Color in bits 0–3 |
| 4 | 278 | Color in bits 0–7 |
| 6 | 61 | Color in bits 0–2, alpha in bits 3–7 |

Select a color below the table's `colors` value. Add that color number
to `first_color` to locate the corresponding row of `palette.csv`. For
formats 1 and 6, keep the full index even for transparent pixels. For
example, index 225 in format 1 selects color 1 at alpha 7. The preview
for formats 2–4 makes index zero transparent when flag bit 29 is set.
These previews do not simulate material effects or animation.

## Edit 4x4 model textures

Export the format-5 images from one split model or the whole tree.
This can be done independently of the other texture exports. The
124 models with both kinds of indexed images use separate filenames.

```sh
python tools/nsb.py blocks extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

In each model directory, use `blocks.csv` to find the image by name
and slot. Keep this table unchanged. It records a hash of the source
pixels and block descriptors together. Keep the following pair for
each listed slot.

* `block_NNN.png` is an indexed image. Each pixel chooses a local index
  from 0 to 3. Keep the dimensions and index order. The four shades
  of gray make the indices visible in an image editor.
* `block_NNN.csv` assigns a mode and palette base to each 4×4 block.
  Supply each zero-based block coordinate `x,y` once, in any order.
  The top-left pixel of that block is at `4*x,4*y`. Use the
  [four NTTX modes](ntbg.md#edit-4x4-textures). The base is an even
  color index relative to this texture's palette. Add it to the
  `first_color` in `blocks.csv` to find the first row in `palette.csv`.

For example, to preview slot 3, substitute the model directory and
choose an unused output path. The preview applies edits to the PNG,
descriptor CSV and palette before rendering an approximate RGBA image.

```sh
python tools/nsb.py preview-blocks edits/model.lznsbmd 3 build/preview.png
```

Run `ninja pac` after edits. To use the original binary planes again,
move `blocks.csv` and every `block_NNN` pair out of the model directory
and rerun configure.

## Edit direct-color textures

Export the format-7 images from the split models. This command can also
take one model directory. It leaves the indexed and 4×4 exports intact.

```sh
python tools/nsb.py direct extract/eur_pac/nsb
python tools/configure.py eur --nsb extract/eur_pac/nsb
ninja pac-sha1
```

Keep `direct.csv` unchanged. Each row gives the image's dictionary
slot in its filename, its dimensions, and a hash of the source pixels.
The palette columns are empty. Edit `direct_NNN.png` in RGBA mode,
keeping the original dimensions. Use alpha 0 for transparent pixels and
255 for opaque pixels. The writer rounds each RGB channel to the nearest
five-bit level. Avoid editors that clear RGB values under transparency.
Run `ninja pac` after edits.

The seven direct-color images are all 64×64. Six occupy slot 0 of
RACE models without palettes. One occupies slot 1 of an RPG3D model
alongside two 4×4 textures. The writer checks for missing or unexpected
PNGs and stale hashes. To return to the binary pixels, move `direct.csv`
and the `direct_*.png` files out of the directory and rerun configure.

## Verified layout

All direct resources use LZ11. Their decompressed files have a
little-endian header followed by one or two consecutive blocks.

| Member suffix | Files | Signature | Version | Primary block | Record prefix |
| --- | ---: | --- | ---: | --- | --- |
| `.lznsbmd` | 1,009 | BMD0 | 2 | MDL0 | Model size as u32 |
| `.lznsbca` | 992 | BCA0 | 1 | JNT0 | `4a 00 41 43` |
| `.lznsbta` | 49 | BTA0 | 1 | SRT0 | `4d 00 41 54` |
| `.lznsbma` | 11 | BMA0 | 1 | MAT0 | `4d 00 41 4d` |
| `.lznsbtp` | 9 | BTP0 | 1 | PAT0 | `4d 00 50 54` |
| `.lznsbva` | 5 | BVA0 | 1 | VIS0 | `56 00 41 56` |

The first 16 bytes contain a four-byte signature, u16 byte-order mark
`0xfeff`, u16 version, u32 total file size, u16 header size (16) and
u16 block count. A u32 file offset follows for each block. Blocks are
word-aligned, start with a four-byte tag and contain a u32 size that
includes the tag and size fields. Of the 1,009 models, 726 have a
second TEX0 block. The other 283 contain only MDL0.

The primary block contains a 40-byte dictionary at offset 8.
Offsets in this table are relative to the **dictionary**.

| Offset | Type | Value or meaning |
| --- | --- | --- |
| 0x00 | u8, u8 | Revision 0, one entry |
| 0x02 | u16 | Dictionary size 40 |
| 0x04 | u16 | Tree offset 8 |
| 0x06 | u16 | Entry table offset 16 |
| 0x08 | 4 bytes | Root node `7f 01 00 00` |
| 0x0C | 4 bytes | Child node `bit 00 01 00` |
| 0x10 | u16, u16 | Entry size 4, name offset 8 relative to the entry table |
| 0x14 | u32 | Record offset 48 relative to the primary block |
| 0x18 | 16 bytes | ASCII name, zero-padded if shorter than 16 bytes |

Treating the 16 name bytes as a little-endian integer, the zero-based
index of its highest set bit reproduces the child node's first byte
in every file. The original names range from 3 to 16 characters. The
first five u32 values in each model record are its size followed by
four nondecreasing word-aligned offsets. The fourth equals the size.
The parser checks these invariants and compares the re-encoded container
with the decompressed bytes. Exporting all 2,075 members and rebuilding
from their split files reproduces all eight affected PACs byte for byte.

## Reader evidence

At `0x02168E30` in overlay 31, the game passes two converted paths
to `0x02150184` in overlay 28. Calls at `0x021501A4` and `0x021501BC`
handle the two paths separately. The first path leads to the model
setup routine at `0x021517F0`.

The call at `0x02151810` reaches ARM9 main at `0x0204B6A4`. It reads
the u16 at file offset 0x0C, fetches the first block offset there and
adds it to the file base. Back in overlay 28, the code checks the count
at block offset 9, reads the u16 at block offset 0x0E and adds it to
the dictionary base at block offset 8. It then skips the four-byte
entry table header and adds the first u32 record offset to the block
base. This confirms how the model is located by index. Other consumers'
use of the dictionary name remains open.

## TEX0 palette layout

Verified on all 726 embedded TEX0 blocks. There are 720 with color
data and six with an empty palette dictionary. The 858,272 little-endian
color words all have bit 15 clear. The editor uses the same RGB555
channel order as the [2D palette editor](nclr.md).

Rebuilding from all 720 tables reproduced the 73 PACs byte for byte.
Changing the first and last colors in a copy of one RPG3D model and
reversing the row order changed only those two words after decompression.
For each of the nine models with shared offsets, toggling one red bit
at each shared start changed just that bit at each location.

Offsets are relative to the TEX0 tag. The header occupies 60 bytes.
Both dictionaries follow it, then the four data ranges in the table
below, with no gaps. The last range ends at the block size.

| Range | Start (u32 field) | Byte length |
| --- | --- | --- |
| Ordinary textures | 0x14 | u16 at 0x0C × 8 |
| 4×4 block data | 0x24 | u16 at 0x1C × 8 |
| 4×4 indices | 0x28 | u16 at 0x1C × 4 |
| Palette colors | 0x38 | u16 at 0x30 × 8 |

Both u16 fields at 0x0E and 0x1E point to the texture dictionary
at 0x3C. The u16 at 0x34 points to the palette dictionary. Each uses
an eight-byte header, one four-byte tree node per entry plus a root,
then a four-byte table header, fixed-size records and 16-byte names.
Texture records occupy eight bytes and palette records four.

The 2,525 palette records contain a u16 offset in eight-byte units
from the color array and a u16 flag. All offsets fit. Using 16-byte
units would put 1,027 flag-zero references and 22 flag-one references
outside the array. Nine models have repeated offsets, giving 12 extra
references. Each of the 84 blocks with a flag-one entry has bit 15
set in the u16 at 0x32 and one format-2 texture. The precise role of
this header bit remains open.

ARM9 main at `0x02046FEC` passes the block base plus the u32 at
0x38 and the u16 at 0x30 shifted left by three to `0x02083C4C`.
At `0x02047510` the material binding code reads the palette dictionary
offset and calls `0x0204B384` for a name lookup. The call at
`0x02047578` passes the record to `0x020473C4`. When flag bit zero
is clear, this routine halves both the record offset and the base in
eight-byte units before adding them. All flag-zero offsets are even.
The same conversion occurs at `0x0204D784`.

## Texture records and material bindings

[The image tool](../../tools/teximage.py) checks the following layout
against all 2,532 texture records. The first u32 holds the format in
bits 26–28. Bits 20–22 and 23–25 give the width and height exponents,
each applied as `8 << exponent`. The second u32 always equals
`0x80000000 | (height << 11) | width`. The low 16 bits of the first
word give the offset in eight-byte units into the corresponding stream.
The 2,015 format-5 records use the separate 4×4 stream at two bits per
pixel plus a half-size index stream. The ordinary stream contains the
510 indexed images and seven 16-bit format-7 images. Sorting the spans
by offset covers both streams exactly. The editor packs rows left to
right with the first pixel in the low bits for formats 2 and 3.

The u32 at model record offset 8 points to the materials. The first
two u16 values there locate the texture and palette dictionaries
relative to the materials. Each four-byte record starts with a u16
offset to a list of material indices and a u8 count. Matching indices
across the lists pairs 501 indexed textures with palettes, including
five where appending `_pl` to the texture name would fail. The other
nine have no static match. Rows marked `name` use the texture name
plus `_pl`, truncated to 16 bytes, as a preview hypothesis. Their
runtime bindings remain open. The editor bounds the color range by
the next distinct palette offset or the end of the array and by the
format's index width. This can include padding.

ARM9 main at `0x02046EC8` uploads the ordinary stream from offset
0x14 with the size at 0x0C multiplied by eight. The calls at
`0x02046F38` and `0x02046F5C` handle the 4×4 stream and its indices.
At `0x02047244` the code finds the material texture dictionary and
looks up each name in the TEX0 dictionary at 0x3C via `0x020472C0`.
The call at `0x02047314` passes the result to `0x0204705C`, which
selects a different base for format 5 and reads the material index
list. At `0x02047114` it reads the second word for dimension scaling.

Rebuilding all 510 PNGs across 363 models reproduced all 73 PACs
byte for byte. On separate copies, changing the first and last pixel
of each PNG altered precisely the expected bits in its stream.

## Compressed model texture planes

The 481 models with format-5 textures contain 2,015 images and 828,036
blocks. The loader at `0x02046F0C` reads the u16 at 0x1C and multiplies
it by eight for the upload from 0x24. It then uses the offset at 0x28
and halves that byte count at `0x02046F58`. Within those two streams,
an image at byte offset `p` has its descriptors at `p / 2`. Each block
occupies four bytes of pixels and a little-endian u16 descriptor.
The low 14 bits of the descriptor give half the palette base. The
upper two bits select the mode.

Static material references identify 1,995 palettes. The other 20 use
the name hypothesis described above. Ten blocks in nine images use
mode 2 at the last color pair of their palette range. All 16 pixels in
each of these blocks select only indices 0 and 1. The model writer
accepts that case after checking the edited pixels. Selecting 2 or 3
requires moving the base to a range with four colors. The separate
NTTX writer still requires all four colors in mode 2.

All 2,015 image and descriptor pairs reproduced their source planes.
Changing the two opposite corner pixels on separate copies changed the
expected bits in each image. The color preview rendered every image,
and introducing index 2 into each of the ten short blocks failed
validation. Rebuilding the unedited files reproduced all 73 PACs
byte for byte. Runtime rendering remains unverified.

## Direct-color pixel layout

Each format-7 record covers 8,192 bytes of the ordinary stream. At
`0x02047070` the material binding code masks the format bits and
selects the ordinary base for formats other than 5. The call at
`0x02046EFC` uploads the ordinary stream without a pixel conversion.

The editor interprets each little-endian word as red in bits 0–4,
green in 5–9, blue in 10–14 and opacity in bit 15. Every RACE pixel
has bit 15 set. The RPG3D image has 160 pixels with bit 15 clear,
including 23 distinct RGB values. The exporter keeps those values.
All 65,536 possible words survive conversion to RGBA PNG and back in
a synthetic test. Changing opposite corners in copies of the seven PNGs
changed only the expected words after decompression. With all 2,532
texture exports enabled and unedited, the build reproduced the 73 PACs
byte for byte. In-game rendering remains unverified.

## Material records

The [material editor](../../tools/materials.py) reads 3,240 records.
The u32 values at offsets 8 and 12 in `MDL0.bin` delimit the material
section. Its dictionary starts at section offset 4 and its entry count
matches the byte at model offset 0x18. Each entry gives a u32 offset
from the section start. The material, texture and palette dictionaries
are consecutive. Their texture and palette user lists precede the
word-aligned records. The record lengths are 44, 48, 52, 60 or 64 bytes.

| Record offset | Contents |
| --- | --- |
| 0x00 | u16 zero, u16 record length |
| 0x04 | Diffuse and ambient colors, each in the low 15 bits of a u16 |
| 0x08 | Specular and emission colors, packed the same way |
| 0x0C | Polygon attributes with alpha in bits 16–20 |
| 0x10 | Polygon attribute mask |
| 0x1E | u16 flags, including color mask selectors and optional field flags |
| 0x2C | Start of optional data when flag bit 0 is set |

ARM9 main at `0x02048710` looks up a material by index. The code at
`0x02048764` uses bits 6–8 and 9–11 of the flags to index the mask
table at `0x020A18A4`. Both selectors are 7 in every record, giving
`0x7FFFFFFF` for both color words. The code at `0x020487D0` merges
polygon attributes with global state using the mask at 0x10. Both
observed masks include all five alpha bits. At `0x0204894C` a zero
alpha branches past the submission call at `0x020489B8`.

The packed command word at `0x02048A1C` starts with bytes 0x30, 0x31
and 0x29. Their register order and field packing agree with
[`ScriptObj3d_DrawPolygon`](../../src/main/script_obj3d.c) and the
[register addresses](../../include/registers.h) for `REG_DIF_AMB`,
`REG_SPE_EMI` and `REG_POLYGON_ATTR`. The two colors at 0x08 are
zero in the original records. Their visual effect after editing
remains unverified.

The reads at `0x0204A788` explain the variable length. If bit 0 is
set, clear bits 1, 2 and 3 include successive pairs of 32-bit, 16-bit
and 32-bit values respectively. The color writer leaves these intact.
Inverting all 13 editable values in each original row changed exactly
the four low 15-bit fields and the five alpha bits in every record.
With all 1,009 original material tables enabled, the build reproduced
every PAC byte for byte. Editing two RPG3D models, one with an embedded
texture block and one without, changed only the intended members.

### Texture matrix layout

The readers at `0x02048804` and `0x0204A788` consume the following pairs
in order starting at 0x2C when flag bit 0 is set. Each stored component
has 12 fractional bits. Of the 3,240 materials, 350 store at least one pair.

| Pair | Present when | Storage | Count |
| --- | --- | --- | ---: |
| S and T scale | Bit 1 clear | Two signed 32-bit words | 337 |
| Sine and cosine | Bit 2 clear | Two signed 16-bit halfwords | 2 |
| S and T translation | Bit 3 clear | Two signed 32-bit words | 46 |

At `0x0204A838`, the byte at model offset 0x16 selects an entry in
`0x020ABF2C`. All models use mode zero, which selects `0x0204E044`.
This routine dispatches via the three omission bits and the table at
`0x020AC0BC`. The identity case at `0x0204E020` uses 0x1000 on the
diagonal. Scale alone at `0x0204DFE0` replaces those entries. Rotation
alone at `0x0204DF34` puts the second component on the diagonal and
uses the first with opposite signs and aspect correction off the diagonal.
Translation alone at `0x0204DE08` negates S, multiplies by the respective
dimensions and shifts left four bits. The combined case at `0x0204DBC8`
shifts scale and rotation products right by 12.

Changing every stored pair in memory affected only the expected bytes.
An edit covering all three pairs rebuilt only `RPG3D_MAP.pac`. Restoring
the table recovered the original ROM SHA-1. With all 122 tables enabled
and unedited, all 73 archives matched byte for byte. Rendering in the
game remains unverified.

## Scene node records

The [node reader](../../tools/nodes.py) starts at `MDL0.bin` offset
0x40. The byte at 0x17 gives the node count. The dictionary contains
one u32 offset per node relative to 0x40. In all 1,009 BYYP models,
the records follow the dictionary in order and end at the scene
command offset stored at 0x04.

Each record starts with u16 flags and a halfword used by full rotations.
The following fields appear in order when the corresponding flag is clear.

| Clear bit | Stored data | Bytes |
| --- | --- | ---: |
| 0 | Translation X, Y, Z as signed 32-bit words | 12 |
| 1 | Rotation pair if bit 3 is set, otherwise eight more halfwords | 4 or 16 |
| 2 | Scale and inverse scale | 24 |

ARM9 at `0x02048C48` handles scene commands 06, 26, 46 and 66.
The static path looks up the node at `0x02048DE8`, tests flag bit 0
at `0x02048E3C` and copies the three words at record offset 4 into
result offsets 0x4C–0x54. Model byte 0x15 selects the matrix writer
at `0x0204D914` or `0x0204D9C4`. Both submit these words unchanged
as geometry command 0x1C (translation) or the last row of command
0x19 (4×3 matrix). The matrix uses 12 fractional bits. The compact
rotation path at `0x02048EBC` also uses 0x1000 for a unit coefficient.

Of 7,416 nodes, 5,848 have stored translations. Replacing all triples
with signed limits and a negative fraction changed only the intended
fields across all six layouts with translations. Unedited tables
reproduced all 73 archives and the original ROM SHA-1.

### Node rotation encoding

There are 2,212 stored rotations across 191 models. The rotation tail
starts after the four-byte node header and optional 12-byte translation.

* For 1,299 full rotations, ARM9 at `0x02048F44` reads one signed
  halfword at node offset 2 and eight from the tail. It sign-extends
  them into nine consecutive words beginning at result offset 0x28.
* For 913 compact rotations, the branch at `0x02048E84` reads two signed
  halfwords A and B from the tail. Flag bits 4–7 select a pivot from
  0 through 8 in row order. Its value is 4096, negated if bit 8 is set.
  At `0x020A18C4 + 4 * pivot`, four bytes select the cells outside the
  pivot row and column. The routine writes A, B, a copy of B negated
  if bit 9 is set, and a copy of A negated if bit 10 is set. The other
  cells are zero. The halfword at node offset 2 is left untouched.

The expanded coefficients matched the ARM9 instructions from
`0x02048E34` up to `0x02048F90` in Unicorn for every stored rotation
before and after edits and for all 72 synthetic pivot and sign combinations.
The byte comparison also checked the surrounding translations and scales.

### Node scale encoding

When node flag bit 2 is clear, the last 24 bytes of the record contain
two triples of signed 32-bit words with 12 fractional bits. Among the
951 axis pairs, 264 contain two zeros. Of the 687 nonzero scales, 657
have the nearest representable reciprocal. The other 30 differ by one
or five raw units. For instance, a raw scale of 82 has a stored inverse
of 204595, while rounding 4096² / 82 gives 204600.

At `0x02048F90`, ARM9 passes the tail pointer and flags to the reader
selected by model byte 0x15 through the table at `0x020ABF20`.

* Mode 0 at `0x0204D988` copies the first triple to result offset 4.
  This covers 311 nodes with stored scales.
* Mode 1 at `0x0204DA80` copies the same triple. Bit 1 of scene command
  byte 3 requests caching the second triple at `0x0212C81C + 24 * node`.
  Bit 0 requests the parent's inverse at result offset 0x10 unless the
  parent has implicit unit scale. All six nodes with stored scales in
  this mode have command byte 3 equal to zero.

The ARM9 path from `0x02048E34` up to `0x02048FA8` reproduced the
first triple for all 317 records before and after edits in Unicorn.
Synthetic parent and child commands exercised the inverse cache for
the six mode 1 records with both original and edited values. The test
also compared each edited model byte for byte against direct updates
at the ends of the dictionary records.

## Shape display lists

The [geometry reader](../../tools/geometry.py) walks all 5,160 shapes
in 1,009 models. The u32 offsets at 0x0C and 0x10 in `MDL0.bin` delimit
the section. Its dictionary count matches the byte at model offset 0x19.
Each u32 entry points from the section start to a 16-byte header. All
headers precede the contiguous display lists, totaling 7,377,752 bytes
of commands and parameters.

| Header offset | Contents |
| --- | --- |
| 0x00 | u16 zero, u16 header size |
| 0x04 | u32 flags, bits 0–2 mark normal, color and texture coordinate commands respectively |
| 0x08 | u32 display list offset from this header |
| 0x0C | u32 display list size in bytes |

ARM9 main at `0x02048BD0` looks up the shape by index and dispatches
through `0x020ABF5C`. The handler at `0x02048AD4` adds the offset at
0x08 to the header address and passes the result and size to
`0x0204A9C8`. The direct write path at `0x0204AB3C` sends the first
word and the remaining parameters to the geometry FIFO at `0x04000400`.

Each group starts with four opcode bytes in file order. Their parameter
words follow in the same order. The following lengths consume every list
exactly and give 45,351 matched begin/end pairs.

| Opcodes in hex | Words per command |
| --- | ---: |
| 00, 41 | 0 |
| 14, 20–22, 24–28, 40 | 1 |
| 23 | 2 |
| 1B | 3 |

Opcode 0x20 has 85,531 occurrences in 272 models. All parameter values
fit RGB555. The writer preserves the upper 17 bits. Opcode 0x22 has
454,914 occurrences in 726 models. The register address for opcode
0x22 is `0x04000400 + 4 * 0x22`, matching
[`REG_TEXCOORD`](../../include/registers.h). ARM9 code at `0x02020464`
shifts integer coordinates left 12 before calling `0x020204FC`, which
removes eight fractional bits and packs S low and T high. The same
order appears in [`ScriptObj3d_DrawPolygon`](../../src/main/script_obj3d.c).

Changing every exported color and coordinate in memory affected only
the expected parameter words. Editing two models rebuilt only
`RPG3D_MAP.pac`, and restoring the tables recovered the original ROM
SHA-1. With all 998 tables enabled and unedited, all 73 PACs matched
byte for byte. In-game rendering remains unverified.

### Vertex encodings

The u16 at model offset 0x24 matches the number of vertex commands in
every model. Of the 5,160 display lists, 5,085 start their vertex sequence
with 0x23 and 75 with 0x24. Each list therefore establishes a complete
position before using inherited coordinates or deltas.

| Opcode | Command | Occurrences | Parameter layout |
| --- | --- | ---: | --- |
| 0x23 | XYZ16 | 207,788 | Signed X and Y halfwords, then signed Z in the next low halfword |
| 0x24 | XYZ10 | 487 | Signed 10-bit X, Y, Z at bit offsets 0, 10, 20 |
| 0x25 | XY | 139,830 | Signed X and Y halfwords |
| 0x26 | XZ | 97,226 | Signed X and Z halfwords |
| 0x27 | YZ | 38,416 | Signed Y and Z halfwords |
| 0x28 | DELTA | 30,076 | Signed 10-bit differences at bit offsets 0, 10, 20 |

[`ScriptObj3d_SetVertex`](../../src/main/script_obj3d.c) writes X, Y
and Z in this order to `REG_VTX_16` at `0x0400048C`, corresponding to
opcode 0x23. The writer retains the unused high halfword and the top
two bits of packed commands, all zero in the original data.

To check the partial encodings, count positions that exactly repeat an
earlier position in the same list, before matrix transforms. The mapping
above gives 275,073 repeats. The other five permutations of XY, XZ and
YZ give at most 189,550. In units of 1/4096, scaling XYZ10 components by
64 gives 237 repeats on that command, compared with 150 at scale 1.
Adding DELTA components directly gives 14,133 repeats on that command.
Multiplying them by eight gives 1,713 and pushes 79 positions outside
the signed 16-bit range.

An in-memory edit of all 513,823 commands changed only the intended
fields. Editing a model with all six encodings rebuilt only
`RPG3D_MAP.pac`. Restoring its table recovered the original ROM SHA-1.
With all 1,009 position tables enabled and unedited, the 73 PACs matched
byte for byte. The rendered result remains unverified.

### Normal vectors

Opcode 0x21 maps to [`REG_NORMAL`](../../include/registers.h) at
`0x04000484`. There are 157,719 such commands in 3,129 shapes. Shape
flag bit 0 tracks their presence. Each word stores signed 10-bit X,
Y and Z components at bit offsets 0, 10 and 20. The writer preserves
bits 30 and 31, both clear in the original data.

The lengths of the raw integer vectors round to 511, 512 or 513 except
for five zero vectors. This supports a scale of 512 and explains why
the writer accepts zero. To check axis order, compare the cross product
of the first two edges from the first vertex of each primitive with the
sum of the first three vertex normals. Use the most recent normal in
the same list at each vertex. Skip lists with flag bit 3, primitives
preceded by matrix commands in that list, missing normals and zero-length
results. Across 15,865 comparisons, the mean cosine was 0.8963 for XYZ.
The best of the other five axis permutations reached 0.3357.

Inverting the 30 component bits of every normal through CSV edits
changed only the expected fields. Editing two models rebuilt only
`RPG3D.pac`. Restoring their tables recovered the original ROM SHA-1.
With all 762 original tables enabled, the build reproduced the 73 PACs
byte for byte. In-game lighting after edits remains unverified.

### Face topology

The three u16 fields at model offsets 0x26, 0x28 and 0x2A give total
faces, triangles and quads respectively. The counts agree with the
following interpretation in all 1,009 models. Each `BEGIN` starts a new
group. The indices below are local to a group of n vertices.

| Mode | Groups | Face order | Faces per group |
| --- | ---: | --- | --- |
| 0 | 1,713 | Consecutive triples | n / 3 |
| 1 | 4,173 | Consecutive quadruples | n / 4 |
| 2 | 23,025 | Triangle strip, 0 1 2 then 2 1 3 then 2 3 4, alternating winding | n − 2 |
| 3 | 16,440 | Quad strip, 0 1 3 2 then 2 3 5 4, advancing by two | n / 2 − 1 |

For a winding check, compare the cross product from each face's first
three positions with the sum of its corner normals. Skip missing normals,
zero-length results and faces after a matrix command in the same list.
The mean cosine for modes 0 through 3 was 0.8805, 0.9895, 0.8752 and
0.9494 respectively.

Reading the generated OBJ text back across all models reproduced the
expected 5,160 objects, 513,823 positions, 89,965 triangles and 109,239
quads. The position values, face indices and normal references matched
an independent walk of the packed command streams.

### Scene commands and material assignment

In `MDL0.bin`, the u32 offsets at 4 and 8 delimit the scene command
stream. ARM9 main at `0x0204801C` uses the low five bits of each opcode
to index the table at `0x020AC03C` and passes the upper bits as options.
The handler at `0x02048A24` reads a material index from the second byte.
The handler at `0x02048BA8` reads a shape index in the same way. The
preview tracks the active material in draw order and looks it up by
shape index when writing the OBJ.

| Observed opcodes in hex | Bytes including opcode | Preview use |
| --- | ---: | --- |
| 01 | 1 | End, followed by up to three zero padding bytes |
| 04, 24, 44 | 2 | Select material |
| 05 | 2 | Assign active material to shape |
| 0B, 2B | 1 | Apply position scale or its stored inverse in scene mode |
| 03 | 2 | Restore a matrix slot in scene mode |
| 07 | 2 | Face the fixed camera in scene mode |
| 02 | 3 | Select a group for static or animated visibility |
| 06 | 4 | Apply a node in scene mode |
| 26, 46 | 5 | Store after or restore before applying a node |
| 66 | 6 | Restore, apply a node and store |

All 5,160 shapes appear exactly once. The 3,394 shapes with texture
coordinates have a matching embedded texture. Its dimensions agree
with the u16 pair at material offsets 0x20 and 0x22, which ARM9 reads
at `0x020488D8`. The other 1,766 shapes use materials with zero dimensions
and no texture binding. Across all models, 2,503 of the 2,532 embedded
textures are referenced by these bindings.

The previews of all 1,009 split models accounted for 3,240 materials.
All 454,914 UV pairs and their face references matched an independent
walk of the display lists. PNG encoding and decoding preserved every
rendered RGBA pixel. The command-line checks covered all seven texture
formats, edits to UVs and material colors, and a model without textures.
Rendering in a third-party viewer and in the game remains unverified.

### Static visibility commands

ARM9 at `0x0204836C` handles scene opcode 02. It reads a node index
from byte 1 and can consult a visibility animation at `0x0204842C`.
The fallback at `0x02048440` reads bit 0 of byte 2. At `0x0204849C`
the result sets or clears bit 0 of the render state word at offset 8.
The shape handler at `0x02048BBC` skips the draw when this bit is clear.
The [editor](../../tools/visibility.py) associates successive shape
commands with the most recent visibility command. Two models reuse
a node index for distinct groups.

With callbacks and animation disabled, Unicorn ran the visibility
handler and the shape dispatch checks for all 3,784 commands and 5,160
shapes. The original flags passed 4,111 shapes through the visibility
check. Inverting every flag passed the complementary 1,049 shapes.
The edited models differed only at the intended bits.

Across all 1,009 original models the filtered OBJ files contained
509,177 positions and 197,960 faces. In the 206 models with both
visible and hidden groups, resolving face indices back to positions,
UVs and normals reproduced the corresponding unfiltered objects.

### VIS0 frame layout

The [visibility animation reader](../../tools/vis0.py) uses these
offsets from the start of the split payload.

| Offset | Type | Meaning |
| --- | --- | --- |
| 0x00 | 4 bytes | Signature `56 00 41 56` |
| 0x04 | u16 | Frame count, 180 or 181 |
| 0x06 | u16 | Node count, 18 |
| 0x08 | u32 | Payload size, 420 bytes in all five files |
| 0x0C | u32 array | Visibility bits, padded to a whole word at the end |

The initializer at `0x0204D878` maps each model node to its own index
and installs the reader at `0x0204D8C0` through the pointer at
`0x020ABEA4`. The reader clamps the signed time to the animation range
and shifts right by 12 to obtain a frame. At `0x0204D8F4` it computes
`bit = frame * node_count + node_index`. It loads word `bit >> 5`
and tests the mask `1 << (bit & 31)`. Frames share words with their
neighbors. Only the end of the stream has padding.

The initializer and reader ran in Unicorn against all five animations.
The returned masks matched all 16,236 node values across 902 frames
before and after inverting every flag. Only the intended bits changed.
Each file had four distinct masks. The OBJ checks covered all 20 cases
and a final-frame edit for each pair. The unedited tables reproduced
the original ROM SHA-1. In-game rendering remains unverified.

### PAT0 texture pattern layout

The [pattern editor](../../tools/pat0.py) reads offsets relative to the
start of the split payload.

| Offset | Type | Meaning |
| --- | --- | --- |
| 0x00 | 4 bytes | Signature `4D 00 50 54` |
| 0x04 | u16 | Frame count |
| 0x06 | u8, u8 | Texture count and palette count |
| 0x08 | u16, u16 | Texture and palette name table offsets |
| 0x0C | dictionary | One eight-byte entry per animated material |

Each entry holds a u16 key count, a zero halfword, a signed halfword
equal to `floor(4096 * key_count / frame_count)` and a u16 key offset.
The tracks run consecutively up to the two arrays of 16-byte names.
Each key stores a u16 frame, a u8 texture index and a u8 palette index.
The editor rewrites only those four bytes per key.

The initializer at `0x0204D5E0` looks up materials by name. Eight
animations have a unique model with all the required material names
and matching texture and palette names. The three `race_gim23` tracks
in separate files share a model. The `lambert38` binding for
`title_main01` remains unresolved across the 1,009 split models.

The reader at `0x0204D7E8` clamps the fixed-point time and calls
`0x0204B7A0`. The latter estimates a key index using the signed ratio
and searches for the last key at or before the requested frame.
`0x0204B750` and `0x0204B778` resolve the names. The reader can skip
the palette for index 0xFF. All nine BYYP files use named palettes.

In Unicorn, the names passed to `0x0204D6B0` and `0x0204D784` matched
all 443 frame selections across 21 tracks, both before and after edits
to all 148 keys. The unedited tables reproduced the original ROM SHA-1.
In-game rendering remains unverified.

For the eight animations with known models, the test also ran both
binding functions against the models' TEX0 blocks. `0x0204D6B0` writes
the texture parameters at result offset 0x10, dimensions at 0x2C and
0x2E, and unit magnification at 0x30 and 0x34. In `race_gim24` and
`race_gim25` the image can change from 32×64 to 8×8. `0x0204D784`
writes the palette base at 0x14 in units of eight bytes for four-color
palettes or sixteen bytes otherwise.

The preview matched these selections across all 131 frames (435
material lookups), then again after rotating the texture and palette
pairs within each track. A separate edit to `dm_lan03_i8_ef` produced
two distinct PNGs for one texture using different palettes in one frame.

### MAT0 material animation layout

The [material animation editor](../../tools/mat0.py) handles the layouts
found in 11 BYYP files. The split payload begins with `4D 00 41 4D`,
a u16 frame count and a u16 field observed as 0 or 1. Its meaning
remains open. A dictionary at offset 8 indexes tracks by material name.
Each entry holds five little-endian words in diffuse, ambient, specular,
emission and alpha order.

| High halfword | Low halfword | Data |
| --- | --- | --- |
| `0x2000 + frame_count` | Constant value | RGB555 or five-bit alpha |
| `frame_count` | Byte offset from the payload start | One u16 RGB555 or u8 alpha per frame |
| `0x8000 + last` | Byte offset from the payload start | One u8 alpha every fourth frame through `last`, then one per frame |

Here `last` is the largest multiple of four below the frame count.
The sampled arrays follow the dictionary in track and channel order,
without gaps or shared ranges. Only the end of the payload is padded
to a four-byte boundary. The 7,660 editable values comprise 128
constants, 180 diffuse samples in `title_op04`, 7,106 full-rate alpha
samples and 246 alpha samples on tracks with interpolation.

The initializer at `0x0204CFE0` installs the reader at `0x0204D0AC`
via `0x020ABEB4`. It reads colors through `0x0204CD94` and alpha
through `0x0204CEF4`. For frame offsets `k` of 1, 2 and 3 between
alpha samples A and B, the reader returns
`floor(((4 - k) * A + k * B) / 4)`. It preserves bit 15 in the
diffuse and specular halfwords and updates only bits 16–20 of the
polygon attributes.

In Unicorn, all 8,186 material evaluations across 3,338 frames matched
the CSV values and interpolation formula before and after changing
every stored value. This included 654 interpolated alpha values per
pass. Editing all 11 animations rebuilt only the three corresponding
PACs. Restoring the tables reproduced the original ROM SHA-1.
In-game rendering remains unverified.

For the preview, the initializer at `0x0204CFE0` ran in Unicorn against
all 56 model and animation pairs containing every required material
name. It mapped 194 tracks by name, storing `0x100 | track_index` at
`0x1A + 2 * material_index` in the animation object and zero for other
materials. The pairs actually loaded by the game remain unverified.
The preview's channel values matched the ARM9 reader on every frame
before and after edits. CLI checks with one model per animation covered
32 animated and 27 static materials, including a combined MAT0 and
PAT0 snapshot of `race_ef10`.

### SRT0 texture transform layout

The [transform animation editor](../../tools/srt0.py) reads the split
payload starting with `4D 00 41 54`, a u16 frame count and a u16 field
observed as 0 or 1. Its meaning remains open. A dictionary at offset 8
indexes 40-byte records by material name. Each has five pairs of u32
words in S scale, T scale, rotation, S translation and T translation
order. The first word describes the channel.

| Bits | Meaning in BYYP |
| --- | --- |
| 30–31 | 0, 1 or 2 for steps of one, two or four frames |
| 29 | Set for an inline constant |
| 28 | Sampled scalar width, set for signed 16-bit and clear for signed 32-bit |
| 16–27 | Zero |
| 0–15 | Frame count at step one, otherwise the final aligned frame index |

For a constant, the second word holds a signed 32-bit scalar or two
signed 16-bit rotation coefficients, sine first. The reader uses the
full constant word regardless of bit 28. Each constant also has an
identical copy after the dictionary. The writer checks and updates both.
For a sampled channel the second word is a byte offset from the payload
start. Constant copies and sample arrays follow in track and channel
order, each aligned to four bytes. All components have 12 fractional bits.

Across 94 tracks, all scales and rotations are constant. The 122
translation arrays hold 37,531 halfwords and 3,978 words. Of these
arrays, 114 use step one, one uses step two and seven use step four.
`0x0204D580` clamps time and calls `0x0204D3B8` to resolve the track.
`0x0204D1B8` reads scalars and `0x0204D2AC` reads rotation. At a
midpoint, the scalar reader adds the two samples and shifts right by
one. At quarter points it adds three times the nearer sample to the
farther sample and shifts right by two. The additions wrap at 32 bits
before the arithmetic shift. Large edits can therefore overflow even
when both endpoints fit.

In Unicorn, all 34,998 track evaluations across 13,830 frames matched
the CSV values and interpolation rules before and after changing every
stored key. Each pass included 4,489 interpolated scalar values.
The unedited tables reproduced all 73 PACs and the original ROM SHA-1.
In-game rendering remains unverified.

The SRT0 initializer at `0x0204D4B4` matched 451 material bindings
across 148 compatible model and animation pairs in Unicorn. Matching
names alone cannot establish which pairs the game loads. At
`0x0204D5C8` the reader selects texture coordinate generation mode 1,
including on materials that normally use mode 0.

For one model per compatible animation, all 32,817 sets of six UV
coefficients matched the [ARM9 matrix routine](#static-uv-transforms)
before and after editing the keys. This check supplied the divider
result separately. CLI previews of one edited frame per animation
covered 3,685 UVs on animated materials and 24,861 on other materials.
The geometry and MTL files matched the corresponding static exports.

### JNT0 joint translation layout

The [joint animation reader](../../tools/jnt0.py) validates 20,107 node
tracks in 992 split payloads. Offsets are relative to the payload start.

| Offset | Type | Meaning |
| --- | --- | --- |
| 0x00 | 4 bytes | Signature `4A 00 41 43` |
| 0x04 | u16, u16 | Frame and node counts |
| 0x08 | u32 | Flags observed as 0, 1 or 3 |
| 0x0C | u32, u32 | Offsets of the two rotation tables |
| 0x14 | u16 array | One track offset per node, followed by padding to a word boundary |

At `0x0204BBA4` the ARM9 reader indexes the offset array and loads a
track word. Its high byte matches the node index in all 992 files.
Bit 0 selects an identity track. Bit 1 omits translation. For the
16,899 tracks with explicit translation, bits 3, 4 and 5 select inline
signed 32-bit constants for X, Y and Z respectively. A clear bit
selects an eight-byte descriptor instead. The three entries follow
the track word in axis order. The reader writes translations to result
offsets 0x4C, 0x50 and 0x54.

Each descriptor holds a mode word and a sample offset. Mode bits 30–31
encode steps of one, two or four frames as 0, 1 or 2. Bit 29 selects
signed halfwords when set and signed words otherwise. Bits 16–28
hold the frame count at step one or the last aligned frame for larger
steps. Subsequent frames have individual samples. All translation
values have 12 fractional bits.

The 2,161 sampled axes reference 2,143 arrays. Eighteen pairs of
axes share storage. The writer emits each shared sample once and
checks the rotation and scale ranges for conflicting references.
The 346,090 editable rows comprise 48,536 constants and 297,554
distinct sample locations.

At integer frames, `0x0204BEF8` averages two signed halfwords by
shifting their sum right by one. For word samples it shifts each
endpoint before adding, which can differ by one unit. At quarter
points it weights the closer sample three times as heavily and
shifts the sum right by two. Fractional time can dispatch to
`0x0204C048` and remains untested.

In Unicorn, execution from `0x0204BBA4` up to the rotation branch at
`0x0204BCDC` matched 212,288 translation triples before and after
editing every row. The check covered every integer frame of each
varying track and frame zero for constant tracks. In-game placement
remains unverified.

### JNT0 joint scale layout

The ARM9 code at `0x0204BDB4` reads scale entries after translation
and rotation. Track bit 9 omits scale. Bits 11, 12 and 13 select inline
pairs of signed 32-bit values for X, Y and Z respectively. A clear bit
selects a descriptor with the same step, width and offset encoding as
[translation](#jnt0-joint-translation-layout). Each sample stores the
scale followed immediately by its inverse, both with 12 fractional bits.
The stride is four bytes for halfwords and eight bytes for words.

The 181 tracks with scales use 259 inline pairs and 118 distinct arrays
containing 17,208 pairs. The arrays use steps of one or four frames.
Shared arrays appear once in the CSV. At integer frames the reader at
`0x0204C19C` interpolates each component separately. It adds endpoints
before shifting right by one for the midpoint, even for word samples.
At quarter points it gives the closer endpoint three times the weight
of the other and shifts the sum right by two.

In Unicorn, execution from `0x0204BDB4` to `0x0204BEBC` produced the
expected six values for all 44,534 node and frame combinations, both
before and after changing every pair. A separate build test edited all
58 animations, including their translation tables where present. Only
the expected members of four PACs changed. Restoring the tables restored
the original ROM hash. Fractional time and in-game appearance remain
untested.

### JNT0 joint rotation references

At `0x0204BCDC` the ARM9 reader checks the rotation flags after
translation. Bit 6 omits rotation. Bit 8 selects an inline 32-bit
reference with a zero upper halfword. Otherwise an eight-byte
descriptor points to an array of unsigned 16-bit references. In BYYP,
bit 29 of the mode is always clear for rotations. The integer-frame
reader at `0x0204C4F0` supports steps of one, two or four frames.

At `0x0204CC2C`, reference bit 15 selects the bank. The low 15 bits
give the record index. Each offset is relative to the payload start.

| Bank | Bit 15 | Offset field | Bytes per record | Records | Stored references |
| --- | --- | --- | --- | --- | --- |
| `pivot` | 1 | 0x0C | 6 | 156,119 | 261,459 |
| `matrix` | 0 | 0x10 | 10 | 359,011 | 466,960 |

The pivot bank ends at the matrix bank. The matrix bank ends at the
first sample array or the end of the payload if all channels are
constant. Each bank has up to two bytes of zero padding for word
alignment. These boundaries preserve unused records even when an edit
removes the last reference to the highest index.

The 728,419 rows comprise 3,547 constants and 724,872 sampled keys.
Two nodes share each of 206 arrays and three nodes share one more.
In Unicorn, execution from `0x0204BCDC` to the first record load in
`0x0204CC2C` selected the expected address for all 768,946 uses of
stored keys. The same check passed after changing 728,383 rows. The
remaining 36 had only one record to choose from. Editing just the
rotation CSVs of eight animations rebuilt the four expected PACs.
Restoring the original keys reproduced the ROM hash. Interpolation,
fractional time and in-game appearance remain unverified.

### JNT0 rotation record layout

The ARM9 routine at `0x0204CC2C` receives the output pointer, pivot
base, matrix base and key in r0 through r3. A pivot record stores a
16-bit flag word and two signed 16-bit components A and B. Bits 0–3
select the pivot in row order. Bit 4 negates the pivot. Bits 5 and 6
negate the copies of B and A respectively. The routine writes nine
32-bit components and returns zero.

For a matrix record, arithmetic right shifts of the five signed
halfwords by three yield the first five components. The sign of the
sixth is bit 0 of word 4. Its remaining twelve bits come from the low
three bits of words 0, 1, 2 and 3, most significant group first.
The writer preserves bits 1 and 2 of word 4. This branch writes only
six components and returns one. All components use twelve fractional bits.

The Python decoder matched the ARM9 output for all 515,130 records in
Unicorn. Synthetic checks covered all 72 pivot layouts and all 8,192
signed 13-bit values in each of the six stored matrix positions.
Two separate caller blocks at `0x0204BD3C` and `0x0204C884` compute the
third row as the cross product of the first two, shifting each difference
of products right by twelve bits with sign extension. Both blocks matched
that calculation for all 359,011 two-row records in isolated ARM tests.

Nine record edits in seven animations changed only the intended
members of `D_race_result`, `RACE`, `RPG3D`, `RPG3D_MAP_ANIM` and
`RPG3D_TI`. Of those archives, `RACE` has only pivot records. Restoring
the CSVs reproduced the original ROM byte for byte. Interpolation and
the visible result in game still need verification.

### Static scene matrices

The [scene reader](../../tools/scene.py) walks the scene commands in
draw order. Each node translates, rotates and scales the current frame.
In row-vector notation a point first receives the local scale, then the
local rotation, then the translation, then the parent transform. A mode 1
parent inverse, when requested, acts between rotation and translation.
The preview keeps a separate rotation basis for normals.

* At `0x02048CE8` ARM9 restores the slot in the last byte for commands
  46 and 66. At `0x02049064` it stores the result in the slot in byte 4
  for commands 26 and 66. The standalone restore at `0x02048558` uses
  byte 1. In every model node zero starts the hierarchy. For all 6,407
  other nodes the active slot or current frame agrees with the parent.
* At `0x02048108` ARM9 reads the two position factors at model offsets
  0x1C and 0x20. The handler at `0x02049F00` sends the selected factor
  on all three axes as geometry command 0x1B. In Unicorn, the submitted
  commands and parameters matched the expected sequences for all 7,416
  node records and all 4,630 position scale commands.
* At `0x02049210` the billboard handler retains the translation and
  measures three basis lengths. The preview places those lengths on
  the coordinate axes for all 86 occurrences. It has no live camera.
* Inside display lists, 25,625 restores (0x14) and 1,319 scales (0x1B)
  change the current frame. The reader records each change by parameter
  offset and carries the final frame into the next scene command. This
  lets OBJ output retain dictionary order even when draw order differs.

An independent check applied the individual operations in reverse order
to each local point and direction. It reproduced 513,823 OBJ positions
and 157,714 nonzero normals across all 1,009 models within floating-point
tolerance. The CLI comparison on six models preserved faces, UVs, MTL
files and texture images. Rendering in a viewer or the game remains
unverified.

### Static UV transforms

The top two bits of the word at material offset 0x14 select texture
coordinate generation. All 350 materials with stored transforms use
mode 1 and draw 354 shapes in 122 models. The other materials use mode
0. This field is separate from the model's [matrix convention](#texture-matrix-layout)
at offset 0x16, which is zero throughout BYYP.

The [preview](../../tools/mesh.py) combines the eight ARM9 matrix cases
using unit scale, sine zero, cosine one and zero translation for omitted
pairs. Scale and rotation products use signed long multiplies shifted
right by 12. Aspect correction uses the low 32 bits of the product
before the arithmetic shift. Rotation alone pivots about the center.
Scale alone keeps S = 0 and T = height fixed. A positive S translation
subtracts from S and a positive T translation adds to T before the OBJ
vertical flip. At `0x0204E0C4` the routine applies the magnification
factors from material offsets 0x24 and 0x28. Both equal 4096 in the
original textured materials.

For raw signed S and T in sixteenths of a texel, the preview computes
the following coordinates from the submitted 4×4 matrix words. It keeps
fractional precision through OBJ conversion and does not simulate
rasterization.

```text
U =     (S * m[0] + T * m[4] + m[12]) / (65536 * width)
V = 1 - (S * m[1] + T * m[5] + m[13]) / (65536 * height)
```

The six coefficients matched the ARM9 routine from `0x0204E044` to
`0x0204E164` for all 350 original transforms and 800 synthetic inputs
covering all eight omission masks. The check ran the routine in Unicorn
with the divider result supplied separately. Of the 48,683 UV commands
on these shapes, 47,110 changed. Replacing the stored pairs with identity
values in one model per observed layout reproduced the default UVs and
left geometry, materials and images unchanged. In-game rendering remains
unverified.
