# Character offsets and enemy status

One [CSV editor](../../tools/opponents.py) joins two members of
`Data_arc_pac/bin.pac` by row number. `character.bin` contains 301 bytes.
`enemystatus.bin` contains 301 little-endian records of 12 bytes each.
Keep rows 0 through 300 in order. A participant ID can map to a different
row when converted back, so the CSV uses the original row numbers.

## Edit and rebuild

From the repository root, after extracting the [PAC members](pac.md#build-a-rom-from-the-extracted-members),
run the export once. It refuses to overwrite a CSV.

```sh
python tools/opponents.py export extract/eur_pac/Data_arc_pac/bin extract/eur_pac/opponents.csv
python tools/configure.py eur --opponents extract/eur_pac/opponents.csv
ninja pac-sha1
```

For a reversible test, change row 3 from `offset_steps=1` to 2 and
`value_02=1380` to 1381. Leave the other columns unchanged and run
`ninja pac`. The output is `build/eur/pac/yugioh2011_eur.nds`. With
Unicorn installed, check the linked readers against the edited archive.

```sh
python tools/check_opponents.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --scan-ids
```

The check reports an offset of −32 and a value of 1381 for row 3.
Restore both CSV values and run `ninja pac-sha1` again. To switch back
to the extracted binary inputs, run `python tools/configure.py eur`.

## Change the number beside Narumi's trophy

Start from the [clean opponents CSV](#edit-and-rebuild). Keep the original
deck index and change only `value_02` in row 22 from 1330 to 1333.

```csv
22,1,1333,70,60,40,65,60,60,8577
```

```sh
ninja mod pac
python tools/check_opponents.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --scan-ids
python tools/check_deck_redirect.py build/eur/mod --status-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --status-rom build/eur/pac/yugioh2011_eur.nds
```

Restore 1330 and run `ninja pac-sha1`. The two `--status-rom` checks
require exactly this change in NitroFS. The [linked setter](../../src/main/duel_slot.c)
copies the halfword to `gDuelSetup.values[1]` at +0x2DE. The rest of the
captured setup, both opening hands under the fixed seed and the neighboring
encounter at row 23 are unchanged.

The [shop route in melonDS](cards.md#duel-narumi-from-the-shop) checks
the four digits beside the trophy before the duel. Narumi now shows
1333. Her name, deck label and nine extra cards remain visible. This
identifies one use of the field. Its effect on AI choices is unknown.

## CSV fields

Use unsigned decimal values. The limits on offsets and selectors follow
the European tables. The readers do not enforce those limits.

| Column | Storage | Evidence |
| --- | --- | --- |
| `row` | Status +0, u16 | Equals the zero-based row in every original record. |
| `offset_steps` | Character byte | 0–6. Overlay 3 multiplies the byte by −16. |
| `value_02` | Status +2, u16 | Shown [beside the trophy](#change-the-number-beside-narumis-trophy) for Narumi. Copied by both readers. A nonzero halfword at `gDuelSetup + 0x7AA` can trigger a second lookup via 0x0201ADA8 for mapped rows ≥113. |
| `selector_04` | Status +4, u8 | Zero on rows 0, 1 and 277. Use 1–176 elsewhere. The two readers handle it differently. |
| `value_05` through `value_09` | Status +5 through +9, u8 each | Five bytes copied in order. Their individual meanings remain open. |
| `cid_0a` | Status +10, u16 | All nonzero values resolve in the [card ID table](cards.md#edit-internal-ids-and-flags). The editor checks this against the active mapping, including `--card-ids`. The exact use of this reference is open. |

## Lookup paths

[`DuelProfile_ReadOpponentStatus`](../../src/main/opponent_status.c) at 0x0201AE84 calls
[`DeckList_GetParticipantRow`](../../src/main/deck_participants.c) at 0x0201A428 to map a participant ID. Rows 0
and 1 return a zero-filled record. Otherwise the file read starts at
12 times the mapped row. The output selector is the stored byte minus
one, except that row 78 uses 131 when flag 0x279A is set.

The [opponent record builder](../code_progress.md#duelist-records)
uses the adjusted selector for all 28 entries at +0x3C. It copies
`value_05` through `value_09` to the same five positions used by the
player's scaled weights. It also copies `cid_0a` into the marker field
of the named deck. The individual weight labels remain open.

The [opponent setter](../code_progress.md#partner-and-opponent-slots)
switches to `DuelProfile_ReadOpponentStatusByRow` at row 286.
This second reader at 0x0201ADDC takes an explicit row for the file
read. It also clears the destination and skips rows 0 and 1. It leaves
the selector zero unless the participant maps to rows 282–285, which
select 69, 89, 24 and 82 respectively. With the secondary lookup flag
set and explicit row 3, mapped row 112 leaves the value at +2 alone.
Rows 113 and 282–285 replace it with their own value at +2. The test
checks the nested read, both frees and restoration of the full 16-bit
mode, including a test with 0x5A01. `DuelProfile_ReadMappedValue`
clears the mode during the second lookup to prevent another nested read.

The calls at 0x0201AE0A and 0x0201AEB8 pass `/Bin/EnemyStatus.bin`,
the byte offset, length 12 and a temporary buffer to
[`RomFile_ReadRange`](../../src/main/duel_profile.c). The range reader
uses the supplied path directly, seeks from the start, flushes the
destination and returns the signed read result after closing the file.
It ignores the return values from open and seek. The replay supplies
the file location and intercepts the cache, lock and cartridge calls.
It checks DMA channel 2, the absolute source address, buffer, length
and synchronous request. Direct calls with the last row return 12
on success and −1 on lock failure, leaving the buffer intact on failure.

Overlay 3 at 0x02189DA8 loads `Bin/character.bin`. Both sides test bit 31
of the participant word and require a positive result from 0x02017E98.
On success the calls at 0x0218A578 and 0x0218A7F0 map the unmarked ID
with 0x0201A428. They store the scaled offset at +0x14 or +0x18 of the
display state. The fallback writes −16 without reading the table.

The [reader check](../../tools/check_opponents.py) ran on the base, mod
and 17 shifted links. Scanning all 65,536 unsigned 16-bit IDs reached
284 distinct rows. Starting from the [forward lookup](../code_progress.md#deck-participants-and-opponent-status) at 0x02019CA4,
rows 1 and 277 round-trip to 0 and rows 286–300 to 93. The explicit
reader can still use those later rows. The [deck filename index](cards.md#deck-filename-index)
has separate bounds.

The row 3 edit changed only character byte 3 and status byte 38.
The mod, `shift` and `shift-ov003` readers agreed on both values.
Restoring the CSV reproduced the original ROM. These checks supply
file data and heap storage, run `Save_GetVariable` with bit 2 at
`gStorySave + 0xD5` clear and set, and run the two
display lookups separately from rendering. The on-screen effect and
the status fields' influence on duel play remain unverified.
