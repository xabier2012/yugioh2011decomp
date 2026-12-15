# NANR sprite animations

## Edit a frame

A sequence displays [NCER cells](ncer.md) in order. Each frame selects
a cell and a duration. Some sequences also move, rotate or scale the cell.
For groups of these sequences, see [NMCR and NMAR](multicell.md).

Start with the [PAC extraction](pac.md#build-a-rom-from-the-extracted-members).
Export once to a fresh directory, then check the unedited files.

```sh
python tools/nanr.py export extract/eur_pac/Data_arc_pac extract/eur_pac/animations
python tools/configure.py eur --animations extract/eur_pac/animations
ninja pac-sha1
```

For example, open `Concentration/mg02_x2_2011.lznanr.csv`. In sequence 0,
frame 12, change `duration` from 4 to 7 to hold the pose longer. Set `x` to
−6 to shift it left. Save and run `ninja pac`. The edit applies only to
that frame, even when other frames originally shared its transform.

| Column | Accepted values |
| --- | --- |
| `sequence`, `frame` | Zero-based indices. Keep each pair exactly once. Rows may be reordered. |
| `duration` | 0–65535 animation ticks. At least one frame per sequence must have positive duration. |
| `cell` | Zero-based index in the matching NCER, including empty cells |
| `rotation` | Unsigned 16-bit angle in stored units |
| `scale_x`, `scale_y` | Signed 32-bit fixed-point factors. 4096 is unit scale. |
| `x`, `y` | Signed 16-bit translation offsets |

Use decimal integers. Keep blank fields blank. The original sequence
determines which transform fields are present. The writer preserves the
number of sequences, frame counts, playback modes and label data.

To edit a subset, mirror the paths below `Data_arc_pac/` under
`--animations` and append `.csv` to each selected filename. Rerun configure
when adding or removing inputs. The build checks cell references against
the final NCER, including edits from `--cells`. A CSV and a
[raw override](pac.md#edit-compressed-members) cannot supply the same NANR.

For standalone use, keep the same-name `.lzncer` beside the template.
Choose fresh output paths.

```sh
python tools/nanr.py export source.lznanr source.lznanr.csv
python tools/nanr.py build source.lznanr source.lznanr.csv build/edited.lznanr
```

## Verified BYYP layout

There are 1,390 NANR files in 42 PACs. Only `trunk/activateicon` and
`trunk/card_rare` use LZ10. The other 1,388 use LZ11. All have a
16-byte little-endian header with signature `RNAN`, byte order marker
0xFEFF, version 0x0100, decompressed size, header size 16 and block
count 3. Each block has a four-byte tag and a 32-bit size including
the block header. The blocks are `KNBA`, `LBAL` and `TXEU` in order.

The call at 0x0201D6F8 reaches 0x0203E194 via 0x0203E1D0. It locates
`KNBA` and passes its payload at block +8 to 0x0203E1E8. The first
three offsets below are relative to the beginning of that payload.

| Payload offset | Type | Field |
| --- | --- | --- |
| +0, +2 | u16 each | Sequence count and total frame count |
| +4 | u32 | Sequence table offset, always 24 |
| +8 | u32 | Frame table offset, immediately after the sequences |
| +12 | u32 | Value pool offset, immediately after the frames |
| +16, +20 | u32 each | Both zero |

The reader at 0x0203E220 steps through 16-byte sequences. Each has a
16-bit frame count, a zero halfword, a 32-bit mode, a 32-bit playback
field (1 or 2) and a 32-bit offset relative to the frame table. The
frames form contiguous runs in sequence order.

At 0x0203E24C the reader resolves each eight-byte frame's first word
against the value pool. The remaining halfwords are duration and
0xBEEF. The update loop at 0x0203ED30 compares elapsed time with
duration shifted left by 12, then subtracts that amount at 0x0203EC24.
There are 86 zero-duration frames and no all-zero sequences.

### Frame values

The low byte of the sequence mode selects the fields after the cell
index. At 0x02040298 the game reads the index and looks up the cell.
The branches at 0x020402C0–0x02040300 apply the remaining fields.
The transform initializer at 0x02040244 sets both scale factors to
0x1000. There are 242 frames with at least one negative scale.

| Mode | Sequences | Frames | Bytes | Fields in order |
| --- | ---: | ---: | ---: | --- |
| 0x10000 | 5,982 | 10,189 | 2 | u16 cell |
| 0x10001 | 426 | 7,650 | 16 | u16 cell, u16 rotation, two s32 scales, two s16 translations |
| 0x10002 | 304 | 4,582 | 8 | u16 cell, 0xBEEF, two s16 translations |

Across the banks, 22,421 frames reference 17,675 stored values.
The [writer](../../tools/nanr.py) visits frames in sequence order,
appends each distinct value once per bank and reuses its offset for
later occurrences. Duration belongs to the frame and does not affect
sharing. After each sequence the writer pads the pool to four bytes
with 0xCC. Rebuilding the pool this way reproduces every original
offset, including references into earlier sequences.

## Verification and limits

Rebuilding all 1,390 CSVs with the other PAC converters enabled
reproduced all 73 PACs byte for byte and passed the ROM SHA-1 check.
A separate test reversed the rows in the example CSV and changed
duration, rotation, scale and translation for frame 12 of sequence 0.
The decompressed file grew by 16 bytes. The other frames retained
their original values and the trailing blocks stayed byte-identical.
The standalone output matched the ROM member. Reverting the edit
rebuilt one PAC and restored the original ROM hash.

**Open.** Rendering, playback timing in real time and the behavior
of edited transforms in the game still need emulator testing.
