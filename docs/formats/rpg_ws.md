# RPG script containers

Each of the 97 `.lzws` files in `RPG_SCRIPT_J.pac` has a
[message list](rpg_mes.md) with the same stem. The scripts use LZ10.
The offsets below refer to the uncompressed file.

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
on instruction starts within their own script. This check covers
encoded direct targets only. The interpreter's handling of individual
instructions and the role of unk_34 remain open.
