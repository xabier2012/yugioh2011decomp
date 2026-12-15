# `.pac` archives

Konami's container format for everything under `Data_arc_pac/` (73 archives, 15,491 members in
`BYYP`). [`tools/pac.py`](../../tools/pac.py) rebuilds every archive byte for byte.

Status: **verified** on all 73 archives of `BYYP` (2026-12-15). The single-chunk layout and the
table block head were not in the earlier community write-ups.

## Rebuild an archive

Run `python tools/pac.py verify orig/baserom_eur.nds` to parse, repack and
compare all archives in memory. To edit an existing member, extract into a
fresh directory, edit the file there and pack its directory into a new PAC.
For example, the following commands use the original order of `bin2.pac`.

```sh
python tools/pac.py extract orig/baserom_eur.nds extract/eur_pac
python tools/pac.py pack extract/eur/files/Data_arc_pac/bin2.pac extract/eur_pac/Data_arc_pac/bin2 build/bin2.pac
```

The template supplies names and order. The writer reads all member bytes
from the directory, including any compression headers. Missing files fail
the build. Extra files are ignored. Running `extract` again overwrites edits.
The directory workflow also reproduced all 73 original archives exactly.

## Build a ROM from the extracted members

After [setup](../../INSTALL.md), run the extraction command above once
if you do not already have `extract/eur_pac/`. Keep a backup of edits.

```sh
ninja pac-sha1   # check the full ROM before editing
ninja pac        # package intentional edits after changing a member
```

The output is `build/eur/pac/yugioh2011_eur.nds`. This target uses the
[mod link](../shift.md) so you can combine code and data edits. It builds
the 73 archives under `build/eur/pac/files/Data_arc_pac/`, copies the
other four NitroFS files unchanged and points a separate ROM configuration
at that tree. It never writes to the member directories. The regular
`ninja sha1` and `ninja mod` targets still use the original archives.

Ninja tracks the original member list. Changing a member rebuilds its
archive and repackages the ROM. If a member is missing, restore the file
from a separate extraction. The full unedited build passes the same BYYP
SHA-1 check as the regular ROM.

To supply a generated member from an editable table, see
[card properties in CSV](cards.md#edit-card-properties-in-csv). For a single
archive, `pack --replace path/to/card_prop.bin` substitutes that file for
the member with the same name. Repeat `--replace` for additional members.
Each name must occur in the template and may be replaced only once.

To rebuild all 305 members of `deck.pac` together, use
[`--decks` with a JSON Lines file](cards.md#edit-decks).
For the six lists in `bin.pac`, use
[`--limits` with a directory of JSON files](cards.md#edit-a-list).

## Layout

All integers are little-endian. The archive is made of 0x200-byte blocks.

### Name area

Starts at offset 0. Every name block begins with a 3-byte header:

| Case | Header | Meaning |
| --- | --- | --- |
| Names and table share one block | `{u16 used_bytes, u8 0}` | `used_bytes` = header + entries + terminating zero |
| Separate table | `{u16 0, u8 N}`, repeated at the start of each name block | N counts only name blocks and can be 1 |

Five archives, including `CharaMake.pac`, have a single separate name block.
The name entries fit but the table would overflow. Each block reserves a
zero length byte after the last entry. In 14 places the next name would
fit exactly without that byte and starts a new block instead.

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
    u16 count;   // 0xFFFF when another block follows, otherwise the final count
    u32 zero2;
    struct { u32 offset; u32 size; } entries[count];
};
```

Entries are in the same order as the names. Each nonfinal block holds 63
entries. `Pac_GetIndex` checks the continuation marker at 0x020244b6 and
substitutes 63 at 0x020244e2. The writer uses a literal 63 for a full
final block, a boundary case that does not occur in BYYP.

### Data

Starts at the first 0x200 boundary after the last table block. Offsets are relative to that
point. Members appear in table order, zero-padded to the next 0x200 boundary,
including the last member. Many members are LZ10-compressed (first byte `0x10`,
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
- The writer rejects indexes larger than the game's 64-block pool. The
  original reader allocates separate cache blocks even for a shared on-disk block.
