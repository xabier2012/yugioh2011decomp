# Japanese RPG script message lists

`RPG_SCRIPT_J.pac` contains 97 pairs of [`.lzws` scripts](rpg_ws.md) and `.lzmes`
message lists. Both members of each pair use LZ10 compression.
The lists here are separate from the [localized RPG messages](rpg_text.md).

## Edit a script message

Start with the [extracted PAC members](pac.md#build-a-rom-from-the-extracted-members).
Export once to a new directory and check that the original ROM rebuilds.

```sh
python tools/rpg_mes.py export extract/eur_pac/Data_arc_pac extract/eur_pac/rpg_mes
python tools/configure.py eur --rpg-mes extract/eur_pac/rpg_mes
ninja pac-sha1
```

Edit a file such as `extract/eur_pac/rpg_mes/RPG_SCRIPT_J/s_0010.lzmes.jsonl`
and run `ninja pac`. The output is `build/eur/pac/yugioh2011_eur.nds`.
Each UTF-8 line contains one object. Here is a synthetic example.

```json
{"id": 1, "text": "ABC\\nDEF"}
```

* Keep each ID exactly once, starting at **1**. The writer uses the
  original list in the archive as the count and emits rows in ID order.
  Keep empty strings as rows. Empty lists have zero rows.
* The example stores a literal backslash followed by a lowercase n.
  Preserve the spelling of `\\n` and `\\N` in JSON. Both occur in the
  original data. The writer rejects actual line breaks, double quotes,
  NULs and characters that do not round-trip through CP932.
* A subset of the JSON Lines files is sufficient. Keep the
  `RPG_SCRIPT_J/` subdirectory and rerun configure after adding or
  removing files. You can combine this option with `--lz` for different
  members, including the companion script.

## Verified layout

After decompression, 93 lists are empty. Their compressed form is the
four bytes `10 00 00 00`. The remaining lists contain 325 records,
including 63 with an empty string.

| Member | Records | Uncompressed bytes |
| --- | ---: | ---: |
| `__kishida_test.lzmes` | 32 | 726 |
| `debug_bustup_test.lzmes` | 84 | 2,664 |
| `debug_map_o.lzmes` | 60 | 1,117 |
| `s_0010.lzmes` | 149 | 3,559 |

Each record has six ASCII decimal digits, a colon, an opening double
quote, CP932 text, a closing double quote and CRLF. Even the last record
ends with CRLF. There is no trailing NUL or padding. Exporting and
rebuilding all 97 members reproduces the compressed bytes in BYYP.

## Requests from the story path

The [request replay](rpg_ws.md#replay-file-requests) writes each of the
97 script paths into the 32-byte field at `gStorySave + 4` in isolation.
With no previous script loaded, case 4 at 0x0216B0BC calls
`Save_GetStoryData` at 0x0216B1C4. The test traces the message request,
restores the registers at the reader entry and resumes at its return
address to trace the script request. It stops before either payload.

| Overlay 28 flag | Message request for `data/crs01.ws` | Script request | Distinct message paths |
| --- | --- | --- | --- |
| 0 | `/RPG_SCRIPT_J/crs01.LZmes` | `/RPG_SCRIPT_J/crs01.LZws` | 97 |
| 1 | `/Data/RPG_SCRIPT_J/crs.LZmes` | `/Data/RPG_SCRIPT_J/crs01.ws` | 40 |

The subtraction at 0x02166A98 removes six bytes before appending
`.LZmes`. In direct mode the incoming extension is only `.mes`, so
two characters of the stem disappear. The test forces both flag values.
Whether direct mode occurs during normal play remains open.

In a separate RAM experiment, changing byte 9 of the [EX path](save.md#new-game-ex-story-reset)
at 0x02187FC8 from `1` to `2` changed the saved name and both PAC requests
to `crs02`. The direct message request stayed the same. Restoring the
original 16-byte source reproduced the original path. Both scripts
repack byte for byte and both message lists are empty. The experiment
supplied the resulting story section to case 4 separately from the title.

## Reader evidence and open questions

In overlay 31, the script loader at `0x0216AD84` derives a message path
and calls `0x02166A7C` to replace the final six bytes with `.LZmes`
(string at `0x02186718`). It calls the message reader at `0x0216AC20`
before loading the companion script. The reader obtains the decompressed
size via `0x02016C30`, which reads the first word and shifts it right
by eight bits for compressed paths.

The loop at `0x0216AC70` scans backwards. At LF it clears the line
ending and the preceding closing quote. It looks for a colon followed
by a double quote. On the first match it parses the preceding six
digits and allocates four bytes per entry using this final ID. It
then stores pointers to the text in descending slots, without parsing
the remaining IDs. This is why the writer requires consecutive IDs and
a predictable record order.

Which lists appear during normal play, the rendering of the two kinds
of backslash escapes and any display limits remain open.
