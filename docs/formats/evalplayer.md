# EvalPlayer profile adjustments

[Overlay 3](../../src/ov003/evalplayer.c) uses
`Data_arc_pac/bin.pac/evalplayer.bin` to update five consecutive
[profile bytes](save.md#profile). [The editor](../../tools/evalplayer.py)
rebuilds the whole table from CSV without a binary template.

## Edit and preview

After [extracting the archives](pac.md), export once. The exporter
refuses to overwrite a file. Try the first selector on a new profile.

```sh
python tools/evalplayer.py export extract/eur_pac/Data_arc_pac/bin/evalplayer.bin extract/eur_pac/evalplayer.csv
python tools/evalplayer.py preview extract/eur_pac/evalplayer.csv 1 20 20 20 20 20
python tools/configure.py eur --evalplayer extract/eur_pac/evalplayer.csv
ninja pac-sha1
```

The CSV header is `row,delta_22,delta_23,delta_24,delta_25,delta_26`.
Keep the first column in order, from 0 to 159. Each other column holds
a signed decimal change for the profile offset named in hexadecimal.

Change the first data line from `0,4,-2,-1,0,-1` to `0,3,-1,-1,0,-1`.
Repeat the preview. The result changes from (24, 18, 19, 20, 19) to
(23, 19, 19, 20, 19). Build the edited ROM, then run the
[linked reader check](../../tools/check_evalplayer.py) with Unicorn installed.

```sh
ninja pac
python tools/check_evalplayer.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

Only the first two member bytes change, from `JD` to `IE`.
Restore the original line and run `ninja pac-sha1`. To use binary
inputs again, run `python tools/configure.py eur` and `ninja pac-sha1`.
The CSV option also works alongside [the minimap editor](rader_map.md).

## Verified layout and behavior

The 1,120-byte member has 160 rows of five ASCII letters followed by
CRLF. The reader subtracts `F` from each letter. BYYP uses `A` through
`K` (−5 through +5) and every row sums to zero. The editor enforces
both properties. The ARM code instead checks the five resulting values.
If any falls outside 5 through 40 inclusive, all five bytes stay unchanged.
New profiles start with 20 in each slot.
Main reads the same five bytes in
[`DuelProfile_GetWeights`](../code_progress.md#duel-profile-weights-and-status-reads).
It applies two capped bonuses to produce a separate five-byte output.

The call at 0x0215A130 takes an unsigned halfword from the buffer
filled through 0x02010110. The argument selects a zero-based row.

```text
row = 32 * (selector // 40) + (selector % 40) - 1
byte_offset = 7 * row
```

Selectors 1 through 192 and 200 point inside the file. The mapping
overlaps. For example, 40 and 32 both read row 31, while 33 and 41
both read row 32. The preview rejects selectors outside the table.
The reader has no explicit bounds check.

The ARM check supplies the member at `File_Load` and intercepts
`Heap_Free`. It verifies the five byte addresses read for each of the
193 in-range selectors, the resulting values and adjacent guard bytes.
For each nonzero delta it tests a result exactly on its limit and one
step beyond, for 1,160 boundary cases on the original table.

## Open questions

The input domain above describes address arithmetic. Which selectors
actually occur in play, the labels of the five fields and when changes
reach backup memory still need verification.
