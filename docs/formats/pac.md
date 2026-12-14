# `.pac` archives

Konami's container format for everything under `Data_arc_pac/` (73 archives, 15,491 members in
`BYYP`). Implemented by [`tools/pac.py`](../../tools/pac.py), which parses every archive in the
ROM without errors.

Status: **verified** on all 73 archives of `BYYP` (2026-12-13). The single-chunk layout and the
table block head were not in the earlier community write-ups.

## Layout

All integers are little-endian. The archive is made of 0x200-byte blocks.

### Name area

Starts at offset 0. Every name block begins with a 3-byte header:

| Case | Header | Meaning |
| --- | --- | --- |
| Names fit in one block | `{u16 used_bytes, u8 0}` | `used_bytes` = header + entries + terminating zero |
| Names need N blocks | `{u16 0, u8 N}`, repeated at the start of each of the N blocks | |

After the header come entries until a zero length byte or the end of the block:

```c
struct PacName {
    u8 length;
    u8 check;          // XOR of all name bytes
    char name[length]; // not NUL-terminated
};
```

### Offset table

Starts at `used_bytes` (single-block case) or at `N * 0x200` (multi-block case). It is a series
of blocks, each ending on a 0x200 boundary:

```c
struct PacTableBlock {
    u16 zero;
    u16 count;   // 0xFFFF: full block of 63 entries; otherwise the number of entries
    u32 zero2;
    struct { u32 offset; u32 size; } entries[count];
};
```

Entries are in the same order as the names.

### Data

Starts at the first 0x200 boundary after the last table block. Offsets are relative to that
point, and each member is 0x200-aligned. Many members are LZ10-compressed (first byte `0x10`,
then a 24-bit decompressed size), often recognizable by an `lz` in the name
(`*.lzncgr`, `*.lz5bg`, ...).

## How the game reads them

Verified from the code in `src/main/pac_*.c` and the not-yet-matched functions next to it
(2026-12-14).

- A path is normalized first (`Pac_NormalizePath`): at most 0x7F characters, lower case (the
  MSL map, ASCII only), `\` turned into `/`, no leading or trailing `/`.
- Everything before the last `/` is the directory. It selects the archive
  `Data_arc_pac/<dir>.pac`; with no directory the name is `Data_arc_pac/root`, which does not
  exist in `BYYP`, so every path the game looks up has a directory. The directory is lower
  case by then, so the file system lookup is case-insensitive (`CALC2D.pac`).
- The directory is hashed (`Pac_HashDir`): 0 for none or `/`; otherwise start at `0xFFFFFFFF`
  and, for each signed character `c`, `hash ^= c << shift; shift = (shift + 7) % 24`.
- Indexes are cached in memory: 32 slots `{hash, lastUse, names, table}` and a pool of 64
  blocks of 0x200 bytes for their name and table areas, read straight from the archive.
  The first field of each cached block is rewritten to chain the blocks of one archive
  (0xFF ends the chain). When the pool is full, the least recently used index is dropped.
- When an index is loaded, every entry offset is turned into an absolute ROM offset: the
  archive's ROM offset plus 0x200 (single-block case) or `(table blocks + name blocks) * 0x200`.
- A lookup compares the XOR check byte first, then the name; the entry's position `n` is found
  in table block `n / 63`, slot `n % 63`.

## Notes

- Member names may contain characters that Windows forbids (`wifi_record_obj_?.lzncgr` in
  `WiFiRanking.pac`); `tools/pac.py` writes them as `%3F`.
- Writing archives back (for mods) is not implemented yet. The XOR check byte and the 0x200
  alignment are the only derived values.
