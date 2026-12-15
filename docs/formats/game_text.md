# Game messages and duel dialogue

## Edit a table

The [message tool](../../tools/game_text.py) exports 16 UTF-8 JSON Lines
files from `bin2.pac`. Start with [PAC extraction](pac.md#build-a-rom-from-the-extracted-members).
Export once to a fresh directory, then check the unedited ROM.

```sh
python tools/game_text.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/game_text
python tools/configure.py eur --game-text extract/eur_pac/game_text
ninja pac-sha1
```

Append `--language s` to export just Spanish. Add `--table game` or
`--table dlg` to select one table. Configure accepts any subset of the
16 files. Keep them in their own directory and run configure again
when adding or removing files. To use [card text](cards.md#edit-card-names-and-descriptions)
or [RPG messages](rpg_text.md) at the same time, include those options
in the same configure command.

For example, open `game_s.jsonl`, find ID 3160 and change its `text`.
A synthetic replacement row could look like this.

```json
{"id": 3160, "text": "Nombre de prueba"}
```

Run `ninja pac`. Ninja writes `game_indx_s.bin` and `game_text_s.bin`
under `build/eur/pac/generated/`, then repacks `bin2.pac` and the ROM.
The original pair supplies the ID range, sizes and format tokens.
Keep each ID once, including empty slots. The builder sorts by ID.

### Which file to edit

| Source | Entries per file | Contents |
| --- | ---: | --- |
| `game_<L>.jsonl` | 8,136 for j, e, g, f, i, s, k | Game strings, including menus and three card names |
| `game_r.jsonl` | 7,322 | Additional Japanese table |
| `dlg_<L>.jsonl` | 595 for all eight suffixes | Duel dialogue and card labels |

The seven language codes use the [tutorial codecs](tutorial.md#binary-layout).
The extra `r` files use CP932. Preserve Japanese ruby markup, inline
codes such as `@2` and escaped line breaks such as `\n`. The two
tables contain 69,034 slots in total. The RPG's separate `system`
tables share some strings with `game` but differ at many IDs.

[Card_GetName](../../src/main/card.c) uses these three exceptions to
the regular card name lookup. The corresponding `game_r` slots are empty.

| CID | GAME ID | Decimal ID | Card |
| --- | --- | ---: | --- |
| `0x16F3` | `0xC58` | 3160 | Terrorking Salmon |
| `0x1680` | `0xC59` | 3161 | D.D. Trainer |
| `0x186F` | `0xC5A` | 3162 | Abare Ushioni |

For duel labels, `Card_LoadDialogTexts` reads DLG offsets 500 through
579 and caches strings 500 through 578. The bases for race, attribute,
type and icon are 500, 530, 550 and 570. See the [constants](../../include/card.h)
and `Card_GetTypeText` for the type remapping. `Text_Get(1)` composes
a message from tokens supplied by overlay 3.

### Formatting and limits

Keep percent sequences in their original order within each ID. The
writer compares the original and edited sequences, including `%s`,
`%d`, field widths such as `%02d`, `%%` and single percent signs.
This check covers the observed forms. `Text_FormatString` and
`Text_FormatNumber` replace the first `%s` and `%d` respectively.
`Text_StripCodes` removes an at sign followed by one digit.

- The writer limits DLG blocks to 512 bytes because `Text_Get` uses
  512-byte buffers while composing messages. Leave room for inserted
  names, numbers and other strings. The check applies to each stored
  block individually, before substitution or concatenation.
- Ordinary GAME blocks have a 2,048-byte limit from `CardTextBuffer`.
  Three Japanese originals exceed it. IDs 3761, 3763 and 3766 can
  retain up to their original padded sizes of 2,468, 2,540 and 3,528
  bytes respectively. `GameText_Load` can load the entire pair. Which
  paths use these long strings remains open.
- Limits include termination and padding. Test layout, glyphs and
  expanded messages in the game. Individual screens may have smaller
  buffers or truncate strings.

## Verified binary layout

Each index contains consecutive little-endian 32-bit byte offsets.
The first is zero and the last equals the matching text file length.
A string ends with a NUL and zero padding to a multiple of four bytes.
Even an empty string consumes four bytes. `Text_ReadDialog` and the
on-demand path of `GameText_Get` read eight bytes at `id * 4`, then
read the difference between the two offsets from the text file.
When GAME is already in memory, `GameText_Get` adds the first offset
to the text base. These paths are in [card.c](../../src/main/card.c).
