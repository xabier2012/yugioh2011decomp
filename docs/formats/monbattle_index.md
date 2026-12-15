# Battle monster index

The [editor](../../tools/monbattle_index.py) converts
`Data_arc_pac/bin.pac/monbattle_index.bin` to a two-column CSV.
The original sequence can also be derived from the filenames in
`BattleMonster1.pac`, `BattleMonster2.pac` and `BattleMonster3.pac`
under `Data_arc_pac/duel2d`.

## Edit and rebuild

Start with the [PAC extraction](pac.md#build-a-rom-from-the-extracted-members).
Export once to a new file. The exporter refuses to overwrite an existing CSV.

```sh
python tools/monbattle_index.py export extract/eur_pac/Data_arc_pac/bin/monbattle_index.bin extract/eur_pac/Data_arc_pac/bin2/card_intid.bin extract/eur_pac/monbattle_index.csv
python tools/configure.py eur --monbattle-index extract/eur_pac/monbattle_index.csv
ninja pac-sha1
python tools/monbattle_index.py audit build/eur/pac/yugioh2011_eur.nds
```

Keep the header `slot,cid`, consecutive slots 0 through 2559 and
the initial `0,0` row. Use nondecreasing decimal CIDs from
[`card_intid.bin`](cards.md#edit-internal-ids-and-flags) in the remaining
rows. When combined with `--card-ids`, Ninja checks the generated ID table.
The builder checks structure and membership. Run `audit` separately to
compare the result with the graphics in the same ROM.

For a reproducible mismatch, change `1,3801` to `1,3808` and run
`ninja pac`. With the other BYYP inputs unchanged, only ROM byte
0x0320B604 changed, from 0xD9 to 0xE0. The audit reported 3808 instead
of 3801 at slot 1. Restore the original row and rerun `ninja pac-sha1`
and the audit. This also passed with `--card-ids`, `--battle-effects`
and `--deck-diagnosis` enabled together.

## Verified layout

The 5,122 bytes consist of a little-endian 16-bit count of 2,560
followed by that many 16-bit values. The first entry is zero. There
are 2,556 distinct nonzero CIDs, including nine traps and no spells.
The filename audit counts one slot per standalone image and one per
complete left/right pair, then sorts the result numerically.

| Graphics for one number | Numbers | Files | Slots |
| --- | ---: | ---: | ---: |
| Standalone only | 2,277 | 2,277 | 2,277 |
| Left and right only, including 0000 | 277 | 554 | 277 |
| Standalone plus both sides | 3 | 9 | 6 |
| Total | 2,557 | 2,840 | 2,560 |

This reproduces every position. CID 6314 occurs at slots 905 and 906,
8083 at 1784 and 1785, and 9392 at 2539 and 2540. There is no field
distinguishing the two copies. The zero entry corresponds to
`0000_l.lz5bg` and `0000_r.lz5bg`.

## Graphics selection

With Unicorn installed, exercise the linked code and use the rebuilt
ROM as the source of the file lookup results.

```sh
ninja mod shift-ov003
python tools/check_battle_effect.py build/eur/mod build/eur/shift-ov003 --rom build/eur/pac/yugioh2011_eur.nds
```

Overlay 3 at 0x0218C448 calls the [field CID resolver](battle_effect.md#evidence-from-overlay-3)
and chooses archive 1 below 6400, 2 below 8000 and 3 otherwise.
The helper at 0x0218C384 returns zero. The active branch tries
`<cid>_L.LZ5bg` or `<cid>_R.LZ5bg` first, then `<cid>.LZ5bg`.
If both probes fail it formats `0000_L.LZ5bg` or `0000_R.LZ5bg`
in archive 1. The function returns 1 only for side zero with a
successful standalone lookup. Side-specific graphics take priority
for all three duplicated CIDs.

The [test](../../tools/check_battle_effect.py) checks both sides of
all 4,305 card IDs across 19 links. Tokens 3911, 3913 and 3970 use a
synthetic field slot containing CID 3801. The test supplies file sizes
at `RomFile_Lookup` and checks the probe sequence, final path and return
value. Forcing archive 2 for high CIDs in emulated `shift-ov003` RAM
failed at CID 8000.

**Open question.** The selector receives a CID directly. No direct
reference to `monbattle_index.bin` was found in the linked ARM9 code.
The filename correspondence alone does not establish a runtime reader
or a visible effect from editing the index.
