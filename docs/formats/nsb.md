# Nitro 3D models and animations

The [3D resource tool](../../tools/nsb.py) handles the 2,075 compressed
`.lznsb*` members stored directly in eight BYYP PAC archives. The
container and its single-entry dictionary can be rebuilt from a name
and separate binary sections. Geometry, keyframes and texture data
remain binary.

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
