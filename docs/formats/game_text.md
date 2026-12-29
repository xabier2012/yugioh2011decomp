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

### Memory reward

GAME 4019 appears when the player flips the Present 2x Card.
The [triple reward example](rpg_ws.md#match-the-badge-and-captions-to-a-triple-reward)
updates this row in English and Spanish, preserves both offset tables
and changes the corresponding sprite and reward in the same build.

### Card exchange prompt

The [selection screen](../../tools/check_exchange_offer.py) uses GAME
1209 in Japanese with an empty offer and 1210 after reserving a copy.
For other languages 0x0215ED70 selects 1211 regardless of the count.
To reproduce the English edit, replace row 1211 in `game_e.jsonl`.

```json
{"id": 1211, "text": "Pick one"}
```

With the stock pair from `bin2.pac`, the offset of 1211 stays at
12,600. The next two offsets move from 12,616 and 12,644 to 12,612
and 12,640. The edited BG3 header ends at (186, 4) on both draws.
The original ends at (201, 4). The CRC32 of 64 tiles at 0x06218040
changes from 0xECFD4775 to 0x0F77DF16. The return replay checks the
unchanged confirmation at its new offset and restores both files
byte for byte from the original rows.

The [confirmation in overlay 8](rpg_ws.md#card-exchange-and-scene-cleanup)
uses GAME 1212. To reproduce the [Spanish test](../../tools/check_exchange_menu.py)
in `game_s.jsonl`, prefix the text of ID 1211 with `[TEST]` and two
spaces. Replace the next row with this one.

```json
{"id": 1212, "text": "¿Confirmar el canje?"}
```

With the stock index and text from `bin2.pac`, the message occupies bytes
14,060 through 14,099 inclusive. Rebuilding the edited rows moves it to
bytes 14,068 through 14,091 inclusive. The linked renderer ends at (139, 10)
on the first line instead of (77, 22) on the second. The CRC32 of
the 24 × 6 tiles at 0x06210040 changes from 0x9911B2E1 to 0x2F2EC915.
Confirming with A still yields 0x2098 in the controlled draw. Rebuilding
the original rows against the edited pair restores both members
byte for byte. Run the replay on a stock ROM. It supplies the edited
tables in memory and checks the text before screen composition.

### Replay save prompt

After a [duel disconnect](../shift.md#duel-cleanup-and-return-to-setup),
overlay 3 selects ID 1838 for a nonempty replay or 1837 when the
log is too long. Both rows in `game_k.jsonl` are empty in the stock
tables. To test a visible prompt, replace the second row as follows.

```json
{"id": 1838, "text": "저장?"}
```

Run `python tools/check_duel_cleanup.py build/eur` on a stock build
with Unicorn installed. The [test](../../tools/check_replay_prompt.py)
makes this edit in memory, repacks `bin2.pac` and supplies it to the
linked reader. The CP949 record grows from four zero bytes to
`C0 FA C0 E5 3F 00 00 00`. It starts at 20,052 and moves row 1839
from 20,056 to 20,060. The original renders a blank tile buffer.
The edit opens `LC_KOR10.bin` three times, moves the pen from (3, 8)
to (33, 8) and changes the CRC32 of the 8 KiB at 0x06010020 from
0xD8F49994 to 0x1B6EC6E4. The English button fallback stays in effect.
Rebuilding the original rows against the changed archive restores
the entire PAC byte for byte.

The [decision check](../shift.md#duel-cleanup-and-return-to-setup)
also runs the edited prompt with one block less than needed. Accepting
the first prompt selects GAME 2954 and opens `Alart_popupBG.LZ5bg`.
Releasing the stylus on the second button discards the pending replay.
When the save succeeds, the game selects GAME 1839 and opens
`MojiWaku.LZ5bg` for the confirmation.

The first button in the warning opens [space management](../shift.md#replay-space-management).
Overlay 43 formats GAME 2752 with the number of blocks still missing
and 2759 with the used and total blocks. GAME 2753 shows minutes and
seconds for a timed request. The six category names use 2754, 2755,
1376, 3083, 3015 and 2756 in that order. Each has an item count (2757)
and a block count (2758). The help text in 1878 takes the selected
name as a string argument.

The [replay list](../shift.md#replay-list-in-overlay-46) also uses
2756. `ReplayList_DrawLabels` appends a space and a two-digit
one-based number. The English manager page shows Replay 01–06.
In the Spanish phase 19 case, the visible numbers change from
02–07 to 01–06. Each label starts at X = 10 and Y = 20 + 24 × row.

The empty Spanish list selects 1835. In the two-player display path
the game requests 1832, 1833 and 1834 for the opponent heading,
date and turn count. The test records put the second player's
language at +0x11 and name at +0x4E. The four words at +0x224
supply month, day, hour and minute. The Spanish formatter swaps
month and day. The displayed turn is the word at +0x234 plus one.

Y on a nonempty list opens GAME 7350. The [deletion check](../shift.md#replay-deletion-and-return-to-the-duel)
observes `TextPage_DrawOutlined` at destination 0x06214700 with
“Delete this?” in English and “¿Borrar?” in Spanish. After the
manager recovers enough space with time left, overlay 43 uses
2761 in place of 2752. With [zero time](../shift.md#replay-timer-expiry)
it selects 1631 (“Time up.” in English) even when enough blocks
are free. Neither 2761 nor 1631 takes block counts. Entry 2759
still shows the occupied and total blocks.

### New Game warning

The [title warning](../shift.md#existing-profile-warning) uses two
entries in `game_<L>.jsonl` for each of the seven profile languages.
ID 802 asks whether to erase the save. ID 45 reports initialization.
Keep the button names and inline formatting in the warning. The
separate [New Game EX option](../shift.md#new-game-ex) uses ID 7511
to ask about restarting the story while keeping data such as cards.

To check an edit in memory, prefix the Spanish `text` fields of 45
and 802 with `[TEST] ` and rebuild both tables with `game_text.build_files`.
The padded record for 45 grows by eight bytes, moving 802 from offset
0x18F8 to 0x1900. In the overlay 31 CPU test, supplying that pair
to `TitleWarning` in `shift-ov031` delivered both updated pointers
and strings to the text renderer. Rebuilding the original rows restored
both files byte for byte. This test does not measure text fit on screen.

For a separate EX test, start with the original Spanish rows and
prefix 802 and 7511 with `[TEST] `. ID 7511 moves from 0x28CD8 to
0x28CDC. In `shift-ov031`, the EX branch passed the new string to
the renderer at BG0 character offset +0x40. Rebuilding the unedited
rows restored the original index and text.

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
