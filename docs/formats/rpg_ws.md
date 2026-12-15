# RPG script containers

Each of the 97 `.lzws` files in `RPG_SCRIPT_J.pac` has a
[message list](rpg_mes.md) with the same stem. The scripts use LZ10.
The offsets below refer to the uncompressed file.

## Edit script operands and data

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Export once to a fresh directory, then check the unedited build.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_ws
python tools/configure.py eur --rpg-ws extract/eur_pac/rpg_ws
ninja pac-sha1
```

Open a directory such as `extract/eur_pac/rpg_ws/RPG_SCRIPT_J/bad01.lzws/`.
Each new export has three editable files per script.

* `code.csv` lists instructions at byte offsets from the start of the
  code. Edit the **value** column. Keep every offset exactly once with its
  original instruction text. Row order is free. The tool uses the
  extracted script as a template for the encoding of each instruction.
* `data.bin` contains the separate data section, with no header or
  alignment bytes. Keep its size unchanged. The tool preserves offsets
  but cannot check the meaning of individual data references.
* [`paths.csv`](#edit-resource-paths) lets you redirect individual resource
  paths while keeping the binary data file intact.

Here is a synthetic listing.

```csv
offset,instruction,value
0x0000,"mov ax, imm16",0x20
0x0003,jmp target8,0x6
0x0005,ret,
0x0006,ret,
```

Changing `0x20` to `48` changes the constant loaded into AX. Changing
`0x6` to `0x5` redirects the jump to the first return. Use decimal or
`0x` hexadecimal values.

| Operand | Meaning of value |
| --- | --- |
| `imm8`, `imm16` | Unsigned bit pattern of the encoded operand. Use 0xff for an 8-bit value of −1 when the instruction sign-extends it. |
| `target8`, `target16` | Absolute code offset of an instruction. The tool computes the displacement from the end of the current instruction. Short branches must fit −128 through 127. |
| No placeholder | Leave the value empty. |

Run `ninja pac` after editing. Ninja rebuilds the affected scripts in
`build/eur/pac/rpg_ws/`, repacks the archive and builds the ROM.
For a subset, keep only the chosen script directories under
`RPG_SCRIPT_J/` in a separate input tree. Rerun configure when you
add or remove directories. Combine `--rpg-ws` with `--rpg-mes` to
edit the companion messages. A raw override cannot also supply the
same script.

The editor keeps instruction widths, register choices, addressing
modes and the unknown word at 0x34 fixed. The disassembly uses
Capstone's 16-bit x86 notation. The build checks instruction boundaries
and operand ranges. It cannot establish whether a change is valid for
the game interpreter. Test edited scripts in the game.

## Edit resource paths

Each `paths.csv` lists the original `data/` strings in one script.
For directories exported before path editing was available, add the
tables to the existing export with the commands below. This leaves
`code.csv` and `data.bin` alone and refuses to overwrite an existing
`paths.csv`. Rerun configure when adding or removing a table.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_ws --paths-only
python tools/configure.py eur --rpg-ws extract/eur_pac/rpg_ws
```

Edit only **replacement** and run `ninja pac`. For example, these
synthetic rows redirect the second occurrence of a script path.

```csv
offset,capacity,original,replacement
0x0001,13,data/scene.ws,
0x000f,13,data/scene.ws,data/map.ws
```

* Offsets are relative to the **data section**. Preserve all rows,
  including repeated names. Order is free. Capacity counts ASCII bytes
  before the NUL. The writer checks all three original fields against
  the extracted script.
* Keep the lowercase `data/` prefix and the exact extension, if present.
  Use letters, digits and underscores for the stem. Shorter paths are
  zero-filled to the end of the original slot, preserving all later offsets.
* A blank replacement keeps the bytes in `data.bin`. The table is optional.
  When both inputs change the same slot, the build rejects conflicting
  bytes, including changes to the terminator. It never writes the result
  back to `data.bin`.
* Check the destination resource yourself. Paths found in script data
  can refer to absent files, and a name match alone does not establish
  that a script uses the resource.

### Path evidence

Across the 97 BYYP data sections there are 31,378 NUL-terminated
`data/` strings. Of these, 26 have a nonzero byte immediately before
the prefix. The scanner starts at the prefix even in these cases.
One occurrence follows a slash, which stays outside the editable slot.

| Suffix | Occurrences |
| --- | ---: |
| `.nsbca` | 19,963 |
| `.nsbmd` | 7,012 |
| None | 3,143 |
| `.ws` | 1,218 |
| `.nsbta` | 28 |
| `.nsbma` | 13 |
| `.nsbtp` | 1 |

In overlay 31, `0x02166858` skips an optional leading slash. The
`strncmp` call at `0x02166894` tests the five bytes of `data/` at
`0x021866A4`. On a match the routine copies a caller-supplied prefix
and appends the remaining text. When the flag at `0x0215C64C` is zero,
the loop at `0x021669B4` inserts `LZ` after the first dot if present.

The wrapper at `0x02166A60` supplies the two script directory prefixes
`/RPG_SCRIPT_J/` and `/Data/RPG_SCRIPT_J/`. Comparing the 125 distinct
`.ws` names with lowercase `.lzws` members in that archive gives 89
matches. The other 36 names account for 110 occurrences.

For paths without an extension, the routine at `0x02167008` shows how
the caller can append suffixes such as `.LZNCER` and `.LZNANR` after
path conversion. Comparing lowercase stems with the extracted 2D
archives finds sets of NCGR, NCLR, NCER and NANR for 2,763 occurrences
in `RPG2D_BU.pac` and 355 in `RPG2D.pac`. Four more match NCGR, NCLR
and NSCR in `RPG2D.pac`. The remaining 21 have no such match.

## Observed layout

All 97 BYYP scripts satisfy these rules. Header integers are
little-endian u32 values. Field names describe the observed layout.

| Offset | Field | Evidence |
| --- | --- | --- |
| 0x00 | signature | Same 32 bytes in every file |
| 0x20 | entryOffset | Zero in all files, added to the payload base by the loader |
| 0x24 | dataOffset | Byte offset from the payload base, equal to codeSize rounded up to an even number |
| 0x28 | codeSize | Length of the instruction stream before alignment |
| 0x2C | dataSize | Length of the data following the aligned code |
| 0x30 | fileSize | Total decompressed size including padding |
| 0x34 | unk_34 | Distinct across the 97 files, meaning open |
| 0x38 | sourcePath | ASCII `src\<stem>.ws` followed by zeroes through 0x1FF |

The payload starts at 0x200. After the code, 38 files have one zero
byte before the data and 59 need none. The data ends at
`0x200 + dataOffset + dataSize`. The file ends with 1 to 64 zero bytes,
reaching the next **strictly greater** multiple of 64. One file has a
full 64 bytes of padding.

## Loader and instruction boundaries

In overlay 31, the script loader stores the file pointer at
`0x0216ADFC` and passes it to `0x021629E8` at `0x0216AE7C`.
The latter adds 0x200 to the file pointer, then adds the field at 0x20
to obtain the initial script position. It reads dataOffset and dataSize
from 0x24 and 0x2C. At `0x02162A70` it calls `memcpy` from the payload
plus dataOffset rounded down to a 16-byte boundary. The copy length is
dataSize plus the low four bits of dataOffset. The loader advances the
resulting pointer by those same low bits to reach the data.

A linear decode with Capstone in 16-bit x86 mode starting at address
zero consumes exactly codeSize bytes in every file. Across 1,902,922
bytes it yields 765,557 instructions. To check the boundaries, record
each instruction start and collect immediate targets of jumps and
calls, masking the targets to 16 bits. All 92,477 such targets land
on instruction starts within their own script. The editor also checks
11 relative `loop` targets, bringing the total to 92,488. It exposes
208,560 other immediate operands. Rebuilding the original CSVs and
data sections reproduces all 97 compressed scripts byte for byte.
The interpreter's handling of individual instructions and the role
of unk_34 remain open.
