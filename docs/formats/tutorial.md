# Tutorial dialogue and commands

## Edit a language

Start with the [PAC extraction](pac.md#build-a-rom-from-the-extracted-members).
Export the seven dialogue tables in `tutorial.pac` to a fresh folder and
check the unmodified ROM.

```sh
python tools/tutorial_text.py export extract/eur_pac/Data_arc_pac/tutorial extract/eur_pac/tutorial_text
python tools/configure.py eur --tutorial-text extract/eur_pac/tutorial_text
ninja pac-sha1
```

To export only Spanish, append `--language s` to the export command.
Configure picks up the languages present in the folder. Run it again
when adding or removing files. You can also supply [duel scenarios](ydq.md)
with `--questions` in the same configure command.

Open `tuto_text_s.jsonl` as UTF-8. Replace the text in an existing row,
for example with this synthetic line.

```json
{"id": 42, "text": "Elige una carta.\n@2Continúa@0"}
```

Keep each object on one line. Write line breaks as `\n` and preserve
inline codes such as `@2` and `@0`. The converter leaves them in the text.
Each ID from 0 to 729 must appear once. Row order is free. Run `ninja pac`
to rebuild the edited table, archive and ROM. Check wrapping and glyphs
in the game. A successful build only establishes that the text fits the
binary format and round-trips through the codec.

## Binary layout

Each uncompressed `tuto_text_<language>.bin` starts with 730 pairs of
little-endian 32-bit integers. The first is an absolute byte offset in
the member and the second is the padded byte count. The first string
starts at `0x16D0`. Append a NUL and pad with zeroes to a multiple of
four bytes, even when the text already ends on a word boundary. Blocks
are contiguous and the last one ends at EOF.

| Suffix | Language | Codec | Largest original block in bytes |
| --- | --- | --- | ---: |
| j | Japanese | CP932 | 356 |
| e | English | CP1252 | 380 |
| g | German | CP1252 | 500 |
| f | French | CP1252 | 480 |
| i | Italian | CP1252 | 412 |
| s | Spanish | CP1252 | 464 |
| k | Korean | CP949 | 324 |

In BYYP overlay 3, the ARM routine at `0x0219642C` uses `jegfisk` and
`tutorial/tuto_text_%c.bin` to select the file. It seeks to `id * 8`,
reads the pair, seeks to the first word and reads the second word's
byte count into `0x02298628`. The next referenced BSS object starts at
`0x02298A28`. The writer caps padded blocks at that distance (1,024
bytes). The reader itself shows no length check.

## Find the dialogue for a lesson

Decompress the 18 `tuto_cmd_00.lzbin` through `tuto_cmd_17.lzbin` members
with the [LZ tool](pac.md#edit-compressed-members). In each eight-byte
record, the first two little-endian halfwords give the command and its
first argument. The dispatcher at `0x02195BD8` masks the command with
`0x3FFF`. Three cases use the first argument as a dialogue ID.

| Command | Records | Call to the text reader |
| --- | ---: | --- |
| `0x4001` | 548 | `0x02195C60` |
| `0x4002` | 120 | via `0x021967E8` at `0x02196800` |
| `0x4008` | 62 | `0x02195CA0` |

In file order these references cover IDs 0 through 729 exactly once.
Each lesson uses a contiguous range. The following table gives the
first ID for each file. Stop before the next start or at ID 729.

| File | First ID | File | First ID | File | First ID |
| --- | ---: | --- | ---: | --- | ---: |
| 00 | 0 | 06 | 264 | 12 | 529 |
| 01 | 43 | 07 | 300 | 13 | 550 |
| 02 | 76 | 08 | 337 | 14 | 580 |
| 03 | 136 | 09 | 384 | 15 | 626 |
| 04 | 188 | 10 | 464 | 16 | 656 |
| 05 | 222 | 11 | 491 | 17 | 695 |

## Edit lesson commands

Export the compressed scripts to CSV in a fresh directory. Use the same
[PAC extraction](pac.md#build-a-rom-from-the-extracted-members) as above.

```sh
python tools/tutorial_cmd.py export extract/eur_pac/Data_arc_pac/tutorial extract/eur_pac/tutorial_commands
python tools/configure.py eur --tutorial-commands extract/eur_pac/tutorial_commands
ninja pac-sha1
```

Open `tuto_cmd_00.csv`, change the first `text_1` row's `a` field from
`0` to `1` to show the second string instead, then run `ninja pac`.
Ninja writes the compressed member to `build/eur/pac/generated/`, repacks
`tutorial.pac` and rebuilds the ROM. Configure again when adding or
removing CSVs. The directory can contain a subset of lessons. A raw
`--lz` override cannot supply the same file.

Combine `--tutorial-commands`, `--tutorial-text` and `--questions` to
rebuild all 79 members from the 18 command streams, seven dialogue tables
and 54 [duel scenarios](ydq.md). To edit just one script outside Ninja,
pass an individual member and output CSV to `export`. The `build` command
takes a CSV, `card_intid.bin` from `bin2` and an output path.

### CSV fields

Keep the header `command,a,b,c` and one final `end,0,0,0`. Each row
encodes four unsigned 16-bit integers. Write numbers in decimal or
hexadecimal with a `0x` prefix. Commands can use the names below or
their original numeric values. Rows execute in file order unless a
command redirects execution. Branch targets name labels within the
same file, so inserting a row does not require updating byte offsets.

| Command | CSV name | Verified fields |
| --- | --- | --- |
| `0x4001`, `0x4002`, `0x4008` | `text_1`, `text_2`, `text_8` | `a` selects dialogue ID 0–729 |
| `0x4005` | `label` | `a` identifies the next record as a destination |
| `0x4006` | `jump` | Jump to label `a` |
| `0x4007` | `jump_if_equal` | Jump to label `b` if the state word at +0x2C equals `a` |
| `0x4009` | `card` | `a` selects a [CID](cards.md) or special value 0, 1 or 2 |
| `0x4010` | `on_event` | Match `a` and optionally `c` (0 accepts any), then jump to `b`. Three zeroes clear the event |
| `0x4011`, `0x4012` | `set_flag`, `clear_flag` | Set or clear bit `a` in the 32-bit word at +0x18 |
| `0x0000` | `end` | End of script |

The writer accepts the 36 command words found in BYYP, including the
terminator. Keep unknown fields unchanged. The other command words and
their three arguments remain numeric. The writer checks field widths,
text IDs, CIDs for `card`, flag positions, label uniqueness and every
jump destination. It cannot detect infinite loops, impossible game
states or bad arguments to opaque commands. Test edited lessons in-game.

### Evidence from overlay 3

The [transition test](../shift.md#tutorial-duel-dispatch) follows all
25 menu entries to the mode 9 call at `0x02145460`. By then the graphics
loader at `0x02141818` has released all 29 temporary files from
`duel2d.pac`. The five earlier graphics remain live. The field loader starts
at `0x02194F38` and requests `tutorial/tuto_field_%02d.LZydq` for every
selection. The field buffer is released after parsing. The loader
clears 0x434 bytes at 0x022985F4 and stores the index at +0x0C.

| Menu ID | File index | State after loading |
| --- | --- | --- |
| 1–18 | ID − 1 | The matching command buffer and initial cursor occupy +4 and +8. |
| 117–123 | ID − 97 | Both pointers stay null. The loader queues a command based on the starting phase. |

No selection reaches indices 18 or 19. The binary compares the index
against 20. The final scripted index, 17, appends three extra commands
(`0x43`, `0x8043`, `0x13`) after field setup. Both paths set the state
at +0 to 2. The exit routine at `0x02195228` frees a non-null buffer
at +4 and clears that pointer.

### Opening commands

The [frame test](../shift.md#tutorial-frames-and-first-dialogue) checks
the first `0x4001` in each script. Record and file indices start at zero.
An interpreter call can consume several records before it returns.

| File index | Records before the message | First message record | Interpreter call |
| --- | --- | ---: | ---: |
| 2 | `0x400D` writes 2 at 0x0229DC94 + 0xC0 | 1 | 1 |
| 4 | `0x4009` queues a card operation with CID 0x18A6 under controlled card queries | 1 | 2 |
| 12 | `0x4011` sets bit 3, then `0x000C` queues phase 2 | 2 | 2 |
| Other scripted lessons | None | 0 | 1 |

After dismissal the interpreter resumes at the next eight-byte record.
The test passes the first message from each script to the window constructor.
All 18 opening messages fit on one page with the sampled languages and
original fonts. OK starts active. Indices 0–2 exercise special
window types after opening. Indices 3–17 use the regular window.
For those 15 scripts the test injects A into the duel input buffer and
checks [the fade and background reload](../shift.md#tutorial-frames-and-first-dialogue)
before resuming. It checks the second dialogue's file reads and style in
all 13 cases that reach one on this frame.

| File index | Next command | Result in the same frame |
| --- | --- | --- |
| 2, 10 | `0x000C` | Queue command 12 and set phase 2 |
| 4 | `0x400F` | Pass 0x02297740 and 1 to 0x0218C758, then read message 189 via `0x4001` |
| 5, 8, 16 | `0x4009` | Queue CIDs 0x12C3, 0x18C8 and 0x1E11 respectively |
| Remaining 12 scripts | `0x4001` | Read the next message and return to state 3 |

The [two-page test](../shift.md#tutorial-frames-and-first-dialogue) starts
file 0 at record 38 (`0x4001`, 20, 0, 0) after the initial queue drains.
It skips records 0–37. In all seven languages the arrow starts active.
Right advances to the last page, where A selects OK. A second run
uses simulated touch samples on the arrow and OK. Both paths check
the same page break and remaining text. They also check the
[button graphics and screen entries](../shift.md#tutorial-frames-and-first-dialogue)
for the arrow on BG2 and OK on BG3. The script cursor stays
on record 39 until the window closes, then the interpreter queues
`0x0027` and advances to record 40.

In a separate `shift-ov003` replay, rebuilding the Spanish table in
memory with ID 0 set to `A` and ID 222 to `Prueba de lectura.` changed
the latter entry from (26668, 124) to (26596, 20). File index 5 passed
the new 20 bytes to the display routine at 0x02153E70 through the moved
buffer at 0x02298668. This checks the offset and payload before drawing.

Repeating the edit with ID 0 set to `A` and ID 530 to `Segundo mensaje.`
moved entry 530 from (55172, 188) to (55100, 20). In file 12 both
messages used 0x02298668. The second call passed the new bytes after
the first message closed.

### Card state icon

Of the 548 records with opcode `0x4001`, 547 have zero in field `b`.
The exception is record 15 of `tuto_cmd_10.LZbin`, with fields
`(469, 1, 0)`. The replay jumps to it after the initial queue drains,
skipping records 0–14. The constructor at 0x02153E70 receives 1 in
its fourth argument and loads the [card state icon](../shift.md#tutorial-dialogue-sprites).
The layout heights are 25, 25, 37, 37, 37, 37 and 26 pixels in
`jegfisk` order. In all seven languages A dismisses the window and
the interpreter reads message 470 from record 16. The [linked OAM replay](../shift.md#tutorial-oam-transfers)
finds the icon in main slot 0 when it is alone and slot 1 when the OK
cursor occupies slot 0. Other duel draws are excluded from this replay.

### Command dispatch

- At `0x02194FAC` the loader formats `tutorial/tuto_cmd_%02d.LZbin` for
  [File_Load](../arm9_main.md). Each file uses LZ10. The decompressed
  files contain 1,608 little-endian eight-byte records in total, including
  18 all-zero terminators. There is no header or offset table.
- `0x02195BC0` advances the cursor by eight. The loop at `0x0219639C`
  stops on command zero and dispatches words with bit 14 set to
  `0x02195BD8`. For the 63 other nonzero records, `0x02196310` passes
  all four halfwords to `0x021C3BC8`, including bit 15 of the command.
- At `0x02195D24` the two branch cases call `0x02196550`. It scans for
  a command whose low 14 bits equal 5 and whose first argument matches
  the target. It resumes one record beyond the label. The original
  scripts have 172 labels, 65 jumps and 63 conditional jumps.
- `0x021961D4` stores the three event fields at +0x12, +0x14 and +0x16.
  `0x021955B8` checks the first and third fields, then calls the same
  label lookup with the second. All 46 active event targets resolve.
  The other nine event records clear all three fields.
- `0x02195D70` treats zero separately and looks up values 1 and 2 in a
  halfword table. The other 55 arguments match CIDs in `card_intid.bin`.
  The code calls `Card_GetInternalIdBit15` and `Card_IsTrap`.
- `0x021961F4` and `0x02196240` update individual flag bits. Positions
  3 and 4 also trigger additional state changes. The meanings of these
  flags and the event numbers remain open.
