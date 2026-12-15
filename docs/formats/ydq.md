# YDQ duel questions

## Edit a text scenario

The [question tool](../../tools/ydq.py) exports 54 tutorial scenarios
from `tutorial.pac` and `ghost_rd.ydq` from `puzzle.pac`. These files
set up a duel. They are separate from tutorial commands and dialogue.
For the other 16 puzzles, use [binary puzzle JSON](#edit-a-binary-puzzle).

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

The [transition test](../shift.md#tutorial-duel-dispatch) runs the linked
reader for all 25 initial fields. The phase at 0x0229DD14 + 0x48 and
the two life totals at 0x0229AC94 and 0x0229AC94 + 0xB3C agree with the
text. Commands `0x56` and `0x8056` carry the indexed hand sizes, including
five for player 0 in field 26 despite the declared four.

In a separate `shift-ov003` run, rebuilding an in-memory copy of
`tuto_field_20.lzydq` with `PlayerLP0=2350` and `Phase=Main` changed
the first player's life from 2000 to 2350, left the second at 2000
and changed the phase from 0 to 2. The last queued command changed
from 10 to 12. Three further copies of fields 21, 22 and 23 with
`Standby`, `Battle` and `End` selected phases 1, 3 and 5 and queued
11, 13 and 15 respectively. The text reader skips phase 4. These
checks exercised the reader with engine notifications intercepted.

**Open.** The effect of changes on scripted tutorial steps, equipment
semantics and the behavior of edited scenarios in a duel still need
runtime verification.

## Edit a binary puzzle

The 16 binary records in `puzzle.pac` comprise ten `2011_tume` puzzles,
five `wrgp` setups and `null.ydq`. Export them from the
[extracted members](pac.md#build-a-rom-from-the-extracted-members).
This command adds JSON files beside any existing text exports. It
refuses to overwrite a previously exported puzzle.

```sh
python tools/ydq.py export --binary extract/eur_pac/Data_arc_pac extract/eur_pac/questions
python tools/configure.py eur --questions extract/eur_pac/questions
ninja pac-sha1
```

Open `extract/eur_pac/questions/puzzle/2011_tume03.ydq.json`. To start
the first player at 650 LP, change the first `lp` from 100 to 650.
To move a card between lists, cut its decimal CID from one array and
insert it into the other. Run `ninja pac` after saving. The
[binary writer](../../tools/yq.py) rebuilds the masks and counts from
the arrays. It checks every CID against `bin2/card_intid.bin`.

For standalone use, the template selects the binary format. Choose
a separate output file. The build command replaces an existing output.

```sh
python tools/ydq.py export --binary puzzle.ydq puzzle.ydq.json
python tools/ydq.py build puzzle.ydq puzzle.ydq.json extract/eur_pac/Data_arc_pac/bin2/card_intid.bin build/puzzle.ydq
```

### Puzzle JSON

Keep both entries in `players`, in player order. Use integer values,
including 0 and 1 for the field bits. Each player has these fields.

| Field | Accepted edits |
| --- | --- |
| `lp` | 1–65535 |
| `field` | One record per occupied slot. Add or remove records to place or clear cards. |
| `hand`, `deck` | Ordered CID arrays, up to 60 cards combined |
| `extra` | Up to 15 CIDs |
| `graveyard`, `banished` | Up to 75 CIDs each |

A field record has a unique `slot` from 0 to 10, a `cid`, the `face`
and `turn` bits, an `owner` player number, an array of `flags` and
a `param` field. Use `null` for no parameter. Zero writes an explicit
four-byte parameter. The writer sorts field records by slot and
preserves the order of every CID list, including duplicate cards.

The `actions` array uses the three types found in BYYP. Each action
has `type`, `dst_player`, `dst_location` and a 16-bit `param`.
`ONLYFACE` takes `src_cid`. `EQUIPMENT` and `CAPTURED` take `src_player`
and `src_location`. Players are 0 or 1 and locations are 0–11.

The list limits and the maximum of three actions are writer limits.
The game may impose other constraints on edited setups. The tool does
not check duel legality, card effects or whether a solution still exists.

## Verified binary layout

All integers are little-endian. Overlay 3's reader at 0x0219B580
checks the two bytes `YQ`. At 0x0219B598 it selects phase 2 and reads
the two 16-bit LP values from offsets 2 and 4. Player 0's record starts
at offset 6. Player 1's record follows immediately.

Each player record starts with a 16-bit mask. The loop at 0x0219B632
visits the set bits from low to high. Bits 0–10 each contribute one
field card. The other bits each contribute a byte count and that many
16-bit CIDs. Empty lists have no mask bit or count byte. The dispatch
table at 0x0219B74E selects the following destinations, which agree
with the counters updated by the text reader.

| Bit | JSON array | Binary branch | Player counter | Original cards |
| --- | --- | --- | --- | ---: |
| 11 | `hand` | 0x0219B758 | +0x0C and +0x10 | 48 |
| 12 | `extra` | 0x0219B778 | +0x18 | 36 |
| 13 | `deck` | 0x0219B78C | +0x10 | 141 |
| 14 | `graveyard` | 0x0219B7A2 | +0x14 | 60 |
| 15 | `banished` | 0x0219B7BE | +0x1C | 4 |

### Field attributes

Each field card stores a 16-bit CID and one attribute byte. The reader
at 0x0219B646 selects a 20-byte runtime record by slot. Comparing its
writes with the text branches at 0x0219BC1C–0x0219BDCE gives the
following mapping.

| Bit | Meaning |
| --- | --- |
| 0 | `face` at record +8 |
| 1 | `turn` at record +6 |
| 2 | Owner differs from the current player. Also sets bit 0 at +16 for slots 0–4. |
| 3 | `PARTICULAR`, mask 0x20 at +16 |
| 4 | `SPECIALSUMMONED`, mask 0x10 at +16 |
| 5 | `TRAPMONSTER` for slots 0–4, `CAPTURED` for slots 5–10 |
| 6 | A 32-bit parameter follows the attribute byte. The reader copies it to +12. |
| 7 | Absent in BYYP and rejected by the converter |

The 74 original field cards use attribute bytes 0, 1, 2, 3, 5 and 17.
Bits 3, 5 and 6 are supported from the reader and synthetic tests.

### Actions

At 0x0219B7F6 the reader consumes a byte count and seven bytes per
action. It copies the low nibble of the first byte to the type field,
then reads three 16-bit words for source, destination and parameter.
The destination packs player in the low byte and location in the
high byte. The source can hold a CID or the same pair of bytes.
The text branches beginning at 0x0219BE08 write those same fields.
The type comparisons at 0x0219BF98, 0x0219C002 and 0x0219C038
identify codes 3, 10 and 12 respectively. The 14 original actions
contain ten `ONLYFACE`, three `EQUIPMENT` and one `CAPTURED`.

### Binary verification

All 16 JSON files reproduced their original members. With all 71
questions and the other PAC converters enabled, all 73 archives
matched byte for byte and the ROM passed SHA-1. In a separate test,
changing LP, moving a deck card to the hand, adding a graveyard card
and flipping one field bit grew a puzzle by three bytes. Reversing
the field array left slot order intact. Only the selected puzzle
changed. Restoring it rebuilt one question and one PAC and recovered
the original ROM hash.

**Open.** Runtime behavior of modified puzzles and the meaning of
individual action parameters still need in-game testing.
