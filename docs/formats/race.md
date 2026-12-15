# Race roads and gimmicks

The 42 `raceroaddatatblNN_MM.lzbin` members of `Data_arc_pac/RACE.pac`
hold 9,691 records. The six courses numbered 01–06 contain 3, 2, 19, 11,
3 and 4 tables respectively. The seven [gimmick tables](#edit-gimmick-tables)
in the same archive use a separate JSON editor.

## Edit a road

Start with [extracted PAC members](pac.md). Export to a fresh directory.
The [converter](../../tools/race_road.py) refuses to overwrite a CSV.

```sh
python tools/race_road.py export extract/eur_pac/Data_arc_pac/RACE extract/eur_pac/roads
python tools/configure.py eur --race-roads extract/eur_pac/roads
ninja pac-sha1
```

Keep the filenames, header, member names, zero-based indices and record
counts. Each row has 18 signed 32-bit decimal values in storage order.
Edit the CSV and run `ninja pac`. Run `ninja pac-sha1` after restoring the
original values. You can enable a subset of the CSVs. Rerun configure when
adding or removing files and include any other editor options to keep.
A raw `--lz` input for the same member conflicts with the CSV.

## Verified layout and open questions

The LZ11 stream decodes to consecutive 72-byte records without a header.
All fields below are little-endian triples of 32-bit words. The CSV keeps
the stored integers, including small differences from an ideal midpoint.

| Offset | CSV prefix | Evidence |
| --- | --- | --- |
| 0x00, 0x0C, 0x18 | `axis0`, `axis1`, `axis2` | The first nine values resemble fixed-point basis vectors with 4096 as one. Their precise orientation and scale are open. |
| 0x24, 0x30 | `edge_a`, `edge_b` | The loader compares components X and Z at each edge to find the next table. Which side each edge represents in play is open. |
| 0x3C | `center` | Across all 29,073 components, A + B − 2 × center ranges from −4 to +2. Its exact use during a race is open. |

In overlay 29, 0x0215CC44 formats
`Data_arc_pac2/race/raceRoadDataTbl%02d_%02d.bin`. Overlay 28 at
0x02151B98 discards the directory, prepends `/RACE` and inserts `LZ`
after the dot. For example, course 1 starts with
`/RACE/raceRoadDataTbl01_00.LZbin`. The loader divides the decoded byte
size by 72 and stores the count at offset 0x0C of a 108-byte descriptor.

At 0x0215CD24, the game compares the last record of a table with the
first record of each other table in the course. The X and Z pairs
at offsets 0x24/0x2C and 0x30/0x38 determine the successor pointers
at descriptor offsets 0x10 and 0x14. Editing endpoints can disconnect
a road. The converter validates the file structure only.

## Check the links

The optional [ARM test](../../tools/check_race.py) uses Unicorn 2.1.4.
It runs the loader and link construction from the selected build.
`--rom` supplies only the archive data. The test substitutes file reads,
size queries and hardware square root. It checks paths, counts, record
pointers and both successor slots for every table.

```sh
python tools/check_race.py build/eur
python tools/check_race.py build/eur --rom build/eur/pac/yugioh2011_eur.nds
```

The original has 42 successor links. Adding one to `edge_b_x` on the
last row of `raceroaddatatbl01_00.lzbin.csv` removes the link to
`01_02`. The loader reports 41 links in both the base and
`shift-handoff` builds. Restoring the value restores the link.
This checks the loader in isolation. Driving an edited course in
melonDS remains open.

## Edit gimmick tables

Export to a new directory. The [converter](../../tools/race_gimmick.py)
also accepts a single compressed member and an output JSON filename.

```sh
python tools/race_gimmick.py export extract/eur_pac/Data_arc_pac/RACE extract/eur_pac/gimmicks
python tools/configure.py eur --race-roads extract/eur_pac/roads --race-gimmicks extract/eur_pac/gimmicks
ninja pac-sha1
```

Omit `--race-roads` if you have no road CSVs. Keep the original `member`
name. Under `slots`, each key from `"1"` to `"18"` holds an array of
`[x, y, z]` points in stored signed 32-bit units. Omit unused keys.
Slot `"0"` holds an array of groups, each containing an array of points.
The seven original members store 96 points, including 18 in slot 0.
Files 0, 5 and 6 have empty `slots` objects.

For a loader test, replace `{}` in `racegimmickdata0.lzbin.json` with
`{"1": [[10, -20, 30]]}`. Run `ninja pac`, then use the `--rom` command
above. This adds one object in the isolated test. Restore `{}` and run
`ninja pac-sha1` to check the original ROM. A raw `--lz` input for the
same member conflicts with the JSON.

### Verified layout

Overlay 29 at 0x021751C8 formats `raceGimmickData%1d.bin` and uses the
same path conversion as the roads. The LZ11 payload begins with 19
little-endian 32-bit offsets from the start of the decoded member.
Zero means absent. Blocks are consecutive in slot order and start with
a 32-bit count. The type table at 0x0217DC80 maps slot N to N − 1.

- Slots 1–18 store counted 12-byte points. Slots 12 and 13 copy up to
  20 candidates each to separate 240-byte stack areas. Slot 12 selects
  two without replacement and needs at least two candidates. Slot 13
  selects one. Slots 14–16 skip a point if the random remainder modulo
  100 is below 30. A separate mode check can suppress slots 12–18 on
  course 1.
- Slot 0 counts groups. Each begins with another count and 2–12 points.
  At 0x02173E20, the first N − 2 points of a group of N form a closed
  polygon. Each edge produces a face with Y offsets of −0xA000 and
  +0x1E000 at both endpoints. The routine skips the penultimate
  point, which repeats the first in all three groups, and uses the final
  point for road lookup. The editor preserves these independently.

The ARM test fixes `rand` at 99, substitutes resource setup, road lookup,
intersection and ordinary object construction, and checks polygon data,
constructor arguments and total counts. It observed 73 objects across
the original tables and 74 after the insertion in both the base and
`shift-handoff` links. The same test also checked a one-unit X edit
in the first polygon of file 1 and in slot 8 of file 2. Only those
three members changed. Reverting the JSON restored the exact ROM.

**Open questions.** The visual identity of each type, pool capacity
and valid placements in a live race remain unverified. Keep counts
unchanged for gameplay experiments until those limits are known.
