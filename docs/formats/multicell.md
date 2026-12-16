# NMCR sprite groups and NMAR animations

An NMCR group places several [NANR animations](nanr.md) together.
Each placement is a node. An NMAR frame chooses a group to display
and can also move the whole group.

## Edit a group or a frame

Start with the [PAC extraction](pac.md#build-a-rom-from-the-extracted-members).
Export once to a fresh directory, then check the unedited files.

```sh
python tools/multicell.py export extract/eur_pac/Data_arc_pac extract/eur_pac/multicells
python tools/configure.py eur --multicells extract/eur_pac/multicells
ninja pac-sha1
```

Open the two CSVs for `duel2d/effect2d/star_line` in the export.

- In `star_line.lznmcr.csv`, filter for group 1. Nodes 1 and 2 have
  vertical offsets of 48 and −48. Edit their `x` or `y` independently.
  Both use slot 1, so if you change their NANR `sequence`, change it
  to the same value in both rows.
- In `star_line.lznmar.csv`, sequence 1 displays group 1 for 103 ticks.
  Reduce its `duration` to shorten that interval or change `group` to
  select a different arrangement.

Save and run `ninja pac`. For a subset, mirror the paths below
`Data_arc_pac/` and append `.csv` to each selected filename. Either
CSV works alone. Rerun configure when adding or removing inputs.
A [raw override](pac.md#edit-compressed-members) and a CSV cannot
supply the same file. The build processes NANR, NMCR and NMAR in
that order and checks references against the files it packs.

For standalone use, keep the same-name `.lznanr` beside the NMCR
and the `.lznmcr` beside the NMAR. Use fresh output paths.

```sh
python tools/multicell.py export source.lznmcr source.lznmcr.csv
python tools/multicell.py export source.lznmar source.lznmar.csv
python tools/multicell.py build source.lznmcr source.lznmcr.csv build/edited.lznmcr
python tools/multicell.py build source.lznmar source.lznmar.csv build/edited.lznmar
```

### CSV fields

Use decimal integers and zero-based indices. Rows can move freely.

| NMCR column | Rule |
| --- | --- |
| `group`, `node` | Keep each pair exactly once. Empty groups have no rows. |
| `slot` | Keep the original animation slot for this node. |
| `sequence` | Select a valid NANR sequence. Nodes sharing a slot in a group must agree. |
| `x`, `y` | Signed 16-bit offsets for this node |

NMAR uses the [NANR frame columns](nanr.md#edit-a-frame) with `group`
in place of `cell`. Keep each sequence and frame pair exactly once.
A group can be empty. Only sequences with populated `x` and `y` fields
allow translation. Keep all other blank fields empty.

## Verified BYYP layout

All 158 pairs use LZ11. There are 66 in `RPG2D_TI.pac`, 56 in
`duel2d/effect2d.pac`, 19 in `duel2d/BattleEffect.pac` and 17 in
`RPG2D.pac`. Both formats use a 16-byte little-endian header with a
four-byte signature, byte order marker 0xFEFF, version 0x0100,
decompressed size, header size 16 and block count.

### NMCR

The signature is `RCMN`. The only block is `KBCM`. Its size includes
the eight-byte block header. The call at 0x0201D724 reaches 0x0203E46C.
The routine at 0x0203E4B8 resolves both table offsets relative to the
payload at block +8, then adds the node table address to each group's
node offset.

| Payload offset | Type | Field |
| --- | --- | --- |
| +0, +2 | u16 each | Group count, 0xBEEF |
| +4 | u32 | Group table offset, always 20 |
| +8 | u32 | Node table offset, immediately after the groups |
| +12, +16 | u32 each | Both zero |

Each eight-byte group contains a 16-bit node count, a 16-bit slot count
and a 32-bit byte offset into the node table. The 338 groups contain
1,028 nodes in contiguous runs. Group 0 in each of `effect035` through
`effect038` is empty. Twelve groups share slots across nodes.

Each node stores a 16-bit NANR sequence index, signed 16-bit X and Y
offsets and a 16-bit attribute word. At 0x02040794 the game clears
one state record per slot. The loop at 0x020407DC indexes those records
by the high byte of the attributes and initializes each slot just once.
The call at 0x02040814 selects the sequence. Another path at 0x020409B0
reads both offsets as signed halfwords. The low attribute byte is
0x01 or 0x21 and is preserved.

### NMAR

The signature is `RAMN`. The two blocks are `KNBA` and `LBAL`.
The call at 0x0201D750 goes through 0x0203E1DC to the same
[animation reader](nanr.md#verified-byyp-layout) as NANR. The upper
halfword of the sequence mode is 2. At 0x02040B30 the game uses the
first halfword of a frame value to look up an NMCR group via 0x0203E530.

| Mode | Sequences | Frames | Value fields |
| --- | ---: | ---: | --- |
| 0x20000 | 294 | 298 | u16 group |
| 0x20002 | 12 | 234 | u16 group, 0xBEEF, s16 X, s16 Y |

The translation path at 0x02040B60 reads the last two fields.
The writer reuses the NANR rules for sharing values and padding
each sequence to a four-byte boundary.

## Verification and limits

All 316 CSVs reproduced their compressed members. With the other PAC
converters enabled, all 73 archives matched byte for byte and the ROM
passed SHA-1. A separate test reversed both example CSVs, changed
the two nodes sharing slot 1 in group 1 and made sequence 1 use
group 0 for 50 ticks. The NMAR shrank by four bytes as two frames
now shared a group value. Both standalone outputs matched the ROM.
Restoring the NMAR preserved the node edits. Restoring the NMCR then
recovered the original ROM hash.

The [RPG replay](rpg_ws.md#multicells-for-command-0x380) checks the
selected sequences, translated node positions and stopping times of
14 single-frame groups in linked code. A combined edit changed the
first node's sequence and offsets and shortened playback to seven ticks.

The [title replay](nclr.md#title-copyright-palette) follows a different
six-file loader through animation setup, extended palette transfer and
cleanup for the two copyright variants in `RPG2D_TI.pac`.

**Open.** Attribute bit 5, the final on-screen result and the timing
of multi-frame edits still need runtime verification.

## Title bike

**Verified on BYYP.** The [title graphics replay](../../tools/check_title_graphics.py)
runs the menu at 0x0217A4E0 in overlay 31. After [slot 4](nclr.md#title-copyright-palette),
the calls at 0x0217A5C4 and 0x0217A638 both load `/RPG2D_TI/title_bike`.
Each reads the same six members, including 0x9580 bytes of NCGR tile
data destined for sub OBJ offset 0x2000. The palettes have separate
destinations. Addresses below refer to the unshifted build.

| Slot | Extended OBJ palette | Animator offset | NMAR sequence | NMCR group | NANR sequence and node offset |
| --- | ---: | ---: | ---: | ---: | --- |
| 5 | 0xA00 | 0x224 | 1 | 1 | 2 at (64, 46) |
| 6 | 0xC00 | 0x288 | 0 | 0 | 1 at (0, 15), then 0 at (−64, −16) |

Both animators are relative to 0x021CAF8C. Each gets 0xB8 bytes of
work space for two 0x5C-byte entries, even though group 1 uses only
one. At 0x0217B570 a nonzero first word of the context suppresses both
draws. With zero, the code binds each slot's proxies at 0x02166F64,
draws relative to (128, 80) and advances the animation once. The test
checks the translations in 20.12 fixed point and the sequence pointer
at each submission to 0x02041C5C. It intercepts renderer and transfer
calls. The final pixels and the full 360-tick cycles remain unverified.

The replay calls 0x02179288 with only slots 4–6 populated. It releases
the four retained banks for each slot in order. Separate calls to
0x021672D8 release the work buffers. Both file modes and all seven
selector values passed on 19 links, for 266 menu runs. The test
rejected 16 changes to sequence selection, drawing and cleanup in
`shift-ov031` RAM.

### Try a combined edit

Use the [palette](nclr.md#edit-colors) and [multicell](#edit-a-group-or-a-frame)
exports. Copy the following files under `RPG2D_TI/` in two fresh input
directories. Edit only the copies.

| Input directory | File | Change |
| --- | --- | --- |
| `palettes` | `title_bike.lznclr.csv` | Set red to 31 in bank 0, index 1. |
| `multicells` | `title_bike.lznmcr.csv` | Move node 0 of group 1 to (57, −11). |
| `multicells` | `title_bike.lznmar.csv` | Set the duration of sequence 0, frame 0 to 1. |

With the [shift builds](../shift.md) available, run the replay against
the edited archive. Substitute the paths of the two input directories.

```sh
python tools/configure.py eur --palettes palettes --multicells multicells
ninja pac
python tools/check_title_graphics.py build/eur/mod build/eur/shift-ov031 build/eur/shift-handoff --rom build/eur/pac/yugioh2011_eur.nds
```

Only these three of the 402 archive members changed. All 42 menu runs
sent color 1 as 0x001F to both palette destinations. Only slot 5 used
the new coordinates. Slot 6 wrapped to time zero on its first update
while slot 5 reached 0x1000. Restore the original configure options
and run `ninja rpg-refs pac-sha1` to check the script references and ROM.
