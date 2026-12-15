# Nitro 3D models and animations

The [3D resource tool](../../tools/nsb.py) handles the 2,075 compressed
`.lznsb*` members stored directly in eight BYYP PAC archives. The
container and its single-entry dictionary can be rebuilt from a name
and separate binary sections. Models with embedded palettes also support
[color edits in CSV](#edit-model-colors). Geometry, keyframes and texture
pixels remain binary.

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
