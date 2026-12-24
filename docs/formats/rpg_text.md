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
  codes such as [the profile alternatives](#profile-alternatives-in-captions) `@M`, `@F` and `@O`.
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

## Dialogue names

**Verified in BYYP.** The [dialogue check](../../tools/check_story_dialogue.py)
walks instruction boundaries in 97 scripts. It resolves 5,796 literal
calls to command 0x882 and 149 to 0x883, including the shorter wrappers
in `debug_bustup_test` and `debug_map_o`. Together the calls use 230
distinct system IDs in the name position. The full
[script replay](rpg_ws.md#replay-file-requests) checks these IDs
against the editor's list.

At 0x02164748, command 0x882 keeps the low halfword of the first
argument. For these literal names the first lookup uses that value
with bit 15 removed. Value 1 has a separate path at 0x02175BEC. At
0x0216480C, command 0x883 removes bit 14 and adds 4,000 if the result
is below 4,000. For example, 0x400B becomes 4,011. For the second
lookup, a set bit 15 on the stored value or a message ID from 5,000
through 5,006 selects the system table. The [dae05 replay](rpg_ws.md#minimap-and-dialogue-in-dae05)
checks both conditions. Other group selection paths remain open.

**Editing rule.** At 0x02176018 the game clears 31 bytes starting at
0x021C9A46. The copy at 0x02176060 includes the terminating NUL.
The editor therefore allows 30 encoded bytes for these names. A
30-byte name occupies 32 bytes in the PAC. The extra alignment byte
is absent from the copy. Count bytes in the target encoding, so 15
two-byte characters already use the full allowance.

Two calls in `debug_map_o` at 0x3213 and 0x341E select system entries
4,011 and 4,019. In six languages their original strings exceed the
cleared area. The writer preserves these longer entries and caps
them at the original padded size. A direct dispatcher replay confirms
that the copy goes past the cleared area. The English name at 4,011
uses 102 bytes before termination. The two calls' reachability in
normal play and the effects on neighboring storage remain open.
The 31-byte clear alone does not establish a safe display width.

## Profile alternatives in captions

**Verified in overlay 31.** The caption update at 0x0217579C reads
from the cursor at box +0x14. When it sees `@`, it calls 0x021751FC
at 0x02175848. That routine consumes the tag letter **and the byte
after it**. It returns the second byte for processing in the same
update. A separate caller at 0x02174798 uses the cursor at +0x48.

| Tag | Visible flag at +0x100 | Font selection at +0xFC |
| --- | --- | --- |
| `@M` | On when bit 20 of `gSaveProfile + 0x54` is clear | Unchanged |
| `@F` | On when the bit is set | Unchanged |
| `@O`, `@0` | On | Restore the configured language, mapping Japanese to 0, Korean to 6 and the other five to 1 |
| `@J`, `@E` | Unchanged | Set 0 or 1 respectively |

For example, `@MA@FB@OC` shows **AC** with the bit clear and **BC**
with it set. While the flag is off, the loop at 0x02175814 consumes
bytes without advancing the screen column. A hidden color command
does not change the ink. Use a character after each branch selector.
In `@M@FA@OC`, the second `@` is the byte returned by `@M`. It
does not open a second branch. On the visible path it occupies a
column without painting a glyph.

Use LF for a line break. A directly read LF or NUL reopens the
visible path. A byte returned by a tag bypasses that check. For
example, with the bit set, `@MA` followed by LF and D displays D on
the next line. With CRLF the CR skips the LF and D stays hidden.
On the visible path CRLF consumes a blank column in this reader.
Keep `@O` when returning to common text.

**Archive evidence.** Across 90,671 decoded RPG strings, 470 contain
`@M` or `@F`. Reading just the tags in those strings gives 435 with
one `@M`, `@F`, `@O` sequence, 33 with two and two with three. They
account for all 507 occurrences of each branch selector and 507 of
the 511 occurrences of `@O`. The [caption replay](rpg_ws.md#profile-alternatives-in-dae05)
checks examples from five languages and a controlled edit in seven.

To isolate the tags, locate each one in the decoded strings and
re-encode the prefix to get its byte offset. Put the cursor just
after `@`, call 0x021751FC with the box and zero, then compare the
returned byte, cursor and visible flag for each profile. This passed
3,042 calls per link on the base and `shift-ov031` builds. The probe
intercepted the three font calls. The full caption replay runs them.

The caption model handles both branches of 394 of these strings.
Classifying the other 76 by the first unsupported command gives
69 starting with `\Na`, five with `\wa` and two with `\It`. These
counts measure parsing coverage. They do not establish which
messages are displayed by this particular reader.

**Open.** Other readers may interpret the same bytes differently.
In particular, preserve numeric tags in system strings. These
observations do not establish how each menu uses them.

## Player name in a caption

**Archive evidence.** Decode the 581 index and text pairs with
[`decode_block`](../../tools/message_text.py) and count `\Na` in each
string. All 2,212 occurrences in 2,199 strings read `\Na0001`. This
includes the 69 strings above. The editor's caption model still stops
at this command.

**Verified in overlay 31.** In French `bad02` message 42 the command
starts at byte 30. Set the cursor at box +0x14 to byte 31, just after
the backslash, and call 0x02174C90 with the box. The branch at
0x02174DB0 reads `a` and 0x02175B74 consumes four decimal digits.
For value 1, 0x02175BEC wraps the name at `gSaveProfile` +0x0D in
`@J` and `@O` if the low three bits at +0x0C are zero. Otherwise it
uses `@E` and `@O`. The box enters mode 5 with a second cursor at
+0x48 pointing to 0x021C9AAC in the base link.

With visibility set, column and delay zero, call 0x02174738 until the
box returns to mode 3. The call at 0x02174798 passes 1 to 0x021751FC,
so the [font tags](#profile-alternatives-in-captions) advance only
the second cursor. The first cursor stays at byte 37.

| Name bytes | Second cursor offsets after each update | Columns used |
| --- | --- | ---: |
| `4D 41 58` with `@E` | 3, 4, 5, 8 | 3 |
| `58 82 A0` with `@J` | 3, 5, 8 | 3 |

The final update consumes the terminator after `@O` and restores the
interface font from bits 8–10 of `gSaveProfile` +0x2438. A CPU probe
checked all 49 pairs of profile and interface languages in the base
and `shift-ov031` links. It intercepted the three font calls and
the draw at 0x02174414. Substituting zero for the argument at
0x02174794 advanced the first cursor and failed the check.

**Open.** Verify the pixels and the return to the surrounding script
before relying on this substitution when editing a full caption.

## Confirmation of system message 451

**Verified for the dae05 caption.** For ordinary text, leave room
for the terminator and one more zero. At 255 encoded bytes, both
profile choices must finish on a full page so that confirmation
reads the terminator itself. The writer models printable glyphs,
`\coNN` colors, LF, CRLF, `\n` and the [profile and font controls](#profile-alternatives-in-captions).
Shorten the message if it uses an unsupported control near the limit.

Even 254 bytes can be too long when the last control hides the
terminator. With 252 copies of A followed by `@M`, the final NUL
at offset 254 is returned by the tag. With the profile bit clear,
confirmation reads offset 255. With the bit set, the loop consumes
that second zero and confirmation reads offset 256. The writer
rejects this edit. With 251 copies, both reads fit.

The copy at 0x021760CC puts the message at 0x021C9CAC. If the last
page ends early, the reader consumes the NUL before waiting. A or B
then reads one more byte at 0x02174AF0. With 254 copies of A this
byte is still zero at offset 255. With 255 copies, confirmation reads
the first A of the adjacent read buffer at 0x021C9DAC. The caption
reopens in mode 3 instead of returning to the map. This happened
in all seven languages on the base and `shift-ov031` links.

When the last glyph fills the page, the reader waits before consuming
the terminator. Confirmation reads zero inside the message and exits.
The writer checks this distinction for system ID 451 only. The limits
of other readers are unchanged.

## Editing limits

- Overlay 31 clears 256 bytes at `0x021C9DAC` before the read. The
  writer limits ordinary messages to 256 bytes including termination
  and padding. All original strings outside `system` fit that size.
  System message 451 also has a [confirmation check](#confirmation-of-system-message-451).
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
