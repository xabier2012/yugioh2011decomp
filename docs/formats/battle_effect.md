# Battle effects by card ID

`Data_arc_pac/bin.pac/battleeffect.bin` contains 5,648 bytes without a header.
The [editor](../../tools/battle_effect.py) exports one CSV row per CID.
Keep the gaps in the [card ID space](cards.md#internal-ids) and the original row order.

## Edit and rebuild

After [extracting the PACs](pac.md#build-a-rom-from-the-extracted-members),
export the table once. The exporter refuses to overwrite an existing CSV.

```sh
python tools/battle_effect.py export extract/eur_pac/Data_arc_pac/bin/battleeffect.bin extract/eur_pac/battle_effects.csv
python tools/configure.py eur --battle-effects extract/eur_pac/battle_effects.csv
ninja pac-sha1
```

Both columns use decimal integers.

| Column | Meaning | Verified range |
| --- | --- | --- |
| `cid` | Row key, implicit in the binary | 3801 through 9448 inclusive |
| `effect` | Unsigned byte selecting a group of graphics | 1, 2, 4, 5, 6, 7, 9, 11, 13, 14, 15, 16, 18, 19, 27, 28, 29, 30, 31 |

Change the first data row from `3801,16` to `3801,31` and run `ninja pac`.
With Unicorn installed, check the selected code and resource names against
the edited ROM. The optional `--rom` supplies files to the linked code.

```sh
python tools/check_battle_effect.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

The check reports `CID 3801 selects se1031`. Restore `3801,16` and run
`ninja pac-sha1`. To switch back to binary inputs, run
`python tools/configure.py eur`. The unedited CSV also passes
`ninja pac-sha1` together with [`--opponents`](opponents.md).

## Evidence from overlay 3

**Verified.** At 0x0218BF24 the reader seeks to `cid - 0x0ED9` and
reads one byte. Outside 0x0ED9–0x24E8 it returns 1 without opening the
archive. The [linked check](../../tools/check_battle_effect.py) probes
all 5,648 offsets and both boundaries. It runs the game's seek code
and substitutes file lookup, cache flush and the cartridge read.

The caller at 0x0218BFC8 resolves the CID at 0x0218C38C first. CIDs
0x0F47, 0x0F49 and 0x0F82 take a replacement CID from the low 14 bits
of a field record. With a nonnegative player and position, a clear
[internal ID bit 15](cards.md#internal-ids) and a clear slot flag
(bit 10 at +4) substitute 0x1362. The check tests both sides with
synthetic field records and changes the flags in emulated RAM.

The caller stores the byte at `state + 0x2C4 + 4 * side` and returns
word `effect - 1` from 0x022937A4. The allowed codes above map to
indices 0 through 18 in order. A zero input CID bypasses the file,
stores 1 and returns index 18. The empty slot and a file byte of 1
therefore have different return values.

The loader at 0x0218B994 adds 1,000 to the stored code on its normal
path. The test runs its six filename formatters and checks every name
against `Data_arc_pac/duel2d/BattleEffect.pac`. Each group has NCER,
NANR, NMCR, NMAR, NCGR and NCLR members. The original byte table uses
18 codes. Group 31 also exists and the loader can request it separately
via the branch at 0x0218BA40.

The sample edit changed only ROM byte 0x03216200. The selector returned
index 18 for CID 3801 in `mod`, `shift` and `shift-ov003`. The original
index was 11. All 19 links passed with the unmodified data.

**Open.** The checker skips graphics allocation and drawing. The
appearance and timing of the edited effect in a live duel remain untested.
