# Talk messages in bin.pac

Each language in the European release has four Talk files in
`Data_arc_pac/bin.pac`. One editable table supplies all four.

## Editing

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Export once to a new directory. Add `--language s` to the export command
to select just Spanish.

```sh
python tools/talk.py export extract/eur_pac/Data_arc_pac/bin extract/eur_pac/talk
python tools/configure.py eur --talk extract/eur_pac/talk
ninja pac-sha1
```

Edit `talk_s.jsonl` and run `ninja pac`. The output ROM is
`build/eur/pac/yugioh2011_eur.nds`. Reconfigure after adding or removing
a language. Languages without a JSON Lines file keep their extracted members.
Keep the original index and message files in the extraction directory.

Each UTF-8 line contains one object, for example
`{"id": 56, "text": "Hello!\nReady?"}`. Supply every ID from 0 through
5011 exactly once, including empty strings. Line order is free.
The game files use CP932 for Japanese (`j`), CP949 for Korean (`k`) and
CP1252 for English, German, French, Italian and Spanish (`e g f i s`).
The tool rejects embedded NULs, lossy conversions and strings exceeding
the 2,048-byte read buffer including the terminator. The longest original
text is only 92 bytes before termination. The buffer limit does not
guarantee that text fits on screen or that the font contains each glyph.

**Korean edits change the index.** In BYYP, offsets 2080 through 5012
in `talkost_k.bin` are one byte ahead of the actual string boundaries.
The final offset is 82,482 for an 82,481-byte file. Export follows the
NULs to avoid splitting multibyte characters. If the encoded text file
is unchanged, the build preserves the validated original offsets.
Changing any Korean text rebuilds the entire index from actual byte
positions. Reverting the edits restores the original index.

## Layout and evidence

In [card.c](../../src/main/card.c), `Talk_Load` (0x0202b9f8) loads all
four tables. `Talk_GetMessage` (0x0202ba4c) returns a pointer into loaded
text or reads two consecutive offsets and copies their difference in
bytes into the shared text buffer. Each `talkost_*.bin` has 5,013
little-endian u32 offsets, starting at zero and including an end offset.
Each `talkmsg_*.bin` holds 5,012 consecutive NUL-terminated strings without
padding.

`Talk_GetCategoryMessage` adds the second u16 in the category header
(28) to its argument. `Talk_GetGroupMessage` uses ID
`56 + 28 * group + entry`. The first 56 messages are outside the group
tables. The remaining 177 groups each have 28 entries.

The following rules reproduce both auxiliary files for every BYYP language.
They describe observed data. The runtime use of the duplicate lists and
the reason for the Korean offset discrepancy remain open.

* `talksame_*.bin` holds 28 rows of 177 bytes, one row per entry.
  Groups 0–98 except 7 and 22 participate, plus group 115 in English.
  Other groups have value 0xff even when their messages contain text.
  Within a row, each participating group stores the largest participating
  group number with identical text. Empty strings participate too.
* `talkcat_*.bin` starts with three little-endian u16 values (6, 28, 177).
  Each of the next 28 rows lists the distinct group numbers from the
  corresponding duplicate row in ascending order, padded with 0xff to
  177 bytes. A final row contains only 0xff.

Export validates the index and both auxiliary files. Rebuilding the seven
unedited tables reproduces all 28 members byte for byte. To check a change
to duplicate handling, give one group a unique string in a shared row and
check its own group number appears in both regenerated tables.
