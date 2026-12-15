# RPG messages

## Edit a message

The [message tool](../../tools/rpg_text.py) exports 83 groups in seven
languages. Each UTF-8 JSON Lines file supplies a pair of members, one in
`RPG_SCRIPT_MES_IDX.pac` and one in `RPG_SCRIPT_MES_TXT.pac`. There are
12,953 entries per language, including empty slots and system messages.
Of those, 6,251 belong to the `system` group. Its entries overlap with
the game text in `bin2.pac`, but even at matching IDs the strings can
differ. Editing one archive pair leaves the other copy unchanged.
For the separate `.lzmes` files in `RPG_SCRIPT_J.pac`, see
[Japanese RPG script message lists](rpg_mes.md).

Start from the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Export once to a fresh directory. Check the original data before editing.

```sh
python tools/rpg_text.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_text
python tools/configure.py eur --rpg-text extract/eur_pac/rpg_text
ninja pac-sha1
```

Append `--language s` to the export command for Spanish alone. You can
also put just the files you want to edit in a separate directory and
pass that directory to `--rpg-text`. Rerun configure when you add or
remove files. To combine several editing options, supply them together
in one configure command.

Open `bad01_s.jsonl` and edit the `text` value of an existing row.
Here is a synthetic example.

```json
{"id": 1, "text": "¿Seguimos?\nVamos."}
```

- Keep each ID exactly once within its file. IDs start at zero. Row
  order does not matter. Keep empty entries unless you mean to fill them.
- Use `\n` for line feeds and `\r` for carriage returns. Preserve inline
  codes such as `@M`, `@F` and `@O`. Their exact meanings remain open.
- The [same codecs as tutorial dialogue](tutorial.md#binary-layout)
  reproduce all 90,671 original records. The writer rejects embedded
  NULs and characters that do not round-trip through the target codec.

Run `ninja pac`. For this edit Ninja rebuilds `bad01_idx_s.bin` and
`bad01_txt_s.bin` under `build/eur/pac/rpg_text/`, repacks both archives
and rebuilds the ROM. A JSON response file lists the replacements for
each archive so all 581 pairs can be enabled on Windows. The original
index supplies the entry count and per-entry size limits.

## Layout and reader evidence

Each index is a sequence of little-endian 32-bit byte offsets into its
matching text file. The first is zero. Each subsequent offset is the
end of the preceding block, including its padding. The final offset
equals the text file length. Each block contains one NUL-terminated
string padded with zeroes to a multiple of four bytes. An empty string
occupies four bytes. Neither member is compressed.

In BYYP overlay 31, the routine at `0x02175C60` constructs paths using
`%s_Idx_#.bin` and `%s_Txt_#.bin`. It selects the current group or
`system`. At `0x02175D30`, [File_ReadPart](../arm9_main.md) reads
eight bytes from the index at `id * 4`. At `0x02175D94` it reads
the text starting at the first offset for the difference between the
two offsets. Overlay 37 uses the same calculation at `0x0214D504` for
`system` messages.

## Editing limits

- Overlay 31 clears 256 bytes at `0x021C9DAC` before the read. The
  writer limits ordinary messages to 256 bytes including termination
  and padding. All original strings outside `system` fit that size.
- In overlay 37, `0x0214EC58` reserves 64 bytes on the stack, reads
  labels into that space and copies each into a 64-byte slot. The
  writer uses this smaller limit for the 18 system IDs listed at
  `0x0215071C`.
- Across the seven languages, 142 original system strings exceed 256
  bytes. The largest occupies 3,528 bytes. For those entries the
  writer permits up to the original padded size. Overlay 37 also
  loads the entire pair with `File_Load` at `0x0214D374` and
  `0x0214D38C`. Which readers consume each long string remains open.

These are editing safeguards inferred from the readers and original
data. Check display width, glyphs and any additional limits imposed by
individual screens in the game.
