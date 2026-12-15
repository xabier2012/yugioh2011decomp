# RPG minimap projection

The 60 rows of `Data_arc_pac/bin.pac/rader_map.bin` set the origin and
scale of markers on the RPG minimap. Keep the spelling `rader` in paths.
The map graphics live separately in `RPG2D_RA.pac`.

## Edit a map

After [extracting the archives](pac.md), export once. The exporter
refuses to overwrite a CSV. Enable the table and test the unedited build.

```sh
python tools/rader_map.py export extract/eur_pac/Data_arc_pac/bin/rader_map.bin extract/eur_pac/rader_map.csv
python tools/configure.py eur --rader-map extract/eur_pac/rader_map.csv
ninja pac-sha1
```

Keep the keys in their original order. For example, change the
`origin_x` field of `bad01_r` from 80 to 81. Run `ninja pac` to build
the edited ROM. With Unicorn installed, run the linked reader against it.

```sh
python tools/check_rader_map.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

This edit changes only byte 12 of the member. For the checker's test
position, the horizontal coordinate drops from 765248 to 764384 in Q12
units. The vertical coordinate stays fixed. Restore 80 and run
`ninja pac-sha1` again. To switch back to binary inputs, run
`python tools/configure.py eur` and `ninja pac-sha1`.

## Verified layout

In BYYP, overlay 31 loads `/bin/rader_map.bin` in `0x02169ec4`.
The literal at `0x0216a0c8` points to the path at `0x02186af0`.
The reader takes the length of `azi01_r` (seven) to compute the
comparison length, first numeric offset and 16-byte stride. All numeric
fields are little-endian signed halfwords.

| Offset | CSV column | Meaning |
| --- | --- | --- |
| 0 | generated | Search count 60 in record zero. Subsequent values equal the row index, 1 through 59. |
| 2 | `key` | Seven ASCII bytes followed by a zero. The first matching prefix wins. |
| 10 | `divisor` | Shared divisor for both axes. Larger values bring markers closer to the center. |
| 12 | `origin_x` | Origin subtracted from the horizontal world coordinate. |
| 14 | `origin_z` | Origin subtracted from the other world coordinate. |

[The converter](../../tools/rader_map.py) regenerates the count and
indices and requires 60 unique keys shaped like `bad01_r`, signed
16-bit origins and positive divisors. BYYP uses divisors from 100 to
550. Keep values near the original range to avoid moving markers off
the map. The lookup ignores the later indices. Other uses remain open.

## Verified projection and limits

The lookup writes the divisor twice at `0x021bca08 + 0x9c` and
`+0xa0`, then both origins shifted left by 12 at `+0xa4` and `+0xa8`.
Missing keys leave a divisor of 100 and zero origins. Both
`0x0216a1e0` and `0x0216a2f8` read position components at offsets
`0x24` and `0x2c`. With coordinates in Q12, each output is

```text
(center << 12) + 96 * trunc_toward_zero((coordinate - (origin << 12)) / divisor)
```

The centers are 200 horizontally and 56 vertically. The
[ARM check](../../tools/check_rader_map.py) pairs each key with its
`ader.lzncgr` suffix in the graphics archive, supplies the member
at the file load and runs the linked string comparisons and projection
at `0x0216a2f8`. It checks all 60 keys and a missing key with world
coordinates `(0x12345, -0x11345)` on the base, mod and 17 shifted links.
Sprite setup, rendering and actual movement in the area remain untested.
