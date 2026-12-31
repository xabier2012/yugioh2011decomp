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

Use `--group hom01` to export the seven files for Klaus's home scene.
The group name must match exactly. Combine it with `--language s` to
edit only the existing Spanish rows. Adding a new ID needs all seven
files. With no group selected, `--language s` exports every Spanish
table. Pass the selected directory to `--rpg-text`. Rerun configure when you add or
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

For [story prices](rpg_ws.md#prices-in-dialogue), update the literal
amount in each language as well as the script comparison and deduction.
The five hint purchases in `bar01` share message 178. The original
Korean entry is empty.

### Purchase menu labels

To edit the [nine offers](rpg_ws.md#prices-in-dialogue), copy just
`system_e.jsonl` and `system_k.jsonl` from the export to a fresh
directory. Pass that directory to `--rpg-text`. Change the English
`text` fields below. The five hint offers share entry 317 and the
same two options as the save prompt. The four fortune menus use
301, 371 and 356.

| ID | Replacement |
| ---: | --- |
| 301 | Choose a service. |
| 317 | Would you like a clue? |
| 356 | Return to the map |
| 371 | Ask about your future |

In Korean entry 317 change the single space to two spaces. The
menu renderer at 0x02006394 skips glyph lookup for a space. At
0x020063B8 it adds six pixels to the pen even in Korean. The test
compares the full tile page, including the space before the next glyph.

```sh
ninja pac
python tools/check_story_prices.py build/eur --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_story_save_menu.py build/eur --all-languages --rom build/eur/pac/yugioh2011_eur.nds
```

Only three PAC members changed. The English text grew from 122,388
to 122,404 bytes and its index changed. The extra space fit in the
Korean entry's padding. Its text changed at the same size of 52,192
bytes and the Korean index stayed identical. Both checks passed on
the base, `shift-ov028`, `shift-ov031` and `shift-handoff` links.
Save both original JSONL files again and run `ninja pac-sha1`.
Check that both language pairs rebuild.

### Save prompt labels

To test the [save prompt](rpg_ws.md#purchases-and-the-save-prompt),
put a copy of `system_e.jsonl` alone in a fresh directory and configure
with that directory as the argument to `--rpg-text`. Change only the
`text` fields of 302, 350 and 351 to `Save?`, `SAVE` and `LATER`.
Use short, plain labels on one line. These system strings can be shared
with other menus.

```sh
ninja pac
python tools/check_story_save_menu.py build/eur build/eur/shift-ov028 build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds
```

With those values, only `system_idx_e.bin` and `system_txt_e.bin`
changed. The text member grew from 122,388 to 122,396 bytes. The
replay checked the new glyphs and all three exits in five scripts on
each link. To restore the original ROM, save the original rows again
and run `ninja pac-sha1`. Copying back a file with its old timestamp
can leave Ninja using the edited binaries. If that happens, save the
restored JSONL again and check for the `RPG TEXT` step in the build.

## Layout and reader evidence

Each index is a sequence of little-endian 32-bit byte offsets into its
matching text file. The first is zero. Each subsequent offset is the
end of the preceding block, including its padding. The final offset
equals the text file length. Each block contains one NUL-terminated
string padded with zeroes to a multiple of four bytes. An empty string
occupies four bytes. Neither member is compressed.

In BYYP overlay 31, [StoryCaption_LookupInsertion](../../src/ov031/story_caption_lookup.c)
at `0x02175C60` constructs paths using
`%s_Idx_#.bin` and `%s_Txt_#.bin`. It selects the current group or
`system`. At `0x02175D30`, [File_ReadPart](../arm9_main.md) reads
eight bytes from the index at `id * 4`. At `0x02175D94` it reads
the text starting at the first offset for the difference between the
two offsets. Overlay 37 uses the same calculation at `0x0214D504` for
`system` messages.

## Add new dialogue at home

Give Klaus a new victory line without replacing any other conversation.
To keep his original line on both paths and add a second one,
use [append mode](rpg_ws.md#append-a-translated-line-after-a-win).
To offer a new line only when the player asks, follow the
[localized hint example](rpg_ws.md#write-a-localized-hint) instead.
This example reads [the saved race variable](rpg_ws.md#save-a-victory-variable)
after Continue. The checks prepare two saves directly at home. Start
from the original finish rule, timer and race script.

1. [Export the RPG messages](#edit-a-message) and [export the scripts](rpg_ws.md#edit-script-operands-and-data).
   Use existing exports if you already have them. The text directory
   needs all seven `hom01_*.jsonl` files. Create `hom01_extra.csv` in
   that directory with the following UTF-8 content.

   ```csv
   id,j,e,g,f,i,s,k
   149,お見事！,Great win!,Toller Sieg!,Belle victoire !,Bella vittoria!,¡Gran victoria!,멋진 승리!
   ```

2. In the script export, put the following lines in
   `RPG_SCRIPT_J/hom01.lzws/message_if.csv`. The [condition](rpg_ws.md#choose-a-line-by-saved-value)
   keeps line 52 unless variable 79 equals 0x5A3C. It leaves the
   original call to line 120 at 0x3DC6 alone.

   ```csv
   call,speaker,message,variable,equals,replacement
   0x3be5,0xc9,52,79,0x5a3c,149
   ```

3. Configure both editors together after adding the files. Subsequent
   row edits only need `ninja pac`. Run the following checks with the
   exact example and no other edits.

   ```sh
   python tools/configure.py eur --rpg-text extract/eur_pac/rpg_text --rpg-ws extract/eur_pac/rpg_ws
   ninja pac
   python tools/check_story_home.py build/eur --new-rom build/eur/pac/yugioh2011_eur.nds
   python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --new-rom build/eur/pac/yugioh2011_eur.nds
   ```

4. Leave only the headers in both CSV files and run `ninja pac-sha1`.
   Rerun configure if you remove a file.

**Authoring limits.** Use a separate table per group. Append consecutive
IDs from 149 in `hom01`, [278 in `crs01`](#add-a-victory-line-for-west)
or [45 in `bik01`](rpg_ws.md#choose-a-reply-by-dp-balance) through 4999. Higher IDs can select system
messages. Each row needs seven nonempty translations in header order.
An optional [speed prefix](#set-the-speed-of-one-translation) can precede
the plain text. The body cannot contain line breaks, `@` or backslashes. Keep each
translation within 254 encoded bytes to leave room for the terminator
and confirmation. [Check wrapping and glyphs](#preview-a-translation-before-rebuilding) before packing. Only
ordinary local speakers can use new IDs. The writer rejects speaker
1 and speakers with bit 15 set for these additions.

**Verification.** Each new message adds a four-byte end offset and
a padded string per language. The first 600 index bytes and every
original string stay intact in this example. The [ARM check](../../tools/check_story_home.py)
compares all NitroFS files, follows both branches and runs the linked
0x882 reader on 52, 120 and 149 in all seven languages with file
transfers intercepted. For ID 149 the reader requests eight bytes
at index offset 596. The Korean originals for 52 and 120 are empty.

The [melonDS check](../../tools/check_melonds_race.py) uses the linked
save writer to place the player west of Klaus. Continue shows the
original English line with variable 79 at zero and “Great win!” with
0x5A3C on the same ROM. Add `--language SP` to the melonDS command
to check the original Spanish line and “¡Gran victoria!” instead.
This isolates the conversation. To verify the
race, the save point and Continue together with the existing line 120,
use the [separate race example](rpg_ws.md#choose-a-line-by-saved-value).

### Preview a translation before rebuilding

With a matching link and the CSV from step 1 you can try a new line
without editing the script or packing a ROM. Use a fresh output directory.

```sh
python tools/check_story_home.py build/eur --table extract/eur_pac/rpg_text/hom01_extra.csv --message 149 --preview ../klaus-preview
```

Open `hom01_149_s_1.png` for the first Spanish page. Each file shows
the bottom 56 pixels of the text layer at native width. The preview
uses a high-contrast palette and omits the portrait, frame and scenery.
The command prints the horizontal advance of each row. Omit `--preview`
to check wrapping without writing files.

- Change the seven translations and rerun. To try another row, append
  the next consecutive ID and select it with `--message`.
- Each column advances six pixels. “¡Gran victoria!” advances 90.
  A row wraps after reaching 40 columns and three rows fill a page.
  With Latin letters, 120 fit on one page and 121 need two. The game
  checks the limit **after** drawing. A wide glyph starting at column
  39 can take the row to 246 pixels. Inspect that edge in the preview.
- Once you choose a row, use the same ID in step 2. After `ninja pac`,
  add `--new-rom build/eur/pac/yugioh2011_eur.nds` to the table command
  to compare the entire NitroFS against those edits. The melonDS check
  uses the exact example in step 1.

The tool builds the condition and text archives in memory and temporary
files. The linked ARM renderer reads the selected message, draws the
glyphs and shadows, waits for confirmation and resumes at 0x3BE8.
The check compares each draw with the font sheets and reads the tiled
4bpp page before the game clears it. File transfers and unrelated map
updates are intercepted. The advances measure cursor movement, which
includes spaces, and can exceed the width of the visible ink.

### Set the speed of one translation

Use the [Klaus example](#add-new-dialogue-at-home) through step 3
with the original C settings. Run the table preview once with the
plain row. Change only the English cell of `hom01_extra.csv` to
`\sp02Great win!` and keep the condition in `message_if.csv`.

```csv
id,j,e,g,f,i,s,k
149,お見事！,\sp02Great win!,Toller Sieg!,Belle victoire !,Bella vittoria!,¡Gran victoria!,멋진 승리!
```

```sh
ninja pac
python tools/check_story_home.py build/eur --table extract/eur_pac/rpg_text/hom01_extra.csv --new-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --paced-rom build/eur/pac/yugioh2011_eur.nds
```

The English line takes **23 printing updates** to reach confirmation
instead of 33. The ten glyphs still advance 60 pixels. All seven
preview images and the other six update counts stay identical.
The ARM replay supplies the initial interval of 3, checks the cursor,
counter, pixels and tick requests, then follows the return to the
script. Counts exclude time waiting for the player. The Windows
melonDS check uses two temporary saves and verifies lines 52 and 149
and the return to the map after a tap. It does not measure timing.
Restore the CSV headers as in step 4.

Each new translation in `hom01_extra.csv`, `crs01_extra.csv` or
`bik01_extra.csv` accepts
one leading `\spNN` with two ASCII digits. The prefix takes five of
the 254 encoded bytes, leaving 249 for the body. A third digit is
ordinary text. The [global C cap](rpg_ws.md#speed-up-story-dialogue)
can shorten a requested interval. Leave the cap disabled for the preview.

| Prefix | Printing with no input |
| --- | --- |
| None | Use the initial interval of three updates. |
| `\sp00` | One update per glyph without a tick request. |
| `\sp01` to `\sp04` | First glyph on update 3, then one glyph every 1 to 4 updates with ticks. |
| `\sp05` to `\sp99` | First glyph on update 3 + NN, then one every NN updates with ticks. |

At 0x02174D90, overlay 31 calls 0x02175AE0 to read two digits and
stores the interval at box +0x28. At 0x021758E4 the reader calls
itself while the old counter is still 3. The nested update increments
it to 4. If that is too early to draw, the outer call resets the
counter, so the first glyph waits a full interval. In ARM, `\sp04AB`
reaches confirmation in 11 updates, `\sp05AB` in 18 and `\sp99AB` in
300. The terminator also takes an interval unless the last glyph
fills the page exactly.

## Add a victory line for West

Try a new line after Toru's race without replacing message 103.
The seven `crs01` indexes each contain 278 messages and a final offset.
The first new ID is 278. The table for Klaus starts at 149 and belongs
to a different script. You can build both edits together. Each CSV
feeds only its own seven index and text pairs and its own script.
The single-scene ROM checks reject unrelated edits, so run those
examples separately.

1. With the [text export](#edit-a-message) and a matching build, create
   `crs01_extra.csv` alongside all seven `crs01_*.jsonl` files.

   ```csv
   id,j,e,g,f,i,s,k
   278,速いね！,What a finish!,Was für ein Finish!,Quelle arrivée !,Che finale!,¡Qué final!,멋진 결승이야!
   ```

2. [Preview](#preview-a-translation-before-rebuilding) the seven translations
   before changing the script. Pick a fresh output directory. The Spanish
   page is `crs01_278_s_1.png`.

   ```sh
   python tools/check_story_west.py build/eur --table extract/eur_pac/rpg_text/crs01_extra.csv --preview ../west-preview
   ```

3. In the [script export](rpg_ws.md#edit-script-operands-and-data), put
   the following in `RPG_SCRIPT_J/crs01.lzws/message_if.csv`. Keep
   `before_message.csv` empty apart from its header. The
   [victory write](rpg_ws.md#save-a-victory-variable) uses the same call.

   ```csv
   call,speaker,message,variable,equals,replacement
   0x4c3c,0xdb,103,8,1,278
   ```

4. For the emulator test only, apply the [row 120 finish](race.md#finish-on-the-opening-straight)
   in C and leave the timer at 180 seconds. Start from otherwise unchanged
   exports and keep your other build options. Run these commands with
   the exact example.

   ```sh
   python tools/configure.py eur --rpg-text extract/eur_pac/rpg_text --rpg-ws extract/eur_pac/rpg_ws
   ninja mod pac
   python tools/check_story_west.py build/eur/mod --new-rom build/eur/pac/yugioh2011_eur.nds
   python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --west-rom build/eur/pac/yugioh2011_eur.nds
   ```

   The emulator wins twice with temporary English saves. Toru speaks
   first both times. West gives the original reply in the control and
   “What a finish!” in the edited ROM. Both reach the next day.

5. Restore the finish rule and leave just the headers in the two CSV
   files. Run `ninja mod pac-sha1`. Restore your original configuration
   and run `ninja sha1`.

**What the condition tests.** Variable 8 already holds the outcome.
A win (1) takes the call at 0x4C3C. The new block at 0x880B checks
the result and supplies message 278 to speaker 0xDB. A timeout (2)
bypasses this call altogether and still uses 104 and 105. Result 0
skips both exchanges.

The [ARM check](../../tools/check_story_west.py) starts before the
result switch, checks the save bytes and follows the return to 0x4C3F
on a win. It separately enters the call with a non-winning value to
exercise the fallback to 103. It reads both messages in all seven
languages and renders all seven new translations with file transfers
intercepted. The original Korean 103 is empty. The reader fetches
eight bytes at index offset 1112 for 278. The extended index occupies
1120 bytes. The packed check compares the entire NitroFS with the three
expected archive changes.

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
through 5,006 selects the system table. IDs of 7,011 or higher also
select that table in the initializer. This does not imply a valid entry. The [dae05 replay](rpg_ws.md#minimap-and-dialogue-in-dae05)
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

## Change one dialogue color

Set `CAPTION_COLOR_05` to 15 in
[story_caption_command.c](../../src/ov031/story_caption_command.c).
Every `\co05` in the overlay 31 field reader now selects the usual
foreground. Other color commands keep their own indices. This affects
all messages using that command in this reader. To change only one
message, [edit its text](#edit-a-message) instead.

The reader takes two decimal digits after `co` and stores a color
index at caption offset 0x20. The shadow is drawn separately with
index 8. The example changes only the foreground of the middle A.
The first A starts with the normal index 15. The last A explicitly
restores it.

Copy just the exported `hom01_e.jsonl` into a fresh `../color-test`
directory. Replace record 52 with this JSON line.

```json
{"id": 52, "text": "A \\co05A \\co15A"}
```

On Windows use melonDS 1.1 with the same temporary message in both
builds. Both checks use isolated English saves at home. Restore your
original configure options at the end.

```sh
ninja sha1 shift-ov031
python tools/check_story_color.py build/eur/shift-ov031
python tools/configure.py eur --rpg-text ../color-test
ninja mod pac
python tools/check_story_color.py build/eur/mod --packed build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
# Set CAPTION_COLOR_05 to 15.
ninja mod pac
python tools/check_story_color.py build/eur/mod --color 15 --packed build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
# Restore CAPTION_COLOR_05 to 5.
python tools/configure.py eur
ninja sha1 mod pac-sha1
```

The ARM replay compares the cursor, color, glyph calls, tile pixels
and script continuation for both appearance bits. It includes a
hidden command, a player name, a line break and a timed pause. Direct
reader calls check the numeric fields separately, including 00 and
99. A successful parse does not make every number a valid palette
index. The screen check compares foreground and shadow masks, then
presses A and checks the map. In melonDS 1.1 the original middle A
was cyan (0, 251, 251). Both outer letters were white (251, 251, 251)
with black shadows. After the change all three letters were white.
The reader grows from 1,388 to 1,400 bytes on the mod link. Its
decimal divisors move from 0x02181008 to 0x02181014.

The reader also handles speed, sound requests, names, item and card
text, decimal values and duel records. Record commands start with
uppercase D, T, R or X and take a lowercase w, l or d. D and R use
single records. T and X look up a pair by deck and fall back to row
zero if absent. The three selectors read successive bytes of the
record. The displayed value has two digits and stops at 99. The ARM
test uses synthetic records. Do not send unknown command prefixes
to the game. The original handler loops indefinitely on them.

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

The caption model parses both branches of all 470 messages. The
first 394 need no expansion. Another 69 use the [player name](#player-name-in-a-caption),
five have timed pauses and two need a system string. To reproduce
the count, decode the 581 index and text pairs with `decode_block`,
keep messages containing `@M` and exhaust `caption_updates` with
each profile bit. Use `player=("e", b"MAX")` and the unpadded bytes
of system entry 196 in the message language for `system`. The 940
paths include 420 wait ticks. Only a subset has been
[replayed through the interpreter](rpg_ws.md#timed-pauses-and-team-names).

**Open.** Other readers may interpret the same bytes differently.
In particular, preserve numeric tags in system strings. These
observations do not establish how each menu uses them.

### Choose a caption branch

In [story_caption_tick.c](../../src/ov031/story_caption_tick.c),
set `CAPTION_PROFILE_BRANCH` to choose which text the field caption
reader shows. This affects every line that passes through
`StoryCaption_ReadTag`. For a change to just one line, edit its
[message text](#edit-a-message) instead.

| Value | Selection | `@MA@FB@OC` with bit 20 clear | With bit 20 set |
| --- | --- | --- | --- |
| `(-1)` | Follow the profile | AC | BC |
| `0` | Always use `@M` | AC | AC |
| `1` | Always use `@F` | BC | BC |

The reader changes the box's visibility flag. The saved appearance
word stays intact. The same code reads from the main cursor at +0x14
or the insertion cursor at +0x48. Both consume the byte following the
tag. Keep `@O` before the common ending to restore visibility and the
configured font.

```sh
ninja sha1
python tools/check_story_tags.py build/eur
# Set CAPTION_PROFILE_BRANCH to 0.
ninja mod
python tools/check_story_tags.py build/eur/mod --branch M
# Set CAPTION_PROFILE_BRANCH to 1.
ninja mod
python tools/check_story_tags.py build/eur/mod --branch F
# Restore CAPTION_PROFILE_BRANCH to (-1).
ninja sha1 mod
python tools/check_story_tags.py build/eur/mod
```

The ARM replay supplies five lines in memory for each profile bit.
It compares cursors, visibility, font loads, drawn glyphs, pixels,
the appearance word and the next command in Klaus's conversation.
The samples include a direct line feed, a line feed returned by a tag,
font switches and a player name. Sound dispatch is intercepted.

For a Windows melonDS check, copy just the exported `hom01_e.jsonl`
to a fresh directory such as `../caption-test`. Set the text of ID 52
to `@MA@FB@OC`. Start with the original setting, then repeat the build
and check with the same data and the forced branch.

```sh
python tools/configure.py eur --rpg-text ../caption-test
ninja mod pac
python tools/check_story_tags.py build/eur/mod --packed build/eur/pac/yugioh2011_eur.nds --melonds /path/to/melonDS.exe
# Set CAPTION_PROFILE_BRANCH to 1.
ninja mod pac
python tools/check_story_tags.py build/eur/mod --branch F --packed build/eur/pac/yugioh2011_eur.nds --melonds /path/to/melonDS.exe
# Restore (-1) and the original configure options.
python tools/configure.py eur
ninja sha1 mod pac-sha1
```

The temporary home save shows **AC** with the original setting and
**BC** with the forced choice. The test compares text and shadow
pixels with the ARM replay, presses A and checks the return to the
map. Other menu readers may interpret these tags differently.

### Move the dialogue body

In [story_caption_position.c](../../src/ov031/story_caption_position.c),
set `CAPTION_LEFT` to 6 and `CAPTION_TOP` to 138 to move the text two
pixels left and two down. This applies to body text and insertions,
including the player name. The [speaker](../../src/ov031/story_caption_draw.c)
stays at its own coordinates.

| Position in pixels | Original | Edited |
| --- | --- | --- |
| First character | (8, 137) | (6, 139) |
| Its shadow | (9, 138) | (7, 140) |
| Start of the third row | (8, 169) | (6, 171) |
| Speaker | (8, 117) | (8, 117) |

The origin is measured before the drawing call adds one pixel to Y.
The position helper adds six pixels per column and sixteen per row.
The reader wraps **after** it draws. A double-width glyph can start
in column 39. Allow twelve pixels and a one-pixel shadow there. The
page is 256 pixels wide and the dialogue clear starts at Y = 136.
Keep the third row and shadow within the cleared area. These examples
do not establish safe margins for all possible font edits.

```sh
ninja sha1
python tools/check_story_tags.py build/eur --origin 8 136
# Set CAPTION_LEFT to 6 and CAPTION_TOP to 138.
ninja mod
python tools/check_story_tags.py build/eur/mod --origin 6 138
# Restore 8 and 136.
ninja sha1 mod
python tools/check_story_tags.py build/eur/mod --origin 8 136
```

The ARM check compares both draws and the full tile page, including
a three-row message and a Japanese glyph starting in column 39.
It calls the speaker renderer separately with the field coordinates
and checks that it restores the font mode. The individual glyph
renderer at 0x02174414 still uses the original object. In Latin mode
it replaces bytes B7, BC and BD with 95, 8C and 9C in the message
buffer before drawing.

For a visual check, reuse the short [Klaus line](#choose-a-caption-branch)
with the profile choice at its default. Rebuild with `ninja mod pac` for
each origin. Append `--packed build/eur/pac/yugioh2011_eur.nds --melonds /path/to/melonDS.exe`
to each `build/eur/mod` check. The Windows driver compares text and
shadow pixels, samples the rightmost 48 pixels of the dialogue area
for the animated prompt, then checks the return to the map. Compare
the printed frame checksums as sets because the animation may start
at different phases. Restore the original configure options and run
`ninja sha1 mod pac-sha1` after the test.

### Timed pauses and system strings

**Verified in overlay 31.** Seven profile messages use the following
commands. Offsets count bytes from the start of the message to the
backslash.

| Command | Message | Language and offset |
| --- | --- | --- |
| `\wa060` | `dae05` 542, `spi07` 81 | Italian 23, French 19 respectively |
| `\wa030` | `man10` 31 | French 35, Italian 29, Spanish 40 |
| `\It00` | `std04` 61, `tow04` 61 | French 30 in both |

**Wait.** The [caption update](rpg_ws.md#shorten-pauses-inside-dialogue) can cap these waits from C. With the original settings, start 0x0217579C in mode 3 with +0x14 pointing at the
backslash, +0x100 set to 1 and zero delay. The handler at 0x02174EBC
uses 0x02175B18 to read three digits into +0x30. The recursive
update consumes the first tick. For `\wa030`, the first return
leaves 29 and the thirtieth leaves zero. The cursor stays six bytes
past the backslash through that last tick. This held for all five
messages with bit 0 of 0x0215B928 clear or set (base addresses).
A zero duration continues to the next character in the same update.
Adjacent waits add their durations. A hidden branch skips the command.

The last field of [`caption_updates`](../../tools/rpg_text.py) is
`None` outside a wait and counts down to zero during a wait. For
example, `list(caption_updates("e", br"\wa002Z"))` gives two updates
at body offset 6, with counters 1 and 0, followed by Z and the
terminator. The shorter `caption_frames` and `caption_steps` views
retain each update and omit the counter.

**System lookup.** Call 0x02174C90 with the cursor just after the
backslash. The branch at 0x02174EF0 consumes `t` and two digits,
writes 3 to +0x120 and calls 0x02175C60. With +0x10C set to -1,
the reader replaces it with 10 and requests eight index bytes at
offset 40. Starting at 9 or 10 selects that entry directly.
Changing the command to `\It99` leaves those choices unchanged.

The probe served the two `File_ReadPart` requests from the French
`system` index and text members. Both messages entered mode 5 with
+0x48 pointing at the selected string in 0x021C9BAC and +0x14 five
bytes past the backslash. These isolated checks passed on the base,
`shift-ov031` and `shift-handoff` links.

Pass the selected bytes without a terminator as `system` to the model.
The mode 5 reader at 0x02174738 starts drawing on the same update.
The inserted text has its own cursor with no player-name prefix or
font reset. The body cursor stays fixed until mode 3 resumes. An
empty entry consumes one update. A page break discards the rest of
the insertion. The model rejects embedded NULs, inserts of 256 bytes
or more and unmodeled tags in the inserted text.

In `std04`, [command 0x889](rpg_ws.md#timed-pauses-and-team-names)
sets the selector before 0x882. The French `tow04` string at the same
index is byte-identical. Its caller remains open.

**Inventory.** Across all 90,671 messages, 274 contain 304 three-digit
waits (42 of 030, 238 of 060 and 24 of 120). A further 209 messages
contain one `\It00` each. Both profile settings parse for the union
of these messages and those containing `@M` (946 distinct entries)
with the sample inputs above. This count assumes a supplied system
string and does not identify each script's selection.

### Card names in system message 505

**Verified in overlay 31.** In [three reward scripts](rpg_ws.md#card-and-dp-rewards)
command 0x889 supplies a CID at caption +0x10C before 0x882 opens the
message. The speaker argument 0x812C selects system speaker 300 and a
system body. In particular, `dae05` has its own entry 505 but reads
`system` entry 505 on this path. Check the index and text paths as well
as the bytes because some translations are identical.

At 0x02174E44 the reader consumes the two digits after `\Nd`, sets
+0x120 to 4 and calls 0x02175C60. Changing `\Nd00` to `\Nd99` retained
the same CID. The branch at 0x02175D9C runs these functions from
[`card.c`](../../src/main/card.c) in order.

1. `Card_InitFiles` registers and clears the 68-byte table at 0x021C9A68.
2. `Card_LoadAll` takes the language from profile bits 8–10. It reads
   properties, internal IDs, the small picture index, localized card
   index, names and sort keys. It also reads dialogue offsets 500–579
   and their 79 strings.
3. `GameText_Load` reads the game text index and strings.
4. `Card_GetName` looks up the CID at +0x10C. For the two tested cards,
   the low 14 bits of the internal ID index the name offsets in
   [the localized card tables](cards.md#edit-card-names-and-descriptions).
   The caller copies the result to 0x021C9DAC.
5. `GameText_Free` and `Card_FreeAll` release the ten allocations.
   The caller copies the temporary string to 0x021C9BAC and enters
   mode 5 with its own cursor at +0x48.

The caption model takes the selected name as `card`, in the language
of the message and without padding or a terminator. The 256-byte
insertion buffer also serves [system strings](#timed-pauses-and-system-strings)
and numbers. Pass the actual bytes for a card whose name comes from
[game text](game_text.md#which-file-to-edit). Those three cases remain
untested in the reward scenes.

On the [return from the exchange menu](rpg_ws.md#card-exchange-and-scene-cleanup)
the game first opens system message 505. The next dialogue uses
system speaker 47 and **body 10 from `car02`**. To test the latter,
replace row 10 of `car02_e.jsonl` with the following line.

```json
{"id": 10, "text": "Let's trade again!"}
```

The [field check](../../tools/check_field_reward.py) rebuilds the two
PACs in memory. Offsets through row 10 stay fixed and the rest move
back 16 bytes. At the second confirmation the new body is in the
caption buffer at 0x021C9CAC. Rebuilding with the original rows
restores both archives byte for byte.

### Helio's trade question

On [selecting Trade](rpg_ws.md#opening-the-trade-menu), the call at
0x360D in `car02` passes speaker 47 and body 9 to command 0x882.
Replace row 9 of `car02_e.jsonl` with

```json
{"id": 9, "text": "Choose a card."}
```

The [entry check](../../tools/check_exchange_entry.py) rebuilds the
index and text PACs in memory. Offsets through row 9 stay fixed.
Row 10 and later offsets move back 76 bytes. The field code loads
the edited string into 0x021C9CAC. From selection to the complete
page the wait drops from 287 to 69 field ticks. Both versions take
the same route into overlay 8. Restoring the original rows reproduces
both PACs byte for byte.

### Numbers in system message 520

**Verified.** With the reward flag already set, `dae05` selects 10
and the message uses `\Ig00`. The branch at 0x02174F4C uses the value
at +0x10C. It consumes the two digits after `\Ig` and builds four
characters using divisors 1,000, 100 and 10 followed by the remainder.
It strips leading zeroes, including all four for zero. The initial
value −1 becomes zero. Mode 5 consumes the empty insertion in one
update. The Japanese and Korean messages also expand the player name.

Pass the integer as `number` to `caption_updates`. The model accepts
0 through 9,999 and the −1 sentinel. For boundary checks, change the
selector in the suspended English box after command 0x882. Values 0,
1, 9, 10, 99, 100, 999, 1,000, 9,999 and −1 matched the model on the
base, `shift-ov031` and `shift-handoff` links. Changing the digits to
`99` left 10 unchanged. At 10,000 the first quotient becomes ten and
the linked code writes `:000`. The model rejects this value.

**Inventory.** Decoding the 581 pairs gives 79 instances of `\Nd00`
(34 in `system`, 21 in `dae05`, 18 in `pop01`, six in `pop02`) and
13 of `\Ig00`, all in `system`. Each occurs once per affected message.
Both profiles parse all 92 messages with the localized name for CID
0x2044, `number=10` and `player=("e", b"MAX")`. This checks the
syntax with sample inputs. The caller determines the actual values.

## Move the speaker frame

Set `CAPTION_SPEAKER_INSET` in
[story_speaker.h](../../include/ov031/story_speaker.h) to the number
of eight-pixel columns to add at the left. Zero keeps the original
layout. With two columns, Klaus's text begins at x = 24 instead of 8.
The message body and portrait keep their positions.

The [script message path](../../src/ov031/story_caption_open.c) and
the [direct string path](../../src/ov031/story_caption_strings.c)
share the layout and font switch. Commands 0x880 and 0x881 pass
strings to the latter. An initial `\Na` followed by four digits
selects a name, with 0001 reserved for the profile. A literal name
is used directly. Test this path with staged strings in ARM.

The existing frame routine at 0x021745E4 still draws first.
The [column writer](../../src/ov031/story_caption_column.c) copies
three cells per column from the five pieces cached at field state
+0x7BC. They come from the top left of `RPG2D.pac/mess_w.lznscr`.
The edit keeps the body corner at column zero and redraws the raised
label on rows 14 through 16. Empty labels keep the original layout.

For Japanese and Korean, count one inner column per encoded byte.
For other languages, a nonempty label uses `(6 * bytes + 11) >> 3`
columns. If the width plus inset exceeds 21, the original position
is retained. For example, an inset of two fits 19 inner columns
but leaves a 20-column name in place.

```sh
ninja sha1 shift-ov031
python tools/check_story_speaker.py build/eur build/eur/shift-ov031
# Set CAPTION_SPEAKER_INSET to 2 and keep CAPTION_HIDE_KLAUS_52 off.
ninja mod
python tools/check_story_speaker.py build/eur/mod --inset 2 --melonds C:/tools/melonDS.exe
```

With this edit the direct initializer grows from 464 to 648 bytes.
The message initializer moves to 0x021760B0 and grows from 580 to
760 bytes. The melonDS check uses an isolated English home save.
Restore the inset to zero and run `ninja sha1 mod`.

## Widen the speaker frame

Set `CAPTION_SPEAKER_PADDING` to 2 in
[story_speaker.h](../../include/ov031/story_speaker.h) to extend
the right edge by 16 pixels. Use 0 for the original width. The
setting accepts 0 through 20 columns, each eight pixels wide.
The name starts at the same position. The message and portrait
keep their original positions.

| Padding | [Inset](#move-the-speaker-frame) | Klaus text origin | Right border column starts at |
| ---: | ---: | ---: | ---: |
| 0 | 0 | x = 8 | x = 48 |
| 2 | 0 | x = 8 | x = 64 |
| 2 | 2 | x = 24 | x = 80 |

The frame has 21 inner columns. The inset takes priority if it fits.
The code then adds the full padding if there is space. Otherwise it
keeps the existing width. With no inset, two extra columns fit after
24 Latin bytes or 19 Japanese or Korean bytes. At 25 Latin bytes or
20 Japanese or Korean bytes the width stays unchanged. Empty labels
keep the original corner of the message box.

```sh
# Set only CAPTION_SPEAKER_PADDING to 2.
ninja mod
python tools/check_story_speaker.py build/eur/mod --padding 2 --melonds C:/tools/melonDS.exe
# Also set CAPTION_SPEAKER_INSET to 2.
ninja mod
python tools/check_story_speaker.py build/eur/mod --padding 2 --inset 2 --melonds C:/tools/melonDS.exe
# Restore both settings to zero.
ninja sha1 mod
```

The ARM check compares the three rows of frame tiles and their
neighbors, including a profile name with the font loader intercepted.
It also supplies command 0x883 with the `gor01` choice arguments at
a suspended `dae05` message. The two labels are “Duel Bot” and
“Robot duelista”. The English melonDS check uses the home dialogue
with Klaus and compares both gold corners, the name pixels, portrait
and body before returning to the map.

## Hide one speaker label

Set `CAPTION_HIDE_KLAUS_52` to 1 in
[story_caption_open.c](../../src/ov031/story_caption_open.c). This
changes the name above Klaus's home message 52 to the localized
unknown speaker (system entry 204). The English and Spanish entries
both read `???`. The original speaker is 201. This edit leaves the
portrait and text in place and needs no PAC or save changes.

The [initializer](../../src/ov031/story_caption_open.c) uses the
replacement only for the name lookup. It restores the original ID
before selecting the body, measuring the label and drawing the frame.
The player profile and names inserted into the body use separate paths.
Keep the map check. Another script uses the same two IDs.

| Script | Call offsets | Expected result with the edit |
| --- | --- | --- |
| hom01 | 0x3BAF, 0x3BE5 | Unknown speaker, original message 52 |
| hom01 | 0x3DC6 | Klaus, original message 120 |
| man10 | 0x3F6C | Klaus, original message 52 from man10 |
| dae05 | 0x59E1 | Empty label, system message 451 |

From the stock configuration, check the original links before enabling
the switch. Use melonDS 1.1 on Windows for the screen check.

```sh
ninja sha1 shift-ov031
python tools/check_story_speaker.py build/eur build/eur/shift-ov031
# Enable CAPTION_HIDE_KLAUS_52.
ninja mod
python tools/check_story_speaker.py build/eur/mod --hidden --melonds C:/tools/melonDS.exe
```

The ARM replay supplies map and file access, checks both localized
reads and compares the stored IDs and profile name. The screen check
compares the English label and shadow with ARM output and checks the
original body before returning to the map. In this example the
initializer grows from 580 to 616 bytes and adds a six-byte map
string. Restore the switch to zero and run `ninja sha1 mod`.

## Cite a specific card in dialogue

To mention a card by its localized name, set `CAPTION_CARD_01` to
its CID in [story_caption_command.c](../../src/ov031/story_caption_command.c)
and put `\Nd01` in the message. For example, 0x2098 selects
Solidarity in English and Solidaridad in Spanish. Leave room for
the longest translation on the page. Use a valid CID from the
[card tables](cards.md#edit-card-names-and-descriptions).

The default value 0 keeps the original behavior for every suffix.
With the example enabled, only slot 01 temporarily replaces the
selector while the reader copies the name. The original selector
is restored, including the game's conversion of −1 to 10. Existing
`\Nd00` rewards still show the card chosen by the script. This
setting applies to the field reader across all languages. It does
not edit the card itself or grant a copy.

Copy the exported `hom01_e.jsonl` to an empty `../card-test`
directory. Replace record 52 with this line.

```json
{"id": 52, "text": "A\\Nd01Z"}
```

Start with the unmodified reader. Use the same message in both
builds. These commands assume Windows and melonDS 1.1. Restore
any custom configure options at the end.

```sh
ninja sha1 shift-ov031
python tools/check_story_card.py build/eur/shift-ov031
python tools/configure.py eur --rpg-text ../card-test
ninja mod pac
python tools/check_story_card.py build/eur/mod --packed build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
# Set CAPTION_CARD_01 to 0x2098.
ninja mod pac
python tools/check_story_card.py build/eur/mod --solidarity --packed build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
# Restore CAPTION_CARD_01 to 0.
python tools/configure.py eur
ninja sha1 mod pac-sha1
```

Klaus has no card reward selected here. The original reader shows
`AZ` because the default value 10 falls below the first CID and
name index zero is empty. The edited reader shows `ASolidarityZ`.
The screen check compares the text and shadow with the ARM replay,
then confirms the return to the map. In ARM the same test uses
English and Spanish tables, checks all ten releases and compares
slots 00, 01 and 99 with Naturia Barkion selected. It also checks
a system string using `\It00`. See [system message 505](#card-names-in-system-message-505)
for the script path that supplies a real reward.

## Use a player alias in dialogue

Set `CAPTION_USE_ALIAS` to 1 in
[story_caption_command.c](../../src/ov031/story_caption_command.c)
to show ACE wherever the field message body contains `\Na0001`.
The switch applies to every such message in overlay 31. To change
just one line, [edit its text](#edit-a-message) instead.

The example uses `@E` for Latin letters and `@O` to restore the
interface font. Replace only `ACE` with short Latin text and check
the [page boundary](#player-name-in-a-caption). The alias has its
own buffer. The [formatter](../../src/ov031/story_caption_name.c)
used for speaker labels still reads the profile. Neither the saved
name nor the profile language needs to change.

For a reproducible check, copy the exported `hom01_e.jsonl` into
an empty `../alias-test` directory and replace record 52 with

```json
{"id": 52, "text": "A\\Na0001Z"}
```

On Windows use melonDS 1.1 and start with the switch at 0. Keep
the same temporary message for both runs. Restore any custom
configure options afterward.

```sh
ninja sha1 shift-ov031
python tools/check_story_alias.py build/eur/shift-ov031
python tools/configure.py eur --rpg-text ../alias-test
ninja mod pac
python tools/check_story_alias.py build/eur/mod --packed build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
# Set CAPTION_USE_ALIAS to 1.
ninja mod pac
python tools/check_story_alias.py build/eur/mod --alias --packed build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
# Restore CAPTION_USE_ALIAS to 0.
python tools/configure.py eur
ninja sha1 mod pac-sha1
```

The screen test uses a temporary English save with MAX. It checks
Klaus's line for `AMAXZ` before the edit and `AACEZ` after it, then
presses A and checks the map. The ARM replay compares glyphs,
pixels and both cursors for Latin and Japanese profile names.
It exercises repeated and hidden references and a page break.
Direct calls check the original formatter for all eight language
bit patterns and names up to 20 bytes. A synthetic `\Na0002`
case intercepts the archive lookup to check the other branch and
its separate buffer. It does not establish a real name for ID 2.

## Player name in a caption

**Archive evidence.** Decode the 581 index and text pairs with
[`decode_block`](../../tools/message_text.py) and count `\Na` in each
string. All 2,212 occurrences in 2,199 strings read `\Na0001`. This
includes the 69 strings above. Pass a language letter and encoded
name to [`caption_frames`](../../tools/rpg_text.py) to follow both
cursors. For example, from the repository root run

```sh
python -c "import sys; sys.path.insert(0, 'tools'); from rpg_text import caption_frames; print(list(caption_frames('e', br'\Na0001Z', player=('e', b'MAX'))))"
```

The six fields give the body offset, column, line, ink, glyph and
name offset. Offsets count bytes after consumption. A missing name
offset means that the reader is processing the body. The model
expects a nonempty name without embedded controls. It skips a hidden
name and requires an explicit value for a visible one.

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

**Page boundary.** The [full caption replay](rpg_ws.md#player-names-in-dae05)
checks the rendered name and the return to the script. Keep the name
and its font reset on the same page. If a name glyph fills the third
line, confirmation resumes at the byte after `\Na0001`. The remaining
name bytes and `@O` are skipped. This can change the font of the next
page even when the last letter fits exactly.

The writer checks [the confirmation limit](#confirmation-of-system-message-451)
without a save file. Leave room before the limit when an edited line
requires a name. The model does not predict every possible save name.

## Confirmation of system message 451

**Verified for the dae05 caption.** For ordinary text, leave room
for the terminator and one more zero. At 255 encoded bytes, both
profile choices must finish on a full page so that confirmation
reads the terminator itself. The writer models printable glyphs,
`\coNN` colors, `\waNNN` waits, LF, CRLF, `\n` and the [profile and font controls](#profile-alternatives-in-captions).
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
