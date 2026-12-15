# Tutorial dialogue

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
