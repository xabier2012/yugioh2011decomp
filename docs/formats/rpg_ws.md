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
Each script has two editable files.

* `code.csv` lists instructions at byte offsets from the start of the
  code. Edit the **value** column. Keep every offset exactly once with its
  original instruction text. Row order is free. The tool uses the
  extracted script as a template for the encoding of each instruction.
* `data.bin` contains the separate data section, with no header or
  alignment bytes. Keep its size unchanged. The tool preserves offsets
  but cannot check the meaning of individual data references.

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
