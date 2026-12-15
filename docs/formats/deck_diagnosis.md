# Deck diagnosis by card ID

The [CSV editor](../../tools/deck_diagnosis.py) rebuilds
`Data_arc_pac/bin.pac/deckdiagnosis.bin` from 4,305 rows. Each row
selects weighted counters and contributes a score to the deck total.

**Search limit.** Both BYYP readers stop at CID 9401, row 4287 counting
from zero. A request for 9401 uses its data. A request for 9448 exits
without a contribution. Keep all 17 rows after 9401 for an exact rebuild.
Changing those rows alone cannot affect these searches.

## Edit and rebuild

After [extracting the PACs](pac.md#build-a-rom-from-the-extracted-members),
export once to a new CSV. The exporter refuses to overwrite an existing
file. Keep the header and ascending CID order.

```sh
python tools/deck_diagnosis.py export extract/eur_pac/Data_arc_pac/bin/deckdiagnosis.bin extract/eur_pac/Data_arc_pac/bin2/card_intid.bin extract/eur_pac/deck_diagnosis.csv
python tools/configure.py eur --deck-diagnosis extract/eur_pac/deck_diagnosis.csv
ninja pac-sha1
```

Change the final field for CID 3401 from 75 to 80. Run `ninja pac`.
With Unicorn installed, pass the resulting image to the linked readers.

```sh
python tools/check_deck_diagnosis.py build/eur/mod build/eur/shift --rom build/eur/pac/yugioh2011_eur.nds
```

Build both links with `ninja mod shift` first if needed. In BYYP this
edit changed only ROM byte 0x0321C015. Both readers reported
`CID 3401 contributes 80` on both links. Restore 75 and run
`ninja pac-sha1`. The unedited table also passed together with
`--battle-effects` and `--card-ids`. Run `python tools/configure.py eur`
to switch back to binary inputs.

## Row layout

The member has 47,355 bytes with no header or padding. All CSV fields
are decimal integers. The editor uses the ranges observed in BYYP.

| Byte offset | Columns | Meaning |
| --- | --- | --- |
| 0–1 | `cid` | Little-endian card ID. The list must match all CIDs with a nonzero [internal ID](cards.md#internal-ids). |
| 2–5 | `a100,a75,a50,a25` | Indices 1–95 in group A, or 255 to skip a slot. |
| 6–9 | `b100,b75,b50,b25` | Indices 4–111 in group B, or 255 to skip a slot. |
| 10 | `score` | Unsigned addition to the running total. Original values range from 0 to 100 in steps of five. |

The column suffix gives the amount added to the selected counter.
For example, the original CID 3401 adds 100 to A[24], 100 to B[45]
and 75 to B[56]. A skipped slot leaves the weights of later slots
unchanged. Repeated indices contribute more than once. The group names
are local labels. The on-screen meaning of individual counters, the
suitability of unused indices within these ranges and the final
recommendation rules remain open.

## Linked readers

| Operation | Overlay 44 | Overlay 45 |
| --- | --- | --- |
| Enter diagnosis | 0x0214EE3C | 0x0214EE14 |
| Open `/bin/deckdiagnosis.bin` | 0x0214EE8C | 0x0214EE4C |
| Seek to row number × 11 | 0x0214F024 | 0x0214EFEC |
| Read 11 bytes into SP + 0xC4 | 0x0214F040 | 0x0214F008 |
| Start weighted loop | 0x0214F094 | 0x0214F050 |
| Store updated score | 0x0214F0F8 | 0x0214F0B8 |

The cache flush covers 12 bytes. Each file read still consumes 11.
The reader compares the requested CID before testing the stop value
0x24B9. Both use weights 100, 75, 50 and 25. Overlay 45 also updates a
second copy of group A during this loop.

The [linked check](../../tools/check_deck_diagnosis.py) loads each
overlay separately and supplies a synthetic first deck slot. It runs
the original open and seek code with hooks for file lookup, cache flush
and read. It checks every read offset and size during searches for the
first two cards, 9401 and the last card. It then feeds all rows directly
through the accumulation block and compares every counter and the
score sum (265240 originally). That sum is a test over the entire table.
The real deck does not contain all 4,305 cards.

Both routines passed on the base, mod and 17 shifted links. Separate
changes in emulated RAM on the shifted link moved the stop to 9400,
changed weight 100 to 99 or omitted the duplicate group A write. The
test rejected all three. It stops before card classification and does
not exercise the diagnosis screen.
