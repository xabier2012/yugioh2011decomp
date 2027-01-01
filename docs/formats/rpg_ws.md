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
Each new export includes six files per script. Additional tables appear
for recognized labels, backgrounds, pickups and race calls.

* `code.csv` lists instructions at byte offsets from the start of the
  code. Edit the **value** column. Keep every offset exactly once with its
  original instruction text. Row order is free. The tool uses the
  extracted script as a template for the encoding of each instruction.
* [`before_wait.csv`](#insert-a-write-before-a-wait) adds story variable
  writes at selected waits. An empty table leaves the code unchanged.
* [`before_message.csv`](#save-a-victory-variable) adds writes before
  selected lines of dialogue. Leave just the header to keep the original.
* [`message_choice.csv`](#offer-a-hint-before-a-line) asks the player
  to choose a reply with the game's Yes and No menu.
* [`message_if.csv`](#choose-a-line-by-saved-value) chooses another line
  for the same speaker when a story variable matches. Use `append` to
  [show both lines](#add-a-conditional-second-line). A separate header
  [uses the DP balance](#choose-a-reply-by-dp-balance) for either mode.
* `data.bin` contains the separate data section, with no header or
  alignment bytes. Keep its size unchanged. The tool preserves offsets
  but cannot check the meaning of individual data references.
* [`paths.csv`](#edit-resource-paths) lets you redirect individual resource
  paths while keeping the binary data file intact.
* [`pickup_dp.csv`](#change-the-dp-range-of-a-sparkling-item) sets both DP ranges for sparkling items.
* [`pickup_unlock.csv`](#change-the-story-requirement-for-higher-dp) selects the condition that sets the high-range flag in `black01`.
* [`campaign_duels.csv`](#change-the-opponent-after-wests-invitation) selects
  West or Nico for the two `kch01` invitations.
* [`bik01_duels.csv`](#change-the-opponent-after-richards-invitation) selects
  Richard, Globe or Lagoon Noula for each of the three `bik01` invitations
  and controls [where a win leads](#return-to-the-bike-shop-after-a-win).
* [`shop_duels.csv`](#choose-who-starts-a-shop-duel) sets the opening turn,
  shuffle seed and [route after a win](#return-to-the-shop-after-a-win)
  for each shop opponent.
* [`race_courses.csv`](#change-a-story-race) selects the track for seven
  story race calls across six scripts.
* [`race_limits.csv`](#change-a-story-time-limit) edits the time limit for
  five calls across four scripts.
* [`label.csv`](#edit-script-labels) edits the string copied by command 3
  when the interpreter enters slot zero in 96 scripts.
* [`backgrounds.csv`](#edit-background-names) edits 197 literal background
  names in 95 scripts.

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

The editor preserves the widths, registers and addressing modes of all
original instructions. It also keeps the unknown header word at 0x34. The disassembly uses
Capstone's 16-bit x86 notation. The build checks instruction boundaries
and operand ranges. It cannot establish whether a change is valid for
the game interpreter. Test edited scripts in the game.

## Insert a write before a wait

Use a separate save. This example adds a command to the last scene in
`pit01`. It writes 0x5A3C to story variable 79 before the 60-tick wait.
The script keeps the same dialogue, delays and destination.

1. Follow [the export and clean build](#edit-script-operands-and-data).
   List the original direct wait calls with the command below. In an
   older export, create `before_wait.csv` in the script directory and
   rerun configure with the same options so Ninja sees the new file.

   ```sh
   python tools/rpg_ws.py waits extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/pit01.lzws
   ```

2. Set `RPG_SCRIPT_J/pit01.lzws/before_wait.csv` to the following two lines.
   The address is the CALL in `code.csv`, three bytes after the duration
   load at 0x5518. Keep the original operands for this test.

   ```csv
   call,variable,value
   0x551b,79,0x5a3c
   ```

3. Build and verify this single edit. The last command requires standalone
   Windows melonDS 1.1. It runs both images with temporary English saves.

   ```sh
   ninja mod pac
   python tools/check_story_writes.py build/eur/mod --all-languages --rom build/eur/pac/yugioh2011_eur.nds
   python tools/check_melonds_credits.py C:/tools/melonDS.exe build/eur/mod --write-rom build/eur/pac/yugioh2011_eur.nds
   ```

4. Delete the data row, leave the header and run `ninja pac-sha1`.
   Restoring the ROM does not undo a change already written to a save.

**Limits.** Supply at most one row per direct wait call. Use decimal or
`0x` numbers, IDs 0–79 and values −32767 through 32767 as accepted by
[Save_SetVariable](../../src/main/save_variables.c). Flags are excluded.
The [variable index](#find-save-variable-reads-and-writes) found no direct
use of 79 among 7,274 original accesses. Indirect accesses or native code
could still use it. Check the surrounding scene before choosing a variable.

The builder checks both the original and edited call and requires unique
wrappers for 0x900 and 0xA01. Each row redirects one CALL to a 16-byte
block appended after the final jump. The block saves AX and BX, calls
the setter, restores both registers and jumps to the wait. Its RET uses
the original return address. In this example the new block starts at
0x9859, jumps to 0x1F39 and resumes at 0x551E. Growth keeps the data
prefix length and all original code offsets stable. Bytes preceding
the data can change. Code may occupy at most 65,536 bytes.

**Evidence.** A static test added a write at every listed site across
97 scripts (3,513 calls), repacked each script and checked its branch
targets, data and startup registrations. Only the example above has
gameplay coverage. The [ARM check](../../tools/check_story_writes.py)
matches the entire NitroFS against the expected edit when given `--rom`.
It checks three skipped paths, the exact variable write, three dialogue
pages, 430 wait ticks and a reload after the credits in seven languages.
It uses the [credits replay](#credits-and-the-return-to-the-title) with
intercepted drivers. In [melonDS](../../tools/check_melonds_credits.py),
both versions reached the credits, saved and continued into `dae05`.
Loading each resulting save with the linked game code returned 0 for
the original and 0x5A3C for the edit.

## Save a victory variable

Use an isolated save. This example writes 0x5A3C to story variable 79
only when West gives victory line 103 after Toru's race. The timeout
dialogue and the following day stay intact. The game saves the new
value when you use the save point at home.

1. [Export the scripts and check the clean build](#edit-script-operands-and-data).
   In an older export, create `before_message.csv` in the `crs01.lzws`
   directory and configure again with the same options. List eligible
   dialogue calls in that script.

   ```sh
   python tools/rpg_ws.py messages extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/crs01.lzws
   ```

2. Copy the first three columns for the call at 0x4C3C. Put these two
   lines in `RPG_SCRIPT_J/crs01.lzws/before_message.csv`.

   ```csv
   call,speaker,message,variable,value
   0x4c3c,0xdb,103,79,0x5a3c
   ```

3. [Move the finish to row 120](race.md#finish-on-the-opening-straight)
   in C to win without steering. Keep the 180-second limit. Compare
   two wins, one with the original script and one with the extra write.

   ```sh
   ninja mod pac
   python tools/check_story_race.py build/eur/mod --short-finish --victory-rom build/eur/pac/yugioh2011_eur.nds
   python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --victory-rom build/eur/pac/yugioh2011_eur.nds
   ```

4. Keep both edits. [Set the limit to seven seconds](#change-a-story-time-limit)
   in `race_limits.csv`. The timer expires before the rider reaches row 120.

   ```sh
   ninja pac
   python tools/check_story_race.py build/eur/mod --short-finish --loss-rom build/eur/pac/yugioh2011_eur.nds
   python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --loss-rom build/eur/pac/yugioh2011_eur.nds
   ```

5. Restore 180 seconds and the original C condition, remove the data
   row from `before_message.csv` and run `ninja mod sha1 pac-sha1`.
   Restoring the ROM leaves any existing saves untouched.

**Limits.** Use the [same numeric ranges and precautions as for waits](#insert-a-write-before-a-wait).
One write is allowed per listed call. Speaker and message are checks
against the original and edited code. The tool recognizes the short
0x882 wrapper and its five-argument helper. It checks the four register
loads and excludes direct branches or startup entries into the middle
of the setup. Computed targets and the meaning of individual messages
still need review. A static test inserted writes at all 5,791 listed
calls across 95 scripts, repacked them and checked targets, registrations
and data. All 97 scripts also rebuilt byte for byte without edits.

**ARM.** The [race check](../../tools/check_story_race.py) enters the
post-race routine at 0x4BDD and intercepts presentation. Variable 8
selects lines 100 and 103 for a win, 104 and 105 for a loss, or neither
for the zero control. The added block at 0x880B preserves AX and BX
around the setter, which preserves DX and leaves CX intact. Its jump
to 0x1AFD delivers (219, 103, −1, 0, 1) to command 0x882. The wrapper
returns to 0x4C3F. At the common exit only bytes 0xC2–0xC3 of the story
record differ on victory. The other paths keep the seeded value 123.

**melonDS.** The [English race test](../../tools/check_melonds_race.py)
uses fresh temporary saves. It checks the victory or timeout dialogue,
advances through the next morning, walks down and left to the save point
in `hom01`, confirms Save and waits for Data saved. A second boot uses
Continue and checks the player marker beside the same save point.
A separate call to the linked ARM `Save_Load` reads each 64 KiB save
and checks the map, the restore flag and story flags 0x2837 and 0x2838.
The variable itself is invisible in the scene.

| Script | Outcome | Variable 79 on load |
| --- | --- | --- |
| Original | Victory | 0 |
| New write | Victory | 0x5A3C |
| New write and seven-second limit | Timeout | 0 |

Only the line 103 example has in-game coverage for this table. It records
a win without awarding a card or changing the next scene.

## Choose a line by saved value

Make Klaus respond to a previous win after Continue. The condition reads
the current story variable each time the conversation runs. This example
reuses line 120 to make the change visible. It keeps the original speaker,
portrait and scene direction.

1. Prepare the [victory write](#save-a-victory-variable) through step 3.
   Keep the row 120 finish in C, the 180-second timer and the write to
   variable 79 in `crs01.lzws`. You can skip the separate race tests
   for this example. List the calls in the home script.

   ```sh
   python tools/rpg_ws.py messages extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/hom01.lzws
   ```

2. Put these lines in `RPG_SCRIPT_J/hom01.lzws/message_if.csv` in the
   export. The first three fields select the call at 0x3BE5. The other
   call to line 52 at 0x3BAF stays intact. The call at 0x3DC6 supplies
   an example of line 120 for the same speaker.

   ```csv
   call,speaker,message,variable,equals,replacement
   0x3be5,0xc9,52,79,0x5a3c,120
   ```

3. If you added the file to an older export, configure again with
   `python tools/configure.py eur --rpg-ws extract/eur_pac/rpg_ws`.
   Build the shortened race with and without the two script edits.

   ```sh
   ninja mod pac
   python tools/check_story_home.py build/eur/mod --reply-rom build/eur/pac/yugioh2011_eur.nds
   python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --reply-rom build/eur/pac/yugioh2011_eur.nds
   ```

4. Restore the original finish in C. Leave only the headers in
   `before_message.csv` and `message_if.csv`. Run `ninja mod sha1 pac-sha1`.

**Expected result.** The [melonDS check](../../tools/check_melonds_race.py)
wins twice and saves at home. It verifies both saves with the ARM reader,
then resumes each on the **same edited ROM** and walks right to Klaus.
The English text area shows line 52 for the control save (variable 79
equals zero) and line 120 for the save with 0x5A3C. Both players won.
The saved value selects the line.

**Limits.** Choose a variable from 0 to 79 and an exact value from
−32767 to 32767. Use a different message listed for the same speaker
in the same script or add a new line in
[hom01](rpg_text.md#add-new-dialogue-at-home),
[crs01](rpg_text.md#add-a-victory-line-for-west) or
[bik01](#choose-a-reply-by-dp-balance).
Existing calls must still match the listing after other edits. A call can have one condition, write or choice. Each condition adds
32 bytes within the 64 KiB code segment. Check computed branches,
substitutions, portrait compatibility and translations separately.
A static test found alternatives for 5,733 of 5,791 calls across 95
scripts. It inserted those conditions, checked both exits and startup
slots, and repacked the scripts. The Klaus and West examples have
in-game coverage.

**ARM.** The [home check](../../tools/check_story_home.py) follows
the handler at 0x5570 with argument 2, flag 0x2838 set and 0x27F9,
0x27DB and 0x283A clear. The redirected call enters 0x56D2 and reads
variable 79 via command 0x901. Both branches restore AX, BX, CX and
DX. Only equality replaces BX before jumping to 0x1AFD. Command 0x882
receives (201, 52 or 120, −1, 0, 1). The wrapper returns to 0x3BE8
and the conversation reaches 0x888 at 0x3BF2 with the same 0x4AC
story bytes. This check intercepts presentation and tests zero,
0x5A3C and its two neighbors on both scripts. Omit `--reply-rom`
to test the changes in memory on an unmodified link.

## Choose a reply by DP balance

Give Richard a new line in **Talk** when the player has at least
100 DP. This example keeps the original response below 100 and
does not charge the player. It applies before story flag 0x28CB
is set. Later conversations still use line 10 or 9.

1. Export just the bike shop dialogue into a fresh directory.

   ```sh
   python tools/rpg_text.py export extract/eur_pac/Data_arc_pac ../reply/text --group bik01
   ```

   Add `bik01_extra.csv` in UTF-8 beside the seven JSONL files.
   ID 45 follows the last local message in all seven languages.
   The [same translation limits](rpg_text.md#add-new-dialogue-at-home)
   apply here.

   ```csv
   id,j,e,g,f,i,s,k
   45,走る前にタイヤをチェック！,Check your tires before you ride!,Prüf vor der Fahrt die Reifen!,Vérifie tes pneus avant de partir !,Controlla le gomme prima di partire!,¡Revisa las ruedas antes de salir!,출발 전에 타이어를 확인해!
   ```

2. Export the script and replace the contents of
   `bik01.lzws/message_if.csv`, including its header.

   ```sh
   python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/bik01.lzws ../reply/scripts/RPG_SCRIPT_J/bik01.lzws
   ```

   To **keep the original line and add a tip** at 100 DP, use this table.

   ```csv
   call,speaker,message,minimum_dp,replacement,mode
   0x3f58,108,5,100,45,append
   ```

   To **replace the original line** at 100 DP, change `append` to
   `replace` or keep the original five-column format below. Omit
   `--append` from both checks in step 3 for replacement.

   ```csv
   call,speaker,message,minimum_dp,replacement
   0x3f58,108,5,100,45
   ```

3. Preview the translations with the original link. Build the edit
   and check that the packed files match the example. Keep your
   existing build options. Use a fresh preview directory each time.

   ```sh
   python tools/check_story_bik01.py build/eur --table ../reply/text/bik01_extra.csv --append --preview ../reply/before
   python tools/configure.py eur --rpg-text ../reply/text --rpg-ws ../reply/scripts
   ninja mod pac
   python tools/check_story_bik01.py build/eur/mod --new-rom build/eur/pac/yugioh2011_eur.nds --append --preview ../reply/packed
   ```

4. In melonDS, use two disposable English [entrance saves](#turn-one-actor-in-bik01)
   with 99 and 100 DP on the same packed ROM. To reach Richard without
   walking, [extend his range](#reach-one-actor-from-farther-away)
   before building. Press A and choose **Talk**. With `append`, Richard
   talks about his Duel Runner in both cases. Advance once. At 99 DP
   the conversation ends. At 100 DP he adds “Check your tires before
   you ride!” Advance again to return to the map. With `replace`,
   the 100 DP conversation has just the tip.

   Both English saves returned to the map in melonDS with `append`.
   Both story slots stayed intact. The game filled an empty profile
   slot on Continue. Reloading each save with `Save_Load` confirmed
   the original balance.

5. Restore the range setting if used. Leave the text header alone
   in its file and restore the original script header
   `call,speaker,message,variable,equals,replacement` with no rows.
   Run `ninja mod sha1 pac-sha1` and restore your configure options.

**Scope.** Set `minimum_dp` from 1 through 9,999,999. The optional
`mode` column allows `append` and `replace` on different calls in
one table. Keep variable conditions in separate scripts. Use a listed
line for the same speaker or a supported new local ID. Each row uses
32 bytes of the 64 KiB code segment. The script must have one matching
0x603 wrapper. Check other scripts separately.

The [ARM check](../../tools/check_story_bik01.py) enters at 0x49F7
with slot 3. It supplies the menu result and intercepts presentation
commands. The new block at 0x4AB8 passes the low and high halves
of the threshold in AX and BX to 0x1913. The comparison makes no
profile stores at 99, 100 or 9,999,999 DP. The balance stays the same
after the last caption in all seven languages.

In `append` mode the block restores BX and AX without disturbing the
comparison flags. Below the threshold it jumps to 0x1AFD with the
original arguments. On success it calls 0x1AFD for line 5, resumes at
0x4ACF with AX, CX and DX saved on the stack, then restores them and
sets BX to 45. Both paths return through 0x3F5B. The test
also checks the later Talk branches, Cancel, the statistics request
and the Duel path up to the map request. Follow [the invitation](#change-the-opponent-after-richards-invitation)
into duel setup to change the opponent.

## Add a conditional second line

Keep the original conversation and let the same speaker say one more
line if a saved variable matches. The seventh column of `message_if.csv`
is optional. With six columns every row uses `replace`. With seven,
set `mode` to `replace` or `append` on each row. In `append` mode the
`replacement` column gives the second line. The [same speaker and
variable limits](#choose-a-line-by-saved-value) apply to both modes.

Start with an unmodified build and an empty export directory. Export
just the home script from the extracted archive.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/hom01.lzws ../home/RPG_SCRIPT_J/hom01.lzws
```

Replace the contents of `../home/RPG_SCRIPT_J/hom01.lzws/message_if.csv` with

```csv
call,speaker,message,variable,equals,replacement,mode
0x3be5,0xc9,52,79,0x5a3c,120,append
```

Build and check the script. Use the last command on Windows with
melonDS 1.1. These checks expect this single edit in the ROM.

```sh
python tools/configure.py eur --rpg-ws ../home
ninja mod pac
python tools/check_story_home.py build/eur/mod --followup-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py path/to/melonDS.exe build/eur/mod --followup-rom build/eur/pac/yugioh2011_eur.nds
```

| Variable 79 | First confirmation | Second confirmation |
| --- | --- | --- |
| 0 | Dismiss line 52 and return to the map | None |
| 0x5A3C | Dismiss line 52 and show line 120 | Dismiss line 120 and return to the map |

The screen check starts from two prepared English saves next to Klaus.
It checks each line in order on the same ROM, then verifies that the
text has cleared and the map is visible. It skips the race and the
[write that records the win](#save-a-victory-variable).

The 32-byte block at 0x56D2 uses the existing variable reader. On a
match it calls the dialogue wrapper at 0x1AFD, recovers the speaker
and display arguments, sets BX to 120 and jumps to that wrapper again.
On a mismatch it jumps straight to the original line. Both paths return
to 0x3BE8 and reach the close command at 0x3BF2. The ARM check also
covers 0x5A3B and 0x5A3D and compares all 0x4AC story bytes. Other
speakers and message pairs still need their own screen checks.

Remove the data row and run `ninja pac-sha1`. Restore the previous
configuration with `python tools/configure.py eur` if you started
with default options.

## Append a translated line after a win

Keep Klaus's original reply and let him add a comment about the
race. Start from the default build and use fresh directories. Export
the home script and just its seven language files.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/hom01.lzws ../followup/scripts/RPG_SCRIPT_J/hom01.lzws
python tools/rpg_text.py export extract/eur_pac/Data_arc_pac ../followup/text --group hom01
```

Create `../followup/text/hom01_extra.csv` in UTF-8. Each language
gets a new entry at the same ID.

```csv
id,j,e,g,f,i,s,k
149,いい走りだったね！,What a race!,Was für ein Rennen!,Quelle course !,Che gara!,¡Qué buena carrera!,멋진 레이스였어!
```

Set `../followup/scripts/RPG_SCRIPT_J/hom01.lzws/message_if.csv`
to the following two lines. Keep the final column. Omitting it
would replace the original reply on a match.

```csv
call,speaker,message,variable,equals,replacement,mode
0x3be5,0xc9,52,79,0x5a3c,149,append
```

Build and check just this edit. Use a new directory for the preview.

```sh
python tools/configure.py eur --rpg-text ../followup/text --rpg-ws ../followup/scripts
ninja mod pac
python tools/check_story_home.py build/eur/mod --followup-rom build/eur/pac/yugioh2011_eur.nds --table ../followup/text/hom01_extra.csv --preview ../followup/pages
python tools/check_melonds_race.py path/to/melonDS.exe build/eur/mod --followup-rom build/eur/pac/yugioh2011_eur.nds --table ../followup/text/hom01_extra.csv --language SP
```

On Windows the last command starts two isolated saves beside Klaus.
Both show the original Spanish line 52. With variable 79 at zero,
one confirmation returns to the map. At 0x5A3C it brings up
“¡Qué buena carrera!” first. Confirm again to return to the map.
This checks the conversation after Continue. The race and the
[write that records the win](#save-a-victory-variable) are separate.

The ARM check accepts another new ID
with `--message` if you also change the script and supply the matching
table. The screen check uses 149 and supports EN and SP. Use a visually
distinct second line that fits the [same area as a hint](#write-a-localized-hint).
The test compares the ink and shadow with the rendered CSV row.

Keep only the header in each CSV, run `ninja pac-sha1`, then restore
the original build configuration with `python tools/configure.py eur`.

## Offer a hint before a line

Let the player choose what Klaus says. The question uses the game's
localized Yes and No menu. It does not read a saved variable or charge
DP. No and Cancel keep the original reply. Yes selects a different line
for the same speaker.

Export the home script into a new directory.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/hom01.lzws ../hint/RPG_SCRIPT_J/hom01.lzws
```

Set `../hint/RPG_SCRIPT_J/hom01.lzws/message_choice.csv` to

```csv
call,speaker,message,prompt,yes
0x3be5,0xc9,52,317,120
```

The first three columns identify an unchanged call from
`python tools/rpg_ws.py messages extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/hom01.lzws`.
Only the call at 0x3BE5 changes. The other call to line 52 at 0x3BAF
still skips the menu. Use prompt 317 to offer a hint or 313 to offer
to repeat an explanation. The `yes` column takes another message ID
listed for the same speaker or a [new localized line](rpg_text.md#add-new-dialogue-at-home).
Use just one write, condition or choice at a given call.

Build from the original sources with only the CSV change above. The
last command needs Windows and melonDS 1.1.

```sh
python tools/configure.py eur --rpg-ws ../hint
ninja mod pac
python tools/check_story_home.py build/eur/mod --choice-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py path/to/melonDS.exe build/eur/mod --choice-rom build/eur/pac/yugioh2011_eur.nds
```

| Input | Menu result | Klaus's line |
| --- | ---: | ---: |
| A on Yes | 0 | 120 |
| Down then A on No | 1 | 52 |
| B to cancel | 10 | 52 |

The [ARM check](../../tools/check_story_home.py) enters the interaction
at 0x5570 with argument 2. It intercepts portrait and wait commands,
runs the [menu](../../tools/check_story_choice.py) in all seven languages,
checks its labels and pixels, then checks the reply
arguments and verifies the return to 0x3BE8 and the close at 0x3BF2.
All 0x4AC story bytes stay unchanged. The screen check starts each
answer from a prepared English save next to Klaus. It checks the
menu, the resulting line and the return to the map.

Each choice uses 48 bytes of the 64 KiB code segment. The added block
in `hom01` starts at 0x56D2. It saves AX, CX and DX, calls the existing
0x886 wrapper at 0x1C18 with (0, 317, 350, 351, −1, −1, −1, 32) and
discards the four stack arguments. It sets BX from the result and jumps
to 0x1AFD with the original return address. A missing or ambiguous
wrapper stops the build. Check the context of other calls separately,
including whether the scene can open a menu.

Remove the data row and run `ninja pac-sha1`. Restore your previous
configure options, or run `python tools/configure.py eur` for the defaults.

## Write a localized hint

Give Klaus a new line that the player can decline. Start with fresh
directories and the original scripts. Export the home script and the
[message tables](rpg_text.md#edit-a-message).

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/hom01.lzws ../hint/scripts/RPG_SCRIPT_J/hom01.lzws
python tools/rpg_text.py export extract/eur_pac/Data_arc_pac ../hint/text --group hom01
```

Add `../hint/text/hom01_extra.csv` in UTF-8.

```csv
id,j,e,g,f,i,s,k
149,カーブの前で減速しよう！,Slow down before turns!,Bremse vor der Kurve!,Freine avant le virage !,Frena prima della curva!,¡Frena antes de la curva!,커브 전에 속도를 줄여!
```

Set `../hint/scripts/RPG_SCRIPT_J/hom01.lzws/message_choice.csv` to

```csv
call,speaker,message,prompt,yes
0x3be5,0xc9,52,317,149
```

Preview the row in all seven languages before building. This first check
uses a temporary conditional call to exercise the text renderer. The
second check follows the actual menu in the packed script.

```sh
ninja mod
python tools/check_story_home.py build/eur/mod --table ../hint/text/hom01_extra.csv --preview ../hint/before
python tools/configure.py eur --rpg-text ../hint/text --rpg-ws ../hint/scripts
ninja pac
python tools/check_story_home.py build/eur/mod --choice-rom build/eur/pac/yugioh2011_eur.nds --table ../hint/text/hom01_extra.csv --preview ../hint/after
```

Use new output directories for each preview. The check compares the
packed files with the expected script, indexes and translations. In ARM,
Yes reads and renders 149. No and Cancel still request 52. All three
paths must close with the original story bytes. For this row the seven
images match their previews exactly. To try a different row in ARM,
set `yes` to its [new ID](rpg_text.md#add-new-dialogue-at-home) and
pass the same ID with `--message` to both checks.

Check the Spanish version in melonDS 1.1 on Windows.

```sh
python tools/check_melonds_race.py path/to/melonDS.exe build/eur/mod --choice-rom build/eur/pac/yugioh2011_eur.nds --table ../hint/text/hom01_extra.csv --language SP
```

The screen test uses ID 149. It looks for the Spanish question and
highlighted Yes, then checks the hint against the ARM text and shadow
pixels. Keep the hint on one page with all ink inside x=6–207 and
y=136–183 on the top screen, clear of the animated prompt. Two more
prepared saves check No and B against the original Spanish reply.
Each path must return to the map.

Leave only the headers in both CSV files and run `ninja pac-sha1`.
Restore the previous configure options or run `python tools/configure.py eur`
for the defaults.

## Find save variable reads and writes

```sh
python tools/rpg_ws.py variables extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J
python tools/rpg_ws.py variables extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/dae05.lzws
```

Filter the CSV by `id` to find where a script tests or changes a value.
The listing is an index. Edit the corresponding [code.csv](#edit-script-operands-and-data)
in the exported script. Both offsets point to instruction starts in that
file. `id_offset` identifies the AX immediate and `value_offset` identifies
the BX immediate. A blank offset means the instruction has no editable
immediate. In particular, XOR can supply zero. The listing prints signed
values in decimal. Use their unsigned 16-bit encoding in `code.csv`.

The `access` column distinguishes a plain `write` from a `milestone`.
Both take a value in BX. Replacing a milestone with a plain write
can lose a dated event even if the story bit ends up the same.

| Group | Decimal IDs | Reads (0x901) | Writes (0x900) | Milestones (0x902) |
| --- | --- | ---: | ---: | ---: |
| `variable` | 0–79 | 1,042 | 831 | 24 |
| `story_flag` | 10,000–11,279 | 3,345 | 1,459 | 63 |
| `profile_flag` | 20,000–20,249 | 150 | 360 | 0 |
| Total | | 4,537 | 2,650 | 87 |

**Verified statically.** Across 97 scripts the [scanner](../../tools/rpg_ws.py)
finds three adjacent wrappers by their stores, including the alignment
prefix. Commands 0x900–0x902 start at 0x1D41, 0x1D65 and 0x1D7F in
95 scripts. In `debug_bustup_test` and `debug_map_o` they start 36 bytes
earlier. All three sign-extend AX. The two taking a value also
sign-extend BX. The scanner resolves direct near calls modulo 65536
at instruction boundaries and follows a literal ID saved across a
call with PUSH AX and POP AX.

A separate pass over the ROM checked all 7,274 call targets and
7,084 ID immediates at the reported offsets. The other 190 calls
clear AX with XOR. Of the 2,650 plain writes, 1,943 use an immediate
value, 559 clear BX with XOR and 148 have a computed value. The
87 milestones include 64 immediate values and 23 increments of
variable 46. The index cannot establish which branches execute or
find indirect accesses. For example, searching only for `write` would
miss both sites that set 0x28C0, at 0x4C41 in `por01` and 0x5A7C in
`s_0010`.

**Verified in the linked VM.** Overlay 31 sends command 0x900 at
0x02164B54 to [Save_SetVariable](../../src/main/save_variables.c).
Command 0x901 at 0x02164B68 calls `Save_GetVariable` and writes the
result to data +0x104 via 0x02162BF4. The setter leaves this result
word alone. The tests below check the actual stores, including a
negative variable value. Flags accept only 0 or 1.

To test a signed edit, find the write to variable 0 at call 0x9A11
in `dae05`. Change the value at 0x9A0E from `0x15` to `0xfffe` in
`code.csv`. Rebuild with `ninja pac` and run the [branch replay](#a-conditional-release-in-dae05)
with `--rom build/eur/pac/yugioh2011_eur.nds`. Where the script reaches
the setter, the stored halfword becomes −2. With `0x8000` it keeps the
previous value because the setter accepts −32767 through 32767.
In both edits only code bytes 0x9A0F and 0x9A10 changed. Restore
`0x15` and run `ninja pac-sha1` after undoing the other edits.

### Story milestones

Run the [milestone check](../../tools/check_story_milestones.py) with
Unicorn 2.1.4. The first ROM supplies the scripts for all links.

```sh
python tools/check_story_milestones.py build/eur build/eur/shift-ov031
```

Overlay 31 dispatches 0x902 to
[StoryCmd_SetMilestone](../../src/ov031/story_commands.c) at 0x02164B7C.
The table at 0x02180AF8
contains 31 story flag IDs followed by 46. The handler clears bit 15
of each table entry before comparing it with the requested ID.

* For a matching story flag that is clear, the handler updates event
  266 plus the zero-based table index before calling `Save_SetVariable`.
  It skips both operations if the flag is already set. For 0x27E0
  it also sets bit 0 at profile +0xDD and tries to append event 318
  between updating event 296 and setting the flag.
* Entry 31 writes variable 46 directly. In 23 places a script reads
  this variable, increments BX and passes the result to 0x902.
  The other call, at 0x7ADF in `s_0010`, assigns five.
* Even an unknown ID reaches the final test. If variable 46 is at
  least 22 and bit 2 at profile +0xDF is clear, the handler updates
  event 297, sets the bit and tries to append event 336.

The replay starts at the argument setup for each of the 87 calls in
31 scripts. It supplies January 2, 2000 to `RTC_GetDate` and checks
the linked [event routines](../../src/main/save.c) against all 665
three-byte stamps, starting with unset entries. Seventeen more cases
change operands or initial state in memory. Setting 0x27E0 when the
counter is already 22 records events 296, 318, 297 and 336 in that
order. A set threshold bit prevents another pair at 23.

#### Unlock Nico without dating West's event

To keep the story flag but skip the date and order update for event
266, change `#define STAMP_WEST TRUE` to `#define STAMP_WEST FALSE` in
[story_commands.c](../../src/ov031/story_commands.c). Keep the key
table in its original order. Removing a key would also disable its
flag write and renumber subsequent events.

Start with an unedited build and run the first two commands before
changing the source.

```sh
ninja sha1
python tools/check_story_milestones.py build/eur
# Set STAMP_WEST to FALSE.
ninja mod
python tools/check_story_milestones.py build/eur/mod --without-west-stamp
python tools/check_campaign_return.py build/eur build/eur/mod --without-west-stamp
```

The change applies to **both** writes of flag `0x27E9` by command
`0x902`, at `kch01` +0x3B57 and `s_0010` +0x4C0D. With variable 46
at 22 and its reward bit clear, the edited handler still records 297
and 336. With an existing 266 followed by 267 and the flag clear,
the original moves 266 to the end. The edit preserves both positions.

The [return test](#award-spore-on-a-draw-with-west) runs the linked
ARM code with the original scripts. A win, loss or draw against West
still opens Nico's invitation. Both opponents keep their original
card rewards. The return test skips presentation. The milestone test
also saves and reloads the two first writes as described below.

Restore `STAMP_WEST` to `TRUE` and run `ninja sha1 mod`.

#### Skip West's date only in kch01

Keep `STAMP_WEST` at `TRUE`. Set `STAMP_WEST_IN_KCH01` to `FALSE` in
[story_commands.c](../../src/ov031/story_commands.c). This keeps the
date in `s_0010` when that script sets the flag first. If `kch01`
already set the flag, a later call in either script skips the update.

```sh
ninja mod
python tools/check_story_milestones.py build/eur/mod --without-kch01-stamp
python tools/check_campaign_return.py build/eur build/eur/mod --without-west-stamp
```

The VM still dispatches `0x902` at both sites. Replacing
it with `0x900` would bypass the threshold reward and the check for an
existing flag. The two calls share a wrapper, so the C rule compares
the loaded [header](#observed-layout) field at +0x38 with
`src\kch01.ws`. The header starts 0x200 bytes before the code. A change
to the saved map path does not change the loaded script's identity.

With the flag clear and variable 46 at 22, expect events 297 and 336
in `kch01` and 266, 297 and 336 in `s_0010`. At 21, a first write in
`kch01` leaves the history untouched. The milestone test copies each
first write at 21 into a separate in-memory cartridge, commits it,
clears the working buffers and reloads. It checks all 665 stamps,
the flag and the counter. This uses linked ARM code with a fixed date,
simulated cartridge I/O and automatic profile milestone updates
intercepted. It does not check the history screen in melonDS.

Restore `STAMP_WEST_IN_KCH01` to `TRUE` and run `ninja sha1 mod`.

#### How pit01 sets 0x27E0

The first condition for [Helio's trade menu](#opening-the-trade-menu)
is story bit 208, bit 0 at `gStorySave + 0xDE`. The table shows one
route through slot 3. Each row requires the previous flag set and
the new flag clear. The first row starts with 0x2959 set.

| Script | Slot 3 | Scene call → entry | New flag | Write call | Next script |
| --- | ---: | --- | ---: | ---: | --- |
| `std04` | 0x9399 | 0x9618 → 0x6A41 | 0x295A | 0x6AB2 | `dae05` |
| `dae05` | 0xB8D8 | 0xBAA2 → 0x7773 | 0x295B | 0x77CA | `sta01` |
| `sta01` | 0x61F5 | 0x6254 → 0x4017 | 0x295C | 0x4465 | `std03` |
| `std03` | 0x5E84 | 0x616C → 0x47CA | 0x295D | 0x488B | `pit01` |
| `pit01` | 0x92AF | 0x94DE → 0x5341 | 0x295E | 0x5507 | `std03` |
| `std03` | 0x5E84 | 0x6185 → 0x489A | 0x295F | 0x4A42 | `pit01` |
| `pit01` | 0x92AF | 0x94F7 → 0x5516 | 0x2960 | 0x561A | — |

The check runs all four flag combinations from each registered entry
with unrelated branches disabled. It stops at the next command after
the decision. A separate run starts at each scene's final writes.
The first six issue 0x280 with the path and argument 1. In loader
state 4 the handler copies the new path to `gStorySave + 4`, clears
0x2720–0x2724 and preserves the adjacent flags. In the last scene
0x5623 issues 0x902 with 0x27E0 and 1. Plain writes then set 0x2C0F,
0x4E83, 0x4E7D, 0x4E2F and 0x4E70 and put 51 in variable 13.

The checks pass on 19 links. Separate runs on the base, `shift-handoff`
and `shift-ov031` builds each rejected eleven changes in RAM
to the branch inputs, call target, path, counter increment and
write operands.

**Editing the milestone.** Three separate tests changed one row of
`RPG_SCRIPT_J/pit01.lzws/code.csv`, rebuilt the script and supplied the repacked
`RPG_SCRIPT_J.pac` to the linked VM. Start at 0x5614 with the target
flags clear, variable 46 at 21 and an empty event list. The stock
check above expects the original operands.

| Row | Replacement | Flag set by the call at 0x5623 | Events recorded |
| --- | --- | --- | --- |
| 0x561D, ID | `0x28c0` | 0x28C0 | 287 |
| 0x561D, ID | `0x27e1` | None | None |
| 0x5623, call target | `0x1d41` | 0x27E0 | None |

The last edit calls the plain setter and leaves profile +0xDD
unchanged. All three kept the surrounding writes through 0x5659
on the base, `shift`, `shift-handoff` and `shift-ov031` builds.
Restoring the original row reproduced the compressed script and the
entire PAC byte for byte.

#### Playing the seven scenes

Run the [scene check](../../tools/check_story_scenes.py) with Unicorn 2.1.4.
Omit `--all-languages` for English only.

```sh
python tools/check_story_scenes.py build/eur build/eur/shift-ov031 --all-languages
```

Each case loads the script from the PAC, supplies the preceding flags
and enters the registered slot 3. The VM runs from the prerequisite
reads to the map request or the final suspension. Across the seven scenes
it checks 279 requests between the slot tests and the completion
writes. For 152 of these, including portrait and actor commands, it
checks the arguments and supplies a successful return in place of
the handler. The cases start independently, so the test does not load the
next map as part of the previous scene.

| New flag | Local messages in order | Waits (0xA01) | Countdown ticks |
| --- | --- | ---: | ---: |
| 0x295A | `std04` 343–346 | 2 | 40 |
| 0x295B | `dae05` 480–482 | 3 | 60 |
| 0x295C | `sta01` 100–118 | 26 | 1,085 |
| 0x295D | `std03` 120–124 | 3 | 60 |
| 0x295E | `pit01` 270–272 | 5 | 180 |
| 0x295F | `std03` 130–133 | 10 | 1,375 |
| 0x2960 | `pit01` 280–282 | 9 | 430 |

The 3,230 ticks exclude delays inside captions. Each wait first
holds for one update, then counts down to state 1. For all 41 calls
to 0x882 the check compares the localized name and message reads,
renders the text with the LC fonts, checks the page pixels and
confirms the return to the instruction after the call. In `std03`,
variable 14 is zero, so 0x889 selects system entry 169 before
message 124. In both `pit01` scenes, 0x104 reads the camera mask
twice. The script ORs in 1 and then 2. The linked handlers store
**1 and 3** at field state +0x6E4. Commands 0x105 and 0x106 write
the two vectors at +0x71C and +0x728 and the up vector at +0x734.

After the final writes, 0x5660 calls 0x21C2 with two zero arguments.
Command 0xA8B at 0x21D4 reaches 0x021653E0 and
[`Story_SetPostDuelMode11`](../../src/main/story_duel.c). The path
stays `data/pit01.ws`, the halfwords at 0x020B9138 become 11 and 1,
and the word at 0x021BCA0C becomes 1. The VM pauses at 0x21DA in
state 2 with the command cleared. Starting separately at the
[field exit switch](../shift.md#main-menu-destinations) at 0x0215F5E0
with that selector reaches `Overlay_RequestTransition(31, 28, 0x0217E474)`.
The scene check stops at the call. The [credits check](#credits-and-the-return-to-the-title)
runs the intervening field teardown. Flags 0x2711
and 0x2730 stay clear in these cases. Reaching the `black01` roll
from this exit and unlocking Trade still need a playthrough.

**Editing the last scene.** The same check exports `pit01.lzws` in a
temporary directory, changes the two operands below in `code.csv` and
repacks `RPG_SCRIPT_J.pac`. It checks that only two bytes of decoded
code change and replays the edited archive through the same exit.

| Row | Original | Edited | Effect |
| --- | ---: | ---: | --- |
| 0x5518, `mov ax, imm16` | 0x3C | 1 | The initial wait takes one tick. Total waits drop to 371 ticks. |
| 0x5535, `mov bx, imm16` | 0x118 | 0x119 | Speaker 203 now delivers messages 281, 281 and 282. |

Restoring the CSV reproduces the compressed script and the complete
PAC byte for byte. Separate runs on the base, `shift-ov031` and
`shift-handoff` builds each rejected ten changes in RAM to the wait,
speaker, message, actor, camera mask and vector, next caption,
milestone, variable 13 and exit callback.

#### Six map changes and four background edits

Run the [map check](../../tools/check_story_maps.py) with Unicorn 2.1.4.
It follows each of the first six scenes above into the next script.
Omit `--all-languages` for English only.

```sh
python tools/check_story_maps.py build/eur build/eur/shift-ov031 --all-languages
```

**Leaving a map.** Each case loads the source models through slot 0,
then supplies case 8 to the field loader at 0x0216B0BC. The loader
clears field state +0x48 before calling slot 3. Starting the scene
with case 4 still active also copies the path but misses the fade.
The scene uses the same dialogue and presentation checks as above.
Command 0x280 sets +0x77C and +0x48 to 1. The VM stops at IP 0x19.

Each update calls 0x0215CD7C and 0x02169824. The state stays at 2
for updates 1–20 and reaches 3 on update 21. Update 22 runs slot 2,
clears 25 model slots, releases each live map allocation once and
leaves state 4. The next loader call releases the old script before
0x0216AC20 reads the message and script pair named by the saved path.
The heap check keeps any surviving caption allocations separate.

**Entering the next map.** After script registration the state reaches
5 and +0x77C clears. Slots 0 and 1 share a target in all five scripts.
The check verifies both the selector argument and its result before
checking the call from 0x0216B304. The new script loads its models.
In `std03` and `pit01`, command 0x84 changes +0x2A0 and +0x2A4 from
(0, 2) to (1, 0). Index the pointer table at 0x021C7ACC by the
command argument. Object allocation order differs between maps.

**Changing the backgrounds.** The check exports each destination
script and sets the replacement column in `backgrounds.csv` as follows.
The CSV row is a data offset. The call site is a code offset.

| Script | Call | CSV row | Original | Replacement | Next command and first argument |
| --- | ---: | ---: | --- | --- | --- |
| `dae05` | 0x9A2B | 0x36EA | `bg00` | `bg72` | 0xA01, 180 |
| `sta01` | 0x5AB0 | 0x2B9C | `bg38` | `bg16` | 0x480, 0x2BAA |
| `std03` | 0x4A91 | 0x2972 | `bg16` | `bg38` | 0x901, 0x27D8 |
| `pit01` | 0x7250 | 0x340E | `bg72` | `bg00` | 0x480, 0x341E |

Only the requested name fields change in the decoded scripts. The check
repacks `RPG_SCRIPT_J.pac`, runs the six cases again and compares
the palette, tile bytes and 768 sub BG3 cells to the original load
of each requested background. The linked handler decompresses the
graphics. A hook checks the DMA requests and copies the data.

**After the first background.** In `dae05`, the VM waits 180 ticks,
plays system caption 451 and loads `bg73`. The [entry check](../../tools/check_story_entry.py)
follows the minimap load in `dae05`, `sta01` and both `pit01` visits.
It verifies the marker, palette, tiles, screen, transform and field
bounds. Both visits to `std03` use command 0x10A to write 0x199,
0x7D0000 and 0x800 to view offsets +0x50, +0x54 and +0x58.
Only the second visit requests `std03_E_card_J.LZnsbmd` in slot 1.
The check intercepts the sound request for track 39 before playback.

**Editing actor resources.** The same temporary build swaps two
model paths and two animation paths in `paths.csv`. The following
offsets refer to the uncompressed data section. The VM uses offsets
from the script base, eight bytes earlier in `sta01` and ten in `pit01`.

| Script | CSV row | Original | Replacement | Effect at command 0x302 |
| --- | ---: | --- | --- | --- |
| `sta01` | 0x2CFA | `data/npc202.nsbmd` | `data/npc203.nsbmd` | Actor 5 model |
| `sta01` | 0x2D0C | `data/npc203.nsbmd` | `data/npc202.nsbmd` | Actor 6 model |
| `pit01` | 0x1106 | `data/fA04.nsbca` | `data/fA03.nsbca` | Actor 3, second motion on both visits |
| `pit01` | 0x1116 | `data/fA03.nsbca` | `data/fA04.nsbca` | Actor 3, third motion on both visits |

The six destinations issue 29 calls to 0x302 in total. The handler
at 0x0216375C resolves the model and up to four animation pointers,
then passes the slot, model, animation array and shadow selector to
0x0216CE30. The cases here use zero, one or three animations. Selector
1 loads `shadow_cha_M` and selector 3 loads `shadow_Dw_S`. Each check
compares the expanded RPG3D bytes before binding. For actor i at
`0x021BD348 + i * 0x3F4`, +0x98 and +0xB8 point to the model and
shadow objects. The main object's animation slots at +0x184, +0x188
and +0x18C point to the same records as actor +0xD4, +0xD8 and +0xDC.
An unused slot stays zero. Each live animation record holds the
corresponding buffer at +0x18 and a reference count of two at +0x1C.

In `sta01`, command 0x304 removes actors 10 and 11 before actors
5 and 6 take their object and animation slots. Each removal clears
both object pointers and all three animation pointers. Nine of ten
heap blocks disappear. A 20-byte node still points to actor +0x39C.
Restoring both CSVs reproduces all four compressed scripts and the
whole PAC byte for byte.

**Entering the next scene.** After command 1, the VM stops and
the map loader returns in state 6. Updates 1–20 leave it in state
7. Update 21 reaches 8 and update 22 calls slot 3 from 0x0216B3C8
with state +0x48 already zero. The test follows the live flag reads
to the first command and arguments of the next scene. Each pair starts
independently. The [melonDS test](save.md#ending-and-continue-in-melonds)
follows all six changes continuously from a prepared save.

Separate runs on the base, `shift-ov031` and `shift-handoff` builds
each caught eleven changes in RAM to the map request, fade, update
count, slot selection, script release and object writes. Fourteen
further checks per build caught changes to the minimap pointer and
name, bounds, view, model name, object and shadow pointers, animation
slot and buffer, release, position, camera, fade and next slot.

#### Credits and the return to the title

Run the [credits check](../../tools/check_story_credits.py) with Unicorn 2.1.4.
It replays the original and edited scripts. Omit `--all-languages` for English only.

```sh
python tools/check_story_credits.py build/eur build/eur/shift-ov031 --all-languages
```

The check loads the four layers from the slot 0 map call at 0x70C7.
It enters the last slot 3 scene separately, with the prerequisite flags
set. The layers stay live across all three captions. The linked field
dispatcher consumes the signal from 0xA8B, counts from 20 down to −1 in
21 updates and runs slot 2 at 0x929E. The only exit command is 1.
Cleanup visits all 25 model slots and frees 24 map blocks, the message
and script buffers and both VRAM managers.

The transition frees seven group 0 blocks. Message 280 contains a
`\Na` name tag in six languages, so the original scene also frees
two group 2 font sheets. Korean omits that tag. The edited sequence
skips message 280 in every language and needs neither sheet. Four
group 3 pool arrays survive until the heap is destroyed.

The [mode 11 transition](../shift.md#main-menu-destinations) installs
the credits dispatcher. The table counts calls to that dispatcher
from zero, independently of the scene's 430 or 371 wait ticks.

| Update | Result on BYYP |
| ---: | --- |
| 0 | Main BG3 gets `end_title_logo_EN`. Sub BG3 gets `staffroll_bg00_EN`. Both screens start at brightness −16. |
| 328–2,624 | Pages 01–08 load at intervals of 328 updates. |
| 2,688 | The scrolling step starts. Each 192-pixel page takes 576 updates. |
| 3,264–8,448 | Pages 09–18 alternate between sub BG2 and BG3. |
| 9,024 | The last scroll ends. |
| 9,260 | Main BG3 gets `end_KDE_logo_EN`. The two sound stop requests follow on the next update. |
| 9,628 | The save panel opens and the story path changes to `data/dae05.ws`. |
| 9,658 | The [automatic save](save.md#automatic-save-after-the-credits) publishes the story. |
| 9,807–9,808 | The panel finishes closing, the managers are freed and the title request is queued. |

Region 2 selects the `_EN` graphics in all seven languages. The check
compares tiles, screen cells and extended palettes in VRAM against the
three decompressed RPG2D members for each of the 21 uploads. The step
record and the 15 buffers for pages 09, 11, 13, 15 and 17 are still
allocated at the title request.

In separate RAM copies of the base, `shift-ov031` and `shift-handoff`
builds the test rejected eleven changes each. They affected the exit
counter, credits callback, page timer, extended palette, tiles, map,
save path, title callback, pending bit, VBlank color or saved story.

This run supplies field startup state, acknowledges presentation calls
as in the [scene check](#playing-the-seven-scenes) and substitutes
overlay file transfers, 3D initialization and audio services. It ends
before the title loads. A separate [melonDS check](save.md#ending-and-continue-in-melonds)
follows the unedited ending through the title and Continue into
`dae05` from a prepared English save.

## Edit background names

A fresh export includes `backgrounds.csv` in 95 script directories.
To add only this file to an older export, run the following once.
The exporter skips absent directories and refuses to overwrite a table.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_ws --backgrounds-only
python tools/configure.py eur --rpg-ws extract/eur_pac/rpg_ws
```

Edit **replacement** in `RPG_SCRIPT_J/dae05.lzws/backgrounds.csv`.
This example exchanges the two backgrounds.

```csv
offset,capacity,original,replacement
0x36ea,4,bg00,bg73
0x36f0,4,bg73,bg00
```

Use a name from `RPG2D.pac` with ASCII letters, digits or underscores.
Leave out the directory and extension. Keep the name within the original
capacity in bytes. The writer zero-fills unused space and rejects
conflicting changes in `data.bin`. It checks the original offset, name
and capacity and requires each row exactly once. An empty replacement
keeps the binary input. Older exports without this table still build.

```sh
ninja pac
python tools/check_rpg_paths.py build/eur --rom build/eur/pac/yugioh2011_eur.nds --trace-story dae05
```

Look for `bg73` at call 0x9A2B and `bg00` at 0x9A50. The
[linked replay](#background-selection-in-dae05) checks the selected
files and the bytes transferred to sub BG3. Run the same command
without `--trace-story dae05` to check the three resources for every
literal name. The CSV writer alone cannot tell whether a resource
exists. Clear both replacements and run `ninja pac-sha1` to verify
restoration.

**Verified in BYYP.** The [scanner](../../tools/rpg_ws.py) checks the
command 0x400 wrapper at 0x1686, including the argument and result
offsets. It follows a literal load into AX immediately followed by a
near call to the wrapper. The call target wraps at 16 bits. Subtract
the [data prefix](#observed-layout) from AX to get the CSV offset.
These 197 calls reference 197 strings with 100 distinct names. They
are separate from the `data/` paths and the four indexed rows in
[`std04`](#backgrounds-for-command-0x400). All 97 scripts round-trip
byte for byte. The full replay supplies every literal argument to the
linked dispatcher in both path modes. This tests each lookup and
transfer independently of whether a player can reach that call.

## Edit script labels

Use the UTF-8 `label.csv` in a fresh export. To add just this table
to older script directories, run the following commands. The exporter
refuses to overwrite existing tables and skips `duel02`, which starts
with another command.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_ws --labels-only
python tools/configure.py eur --rpg-ws extract/eur_pac/rpg_ws
```

Edit only **replacement**. The other columns give the offset in
`data.bin`, the capacity in **Shift JIS bytes** before the NUL and
the original text. A blank replacement leaves the binary data alone.
Use one line of text that round-trips through Shift JIS. The writer
rejects embedded NULs, overflow and conflicting edits. It zero-fills
the unused bytes of shorter strings. The table refers to the extracted
script's slot zero even if a separate code edit redirects that slot.

Try these four replacements together in a copy of the export.

| Script | Table | Offset | Replacement |
| --- | --- | --- | --- |
| `crs01` | `label.csv` | 0x2B1A | `TEST` (4 of 22 bytes) |
| `s_0010` | `label.csv` | 0x33BE | `テスト` (6 of 6 bytes) |
| `crs01` | `paths.csv` | 0x2B32 | `data/wht01.nsbmd` |
| `pop01` | `paths.csv` | 0x283C | `data/pop04.nsbta` |

```sh
ninja pac
python tools/check_rpg_paths.py build/eur build/eur/shift-ov031 build/eur/shift-handoff build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --trace-story crs01 --trace-story s_0010 --trace-story pop01 --trace-story duel02 --trace-story debug_map_o
```

Only the three edited members changed. In all four builds the
[linked replay](#following-command-3) copied the new strings and
passed `/RPG3D_MAP/wht01.LZnsbmd` and `/RPG3D_MAP_ANIM/pop04.LZnsbta`
to the model loader in the respective scripts. Non-ASCII text appears
as Unicode escapes in the trace. Clear all four replacements and run
`ninja pac-sha1` to reproduce the original ROM.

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
* Run the [path check](#check-paths-in-the-rebuilt-rom) to find candidate
  files and review changes to the references.

### Check paths in the rebuilt ROM

Run `ninja rpg-refs` to build the PAC ROM and compare its RPG paths
with the original ROM. Open `build/eur/pac/rpg_refs.csv` and filter
**change** to `changed`, `added` or `removed`. Each row identifies a
script and a data offset, so repeated names remain separate. Use the
same offset in `paths.csv` to find the edit. The report reads the
packed files and includes changes made directly in `data.bin`.

The columns **path**, **status** and **candidates** describe the new ROM.
The corresponding `base_` columns describe the original. A change to
the list of candidates counts even if the script path stays the same.
A missing string at a previous offset appears as a removal. Moving a
string to a new offset therefore produces two rows.

The [checker](../../tools/rpg_refs.py) compares lowercase names using
these rules.

* `.ws` maps to `.lzws` in `RPG_SCRIPT_J.pac`.
* For 3D models and animations it looks for the corresponding
  `.lznsb*` member in the `RPG3D*.pac` archives. This scope matters.
  In BYYP, 317 occurrences also match names in `RACE.pac`.
* For an extensionless path it looks for complete groups in a single
  `RPG2D*.pac`. A group requires NCGR and NCLR plus either NSCR or
  both NCER and NANR. A plus sign joins members of one group. A
  vertical bar separates alternatives.

A single candidate is a name match. The report does not determine
which caller uses a path, whether that path is reachable, or whether
an asset works with a particular model. The unedited BYYP ROM gives
the following counts.

| Path type | One candidate | Ambiguous | Unmatched |
| --- | ---: | ---: | ---: |
| `.nsbca` | 18,886 | 10 | 1,067 |
| `.nsbmd` | 5,763 | 0 | 1,249 |
| No extension | 3,122 | 0 | 21 |
| `.ws` | 1,108 | 0 | 110 |
| `.nsbta`, `.nsbma`, `.nsbtp` | 42 | 0 | 0 |
| **Total** | **28,921** | **10** | **2,447** |

The ten ambiguous occurrences refer to two animation names. Each
appears in both `RPG3D.pac` and `RPG3D_MAP_ANIM.pac`. Decompressing the
pairs and comparing their bytes shows that both copies of each animation
are identical in BYYP. Editing just one copy can make them diverge.
The [linked replay](#replay-file-requests) distinguishes the two callers.

The Ninja target reports findings without rejecting changes. To check a
single ROM or make a separate comparison fail on new issues, run the
tool directly.

```sh
python tools/rpg_refs.py orig/baserom_eur.nds
python tools/rpg_refs.py build/eur/pac/yugioh2011_eur.nds --base orig/baserom_eur.nds --fail-on-new
```

With `--fail-on-new`, a removed path or an added or changed row without
exactly one candidate returns a nonzero exit code. Unchanged ambiguities
and unmatched names in the base ROM pass. Use `--csv FILE` for a separate
report and add `--replace` to overwrite an existing CSV.

### Replay file requests

Install `unicorn==2.1.4` in the build environment. The
[replay](../../tools/check_rpg_paths.py) uses the scripts from the first
build or from `--rom`. Each build supplies its own linked code, symbols
and overlay addresses.

```sh
ninja sha1 mod shift-handoff
python tools/check_rpg_paths.py build/eur build/eur/shift-handoff
ninja rpg-refs
python tools/check_rpg_paths.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

**Verified in Unicorn.** Across the base, mod and 17 shifted layouts,
both values of the overlay 28 flag at 0x0215C64C give the expected names
for 1,489 distinct strings and seven controls. The converter skips one
leading slash. It replaces `mapdata/` with `/RPG3D_MAP/` and
`mapanimdata/` with `/RPG3D_MAP_ANIM/`. A name starting with `RPG2D_BU/`
returns immediately, bypassing extension changes. With flag zero, the
converter looks for the first dot in the first 255 bytes and inserts
`LZ` after it. Case is preserved.

| Input | Entry point | Last observation |
| --- | --- | --- |
| 97 paired scripts from synthetic story paths | [Case 4 at 0x0216B0BC](rpg_mes.md#requests-from-the-story-path) | PAC loads, [startup registrations](#startup-registrations), stop and cleanup. Direct mode covers requests only. |
| 95 slot zero entries after command 3 | [Command 0x80](#map-loading-for-command-0x80) with an empty slot | 87 complete loads and releases, eight stops at a missing path |
| 39 direct calls and eight sequences with a live map | [Command 0x81](#releasing-and-replacing-map-slots) and wait command 0xA01 | Empty slot checks, 16 waits and ten replacements |
| 125 script names | 0x0216ADE0, after message setup | Script file request |
| 506 animation names | 0x02168DD8 with the name supplied as a camera animation | Animation file request |
| 202 distinct stems without extensions | [Command 0x550](#sprite-requests-for-command-0x550) with controlled inputs | 179 complete sprite sets and 23 first requests |
| 22 immediate arguments in `black01` and `duel02` | [Command 0x380](#multicells-for-command-0x380) | Six requests per call, node placement, animation duration and unload |
| 197 literal arguments across 95 scripts | [Background names](#edit-background-names) | 100 distinct resource sets, both file modes, sub BG3 transfers and releases |
| Four background references in `std04` | [Command 0x400](#backgrounds-for-command-0x400) | Sub BG3 setup, palette and tile transfer requests, 768 map cells and three releases |
| Other names | 0x02166A44 with a supplied 3D directory | Converted string only |

Overlay 28 routes flag zero through `File_GetStoredSize` and `File_Load`
with alignment 4 and group 0. Flag one reaches `FS_OpenFile`. Outside
the paired story loads, the script and 3D probes skip model creation,
animation allocation and the size lookup. They stop at the request,
before reading any file. Passing a name to the camera
routine tests that caller's choice of directory.

#### Which animation copy to edit

All ten ambiguous occurrences have a direct call to script offset
0x0F35 in `__kishida_test.lzws` or `duel02.lzws`. The instructions load
actor 2 or 3 into AX, slot 4 into BX and the path offset into CX.
The helper writes command 0x31C. The replay decodes these arguments and
enters 0x02165678 with the script data, a present actor and an empty slot.
It follows 0x02163C68 through 0x02170304 to the request in overlay 28.

| Caller | Request for the first name with flag zero |
| --- | --- |
| Command 0x31C | `/RPG3D/hook_Dw_1st.LZnsbca` |
| Camera control case | `/RPG3D_MAP_ANIM/hook_Dw_1st.LZnsbca` |

For these script calls, edit the copy in `RPG3D.pac`. The replay checks
all 15 rows at 0x02180EDC with profile byte `gSaveProfile + 0x2E` set
to 0, 12 and 14. Values 12 and 14 select the second and third columns
on a match. The first hook name maps to itself in both columns and the
second has no row. The [static check](../../tools/check_shift.py) covers
23 additional pointers for name conversion, dispatch and overrides.
Fourteen separate changes in `shift-handoff` RAM failed the replay,
including swapped override columns and the wrong archive prefix.

**Edit check.** In a temporary export, replacing `data/hook_Dw_1st.nsbca`
at 0x2D6A in `duel02.lzws/paths.csv` with `data/hook_Dw_2nd.nsbca`
changed only data bytes 0x2D77–0x2D79. The rebuilt script requested the
second name in mod, shift and shift-handoff. The original slot at 0x2DBE
stayed intact. Clearing the replacement and saving the CSV again restored
the original ROM with `ninja pac-sha1`. Copying an older file over the CSV
can leave the generated script newer than its input. If `ninja rpg-refs`
still reports the edit, save the restored CSV again and repeat both checks.

**Open.** These cases do not establish which scenes reach the calls or
whether the changed animation displays correctly in game.

#### Sprite requests for command 0x550

**Verified in Unicorn.** In `debug_map_o.lzws`, the calls at code offsets
0x2FDF and 0x313E use helper 0x2DE1. It passes CX through DI for slot 1
and uses AX for slot 0. Both branches call 0x1730, which writes command
0x550. The padded code size leaves 14 bytes between the aligned base and
the start of the data. Subtract 14 from each immediate to find the CSV row.

| Immediate | Data offset | Slot | First request |
| --- | --- | --- | --- |
| 0x2058 | 0x204A | 1 | `RPG2D_BU/npc123_bu01_R.LZNCER` |
| 0x206C | 0x205E | 0 | `/RPG2D/item20.LZNCER` |

The [replay](../../tools/check_rpg_paths.py) checks the script instructions
and supplies those arguments to the dispatcher at 0x02165678. The handler
at 0x021642DC resolves the path and passes the slot to 0x02173664. For a
`data/` stem beginning with lowercase `npc`, it first converts the name
with `/RPG2D_BU/`. The second conversion at 0x0216703C removes the leading
slash. Other stems use `/RPG2D/` directly. The loader appends `.LZNCER`,
`.LZNANR`, `.LZNCGR` and `.LZNCLR` in that order for **both** flag values.
The [minimap](rader_map.md) call at 0x02169F14 uses the fixed name
`data/rader_pc`, independent of the script arguments.

Across 19 links, the test supplies decoded members from the ROM at the
file boundary, including the direct file API case. It intercepts allocation,
timing, transfers and releases. The linked code unpacks all four resources.
Slot 0 uses tile and palette offsets 0 and 0. Slot 1 uses 0xE000 and
0x200. The marker uses 0x1C300 and 0x600. Only the cell and animation
buffers remain resident at the end of the common loader. The static check
covers another 37 pointers for this path. Fourteen separate changes
in `shift-handoff` RAM failed the replay, including swapped suffixes,
an inverted archive choice, incorrect transfer offsets and missing releases.

**Edit check.** Replacing `data/item20` with `data/item15` at 0x205E in
`debug_map_o.lzws/paths.csv` changed just bytes 0x2067 and 0x2068. The
rebuilt script requested all four item15 files in mod, shift and
shift-handoff. Restoring the row returned the reference diff to zero
and reproduced the original ROM.

**Scope.** The two arguments above come from script instructions. The
broader check feeds each distinct stem to 0x550 as a controlled input.
It does not prove that every script uses this command or that the
edited graphic appears on screen.

#### Backgrounds for command 0x400

**Verified in BYYP.** In `std04.lzws`, the code at 0x6813 doubles the
index from 0x3606 and loads a halfword at 0x22D0 plus that displacement.
The call at 0x681D passes AX to 0x1686, which writes command 0x400 and
its argument. Subtract the 12-byte alignment gap from the table address
and each pointer to get offsets in `data.bin` and `paths.csv`.

| Row | Table entry in data | Path offset | Original value |
| --- | --- | --- | --- |
| 0 | 0x22C4 | 0x22CC | `data/evbg13` |
| 1 | 0x22C6 | 0x22D8 | `data/evbg13_EN` |
| 2 | 0x22C8 | 0x22E8 | `data/evbg13_EN` |
| 3 | 0x22CA | 0x22F8 | `data/evbg13_EN` |

The [replay](#replay-file-requests) checks those instructions and feeds
each table argument to the linked dispatcher at 0x02165678. The path
runs through 0x02164198, 0x02173488 and 0x021680E0. The last routine
copies 16 bytes from the context pointed to by overlay 28 at 0x0215C650.
The test supplies a zeroed context. The helper at 0x02167FBC appends
each extension before conversion. With flag zero the files under
`/RPG2D/` end in `.LZNCLR`, `.LZNCGR` and `.LZNSCR`, in that order.
Flag one gives `.NCLR`, `.NCGR` and `.NSCR`. Both file hooks supply
decoded members from `RPG2D.pac`.

The linked code sets sub BG3 control to 0x1F94. The test intercepts
cache flushes and both channel 3 copy requests, comparing their source
bytes with the decoded payloads. The linked map copy runs in emulated
memory with guard bytes on both sides. All three buffers are released
in load order. All eight row and flag combinations passed in each of
the 19 links. The replay detected 11 isolated changes to the extensions,
BG selection, synchronization calls and buffer releases in `shift-handoff`
memory.

| Member | Decoded offset | Size | Destination | Checked result |
| --- | --- | --- | --- | --- |
| [NCLR](nclr.md) | 0x28 | 0x200 | 0x05000400 | Palette request |
| [NCGR](ncgr.md) | 0x30 | 0xC000 | 0x06214000 | Tile request |
| [NSCR](nscr.md) | 0x24 | 0x600 | 0x0620F800 | 32 × 24 cells written |

**Combined edit.** Both backgrounds share the same map but have different
palettes and tiles. In a copy of `std04.lzws/paths.csv`, set the replacement
at 0x22D8 to `data/evbg13`. In `RPG2D/evbg13.lznscr.map.csv`, change
cell (0, 0) to tile 1 with `hflip` set to 1. Enable both input directories
with `--rpg-ws` and `--maps`, run `ninja rpg-refs` and use the replay's
`--rom` option on the rebuilt PAC ROM.

Only the two edited members changed. The script data changed at
0x22E3–0x22E5 and the decoded map at 0x24–0x25. In mod, shift and
shift-handoff, rows 0 and 1 requested the original evbg13 palette and
tiles and wrote 0x0401 at 0x0620F800. Rows 2 and 3 kept the English
assets and wrote zero. Restoring both CSVs cleared the reference diff
and reproduced the original ROM. Scene reachability, the mapping of
indices to languages and the rendered result remain open.

#### Multicells for command 0x380

**Verified in BYYP.** The [replay](../../tools/check_rpg_paths.py)
checks each `mov ax, imm16` followed by a call to 0x1669. This helper
clears BX, stores AX and BX as the low and high halves of the argument,
then writes 0x380 at 0x1672. Subtract the padding from AX to get the
offset in `paths.csv`. The two scripts also call the helper with AX
cleared to unload the current set.

| Script | First load in each run | Loads | Padding | Calls with AX zero |
| --- | --- | ---: | ---: | --- |
| `black01.lzws` | 0x3FC3 | 8 | 4 | 0x4033, 0x404C |
| `duel02.lzws` | 0x35A6, 0x3DEE | 7 each | 0 | 0x3627, 0x3E77 |

Consecutive loads in each run are eight bytes apart. The 22 arguments
select 14 distinct stems. The replay starts the linked dispatcher at
0x02165678 with each argument and its script data. The handler at
0x02164178 resolves a nonzero argument, then calls 0x0216C24C. The loader
at 0x02167384 requests `/RPG2D/<stem>` with the following suffixes in
order for **both** file modes.

| Suffix | Use |
| --- | --- |
| `.LZNCER`, `.LZNANR` | Sprite cells and animation sequences |
| `.LZNMCR`, `.LZNMAR` | [Node placements and group animation](multicell.md) |
| `.LZNCGR`, `.LZNCLR` | Tile and palette transfers at offset zero, engine argument 2 |

The test supplies decoded members and intercepts memory allocation,
transfers, synchronization and frees. Tiles and palette are released
immediately after their respective transfers. Argument zero releases
the four remaining banks in load order and clears 0x021BCA08 + 8.
The separate allocation at 0x02167328 uses 0x5C bytes per animation
slot. The test selects entries 0 and 9 of the ten-entry work table at
0x021B8440 and explicitly calls 0x021672D8 to release each allocation.

With the name present, the field branch at 0x0216BDE0 submits the
animator at 0x021BCAC0 for drawing and then advances it by 0x1000.
The replay checks the origin (128, 96), signed node offsets in units
of 1/4096 pixel at 0x02042734 and each slot's NANR sequence at
0x02041C5C. All 14 groups have one non-looping NMAR frame. After
the first update the test advances to the last active tick and checks
that the next tick stops playback. The `g_over_obj01_up` variants use
two slots for 20 ticks. The `spw_obj01` variants use eight for 261 ticks.
After unload the same branch skips the draw. Both flags passed in
all 19 links. The static check covers 29 additional pointers.

**Combined edit.** Use temporary copies of the following inputs. Enable
their roots with `--rpg-ws` and `--multicells`, run `ninja rpg-refs`
and [replay the rebuilt ROM](#replay-file-requests) with `--rom`.

| Input | Change |
| --- | --- |
| `RPG_SCRIPT_J/black01.lzws/paths.csv` | At 0x2468 replace `data/g_over_obj01_up_E` with `data/g_over_obj01_up_S` |
| `RPG2D/g_over_obj01_up_s.lznmcr.csv` | In group 0, node 0 set sequence 0, X −17 and Y 9 |
| `RPG2D/g_over_obj01_up_s.lznmar.csv` | Set the first frame's duration to 7 |

Only these three members changed. In mod and shift-handoff, 0x3FCB
requested the new set. Both flags produced the edited sequence, offsets
and seven-tick duration. Restoring the inputs cleared the reference
diff and reproduced the original ROM. If a copy retains old timestamps,
check that Ninja rebuilds `black01.lzws` before checking the hash.

**Open.** These tests enter individual branches. They do not determine
which language or scene reaches each load, the natural lifetime of the
work allocation or how the submitted sprites look in game.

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

In overlay 31, `0x02166858` handles the directory conversion. The
`strncmp` call at `0x02166894` tests the five bytes of `data/` at
`0x021866A4`. On a match the routine copies a caller-supplied prefix
and appends the remaining text. The extension scan starts at `0x021669B4`.

Overlay 31 passes several 3D directory prefixes through the wrapper
at `0x02166A44`. Calls at `0x02168E04` and `0x02168E18` use `/RPG3D/`
and `/RPG3D_MAP_ANIM/` respectively. The call at `0x02171888` uses
`/RPG3D_MAP/`. Calls at `0x0217A030` and `0x0217A044` use `/RPG3D_TI/`.

The wrapper at `0x02166A60` supplies the two script directory prefixes
`/RPG_SCRIPT_J/` and `/Data/RPG_SCRIPT_J/`. Comparing the 125 distinct
`.ws` names with lowercase `.lzws` members in that archive gives 89
matches. The other 36 names account for 110 occurrences.

The [sprite replay](#sprite-requests-for-command-0x550) resolves 154
distinct stems in `RPG2D_BU.pac` (2,763 occurrences) and 25 in
`RPG2D.pac` (355 occurrences). Fourteen of the latter also have
NMCR and NMAR files. [Command 0x380](#multicells-for-command-0x380)
uses all six members for these stems. The reference report groups
the four common sprite files. The replay checks the extra two.
For the other 23 stems the replay stops at the first NCER request.
Two names in `std04.lzws`, `evbg13` and `evbg13_EN`, account for four
occurrences with NCGR, NCLR and NSCR files. The 21 names without a
matching set all occur in `debug_bustup_test.lzws`.

Two tables explain why a search for immediate path offsets misses these
names. In `debug_bustup_test`, 90 consecutive halfwords at data offset
0x203A point to stems after subtracting 4. They include all 21 missing
sets. The indexed read at code offset 0x32BA sends CX to helper 0x2DE1.
The [second table](#backgrounds-for-command-0x400) selects backgrounds
for command 0x400 in `std04`.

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

The [story replay](rpg_mes.md#loading-both-members) checks the decompressed
script at 0x02162B4C before running it. The scratch buffer starts
at 0x02198360. The aligned argument base at 0x02198304 +0x28 starts
`(-dataOffset) & 3` bytes into this buffer. The pointer at +0x24 adds
`dataOffset & 15` to that base. The test checks the entire copy including
the leading bytes before the data section, and both code pointers at
+0x2C and +0x30. BYYP exercises all eight even remainders modulo 16.

A linear decode with Capstone in 16-bit x86 mode starting at address
zero consumes exactly codeSize bytes in every file. Across 1,902,922
bytes it yields 765,557 instructions. To check the boundaries, record
each instruction start and collect immediate targets of jumps and
calls, masking the targets to 16 bits. All 92,477 such targets land
on instruction starts within their own script. The editor also checks
11 relative `loop` targets, bringing the total to 92,488. It exposes
208,560 other immediate operands. Rebuilding the original CSVs and
data sections reproduces all 97 compressed scripts byte for byte.
Instructions outside the tested paths and the role of unk_34 remain open.

## Script command dispatch

From the repository root, run the [dispatcher check](../../tools/check_story_dispatch.py)
with Unicorn 2.1.4 after building the requested images.

```sh
python tools/check_story_dispatch.py build/eur build/eur/shift-ov031 build/eur/shift-handoff
```

Overlay 31 calls 0x02165678 at 0x02162B90 with the command in R0
and a pointer to the arguments in R1. The check tries each value
from 0 through 0xFFFF. This covers the low halfword used by these
script wrappers. The dispatcher takes a full word.

| Inputs | Count | Observed path |
| --- | ---: | --- |
| Recognized commands with a handler | 177 | Pass the argument pointer in R0 to a distinct handler |
| 1 | 1 | Clear the interpreter state at 0x02198318 without calling a handler |
| Remaining values | 65,358 | Return zero and leave the interpreter state alone |

For the first two rows, the common exit at 0x02166850 copies R4
to R0. The interpreter keeps the address of the script data pointer
in R4 and compares R0 with 1 on return. The check supplies that
address, intercepts each handler and makes it return 1 to distinguish
the two values. It checks the destination, argument, state, return
value, stack and R4. It does not interpret every handler's arguments
or establish which commands a player can reach.

The [handler list](../../tools/check_story_dispatch.py) follows ROM
address order. In particular 0x340 follows 0x308, 0x559 follows
0x552 and 0x889 follows 0x883. Four functions in the same interval
are helpers. Command 0x100 calls 0x02163168 five times to format
view diagnostics. Commands 0x280 and 0x281 call 0x021634A8 to request
a map change. The check separately executes `Story_SaveActorPositions`
(0x02164ED0) and `Story_LoadActorPositions` (0x02164F40)
on [20 distinct actor positions and angles](save.md#story-actors-and-variable-1).
Passing 37 to the first helper sets variable 1 to 37. The second
restores exactly 14 bytes per actor and clears that variable.

On each of the three builds above, the check caught six independent
changes in RAM. Removing the 0x302 call, dropping the stop store
or changing either return path failed the command sweep. Limiting
the save loop to 19 actors or skipping the angle store failed the
position check.

## Startup registrations

To find the instruction that assigns a script offset to a particular
slot, run the following command on an extracted member.

```sh
python tools/rpg_ws.py registrations extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/crs01.lzws
```

The output lists `slot,code_csv_offset,target` in call order. Look up
`code_csv_offset` in [code.csv](#edit-script-operands-and-data) to edit
the value of `mov bx, imm16`. Both offsets count from the start of code.
The listing checks the BYYP startup pattern, including the two command
stores, distinct slots in the observed range 0–27 and targets at instruction
boundaries before the registration block. Several slots can share a target.
These checks apply to the listing and replay. The general operand editor
accepts any 16-bit value for this instruction.

The call at script offset 2 enters the registration block. Each call to
0xE7 supplies a slot in AX and a target in BX. There are 980 calls across
97 scripts. Most have ten each, with eleven in `duel01`, thirteen in
`s_0010` and sixteen in `debug_bustup_test`.

**Verified in Unicorn.** The [replay](#replay-file-requests) runs the
linked interpreter through its return to 0x0216AE9C and compares the
following writes with the listing for every pair.

| Script IP after the instruction | Observed effect |
| --- | --- |
| 0xFF | The store at 0xF9 writes command 4 to the low halfword of the first data word. At 0x02165678, R1 points to the slot and target words at data + 4 and + 8. |
| 0xFF | The handler at 0x02162C3C writes the target to `0x021BCB78 + 4 * slot`. The interpreter clears the full command word at 0x02162B9C. |
| 0x105 | The script writes zero to the high halfword and continues. |
| 0x19 | After the registration block returns, the store at 0x13 issues command 1 with argument zero. The interpreter stops and clears the command before the high halfword store. |

### Dispatching registered entries

Use the [linked replay](#replay-file-requests) to trace selected scripts
by their file stems. Each line shows the dispatcher case, slot, starting
offset, first opcode, first command and the IP just after its store.
Without `--trace-story` the full replay checks all 97 scripts.

```sh
python tools/check_rpg_paths.py build/eur --trace-story crs01 --trace-story s_0010
```

**Verified in Unicorn.** The setup at 0x0216BB10 fills six words at
0x02186878 once, copies them to 0x021BD2C4 on both cold and warm starts
and requests overlay 47. The replay calls four linked address updates
in isolation. Each adds 0x80 to the first live word, reaching the slot
selector at 0x0216C328. For inputs 0–29 this function returns the input.
A second selector at 0x0216C36C returns 1 for input 0 and otherwise
agrees. The test supplies this alternative explicitly for one control.
Which selector the hardware uses during a scene remains open.

After startup the test restores the overlay BSS and registers before
each case at 0x0216B0BC. This prevents a pending command in one script
entry from becoming the first command in the next. The following counts
are per unedited link. Offsets refer to state at 0x021BCB24.

| Case | Selector input | Slot | Call to interpreter | R1 | First command is 1 |
| --- | --- | --- | --- | --- | --- |
| 3 | 2 | 2 | 0x0216B1BC | 0 | 91 of 97 |
| 5 | 0 | 0 | 0x0216B304 | low 16 bits of +0xD0 | 0 of 97 |
| 8 | 3 | 3 | 0x0216B3C8 | low 16 bits of +0xD0 | 20 of 97 |
| 5, alternative selector | 0 | 1 | 0x0216B304 | low 16 bits of +0xD0 | 1 of 97 |

Case 3 copies +0xCC to +0xD0 and clears two 15-word arrays before
calling the selector at 0x0216B1A0. Case 5 sets the field bounds to
±0x3E8000. Case 8 clears +0x48. The test seeds +0xD0 with 0x5678ABCD
so the last three rows pass 0xABCD. R2 is zero throughout.

Each call passes the low halfword from the registered slot to 0x02162B4C.
The test checks the initial IP, executes the first instruction and runs
to the command dispatcher at 0x02165678. For all 388 entries, the six
bytes before the current IP encode a store of the observed command to
the first data word. The 112 immediate stops run through command 1 and
return to the caller. Slot zero also continues through command 3 as
described below. These are isolated entries with synthetic state.
A complete story scene remains open.

#### Following command 3

**Static decoding.** In 96 scripts, the slot zero prologue loads AX
with an immediate and calls the helper at script offset 0xCE. The helper
writes the argument at data + 4 and issues command 3 at IP 0xDD.
The [editor](#edit-script-labels) subtracts the data alignment prefix
from the argument. For `crs01`, 0x2B26 − 12 gives 0x2B1A. For
`s_0010` the prefix is zero. Resolving the pointer matters because
one script contains its label twice. The original 96 strings contain
6–38 bytes each and decode to 92 distinct Shift JIS labels.

**Linked execution.** In case 5, 0x0215F744 adds the nonzero argument
to the base at 0x02198304 + 0x28. The replay checks both pointers at
0x02162C30, fills the 256-byte stack buffer with a marker and checks
the copy at 0x02162C34, including the NUL and untouched tail. The
handler immediately frees that stack space. Display of these labels
has not been established.

The next dispatch at 0x02165678 is command 0x80 at IP 0x01B7 in 95
scripts. In `debug_map_o` it is 0x901 at IP 0x1D50. The remaining
script, `duel02`, starts with 0x10A at IP 0x0558 and skips the copy.

For 0x80 the adapter at 0x02162C88 takes an index and nine offsets.
The replay checks four registers and six stack arguments at 0x0217173C.
The index is zero except for 7 in `__kishida_test`. Zero offsets stay
null. The other 359 arguments point to 353 model paths, five texture
animations and one joint animation. The test starts with empty model
slots at 0x021C7AC8, stride 0x130. It checks the original name saved
at 0x021C69C8 and the first call to 0x02150184 in overlay 28.

| Argument | Unedited requests | Lowercase member matches |
| --- | ---: | ---: |
| R1, `/RPG3D_MAP/` | 95 | 88 |
| R2, `/RPG3D_MAP_ANIM/` | 6 | 6 |

#### Map loading for command 0x80

The [map replay](../../tools/check_map_models.py) runs inside the
[story loader](rpg_mes.md#loading-both-members). Use the following
four cases to compare a plain map, a map with animation, an absent
first model and a missing auxiliary model.

```sh
python tools/check_rpg_paths.py build/eur --trace-story crs01 --trace-story pop01 --trace-story duel02a --trace-story lan04
```

**Verified in controlled execution.** The call at 0x0215F484 enters
0x02168204. The replay runs this initializer up to 0x02168268, before
the graphics requests. It stores a pointer to a 0x1A4-byte context at
0x021BCB24. Overlay 28 constructs four pools at 0x0214FCAC. Each has
an eight-byte descriptor and a separate array. The allocator at context
+0x1C and the callback at 0x021681B4 are shared through 0x0215C650.

| Context offset | Capacity | Entry size | Observed use |
| --- | ---: | ---: | --- |
| +0x2C | 100 | 0x664 | Object with model and animation links |
| +0x30 | 100 | 0x64 | Model record with a path at +0x24 |
| +0x34 | 300 | 0x20 | Animation record |
| +0x38 | 100 | 0x18 | Constructed here, purpose open |

With the file flag clear, 0x02150184 calls 0x021504F4 for the model
and 0x02150574 for a non-null animation. Both pass the path to
0x0214CA4C, which calls 0x0214C968 without a size output. The linked
code looks up the stored size and opens the file again to load it.
The test checks both lookups, the four-byte header read, the full
member read and the entire expanded buffer before binding.

The first model uses path argument 1 of 9 after the slot index.
Arguments 2 and 3 supply the optional animation in priority order.
The stock examples use argument 2. The remaining layers use arguments
5, 6 and 7 independently. Objects go to slot offsets +4, +8, +0xC
and +0x10. Each receives the vector (0, 0x400, 0) at +0x24. The
model pointer at object +0x180 leads to the first model in MDL0
at record +0x18, the BMD0 buffer at +0x1C and reference count 1 at
+0x20. The animation at object +0x184 holds its buffer at +0x18.
Each completed model triggers the shared callback twice.

| Unedited slot zero runs | Count |
| --- | ---: |
| Model arguments in the scripts | 353 |
| Successful model loads, including repeats | 322 |
| Successful animation loads | 6 |
| Entries reaching the return at 0x02162D94 | 87 |
| Entries stopped at the first missing member | 8 |

Seven scripts request a first model spelled `deul` with suffixes
`02a`, `02b`, `03a`, `03b`, `20`, `21` and `22`. In `lan04` the first
model `lan03` loads, then `sys_lan03_wa` fails. These eight failures
leave 23 further model arguments untried. On each failure,
`File_GetStoredSize` returns zero. The [allocating loader](../../src/main/file.c)
still calls `File_OpenLocalized`, then passes its null return to
`Str_Find` at 0x0201691A. The replay stops before the string read.
Removing the animation, third or fourth model of `pop01` separately
in memory reproduced the same stop after one, two or three models.

After each successful return, the test compares two ways to release
the slot from the same state. It checks the four pointers, auxiliary
links, pool flags, overlay allocation count and live heap blocks.
It restores the pre-command heap and counters between isolated cases, including
partial loads. Filesystem reads use the ROM's PACs at simulated
cartridge bases. The test supplies square roots and division results
and skips sound, interrupt waits, cache maintenance and SDK graphics
resource setup and release. Which entries run in play, texture uploads
and rendering remain open.

**Occupied slot experiment.** In a separate controlled run, save the
registers and six stack arguments at 0x0217173C. In `shift-handoff`
use the linked symbol for that function. At the return to the adapter,
restore just those inputs and call the function again without releasing
the slot. In both `crs01` and `pop01`, the four object pointers were
cleared before the next request, but the three layer lists remained.
Their heads in the original link are at 0x021C698C, 0x021C6990 and
0x021C6980. Each 20-byte node refers to slot +0x14, +0x24 or +0x34
through its word at +8.

With the same inputs the lists grew to two nodes each. The explicit
release at 0x02171A0C removed both copies, leaving two story allocations.
With the three words at SP +4, +8 and +12 cleared on the second call,
the release left five allocations, including the three earlier nodes.
This tests two supplied call sequences. A caller that releases the
slot first can produce a different result.

#### Releasing and replacing map slots

To find a release in a script, list the instructions that set up the
slot and call the wrapper at 0x01C4. The offsets are relative to the
start of the bytecode. For example, the first row for `dae05` sets
AX to 1 at 0x608E and calls the wrapper at 0x6091.

```sh
python tools/rpg_ws.py map-releases extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/dae05.lzws
python tools/check_rpg_paths.py build/eur --trace-story dae05 --trace-story pop02 --trace-story lan03 --trace-story pop01 --trace-story std04
```

Across all 97 scripts the tool finds 39 direct calls in 12 scripts.
Eight clear AX and 31 load a literal. The wrapper sign-extends AX into
the word at data +4, then issues command 0x81. The replay starts each
case at the setup instruction with an empty slot. It checks the slot
number, the command, IP 0x01D3 and the return address from the
dispatcher. These counts exclude indirect calls and say nothing about
how often an entry runs in play.

The 87 successful initial loads above each have two cleanup tests.

* **One slot.** Command 0x81 at 0x02165678 reaches 0x02162D9C.
  The adapter forwards the slot to 0x02171A0C. For each live auxiliary
  object, 0x021733A4 removes nodes whose word at +8 points to the
  corresponding layer in this slot.
* **Scene reset.** Case 3 calls 0x0216AB88 at 0x0216B194. A first
  pass removes group 1 nodes. The map nodes belong to group 0.
  The sweep at 0x021714A4 clears seven lists, visiting the three map
  lists in layer order 1, 3, 2. Only then does 0x0217150C call
  0x02171A0C for slots 0 through 24. In `crs01`, the allocation count
  goes from nine to six before the loop and to two afterwards. The
  two story allocations survive both cleanup tests.

The following bytecode sequences exercise releases with a live slot.
All offsets in the table are supplied entry points. A dash means
the VM reaches every release from the load without another supplied IP.

| Script | Slot | First load | Separate release entries |
| --- | ---: | --- | --- |
| `dae05` | 1 | 0x6061 | — |
| `pop02` | 2 | 0x3E3E | — |
| `lan03` | 0 | 0x60CF | 0x4DD3, 0x5E15, 0x650C, 0x69FF |
| `pop01` | 1 | 0x4A3C | 0x3700 |
| `std04` | 0 | 0x6B6B | 0x470D |

In each of the first two scripts, three loads alternate with three
releases. Five waits of 15 updates separate the commands. The six other
cases preload a slot, enter at the specified release, wait one update
and reload the same slot. The heap stays live throughout each case.
This adds 34 model loads, 12 releases by command 0x81, 16 waits and ten
replacements to the initial load tests.

Command 0xA01 reaches 0x02164DA4. With the mode flag clear, it sets
VM status 2 and writes state 5 and the count to offsets +0xC8 and
+0xE4 of 0x021BCB24. The test calls 0x0216C214 once with the signed
byte at +0x6C0 set to 1 to check that the count holds. It then sets
the byte to zero and checks each decrement. At zero the state becomes
1 and the test resumes the VM through 0x02162BCC. This exercises the
countdown separately from the frame loop.

**Editing just the second load.** Each of the first two scripts uses
three copies of the same pair of paths. In a copy of the
[path export](#edit-resource-paths), set the following replacements.

| Script | Offset in data.bin | Replacement in paths.csv |
| --- | --- | --- |
| `dae05` | 0x27E0 | `data/crs01.nsbmd` |
| `dae05` | 0x27F8 | `data/sys_crs01_wa.nsbmd` |
| `pop02` | 0x236C | `data/crs01.nsbmd` |
| `pop02` | 0x2382 | `data/sys_crs01_fl.nsbmd` |

Run `ninja pac` and add `--rom build/eur/pac/yugioh2011_eur.nds` to
the replay command. In the base, `shift-ov028`, `shift-ov031`,
`shift-handoff` and `mod` links, only the middle load used `crs01`.
The first and third kept `dae05_Dwobj` or `pop02_DwA`. Both scripts
kept identical bytecode. Only these two members changed in the rebuilt
ROM. Clearing the four replacement cells reproduced BYYP byte for byte.
Use `ninja pac-sha1` to check restoration.

#### Loading several map slots

List the consecutive map loads that follow the [slot zero label](#following-command-3).
The setup and call offsets refer to the bytecode. The model offset
matches a row in [paths.csv](#edit-resource-paths).

```sh
python tools/rpg_ws.py map-loads extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/crs01.lzws
python tools/check_rpg_paths.py build/eur --trace-story crs01 --trace-story emp01 --trace-story tur01
```

| Slot | Setup | Call | Model offset | Model |
| ---: | --- | --- | --- | --- |
| 0 | 0x6A08 | 0x6A2B | 0x2B32 | `data/crs01.nsbmd` |
| 1 | 0x6A31 | 0x6A52 | 0x2B8C | `data/crs01_doorA.nsbmd` |
| 2 | 0x6A58 | 0x6A79 | 0x2BC0 | `data/crs01_doorB.nsbmd` |

The scanner starts at the return from 0xCE. It follows literal calls
to 0x132 until the first different instruction sequence. AX and BX
hold the low and high halves of the slot index. CX and DX carry the
first two offsets. The wrapper reads seven more words at BP +4
through +0x10 and writes nine zero-extended offsets at data +8
through +0x28. The caller drops 14 bytes from the stack. Resolve
each near call modulo 65536 to include `crs02` and `dae05`.

Across 97 scripts the scanner finds 143 calls. Seventy scripts have
one, 25 have two to seven, and two have none in this position.
The replay runs each of the 25 longer sequences from its registered
entry without restarting the VM or clearing the heap between loads.
It checks the index and all nine arguments against the bytecode.
These runs cover 73 occupied slots, 179 model loads and 106 auxiliary
layer nodes. They include the first load of each sequence, also
measured in the [single-slot tests](#map-loading-for-command-0x80).

At 0x02173260 the game follows the next pointers to append a node.
Each list has its own numbering. In `crs01`, the first auxiliary list
contains slots 0, 1 and 2. Only slot 0 appears in the other two lists.

| Node offset | Value |
| --- | --- |
| +0 | Previous node or zero at the head |
| +4 | Next node or zero at the tail |
| +8 | Address of the layer within the owning slot |
| +0xC | Byte holding the list length at insertion |
| +0x10 | Group, zero for these layers |

**Removing a door.** The test supplies command 0x81 separately for
each live slot from the same saved state. There is no direct call
to that wrapper in `crs01`. Removing slot 1 joins slots 0 and 2 in
both directions. The ordinal bytes stay 0 and 2. The overlay count
falls from 15 to 12. The surviving slots, object and model records,
animations and expanded files must retain their bytes. The live heap
must lose exactly the blocks allocated by the removed slot.

Starting again with all three slots occupied, the scene reset frees
five nodes before the 25-slot loop. The count goes from 15 to 10
and then to two. The same tests cover the six slots in `tur01` and
the seven in `emp01`, including slots with no auxiliary layers.

**Swapping the doors.** In a copy of the `crs01` export, put the
original path from 0x2BC0 in the replacement column at 0x2B8C and
vice versa. Swap the auxiliary paths at 0x2BA4 and 0x2BD8 the same
way. Rebuild with `ninja pac` and add
`--rom build/eur/pac/yugioh2011_eur.nds` to the replay. The model
trace should show door B in slot 1 and door A in slot 2.

The base, `mod`, `shift-ov028`, `shift-ov031` and `shift-handoff`
links loaded both swapped pairs. Only `crs01.lzws` changed in the
PAC, with identical bytecode. Clearing the four cells reproduced the
original ROM byte for byte. Run `ninja pac-sha1` after restoring the
paths. This checks file selection and lifetime before rendering.
Door animations and the visible result in play remain unverified.

#### A conditional release in dae05

```sh
python tools/check_rpg_paths.py build/eur build/eur/shift-ov031 --trace-story crs01 --trace-story dae05
```

The [branch replay](../../tools/check_story_branches.py) continues
after the last initial map load, before any injected releases. Each
case restores the live scene, interpreter stack, registers, profile
settings and story save. It sets the test inputs in memory through
the [save variable functions](../../src/main/save_variables.c), resumes
at 0x02162B94 and stops at 0x02165678 for each dispatch. It checks
the CALL return address immediately before the wrapper IP. An IP
seen while fetching a jump operand alone does not prove a call.

In `dae05`, call 0x99A9 reads flag 0x28B9. Only a set flag leads
to the second read at 0x99B3. The script itself issues command 0x81
at call 0x99BD in one of the four cases. All reach command 6 at
IP 0x124. The live records, linked lists and heap agree with the
independent single-slot tests.

| 0x28B9 | 0x28C0 | Commands after the two loads | Live slots | Overlay count |
| ---: | ---: | --- | --- | ---: |
| 0 | 0 or 1 | 0x901, 6 | 0 and 1 | 12 |
| 1 | 0 | 0x901, 0x901, 0x81, 6 | 0 | 9 |
| 1 | 1 | 0x901, 0x901, 6 | 0 and 1 | 12 |

Command 6 at 0x02162C70 returns the entire region word at
`gGameState + 0x30`. The script saves the low halfword at VM argument
base +0x37D2. Each flag pair runs with four input sets. The last
region is synthetic and distinguishes the word from the stored halfword.

| Region | Variable 0 | Flags 0x295A, 0x295B | First command after the variable decisions |
| --- | ---: | --- | --- |
| 0 | 0 | 0, skipped | 0x400 at call 0x9A50, `bg73` |
| 1 | 19 | 0, skipped after 0x308 and 0x30C | 0x400 at call 0x9A50, `bg73` |
| 2 | −1 | 1, 0 | 0x400 at call 0x9A2B, `bg00` |
| 0x12340003 | 32767 | 1, 1 | 0x400 at call 0x9A50, `bg73` |

#### Reach one actor from farther away

To open the red-capped character's menu from the entrance of `bik01`,
set `BIK01_EXTEND_ACTOR_3` to 1 in
[story_actor_commands.c](../../src/ov031/story_actor_commands.c).
Leave the move and turn options at 0. Start with the unmodified ROM.

```sh
ninja sha1
python tools/check_story_actor.py build/eur
# Set BIK01_EXTEND_ACTOR_3 to 1.
ninja mod
python tools/check_story_actor.py build/eur/mod --extend-actor-3
```

The position command at 0x45B5 sets a range of 21 units instead of
the default 15 for slot 3. It still places the actor at (−20, 0, 40).
The edit uses the same path, slot and coordinates as the
[placement example](#move-one-actor-in-bik01), including any future
calls that match those inputs. The player starts at (0, 0, 41), so
the distance is √401, just over 20 units. A range of 20 still fails.

**Check in melonDS.** Use the [entrance save](#turn-one-actor-in-bik01).
After the room appears, wait for the player to stand still, then
press A once without walking. These are the results with the English
save in melonDS 1.1.

| Edit | Actor X | Range | Green marker | Result of pressing A |
| --- | ---: | ---: | --- | --- |
| Original | −20 | 15 | Hidden | No menu |
| Extend only | −20 | 21 | Visible | Talk, Duel, Duel Statistics |
| Move only | −12 | 15 | Visible | Talk, Duel, Duel Statistics |

The range edit added 96 bytes to the handler and 128 to the aligned
overlay 31 image. Restore the option to 0 and run `ninja sha1 mod`.
The comparison ends at the menu. The [Talk example](#choose-a-reply-by-dp-balance)
continues from here.

**How the game picks an actor.** The selector at 0x0216EF40 scans
38 slots, skipping the player, disabled interactions at actor +0x36
and actors without a primary model. It compares XYZ distance strictly
below the target's range at +0x68. Among eligible actors it favors
the smallest angle from the player's facing direction. A closer
actor to the side can lose to one straight ahead. The local arrays
hold six candidates with no visible capacity check. Avoid increasing
many overlapping ranges. A separate check at 0x0216F228 ignores Y.

The selector hides the marker when the target's wait field at +0x378
is set. An activation queues 200 plus the slot at player +0x134 and
sets +0x138. The consumer at 0x02169744 clears the pending flag.
With slot 3 and the normal field state, entry 12 starts at 0x49F7
in `bik01`. The branch at 0x4A1D leads to the choice command at
0x3F15. The [linked check](../../tools/check_story_actor.py) runs
these steps with synthetic model buffers and emulated math registers.
It calls the selector directly and stops at command 0x886. The
emulator runs cover the button press and the rendered options.

**Script controls.** The [three commands](../../src/ov031/story_marker_commands.c)
take the signed low byte of the slot followed by fixed-point arguments.
One unit is 4096. Use a valid field slot. Changing the marker offset
leaves the actor's position and interaction range intact.

| Command | Arguments after slot | Effect |
| --- | --- | --- |
| 0x326 | Range | Replaces the range. Slots 4 and 5 still receive 20 at 0x46A8 and 0x476E. |
| 0x327 | Y | Replaces only the marker height. |
| 0x328 | X, Y, Z | Replaces all three marker offsets. |

The [setters](../../src/ov031/story_marker.c) store Y, X and Z in that
order at +0x3E8, +0x3EC and +0x3F0. The original code at 0x0216EE64
adds the offsets to the primary model's position and sets the shared
marker model's visibility byte at +0x5B.

#### Move one actor in bik01

To move the character in the red cap closer to the player, set
`BIK01_MOVE_ACTOR_3` to 1 in [story_actor_commands.c](../../src/ov031/story_actor_commands.c).
Leave the turn option at 0. Start with the unmodified European build.

```sh
ninja sha1
python tools/check_story_actor.py build/eur
# Set BIK01_MOVE_ACTOR_3 to 1.
ninja mod
python tools/check_story_actor.py build/eur/mod --move-actor-3
```

The call at 0x45B5 requests slot 3 at (−20, 0, 40). Command 0x308
now places it at (−12, 0, 40) and sets the same movement destination.
Change `-12 * FIELD_UNIT` to choose another X. One unit is 4096 in
the script. The check expects −12. The filter uses the full path
`data/bik01.ws`, the slot and all three original coordinates.
A future call with identical arguments in the same script also moves.
Other maps, direct movement updates and the random command bypass it.

The [ARM check](../../tools/check_story_actor.py) starts at 0x459C in
the packed script and follows the original arguments through the VM.
It also dispatches synthetic cases with one coordinate changed by
one raw unit, another slot, similar paths and missing models. The
command leaves the saved coordinates alone. An explicit call to
`Story_SaveActorPositions` captures the new location in memory.

Use the [same disposable save and entry steps](#turn-one-actor-in-bik01)
as for the turn below. In melonDS 1.1 the red cap moved from x=15–31
to x=58–74 on the lower screen across the last 15 samples. A green
marker appeared above the actor without walking. The player stayed
centered and both story slots were unchanged. The check stops before
talking to the actor. The handler grew by 84 bytes and overlay 31 by
128 bytes. Restore the option to 0 and run `ninja sha1 mod`.

**Random placement.** Command 0x340 takes a slot followed by two XYZ
triples. For each axis it divides the origin and the difference between
end and origin separately by 4096, truncating toward zero. It adds
a random offset to the whole origin and converts back to fixed point.
For increasing integer bounds, the end is excluded. A fixed axis
consumes a draw and adds zero. The linked ARM division helper returns
a zero remainder in this case. When porting, keep the zero check
after the draw because C leaves remainder by zero undefined.

For example, in `crs04` at 0x3E40, slot 5 ranges from (−116, 0, −32)
to (−87, 0, 14). The VM check supplies seed 42 before the arguments
at 0x3E0F. It gets (−88, 0, 11) in both builds. The dispatcher tests
also check fixed X or Z, fractional inputs and the next random draw.
The save format stores 20 actors. That count does not bound live
script slots. Both 0x6016 and 0x6055 in `pit03` request slot 20.

#### Turn one actor in bik01

To turn the character on the left of the shop entrance toward the back
of the room, set `BIK01_TURN_ACTOR_3` to 1 in
[story_actor_commands.c](../../src/ov031/story_actor_commands.c).
The player keeps the original direction.

```sh
ninja sha1
python tools/check_story_actor.py build/eur
# Set BIK01_TURN_ACTOR_3 to 1.
ninja mod
python tools/check_story_actor.py build/eur/mod --turn-actor-3
```

The example changes command 0x30C for slot 3 only when the saved
path is `data/bik01.ws` and the low halfword of argument 2 is 0x4000.
The new angle is 0x8000. This covers any matching request, including
ones added later. Direct calls during setup and movement bypass the
command. The [resume setting](save.md#set-a-fixed-direction-when-resuming-bik01)
is independent.

| Call in bik01 | Effect |
| --- | --- |
| 0x451C | The player in slot 0 receives 0x8000. |
| 0x4599 | Slot 3 uses `data/npc108.nsbmd` at script pointer 0x25AC. |
| 0x45B5 | Command 0x308 places slot 3 at (−20, 0, 40) in 20.12 fixed point. |
| 0x45DF | Command 0x30C sets the direction of slot 3, originally 90°, now 180°. |

**How to edit the behavior.** The
[actor helpers](../../src/ov031/story_actor.c) separate the current
position from the movement destination at +0x100. Command 0x308 sets
both. Commands 0x309 through 0x30B read X, Y and Z. The position
getter returns a pointer into the actor and can also fill an output
vector. Changing the destination alone leaves the current position
unchanged.

The angle setter writes +0x0C and +0x7C even without a model.
Command 0x30D reports the first field in whole degrees, rounded down.
[Saving](save.md#story-actors-and-variable-1) also reads +0x0C.
A primary model at +0x98 enables both its own transform and the
optional second model at +0xB8. The setter leaves +0xBC alone.
The [Y rotation](../../src/ov028/story_model.c) uses bits 4–15 to
look up a sine and cosine pair and writes a 3×3 matrix at model +0x30.

The [ARM check](../../tools/check_story_actor.py) supplies arguments
to the linked dispatcher with synthetic model buffers. It exercises
both sides of the angle filter, another actor, another map, the four
model combinations and a direct update. It captures the result in
the story buffer without writing a cartridge. The same checks pass
with overlays 28 and 31 shifted separately and together.

**Visual check in Windows melonDS 1.1.** Make a disposable copy of
the English [offer fixture](../../tools/check_melonds_offer.py) with
100 DP. In `prepare`, replace `cart.call("Save_SetVariable", 1, 1)`
with `cart.call("Save_SetVariable", 0, 0x58)` before committing.
Leave variable 1 clear so the script places the actors. Use the same
initial save in both builds. Select Continue and Story, then wait
at the entrance without walking.

In the stock build actor 3 faced right. With the edit the character
faced away from the camera. Across the last 15 samples in each run,
no crop of actor 3 at (8, 291, 48, 360) matched across
builds. All six distinct edited player crops at (105, 291, 148, 360)
also appeared in the control. Coordinates use the stacked 256×384
screens. Both story slots stayed intact. The edited command grew
by 52 bytes and the overlay 31 image by 96 bytes.

Restore the macro to 0 and run `ninja sha1 mod`.

#### Background selection in dae05

The read at 0x99C8 compares variable 0 with 19. A different value
jumps to 0x9A0C. The equal case executes two extra commands and
then reaches the same instruction. **All 16 cases** reach the
[write of 21](#find-save-variable-reads-and-writes) at call 0x9A11.
The replay follows the original control flow through that write.

| Call | Command | Verified in overlay 31 |
| --- | --- | --- |
| 0x99E8 | 0x308 | 0x021638A4 sets actor 0's position to (−65536, 0, 81920). The three words at 0x021BD348 are repeated at +0x100. |
| 0x9A06 | 0x30C | 0x021639F0 takes the low halfword of the third argument. The angle 0x8000 appears at +0x0C and +0x7C in the same record. |
| 0x9A2B | 0x400 | Flag 0x295A set and 0x295B clear select pointer 0x36F4, originally `bg00`. Command 0xA01 waits 180 ticks. The VM resumes at 0x02162BCC and reaches 0x882 through call 0x9A3F. |
| 0x9A50 | 0x400 | Otherwise pointer 0x36FA selects `bg73`. The next call at 0x9A56 dispatches 0x480 with pointer 0x3700 to `dae05_rader`. |

The actor stride is 0x3F4. The test compares the full record after
each command with no model attached at +0x98. It covers the actor
fields, leaving model motion in play open.

**Verified with the linked loader.** The script prefix is ten bytes.
The two [CSV offsets](#edit-background-names) are 0x36EA and 0x36F0.
The test maintains the live map objects and uses the allocator context
from map initialization. It supplies PAC index blocks and cartridge
reads to the game. Each resource yields a four-byte read followed by
the whole compressed member. The linked code expands all three,
advances the callback counter once and frees six allocations, including
the temporary compressed buffers. The remaining heap blocks and map
records must match the scene before the load.

The test emulates channel 3 copies into palette RAM and VRAM. It
compares both destinations and the linked CPU map copy with the
decoded PAC bytes, including guards on both sides. Both backgrounds
set sub BG3 control to 0x1F94, load 512 palette bytes and fill 768
map cells. `bg00` needs just one 64-byte tile. `bg73` uses 49,152
tile bytes. The four waits include a held update before the countdown.
The [next two commands](#minimap-and-dialogue-in-dae05) run with
the same live map records and interpreter stack.

**Editing test.** Swapping the two names changed only script data
bytes 0x36EC–0x36ED and 0x36F2–0x36F3. Combining that edit with
`0xfffe` at code offset 0x9A0E stored −2 even after the actor
commands. The base, `mod`, `shift`, `shift-ov028`, `shift-ov031` and
`shift-handoff` links loaded the exchanged backgrounds in all 96
cases. Restoring both tables reproduced the script, the archive
and the ROM byte for byte.

#### Minimap and dialogue in dae05

Twelve of the 16 cases continue through 0x480. The game loads the
[minimap and marker](rader_map.md#loading-the-minimap-in-dae05) and
reaches command 0x108 from call 0x9A75. The other four cases wait
180 ticks. Each resumes at 0x9A3F with AX = 0x812C and BX = 451.
The wrapper at 0x1AFD passes −1 as the third argument so the word at
0x021BCB24 + 0x4E8 stays unchanged.

The [dialogue replay](../../tools/check_story_dialogue.py) repeats
each paused call in seven languages. It follows `File_ReadPart`
through path localization and PAC lookup. Both [system
entries](rpg_text.md#dialogue-names) use eight-byte index reads,
at 1,200 and 1,804 respectively. Each text read uses the range
from its own index. The test compares the copied name and text,
the active stack frame, the map objects and the live heap. At dispatch
return, VM state is 2. The command word clears when control returns
to the caller and the instruction pointer stays at 0x1AF0.

Three additional calls per language feed command 0x883 directly
with arguments from `gor01` at 0x3E38 and `debug_map_o` at 0x3213
and 0x341E. They check the name conversion and both pairs of choice
values. These 21 calls are independent of the 28 script continuations.

**From the caption back to the map.** The [caption replay](../../tools/check_story_text.py)
runs the state switch at 0x0216BEC4 up to 0x0216C078. State 14 calls
0x0217579C at 0x0216C000. The call at 0x0216BF7C belongs to state 0.
The test supplies scratch memory for the write through the pointer
at map state offset 0x18 and skips the surrounding world update.
The original message starts with `\co05`. The control and first
character take one update together. The test checks the byte
pointer, color, line, column and both calls to 0x02006274 per glyph.
The shadow sits one pixel below and to the right of the foreground.
The Japanese pair `81 5C` consumes both bytes. In Korean, each leading
hyphen becomes `81 7C` and takes two columns. Spanish accented letters
take one column.

At the terminator the caption switches from mode 3 to 2. Neither an
idle update nor Select advances the VM. A or B requests sound 0x105,
clears 0x6000 bytes at 0x06200000 and sets mode 6 and map state 1.
The next update calls 0x02162BCC from 0x0216BFB4. The script returns
to 0x9A42, issues 0x888 with zero and waits 90 ticks via 0xA01 at
0x9A4A. After a held update and the countdown it loads the background
at 0x9A50 and rejoins the minimap path. Each link now exercises 44
background loads and 40 minimap loads, including 28 caption returns.
The harness intercepts audio and VBlank. It runs the linked renderer
and compares sub BG memory before and after each button press.
[Page break cases](#page-breaks-in-dae05) exercise partial clears
and the return to rendering.

**Full caption pixels.** Without page dimensions the renderer returns
before font lookup. At 0x021743CC the map initializer calls
`TextPage_Init` with the caption object + 0xA4, width 32 and height 24.
The replay repeats this call before the first update, clears sub BG
memory and supplies the decoded [LCFont sheets](lcfont.md) from the
specified ROM at the following height-12 pointer sites.

| Language | First code | Pointer site | Sheet and byte offset | Foreground / visible shadow pixels |
| --- | --- | --- | --- | --- |
| Japanese | 0x815C | 0x020B25C8 | `lc12.lzbin` + 0x2A0 | 11 / 11 |
| English | 0x41 | 0x020B25C4 | `lc_latin12.lzbin` + 0x30C | 20 / 16 |
| Korean | 0x817C | 0x020B25E0 | `lc_kor12.bin` + 0x26A0 | 9 / 9 |

A visible character reaches 0x02003FC0 and 0x02003568 twice.
An ASCII space advances the cursor without painting. The reference
reads each glyph from the sheet, high bit first. It paints the
shadow in color 8 at (9, 138) before the first foreground at
(8, 137) in color 5. Each tile uses 32 bytes, with the left pixel
in the low nibble. A zero nibble preserves the underlying pixel.
The blitter multiplies a packed row by the color, so values above
15 can affect adjacent pixels. Use 0–15 for a single palette index.

The test compares all 0x6000 bytes at 0x06200000 and four guard
bytes after every update, including the terminator, idle and Select.
It then fills the page with 0xA5 to check the exact clear on A or B.
The following counts are for the unedited page before confirmation.

| Language | Foreground | Visible shadow | Total |
| --- | ---: | ---: | ---: |
| Japanese | 164 | 131 | 295 |
| English | 221 | 184 | 405 |
| German | 269 | 227 | 496 |
| French | 339 | 286 | 625 |
| Italian | 246 | 215 | 461 |
| Spanish | 280 | 237 | 517 |
| Korean | 164 | 149 | 313 |

The standard path replay checks all seven pages in four branches per
link. In the base, `shift` and `shift-ov031` links the test rejected
seven changes per link in memory. They disabled page initialization
or the blitter, flipped a bit in each of the three sheets, changed
a blank tile during a space or damaged the guard.

**Line and color edit.** In a separate directory, keep just the seven
`system_*.jsonl` files from the [RPG message export](rpg_text.md).
Set name 300 to 30 copies of `N`. For message 451, concatenate
`\co03`, four copies of `0123456789` and `A\n\co07Z`. Use two copies
of the digits in Korean. Escape each backslash in JSON. The digits
fill all 40 columns, A starts the second line and Z starts the third
in color 7. Configure with only the `--rpg-text` option below and use
the same `ninja pac` and replay commands. In the base, `shift-ov031`
and `shift-handoff` links all 28 continuations per link passed. Only
the seven system index and text pairs changed. Reconfiguring without
overrides and running `ninja pac-sha1` restored the original ROM.

**Text and font edit.** Repeat the line and color edit with three
different endings. Keep Z in the five European languages. Replace
it with U+2015 in Japanese and an ASCII hyphen in Korean. In a
separate directory keep the following three exported PNGs and set
one black pixel to white at the top left of each slot.

| PNG | Slot | Pixel | Decoded byte |
| --- | ---: | --- | --- |
| `lc_latin12.lzbin.png` | 90 | (80, 60) | 0x438 |
| `lc12.lzbin.png` | 28 | (192, 12) | 0x2A0 |
| `lc_kor12.bin.png` | 412 | (192, 300) | 0x26A0 |

```sh
python tools/configure.py eur --rpg-text extract/eur_pac/caption_text --fonts extract/eur_pac/caption_fonts
ninja pac
python tools/check_rpg_paths.py build/eur build/eur/shift build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds --trace-story dae05
```

Only 17 members changed, the 14 system files and these three
sheets. Each decoded sheet differs by bit 7 of the specified byte.
Holding the edited text fixed and switching between original and
edited fonts in the base link changes exactly two pixels per
language. The low nibble at sub BG offset 0x5424 becomes 7 and
the high nibble at 0x5428 becomes 8. The adjacent pixel in the
Latin Z remains 7, so the first byte changes from 0x70 to 0x77.
All four links passed with the edited ROM. In melonDS 1.1 the edited
ROM produced the same first save and reached the New Game fade in
English. Those checks stop before the story caption. Reconfiguring
without overrides and running `ninja pac-sha1` restored the original hash.

**Combined edit.** In a separate input tree, set the `dae05_r` CSV
row to divisor 231 and origins −13 and 27. In all seven system JSONL
files, replace the empty name at 300 with 30 encoded bytes and the
message at 451 with 38. Configure the two overrides together.

```sh
python tools/configure.py eur --rader-map extract/eur_pac/rader_map.csv --rpg-text extract/eur_pac/rpg_text
ninja pac
python tools/check_rpg_paths.py build/eur build/eur/shift-ov031 --rom build/eur/pac/yugioh2011_eur.nds --trace-story dae05
```

Only the projection table and seven pairs of system members changed.
The text offset for 451 advanced by 28 bytes in each language. In Spanish
it moved from 4,556 to 4,584. The six links used for the background
edit read the new transform in 72 cases and the new strings in 168.
Restoring the CSV and JSONL files and running `ninja pac-sha1`
reproduced the base ROM.

#### Hold the stylus to advance dialogue

A brief tap normally advances a waiting field caption. To require a
hold instead, leave `CAPTION_TOUCH_ENABLED` on and set
`CAPTION_REQUIRE_HOLD` to `TRUE` in
[story_caption.c](../../src/ov031/story_caption.c). A and B still work.
The option ignores the first pulse and accepts later pulses while
the caption waits. Keeping the stylus down can advance more than one
page. Other field menus still read the initial press.

To reproduce the timing below, also change `TOUCH_FIRST_DELAY` from
24 to 40 and `TOUCH_NEXT_DELAY` from 16 to 32 in
[story_touch_filter.c](../../src/itcm/story_touch_filter.c).
These two counters control the shared field pulse. The original caption
ignores repeat pulses, so changing only the delays leaves it unchanged.

| Continuous contact, counting from 1 | Original | Edited |
| --- | --- | --- |
| New press | 1 | 1 |
| First three repeat flags, including the initial pulse | 1, 26, 43 | 1, 42, 75 |
| Samples accepted by a waiting caption through sample 78 | 1 | 42, 75 |

The filter checks the counter before decrementing it. Each delay
therefore counts the samples skipped between pulses. These are sample
numbers, independent of the emulator's wall clock.

```sh
ninja sha1
python tools/check_story_sound.py build/eur
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --confirm-caption tap
# Enable hold confirmation and set the delays to 40 and 32.
ninja mod
python tools/check_story_sound.py build/eur/mod --hold
python tools/check_story_cursor.py build/eur/mod
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --confirm-caption hold
```

On Windows the original tap dismisses Klaus's line 52. With the edit,
a 0.13-second tap leaves it visible for at least 1.5 seconds. A two-second
hold at the same spot then returns to the map. This checks one caption.
The ARM replay supplies calibrated samples, checks the pulse boundaries
and feeds the records into both page exits. Restore `FALSE` and 24/16,
run `ninja mod sha1` and repeat the ARM check without `--hold`.

The field [button filter](../../src/itcm/story_buttons.c) has separate
timers. Holding A triggers a pulse at sample 1, then 25, 41 and 56.
The gap drops by one after each subsequent repeat down to four.
The replay also checks simultaneous keys, releases and opposite
directions.

In this build the confirmation code grows from 188 to 204 bytes.
The aligned touch record moves from 0x02198118 to 0x02198138.
The two delay bytes and five references into overlay 31 account
for every changed byte of the ITCM image. The separate filter called
by overlay 35 is unchanged.

#### Speed up text with B without advancing pages

Set `CAPTION_B_ADVANCES` to `FALSE` in
[story_caption.c](../../src/ov031/story_caption.c) to keep a completed
page on screen after pressing B. Use A or a valid tap to continue.
Pressing A and B together still confirms. This setting
applies to waiting captions in overlay 31. It leaves the separate
[printing speed check](../../src/ov031/story_caption_speed.c) alone.

Use melonDS 1.1 on Windows for the two screen checks. Both load an
isolated English save beside Klaus at home. In the original game B
dismisses line 52 and the map returns. In the edited game the driver
checks that the same line stays visible for at least 1.5 seconds after
B, then presses A and checks the map and the cleared text area.

```sh
ninja sha1
python tools/check_story_sound.py build/eur --interval 3
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --confirm-caption b
# Set CAPTION_B_ADVANCES to FALSE.
ninja mod
python tools/check_story_sound.py build/eur/mod --interval 3 --b-skip-only
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --confirm-caption b-then-a
# Restore CAPTION_B_ADVANCES to TRUE.
ninja sha1 mod
```

With the edit, `StoryCaption_Confirm` shrinks from 188 to 180 bytes.
The caption update moves from 0x0217579C to 0x02175794.
The ARM check enters that update in caption mode 2. It tests the end
of a message and a break with more text. With the edit, B alone
leaves the tiles, line and mode intact and requests no cue. A, A+B
and valid taps still confirm. A pending choice keeps control of the
input. The test intercepts sound dispatch and frame waits. With
`--interval 3` it also checks that B still sets the printing interval
to zero unless skipping is locked. Klaus's line takes 284 updates to print
in both builds without input. The script replay checks the cursor,
page pixels and paused script after B before confirming with A in the
edited build. The melonDS check covers dismissal, while the interval
and lock checks run in ARM.

#### Require a button to advance dialogue

To keep an accidental tap from advancing a waiting caption, set
`CAPTION_TOUCH_ENABLED` to `FALSE` in
[story_caption.c](../../src/ov031/story_caption.c). A and B still
advance pages. The change applies to `StoryCaption_Confirm` in overlay
31. It leaves touch available to the choice menu, the field exit and
the shop introduction. Editing the shared touch bounds would affect
those callers too.

Run the two melonDS commands on Windows with the path to your copy of
melonDS 1.1. Each uses a fresh English save next to Klaus in hom01.

```sh
ninja sha1
python tools/check_story_sound.py build/eur
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --confirm-caption tap
# Set CAPTION_TOUCH_ENABLED to FALSE.
ninja mod
python tools/check_story_sound.py build/eur/mod --buttons-only
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --confirm-caption buttons-only
python tools/check_story_cursor.py build/eur/mod
python tools/check_story_exit.py build/eur/mod
python tools/check_deck_redirect.py build/eur/mod
```

With touch enabled, a tap at (128, 96) dismisses line 52 and restores
the map. In the edited ROM the same line stays visible for at least
1.5 seconds after the tap. A then restores the map. The edit removes
40 bytes from the confirmation function and moves the shared cue
wrapper to 0x02177944. The ARM check without `--buttons-only` rejects
the edit at the first valid tap. Restore `TRUE`, run `ninja mod sha1`
and check `build/eur/mod` again without that flag.

[StoryTouch](../../src/ov031/story_touch.c) uses a shared 32-byte
record. The European slot selector returns false even for a nonnegative
index. The indexed branches remain in the code. Their four slots are
cleared at initialization. The ARM replay fills them with a different
pattern to check that the shared record wins.

| Offset | Meaning |
| --- | --- |
| 0x00 | Current TPData. Halfwords are X, Y, contact and validity. Zero validity means both coordinates are valid. |
| 0x08, 0x10 | Start and previous samples. The filter updates only X and Y in these records. |
| 0x18 | Inclusive left, top, right and bottom bounds. Defaults are 4, 4, 251 and 187. |
| 0x1C | Bit 0 enables sampling. Bit 1 marks a new press. Holding the stylus does not keep this bit set. |
| 0x1D, 0x1E | Repeat delay and contact frame counter. |

Overlay 31 calls the ITCM input update at 0x01FF9DA4 from 0x0215F5AC.
The ARM replay supplies calibrated samples to the filter at 0x01FF9E6C
and passes its records to the linked caption code. It covers both
corners, four points immediately outside the bounds, invalid samples,
movement, release and a second press. An extra synthetic case combines
a press flag with invalid coordinates to check the caption's own
validity guard and the independent A/B paths. Calibration and physical
stylus hardware are outside this replay.

#### Shorten pauses inside dialogue

Set `CAPTION_MAX_WAIT` to 30 in
[story_caption_update.c](../../src/ov031/story_caption_update.c) to
limit each explicit `\waNNN` delay to 30 updates. Zero preserves the
original rule. A wait of 29 still takes 29 updates. Two consecutive
waits of 1 and 60 take 31 updates with the cap. The
[letter interval](#speed-up-story-dialogue), insertion timing and
page confirmation use separate controls.

In overlay 31, `StoryCaption_Update` calls `StoryCaption_ReadCommand`
and then updates the box recursively. A positive wait counts that
first update. The cursor stays after the six command bytes until the
countdown finishes. A zero wait continues immediately. The
[original waits](rpg_text.md#timed-pauses-and-system-strings) include 30 and 60
updates. This setting does not affect a script wait outside a message.

For a visible test, [export the messages](rpg_text.md#edit-a-message)
and copy just `hom01_e.jsonl` into a fresh `../wait-test` directory.
Replace line ID 52 with this JSON record.

```json
{"id": 52, "text": "A\\wa300B"}
```

On Windows use melonDS 1.1 and the same message in both builds.
The check uses an isolated English save beside Klaus. Build both
ROMs because the test compares overlay 31 in the mod and PAC images.
Keep the
original build options for the final configure step.

```sh
ninja sha1 shift-ov031
python tools/check_story_wait.py build/eur/shift-ov031
python tools/configure.py eur --rpg-text ../wait-test
ninja mod pac
python tools/check_story_wait.py build/eur/mod --packed build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
# Set CAPTION_MAX_WAIT to 30.
ninja mod pac
python tools/check_story_wait.py build/eur/mod --cap 30 --packed build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe
python tools/check_story_sound.py build/eur/mod --interval 3
# Restore CAPTION_MAX_WAIT to 0.
python tools/configure.py eur
ninja sha1 mod pac-sha1
```

The cap grows the update from 796 to 812 bytes on the mod link.
The position helper moves from 0x02175AB8 to 0x02175AC8.

The ARM replay supplies zero letter delay and checks the countdown
on every update. It covers zero, one, both sides of the limit, a pair
of waits, a line break and an inserted name. Both builds end on the
same **AB** pixels and resume the script. The separate interval check
uses the unmodified English line in the mod link.

The screen check measures the time between **A** and **AB**, then
presses the A button and checks the map. With frame limiting enabled
the original pause should last about five seconds and the shorter
one about half a second. Screen polling and host speed affect this
measurement. The driver requires at least four seconds for the
original and 0.2 to under three seconds for the edit.

#### Speed up story dialogue

In [story_caption_speed.c](../../src/ov031/story_caption_speed.c),
change `CAPTION_MAX_INTERVAL` from 0 to 1. Zero preserves the original
timing. One lets the field message box print a regular character on
each update while retaining character sounds. This affects unlocked
mode 3 text throughout overlay 31, including explicit `\spNN` speeds.
It leaves zero intervals alone. A, B and valid taps still set the
interval to zero and silence the character ticks.

```sh
ninja sha1
python tools/check_story_sound.py build/eur --interval 3
# Set CAPTION_MAX_INTERVAL to 1.
ninja mod
python tools/check_story_sound.py build/eur/mod --interval 1
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --confirm-caption tap
# Restore CAPTION_MAX_INTERVAL to 0.
ninja mod sha1
python tools/check_story_sound.py build/eur/mod --interval 3
```

The ARM replay supplies the default interval of 3 from 0x021742D8
before opening Klaus's English line 52. The reader copies it from
box +0x24 to +0x28. For 93 glyphs, two line feeds and the terminator,
the replay reaches confirmation after **284 updates** at interval 3
and **96** at interval 1. A line feed retains the counter, so each
adds just one update. The test compares intermediate pixels, character
cue requests (0x104), the waiting page and the next script command.
It also checks a two-update script wait and the skip lock separately.
Sound dispatch and the frame tail are intercepted.

An insertion inherits the current interval. The Windows melonDS check
compares the completed line and the map after confirmation. Use the
ARM replay for timing.

#### Speed up inserted names

In [story_caption_speed.c](../../src/ov031/story_caption_speed.c),
leave `CAPTION_MAX_INTERVAL` at 0 and set `CAPTION_INSERT_MAX_INTERVAL`
to 1. This shortens unlocked mode 5 insertions across field dialogue,
including player names, card names, numbers and system strings. Zero
preserves the original timing. The cap never increases a shorter
interval or overrides the skip lock.

```sh
python tools/check_story_sound.py build/eur --insert-cap 0
# Set CAPTION_INSERT_MAX_INTERVAL to 1.
ninja mod
python tools/check_story_sound.py build/eur/mod --insert-cap 1
python tools/check_exchange_entry.py build/eur/mod --melonds /path/to/melonDS.exe
# Restore CAPTION_INSERT_MAX_INTERVAL to 0.
ninja sha1 mod
python tools/check_story_sound.py build/eur/mod --insert-cap 0
```

The ARM replay replaces Klaus's English line in memory with
`A\Na0001BC` and supplies the name `MAX`. The first inserted glyph
prints during the command. Further glyphs and the insertion terminator
wait for the counter to **exceed** the interval. At interval 3 this
takes four updates. With the cap it takes two.

| Update | A | M | A in MAX | X | End of name | B | C | Confirmation ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 3 | 6 | 10 | 14 | 18 | 19 | 22 | 25 |
| Cap 1 | 3 | 6 | 8 | 10 | 12 | 13 | 16 | 19 |

On consuming the name's final `@O` and NUL, the reader restores the
elapsed counter to the inherited interval plus one. B prints on the
next update and C follows three updates later. The replay compares
both cursors, glyph pixels and tick requests with sound dispatch
intercepted. The Windows melonDS trade checks the reward prefix and
continuation. The awarded card varies, so the screen check excludes
its name and does not measure individual updates.

#### Shorten one wait in std03

To play the two requests closer together, change the delay in the
script. Leave `PLAY_CUE_348` at its default `TRUE`. Save your configure
options and use a new export directory.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/std03.lzws ../wait-test/RPG_SCRIPT_J/std03.lzws
python tools/configure.py eur --rpg-ws ../wait-test
ninja sha1 pac-sha1
python tools/check_story_cues.py build/eur
```

In `../wait-test/RPG_SCRIPT_J/std03.lzws/code.csv` change the operand
at 0x4A12 from `0x22` to `0xc`. The row becomes

```csv
0x4a12,"mov ax, imm16",0xc
```

```sh
ninja pac
python tools/check_story_cues.py build/eur --short-wait build/eur/pac
```

The check requires exactly one changed byte in the decompressed code
at 0x4A13. It loads the edited archive into the linked ARM interpreter
and intercepts the sound library. Cue 348 still precedes 349. The
first countdown takes 12 updates instead of 34. The next two still
take 120 and 360. The script sets flag 0x295F and requests
`data/pit01.ws`. In melonDS 1.1 the edited ROM reached pit01 from the
[second std03 visit](#skip-one-sound-request-in-std03) with the same
temporary save setup. The tick counts come from ARM execution.

Restore `0x22`, run `ninja pac-sha1` and restore your configure options.

**How the wait works.** [Command 0x502](../../src/ov031/story_wait_command.c)
sets the mode unless the signed hold byte is positive. In mode zero,
[command 0xA01](../../src/ov031/story_commands.c) changes an argument of
-1 to 30 and suspends the VM. [The field update](../../src/ov031/story_wait.c)
decrements the counter when the hold byte is zero or negative. A count
at or below zero returns to field mode 1 even if held.

A nonzero mode runs a synchronous loop. Avoid negative durations here.
The loop treats -1 as an unsigned count and blocks the interpreter.
[The control test](../../tools/check_story_control.py) runs only the
first 32 instructions of that case. It also checks the actor wait
(0xA02), which does nothing in this mode, the random remainder,
profile writes and map arguments. It intercepts the two display
requests before graphics allocation.

#### Skip one sound request in std03

During the second visit to `std03` in the ending sequence, the script
requests cue 348 at 0x4A0F, waits 34 ticks, requests 349 at 0x4A1B
and waits another 120 ticks. To skip just the first request, change
`PLAY_CUE_348` from `TRUE` to `FALSE` in
[story_commands.c](../../src/ov031/story_commands.c).

```sh
ninja sha1
python tools/check_story_cues.py build/eur
# Set PLAY_CUE_348 to FALSE.
ninja mod
python tools/check_story_cues.py build/eur/mod --skip-348
python tools/check_story_sound.py build/eur/mod
```

The filter applies to command 0x980 by ID in every script. Add
`--inventory` to the first Python command to scan all 97 scripts.
Among 1,340 direct calls to the wrapper, these are the only two
using 348 or 349. Check again if you change the scripts. Calling
[Story_PlayCue](../../src/ov031/story_sound.c) directly with 348 still
works, as does command 0x982 with that ID.

The [ARM test](../../tools/check_story_cues.py) starts at 0x4A0C.
It checks the library requests, runs each countdown including a held
tick and follows the script to the pit01 request. The edited command
grows from 16 to 24 bytes. The shared cue routine moves from 0x0217796C to 0x02177974.

In melonDS 1.1 the edited build continued from the second std03 visit
(bg16) to pit01 (bg72). The temporary English save started on std03
with flags 0x2959 through 0x295E and 0x271F through 0x2725 set. This
checks scene progression only.

Restore `PLAY_CUE_348` to `TRUE` and run `ninja sha1 mod`.

| Command | Arguments | Observed behavior at the library boundary |
| --- | --- | --- |
| 0x980 | cue | Start the cue and apply four defaults. |
| 0x981 | unused | Stop group 0x08F00001 with zero delay. |
| 0x982 | cue, option | Start the cue with the supplied option, skipping the defaults. |
| 0x983 | cue, frames | Send a stop request for that ID. |
| 0x984, 0x98A | ID, level | Both send the same three arguments, ending in zero. |
| 0x985, 0x986 | track, plus two options for 0x986 | Request the track with flags 0x2001 and remember it at field +0x768. Any nonzero high nibble stops group 0x08F00000 and stores -1 instead. |
| 0x987 | none | Stop group 0x08F00000 without clearing the remembered ID. |
| 0x988, 0x989 | none, or frames for 0x989 | Stop the remembered track over 60 frames or the supplied duration. |
| 0x98B | cue, value | Forward only the low byte of the value. |

The tests intercept the sound library. The meaning of the options,
the parameter in 0x98B and the two bytes cleared by 0x985 and 0x986
remains open. These checks do not establish audible output.

#### Change the dialogue confirmation sound

In [story_caption.c](../../src/ov031/story_caption.c), change
`CAPTION_CONFIRM_CUE` from `0x105` to `0x4A` to request the same cue
as a choice menu. This affects field dialogue throughout overlay 31.
Leave [Story_PlayCue](../../src/ov031/story_sound.c) alone to preserve
the other callers. No changes to the sound archive are needed.

Run the first two commands before editing. Run the rest after editing.

```sh
ninja sha1
python tools/check_story_sound.py build/eur
# Change CAPTION_CONFIRM_CUE to 0x4A here.
ninja mod
python tools/check_story_sound.py build/eur/mod --menu-cue
python tools/check_story_cursor.py build/eur/mod
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --confirm-caption
```

Restore `0x105`, run `ninja mod sha1` and repeat the ARM sound check
on `build/eur/mod` without `--menu-cue`. The smaller constant saves a
four-byte literal in the edited build. The replay follows symbols as
the later code moves, including `Story_PlayCue` from 0x0217796C to
0x02177968.

At 0x02174A8C, A, B or an accepted touch can advance the dialogue.
Only field mode 14 requests the cue. A nonzero next byte keeps the
panel and restarts printing at line zero. The terminator closes the
page and restores field mode 1. The ARM check also exercises idle,
Select, blocked touch, a different field mode, panel and page clears,
the character tick (0x104) and the cursor request (0x49).

The replay supplies both lookup tables from `sound/ds_data_hed.sdat`.
With bit 14 set at 0x021273E8 + 8, the first library call at
0x02034B80 reaches 0x02034500 with 0x09300105 or 0x0930004A.
With the bit clear it skips that dispatch. The four subsequent calls
still receive the selected ID. The replay intercepts the dispatch,
those four calls, sound update and VBlank. On Windows, the melonDS
check resumes a temporary English save, verifies Klaus's line 52,
presses A and checks the map and the cleared text area. These checks
establish the request and the visual return. Audible output remains
unverified.

#### Page breaks in dae05

**Verified in the linked code.** At 0x02174968 the reader advances
the line and resets the column. A line ends at 40 columns, a literal
LF or the two bytes `5C 6E` (printed as `\n`). When the line reaches
3, the caption waits in mode 2. A, B or a valid new touch at 0x02174A8C tests the byte
under the cursor at 0x02174AF0 without advancing it.

| Next byte | Clear at 0x02174C1C | Result |
| --- | --- | --- |
| Nonzero | 0x06204400–0x06205FFF | Mode 3, map state 14. Line and column reset to zero. The cursor and color survive. |
| Zero | 0x06200000–0x06205FFF | Mode 6, map state 1. The next update resumes the interpreter. |

The argument at 0x02174B14 is 17 tile rows. Each row is 0x400
bytes. The replay fills the entire page with 0xA5 before each press,
checks the preserved prefix, the cleared suffix and the four bytes
past the end, then compares every subsequent glyph with the font.
An idle update and Select must keep the caption waiting. The replay
alternates A and B on consecutive pages and supplies three pending
frames per confirmation. Sound and VBlank calls are intercepted.

The regular [path check](../../tools/check_rpg_paths.py) adds three
isolated messages per language after 0x882 suspends the interpreter.
Each case restores the original message and VM before the next run.

| Input | Expected result |
| --- | --- |
| `\co03` and 120 copies of A, or 60 in Korean | The last A fills the page. The cursor stays on the terminator at offset 125 or 65 through confirmation. |
| Same input followed by D | The next page starts with D at (8, 137) in color 3. Korean uses glyph 0x8263. |
| A through G, one letter per line | Two page changes. D keeps color 3. A `\co07` before G changes its color to 7. |

The third sample uses both LF and `5C 6E`. The interpreter must stay
at 0x1AF0 until the last confirmation. These 21 cases per link run
through the 90-tick wait. The 28 cases using the ROM's message also
continue to the background and minimap. In the base, `shift-ov031`
and `shift-handoff` links the checks each rejected 12 changes in
memory, including clearing one extra row, leaving a row uncleared,
changing the cursor and damaging pixels on pages two and three.

**Reproduce a 255-byte edit.** Start with the original seven system
JSONL files and the three edited height-12 PNGs from the
[text and font example](#minimap-and-dialogue-in-dae05). Change only
message 451. Concatenate `\co03`, 120 copies of A, `\co04`, 60 copies
of A, `\co07` and the ending below. Escape backslashes in JSON.
Run the same two-override build and replay commands as in that example.

| Language | Ending | Pages | Last foreground / shadow byte offsets from 0x06200000 |
| --- | --- | ---: | --- |
| Japanese | 58 copies of A and U+2015 | 2 | 0x57A6 / 0x57AA |
| English, German, French, Italian, Spanish | 59 copies of A and Z | 2 | 0x57C5 / 0x57C9 |
| Korean | 59 copies of A and an ASCII hyphen | 4 | 0x57A6 / 0x57AA |

All seven messages end on a full page, leaving the cursor at offset
255. See the [confirmation limit](rpg_text.md#confirmation-of-system-message-451)
for other edits. In the base link, comparing original and edited fonts
with identical edited text changes only two pixels on the last page
in each language. The low nibble becomes 7 and the high nibble four
bytes later becomes 8. Only the seven index/text pairs and three
font sheets changed in the PACs. The base, `shift`, `shift-ov031` and
`shift-handoff` links returned to the minimap in all 28 cases each.
In melonDS 1.1 the edited ROM matched the first save and reached
the English New Game fade. Seeing the caption in a live game remains
open. Reconfiguring without overrides and running `ninja pac-sha1`
restored the original ROM.

#### Profile alternatives in dae05

The [caption test](../../tools/check_story_text.py) compares the
cursor, visibility flag, language and returned byte immediately
after the call at 0x02175848. It also checks the shadow and foreground
calls, sub BG pixels and return to the 90-tick wait. See the
[tag rules](rpg_text.md#profile-alternatives-in-captions) for editing.

Each link adds 40 cases to the [page break tests](#page-breaks-in-dae05).

- Fourteen use `@MA@FB@OC` with both profile bits in each language.
- Ten substitute the original `bad01` strings into the paused
  caption. These are entry 3 in English, German, Italian and Spanish
  and entry 4 in French, each with both profile choices. This tests
  those bytes in the dae05 reader without claiming a playthrough of
  bad01.
- Sixteen English cases check adjacent controls, LF, CRLF, a hidden
  terminator, color changes, font changes and a two-page alternative
  ending at the buffer limit.

A font change resets group 2. At 0x021752F8 the caller requests
mask 0x80. The linked loader probes and reads `lc_latin12.LZbin`
plus `LC12.LZbin` from `LCFont.pac`. For Korean it instead probes
`LC_KOR12.LZbin` for the second member, misses, then loads
`LC_KOR12.bin`. The test checks the heap allocations against
independently decoded bytes before the caption resumes.

**Reproduce the edit.** Export the [RPG messages](rpg_text.md) and
copy just the seven `system_*.jsonl` files to a separate directory.
For ID 451 concatenate `@MABCD@FWXYZ@O\co03`, 235 copies of A and
one Z. Escape the backslash in JSON. This gives 255 bytes and 240
visible letters for either profile.

```sh
python tools/configure.py eur --rpg-text extract/eur_pac/alternatives
ninja pac
python tools/check_rpg_paths.py build/eur build/eur/shift build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds --trace-story dae05
```

Only the seven system index and text pairs changed. The 28 caption
returns per link include both A and B for each profile and language.
The counts below include shadow pixels and use the original fonts.

| Languages | First page with bit clear | First page with bit set | Remaining pages for either choice |
| --- | ---: | ---: | --- |
| Japanese and the five European languages | 4,340 | 4,320 | 4,318 |
| Korean | 2,845 | 2,813 | 2,820 / 2,820 / 2,825 |

Reconfigure with `python tools/configure.py eur` and run
`ninja pac-sha1` to restore the original ROM. Controlled runs
in the base, `shift-ov031` and `shift-handoff` links also detected
ten individual instruction changes per link, including skipping
the profile test, the LF reset or the font load request.
Nine additional pointers cover the font loader, profile and settings.
These checks run in Unicorn. In melonDS 1.1 the edited ROM matched
the original 65,536-byte first save and reached the English New Game
fade. The edited scene still needs a live playthrough.

#### Player names in dae05

The [caption replay](../../tools/check_story_text.py) follows
[`\Na0001`](rpg_text.md#player-name-in-a-caption) from the body
through the name and back to the 90-tick wait. At 0x021758DC the
command sets mode 5. The recursive call at 0x021758E4 draws the
first name glyph on the same update. The test compares the body
cursor at +0x14 and the name cursor at +0x48, checks both returns
from 0x021751FC and compares the sub BG pixels after every update.

Each link adds 46 cases with the script suspended at command 0x882.

- Ten use `bad02` message 42 in Japanese, English, German, French and
  Italian. Each runs with a Latin name and a mixed Japanese name.
- Twenty-eight cover two substitutions in a row and a substitution
  in one profile branch. Hidden names leave the font unchanged.
- Seven put the first letter in column 38 of the third line. The
  screen shows MA from MAX, then Y on the next page. In Korean, Y
  stays one column wide because the name's font reset was skipped.
- One checks Korean punctuation after the name. The reader adds 32
  to the ASCII slots for `!`, `?`, `.`, `:`, comma and double quote
  in the wide sheet. It maps the tilde to 0x8160. At height 12 the
  shift at 0x02002F80 is five pixels for a period and four for comma
  and double quote.

**Reproduce the edit.** Export [the messages](rpg_text.md#edit-a-message)
and copy the seven `system_*.jsonl` files to a separate directory.
Set the text of ID 451 in each file to the following JSON string.

```json
"\\co03@M\\Na0001@FX@O!\\n\\Na0001Z"
```

```sh
python tools/configure.py eur --rpg-text extract/eur_pac/names
ninja pac
python tools/check_rpg_paths.py build/eur build/eur/shift build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds --trace-story dae05
```

Only the seven system text files and their indexes changed. With
the test name MAX the first line reads MAX! or X!, depending on
profile bit 20. Both branches show MAXZ on the next line. The table
counts nonzero pixels before confirmation, including the shadow.

| Languages | Bit clear | Bit set |
| --- | ---: | ---: |
| Japanese and the five European languages | 294 | 205 |
| Korean | 312 | 225 |

All 28 reads of the edited message per link returned to 0x9A42 and
reached the next wait. Removing either the one-byte draw at
0x02174848 or the two-byte draw at 0x02174930 failed the comparison.
The static checker also rejected one-bit changes to each of the
six name pointers at 0x021751E8 and 0x02175C4C–0x02175C5C across
the 17 shift layouts.

Restore the default configuration with `python tools/configure.py eur`
and check the repacked ROM with `ninja pac-sha1`. The pixel and
script results come from Unicorn. The edited scene remains open
for a live playthrough.

#### Timed pauses and team names

**Verified with the linked interpreter.** Run the [story check](../../tools/check_rpg_paths.py)
on the original scripts. The four traces end each local caption test
at the next command's dispatch, before it needs the surrounding scene.

```sh
python tools/check_rpg_paths.py build/eur build/eur/shift-ov031 --trace-story dae05 --trace-story spi07 --trace-story man10 --trace-story std04
```

The [test cases](../../tools/check_story_dialogue.py) run 0x0216B044
on the loaded story path. This strips the directory and extension
and writes the group at 0x021BCB24 + 0x500. For the waits, execution
starts at the MOV AX eleven bytes before the call. For `std04` it
starts at 0x3C1B. All four calls use the short wrapper at 0x1AFD.
The game reads the speaker from `system` and the body from the local
group through `File_ReadPart` and the localized PAC lookup.

| Script | Call | Speaker / body | Languages | Resume | Next command, IP and first two arguments |
| --- | ---: | --- | --- | ---: | --- |
| `dae05` | 0x9781 | 203 / 542 | Italian | 0x9784 | 0x554 at 0x182E (1, 3) |
| `spi07` | 0x3776 | 134 / 81 | French | 0x3779 | 0x552 at 0x17CA (1, 3) |
| `man10` | 0x3A14 | 201 / 31 | French, Italian, Spanish | 0x3A17 | 0x882 at 0x1AF0 (201, 32) |
| `std04` | 0x3C73 | 34 / 61 | French | 0x3C76 | 0x554 at 0x182E (1, 3) |

The five [timed pauses](rpg_text.md#timed-pauses-and-system-strings)
take 210 updates per profile. On every tick the check compares the
remaining count, both text coordinates, body cursor, ink and sub
screen tiles against the caption model. The same tests follow the
font changes and confirmation through the return to the script.

**Choosing a team.** At 0x3C1E the script calls 0x1D65 to read
variable 14 with command 0x901. Each branch calls 0x1B15, which
stores command 0x889 at 0x1B1E. The ARM dispatcher calls 0x021648EC
from 0x02166614. The setter writes its argument at map state +0x4E8,
also caption +0x10C. The third argument to 0x882 is −1, so the
conditional store in 0x02164748 preserves this value.

| Variable 14 | Call to 0x1B15 | System entry |
| --- | --- | --- |
| 1 through 5 | 0x3C3D, 0x3C45, 0x3C4D, 0x3C55, 0x3C5D | 196 through 200 |
| Other (tested −1, 0 and 6) | 0x3C65 | 169 |

The French body contains `\It00`. The two additional reads at
0x02175D30 and 0x02175D94 must fetch the selected index pair and
the corresponding text range. The replay compares the inserted
string, its cursor and each draw. With two profiles and eight values
this adds 16 returns to the ten wait cases, for 26 per link.

The corresponding sequence in `tow04` calls 0x1AFD at 0x3875 with
speaker 202 and message 3. No literal MOV BX, 61 was found there.
A separate check places French `tow04` message 61 in the suspended
`dae05` box. It runs both `\It00` and `\It99` with selectors −1 and
9. The reads select entries 10 and 9 respectively, and the script
returns to 0x9A42. This does not establish a live caller in `tow04`.

**Reproduce the edit.** [Export the messages](rpg_text.md#edit-a-message)
and copy these seven JSON Lines files into `extract/eur_pac/teams`.
The table shows the decoded text. In JSON, double each backslash
as in `"\\wa007"`.

| File | ID | Change |
| --- | ---: | --- |
| `dae05_i.jsonl` | 542 | Replace `\wa060` with `\wa007` |
| `spi07_f.jsonl` | 81 | Replace `\wa060` with `\wa000` |
| `man10_f.jsonl` | 31 | Replace `\wa030` with `\wa001` |
| `man10_i.jsonl` | 31 | Replace `\wa030` with `\wa100` |
| `man10_s.jsonl` | 31 | Replace `\wa030` with `\wa002\wa003` |
| `std04_f.jsonl` | 61 | Replace `\It00` with `\It99` |
| `system_f.jsonl` | 169, 196 | Set the text to `Team Zero` and `Team One` respectively |

```sh
python tools/configure.py eur --rpg-text extract/eur_pac/teams
ninja pac
python tools/check_rpg_paths.py build/eur build/eur/shift build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds --trace-story dae05 --trace-story spi07 --trace-story man10 --trace-story std04
python tools/configure.py eur
ninja pac-sha1
```

The seven text members and only the `man10` Spanish and `system`
French indexes changed. Each link returned 26 times with 226 total
wait ticks instead of 420. The altered digits in `std04` preserved
the selection. With profile bit 20 clear, the page for entry 169
changed from 1,593 to 1,769 nonzero text pixels and the page for
entry 196 from 2,048 to 1,759. With the bit set the counts changed
from 1,664 to 1,840 and from 2,119 to 1,830. Restoring the default
configuration reproduced the original ROM. In melonDS 1.1 the edited
ROM produced the same first save as the base build and reached the
English New Game fade with a fresh save.

**Negative controls.** In the base, `shift-ov031` and `shift-handoff`
builds the replay rejected each of eight separate in-memory changes.
Three changed the wait store, decrement or writeback at 0x02174ED8,
0x021757E8 and 0x021757F0. Five changed the selector store at
0x021648F4, digit consumption at 0x02174F0C, group store at
0x02174F28, entry load at 0x02175D10 or cursor increment at 0x0217476C.
The checks run in Unicorn. The edited scenes remain open in play.

#### Card and DP rewards

Run the [reward check](../../tools/check_story_rewards.py) through the
story interpreter with the scripts and tables from the same ROM.

```sh
python tools/check_rpg_paths.py build/eur build/eur/shift-ov031 --trace-story dae05 --trace-story bad09 --trace-story car02
```

**Verified in controlled execution.** The test starts at 0x7AC2 in
`dae05` and 0x34E3 in `bad09`. It follows the original VM instructions,
including calls and returns, without resetting the instruction pointer
between commands. In `dae05` the two story flags 0x29CB and 0x29CD
are set. The read at 0x7B95 then selects one of two paths by profile
flag 0x4F08. If clear, the write at 0x7BA5 sets bit 232. The test
restores the flags after each run.

| Script and initial flag | Selection at 0x889 | System body | Call to 0x1AFD | Resume | Next dispatch |
| --- | --- | ---: | --- | --- | --- |
| `dae05`, clear | CID 0x2044, index 3344 | 505 | 0x7C21 | 0x7C24 | 0x888 at 0x1D36 (0) |
| `dae05`, set | 10 DP | 520 | 0x7C6E | 0x7C71 | 0x888 at 0x1D36 (0) |
| `bad09` | CID 0x2098, index 3420 | 503 | 0x3539 | 0x353C | 0x554 at 0x182E (0, 3) |

The two fixed rewards load SI at 0x7AC3 and 0x34E6 respectively. Commands
0x556 and 0x557 receive that CID before the setter at 0x1B15. On
the repeat path neither command runs. All three messages use speaker
0x812C and pass −1 as the third argument so the selection survives.
The [caption test](rpg_text.md#card-names-in-system-message-505)
checks both cursors, glyph and shadow pixels, page confirmation and
the next script command in seven languages. It verifies all ten
card table payloads in the live heap and their releases.

**Collection update.** At 0x7C02 and 0x351A the scripts call the
wrapper at 0x1877 with the selected CID and one copy. Command 0x557
runs 0x02173EE0, which loads the tables at 0x021C992C and calls
[`Card_AddCopies`](../../src/main/card.c) before releasing them.
The [profile](save.md#profile) starts with zero, one, eight or nine
copies. The low nibble becomes one, two, nine or nine respectively.
The adjacent count in the high nibble stays intact. For a first
acquisition the card flags change from 0x22 to 0x2B, setting both
the acquired and new bits. Existing cards keep 0x23. The test compares
the entire collection and restores it before continuing the scene.

The test runs the flag handlers, [card display](#reward-graphics-in-command-0x556),
[sprite commands](#reward-sprite-movement-and-release), grant, selector,
reward messages and original file loaders. It supplies the cartridge
bytes and skips the hardware waits and sound update. For surrounding
scene commands, including the earlier NPC portrait in `dae05`, it checks
arguments and supplies a zero result. Persistence after saving and the
on-screen result in play remain open.

**Repeat reward in memory.** The [DP check](../../tools/check_story_dp.py) continues past
[system message 520](rpg_text.md#numbers-in-system-message-520) in
`dae05`. The selector at 0x7C60 provides the number for the caption.
The balance remains unchanged through 0x888 at 0x7C73. The script then
loads AX with 10 and BX with zero and calls 0x18CF at 0x7C7C. This
wrapper combines the two halfwords and dispatches 0x601 at 0x18EE.

At 0x02166554 the dispatcher calls 0x021643C8, which adds the
argument to `gSaveProfile + 0x28` and caps the result at 9,999,999.
This is [SaveProfile.duelPoints](save.md#duel-points-across-saves-and-retries).
The test seeds the balance before the repeat branch, checks it again
after closing the caption and compares all 0x3338 profile bytes before
and after 0x601. Only the balance can change.

| Starting DP | DP after closing the message and running 0x601 |
| ---: | ---: |
| 0, 1, 123 | 10, 11, 133 |
| 9,999,988 | 9,999,998 |
| 9,999,989, 9,999,990, 9,999,999 | 9,999,999 |

All 19 builds gave the same seven results, one starting balance per
language in script order. Direct calls to 0x602 at 0x021643F4 returned
the balance. Command 0x603 at 0x0216440C returned one for thresholds
one below and equal to the balance, and zero for one above. Both wrote
the result at VM data +0x104 and preserved the profile.

The addition first stores the 32-bit sum. A second store applies the
cap only if the signed sum exceeds 9,999,999. The comparison in 0x603
is also signed. Twelve synthetic cases exercise the two stores,
negative values and wraparound. Zero plus −1 leaves 0xFFFFFFFF.
The [scripted payments](#dp-prices-and-deductions) check the balance
before deducting points.

**Reproduce a localized edit.** Export the [Spanish card text](cards.md#edit-card-names-and-descriptions).
Use an empty directory for the export.

```sh
python tools/card_text.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/rewards --language s
```

In `card_text_s.jsonl`, set the name at internal ID 3344 to
`Cedro del norte` and at 3420 to `Puente de piedra`. Keep both CIDs.

```sh
python tools/configure.py eur --card-text extract/eur_pac/rewards
ninja pac
python tools/check_rpg_paths.py build/eur build/eur/shift build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds --trace-story dae05 --trace-story bad09
python tools/configure.py eur
ninja pac-sha1
```

Only `card_indx_s.bin` and `card_name_s.bin` in `bin2.pac` changed.
On all four links the Spanish nonzero pixel count went from 879 to
750 for message 505 and from 709 to 826 for 503. Message 520 stayed
at 1,197. The other six languages kept their counts and every message
returned to the same instruction. Restoring the default configuration
reproduced the original ROM.

**Negative controls.** Twelve separate instruction changes in memory
failed on each of the base, `shift-ov031` and `shift-handoff` builds.
The probes skipped the selector store at 0x021648F4, digit reads at
0x02174E44 and 0x02174F60, copies at 0x02174E70, 0x02174FFC and
0x02175DF0, game text loading at 0x02175DDC or either release at
0x02175DF4 and 0x02175DF8. One changed the CID load at 0x02175DE0
to read the message ID instead. The last two requested two copies at
0x02173F24 or skipped the call to `Card_AddCopies` at 0x02173F28.

##### Reward sprite movement and release

**Verified in Unicorn.** The [sprite check](../../tools/check_reward_sprites.py)
runs the reward scripts through the same VM calls as the [caption check](#card-and-dp-rewards).
The offsets below are in each script's code. The load call enters
0x1763 and dispatches 0x550 at 0x174B. The sequence call enters 0x178C
and dispatches 0x552 at 0x17CA.

| Script | Slot | Load call | Pointer to `data/card_bu01` | Sequence call | Grant call |
| --- | ---: | --- | --- | --- | --- |
| `dae05` | 0 | 0x7BDC | 0x2C2C | 0x7BF4 | 0x7C02 |
| `bad09` | 0 | 0x34F4 | 0x2204 | 0x350C | 0x351A |
| `car02` | 1 | 0x3846 | 0x2316 | 0x3860 | 0x386E |

The [0x550 loader](#sprite-requests-for-command-0x550) opens four
`/RPG2D/card_bu01` members and waits for two VBlanks. The test checks
the tile and palette offsets at the SDK transfer calls and skips those
two copies. Three blocks stay live across [0x556](#reward-graphics-in-command-0x556).
They hold the NCER, the NANR and an 88-byte animation controller.
The X offset starts at −272 for slot 0 or +272 for slot 1. Y starts at zero.

At 0x021664E8 the dispatcher calls 0x02164310. Its helper at 0x0217383C
stores sequence zero at `0x021C99F0 + 16 * slot` and priority 3 at
`0x021C9A30 + 4 * slot`. The loader already selected sequence zero.
The test observes the second call to `NNS_G2dSetCellAnimationSequence`
and checks the controller and sequence pointers. Command 0x552 returns
zero to the script. Command 0x554 reaches 0x02173904 via 0x02164360.
It returns one for a loaded slot and records the mode at
`0x021C99B0 + 4 * slot`. Mode 2 moves to the center in these single-card
scenes. Mode 3 returns to the starting edge.

| Stage | Slot 0 call | Slot 1 call | Countdown | Draws |
| --- | --- | --- | ---: | ---: |
| Slide in (0x554) | 0x31AD | 0x31BC | 20 | 21 |
| Hold after grant (0xA01) | 0x7C0E or 0x3526 | 0x387A | 60 | 61 |
| Slide out after caption (0x554) | 0x3150 | 0x3169 | 20 | 21 |

Each wait includes the draw on the command frame and one draw after
each countdown update. The test also checks a blocked decrement
separately. The linked draw at 0x02174034 uses the X value at
`0x021C99D0 + 4 * slot` before advancing it. The loop calls 0x02173FAC
four times, even for unused sequences. Each call moves at most eight
pixels toward the target. For slot 0, the first three offsets are
−272, −240 and −208. Draw 8 uses −16 and draw 9 uses zero, counting
from draw 0. Both slots reach the center before the grant at 0x557.

The test calls 0x02167CC8 with engine 1 after each draw, using the
CPU copy path. It checks the full 1,024 bytes at 0x07000400 and the
software buffer after reset. One 64 × 64 object at (96 + X, 58) uses
palette 15. Four bitmap objects start at (64 + X, 32) and cover the
128 × 128 frame. The 9-bit X coordinate wraps off screen. Across 28
card cases per link the three waits give 2,884 transfers. The test
omits the other scene layers and the draw calls during the caption.

After the last wait the VM calls 0x1772 from 0x315F or 0x3179.
Command 0x551 frees the two banks at 0x021737C4 and clears their
pointers. The controller at `0x021C989C + 4 * slot` remains allocated.
A separate mode 2 request on this empty slot returns zero and leaves
mode 3 intact. The test restores the heap between cases. The
[scene exit replay](#card-exchange-and-scene-cleanup) follows the
controller through the group sweep.

**Timing edit.** In separate copies of [code.csv](#edit-script-operands-and-data),
change the following `mov ax, imm16` operands. Each edit changes one
byte in the decoded script. Leave the exit wait at 20.

| Script | Entry wait from 20 to 6 | Hold from 60 to 12 |
| --- | --- | --- |
| `bad09` | 0x31B0 | 0x3523 |
| `car02` | 0x31BF | 0x3877 |

For this experiment, supply the repacked `RPG_SCRIPT_J.pac` to the
story replay. In a separate copy of the test, expect the edited
countdowns and an offset of −48 or +48 at the end of the entry wait.
The normal replay checks the original timings. With one English case
per script, both the base and `shift-ov031` reached 0x02173EE0 with
those offsets. The last uploaded picture still had X = 16 or 176.
The three waits produced 41 draws per case. Restoring the four values
and rebuilding reproduced both compressed scripts and the entire
194-member PAC byte for byte.

**Negative checks.** The base, `shift-ov031` and `shift-handoff`
replays each rejected ten individual changes in memory. They cover
the sequence call and priority, the mode store, both step sizes, the
movement call, both draw calls and both bank releases. The static
check rejected a one-bit change at each of 30 additional pointers
in `shift`, `shift-ov031` and `shift-handoff`.

##### Reward graphics in command 0x556

The dispatcher call at 0x02166518 passes the arguments through 0x0216437C
to 0x02173DC4. The following calls reach the wrapper at 0x1853 and
dispatch at 0x186C. Addresses in this section are for the base link.

| Script | Call | Slot | CID source | Frame | Picture index |
| --- | --- | ---: | --- | --- | ---: |
| `dae05` | 0x7BE3 | 0 | SI = 0x2044 | 10, `sync` | 3344 |
| `bad09` | 0x34FB | 0 | SI = 0x2098 | 7, `mahou` | 3420 |
| `car02` | 0x384E | 1 | Story variable 48 | `sync` or `mahou` | 3344 or 3420 in the test |

**Second slot.** Start `car02` at 0x487A. The read at 0x487D
skips the call at 0x4884 for zero and dispatches command 1 with
argument zero. For each of the two test CIDs the call enters 0x37FE.
The read at 0x3804 loads the CID into SI. The script grants one
copy at 0x386E, selects the CID at 0x387F and opens system message
505 at 0x388D. It resumes at 0x3890 and dispatches 0x554 with
arguments 1 and 3. The test supplies variable 48. Across the 97 scripts
the [direct variable calls](#find-save-variable-reads-and-writes)
show only these two reads and two writes of zero at 0x38C5 and
0x38DF, all in `car02`.

**A writer in overlay 8.** At 0x02159234 the game calls `Save_SetVariable`
for variable 48 (`gStorySave + 0x84`). To check the selection loop in
isolation, supply the property and internal ID tables and enter at
0x021591CC. Set R1 to the candidate index, R4 to one, R5 to the
74-entry exclusion list at 0x02173188, R6 to zero and R8 to the old
CID. Using 0x2044 and 0x2098 in both directions gave these results
in 19 links.

- The same CID and the first exclusion (3400) branch back to 0x021591BC
  with the collection and variable unchanged.
- The other CID reaches the call to `Card_RemoveCopies` at 0x0215921C. With one
  old copy, its count falls to zero and the variable receives the new CID.
- Entering the empty branch at 0x0215922C writes zero without removing a copy.

These probes stop before the next candidate or at 0x02159238. A
[longer replay](#card-exchange-and-scene-cleanup) starts before the
first draw and transfers the resulting variable into the script.

**Frame.** The handler allocates 0x8000 bytes aligned to 16, registers
the card table at 0x021C98A4 and loads the same ten tables used for
the grant and name. `Card_GetFrame` and 0x02173C68 select
`/RPG2D_BU/rpgcard_frame128_<stem>.LZ5tx`. The loader reads the
four-byte header, then the whole member. At 0x02173980 the CPU
expands the format 5 texture into 128×128 little-endian BGR555 words
in scanline order. Bit 15 marks opaque pixels. A transparent pixel
is zero. See [RPG preview colors](ntbg.md#preview-an-rpg-reward-frame)
for the fourth color in mode 3. A separate direct call compares all
eight decoded frames with the model, including the six outside the
two selected paths.

**Transfers.** The test counts the call to `OS_WaitVBlankIntr` and
the increment at `gGameState + 0x38`. It runs the linked halfword
copy to `0x06600000 + 0xE000 * slot`. Then 0x02173D14 calls
`Card_LoadPicture64` for one [0xB04-byte record](cards.md#fixed-size-picture-records).
This sets the picture bit in the isolated collection before 0x557.
The flags go from 0x20 to 0x22 for a first acquisition or 0x21 to
0x23 for an existing card. No copy count changes here.

The first palette load and `Display_LoadExpandedGraphics` both request
a 512-byte DMA from record +28 to 0x068A1E00 (sub OBJ palette 15).
The test copies those bytes at the DMA boundary and checks both
waits. The linked tile expansion writes 4,096 indices immediately
after the frame, at slot offset 0x8000. Both slots share the palette.
The other slot's pixels and ready word must stay unchanged.

**Cleanup.** Command 0x556 frees 15 allocations, including the ten
tables, two texture buffers, load target, picture and frame bitmap.
The live blocks match those present on entry to 0x556, including
the three retained by 0x550.
The overlay 28 counter at 0x0215B924 increases by one. The loader
increments it at 0x0214C9B0, but the direct `Heap_Free` at 0x02173E48
bypasses the decrement at 0x0214C954. Only the bitmap goes through
that release wrapper. Finally the handler sets the word at
`0x021C987C + 4 * slot` to one. The replay checks the counter and
heap independently and restores the initial state between cases.

**Reproduce the graphics edits.** Export the [large pictures](cards.md#edit-64x64-card-pictures)
and copy just `3344.png`, `3344.csv`, `3420.png` and `3420.csv` into
a fresh `extract/demo/cards` directory. Export these two frames.

```sh
python tools/nttx.py export extract/eur_pac/Data_arc_pac/RPG2D_BU/rpgcard_frame128_sync.lz5tx extract/demo/tiles/RPG2D_BU/rpgcard_frame128_sync.lz5tx.png
python tools/nttx.py export extract/eur_pac/Data_arc_pac/RPG2D_BU/rpgcard_frame128_mahou.lz5tx extract/demo/tiles/RPG2D_BU/rpgcard_frame128_mahou.lz5tx.png
```

| Input | Change | Expected result |
| --- | --- | --- |
| Both frame PNGs | Pixel (9, 6) from 3 to 2 | Frame word 0x0000 becomes 0x8000 |
| `3344.png` | Pixel (0, 0) from 69 to 70 | First tile byte becomes 70 |
| `3420.png` | Pixel (0, 0) from 209 to 208 | First tile byte becomes transparent zero |
| `3344.csv` | Color 70, red from 15 to 14 | Palette byte 140 loses bit 0 |
| `3420.csv` | Color 209, red from 7 to 6 | Palette byte 418 loses bit 0 |

```sh
python tools/configure.py eur --card-pictures64 extract/demo/cards --tiles extract/demo/tiles
ninja pac
python tools/check_rpg_paths.py build/eur build/eur/shift-ov031 --rom build/eur/pac/yugioh2011_eur.nds --trace-story dae05 --trace-story bad09 --trace-story car02
python tools/configure.py eur
ninja pac-sha1
```

Only the two frame members and `card_5bg64x64.bin` changed. The
edited ROM passed both links with 28 card displays, grants and
caption returns and seven DP caption returns per link. Restoring
the default inputs reproduced the unedited ROM. In separate runs,
15 faults per slot and link were rejected. They covered frame,
picture, palette, guard, adjacent slot, both ready words, profile
bit, VBlank wait, tick, DMA sequence, file offset, allocation, release
and overlay counter.

##### Exclude a card from story packs

A sparkling item in `bar01` can award a card or DP. Its script uses
[StoryCmd_DrawPackCard](../../src/ov031/story_commands.c) for the card
branch. Append `5624` (Adhesion Trap Hole, CID 0x15F8) to
`gStoryExcludedCids`. Use the card ID here. The
[trade example](#exclude-an-extra-trade-reward) instead uses record
index 1222. The two original tables have identical contents but occupy
different overlays.

```sh
python tools/check_story_pack.py build/eur
# Append 5624 after 3975, keeping the trailing comma.
ninja mod
python tools/check_story_pack.py build/eur/mod --skip-adhesion
```

With only the indicated pack available, the same two random draws give
these results. Removing a card changes the divisor and can change other
draws too. Keep at least one eligible card in **every** available pack.
The original code handles an empty mask by returning zero, but divides
by the filtered count without checking for an empty list.

| Pack | Seed | Choices | Original CID | Edited CID |
| --- | --- | --- | --- | --- |
| 33 | 1 | 50 to 49 | 0x15F8 | 0x1E85 |
| 3 | 244 | 243 to 242 | 0x15F8 | 0x1685 |

The [ARM test](../../tools/check_story_pack.py) enters the dispatcher
at command 0xB00. It supplies card files from `bin2.pac`, intercepts
text and file services and sets the availability mask. The game scans
bits 0 through 58 in order, chooses a pack, lists its cards, filters
them and returns one CID to the script. It reseeds the generator from
`gGameState` +0x38 before the draw. The test also inserts CIDs 3400 and
3975 into pack 33 in memory to exercise the original exclusions. The
separate trade still gives 0x15F8 with seed 3820052717.

In the original `bar01` script, the placement check at 0x5F53 needs
0x4F18 clear, 0x27E0 set and variable 15 equal to 7. Actor 7 uses the
`item_light` model. At 0x60D0 the script calls 0x33E6, sets 0x4F18
and rolls modulo two at 0x3407. Zero calls the card wrapper through
0x3416 and 0x33E3. One takes the DP path at 0x3479. After the reward,
0x60D6 removes the actor and 0x60DE resets variable 15.

**Controlled pickup in melonDS 1.1.** To repeat the screen comparison,
use a disposable copy of the [English save setup](../../tools/check_melonds_offer.py)
with 100 DP. In `prepare`, change the path to `data/bar01.ws` and
the two positions to actor 0 at (-0xA000, 0, -0x1D000) and actor 7
at (-0xA000, 0, -0x2D000). Keep variable 1 at 1 and set 0x27E0 to 1
and variable 15 to 7 before the commit. Leave 0x4F18 clear.

For this comparison only, make the following three temporary changes
in `story_commands.c` for **both** builds. Return zero from the
modulo-two roll by passing `args[0] == 2 ? 0 : rand() % args[0]` to
`Story_SetCommandResult` in `StoryCmd_Random`. In the pack handler,
use `srand(1)` and replace the call to `StoryPack_AddAvailable` with
`mask[1] = 1;`. This affects other rolls with bound two as well.

Run `ninja mod` with each list and start from the same prepared save.
Choose Continue and 5D's Story, walk up to the sparkle and press A.
Advance the dialogue until the card and its name appear. The original
list gave **Adhesion Trap Hole** and the extended list gave **Royal
Knight of the Ice Barrier**. This checks presentation under fixed
conditions. For profile-based availability, see the
[pack 6 example](#unlock-pack-6-earlier-in-story-pickups). Remove all
temporary changes and run `ninja sha1 mod` to restore the original build.
For a field save with a different seed, see the [quantity example](#double-a-handcuffs-dragon-pickup).

##### Unlock pack 6 earlier in story pickups

In [story_packs.c](../../src/ov031/story_packs.c), change
`STORY_PACK_6_MINIMUM` from 50 to 49. This changes which packs a
sparkling item can draw from. It does not set a profile flag or edit
the [shop routine](save.md#unlock-pack-6-earlier-in-the-shop) at
0x021450F8 in overlay 1, called from overlays
10 and 18.

```sh
python tools/check_story_pack.py build/eur --pack6 50
# Change STORY_PACK_6_MINIMUM to 49.
ninja mod
python tools/check_story_pack.py build/eur/mod --pack6 49
```

[Save_GetStat](../../src/main/save.c) computes `STAT_REMAINDER` by
subtracting the halfwords at profile offsets 0x2AC, 0x2AE and 0x2B0
from the total at 0x2A4. Setting the total to 50 and the first deduction
to 1 exercises the same boundary as a total of 49 and no deductions.
Packs 10 and 14 keep their thresholds of 100 and 200.

The [ARM test](../../tools/check_story_pack.py) supplies card data and
skips text I/O. With `--pack6` the dispatcher runs the full availability
check. Start with a blank profile, flag 0x27E0 set and variable 15 at 7.
The two random numbers after seeding with 2 are 908 and 22817.

| Stat | Minimum | Available packs | Pack selected | Card ID |
| --- | --- | --- | --- | --- |
| 48 | 49 or 50 | 1–4, 32–34 | 33 | 0x1E1F |
| 49 | 50 | 1–4, 32–34 | 33 | 0x1E1F |
| 49 | 49 | 1–4, 6, 32–34 | 6 | 0x183A |
| 50 | 49 or 50 | 1–4, 6, 32–34 | 6 | 0x183A |

**Reading the other rules.** The switch uses one-based pack numbers.
It adds bits to the supplied mask. Bits 0–58 select packs 1–59.
The caller starts with a clear mask. Packs 1–4 and 32–34 always
qualify, so the empty-mask case in the exclusion test is synthetic.

- Packs 8 and 46 illustrate how to change the required single records.
  Every listed record must have a first byte of at least 3. Pack 46
  uses indices 113–118, beyond the startup scan. For pairs, use the
  exact order in [the pair table](../../src/main/duel_records.c).
  A missing pair returns −1 and the original check uses that index
  without validating it.
- Pack 39 checks for any result, including a loss or draw. It skips
  single indices 0, 1, 72 and 111 and requires pair records 30–48.
  Packs 47–55 count profile bits. Pack 56 combines four thresholds
  with flag 0x27E0.
- Bit 59 is separate. Mode 0 requires a nonzero first byte in each of
  59 four-byte rows at profile +0x2264 and at least 95 percent of
  eligible cards acquired. Tokens and 13 specific IDs are excluded.
  The pickup does not draw from bit 59.

For a screen comparison, use the same `bar01` setup as in the
[exclusion example](#exclude-a-card-from-story-packs). Before committing
the test save, add
`cart.cpu.mem_write(cart.profile + 0x2A4, struct.pack("<H", 49))`.
Keep the original exclusion list and the call to
`StoryPack_AddAvailable`. Force only the card branch and `srand(2)`
in both runs. Build each threshold with `ninja mod` and resume a fresh
copy of the same save. In melonDS 1.1 the pickup showed **Handcuffs
Dragon** at 50 and **A-Team: Trap Disposal Unit** at 49. The branch
override also affects other rolls modulo two. Remove the test changes
and run `ninja sha1 mod` after the comparison.

##### Double a Handcuffs Dragon pickup

Set `STORY_DOUBLE_HANDCUFFS` to `TRUE` in
[story_cards.c](../../src/ov031/story_cards.c). A request for one
Handcuffs Dragon (CID 0x1E1F) through field command 0x557 now grants
two. This applies to every script using that command for this card.
The picture and singular caption stay the same. Shop purchases and
other direct calls to `Card_AddCopies` bypass the bonus.

```sh
python tools/check_story_grant.py build/eur
# Set STORY_DOUBLE_HANDCUFFS to TRUE.
ninja mod
python tools/check_story_grant.py build/eur/mod --double
# Restore FALSE.
ninja sha1 mod
```

The [ARM check](../../tools/check_story_grant.py) runs the linked
dispatcher with card tables from the ROM and intercepts file loading
and release. Command 0x558 returns the count before and after each
grant. It uses its own table at 0x021C98E8. Command 0x557 uses
0x021C992C. These are base addresses. With the bonus alone,
`Story_GrantCard` grows by 20 bytes, `Story_GetCardCount` moves
from 0x02173F40 to 0x02173F54 and both tables move by 32 bytes.
The check compares all collection bytes, including the
other card stored in the same byte. It also requests two and three
copies and checks A-Team: Trap Disposal Unit (CID 0x183A) as a control.

| Initial count | 0 | 1 | 7 | 8 | 9 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Request one, original | 1 | 2 | 8 | 9 | 9 |
| Request one, bonus | 2 | 3 | 9 | 9 | 9 |

**Save the pickup in Windows melonDS 1.1.** Keep the original pack
threshold and exclusions. For both runs, temporarily edit
[story_commands.c](../../src/ov031/story_commands.c). In
`StoryCmd_Random`, pass `args[0] == 2 ? 0 : rand() % args[0]` to
`Story_SetCommandResult`. In the 0xB00 handler, change
`srand(gGameState.unk_38)` to `srand(2)`. Keep `StoryPack_AddAvailable`.
These controls affect other rolls with bound two and other story pack
draws. Remove them when finished.

```sh
# Both controls on, STORY_DOUBLE_HANDCUFFS still FALSE.
ninja mod
python tools/check_story_grant.py build/eur/mod --melonds C:/tools/melonDS.exe
# Set STORY_DOUBLE_HANDCUFFS to TRUE.
ninja mod
python tools/check_story_grant.py build/eur/mod --double --melonds C:/tools/melonDS.exe
# Restore FALSE and both original random calls.
ninja sha1 mod
```

The check prepares a fresh English save with 100 DP, stat 1 at 49
and an empty collection. It uses the [bar setup](#exclude-a-card-from-story-packs)
with actor 4, the save point, at (-0xA000, 0, -0xD000). Continue into
5D's Story, walk up and press A at the sparkle. Advance the dialogue
through the card picture, then walk down and press A at the save point.
Choose Yes and wait for “Data saved.”

Continue alone publishes generation 2. Saving at the bar publishes
generation 3, profile 1 and story 0. The linked ARM `Save_Load` reads
those slots with cartridge I/O intercepted. Index 2852 holds one or
two copies with flags 0x0B. The rest of the collection stays empty.
The balance stays at 100 DP, 0x27E0 stays set, 0x4F18 becomes 1 and
variable 15 changes from 7 to 0. The script sets 0x4F18 before
selecting the reward, so that bit alone cannot prove delivery.

**Check for a second pickup.** For changes to persistence or actor
placement, add `--restart` to either melonDS command above. Keep the
same controls and ROM for both boots. With the bonus on, run the
following command before restoring the original settings.

```sh
python tools/check_story_grant.py build/eur/mod --double --melonds C:/tools/melonDS.exe --restart
```

The second process opens the first field save unchanged. The check
uses the pink radar marker to confirm the player reaches the old spot,
presses A and checks that the pickup dialogue stays closed. Returning
to the save point must publish generation 4, profile 0 and story 1,
without changing the previous directory, profile or story. The ARM
loader must read the new pair and return the same collection, flags,
map and 100 DP as before.

To isolate the placement condition, make two disposable copies of the
**single-card** generation 3 save before restarting. In both copies set
variable 15 at story 0 +0x42 to 7 (little-endian halfword). Keep 0x27E0
set. Clear bit 0 at profile 1 +0x28AB (0x4F18) in just one copy.
Recompute the trailing CRC32 of each changed section over all bytes
except the checksum. Walk up from the save point to the same marker
and press A. Only the copy with 0x4F18 clear shows “There's something
on the ground.” This checks placement before another draw.

##### Change the DP range of a sparkling item

Use `pickup_dp.csv` in the script's export directory. Each row sets
the inclusive range for one state of the flag named in the first
column (0x29E8 by default). The builder writes
the random bound, payment and caption together. To change only the
bar, export one script into a fresh directory.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/bar01.lzws ../bar/RPG_SCRIPT_J/bar01.lzws
python tools/configure.py eur --rpg-ws ../bar
ninja pac-sha1
python tools/check_story_pickup.py build/eur
```

In `../bar/RPG_SCRIPT_J/bar01.lzws/pickup_dp.csv`, replace the original
`0,30,50` row with `0,60,80`. Leave the second row alone.

```csv
flag_29e8,minimum_dp,maximum_dp
0,60,80
1,50,100
```

```sh
ninja pac
python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --clear 60 80
```

The [linked ARM check](../../tools/check_story_pickup.py) starts at
0x608C with actor 7. It selects seeds for both endpoints of each
range and runs the script's two random calls. It checks every profile
write during payment, command 0x889, the English receipt and the return
to actor removal. The upper endpoint starts one DP below the cap.
The game credits only one point there and shows the full award.
Use `--set MIN MAX` to test an edited second row.

| 0x29E8 | Original range | Random bound | Payment minimum | Caption minimum |
| --- | ---: | --- | --- | --- |
| 0 | 30–50 | 0x3490 | 0x349C | 0x34A5 |
| 1 | 50–100 | 0x34AF | 0x34BB | 0x34C4 |

The random bound is maximum minus minimum plus one. Equal limits
give a fixed award. Set the minimum to 1–127 and the maximum between
that minimum and 9,999. The caption adds a signed byte and the
four-digit formatter skips leading zeros, including zero itself.
Keep the block from 0x3486 through 0x34CB unchanged in `code.csv` while
the table is present. Older exports without the table still build.

**Scope.** The European scripts contain 34 direct calls to the helper
at 0x33E6 across 30 scripts with this layout. New exports include a
table for each of those scripts. An edit affects all calls in that
script. A matching block alone does not establish a reachable pickup.
In the bar example the only changed archive member is `bar01.lzws`.
Its only changed code bytes are at 0x349D and 0x34A7.

**Check the field save in Windows melonDS 1.1.** In a disposable
export, set 0x3404 to 1 and 0x340A to 0 in `code.csv`. The first
roll now always selects DP. Use `0,30,30` for the first row in
`pickup_dp.csv` and keep `1,50,100` for the second.

```sh
ninja pac
python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe --fixed 30
# Change the first row to 0,60,60.
ninja pac
python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe --fixed 60
```

The test uses the [same bar and save point](#double-a-handcuffs-dragon-pickup)
with 100 DP. The two English receipts show 30 and 60 DP. The ARM
loader reads 130 and 160 DP, an empty collection, flag 0x4F18 set
and variable 15 cleared. A separate second boot with the 160 DP save
showed no sparkle. Walking up and pressing A left the save unchanged.

Restore 0x3404 to 2, 0x340A to 1 and the original first row `0,30,50`.
Run `ninja pac-sha1`, then restore your previous configure options.
For the default build run `python tools/configure.py eur` and
`ninja sha1 pac-sha1`.

##### Choose when the bar pays the higher DP range

To make the bar use the [story milestone](#how-pit01-sets-0x27e0)
directly, start with the [bar export](#change-the-dp-range-of-a-sparkling-item)
and the original `code.csv`. Change only the first column heading of
`pickup_dp.csv` from `flag_29e8` to `flag_27e0`.

```csv
flag_27e0,minimum_dp,maximum_dp
0,30,50
1,50,100
```

```sh
ninja pac
python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --milestone
```

Only the operand at 0x3487–0x3488 in `bar01` changes. The script
reads the milestone at 0x3489 without touching either flag. With
0x27E0 set and 0x29E8 clear, the bar now pays 50–100 DP. With the
opposite values it pays 30–50 DP. The ARM check sets the flags to
opposite values, tests the endpoints and cap and follows a separate
card roll up to command 0xB00. The edit applies to every call in the
selected script. Only these two flag headings are supported.

**How the original flag works.** Run
`python tools/check_story_pickup.py build/eur --activation` on the
original build. In the 97 European scripts the only direct write to
0x29E8 is in `black01`. Slot 3 starts at 0x4807. With 0x27D8 set and
0x27D9 clear, the call at 0x4821 enters 0x34E3. After a 90-tick wait,
0x34EE reads 0x2C0F. If set, 0x34FB sets 0x29E8. Otherwise the old
value survives. The linked ARM check covers both initial values under
both conditions, up to the next read at 0x3501. It exercises all seven
calls to 0x34E3 and two paths that skip the update. The script index excludes indirect writes
and native resets.

The end of the `pit01` sequence sets 0x27E0 at 0x5623 and 0x2C0F at
0x562C. The new rule removes the need for the separate `black01`
update. Other scripts can also set these flags. The check starts with
controlled story variables and does not play through the maps in order.

**Compare the two receipts in melonDS.** Use the same temporary
0x3404 and 0x340A controls as in the range test. Set the rows to
`0,30,30` and `1,60,60` in both builds. The isolated save starts with
0x27E0 set, 0x29E8 clear and 100 DP.

```sh
# Start with flag_29e8.
ninja pac
python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe --fixed 30
# Change just the heading to flag_27e0.
ninja pac
python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --melonds C:/tools/melonDS.exe --fixed 60
```

The English receipt changes from 30 to 60 DP. The ARM loader reads
130 and 160 DP respectively and an empty collection in both saves.
Restore `flag_29e8`, the original ranges and the two roll operands.
Run `ninja pac-sha1` before restoring the previous configure options.

##### Change the story requirement for higher DP

Use `pickup_unlock.csv` in `black01` to change when the story sets
0x29E8. This affects subsequent pickups that read that flag. Keep the
bar's `pickup_dp.csv` unchanged. The [range selector](#choose-when-the-bar-pays-the-higher-dp-range)
is a separate edit that can bypass this story step.

Export a fresh copy. The builder still accepts older exports without
the table. Preserve your previous configuration for restoration.

```sh
ninja sha1
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/black01.lzws ../unlock/RPG_SCRIPT_J/black01.lzws
python tools/configure.py eur --rpg-ws ../unlock
ninja pac-sha1
python tools/check_story_pickup.py build/eur --activation
```

In `../unlock/RPG_SCRIPT_J/black01.lzws/pickup_unlock.csv`, replace
`flag_2c0f` with `flag_27e0`. Keep the second column fixed.

```csv
require_flag,set_flag
flag_27e0,flag_29e8
```

```sh
ninja pac
python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --activation-27e0
```

Only the operand at 0x34EC–0x34ED changes. The other test of 0x2C0F at
0x3518 stays intact. The builder rejects conflicting changes to this update
in `code.csv`. A successful check sets 0x29E8. A failed check leaves its
previous value alone. To see the difference, start with 0x29E8 clear and
opposite values for 0x27E0 and 0x2C0F.

The [ARM check](../../tools/check_story_pickup.py) starts at slot 3.
It tests the routes in order. The first matching pair calls 0x34E3.

| Call | Must be set | Must be clear |
| --- | --- | --- |
| 0x4821 | 0x27D8 | 0x27D9 |
| 0x483B | 0x27FA | 0x27DA |
| 0x4854 | 0x281F | 0x27DB |
| 0x486D | 0x2846 | 0x27DC |
| 0x4886 | 0x2870 | 0x27DD |
| 0x489F | 0x289A | 0x27DE |
| 0x48B8 | 0x28CB | 0x27DF |

Each call is checked with both values of the prerequisite and both
previous values of 0x29E8. If no pair matches, execution reaches the
read at 0x48BE without the update. The test transfers the two results
from the first route with 0x29E8 initially clear into isolated bar runs.
The bar pays 30–50 DP or 50–100 DP. This verifies the range endpoints,
balance cap and caption separately from travel between the maps.

**Observe the write in Windows melonDS 1.1.** In a disposable copy
of `black01.lzws/code.csv`, temporarily change the operand at 0x3518
from 0x2C0F to 0x29E8 and the target at 0x3522 from 0x35F3 to 0x3564.
This makes the next dialogue identify the flag state. Use the same
two changes for both runs. The test starts on the first route with
0x27E0 set and both 0x2C0F and 0x29E8 clear.

```sh
# Start with flag_2c0f in pickup_unlock.csv.
ninja pac
python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --activation --melonds C:/tools/melonDS.exe
# Change only the requirement to flag_27e0.
ninja pac
python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --activation-27e0 --melonds C:/tools/melonDS.exe
```

The first message changes from system 1050 (clear) to 1051 (set).
The test stops there. These messages are temporary indicators. Restore
both `code.csv` operands and `flag_2c0f`, run `ninja pac-sha1`, restore
your previous configure options and run `ninja sha1 pac-sha1`.

##### Opening the trade menu

In `car02`, Helio offers Trade only if **both 0x27E0 and 0x2730 are
set**. The first read at 0x351A can skip the second at 0x3527.
Variable 0x272E has a different role. Startup reads it at 0x455E to
select the return position. It is clear when walking up to Helio.

Run the [entry check](../../tools/check_exchange_entry.py) with
Unicorn 2.1.4 and Pillow.

```sh
python tools/check_exchange_entry.py build/eur build/eur/shift-handoff
```

The check first [traces requests for `black01`](#routes-to-the-black01-roll).
It then tests the roll and the `car02` menu separately.

1. In `black01`, slot 3 starts at 0x4807 and waits one tick. With the
   earlier branches clear, 0x491E reads 0x2711. Zero preserves 0x2730
   and consumes no random number. Otherwise 0x492A clears 0x2711 and
   command 0xA00 at 0x33DE takes argument 2. The handler at 0x02164D84
   takes the remainder of `rand()` divided by two. The call at 0x493A
   writes that result to 0x2730. Seeds 1 and 3 give 16838 and 17747
   respectively. Start with the opposite flag and check the next draw
   as well. Stop before command 0x985 at 0x4572 on this branch.
2. In `car02`, start at the origin with variable 48 clear. Hold Left
   for 24 field ticks, Down for five and release for one. A selects
   actor 2 and runs slot 12 at 0x48EF. The jump at 0x490D leads to
   0x3513. Both menus use command 0x886 with system row 301.

| Call | Conditions | System rows in order |
| --- | --- | --- |
| 0x365F | Either flag clear | 358 Talk, 359 Duel, 391 Duel Statistics |
| 0x354C | Both set | 358 Talk, 359 Duel, 379 Trade, 391 Duel Statistics |

The check follows the English file reads and the cursor down two rows.
B returns 10 and reaches 0x3713 without changing the flags, collection
or transition in all four cases. With both flags set, A on Trade
opens portrait slot 1 and [Helio's question](rpg_text.md#helios-trade-question).
Confirming releases the portrait. The script sets 0x272E at 0x3623,
then calls 0x2174 at 0x362C. Command 0xA89 passes a record at data
offset 0x220C and `data/car02.ws` at 0x2256 through
[`StoryCmd_OpenTrade`](../../src/ov031/story_commands.c) at 0x02165360 to
`Story_SetPostDuelMode8`. The two halfwords at 0x020B908C + 0xAC
change from zero to 8 and 1.

After slot 2 exits, 0x0215F6EC queues indices 7 and 8 with callback
0x0215096C. `Overlay_ApplyTransition` reinstalls overlay 41, unloads
IDs 31 and 28 and loads **IDs 1 and 8**. The check supplies overlay
transfers and stops at callback installation. Both menu flags are
still set, variable 48 is zero and the collection is unchanged.

The [milestone route](#how-pit01-sets-0x27e0) in `pit01` sets
0x27E0. Two calls in `s_0010` also use 0x902 to set it, at 0x6463
and 0x6517. The only plain write of one to that flag is at 0x7C67
in `s_0010`. There the result of command 0x884 at 0x7C4B selects
between branches. Zero sets 0x27E0 and passes `data/__kishida_test.ws`
to 0x280. Two sets 0x2711 and passes `data/black01.ws` instead.
The latter is one of 19 sites that set 0x2711.

Separate runs on the base, `shift`, `shift-handoff` and `shift-ov031`
builds each detected four changes to the roll and eight to the field
script. They covered both menu conditions, the Trade and question
rows, the return flag and value, the script pointer and the command.
The [melonDS trade](save.md#trading-with-helio-in-melonds) starts
with both menu flags supplied.

##### Offer Trade without winning the roll

Keep the story milestone at 0x27E0. To make Trade available after
that milestone regardless of the last draw, change the body of
[`StoryCmd_GetVariable`](../../src/ov031/story_commands.c) to the following.

```c
    if (args[0] == 0x2730 && strcmp(SAVE_STORY->path, "data/car02.ws") == 0) {
        Story_SetCommandResult(1);
        return;
    }
    Story_SetCommandResult(Save_GetVariable(args[0]));
```

The roll in `black01` still happens. The script sees one for 0x2730
while the saved path is `data/car02.ws`. The only direct read of this
flag in the original 97 scripts is at 0x3527 in `car02`. Future reads
with that path will see the same override. Clearing the flag after a
trade will no longer hide the option. The earlier milestone test still
runs and can skip this read.

```sh
ninja mod
python tools/check_exchange_entry.py build/eur/mod --skip-roll --melonds C:/tools/melonDS.exe
```

Omit `--melonds` for ARM only. The test checks the actual draw and
next random number, reads the flag with both `car01` and `car02` paths
and tries all four pairs of flags in the menu. It cancels with B and
checks the entire collection, the stored flags and cartridge I/O.
Then it accepts with the roll clear and follows the transition into
overlay 8. The second walk uses a winning roll and an edited question.

**Windows melonDS 1.1.** With 0x27E0 set and 0x2730 clear, the original
English menu had three rows. B on Duel Statistics returned to the map.
With the edit, the third row opened Helio's question and the selection
screen showed Hydro Pressure Cannon. The emulator test stops there,
before offering a card. It does not check payment or a subsequent save.

Restore the single call to `Story_SetCommandResult` with the saved
value and run `ninja sha1 mod`. Rerun the ARM test without `--skip-roll`.

##### Routes to the black01 roll

The [entry check](../../tools/check_exchange_entry.py) scans all 97
scripts for direct writes of one to 0x2711. It starts six bytes
before each of the 19 calls, at the instruction that loads the flag
number. All 17 scripts request `data/black01.ws` with argument 1.
Five sites go straight to the map request. The other 14 set a second
flag first.

| Second flag | Scripts |
| --- | --- |
| None | `bad02`, `pss01`, `s_0010` (three sites) |
| 0x274C | `dae02`, `dae03` |
| 0x274E | `min01` |
| 0x274F | `crs01`, `crs04`, `crs05` |
| 0x2750 | `pop01` |
| 0x2751 | `tow04` |
| 0x2752 | `lan01` |
| 0x2753 | `nbd01`, `nbd02`, `nbd03` |
| 0x2754 | `por01` |
| 0x2755 | `std01` |

For each call, combine both initial values of 0x27E0 with seeds 1
and 3. Start with 0x2711 and the second flag clear and 0x2730
opposite the expected roll. After 0x280, copy the entire 0x4AC-byte
[`SaveStory`](../../include/save.h) record into the separately loaded
`black01` case. Run slot 3 without setting flags on arrival. All 76
cases consume 0x2711, take exactly one draw, write its parity to
0x2730 and preserve 0x27E0 and any second flag. Earlier
branches in `black01` are clear. The choice of route in play and
the map loader between scripts remain outside this test.

Separate runs on the base, `shift-handoff` and `shift-ov031` builds
rejected changes to the first value, second key, path offset and
destination string in `crs01`, and to each of the four flags in
the saved record.

##### Card exchange and scene cleanup

The [offer replay](../../tools/check_exchange_offer.py) starts from
a controlled collection with empty decks. In overlay 8 the callback
at 0x0215096C uses 0x0214C840(0) for the list IDs and 0x02151E20
to build the lists at 0x021FE2C4. The replay observes two scans of
internal IDs 1 through 4,305 and a load of `Bin/limit201009.bin`.
The Japanese case also loads `/bin2/CARD_Kana1_J.bin` five times
at initialization and twice when the two affected lists are sorted
again. Each record has a little-endian CID, a count byte and a byte
that stays zero here.

| Language | Sorted CIDs at +0x16D18 | Initial copies | Action |
| --- | --- | ---: | --- |
| Japanese | 0x2044, 0x2099, 0x2045 | 11 | Offer the first card |
| English | 0x2099, 0x2045, 0x2044, 0x2098 | 19 | Press Down three times and offer the last card |
| German | 0x2044, 0x2045, 0x2099 | 11 | Open the first card and cancel with B |

As in 0x02150DC8, call 0x021581E8 in mode 7. After 15 selection
frames the timer is 12 in stage 1. A opens submenu 33 for the CID
at +0x94 of 0x02221C34. A second press queues (1, 1, 0) in the work
area at 0x0221BC1C + 0x178. The next frame takes the request through
0x0215D344 and 0x021538D0. The collection row stays in both the
original and sorted lists (+0xDA00 and +0x16D18) with count zero.
The offer gains one copy at +0x1B460 and +0x1B860. The five row counts
at +0x12948 and copy totals at +0x12952 change independently. The
original totals at +0x1295C, saved collection and variable 48 remain intact.

The [header](game_text.md#card-exchange-prompt) redraws after the
transfer. Trying to add 0x2099 to the Japanese offer queues
(6, 44, 0x2099). The next frame displays GAME 1213. Dismissing it
with B keeps the original offer. B from the list returns to the
toolbar. The draw generator runs from menu entry with seeds 2163
in Japanese, 5566 with the extra rejection and 6048 in English.

The [prompt-only replay](../../tools/check_exchange_menu.py) starts
the selection frame at 0x02158908 in stage 1, mode 7 with the list
already supplied. A B press at timer 11 leaves the request empty. At 12
the frame enables input and the same press reaches 0x0215D94C through
0x02158C70. It queues (6, 43, 0) at +0x178. The next frame consumes
the request at 0x0215D074 and opens prompt 43 at 0x0216FFC8.

The prompt uses GAME 1212, the stock font files and four passes of
the [text renderer](../arm9_main.md#text-layout-and-wrapping). For all
seven languages the test checks the pen, maximum line end, tile map
and CRC32 of the entire text buffer before composition. The Japanese
page has 21 × 6 tiles. The others have 24 × 6. The maximum in French
reaches 195 pixels on the 192-pixel page. The period is drawn at
x = 186 and the following space advances the pen before wrapping.
The observed writes for these seven labels stayed inside their buffers.
The [Spanish edit](game_text.md#card-exchange-prompt) also checks a
shorter message at a different offset.

At 0x0216FC9C, A accepts the current column. Left wraps column 0 to
1 and B returns −1. A touch must start and finish on the same button.
The replay uses (92, 120) and (164, 120) on the wider prompt. Releasing
over the other button moves the cursor and keeps the prompt open.
Column 1 and B close the prompt without removing a card or writing
variable 48. Only column 0 reaches the exchange at 0x02159160.
After a confirmed selection the type 7 handler at 0x02157E50 waits
four ticks and darkens both screens over eight. The caller sets bit
0 of script variable 0, enters stage 2 and returns one on the next tick.

The generator advances once per selection frame before any draw.
With initial state 940, B, an idle frame and A produce index 3420
and CID 0x2098 in the Japanese case. With 1464, B, an idle frame,
touch down and release produce index 3344 and CID 0x2044 in English.
An empty list writes zero. The [exchange check](../../tools/check_reward_exit.py)
compares all three results with direct entries at 0x02159160 before
passing the menu results to the story script. The direct check supplies
the second list, its first card, the count at 0x021FE2C4 + 0x12954
and a generator state at R9 + 0x6F0. The game reads the old CID at
+0x1B860 through 0x021527EC. Each call to 0x021615D0 updates the
generator, and 0x021591C8 takes the remainder modulo 4,306.

| Initial CID | State at 0x02159160 | Candidate indices in order | Variable 48 |
| --- | ---: | --- | --- |
| 0x2044 | 6310 | 3420 | 0x2098 |
| 0x2098 | 2331 | 3344 | 0x2044 |
| 0x2044 | 2331 | 3344 (same), 1666 | 0x1843 |
| 0x2044 | 5263 | 1 (excluded CID 3400), 1790 | 0x18DC |
| 0x2044 | 1307 | 0 (zero CID), 1040 | 0x150B |
| 0x2044 | 63 | 244 (excluded CID 3975), 3673 | 0x21B0 |
| 0x2098 | 3820052717 | 1222 (original setting) | 0x15F8 |
| Empty list | 6310 | No draw | 0 |

An accepted draw removes one old copy. The empty list preserves it.
The [menu replay](../../tools/check_exchange_menu.py) compares all
6,459 collection bytes at profile offsets 0x906–0x2240. It seeds a
neighbor count of five in the upper nibble and bit 5 in the flags.
Payment changes only the lower nibble for the offered card, from one
to zero. Declining or submitting an empty list leaves every byte intact.

The [return replay](../../tools/check_exchange_return.py) keeps the
same work area from selection through exit. It supplies the second
panel in stage 1 with its exit request set by the selection.
The outer callback at 0x0215096C waits for both panels, then advances
through stages 3, 1 and 5. The seven fixed GAME and card buffers are
released in order. With selector 8 and the adjacent halfword at
0x020B908C + 0xAE clear, the next tick returns one without a request.
With the halfword set, the callback requests indices 31 and 28.

The linked loader drops overlay 41, queries 31 and 47, rebuilds the
heap at the end of 31 and replaces overlays 1 and 8 with 31 and 28.
The test supplies the images, clears BSS and runs 0x0215F568. The
first tick leaves two 1,600-byte managers, two 420-byte contexts and
an eight-byte step buffer set to 2. Both contexts call 0x0214FCAC to
create four model pools each. The initializer
at 0x02168204 binds its own allocator and callback and loads three
[message layers](nscr.md#message-layers-on-field-return) from RPG2D.

The following tick calls 0x0216BB10 from 0x0215F4CC. It loads overlay 47
and writes 0x19A, 0x3E8000 and 0x1000 at field context offsets +0x50,
+0x54 and +0x58. The CID and paid collection survive through the call
to 0x0216B9D8. The [field replay](../../tools/check_field_reward.py) keeps
the same CPU and save RAM from selection. Before entering the menu, set
the story path to `data/car02.ws` and variables 0x272E and 0x2730 to
one. Remove the overlay 8 intercepts at the transition. In particular,
0x0215DD60 now falls inside a field routine.

The loader releases 47 and reads `car02.lzmes`. Its four-byte LZ
header specifies zero expanded bytes. The field has a four-byte
allocation and no message table. The loader expands `car02.lzws` to
29,120 bytes and enters the VM at zero. Slot 0 at 0x43F1 loads
`car01`, the three `sys_car01` layers and the radar. The map is in state 7 on return. Count ticks
from zero at the next field update.

| Tick | Observed action |
| --- | --- |
| 19 | The map advances to state 8. |
| 20 | Slot 3 at 0x47ED reads variable 48. Zero returns without a grant. A nonzero CID produces a second read. |
| 193 | For a nonzero CID, `Card_AddCopies(cid, 1)` sees the picture bit set with the old copy count. |

The replay presses A through KEYINPUT only when map state +0xC8 is
14 and the caption at +0x3DC is in mode 2. It checks system message
505, the inserted card name and [the reply from NPC 47](rpg_text.md#card-names-in-system-message-505).
After the return at 0x19 it checks the collection, the three variables
and the neighboring halfwords. It then walks to actor 5 and uses
the [field save prompt](save.md#card-exchange-and-directory-publication)
on the same machine. The test declines once and then confirms.
After a [normal load](save.md#restarting-car02-after-a-trade), the
same dispatcher reaches slot 3 again. Variable 48 is zero in all
four cases. Check the two exchange flags separately to distinguish
a completed grant from an empty offer list.

The replay supplies overlay images, cartridge reads, integer square
roots and signed division. The projection uses a 32-bit denominator.
VRAM bank setup and CPU transfers run in the linked code. The harness
skips 3D initialization, the matrix stack reset, 0x0215F3B8, cache
maintenance, audio and VBlank waits.

The [scene exit check](../../tools/check_reward_exit.py) uses a
separate overlay 31 instance. It copies variable 48 and
the paid collection from the prompt replay before loading `car02`.
Zero skips the grant and keeps flags 0x272E and 0x2730 set. Both
nonzero cases reach the [card display and grant](#reward-graphics-in-command-0x556).

After releasing the card banks, `car02` loads `data/npc47_bu01_R`
into slot 1 at 0x322E. The new controller replaces the slot pointer.
The old 88-byte block stays allocated. Sequence 3 succeeds at 0x3240,
skipping the fallback to sequence 0 at 0x3259. The test compares
42 sub OAM uploads for the two slides and supplies completion for
the intervening dialogue request (47, 10). The release at 0x3300
frees the portrait banks. The script clears variable 48 at 0x38C5
and the two flags at 0x38CD and 0x38D5. In `bad09`, the slot 0 card
controller survives the script return at 0x3557 and the unrelated
variable stays unchanged.

Each case requests field exit 10. The dispatcher calls slot 2 at
0x4CE0 in `bad09` or 0x47DC in `car02`. The two script buffers and
then the two VRAM managers are freed before the group sweep.
`Heap_FreeTransitionGroups` releases seven blocks with no reward,
eight with the slot 0 card, and nine with the slot 1 card and portrait.
Group 3 survives until the old heap is destroyed.

After the sweep, the Japanese selection gives the first copy of
0x2098 with flags 0x2B. The English selection gives the ninth copy
of 0x2044 with flags 0x23. The empty German list leaves the collection
intact. For each case the test transfers the collection and story to
the [save replay](../../tools/check_story_save.py) with a private
64 KiB cartridge image. It commits the initial and final states.
Restoring the old directory after the second write recovers the
original collection, variable 48 and both flags. Publishing the new
directory lets the retry path load the new collection while leaving
a story marker untouched. A normal load restores the new collection
and the script's final variables.

```sh
python tools/check_exchange_return.py build/eur build/eur/shift-ov031
python tools/check_reward_exit.py build/eur build/eur/shift-ov031
```

For each of 19 links the return check builds five collections, makes
four offers, cancels one selection and rejects one additional card.
It checks five menu exits, one disabled return and four field starts,
including an edited English case. It checks three grants, one empty
list, six captions, four walks, four declined saves and four confirmed
saves. The cartridge snapshots yield eight interrupted loads, four
retries and four normal loads. On the base, `shift-handoff`
and `shift-ov031`, each replay caught 15 changes to the rows, totals,
header tiles, input gate, cursor, submenu, requests, collection,
variable 48 and warning. The base, `shift-ov028` and `shift-ov031` checks each
rejected seven changes to the palette, maps, tiles, cached cells and
field parameters. Each also caught 12 altered values in the map,
script, exchange state and captions. The scene exit check adds eight
direct selections, seven stock prompts, one edited prompt, four
scene exits, 33 group releases and six commits per link. The base, `shift-ov031` and
`shift-handoff` checks each rejected five changes to panel and field
calls, 14 changes in the menu and fade and 11 earlier changes across
selection, bank releases, variable clearing and the group sweep.
The base, `shift` and `shift-ov031` checks each detected 21 corruptions
of collection or story RAM after the three kinds of load.

The return replay supplies the profile, story path, card tables and
inputs. It runs the cursor setup at 0x0215DA9C separately from the
list drawing routine. It skips card previews, submenu art, frame
graphics loads and sound playback. Only the separate scene exit
check transfers story and collection RAM before saving. The
[melonDS trade](save.md#trading-with-helio-in-melonds) checks the
offer through the field save with a prepared collection.

###### Exclude an extra trade reward

In [trade_rewards.c](../../src/ov008/trade_rewards.c), set
`TRADE_EXTRA_EXCLUDED_INDEX` to the **internal_id** from the card
properties export. Use 1 through 4305, or 0 to disable the filter.
The original table uses **CIDs**. Its loop reads exactly 74 words,
so appending a word would have no effect and replacing one could
allow a token. Leave all 74 in place.

For example, use 1222 for Adhesion Trap Hole (CID 0x15F8).
Run `ninja mod` and then
`python tools/check_reward_exit.py build/eur/mod --trade-draw skip-adhesion`.
The ARM test offers Solidarity with seed 1464, opens the English
prompt and presses A one frame before the touch release above.
With the original setting the first draw wins. With 1222 excluded,
`Trade_NextRandom` returns zero for that draw. The caller looks up
record zero, rejects its zero CID and draws 3344 (Naturia Barkion).
Only one copy of Solidarity is removed. The test passes the paid
collection and variable 48 to the story replay, checks the grant
and reloads the save.

Each call still advances the state at +0x6F0 exactly once. The
selection update ignores the return value. The confirmation code
takes the remainder of the 15-bit result modulo 4306. The filter
uses the same divisor and assumes the original record count.
In this example the mod link moves the 44-byte routine to the end
of overlay 8 text, where it takes 84 bytes. The retry loop itself
remains in the original object.

Add `--melonds path/to/melonDS.exe` to trade from a prepared field
save and check one payment, one allowed reward and persistence
across two boots. Timing changes the live draw. Only the ARM test
forces the first candidate. Restore 0, run `ninja sha1 mod`, then
repeat the ARM command with `--trade-draw original`.

##### DP prices and deductions

Run the [DP check](../../tools/check_story_dp.py) through the interpreter.
It includes the repeat reward, twelve synthetic boundary cases and both
branches at all nine payment sites.

```sh
python tools/check_rpg_paths.py build/eur --trace-story dae05 --trace-story bar01 --trace-story bik01 --trace-story bik02 --trace-story car01 --trace-story car02
```

**Static coverage.** In each of the 97 scripts locate the two stores
of the command and zero at VM data offsets 0 and 2. For 0x601 and
0x603 the wrapper begins 25 bytes before the first store. For 0x602
it starts at the store itself. Decode the [16-bit instructions](#loader-and-instruction-boundaries)
and count direct calls to each entry. There are 227 calls to 0x601,
none to 0x602 and nine to 0x603. Of the 227 additions, 190 add 30
or 50 to a computed value before the call. Another four use register
or memory values. The remaining 33 use literals, including fourteen
additions of 10 and nine negative amounts. Reachability in play remains open.

| Script | Price | Call to 0x603 | Call to 0x601 | Insufficient funds |
| --- | ---: | --- | --- | --- |
| `bar01` | 100 | 0x3ED8 | 0x3EF1 | 0x3F1D |
| `bar01` | 100 | 0x3FB7 | 0x3FD0 | 0x3FFC |
| `bar01` | 100 | 0x4096 | 0x40AF | 0x40E9 |
| `bar01` | 100 | 0x4197 | 0x41B0 | 0x4214 |
| `bar01` | 100 | 0x42D0 | 0x42EC | 0x436B |
| `bik01` | 50 | 0x38AD | 0x38C9 | 0x3E99 |
| `bik02` | 50 | 0x3895 | 0x38B1 | 0x3E81 |
| `car01` | 50 | 0x37F6 | 0x3812 | 0x3DE2 |
| `car02` | 50 | 0x3A1C | 0x3A38 | 0x4008 |

**Execution in Unicorn.** Start six bytes before each comparison call.
With a balance of zero or one DP below the price the profile stays unchanged.
`bar01` requests message 179 from speaker 22. The four other scripts
call 0x31DC and issue 0x550 from 0x1730 with slot 1. At the exact
price, one above it and the cap, the test checks requests 0xA01 (30)
and 0x980 (199) and supplies zero returns for both. It then runs the
deduction and stops at 0xA01 (45 in `bar01`, 90 elsewhere). In each
of 19 builds the test observed 27 payments and 18 refusals.

For a synchronized edit, [set the price in one place](#change-a-price-in-one-place).

**Manual operands.** In the [exported code.csv](#edit-script-operands-and-data)
for `bik01.lzws`, change the value of `mov ax, imm16` at 0x38A7 from
0x32 to 0x4B and at 0x38C3 from 0xFFCE to 0xFFB5. Leave BX at 0 and
0xFFFF respectively. The two pairs now encode 75 and −75. For any
positive 16-bit price P, the second low halfword is 65536 − P.
Changing only the comparison or only the deduction fails the check.

A separate round trip set the nine prices in table order to 125, 1,
255, 256, 65535, 75, 51, 32768 and 32767. The base, `shift-ov031`
and `shift-handoff` builds each received all 45 comparisons and 27
deductions from the rebuilt PAC. In `bik01` the test rejected a zero
price, an inconsistent comparison or deduction and a wrong upper
halfword on either operand. Restoring the CSVs reproduced all five
compressed scripts and the entire 194-member PAC.

##### Change a price in one place

To charge 75 DP for Lagoon Noula's reading, start from the original
[script export](#edit-script-operands-and-data) and [message export](rpg_text.md#edit-a-message).
Copy `RPG_SCRIPT_J/bik01.lzws/` with its parent directory into
`extract/eur_pac/offer/` and the seven `bik01_*.jsonl` files into
`extract/eur_pac/offer_text/`. Keep the original prices in those files.
Add `extract/eur_pac/offer/RPG_SCRIPT_J/bik01.lzws/price.csv` with
these two lines.

```csv
dp
75
```

```sh
python tools/configure.py eur --rpg-ws extract/eur_pac/offer --rpg-text extract/eur_pac/offer_text
ninja pac
python tools/check_story_prices.py build/eur --script bik01 --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_story_save_menu.py build/eur --script bik01 --rom build/eur/pac/yugioh2011_eur.nds
```

Change just the number and rerun `ninja pac`. Use a decimal integer
from 1 to 65535. To restore the original price, keep only the `dp`
header and run `ninja pac-sha1` with no other edits. Rerun configure
when adding or removing a table.

Each of `bik01`, `bik02`, `car01`, `car02` and `bar01` can have its
own table. All five hints in `bar01` use the same local message and
change together. The [writer](../../tools/rpg_price.py) checks the
speaker, message, original comparison and debit instructions at each
site. It replaces the price in each [localized quote](#prices-in-dialogue)
while keeping full-width digits and surrounding text. The empty
Korean hint stays empty. Conflicting price edits in `code.csv` or the
message text fail the build. Check line wrapping for longer amounts.

For the 75 DP example, only the compressed script and the seven
message bodies changed. The ARM checks exercise both profile settings
in seven languages, a 74 DP refusal, an exact payment and both menu
exits. The save replay starts with 100 DP, pays 75 and reads back
25 from a simulated cartridge. It supplies scene results and actor
data. In a separate replay, the five scripts used 125, 75, 1, 32768
and 65535 DP in the order `bar01`, `bik01`, `bik02`, `car01`, `car02`.

##### Verify the fortune payment in melonDS

On Windows, use the original link and the 75 DP PAC build from the
[price edit](#change-a-price-in-one-place). Each run starts with an
isolated English save and 100 DP at Lagoon Noula's counter in `bik01`.

```sh
python tools/check_melonds_offer.py C:/tools/melonDS.exe build/eur --transaction
python tools/check_melonds_offer.py C:/tools/melonDS.exe build/eur --rom build/eur/pac/yugioh2011_eur.nds --price 75 --transaction
```

| Price in the offer | After Back and a second visit | After buying a reading |
| --- | --- | --- |
| 50 DP | 100 DP | 50 DP |
| 75 DP | 100 DP | 25 DP |

The [test](../../tools/check_melonds_offer.py) selects Back, waits for
message 37 and the field radar, then talks to Lagoon again. It checks
the price and the unchanged balance before choosing the first row.
After the debit at 0x38C9, the script waits 90 ticks before hiding the
balance. The check requires two consecutive samples of the new amount
with the menu closed, followed by message 36. It stops before the
fortune animation. Saving and reloading the purchase is covered by
the separate ARM replay above.

Omit `--transaction` for the shorter quote and initial cursor check.

##### Edit the insufficient DP reply

Start with the [75 DP price](#change-a-price-in-one-place). In
`extract/eur_pac/offer_text/bik01_e.jsonl`, replace the record with
ID 43. Leave the offer at ID 35 unchanged in the export. The price
table updates the offer automatically. The refusal is separate text,
so keep its amount in sync if you change the price again.

```json
{"id": 43, "text": "You need 75 DP for a reading.\nCome back when you have enough!"}
```

With the same configuration, rebuild and compare the two prices
from a starting balance of 50 DP.

```sh
ninja pac
python tools/check_story_prices.py build/eur --script bik01 --balance 50
python tools/check_story_prices.py build/eur --script bik01 --balance 50 --rom build/eur/pac/yugioh2011_eur.nds
```

The ARM check starts at the price comparison in `bik01` (0x38A7).
The original price spends all 50 DP. At 75 DP, the script branches
to 0x3E99. Speaker 156 requests line 43 at 0x3EB0. The test supplies
scene results, checks the English caption and rejects writes to the
balance during the refusal. It prints the reply so you can also try
other wording. Use `--balance 74` and `--balance 75` with the edited
ROM to check the boundary. The first leaves 74 DP and the second
leaves zero.

```sh
python tools/check_melonds_offer.py C:/tools/melonDS.exe build/eur --transaction --balance 50
python tools/check_melonds_offer.py C:/tools/melonDS.exe build/eur --rom build/eur/pac/yugioh2011_eur.nds --price 75 --transaction --balance 50
```

The melonDS comparison expects the exact English edit above. Both
runs cancel once before requesting the reading. The 50 DP offer
shows zero and starts the reading. The 75 DP offer shows the edited
reply with 50 DP still visible. The test returns to the counter and
opens the same offer again to confirm the balance is still 50 DP.

Restore line 43 from the original export and leave only the `dp`
header in `price.csv`. Run `ninja pac-sha1` with no other edits.

##### Prices in dialogue

The offer comes from a localized message. Changing the two script
operands alone leaves the old price on screen. All five hints in
`bar01` share one message, so give them the same price to keep the
text accurate. Each of the other four scripts has its own table.

| Script | Speaker | Local message | Call to 0x1AFD | Call to 0x1C18 |
| --- | ---: | ---: | --- | --- |
| `bar01` | 22 | 178 | 0x3E92, 0x3F71, 0x4050, 0x414B, 0x4284 | 0x3EBB, 0x3F9A, 0x4079, 0x4174, 0x42AD |
| `bik01` | 156 | 35 | 0x3859 | 0x388A |
| `bik02` | 158 | 35 | 0x3841 | 0x3872 |
| `car01` | 152 | 55 | 0x37A2 | 0x37D3 |
| `car02` | 154 | 40 | 0x39C8 | 0x39F9 |

**Verify a manual edit.** Leave `price.csv` absent or header-only.
Export the [scripts](#edit-script-operands-and-data)
and [RPG messages](rpg_text.md#edit-a-message). Copy just the exported
`RPG_SCRIPT_J/bik01.lzws/` directory, keeping its parent name, into
`extract/eur_pac/offer/`. Put the seven `bik01_*.jsonl` files in
`extract/eur_pac/offer_text/`. Check the unedited files first.

```sh
python tools/configure.py eur --rpg-ws extract/eur_pac/offer --rpg-text extract/eur_pac/offer_text
ninja sha1 mod pac-sha1 shift-ov031
python tools/check_story_prices.py build/eur build/eur/shift-ov031
```

Apply the [75 DP edit](#dp-prices-and-deductions) in the copied
`code.csv`. In each JSONL file change just the amount in the `text`
field of ID 35. Use `７５` in Japanese and `75` in the other six files.
Keep the existing spacing before the unit. The replay reads the
overlay table from the `mod` ROM and the scripts and texts from the
ROM passed with `--rom`.

```sh
ninja pac
python tools/check_story_prices.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The [price check](../../tools/check_story_prices.py) expects a single
ungrouped decimal amount followed by optional spaces and `DP`. It
normalizes full-width characters for comparison and draws the original
encoded bytes. The base Korean `bar01` entry has an empty body. The
check counts it separately and checks the price if it is filled in.

In an isolated build only `bik01.lzws` and the seven text members
changed. The index PAC stayed identical. In separate replays of the
rebuilt archives the confirmed text differed by 70 pixels in Japanese,
61 in each Western language and 88 in Korean. Editing only the script,
only the text or every file except Spanish failed the price comparison.
Restore the CSV and all seven JSONL files and run `ninja pac-sha1`
again to reproduce the original ROM.

**Execution in Unicorn.** Start eleven bytes before each dialogue
call. The VM issues 0x882. The test checks the name, body and caption
pixels through confirmation. In `bar01` the next command is 0x888.
The other scripts first issue 0x554 (1, 3) and 0xA01 (20). The replay
supplies zero returns for those two requests. It runs 0x888, checks
0x600 (2) and verifies all eight arguments of 0x886 at IP 0x1C77.
The three system text IDs are 317, 350, 351 for the hints and 301,
371, 356 for the other offers.

The replay presses A on the first row and resumes the interpreter
at 0x02162BCC. The script reaches the comparison and follows the
same [payment checks](#dp-prices-and-deductions) as a direct entry.
Across seven languages, both settings of profile bit 20 at +0x54
and two balances, each link checks 252 captions (232 quoted prices
and 20 blank bodies), 126 payments at the exact price and 126 refusals
one DP short. After caption confirmation the interpreter returns
to the field loop at 0x0216C078. Preserve its stack across menu setup.

For another 126 choices, enter 27 bytes before each menu call with
sufficient funds. In all seven languages, two taps on the second
row return 1 and B returns 10. Both paths skip the price check and
reach 0x600 (3) without writing the profile. All 378 menus per link
use the [same input and pixel checks](#purchases-and-the-save-prompt)
as the save prompt. The base, mod and 17 shifted layouts pass.

**Last argument of 0x886.** The helper at 0x02176F74 tests bits
0x10, 0x20 and 0x40 in that order. The first matching bit selects
the word at 0x021BD064 + 0x24. The test at 0x0216993C checks whether
this word is nonzero before handling B.

| Argument | Store | Value | Effect of B |
| --- | --- | ---: | --- |
| 16 (save) | 0x02177030 | 1 | Cancel |
| 32 (offer) | 0x02177044 | 2 | Cancel |
| 64 (injected) | 0x02177054 | 0 | Stay in phase 4 |

For the last row only, replace 32 at VM data +0x20 with 64 just
before dispatch. In English and Korean at `bik01` 0x388A and `bar01`
0x3EBB, B produced no sound or result and A still confirmed. This
control ran on the base, `shift-ov031` and `shift-handoff` links.
The same three links rejected ten changes in memory each, including
changing the offer mode to 1 and doubling the space advance.
See [editing the offer labels](rpg_text.md#purchase-menu-labels).

##### Start fortune menus on Back

Set `FORTUNE_DEFAULT_BACK` to 1 in
[story_choice_input.c](../../src/ov031/story_choice_input.c). The four
fortune offers in `bik01`, `bik02`, `car01` and `car02` open with the
second row highlighted. A leaves without a payment. Up then A requests
the reading at the usual price. B still returns 10.

```sh
ninja mod
python tools/check_story_prices.py build/eur/mod --back-first
python tools/check_story_save_menu.py build/eur/mod --script bik01 --back-first --all-languages
python tools/check_melonds_offer.py C:/tools/melonDS.exe build/eur/mod --back-first --transaction
```

The ARM checks cover 378 choices across seven languages, including the
five hints in `bar01` that still start on the first row. The second test
buys a reading and checks the separate save prompt and reload in each
language with a simulated cartridge.

In melonDS, the English `bik01` check presses A on Back without moving
the cursor. It waits for the cancellation reply and the map, then
reopens the offer. Back must be highlighted again with all 100 DP
still visible. Up then A buys the 50 DP reading. The test requires
two consecutive samples of 50 DP with the menu closed and the payment
reply. It stops before the fortune animation. Omit `--transaction`
to check only the initial selection and movement to the first row.

To check the same cursor with too little money, keep the C edit and
prepare the [75 DP price](#change-a-price-in-one-place) and
[English refusal](#edit-the-insufficient-dp-reply). Use both data
edits together. The PAC build includes the modified overlay.

```sh
ninja pac
python tools/check_story_prices.py build/eur/mod --script bik01 --back-first --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_story_prices.py build/eur/mod --script bik01 --balance 50 --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_offer.py C:/tools/melonDS.exe build/eur/mod --back-first --transaction --rom build/eur/pac/yugioh2011_eur.nds --price 75 --balance 50
```

The ARM balance check starts after selection. The emulator checks
all three visits. A on Back keeps 50 DP. Up then A on the next visit
shows the edited refusal with 50 DP. The third visit must start on
Back with 50 DP and allow Up without another purchase.

Restore `FORTUNE_DEFAULT_BACK` to 0 and run `ninja sha1 mod`.
If you also edited the data, restore line 43 and leave only the `dp`
header in `price.csv` before running `ninja pac-sha1`. Restore your
previous configure options. Omit `--back-first` to test the original.

**Where the selection changes.** Command 0x886 resets the cursor at
0x021BCB24 + 0x69C before loading the labels. Both menu loaders enter
`StoryChoice_BeginInput` at 0x02176900 in phase 3. The edit checks the
localized title buffer because the direct string loader can leave old
IDs behind. It requires action 0, offer mode 2, two rows, speaker 0,
title 301 and [row IDs 371 and 356](rpg_text.md#purchase-menu-labels).
Any new menu with the same signature will also opt in. Only the cursor
changes. The action at menu + 0x20 and the result numbers stay intact.

[Command 0x887](../../src/ov031/story_choice.c) uses the same opener and
passes the low 16 bits of arguments 8 through 12 (zero-based) to the star
loader. The forwarding check intercepts the loader and update calls.
It does not check the rendered stars.

##### Purchases and the save prompt

In `bik01`, `bik02`, `car01` and `car02` the purchase returns to
the caller without saving. A separate action asks whether to save. The
[linked replay](../../tools/check_story_save_menu.py) runs each script
from its registered entry twice, first to buy and then to open that
prompt. In `bar01` it tests only the prompt.

```sh
python tools/check_story_save_menu.py build/eur build/eur/shift-ov031 build/eur/shift-handoff
python tools/check_story_save_menu.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

| Script | Target in slots 12 and 20 | Buy (AX) | Return from purchase | Save (AX) |
| --- | --- | ---: | --- | ---: |
| `bar01` | 0x608C | — | — | 4 |
| `bik01` | 0x49F7 | 5 | 0x3EF7 | 6 |
| `bik02` | 0x49ED | 5 | 0x3EDF | 6 |
| `car01` | 0x4933 | 4 | 0x3E40 | 5 |
| `car02` | 0x48EF | 4 | 0x4066 | 5 |

**Purchase.** Start with 100 DP, flag 0x27E0 clear and variable 13
zero. Overlay 31 copies the action argument into VM register AX.
For example, in `bik01`, 0x4A33 reads the flag and 0x4A3D jumps to
0x383E. Pressing A at 0x388A leads to the comparison at 0x38AD
and the deduction at 0x38C9. The next call requests a 90-tick wait.
The script reads variable 13 at 0x3957 and the flag again at 0x3E75.
It exits with 50 DP in memory and no cartridge transfers.

**Save.** In all five scripts, the call at 0x33B2 requests 0x886 with
arguments `0, 302, 350, 351, -1, -1, -1, 16`. Results 1 and 10
return at 0x33D9 without changing the story or the cartridge. Zero
takes the call at 0x33C1 to 0x1A1A. The first halfword store triggers
0x800 at IP 0x1A20. After the [story commit](save.md#story-actors-and-variable-1)
the script requests 0x980 (92) and 0x882 (`0xFFFF812C, 635, -1, 0, 0`).

**Coverage.** Static decoding with [rpg_ws.py](../../tools/rpg_ws.py)
found one direct call to the 0x800 wrapper in each of 97 scripts.
In 95 the call is at 0x33C1. In `debug_map_o` and `debug_bustup_test`
it is at 0x2FC6 and the wrapper starts at 0x19F6. This count does
not establish which actions are reachable in play.

**Menu input.** The [choice replay](../../tools/check_story_choice.py)
initializes the menu at 0x021BD064 and dispatches 0x886 at 0x02164A58.
The interpreter waits at IP 0x1C77. The field state at 0x021BCB24 + 0xC8
changes to 2. The count at +0x698 is two and the cursor at +0x69C
starts at zero. The menu copies system entries 0, 302, 350 and 351
from the selected language. The last three supply the heading and rows.

The replay runs the field update from 0x0216BEC4 up to 0x0216C094.
After ten delay ticks and phases 5 and 6, phase 4 accepts input.
It compares all 11,520 bytes of the 30 by 12 tile page at 0x06000400
with glyphs from the ROM fonts. For these plain labels the first
pixel column is `124 - 6 * (encoded_length // 2)`. The rows start at
y = 2, 18 and 34. Up and Down wrap the cursor and redraw three rows
of map entries per option. Distinct test entries expose which strip
the game copies.

| Input from the first row | Result | Script path |
| --- | ---: | --- |
| A | 0 | Commit the story, then test a normal load |
| Tap (16, 112), release, then tap (240, 136) | 1 | Select the second row, then confirm and exit |
| B | 10 | Cancel and exit |

Touches at x = 15 or 241, above or below the rows and in the gap
between them leave the menu open. At close, 0x02162BF4 stores the
result once at VM data + 0x104. The field state returns to 1 and
the linked interpreter resumes at 0x02162BCC.

By default the test runs in English. Use all seven languages with

```sh
python tools/check_story_save_menu.py build/eur --all-languages
```

The base, mod and 17 shifted layouts each passed 84 purchase menus
and 105 save prompts. The prompts led to 70 exits without saving and
35 saves with normal loads. In-memory changes to label loading, centering, highlighting,
cursor wrap, the left touch boundary, sound, cancel and the result
store each failed on the base, `shift-ov031` and `shift-handoff`.
See [editing the labels](rpg_text.md#save-prompt-labels). With the
[75 DP edit](#prices-in-dialogue) the reloaded balance in `bik01` was
25 on the base, `shift-ov028`, `shift-ov031` and `shift-handoff`.

The test supplies action IDs, scene returns and sampled key and
touch data. It intercepts the cursor resource loader and records
sound requests. The [cursor test](#purchase-menu-cursor) runs the
loader separately during a purchase.

#### Purchase menu cursor

The [cursor replay](../../tools/check_story_cursor.py) follows the
first `bar01` purchase menu, at 0x3EBB. For each of the seven languages
it chooses both rows and cancels with B. The script, label checks
and menu state machine are shared with the [price replay](#prices-in-dialogue).

**Verified resources.** The call from 0x021772EC to 0x02167008
passes `data/select_cursor29` at 0x0218772C with 0x2F80 and 0x100
on the stack. The loader requests NCER, NANR, NCGR and NCLR in
that order from `/RPG2D/`. The test checks both reads per member,
two waits and the three retained allocations. The owner at 0x021C9EAC
holds the cell and animation files at +0x30 and +0x34, their unpacked
banks at +8 and +0x14 and the animator at +0x0C.

The same stem exists in `MenuCommon.pac`. After decompression, NANR
and NCLR match between the archives. The NCER sizes are 198 bytes
in RPG2D and 162 in MenuCommon. The NCGR sizes are 4,144 and 5,168
bytes respectively. The replay compares 4,096 tile bytes at 0x06402F80
and 32 palette bytes at 0x05000300, including guards on both sides.

**Verified draw.** The call at 0x02176BB0 passes 10 or 14 to
0x0217742C. The cell origin is (19, 81) or (19, 113). The seven
objects have a local y of −4, giving screen y values 77 and 109.
The draw at 0x02167960 adds tile base 95 in 128-byte units and
palette bank 8, with priority zero. The game draws before advancing
the animator. Sequence 0 uses cell 0 for 18 draws, then cell 1
for 18, returning to cell 0 on draw 37.

Each tick calls 0x02167CC8 for the main engine. The test compares
the seven visible entries with [NCER](ncer.md) and [NANR](nanr.md)
and checks that every unused object is hidden. Entering phase 4
starts drawing on the next tick. Confirmation still draws the
selected row in phase 7. Cancellation sets row 10 and hides the
cursor immediately. Each of the 19 links passes 21 menus, 973
cursor draws and 1,302 OAM uploads. Eleven mutations per link
failed on the base, `shift-ov031` and `shift-handoff`, including
the other archive's cell file, a changed frame duration and writes
outside the tile and palette buffers.

**Edit and replay.** With extracted members and a fresh output
directory, run these commands from the repository root.

```sh
python tools/ncer.py export extract/eur_pac/Data_arc_pac/RPG2D/select_cursor29.lzncer build/eur/cursor/RPG2D/select_cursor29.lzncer.csv
python tools/nanr.py export extract/eur_pac/Data_arc_pac/RPG2D/select_cursor29.lznanr build/eur/cursor/RPG2D/select_cursor29.lznanr.csv
python tools/nclr.py export extract/eur_pac/Data_arc_pac/RPG2D/select_cursor29.lznclr build/eur/cursor/RPG2D/select_cursor29.lznclr.csv
python tools/ncgr.py export extract/eur_pac/Data_arc_pac/RPG2D/select_cursor29.lzncgr build/eur/cursor/RPG2D/select_cursor29.lzncgr.png
python tools/configure.py eur --animations build/eur/cursor --palettes build/eur/cursor --cells build/eur/cursor --tiles build/eur/cursor
ninja pac-sha1 shift-transitions
python tools/check_story_cursor.py build/eur build/eur/shift-ov031
```

These three edits change only the indicated members of `RPG2D.pac`.

| CSV | Edit | Observed result |
| --- | --- | --- |
| NCER | Set x of cell 0, object 0 from 167 to 166 | First object moves from x = 186 to 185. |
| NANR | Set sequence 0, frame 0 duration from 18 to 12 | Cell 1 starts on draw 13. Cell 0 returns on draw 31. |
| NCLR | Change bank 0, color 1 from (0, 18, 24) to (31, 18, 0) | The halfword at 0x05000302 changes from 0x6240 to 0x025F. |

```sh
ninja pac
python tools/check_story_cursor.py build/eur build/eur/shift-ov028 build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds
```

The four links each passed 847 draws and 1,176 OAM uploads with
the 30-tick loop. Restoring the original CSVs and running
`ninja pac-sha1` reproduced the ROM. Run `python tools/configure.py eur`
to return to the default configuration.

These cases use sampled input and the GX CPU copy path. They
intercept audio and interrupt waits and restore the heap between
independent menus. The next test keeps allocations live through
the change of scene.

#### Purchase menu exit

Run the [exit replay](../../tools/check_story_exit.py) with Unicorn.
It reads the script and graphics from the first link or from
`--rom`. Each link supplies its own code and overlay table.

```sh
python tools/check_story_exit.py build/eur build/eur/shift-ov031
```

**Map setup.** The slot 0 entry of `bar01` starts at 0x5CC0. Run the
command window at 0x5CC8 through the call at 0x5CEB. Command 0x80
loads four layers in slot 0. The test stops as the VM clears that
command and keeps the model and object records, buffers and layer
lists in memory across the purchase action.

**Declining the offer.** In `bar01`, enter the action at 0x3E24
with variable 3 set to 989 and flag 0x276D set. The call at 0x322E
loads `data/npc22_bu01_R` into slot 1 from `RPG2D_BU`. The two
0x552 calls at 0x3240 and 0x335C select sequences 0 and 3. Starting
at the menu alone misses the first load and leaves the second
selection without a cell bank.

The test checks the six dialogue requests for speaker 22 and
supplies immediate completion for each. It runs both 20-tick
portrait waits, the DP commands and the localized menu at 0x3EBB.
Tapping the second row or pressing B takes the branch through
0x3F37. At 0x3300 the script calls 0x551, which frees the portrait
cell and animation banks and leaves the 88-byte controller live.
The script clears variable 3, writes one to flag 0x276D and
returns at 0x4441. The VM stops with IP 0x4442.

**Portrait drawing.** The first sequence uses cell 0 with nine
objects. On exit, sequence 3 uses cell 3 with thirteen. Both are
single-frame loops. The replay compares 21 draws per slide, including
the dispatch frame. During the menu, the call at 0x0216C088 draws
the portrait while the cursor uses the other engine. The replay
transfers the queued objects with 0x02167CC8 and argument one. It
compares all 1,024 bytes at 0x07000400 and checks the manager reset.

At 0x02174034 the slot 1 X offset at 0x021C99D4 starts at 272.
The draw uses the previous position. Four calls to 0x02173FAC each
move it by at most eight pixels toward zero or back to 272.
The cell renderer at 0x02167960 adds the NCER offsets to a clamped
origin. At the outer edge, 128 + 272 becomes 384 before adding
the object's X. The Y origin is 96. Slot 1 adds 0x1C0 to tile
indices and one to palette banks. The object priority is three.
The check also compares tile data at 0x0660E000 and the extended
palette at 0x068A0200.

**Leaving the field.** The replay then supplies a separate exit
request. The mode 9 button at 0x0217D740 draws the first two
objects of `menu_button_jp` on the main engine. It starts 40 pixels
below its final position and moves up four pixels after each draw.
From the next call it accepts X or a sampled tap with x > 224
and y > 160. The test checks both edges, the input block at
`0x021BCB24 + 0x77C` and the sound requests. For modes 10–12 it
calls the three request handlers directly.

| Step | Live resources and releases |
| --- | --- |
| Field delay | 0x0215F49C changes step 3 to 5 when the counter goes from 0 to −1 on call 21. Mode 9 then waits for 30 updates of the sound timer. |
| Field cleanup | The map sweep frees the layer nodes in order 1, 3, 2 and releases all 20 map blocks including those nodes. 0x0216C1C0 calls 0x0216AB44, runs script slot 2 at 0x5FC3 and releases the script. The DP plate and button lose both banks. Two calls to 0x0217736C check the star banks at offsets 0x1C and 0x20 of 0x021C9EAC. Only the first can free them. |
| Pending transition | 0x0215F398 frees the two 1,600-byte managers. The 4,096-byte menu map, cursor banks at offsets 0x30 and 0x34 and cursor controller at 0x0C remain allocated. |
| Overlay change | `Heap_FreeTransitionGroups` releases the map, the cursor and the remaining group 0 controllers, including the portrait controller. The four group 3 model arrays survive until the old heap is destroyed. |

Mode 9 requests indices 7 and 18, which load overlay IDs 1 and
18. Modes 10–12 request 31 and 28 with different callbacks. The
test runs the heap change and checks the order of the file calls,
the new heap boundary and the installed callback. It intercepts
overlay I/O, overlay 41 callback changes and audio output.

**Editing the portrait.** Follow the [cursor export steps](#purchase-menu-cursor)
using `RPG2D_BU/npc22_bu01_r` for the cell, animation and palette
CSVs. In a separate copy of the ROM, repacking all three edits together
gave the following results in the linked code.

| File | Edit | Observed result |
| --- | --- | --- |
| [NCER](ncer.md) | Move cell 0 object 0 from (64, 0) to (60, 2) | At rest, (192, 96) became (188, 98) in sub OAM. |
| [NANR](nanr.md) | Change sequence 3 frame 0 from cell 3 to cell 5 | The first four tile indices changed from 612, 620, 622, 626 to 627, 635, 637, 641. |
| [NCLR](nclr.md) | Set bank 0 color 1 to (25, 4, 19) | The halfword at 0x068A0202 changed from zero to 0x4C99. |

Cells 1 and 3 have identical object attributes, so swapping those two
does not distinguish the animations here. The edited copy passed
with `--rom` on the base, `shift-ov028`, `shift-ov031` and
`shift-handoff`. Restoring the three CSVs reproduced the original ROM.

**Editing the button.** Use the [cursor export steps](#purchase-menu-cursor)
with `menu_button_jp.lzncer` and `menu_button_jp.lznclr` in
`RPG2D`. In a repacked copy, moving cell 0 object 0 from (95, 63)
to (92, 60) moved its final OAM position from (223, 159) to
(220, 156). Changing bank 0 color 3 from (7, 6, 6) to (12, 17, 31)
changed the halfword at 0x05000286 from 0x18C7 to 0x7E2C. The hit
test still uses the original constants. The edited copy passed
with `--rom` on the base, `shift-ov028`, `shift-ov031` and
`shift-handoff`. Restoring the two CSVs reproduced the original ROM.

Each of the 19 links passes seven menus in seven languages, 732
sub OAM uploads, four timed exits and seven transitions with 102
group releases. The base, `shift-ov031` and `shift-handoff` checks
each rejected 29 instruction changes, including a different X clamp,
a missing draw, a skipped manager reset and a shorter slot sweep.

**Open.** The replay enters selected map and purchase commands
separately. It checks resident map layers and uses CPU copies for
OAM. The full actor setup, DMA, screen composition, overlay entry
after the callback change and the edited menu in play still need
verification.

#### Gate models in crs01

Call 0x6A82 reads flag 0x2898. The clear case calls 0x10A from
0x6A8C and the set case from 0x6C2C. Both issue command 5 at IP
0x110. Its handler at 0x02162C50 extracts the [profile language](save.md#profile)
from bits 8–10 of `gSaveProfile + 0x2438`. The script chooses gate A
or B respectively, then loads slot 3 through command 0x80. The
original three map slots stay live.

| Language | Gate A call | Gate B call | File suffix |
| ---: | --- | --- | --- |
| 0 | 0x6B04 | 0x6CA4 | JP |
| 1 | 0x6B2D | 0x6CCD | EN |
| 2 | 0x6B56 | 0x6CF6 | GE |
| 3 | 0x6B7F | 0x6D1F | FR |
| 4 | 0x6BA8 | 0x6D48 | IT |
| 5 | 0x6BD1 | 0x6D70 | SP |
| 6 | 0x6BFA | 0x6D98 | KR |
| 7 | 0x6C23 | 0x6DC0 | EN, separate fallback strings |

**Verified in the linked VM.** Fourteen loads complete. The other
two request `crs01_gate_A_KR.LZnsbmd` and `crs01_gate_B_KR.LZnsbmd`.
Both stop at the null path before decompression. These are additional
to the eight missing paths in the first-load test. The PAC has the
two models under `KO`. To test them, edit the replacement column of
[paths.csv](#edit-resource-paths) at 0x2C9C and 0x2D7C, changing only
`_KR.nsbmd` to `_KO.nsbmd`. Only data bytes 0x2CAF and 0x2D8F change.

With both path edits and either signed edit in `dae05`, all 16 gate
loads and 16 region cases passed on the base, `mod`, `shift`,
`shift-ov028`, `shift-ov031` and `shift-handoff` links. Restoring
the CSVs reproduced both scripts, the PAC and the ROM byte for byte.
The unedited cases passed on all 19 links. These are controlled
inputs. Whether language 6 reaches this path in European gameplay
and how the gates appear on screen remain open.

#### Map layer commands

After each successful gate load, calls 0x6DCB, 0x6DD3 and 0x6DDB
issue 0x84 for layers 1, 2 and 3 of slot zero. At 0x0217152C the
game looks up the object at slot +4 + 4 × layer. At 0x02172E90
it writes 1 at object +0x2A0 and clears +0x2A4. The test compares
all live records after each call and stops at the read of variable
0 from 0x6DE0. The visual effect of these two fields remains open.

Separate dispatcher calls use the initial scene before the gate
load. They check the neighboring handlers independently of the script.

| Command | Verified changes |
| --- | --- |
| 0x82 | 0x02172E48 applies a Y rotation to the main object and first auxiliary object. Overlay 28 indexes the sine and cosine table with bits 4–15 of the angle. Inputs 0xABCD400F and 0xC000 give opposite quarter turns in the 3×3 matrices at object +0x30. |
| 0x83 | 0x02172EB0 writes three position words at +0x18 through +0x20 of the same two objects. The other two layers of slot zero remain unchanged. |
| 0x85 | 0x02162DF4 copies two words to story state +0x790 and +0x794. Their consumers remain open. |

#### Editing map layers

In a copy of the [script export](#edit-resource-paths), combine the
`crs01` and `pop01` path replacements from the [label example](#edit-script-labels)
with these six rows. They use known resources to exercise the loader.
The intended assets for the missing names remain unknown.

| Script | Offset in data.bin | Replacement in paths.csv |
| --- | --- | --- |
| `duel02a` | 0x2216 | `data/crs01.nsbmd` |
| `duel02a` | 0x222A | `data/sys_crs01_wa.nsbmd` |
| `duel02a` | 0x2244 | `data/sys_crs01_fl.nsbmd` |
| `duel02a` | 0x225E | `data/sys_crs01_lk.nsbmd` |
| `lan04` | 0x2238 | `data/sys_crs01_wa.nsbmd` |
| `lan04` | 0x2268 | `data/sys_crs01_lk.nsbmd` |

```sh
ninja pac
python tools/check_rpg_paths.py build/eur build/eur/shift-ov028 build/eur/shift-ov031 build/eur/shift-handoff build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --trace-story crs01 --trace-story pop01 --trace-story duel02a --trace-story lan04
```

Only the four scripts changed, with identical bytecode. Each link
loaded 16 models and one animation and released four slots. Clearing
all eight replacements and running `ninja pac-sha1` reproduced BYYP.

### Redirecting slot zero

In an exported copy, change only the value at each row below to the
target already used by slot 2. Run `ninja pac`, then repeat the replay
with `--rom build/eur/pac/yugioh2011_eur.nds`.

| Script | Row offset | Original | Replacement |
| --- | --- | --- | --- |
| `crs01` | 0x87AB | 0x6A00 | 0x847C |
| `s_0010` | 0x83A5 | 0x8261 | 0x82A4 |

Only these two members changed. With the base and `mod` code, the new
offset appeared at 0x021BCB78. The same table moved to 0x021BCC58 in
`shift-ov031` and 0x021BCD18 in `shift-handoff`. Slot 1 retained the
original offset in each case. Restoring both values and running
`ninja pac-sha1` reproduced BYYP.

To check the effect on execution, repeat the trace against the edited ROM.

```sh
python tools/check_rpg_paths.py build/eur build/eur/shift-ov031 build/eur/shift-handoff build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --trace-story crs01 --trace-story s_0010
```

In both scripts, case 5 now starts with opcode 0x33 and stops on command
1 at IP 0x0019. Previously it started with 0x51 and issued command 3 at
IP 0x00DD. Case 3 still enters the original slot 2 target. For a second
test, also set the slot 2 operand at 0x87C6 in `crs01` to 0x6A00 and
0x83C0 in `s_0010` to 0x8261. Rebuild and repeat the trace. Case 3 now
issues command 3 at IP 0x00DD. Slots 1 and 3 keep their original targets
in both tests. Restore all four values and run `ninja pac-sha1`.

## Change a story race

To change the course Toru offers at the Crash Town gate, start with
[a fresh export](#edit-script-operands-and-data) and a clean `ninja pac-sha1`.
Open `RPG_SCRIPT_J/crs01.lzws/race_courses.csv`. Change only **course**
from 1 to 2.

```csv
call,record,original,course
0x4bd5,0x24f6,1,2
```

The selector uses the [road table numbers](race.md#edit-a-road), 1–6.
Keep each row once. The first two columns identify the call in `code.csv`
and its record in `data.bin`. The latter excludes the prefix before the
data section. The builder checks the command wrapper and literal arguments,
rejects changed references and conflicting binary edits, and writes the
zero-based course to the first word. The other three words stay independent.
For older exports, add the table from a fresh export of the same script
and rerun configure with the same options.

```sh
ninja mod pac
python tools/check_story_race.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --course-rom build/eur/pac/yugioh2011_eur.nds
```

The checks require exactly this edit in NitroFS. Restore **course** to 1
and run `ninja pac-sha1`. Rebuilding cannot undo changes to a player save.

**Verified in BYYP.** Six scripts contain seven direct calls to
[command 0xA82](#commands-0xa81-and-0xa82). These are the original values.

| Script | Call offsets | Course |
| --- | --- | --- |
| `crs01` | 0x4BD5 | 1 |
| `lan01` | 0x3921, 0x3A19 | 4 |
| `lan03` | 0x47BB | 5 |
| `pss01` | 0x460A | 2 |
| `s_0010` | 0x7B52 | 2 |
| `tow04` | 0x454D | 3 |

The [ARM replay](../../tools/check_story_race.py) starts at the shared
entry for slots 12 and 20 with actor 8. It supplies the three responses
to menu 0x886 and acknowledges presentation commands. Only Yes reaches
0xA82. The script sets flags 0x2788, 0x2737 and 0x2836. The handler
selects course 2 instead of 1, retains `data/crs01.ws` as the return
path and preserves the other race parameters. The corresponding table
entry at +0x2AC changes from 0 to 1. To keep the original course and
[use the player's equipment](race.md#keep-the-players-equipment-in-torus-race),
change the value written to 0x2737 at 0x4BBD instead.

In [melonDS](race.md#drive-the-opening-straight), the same interaction
switches from a dirt road to a paved road with a different minimap.
The other six call sites have static coverage. Check the starting
position, race rules and return scene before using another combination.

## Change a story time limit

Toru's first race normally allows three minutes. To make it last seven
seconds, start from the [clean script export](#edit-script-operands-and-data).
Keep the original course and edit just **seconds** in
`RPG_SCRIPT_J/crs01.lzws/race_limits.csv`.

```csv
call,record,original,seconds
0x4bd5,0x24f6,180,7
```

```sh
ninja mod pac
python tools/check_story_race.py build/eur/mod --limit-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --limit-rom build/eur/pac/yugioh2011_eur.nds
```

The checks require exactly this edit in NitroFS. Restore **seconds** to
180 and run `ninja pac-sha1`. For an older export, copy the new table
from a clean export of the same script and rerun configure with the same
options. An absent table preserves the existing workflow.

**Supported rows.** Use whole seconds from 1 to 3599. Keep each original
row once. The [editor](../../tools/rpg_ws.py) identifies five direct calls
in four scripts, all originally set to 180 seconds. These are `crs01`,
both calls in `lan01`, `s_0010` and `tow04`. The table addresses the
same [records as the course selector](#change-a-story-race). It changes
only the fourth little-endian word. In this example the byte at offset
0x2502 in the uncompressed data changes from 0xB4 to 7.

The two middle words must be zero for this edit. The effective course
must be 1–4, including any change in `race_courses.csv`. Overlay 29 at
0x021666A0 overrides the mode for courses 5 and 6. This excludes `lan03`
(course 5). To change which objects appear in that race, set the
[object pattern in C](race.md#choose-the-course-5-object-pattern)
and keep the original limit. The `pss01` record requests mode 3. Their course selectors
remain available. A conflicting change to the same word in `data.bin`
also fails the build.

**Verified in linked ARM code.** The [check](../../tools/check_story_race.py)
takes the settings produced by [command 0xA82](#commands-0xa81-and-0xa82)
after accepting Toru's offer. No and Cancel skip the request. The test
supplies the menu replies, carries the settings into a separate overlay 29
instance and supplies the story flag. It intercepts the system clock
and two frame callbacks. It sets up a race context in memory and runs
the equipment, [driver initialization and life gauge](race.md#change-starting-life-on-course-1)
code before checking the clock.

* 0x0216A43C copies 0x2B4 bytes to the race settings at 0x02180180.
  The limit at +0x18 is 94,262 elapsed units for 180 seconds and 3,670
  for seven seconds. The check reads all eight digit and separator
  indices written by 0x02166AC0.
* During state 3, 0x02166834 subtracts the start and paused time from
  the system tick count and divides by 1,000. One system tick before
  the threshold the rider is still racing. At the threshold or one
  elapsed unit later, 0x02167E14 clamps elapsed time to the limit,
  sets result 61 and marks the rider. The caller advances to state 4.
* With `--limit-rom`, the first link also tests the display and these
  three boundaries for every supported duration by varying the copied
  limit in RAM. Zero converts to four units. At 3,600 seconds the clock
  saturates at 1,885,162 units, short of the required 1,885,167.

**Verified in melonDS.** The [isolated gate save](race.md#drive-the-opening-straight)
starts the same dirt course twice. The original shows `03:00:00` and
continues past eight seconds. The edited race shows `00:07:00`, stops
at that reading and displays the timeout message. The check requires
Toru's loss dialogue (line 104) before advancing to the next day. The
next scene alone cannot distinguish the two outcomes. This run covers
one timeout. [Moving the finish to the first straight](race.md#finish-on-the-opening-straight)
reaches the victory branch. The [victory write](#save-a-victory-variable)
checks both outcomes through Save and Continue. Other events remain open.

## Limit Toru's race in C

The [CSV edit](#change-a-story-time-limit) changes a script record. To
change how the game interprets a request, keep the scripts untouched.
Run `ninja sha1`, then replace the assignment to `seconds` in
[`StoryCmd_PrepareRace`](../../src/ov031/story_commands.c) with this block.

```c
    seconds = Bytes_ReadLE32(record + 12);
    if (settings->course == 1 && settings->mode == 0 && seconds == 180
        && name != NULL && strcmp(name, "data/crs01.ws") == 0) {
        seconds = 7;
    }
```

```sh
ninja mod
python tools/check_story_race_limit.py build/eur build/eur/mod --melonds C:/tools/melonDS.exe
```

Omit `--melonds` to run only the ARM checks. The [comparison](../../tools/check_story_race_limit.py)
requires identical NitroFS contents. It reads all seven direct requests
from the scripts and compares the entire 0x2B4-byte settings block for
each one. Only the eight-byte limit field at +0x18 may change for Toru.
The six extra controls change one input at a time. They cover a different
return path, a null name, course 2, mode 3 and limits of 179 and 181.
A new script that matches all four conditions will also get seven seconds.

The ARM replay supplies the menu choices and the system clock. It
checks both sides of expiry in overlay 29. In melonDS, the unmodified
race still runs after eight seconds. The edited one ends at seven
seconds with the timeout message, loss dialogue and next day.
Remove the added `if` block and run `ninja sha1 mod` to restore both builds.

## Commands 0xA81 and 0xA82

**Verified.** All 97 scripts contain one pair of 16-bit stores per
command. The first writes the command number at `dataOffset & 15`
relative to the aligned data base. The next writes zero two bytes later.
In `bad01.lzws` the first stores occur at code offsets 0x204E and 0x2075.
At 0x02162B90 overlay 31 passes the first data word and the address
of the following word to 0x02165678. Both handlers resolve two argument
offsets with [StoryVm_ResolveData](../../src/ov031/story_vm.c) at
0x0215F744. Zero gives a null pointer. Other offsets use the data base
at [gStoryVmBase](../../include/ov031/story_vm.h) +0x28, before the
loader adds the low four bits. The halfword reader at 0x0215F760
reads data even at offset zero. The [byte fetch](../../src/ov031/story_fetch.c)
uses the code base at +0x2C and advances the 16-bit cursor at +0x48.
The [unaligned halfword helpers](../../src/ov031/story_halfword.c)
read and write little-endian values through absolute pointers.
The data and instruction halfword readers still use original objects.

The [linked test](../../tools/check_byte_readers.py) enters the dispatcher
directly. The following results use controlled arguments.

* **0xA81** calls `StoryCmd_PrepareDuel` at 0x02164FEC, then [Story_PrepareDuel](../../src/main/story_duel.c)
  at 0x02016D68. It copies the second argument to `gStorySave` +4 and
  passes the profile language to `Card_LoadAll` and `GameText_Load`.
  The latter ignores its argument. The replay checks both calls for all
  eight values of the three-bit field. The routine makes 30 halfword
  reads through the end of the participant loop. The first record supplies the mode
  at +0x18 and the low byte of +0x26 at `gDuelSetup` +0x458. The low
  bits of the four halfwords at +0x1E through +0x24 replace bits 9–12
  in `gDuelSetup.storyOptions` at 0x020B8F24. The replay checks all 16
  combinations and preservation of the other bits. Four participant IDs
  default to the halfwords starting at +2. Slot 2 uses the story value
  unless the byte at +0x458 is 7.
  Slot 3 uses it for 2 or 6. The story value comes from +0x54 for mode
  3 and +0x36 otherwise. Slots start at zero. At 0x02016EAE and
  0x02016ECE, two loops widen the final five halfwords without sign
  extension. The two values at record +0x32 go to `gGameState` +0x14CC
  and the three at +0x36 go to +0x14D4. The last word ends immediately
  before the [display transfer queue](../shift.md#frame-queue-processing).
* **0xA82** calls `StoryCmd_PrepareRace` at 0x02165044. Its second argument can be null to keep
  the previous name. The first word plus one, truncated to 16 bits,
  selects an entry at 0x02180AD8. The [word reader](../code_progress.md#little-endian-readers)
  fetches +4, +12 and +8 in order. The first and last results go to
  0x020B6D90 +4 and +0x78. The middle result is multiplied by 1000
  and incremented by 9 with 32-bit wraparound, then multiplied by
  0x82EA and divided by 0xFA00 for the [time limit](#change-a-story-time-limit)
  at +0x18.

### Activity requests after 0xA82

[Commands 0xA83–0xA8D](../../src/ov031/story_commands.c) suspend the
script with status 2 and set the activity request at 0x021BCA0C to 1.
The selector skips mode 9. The [linked ARM test](../../tools/check_byte_readers.py)
enters the dispatcher with and without a name and checks the selector,
the previous path, variable 1 and the full actor snapshot.

| Commands | Modes | Additional behavior |
| --- | --- | --- |
| 0xA83–0xA85, 0xA87–0xA88 | 2–4, 6–7 | [Capture 20 actors](save.md#story-actors-and-variable-1) with restore mode 2 in RAM. |
| 0xA86 | 5 | Clear the halfword at `gGameState` +0x12AA. |
| 0xA89 | 8 | [Open the trade menu](#opening-the-trade-menu). |
| 0xA8A–0xA8C | 10–12 | Ignore both arguments and retain the path. Mode 11 starts the [credits](#credits-and-the-return-to-the-title). |
| 0xA8D | 13 | Pass the record and optional path to the mode setter. |

### Deck selection in 0xA81

**Verified with controlled inputs.** Four cases stop at flag query
0x29D0 to inspect the slots. Five more continue through the calls to
`GameText_Free` and `Card_FreeAll` with mode 1 and all flag queries
returning zero. The halfword at record +0x14 supplies the timer display
flag at `gDuelSetup` +0xB4. The test alternates 1 and 0 independently
of the slot count. Setup +0xB8 receives 144000 ticks (40 minutes).
The [timer draw in overlay 3](../shift.md#duel-timer-sprites) reads
both fields. The selector from record +0x1A gives profile mode 1 for
4 and 5, and mode 0 for 3 and 6.

The initial values at `gDuelSetup` +0xE8 serve as deck indices on
this path. A zero at +0xBC gives two slots. Kinds 2 and 7 copy slot
1 to slot 3 and force four slots. For each slot the code maps indices
2 through 300 to participant IDs at +0xD8 using
`DeckList_GetParticipantId`. The table shows the calls observed with
the final loaders intercepted.

| Tested indices | Calls |
| --- | --- |
| 0, 1 | [`DuelSetup_SetPlayer`](../code_progress.md#player-slots) at 0x020185DC with the slot. The duel mode selects the saved deck. |
| 2, 21 | [`DuelSetup_SetOpponentFromRow`](../code_progress.md#partner-and-opponent-slots) at 0x020189B8 with the slot, participant and original deck index |
| 22, 91, 173, 174, 300 | `DuelSetup_SetOpponent` at 0x02018BD8 maps the participant back to a deck index for `DuelSetup_SetOpponentFromRow`. Index 300 maps to participant 227 and back to index 93. |
| 301 | Neither loader runs for this slot. |

With four slots the loop copies the profile name at +0x2448 to setup
+0x316 on each pass. It packs slots 1 and 3 into the high and low
halves of a word. [The pair lookup](../code_progress.md#post-duel-modes-and-deck-pairs)
uses only the low half. Decks 173 and 174 select text 4763 and deck
91 selects 4756. The result goes to setup +0x350, with an empty
string on a miss. Setup +0x314 and +0x315 receive bits 27–29 of
profile +0x243C and bits 8–10 of +0x2438, respectively.

In separate base RAM tests, lowering the direct deck limit to 20
changed the calls for index 21. Shifting the first language field
one extra bit failed the name check. Changing the mode 5 result for
flag 0x2735 to 7 and shortening the pair scan to 48 also failed.

**Two story encounters.** The [deck redirect check](cards.md#change-narumis-opening-hand)
executes both of these paths in the linked VM. In `car01`, command 0x900
sets variable 3, then 0x280 requests `data/duel01.ws`. The normal
presentation and its shortcut both jump to the 0xA81 wrapper at
0x203C. The record and return path offsets
include the eight-byte prefix before the data in `duel01`. Both records select mode 0, player slot 0 and
two participants. The return script is `data/car01.ws`.

| car01 write / request | Variable 3 | Record / return path | Row / participant |
| --- | --- | --- | --- |
| 0x4142 / 0x414B | 760 | 0x2A04 / 0x42BC | 22 / 31 |
| 0x42E1 / 0x42EA | 770 | 0x2A40 / 0x42CA | 23 / 1031 |

### Change the opponent after Richard's invitation

To keep Richard's greeting but face Globe and his deck, edit event
780 in `duel01`. Use a fresh directory. Save your configure options
and preserve any unrelated options when configuring the example.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/duel01.lzws ../bike-test/RPG_SCRIPT_J/duel01.lzws
```

In `../bike-test/RPG_SCRIPT_J/duel01.lzws/bik01_duels.csv`, replace
`780,Richard,memory` with `780,Globe,memory`. Leave the other two rows as exported.

```csv
event,opponent,after_win
780,Globe,memory
790,Globe,memory
800,Lagoon Noula,memory
```

```sh
python tools/configure.py eur --rpg-ws ../bike-test
ninja mod pac
python tools/check_bik01_duels.py build/eur/mod build/eur/pac/yugioh2011_eur.nds
```

Keep each event exactly once. Any row accepts `Richard`, `Globe` or
`Lagoon Noula`. The table is independent of the [West and Nico
table](#change-the-opponent-after-wests-invitation). Older exports
without this file still build. To undo the example, restore
`780,Richard,memory`, run `ninja mod sha1 pac-sha1` with any temporary C
changes reverted, then restore your configure options.

| Event | Original invitation in bik01 | Record / return path in duel01 | Original opponent row and deck | Memory selector |
| --- | --- | --- | --- | --- |
| 780 | Actor 3, speaker 108, line 1 | 0x2A7C / 0x42D8 | 47 Richard, Richard's Gishki | 12 |
| 790 | Actor 4, speaker 32, line 20 | 0x2AB8 / 0x42E6 | 27 Globe, Growing Up! | 13 |
| 800 | Actor 5, speaker 156, line 30 | 0x2AF4 / 0x42F4 | 28 Lagoon Noula, Arcana Presence | 14 |

**Why the event stays the same.** Richard's Duel action writes 780
to variable 3 at 0x3FCB and requests `data/duel01.ws` at 0x3FD4.
The event selects a scene and a return branch in addition to the duel
record. Editing just the opponent halfword at `data.bin` offset 0x2A78
preserves the event, return path to `data/bik01.ws`, turn option 2 and
memory selector. A [deck filename edit](cards.md#deck-filename-index)
would also affect other uses of that deck row.

**Linked ARM check.** The [test](../../tools/check_bik01_duels.py)
compares all NitroFS files, supplies menu answers and acknowledges
presentation commands. It exercises cancellation, both intro shortcuts
and the full intro. It checks the opponent, loaded deck and opening
hand with the player first and seed 0x12345678. Richard's original
first five CIDs are 9389, 9182, 9182, 9182 and 5908. After the edit
they match Globe's 7399, 6509, 6508, 6508 and 5432. Events 790 and
800 retain their original setups and hands. Their menus require
flag 0x27E0 in this check. All nine invitation and opponent pairs
also reached the opening in separate ARM tests.

**Windows melonDS 1.1.** Choose **Duel** with Richard on both ROMs.
To reproduce the entrance test, [extend actor 3's range](#reach-one-actor-from-farther-away)
before building both. Use the same disposable English save with a
valid player deck. The test used [the shop fixture](../../tools/check_melonds_shop.py)
with the original player deck, 100 DP, `data/bik01.ws` in place of
`data/car01.ws` and only `((0, 0x58),)` for the story variables.
From Continue and Story, press A without walking, select Duel and
confirm Richard's invitation. The opponent panel changed from Richard
(840) to Globe (1310) with the deck names above. This comparison
stopped at the panel. It did not play through the result or prizes.

### Return to the bike shop after a win

Set `after_win` to `shop` to skip the Memory Mini Game for a single
invitation. Use `memory` to keep its original board. A loss or draw
already returns to the shop. This option leaves the six prize IDs
and the separate duel record rewards alone.

Start with the [duel01 export](#change-the-opponent-after-richards-invitation)
in a fresh directory. Set `../bike-test/RPG_SCRIPT_J/duel01.lzws/bik01_duels.csv`
to the following rows to return directly after beating Richard.

```csv
event,opponent,after_win
780,Richard,shop
790,Globe,memory
800,Lagoon Noula,memory
```

```sh
python tools/configure.py eur --rpg-ws ../bike-test
ninja pac
python tools/check_bik01_return.py build/eur build/eur/pac/yugioh2011_eur.nds
```

Restore `780,Richard,memory`, run `ninja pac-sha1` and restore your
configure options. An existing two-column `event,opponent` table
continues to change opponents only. To add the third column, supply
a route on every row. The three-column form requires the original
selectors in the template and in `data.bin`. It rejects `memory`
when the first prize ID is 0xFFFF. Templates with nonstandard
selectors or disabled boards export only the two original columns.

**What changes.** The example changes only the halfword at `data.bin`
offset 0x2AA2 from 12 to 0. [Story_PrepareDuel](../../src/main/story_duel.c)
reads it from record +0x2E. [Game_RequestPostDuelTransition](../../src/main/game_startup.c)
stores the result in variable 4 before choosing the next overlays.
A win with selector 12 and a valid key requests overlays 7 and 42.
The direct route requests 31 and 28. Selectors stay with the
invitation even if the opponent changes.

| Event | Selector offset | Original value | Speaker | Win | Loss | Draw |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| 780 | 0x2AA2 | 12 | Richard (108) | 2 | 3 | 4 |
| 790 | 0x2ADE | 13 | Globe (32) | 21 | 22 | 23 |
| 800 | 0x2B1A | 14 | Lagoon Noula (156) | 31 | 32 | 33 |

**Linked ARM check.** The [test](../../tools/check_bik01_return.py)
compares all NitroFS files. It forces the three outcomes by emptying
one or both decks before the draw, skips presentation and replay
prompts, and resumes at the exit decision for a requested memory game.
It checks both routes for Richard and the original routes for Globe
and Lagoon Noula on the edited ROM. In `bik01`, slot 3 at 0x48D8
checks the event in variable 3 and flag 0x2728, clears both and reads
the result. The table lists the message IDs passed to command 0x882.

**Windows melonDS 1.1.** With a disposable save, beat Richard and
decline the replay. Use a fresh profile with no pending board.
To reproduce the quick check without playing through the story,
run this snippet from the repo in the project environment. Use the
resulting file only with temporary copies of the game named `test.nds`.

```python
import struct
import sys
from pathlib import Path

sys.path.insert(0, "tools")
from check_melonds_shop import start

deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
save = start(Path("build/eur"), deck, campaign_event=780, balance=100)
with Path("../bike-test/test.sav").open("xb") as output:
    output.write(save)
```

Use a fresh copy of the same save for each ROM. Select Continue
and Story, then press A to choose a hand in the turn contest.
The fixture starts at the transition into event 780. Its five-card
Exodia deck bypasses normal deck construction and wins immediately.
Decline to save a replay. On the original ROM Richard's Memory Mini
Game appeared. On the edited ROM the game returned directly to
`bik01` and showed Richard's line 2. The screen check ended at that
message. It did not play the board or verify prize collection.

### Change the opponent after West's invitation

To keep West's dialogue but face Nico in the duel, edit the opponent
for event 10. Use a fresh directory and save your current configure
options. The [script editor](../../tools/rpg_ws.py) exports this table
for `duel01.lzws`. Older exports without it still build.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/duel01.lzws ../campaign-test/RPG_SCRIPT_J/duel01.lzws
python tools/configure.py eur --rpg-ws ../campaign-test
ninja sha1 pac-sha1
```

In `../campaign-test/RPG_SCRIPT_J/duel01.lzws/campaign_duels.csv`,
change `10,West` to `10,Nico`. Both rows now select Nico.

```csv
event,opponent
10,Nico
20,Nico
```

```sh
ninja pac
python tools/check_campaign_duels.py build/eur build/eur/pac --melonds C:/tools/melonDS.exe
```

Each event accepts either name. Keep one row per event. The editor
rejects unknown opponents, changed duel calls and conflicting edits
to the record key or participant rows in `data.bin`.

| Event | Original invitation in kch01 | Record / return path in duel01 | Original opponent |
| --- | --- | --- | --- |
| 10 | Actor 3, speaker 219, line 14 | 0x2284 / 0x3FD2 | West, row 85, My Almighty Legend |
| 20 | Actor 2, speaker 220, line 27 | 0x22C0 / 0x3FE0 | Nico, row 86, Pretty & Prettier |

The [ARM check](../../tools/check_campaign_duels.py) enters the two
actor interactions with flag `0x2976` clear. West reads `0x27E9` clear.
Nico reads it set, with `0x27EB`, `0x2834` and `0x27EA` clear. The test
supplies the menu choice, acknowledges presentation commands and checks
cancellation. Choosing Duel writes the event to variable 3 and requests
`data/duel01.ws`. Both records return to `data/kch01.ws`.

Only the opponent halfword at `data.bin` offset `0x2280` changes in
the example. [Story_PrepareDuel](../../src/main/story_duel.c) reads
the first saved deck in both mode 0 encounters. The two saved decks
stay intact. The modified event 10 produces the same complete duel
setup as event 20, which remains unchanged.

Omit `--melonds` for the file and ARM checks alone. The Windows
melonDS 1.1 test starts both ROMs from the same temporary English save
at the transition to event 10. The turn contest changes from West
(750) to Nico (780) with the corresponding deck name. This skips
the earlier story and stops before the duel result. It does not
establish which duel comes first in a new campaign.

Restore `10,West`, run `ninja pac-sha1` and restore your configure options.

### Award Spore on a draw with West

A win, a loss and a draw all advance West's event. To give the player
the one-time Spore reward on a draw as well as a win, change the draw
branch in `kch01`. This also plays West's **victory dialogue** and
skips the write of 1 to `0x29EA` normally shared by losses and draws.
The recorded result stays a draw. Nico's own event still requires a
win for Krebons.

Start in a new directory and save your existing configure options.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/kch01.lzws ../west-test/RPG_SCRIPT_J/kch01.lzws
python tools/configure.py eur --rpg-ws ../west-test
ninja sha1 pac-sha1
```

In `../west-test/RPG_SCRIPT_J/kch01.lzws/code.csv`, find instruction
`0x387e`. Change its target from `0x3a63` to `0x3891`. The row becomes

```csv
0x387e,jmp target16,0x3891
```

```sh
ninja pac
python tools/check_campaign_return.py build/eur build/eur/pac --melonds C:/tools/melonDS.exe
```

The [check](../../tools/check_campaign_return.py) expects just this
two-byte displacement to change. Omit `--melonds` for the file and ARM
tests alone. Restore `0x3a63`, run `ninja pac-sha1` and restore your
configure options.

**How the return works.** Slot 3 of `kch01` reads event variable 3
and return flag `0x2728`, then clears both. Variable 4 holds 1 for
a win, 2 for a loss and 3 for a draw. The event selects the response,
even when [changing the opponent](#change-the-opponent-after-wests-invitation).
An ARM run with Nico in event 10 still followed West's response.

| Event | Result read | First reply for win / loss / draw in the original | One-time reward | Progress for all three results |
| --- | --- | --- | --- | --- |
| 10, West | 0x3876 | 219, lines 15 / 18 / 70 | Spore, CID 0x225B, flag 0x4EE8 | Command 0x902 sets 0x27E9 and records event 266 |
| 20, Nico | 0x3C05 | 220, lines 28 / 30 / 72 | Krebons, CID 0x1E24, flag 0x4EE9 | Command 0x900 sets 0x27EA |

The ARM test empties one or both decks before the first draw to produce
each result. It skips the replay prompt and acknowledges presentation
commands. The linked code handles the transition, script branches,
card grant and progress writes. The test checks the collection,
repeats the reward route with the claim flag set, and uses West's
resulting story data to open and cancel Nico's invitation.

In Windows melonDS 1.1 the same temporary English save resumes on the
map after a draw. The original shows West and Nico discussing the draw.
The edited build shows West offering the card, then the Spore picture
and receipt. This screen test skips the duel and stops before saving.

### The shop duel presentation

In `car01` the actor interaction starts at 0x4933. With flag 0x27E0 set,
actor 3 reaches menu 0x408A and actor 4 reaches 0x426A. System message
359 (Duel) is option 2 for Narumi and 1 for Salida Noula, counting from
zero. The [linked check](../../tools/check_deck_redirect.py) supplies
these answers and also checks cancellation (10). It verifies speaker
and line pairs (31, 40) and (152, 50) before the event write.

In `duel01`, loader case 8 selects slot 3 at 0x64A9. The script calls
0x34E3 and waits five ticks. Both events set 0x2712 at 0x351C. Without
a skip, the waits inside this window last 25, 30, 30, 60, 30 and 35 ticks.
The script clears 0x2712 at 0x35EB, waits five ticks and reaches 0x35FD.

At 0x0216C128 in overlay 31, the field update checks 0x2712 before
testing input. During the first five ticks A and a tap together do
nothing. During the 25-tick wait A or a tap separately selects slot 18
at 0x6511. No input and B with touch byte 1 preserve the suspended VM.
The shortcut clears 0x2712 and also reaches 0x35FD. Both paths set
0x2728, read variable 3 and dispatch the same record and return path.
The ARM check runs the linked countdown and selector with controlled
input. Graphics and sound commands are acknowledged. The
[Narumi](cards.md#duel-narumi-from-the-shop) and
[Salida Noula](cards.md#change-salida-noulas-deck-in-the-shop) checks
follow both full presentations in melonDS from separate counter positions.

### Choose who starts a shop duel

Export `duel01.lzws` as shown [below](#return-to-the-shop-after-a-win).
In `shop_duels.csv`, set `first_turn` to `player` (0) or `opponent` (1)
to bypass the turn order contest. Use `default` to keep the template
option for that row (7 for Narumi, 5 for Salida Noula). Set
`shuffle_seed` to a decimal number from 1 to 65535 for a repeatable
shuffle with the same decks. Zero lets the [game](../../src/main/duel_setup.c)
supply the seed at runtime.

For example, use `760,Narumi,memory,opponent,48` to
[compare two starter hands](cards.md#follow-a-starter-into-a-duel)
with Narumi going first. This changes two halfwords at record offsets
`+0x12` and `+0x16`. The middle field and Salida's record stay intact.
The editor rejects simultaneous edits to the opening fields in
`data.bin`. Older three-column tables still build and leave both
opening fields in `data.bin` alone.

### Return to the shop after a win

Choose whether a win leads to the Memory Mini Game or straight back
to the counter. This setting is independent for Narumi and Salida Noula.
The [script editor](../../tools/rpg_ws.py) exports `shop_duels.csv` in
`duel01.lzws`. An older export without that table still builds. To try
the example without overwriting existing edits, start in a fresh directory
with the two scripts below. Use the [project environment](../../INSTALL.md)
and substitute the path to standalone Windows melonDS 1.1.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/duel01.lzws ../shop-test/RPG_SCRIPT_J/duel01.lzws
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/car01.lzws ../shop-test/RPG_SCRIPT_J/car01.lzws
python tools/configure.py eur --rpg-ws ../shop-test
ninja sha1 pac-sha1
python tools/check_shop_return.py build/eur
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win memory
```

Change only the `after_win` field for Salida Noula in
`../shop-test/RPG_SCRIPT_J/duel01.lzws/shop_duels.csv`.

```csv
event,opponent,after_win,first_turn,shuffle_seed
760,Narumi,memory,default,0
770,Salida Noula,shop,default,0
```

```sh
ninja pac
python tools/check_shop_return.py build/eur --route shop --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win shop --rom build/eur/pac/yugioh2011_eur.nds
```

**Change the reply separately.** Keep the direct route. In
`../shop-test/RPG_SCRIPT_J/car01.lzws/code.csv` change the value of
`mov bx, imm16` at 0x435C from `0x33` to `0x35`. Salida now uses
her draw line after a win. The outcome and the movement before the
message still follow the win branch.

```sh
ninja pac
python tools/check_shop_return.py build/eur --route reply --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win reply --rom build/eur/pac/yugioh2011_eur.nds
```

Restore `0x33` and `memory`, run `ninja pac-sha1` and restore your
previous configuration options. The comparison scripts reject unrelated
NitroFS changes.

**Result flow.** [Story_PrepareDuel](../../src/main/story_duel.c)
copies the halfword at record +0x2E into the request for overlay 42.
The original selectors are 10 and 11. The CSV writes zero for `shop`.
Keep the adjacent key at +0x30 intact. In these mode 0 encounters
[DuelSetup_Update](../../src/main/duel_setup.c) reaches
[Game_RequestPostDuelTransition](../../src/main/game_startup.c),
which stores the result in variable 4. A win with the original selector
requests overlays 7 and 42. The direct route requests 31 and 28.
Losses and draws already return directly.

In `car01`, slot 3 at 0x4812 checks the event and flag 0x2728.
It clears both before reading variable 4. The table shows the original
dialogue numbers for a player win (1), loss (2) and draw (3).

| Event | Speaker | Read of variable 4 | Win | Loss | Draw |
| --- | --- | --- | ---: | ---: | ---: |
| 760 | Narumi (31) | 0x4169 | 41 | 42 | 43 |
| 770 | Salida Noula (152) | 0x430D | 51 | 52 | 53 |

**What the checks cover.** The [ARM check](../../tools/check_shop_return.py)
runs the shop selection and deck loader. It empties one or both decks
before the first draw so the duel engine produces all three results.
It passes the exported result fields to stage 3 and the story save to
the return script. It skips the replay prompt and presentation, resuming
at the exit decision for overlay 42. It checks all six responses and the
cleared variables.

The [melonDS check](../../tools/check_melonds_shop.py) uses a private
English save and a five-card test deck containing the five Exodia pieces.
The opening hand wins immediately. This bypasses normal deck construction.
The driver declines to save the replay. On the original route it stops
at the Memory Mini Game. On each direct route it checks Salida's line,
closes it, reopens the counter menu and highlights Duel again.

### Change a bike shop prize

Use separate disposable saves for each ROM. A saved board can hang
on a match if a prize is missing from the new list. See the
[save precautions](#change-a-memory-game-prize) below.

Export a fresh copy from the original build.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/duel01.lzws ../bike-prizes/RPG_SCRIPT_J/duel01.lzws
```

Open `../bike-prizes/RPG_SCRIPT_J/duel01.lzws/memory_prizes.csv`.
On event 780, change only `pool_1` from 6350 (Doriado's Blessing)
to 4007 (Blue-Eyes White Dragon). Keep the other five CIDs.

```csv
780,Richard,4866,8961,8977,4007,7636,4036
```

Keep `after_win` set to `memory` in [bik01_duels.csv](#return-to-the-bike-shop-after-a-win).
The label in the prize table identifies the original invitation even
if you redirect the duel to another opponent. Richard, Globe and
Lagoon Noula use selectors 12, 13 and 14 respectively.

```sh
python tools/configure.py eur --rpg-ws ../bike-prizes
ninja pac
python tools/check_bik01_return.py build/eur build/eur/pac/yugioh2011_eur.nds --prizes
```

The check requires exactly the CID edit at `data.bin` offset `0x2AAA`
in NitroFS. It runs the linked ARM routines with controlled draws and
intercepted display calls. It checks all three results, board selection,
resumption, the discovery bit and the change to inventory counts and
flags. Globe and Lagoon Noula keep their original prizes.

For a repeatable melonDS test, run this Python example from the repo
root in the [project environment](../../INSTALL.md). It prepares a
five-card opening win and a separate pending board for each ROM.
The normal random deal can leave out the edited candidate.

```python
import struct
import sys
from pathlib import Path

sys.path.insert(0, "tools")
import pac
import rpg_ws
from check_melonds_shop import start

link = Path("build/eur")
deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
for folder, cid, name in [(link, 6350, "original"), (link / "pac", 4007, "edited")]:
    files = pac.nitrofs_files((folder / "yugioh2011_eur.nds").read_bytes())
    scripts = dict(pac.parse_pac(files["Data_arc_pac/RPG_SCRIPT_J.pac"]))
    data = rpg_ws.parse(scripts["duel01.lzws"]).data
    selector, _, _, _, *pool = struct.unpack_from("<7H", data, 0x2AA2)
    assert (selector, pool) == (12, [cid, 7636, 4036])
    board = struct.pack("<22H", selector, *pool, 14, 14, 8, 15, 15, 16, 16, 3, 13, *([1] * 9))
    save = start(link, deck, campaign_event=780, balance=100, board=board)
    with Path(f"../richard-{name}.sav").open("xb") as output:
        output.write(save)
```

In separate test directories pair each save with a copy of its ROM
using the same filename stem. Start Story Mode, choose a hand in the
turn contest and decline the replay. On the board, tap the top row
from left to right. The first pair reveals Doriado's Blessing in the
original and Blue-Eyes White Dragon in the edit. The third tile ends
the game with Surrender. On return to Richard the profile has one
copy of the revealed card and none of the other candidates.

For the edited save, dismiss Richard's reply and walk right to the
green save point. Press A and confirm. After “Data saved”, close
melonDS and use the updated `../richard-edited.sav` in the same
Python session. This loads the file through the linked ARM save
routine. Index 245 is Blue-Eyes and 1777 is Doriado's Blessing.

```python
from contextlib import ExitStack
from check_melonds_replays import cartridge

with ExitStack() as hooks:
    machine, cart = cartridge(link, hooks)
    cart.backup[:] = Path("../richard-edited.sav").read_bytes()
    assert machine.call("Save_Load", limit=5000000) == 1
    assert cart.word(cart.addr["gSaveLoadState"]) == 1
    profile = cart.cpu.mem_read(cart.profile, 0x28E8)
    assert profile[0x28E7] & 8
    for index in (245, 1777):
        count = (profile[0x906 + index // 2] >> (4 * (index % 2))) & 15
        flags = profile[0x116F + index] & 9
        assert (count, flags) == ((1, 9) if index == 245 else (0, 0))
```

Keep these saves separate from normal play. Restore 6350, run
`ninja pac-sha1` and restore your original configure options.

### Change a memory game prize

**Use an isolated save with no unfinished board for that opponent.**
Finish the board before changing the prize list or switching builds.
The game resumes the three saved CIDs even if the script changes.
On a match, `0x0215D724` searches the six current candidates. If a
saved CID is missing, the branch at `0x0215D7C0` loops on itself.
Discovery bits also stay with the slot when its card changes.

In a fresh directory, export the five prize lists and verify the
original build. Use the [project environment](../../INSTALL.md)
and substitute your path to standalone Windows melonDS 1.1.

```sh
python tools/rpg_ws.py export extract/eur_pac/Data_arc_pac/RPG_SCRIPT_J/duel01.lzws ../prize-test/RPG_SCRIPT_J/duel01.lzws
python tools/configure.py eur --rpg-ws ../prize-test
ninja sha1 pac-sha1
python tools/check_shop_return.py build/eur --prizes
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win memory --prizes
```

Open `../prize-test/RPG_SCRIPT_J/duel01.lzws/memory_prizes.csv`.
Change only Salida Noula's `pool_1` from 5389 (Smoke Grenade of the
Thief) to 4007 (Blue-Eyes White Dragon). Keep both routes on `memory`
in [shop_duels.csv](#return-to-the-shop-after-a-win).

```csv
event,opponent,first,middle_1,middle_2,pool_1,pool_2,pool_3
760,Narumi,5162,8435,8490,7220,5548,4969
770,Salida Noula,7570,8187,8188,4007,7202,6963
780,Richard,4866,8961,8977,6350,7636,4036
790,Globe,5099,8095,8088,4899,7018,6970
800,Lagoon Noula,6821,8022,8023,4815,7426,7107
```

```sh
ninja pac
python tools/check_shop_return.py build/eur --prizes --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win memory --prizes --rom build/eur/pac/yugioh2011_eur.nds
```

The six little-endian CIDs occupy record offsets `0x30–0x3B`.
The dealer at `0x0215D9FC` rolls for the first candidate and then
each middle candidate. It fills any unoccupied slots from the final
pool without replacement. Changing a candidate does not guarantee
a particular deal. Use six distinct collectible CIDs per row.
Ninja supplies the active `card_intid.bin` to validate them. For
standalone `rpg_ws.py build`, pass `--card-ids` with that binary
when changing prizes. Older exports without the CSV still build.
A two-row table with Narumi and Salida Noula leaves the bike shop
untouched. Include all three bike shop rows when editing any of them.

Both checks require the exact example edit when given `--rom`.
The [ARM check](../../tools/check_memory_prizes.py) controls the
random draws to select each group of three, snapshots and resumes
the second deal, and flips a pair for each rival. One tile gives
nothing. Matching both adds one copy, sets the discovery bit and
updates the collection flags. The check compares the entire count
and flag arrays. It skips audiovisual operations and resumes at the
field transition after cleanup to verify both shop replies.

The [melonDS check](../../tools/check_melonds_shop.py) marks Salida's
six slots as discovered in a temporary save. After the opening win
it checks the six displayed rows. Only the fourth name changes.
It stops before choosing tiles. To test the award as well, continue
with the [collection check](#save-a-prize-after-a-match). After testing,
restore 5389, run `ninja pac-sha1` and restore your configure options.

#### Save a prize after a match

Run the following checks before restoring 5389 in the example above.
Use `--collect` in place of `--prizes` when testing delivery and
persistence. It includes the list check and runs at the normal frame
rate for the walk to the save point.

```sh
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win memory --collect
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win memory --collect --rom build/eur/pac/yugioh2011_eur.nds
```

Each run creates a separate English save. It reads the three pool
CIDs from that ROM's `duel01` and prepares a compatible unfinished
board. This avoids reusing a saved prize across edits. The normal
`--prizes` check leaves the deal to the game.

| Top row, left to right | What to look for |
| --- | --- |
| Present Card | The game asks for a second copy of the card. |
| Matching Present Card | The remaining pairs drop from three to two. The caption names Smoke Grenade of the Thief on the original ROM or Blue-Eyes White Dragon on the edited ROM. |
| Surrender Card | The game ends the round, awards the pair and returns to Salida's win reply. |

Returning to the shop leaves the cartridge with the earlier collection.
The driver walks to the field save point, confirms the save and waits
for the completion message. It then reads the emulator's save file
with the linked `Save_Load` in a fresh ARM instance with cartridge
transfers intercepted. The check requires the shop map, the same
prize CIDs and tile kinds, both matched tiles, and the revealed
Surrender Card. The selected card must have one copy and both the
acquired and new flags. The other example card must still have zero
copies and neither flag.

This exercises a resumed deal and a voluntary exit. The separate
[ARM check](../../tools/check_memory_prizes.py) covers candidate selection.
Completing all three pairs can start another board.

### Change the memory reward multiplier

[MemoryGame_AwardPrizes](../../src/ov042/memory_award.c) sets the
quantity for every opponent using overlay 42. The three card IDs
come from the current board in [the save profile](../../include/save.h).
Only revealed tiles (state 4) count. Exactly two tiles of kind 14,
15 or 16 pay the corresponding card. Exactly one tile of kind 13
pays the board's DP reward.

Start with `ninja sha1` and run `python tools/check_shop_return.py build/eur --prizes`.
In `src/ov042/memory_award.c`, change `#define MEMORY_REWARD_MULTIPLIER 1`
to `#define MEMORY_REWARD_MULTIPLIER 2`. Test the code alone with the
original prizes.

```sh
ninja mod
python tools/check_shop_return.py build/eur/mod --prizes --multiplier 2
```

A pair now gives two copies. Flipping the double tile (kind 7)
sets `doubleReward` to 1 and raises that to four. A 200 DP reward
becomes 400 or 800 DP respectively. The caps remain nine copies per
card and 9,999,999 DP. The function returns true for an eligible pair
even when the player already has nine copies.

The check accepts an expected base multiplier from 1 through 9.
It runs both opponents in ARM with controlled draws and audiovisual
calls intercepted. It also checks all three pairs together, the double
tile, both caps and malformed boards. A third matching tile invalidates
that pair. Two DP tiles pay nothing.

To combine the edits, set up the [prize example](#change-a-memory-game-prize)
**before** changing the C constant. Leave Salida's `pool_1` at 4007
and build both targets after changing the multiplier.

```sh
ninja mod pac
python tools/check_shop_return.py build/eur/mod --prizes --multiplier 2 --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --multiplier 2 --rom build/eur/pac/yugioh2011_eur.nds
```

Both checks require the packed ROM to contain the same overlay 42
as the selected link. In this example the function grows from 348
to 352 bytes and the next function moves from 0x0215E978 to
0x0215E97C. The [resumed board](#save-a-prize-after-a-match) in
melonDS uses the ordinary pair. The field save must contain two
copies of Blue-Eyes White Dragon and none of Smoke Grenade of the
Thief. Use the [special tile check](#change-the-present-2x-card-payout) to
play the double tile in melonDS. ARM checks the DP limits.

Restore the constant to 1 and run `ninja sha1 mod`. If you also
changed the CSV, restore 5389, run `ninja pac-sha1` and restore your
previous configure options.

### Change the Present 2x Card payout

To change only the special tile, set `MEMORY_DOUBLE_FACTOR` in
[memory_award.c](../../src/ov042/memory_award.c) to 3. Leave
`MEMORY_REWARD_MULTIPLIER` at 1. The factor accepts 1 through 9.
It applies when the board pays out, including pairs matched **before**
the player turns over the tile.

Start with these controls before editing.

```sh
ninja sha1
python tools/check_shop_return.py build/eur --prizes --double-factor 2
```

With the new factor, run the following commands.

```sh
ninja mod
python tools/check_shop_return.py build/eur/mod --prizes --double-factor 3
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --double-factor 3
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --skip-double
```

The two melonDS runs start from identical prepared one-star boards.
Slots start at zero. Match slots 0 and 1. Take the Present 2x Card
in slot 7 or leave it face down, then take the Surrender Card in
slot 2. Two pairs must still be available after the special tile.
The [field save](#save-a-prize-after-a-match) records both matched
tiles as 0x104. At profile +0x28CC the eighth halfword records the
special as 4 if used and 1 otherwise.

| Factor | Leave the tile hidden | Take it after the pair | Take it with a 200 DP reward |
| --- | --- | --- | --- |
| 2 (original) | 1 copy | 2 copies | 400 DP |
| 3 | 1 copy | 3 copies | 600 DP |

The [ARM check](../../tools/check_memory_prizes.py) runs both exits
from the same matched pair for each rival. Type 7 sets
`doubleReward` at +0x2C and displays GAME 4019. It leaves two flips.
Phase 24 awards the pair once on exit. Reopening the pending board
resets the flag, removes spent tiles and prevents a second payment.
ARM also checks DP and both caps with controlled boards. Sound,
graphics, text and random draws are intercepted.

The melonDS check uses Salida's CID 5389. It verifies the caption,
tile face and remaining pair count, then reads the saved copies and
flags with the linked save routines. This fixture places type 7
directly in the save. It does not change how often the dealer picks it.
The edit changes just the immediate at 0x0215E82C in overlay 42.
The ×2 graphic and [GAME message](game_text.md#edit-a-table) still
describe the original factor. The English caption is ID 4019 in
`game_e.jsonl`, and the Spanish one has the same ID in `game_s.jsonl`.
These commands expect the original English text. For a complete
example, [update the badge and both messages](#match-the-badge-and-captions-to-a-triple-reward).

Restore `MEMORY_DOUBLE_FACTOR` to 2, run `ninja sha1 mod` and repeat
the first ARM check on `build/eur/mod`.

#### Match the badge and captions to a triple reward

Use this example for a factor of three with the original prize pool.
For a factor of four, use the [×4 variant](#quadruple-the-memory-reward)
after the same unmodified build check.
It pairs the C change with an indexed PNG and English and Spanish
[GAME tables](game_text.md#edit-a-table). Start with an unmodified
build and the [extracted archives](pac.md#build-a-rom-from-the-extracted-members).
Use two fresh output directories. The exporter refuses to overwrite
existing work.

```sh
ninja sha1
python tools/memory_present.py extract/eur_pac/Data_arc_pac extract/present_base
python tools/configure.py eur --game-text extract/present_base/text --tiles extract/present_base/tiles
ninja pac-sha1
```

Set `MEMORY_DOUBLE_FACTOR` to 3 in
[memory_award.c](../../src/ov042/memory_award.c). Keep
`MEMORY_REWARD_MULTIPLIER` at 1. The [exporter](../../tools/memory_present.py)
only prepares resources. It leaves C and the extracted archives alone.

```sh
python tools/memory_present.py extract/eur_pac/Data_arc_pac extract/present_three --triple
python tools/configure.py eur --game-text extract/present_three/text --tiles extract/present_three/tiles
ninja mod pac
python tools/check_shop_return.py build/eur/mod --prizes --double-factor 3
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --double-factor 3 --triple-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --skip-double --triple-rom build/eur/pac/yugioh2011_eur.nds
```

| Source under `extract/present_three` | Change | Control |
| --- | --- | --- |
| `text/game_e.jsonl` | ID 4019 names the Present 3x Card and says the rewards are tripled. | All offsets stay fixed. |
| `text/game_s.jsonl` | ID 4019 describes the triple reward in Spanish. | Only this row changes in each table. |
| `tiles/Concentration/mg02_x2_2011.lzncgr.png` | The digit changes to 3. Keep the original filename. | The × sign, palette, animation and card face stay intact. |

The × and digit form a single 32×16 sprite. The [tile sheet](ncgr.md#edit-a-tile-sheet)
stores its two eight-pixel strips side by side in a 64×8 PNG.
`THREE` gives one palette index per pixel for the digit at cell
columns 19–30. For another design, edit PNG columns 19–30 for the
top half and 51–62 for the bottom half. This touches tiles 2, 3,
6 and 7, numbered from zero. The compressed member grows from 282
to 286 bytes. The separate `mg02_card08_2011.lzncgr` supplies the
type 7 card face and needs no change.

The [driver](../../tools/check_melonds_shop.py) checks the selected
factor's resources. It compares overlay 42 with the selected link and checks
the whole NitroFS against the three expected member changes. Keep
`--rom` for the separate prize ID example. The English screen check
waits for the new caption, the original face in slot 7 and an unscaled
frame of the ×3 indicator under the collected card. With two pairs
left, surrender and save. Expect three copies of CID 5389 when taking
the tile and one when skipping it. The check covers the Spanish table
in the packed ROM. Other languages retain the original caption.

Restore the C factor to 2, select the unedited resources, then restore
your previous configure options. For a default configuration use

```sh
python tools/configure.py eur --game-text extract/present_base/text --tiles extract/present_base/tiles
ninja sha1 mod pac-sha1
python tools/configure.py eur
```

#### Move the memory prize artwork

Set `MEMORY_PRIZE_ART_X_OFFSET` from 0 to 4 in
[memory_draw.c](../../src/ov042/memory_draw.c). This shifts the picture
four pixels right inside each prize tile. The frame, back, touch target
and reward badge use their original positions. Use the original one-star
prizes and ×2 reward.

```sh
ninja mod
python tools/check_memory_game.py build/eur/mod --art-offset 4
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --double-factor 2 --art-offset 4
```

`MemoryTile_DrawFace` draws a separate picture for kinds 14–16 before
drawing the frame. The DP tile (13) has no picture layer. The ARM check
runs [MemoryGame_DrawCell](../../src/ov042/memory_indicators.c) and the
matrix initializer. It intercepts the display and animation calls and
checks the two positions, affine slots 9–11 for the pictures, palettes,
backs and frame selection. Passing −1 as the affine index disables the
matrix. Passing −1 as the frame advances the animation after drawing.

In melonDS, flip the top-left card on Salida's prepared board. The check
looks for the same 16×16 patch of CID 5389 at (139, 234) instead of
(135, 234) across both screens. Its neighbor must still be face down.
Match the pair, take the special tile and surrender. Expect the original
×2 badge and two saved copies. The other two pictures are checked in ARM.
The verifier supports offsets 0 and 4. Larger offsets can clip the art.

Restore the offset to 0, run `ninja sha1 mod` and check the original with
`python tools/check_memory_game.py build/eur --art-offset 0`.

#### Move the memory reward badge

In [memory_indicators.c](../../src/ov042/memory_indicators.c), set
`MEMORY_BADGE_X` to 64 instead of 56. Keep Y at 144 and use the original
prizes, graphics and ×2 payout. Only the badge on the lower screen
moves eight pixels right. The tile face and the page indicator stay put.

```sh
ninja mod
python tools/check_memory_game.py build/eur/mod --badge-x 64
python tools/check_shop_return.py build/eur/mod --prizes --double-factor 2
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --double-factor 2 --badge-x 64
```

The ARM check runs both indicator functions and their shared helper.
It intercepts drawing and animation calls. With the reward flag set,
the badge draws in phases 12, 14–19 and 21–24. With the flag clear
it stays hidden. The page indicator draws at (212, 160) in phase 10
with either flag. Animated cells advance after drawing. A fixed frame
is selected before drawing and does not advance.

In melonDS, collect the pair and the special tile on Salida's prepared
board. The check looks for the unscaled ×2 badge in the 32×16 region
starting at (48, 328) across the two screens, the same English caption
and the original tile face. Surrender should save two copies of CID 5389.
Restore X to 56, run `ninja sha1 mod` and check the original position
with `python tools/check_memory_game.py build/eur --badge-x 56`.

#### Quadruple the memory reward

Set `MEMORY_DOUBLE_FACTOR` to 4 in [memory_award.c](../../src/ov042/memory_award.c).
Leave `MEMORY_REWARD_MULTIPLIER` at 1. Start with the same original
prizes and [unedited resources](#match-the-badge-and-captions-to-a-triple-reward).
The C constant changes the payout. The exporter updates the indicator
and the two messages independently of the C build.

```sh
python tools/memory_present.py extract/eur_pac/Data_arc_pac extract/present_four --factor 4
python tools/configure.py eur --game-text extract/present_four/text --tiles extract/present_four/tiles
ninja mod pac
python tools/check_shop_return.py build/eur/mod --prizes --double-factor 4
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --double-factor 4 --quadruple-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --skip-double --quadruple-rom build/eur/pac/yugioh2011_eur.nds
```

On Salida's prepared board, match the pair in slots 0 and 1.
Reveal the special tile in slot 7, then surrender. Expect the English
Present 4x Card caption, the original face and a ×4 indicator.
The save should contain four copies of CID 5389. On the same board,
surrender immediately after matching the pair to get one copy instead.
The ARM check also exercises DP, both caps and resuming a spent board.

`--factor 2` exports the original inputs and `--factor 3` is equivalent
to `--triple`. At factor 4, the digit uses the same four tiles as the
3 and the compressed member takes 265 bytes. GAME 4019 changes in
English and Spanish without moving any offsets. The Spanish table
uses “carta regalo x4” and “se cuadruplican”. The display check runs
in English. Other languages still describe a double reward even though
the badge is shared. Restore the factor to 2 and follow the restoration
commands in the [triple example](#match-the-badge-and-captions-to-a-triple-reward).

### Clear a memory board after two pairs

In a normal nine-tile deal, Salida's board contains three pairs.
The [board initializer](../../src/ov042/memory_board.c) starts each
deal with two flips. A prize tile costs one flip and a match adds
two. With attempts left, the update at 0x0215EF28 checks
`MemoryGame_CountHiddenPrizes`. Zero starts the clear sequence.
Running out of flips takes the exit path instead.

Use a separate save. This change affects every opponent sharing the
minigame. The two-pair example skips the last prize and still counts
a full clear. It leaves the visible counter showing the number of
physical pairs left.

```sh
ninja sha1
python tools/check_shop_return.py build/eur --clear-pairs 3
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win memory --clear-pairs 3
```

In [memory_tiles.c](../../src/ov042/memory_tiles.c), insert this check
immediately before `return count;` in `MemoryGame_CountHiddenPrizes`.
The mark check keeps two unmatched flips from counting as a pair.

```c
    if (count == 2 && MemoryGame_CountUnmarkedPrizes(game) == 2) {
        return 0;
    }
```

```sh
ninja mod
python tools/check_shop_return.py build/eur/mod --clear-pairs 2
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --clear-pairs 2
```

With this edit, the function grows from 72 to 96 bytes. In
`build/eur/mod/arm9.o.xMAP`, the next hint routine
`MemoryGame_RevealRandom` moves from 0x0215F7BC to 0x0215F7D4.
Run `python tools/check_memory_game.py build/eur/mod` to check the
tile counts and hint selection after the move.

The [ARM check](../../tools/check_memory_prizes.py) resumes a board
for both shop opponents. It sets the cursor and presses A through
the linked input handler. It supplies random draws and intercepts
sound, text and display calls. At update 61 of phase 22 the game
requests GAME 4025, pays the matched cards and increments the
halfword at profile +0x28B0. The redeal starts at timer 240 of
phase 23. The test checks all nine hidden tiles, the new flip budget,
the return to input and the absence of a second payout.

The [melonDS check](../../tools/check_melonds_shop.py) uses a temporary
English save and wins the duel against Salida. On the resumed sheet
it taps positions 0 and 1, then 3 and 4, counting from the upper left.
Only the original rule needs positions 5 and 6. Look for each reward
caption, the sheet clear message, nine new card backs and three pairs
remaining. The check stops before playing the random second sheet.
Use [the collection test](#save-a-prize-after-a-match) separately
for a field save after surrender.

Remove the added check and run `ninja sha1 mod`, then repeat the ARM
check on `build/eur/mod` with `--clear-pairs 3`.

### Place the Surrender Card and save the next board

To make the exit predictable on a new one-star board, move the Surrender
Card to the upper left. Preserve the random draw and the displaced tile.
Keep the order intact when resuming a saved board. Use a disposable save.

```sh
ninja sha1
python tools/check_shop_return.py build/eur --clear-pairs 3
```

In [MemoryGame_StartBoard](../../src/ov042/memory_board.c), insert
this block just before the comment about gaps on a resumed board.
Keep the existing `fresh` local. It reads the selector before the
dealer writes 0xFFFF. Leave the replacement at its default for this test.
Reload both faces because the original deal already bound their
graphics. A board without kind 8, one with that card already in the
corner, or one with a pending selector keeps its layout.

```c
    if (fresh) {
        for (i = 1; i < MEMORY_TILE_COUNT; i++) {
            if (game->tiles[i].kind == MEMORY_SURRENDER_TILE) {
                game->tiles[i].kind = game->tiles[0].kind;
                game->tiles[0].kind = MEMORY_SURRENDER_TILE;
                MemoryTile_LoadFace(&game->tiles[i]);
                MemoryTile_LoadFace(&game->tiles[0]);
                break;
            }
        }
    }
```

```sh
ninja mod
python tools/check_shop_return.py build/eur/mod --clear-pairs 3 --fixed-surrender
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --clear-pairs 3 --save-next
```

The edit grows the initializer from 420 to 540 bytes. The ARM check
uses both rivals and supplies draws that normally put the Surrender
Card in the top middle. It checks the original saved pairs before the
new deal, then plays the Surrender Card. Phase 24 requests GAME 4027
without a second payout. With the timer at 60, the next update writes
the selector, kinds and packed states. Reopening the board consumes
the selector, removes the used special tile and keeps eight hidden
tiles. Sound, graphics, text and random draws are intercepted.

The [profile](save.md#profile) counts cleared boards separately from
matches. At 99 clears, the next win sets bit 2 at +0xE0 and records
event 344 at +0x2ED4. The ARM check supplies January 2, 2000 and runs
the linked event writer. It checks both neighbors of 99, an existing
stamp, the 9,999 cap and a synthetic starting count of 65,535.
The threshold itself remains in the original overlay object.

The melonDS run starts with 99 clears and Salida's saved board. Match
the three pairs as above, then touch the upper left of the second
sheet. After the field save, the check reloads the cartridge with
`Save_Load`. It expects 100 clears, the flag and event, selector 11,
three distinct prizes from the pool, only the Surrender Card revealed
and one copy of each earned card. The second deal remains random.
The check then passes this same save to the linked board initializer
in ARM, with the one-star setup and graphics calls intercepted. It
compares each tile with the stored deal. Add the option below to
play another duel in melonDS.

To combine both edits in ARM, also apply the two-pair change above,
run `ninja mod` and use `--clear-pairs 2 --fixed-surrender` with
`check_shop_return.py`. Check that the third prize stays unclaimed.
Remove the two-pair change before restoring the original layout.

Remove the added swap block, keep the existing replacement code,
run `ninja sha1 mod`, then repeat the ARM test on `build/eur/mod`
without `--fixed-surrender`.

### Resume the saved board after another duel

Use the [top-left Surrender Card edit](#place-the-surrender-card-and-save-the-next-board)
with the original three-pair rule. Add `--resume-next pairs` to the
`--save-next` command to play a second duel in melonDS. The test
starts a second emulator process in the same temporary directory.
It loads the field save, walks back to the counter and wins against
Salida with the five cards already in the saved deck.

The second win should show a gap in the top left and eight card backs.
The driver reads the positions of kinds 14, 15 and 16 from the previous
save, taps those pairs and checks that the counter falls from three to
zero. By default it stops at the clear message.

#### Save the second payout

Keep the same top-left Surrender Card edit, the one-star level, three
pairs and the original reward multiplier. To check the saved collection
after both wins, add `--save-resumed` to the two-duel route.

```sh
ninja mod
python tools/check_shop_return.py build/eur/mod --clear-pairs 3 --fixed-surrender
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --clear-pairs 3 --save-next --resume-next pairs --save-resumed
```

The [shop driver](../../tools/check_melonds_shop.py) starts at 99 clears.
It plays both duels in melonDS using the same temporary cartridge.
Each time a new board appears, the driver turns over the Surrender Card
and saves at the shop. A separate ARM instance reloads each field save
with `Save_Load` and resumes the pending board with graphics calls
intercepted.

| Field save | Clears | Prizes already paid | Pending deal |
| --- | --- | --- | --- |
| First | 100 | Three from the prepared board | Second board |
| Second | 101 | Three more from the second board | Third board |

Read the second board's three CIDs at profile +0x28B4 **before** the
second duel. After the second save those slots describe the third board.
A CID on both completed boards must have two copies. The check compares
all 2,153 packed collection bytes from +0x906, including the other
card sharing each byte. Only the three earned counts may increase.
Event 344 must keep its [recorded day](save.md#profile). Moving an
earlier event to the end of the history can lower its sequence number.
The acquired bit must be set on each of the three earned cards.

In one run the first two boards both paid CIDs 5389, 7202 and 6963.
Each count rose from one to two. The next board had the same prizes
in a different layout. Event 555 moved from position 1 to 2 and
event 344 moved from 2 to 1, both on day 9859.

Use `--resume-next pairs` alone with `--save-next` for a shorter check
of the resumed layout. The hint routes also stop at the clear
message unless you add `--save-resumed`. Remove the swap block
before running `ninja sha1 mod`.

### Give a new board a single-card hint

In [memory_board.c](../../src/ov042/memory_board.c), set
`MEMORY_EXTRA_TRY_REPLACEMENT` to `MEMORY_SINGLE_HINT_TILE`.
Leave `MEMORY_REVEAL_TICKS` at 180 and blinking enabled.

| Replacement | Tile kind | Effect |
| --- | --- | --- |
| `MEMORY_EXTRA_TRY_TILE` (original) | 3 | Another try |
| `MEMORY_SINGLE_HINT_TILE` | 4 | Spy-One-Card, GAME 4016 |
| `MEMORY_TRIPLE_HINT_TILE` | 5 | Spy-Three-Cards, GAME 4017 |

The dealer picks the first special as `3 + rand() % (level + 1)`.
A one-star board has level zero. The edit replaces kind 3 only when
the pending selector at profile +0x28B2 was 0xFFFF before the deal.
Other special tiles and saved boards keep their own kinds. The
initializer rebinds the changed face without another random draw.
The one-star example grows the initializer from 420 to 520 bytes.

```sh
ninja mod
python tools/check_shop_return.py build/eur/mod --clear-pairs 3 --hint-ticks 180 --hint-count 1
```

The [ARM test](../../tools/check_memory_prizes.py) resumes an existing
extra try, clears the board and checks the new deal for both opponents.
It saves the board after surrender and resumes it. Controlled random
draws first select the spent surrender and the Spy tile. Both are
rejected. Slot 3 then receives all 180 ticks. Each odd tick requests
the face. At zero the back returns. All six prize tiles remain hidden
and unmarked, and the collection stays unchanged. Sound, text and
low-level drawing are intercepted. Use `--hint-count 3` with the triple
edit to check the same deal and two additional selections.

For a quick screen check, play a prepared one-star board on the
original link. Both versions use the same positions and prizes.
Only the Spy tile differs. These commands exercise the display
independently of the edit that generates new boards.

```sh
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win memory --hint-display blink --hint-count 1
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win memory --hint-display blink
```

The driver checks the English caption and logs the face-up slots
and their saved kinds. Slots start at zero in the upper left.
The used surrender and the Spy tile cannot be selected. Kind 13
shows DP. Kinds 14 through 16 refer to the three saved prizes.
Both copies of a prize can appear in the same triple hint.
The visible slots must stay the same until their backs return.
The counter must still show three pairs. Use ARM to measure time.

To check the actual new deal in melonDS, add the
[top-left surrender swap](#place-the-surrender-card-and-save-the-next-board)
after the replacement. Keep the one-star level, three pairs and the
original multiplier. The combined initializer is 604 bytes.

```sh
ninja mod
python tools/check_shop_return.py build/eur/mod --clear-pairs 3 --fixed-surrender --hint-ticks 180 --hint-count 1
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --clear-pairs 3 --save-next --resume-next hint --hint-count 1 --save-resumed
```

This plays the single hint on the random second board, clears all
three pairs and [reloads the second payout](#save-the-second-payout).
In one run the Spy tile in slot 6 revealed slot 1. Its saved kind
was 15, the second prize in the list (6963, 5389, 7202). The hint
left all three pairs available. After clear 101 each of the three
cards had gained one copy. All other counts matched the first save.
The next board had the same prizes in a different order.

Omit `--save-resumed` to stop at the clear message. Remove just the
swap, restore `MEMORY_EXTRA_TRY_REPLACEMENT` to `MEMORY_EXTRA_TRY_TILE`
and run `ninja sha1 mod`. Repeat the ARM command with just
`--clear-pairs 3`.

### Give a new board a three-card hint

Set `MEMORY_EXTRA_TRY_REPLACEMENT` to `MEMORY_TRIPLE_HINT_TILE` in
[the same initializer](#give-a-new-board-a-single-card-hint) and add
the [Surrender Card swap](#place-the-surrender-card-and-save-the-next-board).
The original saved board keeps its extra try. The new deal keeps
its random pair locations and prize list.

Set `MEMORY_REVEAL_TICKS` to 90 in
[memory_tiles.c](../../src/ov042/memory_tiles.c). Keep the original
level calculation and clear threshold. Keep both the replacement and the swap in `MemoryGame_StartBoard`.

```sh
ninja mod
python tools/check_memory_game.py build/eur/mod --ticks 90
python tools/check_shop_return.py build/eur/mod --clear-pairs 3 --fixed-surrender --hint-ticks 90
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --clear-pairs 3 --save-next --resume-next hint
```

The [ARM check](../../tools/check_memory_prizes.py) uses a controlled
draw for each shop rival, including retries on unavailable tiles.
After reloading the second deal it plays kind 5. Three hidden tiles
receive 90 ticks. Each calls the face renderer on 45 odd ticks and
returns to its ordinary back at zero. The low-level sprite calls are
intercepted. No prizes are marked or added to the collection.

In melonDS the [shop driver](../../tools/check_melonds_shop.py) uses
the saved position of kind 5 after the second victory. It checks three
simultaneous hints, the return of the card backs and all three matches.
Frame sampling cannot measure the exact duration. Use the ARM command
for that. Restore the 180-tick constant and `MEMORY_EXTRA_TRY_TILE`, remove
the swap block and run `ninja sha1 mod`.

### Reverse the memory tile entrance

The original board fills from the top left. To start at the bottom
right, change the order in which the game schedules moves. Keep the
tile assignments and the coordinates of the nine touch targets intact.

Check the original first.

```sh
ninja sha1 mod
python tools/check_memory_game.py build/eur/mod --deal-order forward
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --deal-order forward
```

In [MemoryGame_StartBoard](../../src/ov042/memory_board.c), find the
loop over `slot` immediately after `delay = 0`. Replace just the loop
header with the following. Keep `slot` signed so it stops below zero.

```c
    for (slot = MEMORY_TILE_COUNT - 1; slot >= 0; slot--) {
```

```sh
ninja mod
python tools/check_memory_game.py build/eur/mod --deal-order reverse
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --collect --deal-order reverse
```

Both orders start at (128, −64). Each visible tile takes 15 updates
to reach its target. The next one starts ten updates later, even on
a resumed board with gaps. [MemoryTile_UpdateMovement](../../src/ov042/memory_draw.c)
plays cue 98 once per move and clears the moving flag on the update
after arrival. For moves that start on the board, passing
`MEMORY_CURRENT_POSITION` as the starting x uses both current coordinates.

The [ARM check](../../tools/check_memory_game.py) supplies occupied
slots and intercepts the sound and drawing calls. It checks every
position passed to the renderer on full and partial boards, then moves
a tile back using signed division. Running the forward check on the
reversed build should fail on the delay for slot 0.

The [melonDS check](../../tools/check_melonds_shop.py) wins against
Salida with a prepared hand and resumes the same nine tiles. It samples
which of the two opposite corners fills first, waits for the full
board, taps the original top-left pair and surrenders. Check the saved
prize count in the output. Screen sampling distinguishes the two
orders without measuring the exact duration of each move.

Restore `for (slot = 0; slot < MEMORY_TILE_COUNT; slot++) {` and
run `ninja sha1 mod` and the forward ARM check again.

### Keep memory hints visible between ticks

In [memory_draw.c](../../src/ov042/memory_draw.c), change
`MEMORY_HINT_BLINK` from 1 to 0. This affects every hidden tile
with a running hint, including DP tiles. Keep the deal and level
unchanged. To compare both modes over the same 90 updates, first set
`MEMORY_REVEAL_TICKS` to 90 in
[memory_tiles.c](../../src/ov042/memory_tiles.c) with blinking still on.

```sh
ninja mod
python tools/check_memory_game.py build/eur/mod --ticks 90
```

Now disable blinking and repeat with the steady display check.

```sh
ninja mod
python tools/check_memory_game.py build/eur/mod --ticks 90 --steady-hint
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --hint-display steady
```

The [ARM test](../../tools/check_memory_game.py) goes through
`MemoryTile_Draw`. With blinking on, only the 45 odd ticks draw
the face. With blinking off, all 90 do. Both modes draw the back
on the next call at zero. Omitting `--steady-hint` on the edited
build must fail at 90. For durations above 1,024 ticks the test samples
the first two and last two ticks. The edit shortens `MemoryTile_DrawHidden`
by eight bytes and moves `MemoryTile_DrawFlip` with it.

The test records calls to the lower-level cell renderer. Prize
kinds 14 through 16 use a card layer and a face layer. Kind 13
uses just the face. The test also checks the flip animation call,
the transition to the revealed state and the absence of drawing
for a removed tile.

For a visual control, use `--hint-display blink` on `build/eur`.
Both melonDS commands prepare a one-star board with a used Surrender
Card and a three-card hint. They win once, tap the hint and sample
the same three slots until their backs return. The steady check
rejects blank samples. The blink check requires both faces and
blanks. Screen sampling cannot count individual ticks. Use the
[two-duel route](#give-a-new-board-a-three-card-hint) to test
the actual deal and save instead.

Restore `MEMORY_HINT_BLINK` to 1 and `MEMORY_REVEAL_TICKS` to 180.
Run `ninja sha1 mod` and `python tools/check_memory_game.py build/eur/mod`.

### Change the memory game level and hints

Overlay 42 reads the current opponent's result byte through
[DuelRecords_GetCurrentResult](../../src/main/game_startup.c). In a
four-player duel it uses the ordered pair. An unknown pair returns zero.
[MemoryGame_GetLevel](../../src/ov042/memory_level.c) divides the byte
by five, caps the result at four and caches it until the work area is
reset to `-1`. The board generator at `0x0215D9FC` uses that level.
The drawing loop at `0x02160460` lights one more star than the level.

| Result byte | 0–4 | 5–9 | 10–14 | 15–19 | 20–255 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original stars | 1 | 2 | 3 | 4 | 5 |
| With the bonus below | 2 | 3 | 4 | 5 | 5 |

Start with the original memory route and build settings. Check the
reference link before editing.

```sh
ninja sha1
python tools/check_memory_game.py build/eur
python tools/check_shop_return.py build/eur
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur --after-win memory
```

To start one level higher, replace the division line in
`src/ov042/memory_level.c` with the following expression. Keep the cap
because the board tables have five levels.

```c
    level = DuelRecords_GetCurrentResult() / MEMORY_RESULTS_PER_LEVEL + 1;
```

To halve hint duration, change `MEMORY_REVEAL_TICKS` from 180 to 90 in
[memory_tiles.c](../../src/ov042/memory_tiles.c). Each hint can select
only a hidden tile with a zero timer. The game caps the request at the
number available and retries ineligible draws. A timed tile still counts
as hidden. Prize counts use kinds 14 through 16 and test either hidden
state or the separate mark, depending on the caller.

```sh
ninja mod
python tools/check_memory_game.py build/eur/mod --bonus --ticks 90
python tools/check_shop_return.py build/eur/mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --after-win memory --memory-stars 2
```

Omit `--bonus` and `--memory-stars 2` for the hint edit alone. Omit
`--ticks 90` for the level edit alone. The [ARM check](../../tools/check_memory_game.py)
covers all 256 byte values, the cache, pair order, both prize counters
and selection across nine tiles. It intercepts `rand` to force
retries and checks every byte of the tile array. A separate drawing
pass intercepts cell drawing and animation calls. The return
check covers both opponents and all six replies. In melonDS, the
opening win against Salida shows two lit stars and three dark ones
with the bonus. This test stops at the board. It does not time the
hint animation or claim a prize. Use the [three-card hint check](#give-a-new-board-a-three-card-hint)
to follow a hint through expiration.

Remove `+ 1`, restore 180 ticks and run `ninja sha1 mod`. Repeat
`python tools/check_memory_game.py build/eur/mod` without flags.

### Special duel setup paths

**Verified with controlled inputs.** Kind at setup +0x458 and mode
at +0x80 select different branches. For kind 3 the first set flag
in 0x278B–0x278F ends the search. With no flag, +0x488 becomes zero.
With one flag set the following slot 1 deck indices were tested.

| Flag | +0x488 becomes 1 | +0x488 becomes 0 |
| --- | --- | --- |
| 0x278B | 90 | 88 |
| 0x278C | 92 | 91 |
| 0x278D | 79 | 80 |
| 0x278E | 94, 96 | 95 |
| 0x278F | 76, 77 | 75 |

Kinds 4 and 5 choose profile modes 1 and 0 respectively. Both clear
+0x8C and +0xAC and set +0x88 to 8000. Flags 0x29D0 and 0x29D4
each forced kind 4 in separate runs.

With kind zero, modes 5 and 6 reached cleanup without deck loads.
Mode 7 restored the selector after loading the player and deck 91.
In [mode 8](../code_progress.md#story-modes-8-and-9), the halfword at
record +0x1C selects the path. At 9 the caller passed participant 22
and row 280 to the opponent setter. At 10 it requested texts 1420
and 2502 and preserved the opponent deck. Flag 0x275C redirected mode 5
to mode 8 and 0x275D did the same for mode 9. Without those flags
mode 9 loaded participant 300 with deck 278 and requested text 2502
four times. Values 15 and 26 at +0x1C also populated slots 2 and 3.
Modes 8 and 9 both set +0xCC to 5. Changing the comparison
with deck 90 to 89 or the mode 9 store to 4 failed the linked replay.

**Open.** The replay controls cache, card and text initialization,
flag queries, text lookup, final deck loading and cleanup. The stores
in the script files establish instruction locations. The [Toru example](#change-a-story-time-limit)
checks one race in play. Other routes, the special modes and the full
meaning of the third word of 0xA82 remain open.
