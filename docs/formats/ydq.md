# YDQ duel questions

## Edit a text scenario

The [question tool](../../tools/ydq.py) exports 54 tutorial scenarios
from `tutorial.pac` and `ghost_rd.ydq` from `puzzle.pac`. These files
set up a duel. They are separate from tutorial commands and dialogue.
The other 16 puzzles have a binary `YQ` header and are skipped.

Start with the [PAC extraction](pac.md#build-a-rom-from-the-extracted-members).
Export once to a fresh directory, then check the unedited files.

```sh
python tools/ydq.py export extract/eur_pac/Data_arc_pac extract/eur_pac/questions
python tools/configure.py eur --questions extract/eur_pac/questions
ninja pac-sha1
```

Open `extract/eur_pac/questions/tutorial/tuto_field_13.lzydq.txt` as
UTF-8. For example, change `PlayerLP0=8000` to `PlayerLP0=7350` and
run `ninja pac`. The output under `build/eur/pac/questions/` uses the
original compression mode. Ninja repacks the affected PAC and the ROM.

- Keep every section, key, index and list count in its original order.
  Change values after `=` without adding spaces. Use decimal card IDs
  (CIDs) from [the card tables](cards.md). A card name after a tab and
  `//` is a comment. Edit or remove it when changing the CID.
- Use LF or CRLF. The writer accepts an optional UTF-8 BOM, converts
  the text back to CP932 and restores the final CRLF. Keep lines under
  255 encoded bytes including CRLF. Characters must round-trip in CP932.
- To edit a subset, mirror the extracted paths below `Data_arc_pac/`
  and append `.txt` to each selected filename. Rerun configure when
  adding or removing inputs. A [raw override](pac.md#edit-compressed-members)
  and a question file cannot supply the same member.

For standalone conversion, keep the original extension on the template.
The build command replaces an existing output file.

```sh
python tools/ydq.py export field.lzydq field.lzydq.txt
python tools/ydq.py build field.lzydq field.lzydq.txt extract/eur_pac/Data_arc_pac/bin2/card_intid.bin build/field.lzydq
```

### Accepted edits

The bounds below describe the writer. Runtime behavior at the extremes
has not been tested.

| Field | Accepted values |
| --- | --- |
| `Phase` | `Draw`, `DRAW`, `Standby`, `Main`, `MAIN1`, `Battle`, `End` |
| `PlayerLP0`, `PlayerLP1`, `Turn` | 1–65535 |
| `LimitTurn` | −1 or 1–65535 |
| Indexed `CardIn*` entries, `EquipAct*_SrcCardID` | A CID present in `card_intid.bin` |
| `_Face`, `_Turn`, `_DstPlayer` | 0 or 1 |
| Equipment `_Type` | `ONLYFACE` or `ONLYINTURN` |
| Equipment `_DstLocate`, `_Param` | 0–11 and 0–65535 respectively |

## Verified BYYP layout

All 54 `.lzydq` members use LZ10. They contain 45 distinct texts.
The uncompressed `ghost_rd.ydq` uses the same text layout. Each starts
with `[DUEL QUESTION]`, has sections for players 0 and 1 and ends with
`[Equipment]` and `[END]`. Three tutorials also include players 2 and 3.
All 4,691 indexed card entries and five equipment source IDs resolve in
the original CID table.

Overlay 3's reader at 0x0219B550 distinguishes binary `YQ` from text at
0x0219B580. Its text loop at 0x0219C058 reads up to and including LF.
When the byte count reaches 255 the loop terminates without dispatching
that line. The longest original line is 74 bytes including CRLF.

- At 0x0219B918 the reader matches `PlayerLP`, reads the player digit
  at +8 and parses the number at +10. At 0x0219B946 it matches `Phase`
  and dispatches on the first letter of the value. The original files
  use only `Draw`, `DRAW`, `Main` and `MAIN1`. The additional spellings
  use the S, B and E branches.
- At 0x0219B992 it matches `CardIn` and branches by zone. The hand
  and deck branches at 0x0219B9C0 and 0x0219BA36 skip the unindexed
  count line and read indexed values at +16. Both append cards in
  file order. Sorting the lines can change the duel.
- The counts and index sequences do not always agree. For player 0,
  `tuto_field_15` starts the deck at 001. `tuto_field_21` skips hand
  index 002 and lists 35 deck cards under a count of 34.
  `tuto_field_26` lists five hand cards under a count of four.
  `tuto_field_reset25` lists three hand cards under a count of one
  and six player 1 graveyard cards under a count of zero.
  `tuto_field_reset28` lists two hand cards under a count of five.
  The converter preserves these discrepancies.

## Verification and limits

All 55 UTF-8 exports produced the original CP932 bytes. With the other
PAC converters enabled, all 73 archives matched byte for byte and the
ROM passed SHA-1. A separate test changed life points in both a tutorial
and the uncompressed puzzle and changed one tutorial deck CID. Only
the two selected members changed. Restoring each input rebuilt one
question and one PAC and recovered the original ROM hash.

**Open.** The effect of changes on scripted tutorial steps, equipment
semantics and the behavior of edited scenarios in a duel still need
runtime verification.
