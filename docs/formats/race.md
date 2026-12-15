# Race road tables

The 42 `raceroaddatatblNN_MM.lzbin` members of `Data_arc_pac/RACE.pac`
hold 9,691 records. The six courses numbered 01–06 contain 3, 2, 19, 11,
3 and 4 tables respectively. The seven `racegimmickdata*.lzbin` members
have a different layout and remain outside this editor.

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
