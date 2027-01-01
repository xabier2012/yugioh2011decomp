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
| 0x24, 0x30 | `edge_a`, `edge_b` | The loader compares components X and Z at each edge to find the next table. [Road lookup](#check-a-position) also uses both edges to place objects. Which side each edge represents in play is open. |
| 0x3C | `center` | Across all 29,073 components, A + B − 2 × center ranges from −4 to +2. The [type 4 constructor](#widen-a-road-and-move-an-object) subtracts the selected center from the object position. |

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
pointers, the terminal pointer and both successor slots for every table.

```sh
python tools/check_race.py build/eur
python tools/check_race.py build/eur --rom build/eur/pac/yugioh2011_eur.nds
```

The original has 42 successor links. Adding one to `edge_b_x` on the
last row of `raceroaddatatbl01_00.lzbin.csv` removes the link to
`01_02`. The loader reports 41 links in both the base and
`shift-handoff` builds. Restoring the value restores the link.
With neither successor, the loader points descriptor +8 to the last
row. The time trial checks that pointer as soon as the rider enters
the table. An isolated ARM test therefore reports success even on
row 1 of the disconnected road. Changing only `edge_b_y` by one
keeps the link and leaves the race active. Keep the disconnected
example out of the [driving test](#drive-the-opening-straight).

## Check a position

Use the [linked road lookup](../../tools/check_race.py) before moving an
object. Give `--locate` a course number (1–6) and signed X, Y, Z integers
in the same units as the [gimmick JSON](#edit-gimmick-tables).

```sh
python tools/check_race.py build/eur --placements --locate 1 -2944496 1310721 18726991
```

This point resolves to table `01_00`, row 35 in the original game.
A miss exits with `no road found`. Use `--placements` to test every
ordinary point, including candidates the random selection can skip, and
the last point of each slot 0 polygon. The original has 81 such positions
across the six courses. This count excludes the remaining polygon points
and file 0, which has no corresponding road tables. The separate loader
test selects 73 objects with a fixed random input.

**Verified in ARM.** The function at 0x0215D414 in overlay 29 looks for a
road under a vertical segment from Y + 0x14000 to Y − 0x14000. For each
table, 0x0216D3F0 calls 0x0216D05C on consecutive rows. The first hit
writes the descriptor and zero-based index of the first row in the pair.
A miss returns zero without overwriting either output. The check runs
these functions with the linked road data, supplying file reads, hardware
square root and signed division. A hit checks placement only. It cannot
establish vehicle handling, object collisions or clearance.

## Move a patch across the straight

On course 1, move the first dark patch from right to left without
changing the road. In `racegimmickdata1.lzbin.json`, change only the
last coordinate of `slots["5"][0]` from 18726991 to 19038129. The
result is `[-2944496, 1310721, 19038129]`. Both positions are 155569
units from the center Z of 18882560 on row 35 of road `01_00`.

Start with [clean PAC inputs](pac.md#build-a-rom-from-the-extracted-members).
The export command writes the edited JSON to a new directory. The two
ROM checks require exactly this change in NitroFS.

```sh
ninja mod pac-sha1
python tools/check_race_edge.py build/eur/mod --mirror --export extract/eur_pac/mirror
python tools/configure.py eur --race-gimmicks extract/eur_pac/mirror
ninja pac
python tools/check_race_edge.py build/eur/mod --mirror --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --patch-rom build/eur/pac/yugioh2011_eur.nds
python tools/configure.py eur
ninja pac-sha1
```

The [ARM check](../../tools/check_race_edge.py) verifies the same row
in the constructor for both positions. With that state, the edge distance
comparison at 0x02173460 returns 1 for the original object and 0 for
the moved one. Graphics calls are intercepted.

After the constructor returns, the test calls the type 4 handler at
0x02176484 with a stationary test rider at the object's adjusted X and Y.
The handler sets bits in four rider fields (+0x770, +0x74C, +0x764 and
+0x768) at the patch's own Z and leaves them clear at the opposite Z.
Moving toward the other lane, an offset of 188415 still triggers contact.
At 188416 it stops. **The center line triggers contact in both layouts**
because the radius exceeds the distance from the patch to the center.

The [driving test](#drive-the-opening-straight)
uses the same interval for both lanes, 6 through 12 pixels of minimap
travel. The dark patch switches sides in melonDS. This checks placement
and appearance. To compare rider progress, [move the patch farther left](#keep-the-center-line-clear).

The last two commands restore the default configuration and check the
rebuilt ROM. Reapply any previous editor options you want to keep.

## Keep the center line clear

To avoid the first slowdown when riding straight, set the Z coordinate
of `slots["5"][0]` in `racegimmickdata1.lzbin.json` to **19128320**.
The patch stays on row 35, now 245760 units left of center. This leaves
57344 units between the center line and the contact boundary. The
[mirror edit](#move-a-patch-across-the-straight) moves the visible patch
to the left too, but its contact area still crosses the center line.

Use [clean PAC inputs](pac.md#build-a-rom-from-the-extracted-members),
the default build options and a new export directory. The first check
writes the edited JSON. Both ROM checks reject unrelated NitroFS edits.

```sh
ninja mod pac-sha1
python tools/check_race_edge.py build/eur/mod --clear-center --export extract/eur_pac/clear
python tools/configure.py eur --race-gimmicks extract/eur_pac/clear
ninja pac
python tools/check_race_edge.py build/eur/mod --clear-center --rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --clear-rom build/eur/pac/yugioh2011_eur.nds
python tools/configure.py eur
ninja pac-sha1
```

The last two commands restore the default configuration and check the
rebuilt ROM. Reapply any previous editor options you want to keep.

**In melonDS**, the [driver](#drive-the-opening-straight) holds A without
steering through 32 pixels of minimap travel. It records the rider on
either side of each clock change. At two seconds, before the patch,
both runs covered 5–6 pixels. At eight seconds the original covered
20–21 pixels and the edited run covered 27–28. These are sample ranges.
The test requires overlapping ranges at two seconds and a clear lead
for the edit at eight. Missing clock transitions, backward steps or
gaps over two pixels at the measurement points invalidate the comparison.

**In ARM**, the [test](../../tools/check_race_edge.py) uses a controlled
rider at the center line, with graphics calls intercepted. It passes
the contact flags to the speed update at 0x0217049C, then runs the
movement step at 0x0216DEF8 without steering, acceleration or drag.
With bit 0 set at rider +0x74C and speed above 0x2000, the update
multiplies speed by 3686/4096 with rounding. At 0x2000 there is no
reduction. The test checks 0x2001 too. Starting at 0x5000, one step
moves the rider 0x47FE units on the original and mirrored layouts
and 0x5000 on the clear path. This isolates one update. The emulator
comparison measures cumulative travel on course 1.

## Change race object damage

Overlay 29 has a shared rule and two type-specific settings.

| Setting | Default | Example | Scope |
| --- | --- | --- | --- |
| [RACE_COMMON_OBJECT_DAMAGE](../../src/ov029/race_impact.c) | 5 | 9 | Every five-point request to `Race_ApplyObjectImpact`, including the shared object dispatcher at 0x021776C8. |
| [RACE_TYPE0_DAMAGE](../../src/ov029/race_contact.c) | 0 | 9 | Zero inherits the common rule. A positive value handles type 0 locally, including the slowdown, and skips the shared hit. |
| [RACE_TYPE2_DAMAGE](../../src/ov029/race_contact.c) | 10 | 7 | Type 2 contact in the active animation window. A value of 5 also goes through the common setting. |

Set the common and type 2 examples, leaving type 0 at zero and the speed factor at 3686. The test
arguments specify expected results. Omit the argument for any setting
left at its default.

```sh
ninja mod
python tools/check_race_impact.py build/eur
python tools/check_race_impact.py build/eur/mod --common 9 --type2 7
```

The [ARM replay](../../tools/check_race_impact.py) uses the linked loader,
constructors and collision dispatcher. It supplies graphics handles,
animation time, a rider and a zero distance table. It tests one object
at a time. Course 1 has six type 0 points in slot 1. Both slots 3 and
4 are empty in all seven stock tables. **In memory only**, the replay
moves the last type 0 point to slot 2 for type 1 and inserts a type 2
point in slot 3 at the first patch position and a type 3 point in slot 4
on row 10. Type 1 ignores frames 120
through 239 inclusive. Outside that interval it also checks a second
rider point if the first misses. Type 0 only checks the first. The
type 3 constructor supplies the outer radius and both segments.

| Starting at 42 life and 12 effect ticks | Default life / ticks | Edited life / ticks |
| --- | --- | --- |
| First type 0 point or active type 1 | 37 / 10 | 33 / 9 |
| Type 2 crossing at frame 48 | 32 / 8 | 35 / 9 |
| Same crossing with effect 1 or 3 | 37 / 8 | 39 / 9 |
| Type 2 at frames 39 and 90 or without crossing | 42 / 12 | 42 / 12 |
| Type 3 outer contact at frame 30 | 34 / 9 | 34 / 9 |

The effect halves life loss with integer division. Time falls by the
requested damage divided by three, rounded up. On a fatal hit the
driver crashes before this time adjustment. Repeating the type 2
crossing during cooldown leaves life unchanged but applies the speed
factor again. Driver impacts use their own event and bypass the
five-point override.

Restore 5 and 10, run `ninja sha1 mod`, then repeat the test on
`build/eur/mod` without overrides.

### Compare the life gauge in melonDS

To reach a type 0 object on the opening straight, move the first point
in slot 1 to the center of row 10. Keep the original number of objects.
Use [clean PAC inputs](pac.md#build-a-rom-from-the-extracted-members)
and export to a new directory.

```sh
python tools/race_gimmick.py export extract/eur_pac/Data_arc_pac/RACE/racegimmickdata1.lzbin extract/eur_pac/impact/racegimmickdata1.lzbin.json
```

Set `slots["1"][0]` to `[-862550, 1310721, 18882560]` in the exported JSON.

```sh
python tools/configure.py eur --race-gimmicks extract/eur_pac/impact
ninja mod pac
python tools/check_race.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --placements --locate 1 -862550 1310721 18882560
```

Expect row 10 on road 01_00 and 81 valid points. Start with all
three damage settings at their defaults. Replace `melonDS.exe` with
the path to melonDS 1.1.

```sh
python tools/check_melonds_race.py melonDS.exe build/eur/mod --impact-rom build/eur/pac/yugioh2011_eur.nds
```

Now set only `RACE_TYPE0_DAMAGE` to 9 in [race_contact.c](../../src/ov029/race_contact.c).

```sh
ninja mod pac
python tools/check_race_impact.py build/eur/mod --type0 9
python tools/check_melonds_race.py melonDS.exe build/eur/mod --impact-rom build/eur/pac/yugioh2011_eur.nds --impact-damage 9
```

The driver checks that the moved point is the only NitroFS change.
It uses an isolated save and holds A on Toru's first straight. At 8,
9 and 10 pixels of minimap travel, the green bar falls from 14 pixels
to 13 with the defaults or 12 with the override. The ARM check measures
life directly. Starting at 42, type 0 leaves 33 and active type 1 still
leaves 37. The type 1 and 2 controls run only in ARM.

Restore `RACE_TYPE0_DAMAGE` to zero and the default configuration.

```sh
python tools/configure.py eur
ninja sha1 mod pac-sha1
```

## Boost the opening road

To boost the start on road `01_00`, open
[road_effects.c](../../src/ov029/road_effects.c). In `gRaceRoadEffects`,
change only the entry marked `// 1` from `{{-1}, {-1}}` to
`{{0, -1}, {-1}}`. Keep the original equipment, race script and PACs.
The course number selects a record directly. Road 0 covers the whole
first table of course 1, including the starting line.

```sh
ninja sha1
python tools/check_race_steering.py build/eur --surface stock
```

Run those commands before the edit. After the edit, run

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --surface opening
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --surface-link build/eur/mod
```

The ARM check intercepts file reads, hardware math and the loaner flag.
It loads all 42 roads, checks the effect lists and relocated pointers
and runs the contact dispatcher on the first road with a supplied
profile and no objects. From rest, the edit sets speed to 0x1000 and
loads 180 updates. The next A input raises speed to 5072 instead of 61.
At 0x7000 the timer still loads. At 0x7001 neither version triggers.
[Turbo Jet](#change-turbo-jet-duration) can extend the timer.

In melonDS the two runs use Toru's loaner and identical NitroFS files.
With A held, the rider covered 5–6 minimap pixels by two seconds on
the original road and 13 with the boost. Both life bars measured 14
pixels. This comparison covers the start of course 1.

Restore `{{-1}, {-1}}` for course 1, run `ninja mod sha1` and check
`build/eur/mod` with `--surface stock`.

### Road effects and driver routes

Each 0x168-byte record starts with two lists of zero-based road
indices. The loader at 0x0215CC44 sets bits 0 and 1 of the road flags
at +0x60. Both lists require a final `-1` and have space for at most
nine indices plus that terminator. Only use indices present on the
chosen course. The third list uses pointers and ends in a null pointer.

| Course | Bit 0 (boost) | Bit 1 (slow) | Bit 2 (route) |
| --- | --- | --- | --- |
| 1, 2, 5, 6 | None | None | None |
| 3 | 1, 8, 15 | 12, 16 | 2, 9, 16 |
| 4 | 7 | 8 | 8 |

Preserve list order on courses 3 and 4. At 0x0216DD98, a driver on a
bit 2 road uses its list position to select the corresponding boost
road, the pointer at +0x78 and a row of pointers at +0xA0. For example,
course 3 road 9 selects boost road 8 and the row containing roads 10
and 12. Each row needs a null terminator. The ARM test checks all four choices
with a prepared driver. It intercepts the three downstream calls and
supplies zero for the direction test. Full races on these branching
routes remain untested. Records 0 and 7 are empty and outside the
six courses tested here.

## Slow the opening road

To slow the whole first road without moving a patch, edit
[road_effects.c](../../src/ov029/road_effects.c). On the line marked
`// 1`, change `{{-1}, {-1}}` to `{{-1}, {0, -1}}`. This adds road 0
to `slowRoads` and leaves the boost list empty. Keep the original
equipment, protection costs, speed factor, PACs and story script.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --surface slow
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --slow-road-link build/eur/mod
```

The ARM check loads all 42 roads. It removes the objects on the
first road and disables drag to isolate one speed update. Road
bit 1 sets contact bit 0. Above 8192 the next update multiplies
speed by 3686/4096 with rounding. At 8192 speed stays unchanged.
At 8193 it drops to 7373. Obstacle cooldown does not prevent this.
Bit 2 alone selects a route without marking a slow contact.

In melonDS, hold A on Toru's loaner with identical NitroFS files.
The comparison uses isolated saves and requires less travel on the
edited road at both clock transitions. At two seconds the rider
covered 5–6 minimap pixels on the original and 3 on the slow road.
At eight seconds the distances were 21 and 12 pixels. Both life bars
measured 14 pixels. The original objects remain in both runs.

To restore the road, put `{{-1}, {-1}}` back on line `// 1`, run
`ninja sha1 mod` and repeat the ARM test with `--surface stock`.

## Change contact costs

Active effects of types 2 and 3 prevent the speed loss while their
timer is positive. Type 1 does not. The game still detects the
contact and spends timer units even when the rider keeps full speed.
The first slot covers both slow roads and [type 4 patches](#change-the-patch-speed-factor).

To extend protection, keep the slow opening road above and edit
only the first element in each table.

| Table | Stock | Example |
| --- | ---: | ---: |
| [gRaceContactEntryCosts](../../src/ov029/contact_entry.c) | 2 | 1 |
| [gRaceContactRepeatCosts](../../src/ov029/contact_repeat.c) | 2 | 1 |
| [gRaceContactIntervals](../../src/ov029/contact_repeat.c) | 30 | 60 |

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --surface gentle
```

Starting at 6, the original timer falls to 4 on entry and 2 after
30 repeat updates. The edit leaves 5 on entry and 4 after 60 updates.
Staying on the road does not charge a second entry. Leaving and
returning starts a new contact. Once the timer reaches zero the next
contact can slow the rider. The ARM test supplies a protected rider,
enters both loops with prepared registers and checks the five other
slots independently. The timer edit has only been checked in ARM.

Restore the three values and the original road, then run
`ninja sha1 mod` and the ARM test with `--surface stock`.

## Change Turbo Jet duration

In [turbo_jet.c](../../src/ov029/turbo_jet.c), edit the second entry
of `gRaceTurboJetBonus`. A qualifying road or type 9 pad loads 180
updates plus the selected bonus into the driver's timer at +0x758.

| Slot 5 | Bonus index | Stock updates |
| --- | --- | --- |
| Empty or Booster I | 0 | 180 |
| Turbo Jet I | 1 | 360 |
| Turbo Jet II | 2 | 540 |
| Turbo Jet III | 3 | 720 |

The fifth entry has no confirmed equipment mapping. Use `-180` for
index 1 to cancel the timed acceleration for Turbo Jet I. Lower values
leave a negative counter that still tests as active. Contact events
still fire. A pad reloads the timer during overlap, even at speed 0x7001.
Road flag bit 0 at +0x60 raises speed to at least 0x1000 and triggers
the timer up to and including 0x7000. The timer also works without A.
Its last update multiplies acceleration by 16 at 0x7FFF and by 4 at 0x8000.

### Compare Turbo Jet I on the opening straight

Start with the original C table. Apply the [profile equipment script](#keep-the-players-equipment-in-torus-race)
in a fresh export at `../ws`. Export course 1 into an empty directory.

```sh
python tools/race_gimmick.py export extract/eur_pac/Data_arc_pac/RACE/racegimmickdata1.lzbin ../gimmicks/racegimmickdata1.lzbin.json
```

Set `slots["10"][0]` to `[-862550, 1310721, 18882560]` in the JSON.
This places the first type 9 pad on row 10. Use these same two edits
for both ROMs.

```sh
python tools/configure.py eur --rpg-ws ../ws --race-gimmicks ../gimmicks
ninja mod pac
python tools/check_race.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --placements --locate 1 -862550 1310721 18882560
python tools/check_race_steering.py build/eur --jet stock
```

Copy `build/eur/pac/yugioh2011_eur.nds` to a private `../stock.nds`.
Change only bonus index 1 from `180` to `-180`.

```sh
ninja mod pac
python tools/check_race_steering.py build/eur/mod --jet disabled
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --jet-roms ../stock.nds build/eur/pac/yugioh2011_eur.nds
```

The ARM test supplies the profile, intercepts the loaner flag and sets
up a road flag and individual contacts in memory. In melonDS, the test
holds A with Beta Frame I, engine 1, controller 1 and Turbo Jet I.
Both riders moved 3 minimap pixels by two seconds. At eight seconds
the stock rider had moved 29–30 pixels and the edited rider 13.
Both life bars measured 14 pixels. This measures the pad on course 1.
The flagged road was tested only in ARM.

Restore `180`, remove the two temporary configuration options, then
run `ninja mod sha1 pac-sha1` and repeat `--jet stock` on `build/eur/mod`.

## Change manual boost

In [boosters.c](../../src/ov028/boosters.c), change only Booster I
(ID 1) from `3, 0, 3.0f, 25.0f` to `3, 0, 6.0f, 25.0f`. This doubles
the boost multiplier without changing the use count, steering flag,
speed limit or load. Run these checks with the original story.

```sh
ninja mod
python tools/check_race_steering.py build/eur --boost stock
python tools/check_race_steering.py build/eur/mod --boost strong
```

The [ARM test](../../tools/check_race_steering.py) supplies the profile
and intercepts the loaner flag. With Beta Frame I, engine 1, controller 1
and Booster I, the first speed increment with A alone stays at 18.
Holding A and pressing R or L raises it from 54 to 108 with the edit.
Both shoulder buttons together spend one use. After three boosts the
next press gives 18 again. Life stays at 70.

| Slot 5 IDs | Uses | Stock multiplier | Duration in driver updates | Steering during boost |
| --- | --- | --- | --- | --- |
| 1–3 | 3, 4, 5 | 3x | 300 | Normal |
| 4–6 | 2, 3, 4 | 6x | 300 | Reduced |
| 7–9 | No manual boost | — | — | Normal in this check |
| 10–12 | 1 | 9x | 360, 540, 720 | Reduced |

The [duration table](../../src/ov029/boost_durations.c) shares its
first entry across IDs 1–6. Over Boost uses the other three entries.
Activation starts the timer at its full value. Later updates decrement
it before applying acceleration. At zero, a remaining charge becomes
available. Over Boost also sets driver flag 0x1000 at expiry.
On frame 10 with room for all the equipment, the test checks all 13
slot values, including the empty slot. The reduced steering step is
913363 instead of 1304895. A speed injected above the boost limit
clamps to 102400. This checks the cap independently of whether a rider
can reach it on the road.

Turbo Jet records contain multipliers and limits, but the equipment
calculation skips those fields for group 13. It sets bits 2–4 of the
equipment flags for IDs 7–9. The contact handlers read those bits
to index the table at 0x0217D578. See [Turbo Jet duration](#change-turbo-jet-duration)
for the contact timer and a pad test in melonDS.

### Compare Booster I on the opening straight

Toru's loaner has no booster. Use the [profile equipment script](#keep-the-players-equipment-in-torus-race)
for both builds. With the original multiplier and only the script
operand changed, run `ninja mod pac` and copy
`build/eur/pac/yugioh2011_eur.nds` to a private file outside the repo.
Then set the multiplier to `6.0f` and rebuild.

```sh
ninja mod pac
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --boost-roms ../stock.nds build/eur/pac/yugioh2011_eur.nds
```

Use the saved path in place of `../stock.nds`. The test verifies the
script change in both ROMs and prepares an isolated save with the same
Beta Frame I setup as the ARM test. With A and R held, the rider covered
6 minimap pixels at three seconds with the stock multiplier and 8 with
the edit. Both life bars measured 14 pixels. Samples at two seconds
overlapped, so the test compares the next clock change.

Restore `3.0f` and the script operand, then run `ninja mod sha1 pac-sha1`.
Repeat the ARM check on `build/eur/mod` with `--boost stock`.

## Change Quick Chip I

To change one chip across all riders, edit its record in
[chips.c](../../src/ov028/chips.c). To change which chip Toru lends
the player, edit the `chip` byte in [race_defaults.c](../../src/ov029/race_defaults.c).
Both edits work with the original story script.

1. Change `0, // chip` to `10, // chip` in the loaner defaults.
2. Run `ninja mod` and `python tools/check_race_steering.py build/eur/mod --chip loaner`.
3. For the screen comparison, copy the contents of `build/eur/mod`
   to a new private directory such as `../chip-reference`. Keep the
   map and the `build` subdirectory alongside the ROM.
4. In ID 10 of `gDuelRunnerChips`, replace `40, 15, 0.0f, 0.0f, 0`
   with `240, 15, 0.0f, 0.0f, 0`. Keep the load at 8.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --chip strong
python tools/check_melonds_race.py C:/tools/melonDS.exe ../chip-reference --acceleration-link build/eur/mod
```

The first integer after the common part header adds a percentage
to acceleration across all five curve steps. The next one changes
the equipment maxSpeed field. Quick Chips also select a row in
[the speed factor table](#change-throttle-and-early-acceleration).
Group 14 uses the rank at +0x28 plus one. No original slot 6 record
selects row 4 in this calculation.

| Slot 6 | Load | Row | First A on frame 4 | At 600 on frame 4 | First A on frame 10 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Empty | 0 | 0 | 42 | 42 | 61 |
| Quick Chip I | 8 | 1 | 59 | 35 | 128 |
| Quick Chip II | 11 | 2 | 53 | 30 | 146 |
| Quick Chip III | 14 | 3 | 49 | 26 | 165 |
| Quick Chip I with the edit | 8 | 1 | 143 | 85 | 311 |

These ARM measurements use engine and controller 1 and leave slots
3–5 empty. On frame 4 the [load penalty](#raise-the-load-capacity-of-a-frame)
reverses the order of the three stock chips. Setting only the load of
Quick Chip I to zero in emulated memory changes 59 to 89. Braking
from 8192 on frame 4 gives 7963 with either bonus.

The counter at driver +0x568 advances in phase 3. From 600 onward,
road bit 0 forces row 0. At speed 4096 the stock Quick Chip I then
adds 39 instead of 35. This test starts at the speed floor and
skips the separate boost from road contacts.

In melonDS the rider covered 7 minimap pixels with the original
Quick Chip I and 10 with the edited chip at the two-second mark.
Both runs held A on course 1 with isolated saves, identical NitroFS
and a 14-pixel life bar.

Restore the bonus to 40 and the loaner chip to 0. Run `ninja sha1 mod`
and `python tools/check_race_steering.py build/eur/mod --chip stock`.

## Change the Rapid Chip start window

[Race_UpdateStartBoost](../../src/ov029/race_start.c) checks the first
player's held keys during the countdown. To change the last update
that accepts A, edit the corresponding entry in `gRaceStartBoostLast`.
The original window starts at update 219. Both endpoints count.

| Slot 6 | Rapid rank | Last update | First A outside the window | First A inside the window |
| --- | ---: | ---: | ---: | ---: |
| Empty | 0 | 221 | 42 | 672 |
| Quick Chip I (10) | 0 | 221 | 59 | 936 |
| Rapid Chip I (13) | 1 | 223 | 33 | 528 |
| Rapid Chip II (14) | 2 | 224 | 29 | 464 |
| Rapid Chip III (15) | 3 | 225 | 25 | 400 |

The last two columns give the first speed increment from rest on
course 1 with frame 4, engine 1, controller 1 and no side armor.
IDs 10 and 13 both add eight units of load. Only ID 10 selects
a Quick Chip acceleration row. Overlay 28 sets the Rapid rank in
bits 14–15 of the word copied to driver +0x560.

The countdown caller at 0x02169638 passes the held keys through
driver +0x51C. The check increments context +0x14 before testing A.
A miss sets driver +0x54C to −1 and prevents a second try. A hit
sets it to 360. On later countdown updates releasing A or pressing
B cancels it. A+B can pass the initial check, but holding both
cancels it on the next update. Course 5 skips the check entirely.
With variable 0x2788 set and bit 0 of settings +8 set, the original
check rejects even an otherwise valid press.

### Hold A from the starting line

1. Set `0, // chip` to `13, // chip` in
   [race_defaults.c](../../src/ov029/race_defaults.c).
2. Run `ninja mod` and
   `python tools/check_race_steering.py build/eur/mod --chip rapid`.
   Copy the mod ROM, `arm9.o.xMAP` and the `build` subdirectory
   to a fresh private directory such as `../rapid-reference`.
3. Set `RACE_EARLY_RAPID_START` to 1 in
   [race_start.c](../../src/ov029/race_start.c). This admits early
   presses and bypasses the story restriction for all three Rapid
   ranks. The last update, cancellation and course 5 rules still apply.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --chip early
python tools/check_melonds_race.py C:/tools/melonDS.exe ../rapid-reference --acceleration-link build/eur/mod
```

The ARM test supplies the counter and flags and runs the linked
check and speed update. The mod grows the routine from 244 to 272
bytes. Both melonDS runs hold A from the starting line on course 1
with isolated saves and identical NitroFS. At two seconds the rider
had moved 5 minimap pixels with the original rule and 13 with early
starts enabled. Both life bars measured 14 pixels.

White speed lines cross the timer in three positions. The check recognizes a full digit mask for each
position at one and two seconds. It requires adjacent samples
across that transition.

Restore the chip ID and the early start option to 0. Run
`ninja sha1 mod` and
`python tools/check_race_steering.py build/eur/mod --chip stock`.

### Change the start boost cost during player input

Set `RACE_PLAYER_START_BOOST_COST` in
[race_input.c](../../src/ov029/race_input.c) to the number of ticks
to spend when the race reads driver 0's controls. The default is 1.
Use a positive signed 32-bit integer. This setting applies on every
such read, even with no button held. It does not change the initial
timer, countdown, input window or manual booster.

With 360 ticks and a cost of 100, four consecutive player updates
give the following results. The ARM check resets speed to zero
before each sample on Toru's Rapid Chip I loaner.

| Remaining before | Remaining after | Speed lines | First speed increment |
| ---: | ---: | --- | ---: |
| 360 | 260 | On | 528 |
| 260 | 160 | On | 528 |
| 160 | 60 | On | 528 |
| 60 | 0 | Off | 33 |

The reader spends up to 99 extra ticks and leaves at least one
for the [original decrement](#shorten-the-start-boost). That last
tick turns off the speed lines before the speed calculation. A
missed start stays at −1. When input is suppressed or driver 0
uses the opponent reader, a positive timer still loses one tick.
Other drivers skip the player cost and the native decrement.

For a comparison, equip chip 13 and enable
[early starts](#hold-a-from-the-starting-line) on both links.
Leave `RACE_START_BOOST_TICKS` at 360 and start with cost 1.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --chip early
# Copy the ROM, arm9.o.xMAP and build subdirectory from build/eur/mod
# to a new private directory named ../normal-cost.
# Change only RACE_PLAYER_START_BOOST_COST to 100.
ninja mod
python tools/check_race_steering.py build/eur/mod --chip early --start-cost 100
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --start-boost-link ../normal-cost
```

Check the timer on Toru's first straight. At one and two seconds
the lines should be gone at cost 100 and visible at cost 1.
Restore cost 1, chip 0 and early start 0. Run `ninja sha1 mod`
and `python tools/check_race_steering.py build/eur/mod --chip stock`.

### Shorten the start boost

Set `RACE_START_BOOST_TICKS` in [race_start.c](../../src/ov029/race_start.c)
to a positive signed 32-bit count. It applies to every successful
start, including starts without a Rapid Chip. The default is 360.
Changing this value leaves the input window and manual booster alone.

The countdown can already accelerate the bike at 0x02169664 without
decreasing the timer. The race update at 0x0217105C decrements a
positive player timer **before** the speed call at 0x021710B0.
A setting of 4 gives three boosted speed calls on that path. A
setting of 1 gives none there. The countdown still gets its boost.

| Player counter | Speed line bit after the update | First speed increment from rest with Rapid Chip I |
| --- | --- | ---: |
| 2 to 1 | On | 528 |
| 1 to 0 | Off | 33 |
| 0 to 0 | Off after expiry | 33 |

The effect loader binds `r_ef_line` to context +0x555C. Bit 0x20 at
+0x11C within that object controls the lines. The ARM check runs
the update through the player's speed call and resets only the
speed between samples to isolate acceleration. A separate entry
with driver index 1 and a synthetic positive timer skips both
the decrement and the line update.

1. Equip chip 13 on the loaner and enable early starts as
   [above](#hold-a-from-the-starting-line). Keep the duration at 360.
2. Run `ninja mod` and
   `python tools/check_race_steering.py build/eur/mod --chip early`.
   Copy the ROM, `arm9.o.xMAP` and `build` subdirectory of
   `build/eur/mod` to a new private directory such as `../long-start`.
3. Change only `RACE_START_BOOST_TICKS` to 4.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --chip short
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --start-boost-link ../long-start
```

On Toru's first straight in melonDS, the short run had a clear timer
at one and two seconds. The 360-tick run still showed speed lines.
Both life bars measured 14 pixels. The two samples bracketing the
two-second mark showed 12 pixels of travel on the short run and
12–13 on the long run. Those ranges overlap, so use the line
effect to tell the runs apart.

Restore 360, set the chip ID and early start option back to 0,
run `ninja sha1 mod` and repeat the ARM test with `--chip stock`.

## Change throttle and early acceleration

The [input readers](../../src/ov029/race_input.c) and the
[speed factors](../../src/ov029/speed_factors.c) can change independently.
Use the original equipment and road tables for these checks.

| Edit | Source change | `--controls` |
| --- | --- | --- |
| Original | Leave both settings unchanged | `stock` |
| Automatic throttle | Set `RACE_AUTO_ACCELERATE` to 1 | `auto` |
| Faster early acceleration | Change only the first 4096 in row 0 of `gRaceSpeedFactors` to 8192 | `fast` |
| Both | Apply both edits | `both` |

Automatic throttle adds A to the player's held buttons unless B
is down. It leaves the shared input buffer intact. Hold B to brake.
Releasing B resumes acceleration. Holding a shoulder button can
now trigger a boost without physically holding A.

The table contains five rows of four Q12 multipliers. Each row gives
acceleration and speed limit below counter 600, then acceleration
and speed limit from 600 onward. The selector is bits 5–7 at driver
+0x560. The signed counter is at +0x568. In the later branch, bit 0
at road +0x60 forces row 0. Changing row 0 affects any driver using it.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --controls both
```

With the supplied profile, row 0 and counter 599, the first step
increases from 42 to 84 and the X coordinate changes by the same
amount along a negative unit direction. At 600 the step stays 42.
Braking from 8192 gives 7963 in all five rows. The test supplies
the selector directly. It does not establish that every row is
reachable with normal equipment.

On course 5 the game enforces a speed floor and updates a separate
[relative offset](../code_progress.md#race-input-and-relative-motion).
The test checks object placement with this offset using prepared
ARM registers. It also checks A, B, simultaneous input, release,
both limits and an active boost.

Compare Toru's first race in melonDS with both edits enabled on
the mod link. Each run uses an isolated save. The check taps A
for 0.13 seconds at the starting line and releases it before launch.

```sh
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --hands-free stock
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --hands-free auto
```

At two seconds the rider stayed in place on the original and moved
three minimap pixels on the edited link. The check requires forward
movement. Use the ARM test to isolate the effect of each edit.

Restore the define to 0 and the first factor to 4096, run
`ninja sha1 mod`, then repeat the ARM test with `--controls stock`.

## Change braking for one frame

In [frames.c](../../src/ov028/frames.c), find Beta Frame I (ID 4).
Change only the value marked `// brake step` from `0.05f` to `0.1f`.
This affects every rider using that frame, including Toru's loaner.
Leave the preceding `700.0f` unchanged.

```sh
python tools/check_race_steering.py build/eur --controls stock
ninja mod
python tools/check_race_steering.py build/eur/mod --controls brake
```

With engine and controller 1, no side part and no active boost,
one update on the first road gives these raw Q12 speeds.

| Start | Buttons | Original | Edited |
| ---: | --- | ---: | ---: |
| 8192 | None | 8168 | 8168 |
| 8192 | B or A+B | 7963 | 7758 |
| 1 | B | 0 | 0 |
| 0 | A | 42 | 42 |
| 40960 | A | 40960 | 40960 |

`DuelRunner_ApplyEquipment` rounds the [frame's brakeStep](../../include/ov028/duel_runner.h)
to Q12 (205 or 410). Side parts 7, 8 and 9 add 205, 410 and 410
respectively. Each raises this frame's drag coefficient from 6 to 7. The [driver](../../include/ov029/race.h)
stores the drag coefficient at +0x200 and the brake step at +0x204.
On this road, coasting costs `FX_Mul(FX_Mul(speed, speed), dragCoefficient)`.
Without a side part, the loss at 8192 is 24. B adds the brake step on
each moving update and the result stops at zero. The first press
sets bit 6 at +0x56C and raises event bit 0 at +0x764. Release
clears the latch and raises bit 0 at +0x768. The speed routine at
0x0217049C still runs from the original object.

To check in melonDS, hold A in Toru's first race and add B after
eight minimap pixels. In phase 3, read the first driver through
`gRaceState + 0xC` (context), then context +0x178 (driver pointer).
Check A+B at +0x51C and the latch. Read previous speed (+0x1C4)
and speed (+0x1C0) while paused on the same update. In two runs
the original went from 12369 to 12109 (55 drag + 205 brake) and
the edit from 9646 to 9203 (33 + 410). Starting speeds depend on
input timing. Compare the loss after subtracting drag.

Restore `0.05f`, run `ninja sha1 mod` and check both links with
`python tools/check_race_steering.py build/eur build/eur/mod --controls stock`.

## Change coasting drag

To make Beta Frame I slow down faster when you release A, change
`700.0f` to `350.0f` on the line marked `// drag divisor` in ID 4 of
[frames.c](../../src/ov028/frames.c). Leave the brake step at `0.05f`.
This applies to any rider using that frame. Use a positive divisor.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --controls drag
```

With the same equipment and road as in the [braking test](#change-braking-for-one-frame),
the ARM check gives the following speeds after one update.

| Start | Buttons | Original | Edited |
| ---: | --- | ---: | ---: |
| 8192 | None | 8168 | 8144 |
| 8192 | B or A+B | 7963 | 7939 |
| 16384 | None | 16288 | 16192 |

B still removes an extra 205. The first A step remains 42 and
the speed cap remains 40960. Drag alone can leave a moving rider
at low speed. The two rounded Q12 multiplications give zero loss
through 1182 originally and through 835 after the edit. The next
speed in each case loses one unit.

`DuelRunner_ApplyEquipment` rounds 4096 divided by
[`dragDivisor`](../../include/ov028/duel_runner.h) before applying
the side part's percentage. The coefficient changes from 6 to 12.
With [side parts](../../src/ov028/side_parts.c) 7, 8 and 9 it changes
from 7 in all three cases to 13, 14 and 14. Small divisor edits
can give the same coefficient. The test also sets the divisor
to 630 and 631 in emulated RAM without a side part, giving 7 and 6.

In melonDS, follow the braking test but release A after eight
minimap pixels and leave B up. Check that the held keys and
braking bit are clear. In phase 3 of Toru's first race the
original went from 14718 to 14641, a loss of 77. The edit went
from 13728 to 13593, a loss of 135. Each loss matches the drag
formula at that sample's starting speed.

Restore `700.0f`, run `ninja sha1 mod`, then run
`python tools/check_race_steering.py build/eur build/eur/mod --controls stock`.

## Change launch acceleration

In [controllers.c](../../src/ov028/controllers.c), find ID 1 (KPC-200)
and change only `{3, 0.015f}` to `{3, 0.03f}`. This affects every
rider using that controller. Leave [engines.c](../../src/ov028/engines.c),
the frame, other parts and course unchanged.

```sh
ninja mod
python tools/check_race_steering.py build/eur
python tools/check_race_steering.py build/eur/mod --quick-start
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --acceleration-link build/eur/mod
```

The [ARM test](../../tools/check_race_steering.py) supplies the profile
and intercepts the loaner flag to test different combinations. With
Toru's parts, the first speed increment goes from 42 to 86. The game
rounds the acceleration times 4096 to 61 or 123 before applying the
[load penalty](#raise-the-load-capacity-of-a-frame) of 30%. Life stays
at 70 and the steering step stays at 596523.

| Speed before pressing A | Original speed after one update | Edited speed |
| ---: | ---: | ---: |
| 0 | 42 | 86 |
| 12287 | 12288 | 12288 |
| 12288 | 12311 | 12311 |
| 24576 | 24590 | 24590 |
| 36864 | 36869 | 36869 |
| 40960 | 40960 | 40960 |

Each controller in slot 2 has four pairs of speed threshold and
acceleration. Keep their order. The update uses the first threshold
above the current speed. With thresholds 3, 6, 9 and 5, the fourth
pair supplies the final increment up to the engine limit of 10.
Changing to controller 2 leaves the first increment at 56 in both
builds. With controller 1 and engine 2 the edit changes it from 24
to 49.

The test also changes the first threshold from 3 to 2 in emulated RAM.
The second increment then starts at 8192. Separately, setting the slot 1
engine limit to 8 clips the third threshold to 32768 and clears the
remaining pairs. These probes leave both ROMs intact. The race uses
eight records per table, including the empty rows. The part queries
called from overlay 30 read independent copies. The test changes a
query value in RAM and verifies that the race records stay intact.

With A held on the opening straight in melonDS, the original rider
covered 5–6 minimap pixels at the two-second clock change. The edited
rider covered 7. Both life bars measured 14 pixels.

Restore `0.015f`, run `ninja mod sha1` and check `build/eur/mod` again
without `--quick-start`.

## Raise the load capacity of a frame

To remove the overload on Toru's loaner, change only `// load capacity`
from 60 to 100 in row 4 of [frames.c](../../src/ov028/frames.c).
Keep the first 60 on the line with the name. The edit applies wherever
Beta Frame I is equipped. Use the original road, parts and story.

```sh
ninja mod
python tools/check_race_steering.py build/eur
python tools/check_race_steering.py build/eur/mod --raised-capacity
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --capacity-link build/eur/mod
```

Holding A on the opening straight, the rider covered 5 minimap pixels
with the stock frame and 7 with the edit at two seconds on the race
clock. The life bar stayed at 14 pixels. The melonDS check requires
a clear lead across the samples bracketing that clock change.

The [ARM check](../../tools/check_race_steering.py) uses the profile
and loaner flag interception described below. Parts 1 in slots 1 and
2 contribute 60 and 10 units. The loaner has no side part. Its first
speed increment changes from 42 to 61 and its steering step from
596523 to 745654. Life stays at 70. Injecting speeds near the last
threshold and pressing A still gives a limit of 40960 without boost.

`DuelRunner_ApplyEquipment` sums `part.load` at +0x20 in slots 1–6
and subtracts `frame.loadCapacity` at +0x3C. The frame's own +0x20
does not contribute. A positive excess reduces three groups of values
after the parts have been combined.

| Driver field | Percent retained for excess E | First E at minimum |
| --- | --- | ---: |
| Five acceleration increments from +0x1D4, stride 8 | max(30, 100 − 3E) | 24 |
| Steering step, return and limit at +0x208 through +0x210 | max(20, 100 − 2E) | 40 |
| Diagnostic maxSpeed at +0x21C | max(30, 100 − E) | 70 |

The speed thresholds are set before the reduction. The game labels
the last field unused in the diagnostic string at 0x0215A220. Steering
uses a single-precision product converted to a signed integer before
division by 100. At one unit over capacity, Beta Frame I gives a limit
of 21474836, only 1311 above the limit at two units over capacity.
The product at 98% exceeds the signed 32-bit range.

To isolate a side part, the test also changes Side Armor I's load
from 30 to 40 in emulated RAM with capacity 100. This moves the load
from exactly 100 to 110 and restores the ten-unit penalty while life
stays at 100. The other boundary probes also run in RAM only.

Restore 60, run `ninja mod sha1` and repeat the ARM test on
`build/eur/mod` without `--raised-capacity`.

## Change steering by course

Use [steering_factors.c](../../src/ov029/steering_factors.c) to tune
a course across frames. Each table has seven Q12 multipliers.
Keep index 0 in place. Course 1 uses the second number.

| Table | What it scales | Course 5 | Courses 1–4 and 6 |
| --- | --- | ---: | ---: |
| `gRaceSteeringStepFactors` | Turn while holding Left or Right | 6144 | 4096 |
| `gRaceSteeringReturnFactors` | Return to center on release | 6144 | 4096 |
| `gRaceSteeringLimitFactors` | Maximum turn in either direction | 1966 | 4096 |

To slow steering on course 1, set only `gRaceSteeringStepFactors[1]`
to 512 (one eighth). Leave the frame settings unchanged.

```sh
ninja mod
python tools/check_race_steering.py build/eur --course-steering stock
python tools/check_race_steering.py build/eur/mod --course-steering slow
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --steering-link build/eur/mod
```

The ARM check supplies a profile, intercepts the loaner flag and
selects each table index on the first road. It checks all three
pointers, both turn directions, saturation and release. On course 1
the loaner's base step stays 596523. The applied step falls to 74565,
so reaching 17894604 takes 240 updates instead of 30. Returning to
center still takes 60. Alpha Frame I also turns more slowly, from
745654 to 93207 per update. Row 5 still takes 10 updates to reach
its limit and 20 to return. The selector test includes row 0
without assuming a playable course 0.

In melonDS the test holds A and Left in Toru's first race. After
two minimap pixels, the median horizontal center of the rider's
blue pixels moved from 115.88 to 125.09, closer to screen center.
Both runs kept the 14-pixel life bar. This checks the visible lean.
The exact turn counts above come from ARM with a stationary driver.

Restore the second step factor to 4096, run `ninja sha1 mod`, then
`python tools/check_race_steering.py build/eur/mod --course-steering stock`.

## Slow the steering of one frame

In [frames.c](../../src/ov028/frames.c), change the line marked
`// steering step` in row 4 (Beta Frame I) from `1.0f` to `0.125f`.
Leave the return at `0.5f` and the limit at 30. Toru's loaner uses
this frame. Keep the original script, course and equipment for the
comparison. This edit affects other uses of the same frame too.

```sh
ninja mod
python tools/check_race_steering.py build/eur
python tools/check_race_steering.py build/eur/mod --slow
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --steering-link build/eur/mod
```

The [ARM check](../../tools/check_race_steering.py) supplies the profile
and intercepts the loaner flag to test different parts. It loads the
first road and runs the equipment calculation, driver initialization
and steering updates. Hold either direction from center, continue
one update past the limit, then release until the value returns to
zero. Pressing both directions gives Left priority.

| Beta Frame I side part | Life | Original step | Edited step | Return | Limit |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 70 | 596523 | 74565 | 298261 | 17894604 |
| Wing I | 70 | 298261 | 37282 | 149130 | 8947302 |
| Side Armor I | 100 | 149130 | 18641 | 74565 | 4473651 |
| Side Armor III | 120 | 149130 | 18641 | 74565 | 4473651 |

These are integer values in the driver after equipment and load
adjustments. Slots 1 and 2 both contain part 1. Wing I changes handling
while leaving life alone. Alpha Frame I and Beta Frame II retain their
original values. On the loaner the slower step changes the time to
the limit from 30 to 240 updates. Both runs return to center in 60.

The [frame fields](../../include/ov028/duel_runner.h) at +0x30, +0x34
and +0x38 feed the step, return and limit in `DuelRunner_ApplyEquipment`.
Overlay 29 copies 0x54 bytes from race settings +0x20 to driver +0x1D0.
The three values reach +0x208, +0x20C and +0x210. The update at
0x0217049C reads the keys at +0x51C and changes steering at +0x1C8.

In melonDS the test holds A and Left from the start on both builds.
After two minimap pixels of travel the green bar still measures 14
pixels. The horizontal center of the rider's blue pixels stays closer
to the center of the top screen with slower steering. This checks
visible lean on the opening straight. The exact counts above come
from ARM with a stationary driver.

Restore `1.0f`, run `ninja mod sha1` and repeat the ARM test without
`--slow`. The two builds must reject each other's expected steps.

## Swap two rider cues

The first entry of `gRaceDriverCues` in [race_cues.c](../../src/ov029/race_cues.c)
belongs to the player. The next three belong to the rivals in driver
order. Keep the four IDs distinct so each rider has a separate cue for
pitch updates. Start with the original pitch scale of 5000.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --driver-cues stock
```

Change just the initializer from `{319, 345, 346, 347}` to
`{345, 319, 346, 347}`. This exchanges the player and first rival
without changing the other two IDs or the [speed curve](#change-pitch-with-speed).

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --driver-cues swap
```

The [ARM test](../../tools/check_race_steering.py) runs the linked start
and stop routines with zero through four drivers. It intercepts the
library calls, supplies active and inactive effects, and checks the
order of requests, the two [keep masks](../code_progress.md#rider-cue-selection)
and the separate scene cue. It then traces the pitch command for each
rider with the new IDs. The course 5 player override stays at 1034
when the input at context +0xE884 is zero. Running the stock check on
the edited ROM must fail at the cue order.

For a screen and memory check, follow the [opening straight and debugger
steps](#change-pitch-with-speed) below on both builds. On the solo ride
look for 319 before the edit and 345 afterwards. The automated screen
test checks driving and life. The debugger identifies the active cue.
Eight minimap pixels into Toru's first straight, both runs sampled
raw speed 15807 and pitch 643. Slot 19 held cue 319 in the stock
build and 345 in the edited one. The life bar stayed 14 pixels wide.
This does not measure audio output or show all four riders together.

Restore the original initializer and run `ninja sha1 mod`.

## Swap two impact sounds

The player event table in [race_event_cues.c](../../src/ov029/race_event_cues.c)
selects sounds by bit number. Keep all 30 slots, including the duplicate
IDs. To exchange the sounds on either side of the impact speed threshold,
change only `318, 326, 327, 328` to `318, 327, 326, 328`.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --driver-cues swap-impact
```

| Five damage from [Race_ResolveImpact](../../src/ov029/race_impact.c) | Bit | Original ID | Edited ID |
| --- | ---: | ---: | ---: |
| Object at raw speed 0xF000 | 4 | 326 | 327 |
| Object at raw speed 0xF001 | 5 | 327 | 326 |
| Fatal object hit | 6 | 328 | 328 |
| Nonfatal rider hit | 7 | 329 | 329 |

The ARM check starts with 70 life or 5 for the fatal hit. It runs the
impact function and the player's event loop, intercepting sound calls.
Clearing each bit must stop the same ID. Other producers of those bits
share the change. The [finish masks](../code_progress.md#rider-cue-selection)
still protect slots 3 and 6 on crash or timeout and only slot 3 on a win.

For a live check, [move the first obstacle to row 10](#compare-the-life-gauge-in-melonds)
and use the same placement on both builds. In the melonDS ARM9 debugger
break at `Race_ResolveImpact` (0x0216A684 in the unshifted build).
For the five-point hit, read speed at r0 + 0x1C0 and life at r0 + 0x540.
Then break at 0x021620CC, the start call in `Race_UpdateDriverEffects`.
Check r8 for the event bit and r0 for the requested ID. Both runs
reached bit 4 at speed 13116 with life falling from 70 to 65 and the
life bar shrinking from 14 to 13 pixels. The original requested 326
and the edit requested 327. Audio output was disabled.

Restore `326, 327` and remove the temporary placement option if used.

```sh
python tools/configure.py eur
ninja sha1 mod
python tools/check_race_steering.py build/eur/mod --driver-cues stock
```

## Stop the crash effect

In [race_cues.c](../../src/ov029/race_cues.c), choose whether the
result screen keeps the player's crash sound. Set the corresponding
option to zero to send the active effect to the stop routine.
Toru's first race uses the alternate path.

| `RACE_KEEP_CRASH_CUE` | `RACE_KEEP_ALT_CRASH_CUE` | Stop on | `--driver-cues` |
| ---: | ---: | --- | --- |
| 1 | 1 | Neither path (original) | `stock` |
| 0 | 1 | Normal crash | `fade-crash` |
| 1 | 0 | Alternate crash | `fade-alt` |
| 0 | 0 | Both crashes | `fade-both` |

For example, set only `RACE_KEEP_ALT_CRASH_CUE` to 0 and run

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --driver-cues fade-alt
```

This changes the handling of event slot 6 (original ID 328) for
result 60. The [dispatcher](../code_progress.md#rider-cue-selection)
uses bit 0 of settings +8 to select the alternate path. Both paths
pass the same masks and fade as a timeout. The edit keeps slot 3
(318), leaves timeouts alone and preserves the scene stop argument.
The ARM check supplies active sounds and intercepts the library calls.
A stock check on the edited build must fail on result 60 with flags 1.

For a live comparison, [start with 5 life](#change-starting-life-on-course-1)
and [place the obstacle on row 10](#compare-the-life-gauge-in-melonds).
Build with `ninja mod pac` for each option setting. Drive straight into
the obstacle in Toru's race. The ordinary gauge test expects a surviving
rider, so use the melonDS ARM9 debugger for this fatal hit. Read symbol
addresses from the matching `build/eur/mod/arm9.o.xMAP`. The two options
and the starting life override can move the code.

Break at `Race_UpdateDriverEffects + 0x34C` to see r8 = 6 and
r0 = 328. At `Race_StopEffects`, r0 through r2 are 0, 0x48 and 180.
Set breakpoints at the return address in LR and at `func_02033b5c`.
Record the pairs in r0 and r1 until the return. In both runs the
rider lost 5 life and the result was 60.

| Toru's race | Stop requests inside `Race_StopEffects` | Slot 18 at return |
| --- | --- | --- |
| Original | (319, 180) | Still assigned to 328 |
| Alternate option zero | (319, 180), (328, 180) | Released |

The slot at `data_021278a0` + 18 × 0x6C had flags 0x4000 at +0x58
on entry. At 0x02033408 the sound routine forces a zero fade when
any bit in 0x4003 is set. The requested 180 therefore releases this
slot immediately. This checks slot state with audio output disabled.
Other slot flags can produce a different fade.

Restore both options to 1, reset the starting life override to 0
and remove the temporary placement option.

```sh
python tools/configure.py eur
ninja sha1 mod
python tools/check_race_steering.py build/eur/mod --driver-cues stock
```

## Choose which controllers multiply race pickups

In [controllers.c](../../src/ov028/controllers.c), select the slot 2
IDs that receive the [pickup multiplier](#change-the-race-pickup-multiplier).
Each bit selects the controller with that ID. Bit 0 has no effect
because an empty slot skips the equipment logic.

The stock mask is `(1u << 7)` for KPC-DG. To include KPC-200 as well,
change just this definition and leave the multiplier at 3.

```c
#define PICKUP_BONUS_CONTROLLERS ((1u << 1) | (1u << 7))
```

```sh
ninja mod
python tools/check_race_pattern.py build/eur --edited build/eur/mod --bonus-controllers 1 7
python tools/check_race_steering.py build/eur/mod --bonus-controllers 1 7
```

With one pickup each of types 2, 3 and 4, controller 1 now gives 480
instead of 160. Controller 2 keeps 160 and controller 7 keeps 480.
The steering test checks the first acceleration increment of 42,
the next increment of 23 and the speed limit of 40960 on the loaner.

The edit changes one byte at 0x02158CC0 in the default link. At
0x02152FE8, `DuelRunner_ApplyEquipment` reads the word at +0x28 in a
0x4C-byte controller record. Value 6 sets bit 9 at settings +0xB8.
The engine controls bit 8 separately. The [ARM check](../../tools/check_race_pattern.py)
uses all eight slot values with engines 1 and 7. It starts the bonus
bit in the opposite state, compares the full 0x2B4-byte settings for
changed controllers against the original tuning and exports each
distinct flag word from engine 1 once. The parts menu reads a separate
copy at 0x0215A3CC. This edit leaves that copy and the part labels intact.

To disable every controller bonus, use `0u` and pass
`--bonus-controllers` without any IDs at the end of each command.
This assigns variant 0 to KPC-DG and keeps its acceleration steps.

**Check the loaner in melonDS.** With the [temporary course 5 request](#choose-the-course-5-object-pattern)
and a fresh test save, follow the [contact procedure](#change-course-5-pickup-values)
for each build. Leave the bonus bit alone. Check controller 1 at
`gSaveProfile` +0x30 and compare bit 9 at settings +0xB8. For a
controlled finish, copy elapsed time to the time limit as in the
[multiplier check](#change-the-race-pickup-multiplier). The original
loaner left the bit clear and exported 10 from one pickup worth 10.
The edit set the bit and exported 60 from two pickups worth 20 in total.
These runs stop after export. The identical-input comparison and the
direct story payment use linked ARM checks.

Restore `(1u << 7)` and the original scripts and build options.
Run `ninja sha1 mod` and `ninja pac-sha1` if you used the temporary
course request.

## Change the race pickup multiplier

In [race_result.c](../../src/ov029/race_result.c), change
`RACE_PICKUP_MULTIPLIER` from 3 to 2. Keep the three original pickup
values and the original scripts for the ARM comparison.

```sh
ninja mod
python tools/check_race_pattern.py build/eur --edited build/eur/mod --multiplier 2
```

With one pickup each of types 2, 3 and 4, the sum is 160. The check
uses the flags produced by `DuelRunner_ApplyEquipment` for each controller.
Controllers 1 and 2 keep 160. Controller 7 (KPC-DG) sets bit 9 of the
word at settings +0xB8 and gives 320 instead of 480. The rule applies
whenever the bit is set. Only the instruction at 0x02169C54 changes
in overlay 29 in the default layout.

`Race_ExportResult` multiplies the accumulated value in place. Export
once per race. The [direct story payment](#change-course-5-pickup-values)
uses the full word. Keep the final sum within 0 to 32,767. The linked
test checks the amount passed to variable 21, the balance cap and a
loss without payment. It also checks the independent course tag and
[other result fields](../code_progress.md#race-finish).

**Controlled comparison in melonDS.** Use the [temporary course 5
request](#choose-the-course-5-object-pattern) with pattern 0. For each
factor, prepare a fresh race and [place object 2 at the rider](#change-course-5-pickup-values).
After contact, note the sum and count at context +0xC and +0x10.
In mode 5, set bit 9 at settings +0xB8, preserving the other bits,
and copy the eight elapsed bytes at +0x10 to the limit at +0x18.
Break at `Race_ExportResult` and again at its return address. Compare
the total at `data_020b6d90` +0x38 with the input sum times the factor,
and verify that +0x3C retains the count.

The original run had already collected one object worth 10 before
the prepared contact. It exported 60 from 20 with two pickups. The
edited run exported 20 from 10 with one pickup. Both kept the count.
These are controlled finishes with different starting sums. The
same-input comparison and the direct story payout were checked in ARM.

Restore 3, the script and the original configure options. Run
`ninja sha1 mod` and, if using the temporary script, `ninja pac-sha1`.

## Change race pickup cards

Objects 1 and 0 earn card draws. Objects 2 to 4 add [DP](#change-course-5-pickup-values).
To change only the local cards on course 5, edit the three pairs in
[race_prizes_3.c](../../src/ov028/race_prizes_3.c). Each pair holds a
card ID and a group. Keep the final `{-1, 0}`, use valid card IDs and
keep at least one entry in each group. The game copies up to 50 per
group. A roll for an empty group produces no card.

| Course value | Story courses | Group 0, object 1 only | Group 1, either object |
| ---: | --- | ---: | --- |
| [0](../../src/ov028/race_prizes_40.c) | 1, 3, 6 | 3542 | 3429, 3444 |
| [1](../../src/ov028/race_prizes_12.c) | 2 | 3530 | 3531, 3561 |
| [2](../../src/ov028/race_prizes_12.c) | 4 | 3528 | 3456, 3539 |
| [3](../../src/ov028/race_prizes_3.c) | 5 | 3527 | 3559, 3543 |
| [4](../../src/ov028/race_prizes_40.c) | 7 | 3435 | 3570, 3514 |

[Story setup](../../src/ov031/story_commands.c) maps course numbers to
these values. The low 14 bits of the result tag select the
[list](../../src/ov028/race_reward_lists.c). In
[Race_DrawRewardCards](../../src/ov028/race_rewards.c), each pair in
`limits` gives two cumulative cutoffs for a roll from 0 to 99.

| Pattern | Object 1 draws group 0 | Object 1 draws group 1 | Object 0 draws group 1 |
| ---: | --- | --- | --- |
| 0 | 0 | 1–7 | 0–7 |
| 1 | 0–4 | 5–14 | 0–14 |
| 2 | 0–11 | 12–29 | 0–29 |

Tag bit 14 adds 30 to both cutoffs. The remaining rolls use the
[150 shared cards](../../src/ov028/race_common_prizes.c). A second
random number selects an entry within the chosen group. Some local
cards also appear in the shared list. Draws can repeat.

**Reproduce a guaranteed local draw.** First run the stock check.
Replace the first three pairs for course value 3 with
`{3542, 0}, {3531, 1}, {3561, 1}`. Then change the first two numbers
in `limits` from `1, 8` to `100, 100`. This second edit affects
**every course using pattern 0**. Object 1 always draws group 0 and
object 0 always draws group 1. Leave both other patterns alone.

```sh
python tools/check_race_rewards.py build/eur
# Apply both edits.
ninja mod
python tools/check_race_rewards.py build/eur/mod --edited
python tools/check_race_pattern.py build/eur --edited build/eur/mod
```

On a successful direct return, overlay 34 calls the draw at 0x0215D308.
The game draws for object 1 first, then object 0, and ends the list
with −1. Keep the combined count at five or less. The caller fills
variables 16–20 and clears unused slots to zero. With seed 0, two
object 1 pickups and three object 0 pickups, the example changes
`3527 3425 3508 3565 3507` to `3542 3542 3561 3561 3531`.
The [ARM check](../../tools/check_race_rewards.py) replays the
`black01` success branch from 0x4225. Each occupied slot grants one
copy through command 0x557 and clears before the script reads DP from
variable 21. The check runs the payment and skips scene handlers.

**Controlled check in melonDS.** With both edits active, use the
[temporary course 5 request](#choose-the-course-5-object-pattern) and
run `ninja mod pac`. Repeat the [contact setup](#change-course-5-pickup-values)
with indices 1 and 0 in that order. Check the model pointers at context
+0xEC00 and +0xEBF8 first. The counters at +4 and +8 went from (0, 0)
to (1, 0) to (1, 1). Copy the eight elapsed bytes at settings +0x10 to
+0x18 to finish. Leave both low bits at 0x020B9140 clear. At 0x0215D37C
variables 16–21 held `3542 3531 0 0 0 0` in one run. The second card
can also be 3561. This stops before the story presentation. Restore
both C edits, the temporary script and the original build options,
then run `ninja sha1 mod`.

### Change the odds for one race prize list

Start with the original cards and `limits` in
[race_rewards.c](../../src/ov028/race_rewards.c). Change
`RACE_PRIZE_OVERRIDE_LIST` from −1 to 3. This selects course 5 in
the story. Leave the other three settings at their example values.

| Setting | Example | Meaning |
| --- | ---: | --- |
| `RACE_PRIZE_OVERRIDE_LIST` | 3 | One list from 0 to 4, or −1 to disable |
| `RACE_PRIZE_OVERRIDE_PATTERN` | 0 | One pattern from 0 to 2 |
| `RACE_PRIZE_EXCLUSIVE_CUTOFF` | 40 | Rolls below 40 give group 0 to object 1 |
| `RACE_PRIZE_LOCAL_CUTOFF` | 60 | Rolls below 60 that did not select group 0 give group 1 |

The compiler requires 0 ≤ exclusive ≤ local ≤ 100. On an untagged
draw, object 1 now gets group 0 on rolls 0–39 and group 1 on 40–59.
Object 0 gets group 1 on 0–59. Both use the shared list on 60–99.
The tag bonus still raises both cutoffs to 70 and 90. Other lists
and patterns keep their original cutoffs. The selector uses the
[list number](#change-race-pickup-cards). For example, overriding
list 0 affects courses 1, 3 and 6 together.

```sh
python tools/check_race_rewards.py build/eur
# Set RACE_PRIZE_OVERRIDE_LIST to 3.
ninja mod
python tools/check_race_rewards.py build/eur/mod --cutoffs 3 0 40 60
```

The check takes the four settings in table order. It supplies rolls
on both sides of each reachable cutoff for all five lists, three
patterns and both bonus states. The two caller checks use course 5,
pattern 0 and the linked random generator. With one pickup of each
type, seed 17 gives rolls 7 and 25.

| Pickup | Original | Edited |
| --- | --- | --- |
| Object 1 | 3559 from group 1 | 3527 from group 0 |
| Object 0 | 3508 from the shared list | 3543 from group 1 |

The direct story return and the draw at 0x0215FBFC agree. The second
check runs the results screen code from its buffer clear through the
call, skipping the rest of the screen.

**Repeat in melonDS.** Use the same [two prepared contacts](#change-race-pickup-cards)
with the temporary course 5 request, keeping the cards unchanged.
At entry to `Race_DrawRewardCards`, check that r0–r3 are 3, 0, 1, 1.
Set the random state word at 0x020AEFD8 to 17 with the debugger.
Stop at `func_ov034_0215d220` +0x15C (0x0215D37C in the base link,
0x0215D39C after the 32-byte code increase). Variables 16 and 17
held the pair above in each run. The three remaining card slots were
zero. Variable 21 depends on the separate DP pickups. It held 10 in
the original run and 0 in the edited run. The ARM comparison keeps
this input fixed at 10 and checks that it stays 10.

Restore the list selector to −1, the temporary script and the
original build options, then run `ninja sha1 mod`.

### Check the first race card in melonDS

Use the default build options without any script overrides. On Windows,
add `--melonds` to the [draw check above](#change-race-pickup-cards)
to compare the first card before and after the two edits.

```sh
python tools/check_race_rewards.py build/eur --melonds path/to/melonDS.exe
# Apply both edits and run ninja mod.
python tools/check_race_rewards.py build/eur/mod --edited --melonds path/to/melonDS.exe
```

The check takes the first card from the linked ARM draw and writes it
to variable 16 of an isolated English save. It leaves 17–20 empty and
sets 21 to 10. The scene starts in `black01` with flag 0x2917, variable
3 set to 6030 and flag 0x2729 as in the `lan03` request, plus a win in
variable 8. This skips the race and isolates the handoff to the story.

| Build | System message 503 | Card ID | Collection index |
| --- | --- | ---: | ---: |
| Original | Speed Spell - Wheelie Breaker | 3527 | 87 |
| Edited | Speed Spell - Delinquent Duo | 3542 | 102 |

The check requires the English name and all 4,096 pixels of the
matching [card picture](../../tools/card_picture64.py) in the same frame.
It then confirms the 10 DP receipt in message 520 and stops before
payment. The original save stays intact apart from the menu update.

**Separate memory check.** Pause at the receipt. In both runs the
five slots were clear and variable 21 still held 10. At
`gSaveProfile + 0x906`, only the winning card had a copy. The count
was in the high nibble of byte 43 for index 87 and the low nibble
of byte 51 for index 102. The flag at byte 2153 plus the index was
0x0B (acquired, pictured and new). The ARM replay skips the picture
handler and expects 0x09 instead. This observation covers the live
collection at the receipt. The two-card check below continues to a save point.

### Save and reload two race cards

Use the [list 3 override](#change-the-odds-for-one-race-prize-list)
with the original cards and scripts. Run the ARM check alone by
omitting `--melonds` or run both stages on Windows with melonDS 1.1.

```sh
# Set RACE_PRIZE_OVERRIDE_LIST to 3, keeping pattern 0 and cutoffs 40 and 60.
ninja mod
python tools/check_race_rewards.py build/eur/mod --cutoffs 3 0 40 60 --pair --restart --melonds path/to/melonDS.exe
# Restore RACE_PRIZE_OVERRIDE_LIST to -1.
ninja sha1 mod
```

With `--pair`, the ARM replay passes the two seed 17 awards from
one pickup of each type to `black01`. It checks both grants and
the three empty slots. Without this option, the replay still uses
five pickups. The original seed 17 pair was 3559 and 3508.

The emulator starts from an isolated English save at the same
[story handoff](#check-the-first-race-card-in-melonds). Variable
17 holds the second prize. Variable 0 starts at 200 to place the
player in `tow04`. Flag 0x28B8 skips a later scene there. This
fixture bypasses the race itself and leaves the scripts unchanged.

1. Check both names and 64×64 pictures in order. The prizes are
   Speed Spell - Wheelie Breaker (3527) and Speed Spell - Mystical
   Space Typhoon (3543).
2. Accept the 10 DP receipt. Advance the three rider messages in
   `lan03`. In `tow04`, walk right and then up to the green save
   point. Press A, confirm Yes and wait for “Data saved”.
3. The checker reads the resulting cartridge in a separate ARM
   instance with simulated cartridge I/O. It verifies both section
   checksums and follows the game's `Save_Load` reads. The earlier
   Continue write has generation 2, 100 DP and an empty collection.
   The field save has generation 3, profile 1 and story 0.

After reload the map is `tow04`, variables 16–21 are zero and the
balance is 110 DP. Collection indices 87 and 103 each have one copy
and flags 0x0B. The check compares the entire collection, so an
extra card or a missing flag also fails.

With `--restart`, the checker launches melonDS again with the same
cartridge. It does not prepare a new story or inject the rewards again.
Continue skips the unlock notices. Select Story and check the radar
in `tow04`. The player should already be facing the save point.
Press A without walking, confirm Yes and wait for “Data saved”.
A repeated prize caption or 10 DP receipt fails the check.

The second field save must publish generation 4, profile 0 and
story 1. Generation 3 and both of its sections stay intact. The linked
ARM loader must select the new copies and still find exactly one of
each card, 110 DP and six cleared reward variables. A stale copy with
the same balance cannot pass. Omit `--restart` to stop after the first
field save and ARM reload.

### Save a pickup payment with two cards

Change just the first word of `gRacePickupValues` from 10 to 25 in
[race_pickups.c](../../src/ov029/race_pickups.c). Leave the draw lists,
cutoffs and controller bonuses at their original settings. This edit
changes the value of object 2 across course 5 patterns.

```sh
python tools/check_race_rewards.py build/eur --pair --pickup-dp 10
ninja mod
python tools/check_race_rewards.py build/eur/mod --pair --pickup-dp 25 --restart --melonds path/to/melonDS.exe
```

The [ARM replay](../../tools/check_race_rewards.py) reads the race request
at `lan03` offset 0x47BB. The story handler produces course 5, mode 0,
prize list 3 and pattern 0. The mode override at 0x021666A0 selects
mode 5. The test supplies contacts and a successful finish with no
controller bonus. Seed 3918 produces rolls 0 and 6 with the original
cutoffs, so both versions grant Wheelie Breaker (3527) and Mystical
Space Typhoon (3543) in that order.

| Contacts | Variable 21 | Balance after both cards, starting from 100 DP |
| --- | ---: | ---: |
| Objects 0 and 1 | 0 | 100 DP |
| Objects 0, 1 and 2, original | 10 | 110 DP |
| Objects 0, 1 and 2, edited | 25 | 125 DP |

The direct return uses the exported report. In `black01` each card
grant consumes one slot. If variable 21 is zero, the script skips
the receipt and payment. Otherwise command 0x601 pays once, then
the script clears the amount and reads return event 6030.

The optional English melonDS check starts at the [prepared return](#save-and-reload-two-race-cards)
with the paid case's two cards and amount. Accept both cards and the
25 DP receipt. After saving in `tow04` and restarting, a second save
must still contain exactly one copy of each card, 125 DP and six
cleared variables. This skips driving the race and the separate results
screen. Restore 10 and run `ninja mod sha1`.

## Swap the simulator shortcuts

Set `RACE_MENU_SWAP_SHORTCUTS` to 1 in
[race_menu_input.c](../../src/ov032/race_menu_input.c). The action
determines whether a held key repeats. The artwork and on-screen
button hints stay unchanged.

| Action | Original | Edited | Behavior |
| --- | --- | --- | --- |
| Equipment | X | L | A new press opens overlay 30. |
| Race records | L | X | A press or repeat opens overlay 33. |

```sh
python tools/check_race_menu.py build/eur
# Set RACE_MENU_SWAP_SHORTCUTS to 1.
ninja mod
python tools/check_race_menu.py build/eur/mod --swapped
# Restore 0.
ninja sha1 mod
```

The shortcuts are available on pages 0 through 3 during normal input.
Records take priority if both buttons are pressed together. A touch
blocks these shortcuts. On page 4, A still confirms the first row.
Keep the [request functions](../../src/ov032/race_menu_requests.c)
unchanged when remapping keys. All three touch layouts call them too.

The [ARM replay](../../tools/check_race_menu.py) feeds the button
registers through `Buttons_Update` and skips the confirmation sound.
It checks page boundaries, simultaneous presses and row wrapping.
Separate replays start at each touch test with a supplied release at
y=164. At x=168 equipment wins, and at x=169 records win. The return
checks start after resource cleanup and equipment application. Each
destination consumes its own marker and requests the simulator once.

**Controlled melonDS check.** Use the [status 3 return](#shorten-the-simulator-countdown)
below to reach the simulator. Release A and let the menu finish fading
in. Leave the menu requests untouched. On the edited build, press L
to enter equipment, B to return, then X to open records. The debugger
reaches `RaceMenu_RequestEquipment` and the overlay 30 entry at
0x0215D730, then `RaceMenu_Update` again with the equipment marker
cleared. X reaches `RaceMenu_RequestRecords` and the overlay 33 entry
at 0x02152320. The DP balance stays unchanged.

## Shorten the simulator countdown

Set `RACE_MENU_START_FRAMES` in [race_menu.c](../../src/ov032/race_menu.c)
to 15 to halve the wait between completing the race selection and
starting menu cleanup. The timer belongs to the sound system. Changing
this call leaves the in-race time limit and the other menu exits alone.

```sh
python tools/check_race_menu.py build/eur
# Change RACE_MENU_START_FRAMES from 30 to 15.
ninja mod
python tools/check_race_menu.py build/eur/mod --frames 15
# Restore 30.
ninja sha1 mod
```

A report with status 3 sends overlay 34 back to the simulator. The menu
runs three stages and then checks these requests in order. The numbers
are loader indices. The first matching row wins.

| Menu request | Next indices | Other effects |
| --- | --- | --- |
| Start race | 29, 28 | Start the timer on entry to stage 2. At dispatch set story variable 1 to 3 and set bit 0 of the result flags. |
| Equipment | 7, 30 | Set the 16-bit return marker at 0x020B913C. |
| Race records | 33, 7 | Set bit 0 of the result flags. |
| None | Depends on the caller | Return 1. If the alternate flag is set, run the post-duel transition. |

The [ARM replay](../../tools/check_race_menu.py) substitutes the overlay
load, the input stage outcome and audio library calls. It runs the
game's countdown, stops before releasing graphics resources and tests
dispatch separately. The saved profile and variables 16 through 21 stay
intact through dispatch. This check ends before the destination starts
and does not cover subsequent payments in a story script.

**Controlled melonDS check.** With a disposable save, reach the
[opening straight](../../tools/check_melonds_race.py) on course 1.
In the debugger copy the race settings' elapsed ticks at +0x10 to the
limit at +0x18. At entry to `func_ov034_0215d220`, set the report status
at `data_020b6d90 + 0xC` to 3 with the screen bit clear. Wait for
`RaceMenu_Update` and the input stage. At `func_ov032_02161140 + 0x94`,
set the words at `gRaceMenuRequests + 4` and `+8` to 1 to complete the
stage. Clear the second word at `RaceMenu_Update + 0x24`, before it
starts the timer. With the edit, `gSoundTimer.frames` reads 15 at
`RaceMenu_Update + 0x58`, 14 at the first cleanup poll and zero at
`func_ov032_02161210 + 0x20`. The balance stays unchanged. These offsets
apply to the same-size timer edit. This forces the selection and stops
at cleanup, before the next race.

## Skip the results screen on a course 5 story win

If a custom race requests a results screen but its return script already
pays for pickups, set `RACE_DIRECT_COURSE_5_RETURN` to 1 in
[race_result.c](../../src/ov029/race_result.c). The ordinary `lan03`
request already goes directly to `black01`. The switch matters when
bit 0 of 0x020B9140 is set before export. It clears just that request
for course 5, mode 5, status 0, post-duel mode 1 and a successful result.
These tests use the exported fields, so other scripts with the same
conditions also qualify. This skips the entire screen, including its
pattern award. The script still receives the two cards and the pickup DP.

```sh
python tools/check_race_rewards.py build/eur --pair --pickup-dp 10
ninja mod
python tools/check_race_rewards.py build/eur/mod --pair --pickup-dp 10 --direct
```

The [ARM replay](../../tools/check_race_rewards.py) supplies the contacts
and finish as above. It starts the overlay 29 callback at stage 2, skips
resource cleanup calls and checks that two updates export once and queue
one transition to indices 7 and 34. It loads overlay 34 in the same ARM
machine and runs the queued callback with the original report and flags.
The control stops at the first results phase. The edit requests the field
instead, with the same two prizes and 10 DP as the normal direct return.
Changing just the course to 6, mode to 1, status to 3 or post-duel mode
to 0 preserves the screen request. A loss bypasses the screen in both
builds and leaves the six reward variables untouched.

**Controlled comparison in melonDS.** Use the [temporary course 5 request](#choose-the-course-5-object-pattern)
and the [prepared contact](#change-course-5-pickup-values) for object 2.
Copy elapsed time to the limit as in the [screen check](#change-the-results-screen-award).
This time set bit 0 on **entry** to `Race_ExportResult`, before it decides
whether to keep the request. Start a fresh race for each build.

With 35 life and 10 collected DP, the original screen paid 144 DP
including the 100 DP pattern award. With the switch enabled, the flag
was clear at the overlay 34 callback, the balance and paid flag stayed
zero and the game wrote 10 to variable 21. This check stops at the
write. It uses a temporary script and a supplied contact and finish.
The ARM replay checks the subsequent script payment separately.

The edit added 56 bytes of code and grew overlay 29 by 64 bytes after
alignment. Restore the switch to 0, the script and the configure options,
then run `ninja sha1 mod pac-sha1`.

## Change the results screen award

The mode 5 screen adds a fixed award for the object pattern to the
pickup sum and other race bonuses. In [race_award.c](../../src/ov034/race_award.c),
change the first entry of `gRacePatternAwards` from 100 to 125.
Patterns 1 and 2 pay 150 and 200. Leave the trailing 15 alone.
Only patterns 0 through 2 have been verified. Use small nonnegative
amounts and keep the sum within the signed 32-bit range.

```sh
ninja mod
python tools/check_race_pattern.py build/eur --edited build/eur/mod --screen-awards 125 150 200
```

The check reuses the reports from [five contacts](#change-course-5-pickup-values)
and supplies the screen state. One life point rounds down to zero DP.
The fixture suppresses equipment points and other bonuses.

| Pattern 0 | Pickups after export | Original total | Edited total |
| --- | ---: | ---: | ---: |
| Standard | 160 | 260 | 285 |
| Triple pickups | 480 | 580 | 605 |

The multiplier applies only to the pickups. The row formatter returns
the award and writes its decimal text. The total routine at 0x0215F280
adds the full pickup word at report +0x38 and credits the profile once.
The flag at 0x021639B8 stays set on a second draw. At 9,999,998 DP the
balance gains just one point and the text still shows the full total.
Mode 1 excludes both terms. A loss bypasses the screen even with bit 0
of 0x020B9140 set. The direct story return still uses variable 21.

**Controlled comparison in melonDS.** Start a fresh [temporary course 5
race](#choose-the-course-5-object-pattern) for each build. Use pattern 0,
the loaner and the [prepared contact](#change-course-5-pickup-values).
Copy the eight elapsed bytes at settings +0x10 to the limit at +0x18.
At the return from `Race_ExportResult`, check mode 5 and both low bits
of 0x020B9140 clear. Set only bit 0 to request the screen. Read the
return value of `RaceScreen_FormatPatternAward` and compare the decimal
buffer passed in r0 to 0x0215F280 with the change at `gSaveProfile` +0x28.

Both runs started at zero DP, collected 20 and had 34 other points.
The row changed from 100 to 125. The total and the new balance went
from 154 to 179. The paid flag changed from zero to one in each run.

This exercises the payment with the screen forced on. The guard covers
redraws within one visit. A new screen resets it. Do not combine this
test with the `black01` payment or assume the normal story opens this
screen. Restore 100, the script and configure options, then run
`ninja sha1 mod pac-sha1`.

## Change course 5 pickup values

Edit `gRacePickupValues` in [race_pickups.c](../../src/ov029/race_pickups.c).
The three entries apply to objects 2, 3 and 4 across all patterns on
course 5. To raise the first value, change `{10, 50, 100}` to
`{25, 50, 100}`. Keep the stock story scripts and pattern for this test.

```sh
ninja mod
python tools/check_race_pattern.py build/eur --edited build/eur/mod --values 25 50 100
```

Restore the original values and run `ninja sha1 mod`. The edit changes
one byte of overlay 29 at file offset 0x1E10C in the default layout.
The [ARM check](../../tools/check_race_pattern.py) also runs on the
original with `python tools/check_race_pattern.py build/eur`.

| One contact with each object from 0 to 4 | Original | Edited |
| --- | ---: | ---: |
| Value before export | 160 | 175 |
| Value with the triple bonus | 480 | 525 |
| Valued pickups | 3 | 3 |
| Counts for objects 0 and 1 | 1 each | 1 each |

**From contact to result.** At 0x02170074 the update uses the object
index minus two to read a word from 0x0217AB4C. The sum and count
are at race context +0xC and +0x10. Objects 0 and 1 increment +8 and
+4 respectively. Controller 7 (KPC-DG) sets bit 9 at settings +0xB8
in the equipment test. Controller 1 leaves it clear. With bit 9 set,
`Race_ExportResult` triples the sum in place. Use a fresh race for
each comparison. Bit 8 changes the tag independently. The four words
at result +0x38 hold the final value, pickup count, object 1 count
and object 0 count. The copy at 0x020B9146 holds only the low 16 bits.
The export leaves the player's DP unchanged.

**Story payout.** Keep the total after bonuses within 0 to 32,767.
On the direct return path, overlay 34 passes the full result word to
`Save_SetVariable` for variable 21 on success. A rejected write leaves
the old reward in place. With a previous value of 77, 32,767 works
and both 32,768 and 65,537 leave 77. The success branch of `black01`
uses this variable for the caption and command 0x601 at 0x4491.
Zero skips the payment. Losing clears the reward without paying.
The profile balance caps at 9,999,999 DP.

The test supplies mode 5, contacts and the finish conditions. It passes
the exported report to 0x0215D220 with the intermediate screen disabled,
then replays the script from 0x4225 with the resulting variables 8 and
21. It clears the five optional item slots and skips scene handlers.
The VM and the balance writes run in linked ARM code. The
[results screen](#change-the-results-screen-award) is a separate test.
The full trip from `lan03` remains untested.

**Controlled contact in melonDS.** Use the [temporary course 5 request](#choose-the-course-5-object-pattern)
below with pattern 0 for both runs. Build `ninja mod pac` after each
table change. During phase 3 with A held, pause about nine seconds
after reaching the starting line. Read the rider pointer at context
+0x178 and check that the model pointer at +0xEC08 is valid. Write
six words at context +0xEBDC with the debugger. Use state 3, index 2,
the rider's three coordinates from rider +0xBC and the negated word
from context +0xE884. Resume briefly and pause again. Both runs at
speed 53248 and offset 0xB4000 started at (0, 0) for value and count.
The game produced (10, 1) and (25, 1). This exercises the contact
with a placed object. Stop before the story return and restore the
script, table and build options as described below.

## Choose the course 5 object pattern

Set `LAN03_OBJECT_PATTERN` in [story_commands.c](../../src/ov031/story_commands.c)
to 1 or 2 to change when objects appear and how the game chooses them.
Zero restores the original behavior. The compiler rejects values below
zero or above two. Start with the default build and no script edits.

```sh
ninja sha1
python tools/check_race_pattern.py build/eur
# Set LAN03_OBJECT_PATTERN to 2.
ninja mod
python tools/check_race_pattern.py build/eur --edited build/eur/mod --pattern 2
```

For 1, use the same value in the source and on the command line.
Restore 0 and run `ninja sha1 mod` when done.

Of the seven direct [story race requests](rpg_ws.md#change-a-story-race),
only `lan03.lzws` at 0x47BB matches. Its record at data offset 0x24BE
requests course 5 (stored as 4), mode 0, lineup 0 and 60 seconds.
The return path must be `data/black01.ws`. A new script with the same
arguments would also match. Changing any of these inputs disables the
override. The mode here is the request before overlay 29 adjusts it.

The [ARM check](../../tools/check_race_pattern.py) passes the literal
arguments to `StoryCmd_PrepareRace`. It compares all 0x2B4 settings
bytes for each request and seven additional controls, including a
missing return path and limits of 59 and 61 seconds. Only
`RaceSettings.objectPattern` at +0x2B0 may change. Both edits added
76 bytes to the handler and 128 bytes to the aligned overlay 31 image.

**How the pattern works.** The check copies the settings to overlay
29 and stops setup after it selects a timing table at 0x02166310.
Each row spans 0x2C bytes. The pointer at `data_ov029_0217dee4`
advances as the timer at race context +0xE8B0 reaches the row limit.
The object update at 0x0216F318 also uses the pattern to select weights.
When the sum at context +4 and +8 reaches five, it adds three to the
weight group index. Two random draws select a group and an object.

| Pattern | Timing table in base link | First row ticks | Seed 66, sum 4 or 5 | Seed 1, sum 4 | Seed 1, sum 5 |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | 0x0217821C | 1020 | 10 | 10 | 10 |
| 1 | 0x021783D4 | 1 | 50 | 10 | 50 |
| 2 | 0x021785B8 | 1 | 100 | 50 | 50 |

The last three columns show the increase at context +0xC for one
pickup. The test starts in phase zero to avoid unrelated random calls.
It skips the animation and places the object at the rider's position.
Collecting object 2, 3 or 4 adds 10, 50 or 100 respectively, increments
the count at +0x10 and sets bit 25 at rider +0x764. These samples
do not establish a guaranteed outcome or a final DP payout.

**Check in melonDS.** To exercise the same request from an early save,
use a disposable [Toru script export](rpg_ws.md#change-a-story-race).
Back it up and make these three temporary changes in `crs01.lzws`.

1. Set the row in `race_courses.csv` to `0x4bd5,0x24f6,1,5`.
2. In `code.csv` at 0x4BD2, change the immediate from 0x2526 to 0x2832.
   This points at the existing return path at data offset 0x2826.
3. At offset 0x2502 in `data.bin`, replace the little-endian word
   180 with 60. Leave `race_limits.csv` unchanged. The
   [time limit editor](rpg_ws.md#change-a-story-time-limit) excludes course 5.

Configure with `--rpg-ws` pointing to the export root. Run `ninja mod pac`
with 0 and then 2. For each build use the PAC ROM, the isolated
English save from `start(Path("build/eur/mod"))` in the
[race check](../../tools/check_melonds_race.py) and the
[debugger procedure](#change-pitch-with-speed). Hold A through the
start. Read the context pointer at `gRaceState + 12`, then the settings
pointer at the start of the context. Check the word at settings +0x2B0
and the current timing row during phase 3. Stop before returning to
the story.

Both melonDS 1.1 runs reached raw speed 53248 and offset 0xB4000.
The stock sample had pattern 0, pointer 0x0217821C (row 0) and
453 elapsed ticks. The edited sample had pattern 2, pointer 0x021785E4
(row 1) and 452 elapsed ticks. This verifies table selection in a
running race. The original journey to `lan03` and the full pattern
matrix remain untested in melonDS. See the [object 2 contact](#change-course-5-pickup-values)
for a separate check with pattern 0.

Restore the original export, set the macro to 0 and run
`ninja sha1 mod pac-sha1`. Restore your previous configure options.
For the default setup run `python tools/configure.py eur` and
`ninja sha1 pac-sha1`.

## Lower the player pitch on course 5

Run the following from the default European build. The optional
[course 5 multiplier](../../mods/course5_pitch.c) halves the pitch
range above 800 for the player in Battle Royale mode. The three
rivals and the other courses keep the [speed curve](#change-pitch-with-speed).

```sh
python tools/check_race_steering.py build/eur --pitch-scale 5000
python tools/configure.py eur --course5-pitch
ninja mod
python tools/check_race_steering.py build/eur/mod --course5-pitch
python tools/check_race_steering.py build/eur/mod --controls stock
```

The position input at context +0xE884 also places an object. Leave
that value alone. The original code normalizes it with
`FX_Div(offset + 0x37000, 0xEB000)` and adds 800 after scaling.
The mod changes the multiplier from 1000 to 500. To experiment with
other ranges, edit `COURSE5_PITCH_RANGE` and rebuild with `ninja mod`.
The supplied check expects 500. Only 500 and the original 1000 have
been tested.

| Relative offset | Original request | Edited request |
| --- | ---: | ---: |
| −0x37000 | 800 | 800 |
| 0 | 1034 | 917 |
| 0x3E800 | 1300 | 1050 |
| 0xB4000 | 1800 | 1300 |

The ARM check starts inside the effects routine with prepared registers.
It checks the stored pitch and the command sent to the sound library,
including phase and blocking conditions. The controls check covers
object placement, braking and both limits of the offset.

The [mod linker](../../tools/course5_pitch.py) redirects the call at
`Race_UpdateDriverEffects + 0x718` to the new C function in overlay 29.
It edits the relocation in a private copy of the object in `build/eur/mod`.
The original function remains delinked. The build rejects a changed
caller size, scale instruction or call target. Revisit this redirect
when recovering the caller in C. The matching build and shift probes
keep the original object.

**Check in melonDS.** Start from a fresh export of Toru's script
using the [story race guide](rpg_ws.md#change-a-story-race). In
`crs01.lzws/race_courses.csv` set the row to `0x4bd5,0x24f6,1,5`.
Keep the time limit unchanged. Configure with `--rpg-ws` pointing
to the export root, first alone and then together with `--course5-pitch`.
Run `ninja pac` for each and use the PAC ROM. Hold A through the start.
Use the [debugger procedure](#change-pitch-with-speed) below with
the symbols of the corresponding mod link. Check that
`data_ov029_0217ded4` is 5, context +0x50 is 3 and +0x84 is zero.
Compare samples at the same offset. The exact timing can vary.

The two isolated melonDS 1.1 runs used the English save created by
`start(Path("build/eur/mod"))` in [the race check](../../tools/check_melonds_race.py).
Both reached raw speed 53248 and offset 0xB4000 with A held. Slot 19
held cue 319 with pitch 1800 on the control and 1300 on the mod.
These are ARM9 requests. Audio output was disabled. The new function
occupies 16 bytes at 0x02177708 on this build. Including alignment,
the overlay image grew by 32 bytes and `gRaceState` moved from
0x0218010C to 0x0218012C.

Restore the original script row, remove `--course5-pitch` and restore
your previous configure options. For the default setup run
`python tools/configure.py eur` followed by `ninja sha1 mod pac-sha1`.

## Change pitch with speed

To lower the rider sound at speed while keeping its idle pitch, edit
`RACE_SPEED_PITCH_SCALE` in [race_defaults.c](../../src/ov029/race_defaults.c).
Start with the unmodified loaner and run the control.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --pitch-scale 5000
```

Change `5000` to `2696` and repeat with the new expectation.

```sh
ninja mod
python tools/check_race_steering.py build/eur/mod --pitch-scale 2696
```

At Toru's unboosted speed limit this lowers the requested pitch by
768 units, one octave. The first acceleration step stays at 42 and
the speed limit at 40960. The scale applies to all four riders except
the player on course 5. There the game uses a separate input.

| Raw speed | Original pitch | Lower pitch |
| ---: | ---: | ---: |
| 0 | 100 | 100 |
| 40960 | 1766 | 998 |
| 61440 | 2600 | 1448 |
| 122880 | 5100 | 2796 |

These ARM9 samples supply a base pitch of 100 to make the addition
visible. The last two speeds are synthetic. For these scales and
nonnegative speeds the increment is
`(((speed + 15) // 30) * scale) >> 12`. The library stores a signed
16-bit value. Extreme settings can wrap or hit the channel timer limits.

The test checks acceleration on the first road, then runs the pitch
branch of `Race_UpdateDriverEffects` with supplied speeds, an active cue
and a sequence player. It supplies rival distance and direction results
and intercepts allocation and submission of the [sound command](../code_progress.md#rider-pitch-commands).
Phase 1 and a nonzero value at context +0x84 suppress the command.
With the course 5 input at context +0xE884 set to zero, the player
requests 1034 at both 0 and 40960. All three rivals still use the scale.

In melonDS, run `python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --loaner-side 0`
on each build to check the opening straight and the 14-pixel life bar.
This screen test runs with audio disabled. Separate ARM9 debugger
snapshots eight minimap pixels into the race showed a base of zero
and the following values. The samples were taken on different frames.

| Scale | Raw speed | Cue 319 pitch |
| ---: | ---: | ---: |
| 5000 | 15738 | 640 |
| 2696 | 15807 | 346 |

To inspect a run in a debugger, use the addresses from the selected
link's `arm9.o.xMAP`. Read the base at `gRaceState + 8`, the context
pointer at +0x0C and the first driver pointer at context +0x178.
Speed is at driver +0x1C0. In the 28 slots at `data_021278a0` (stride
0x6C), find an active slot with a nonnegative signed byte at +0x5A and
cue 319 at +0x28 or +0x64 (low 16 bits). Read the signed halfword at
+0x14. The measurement stops at the requested pitch.

Restore `5000` and run `ninja sha1 mod`.

## Give Toru's loaner side armor

In [race_defaults.c](../../src/ov029/race_defaults.c), replace
`0, // side` with `SIDE_ARMOR_I, // side`. Keep the original story
script, Beta Frame I and the part tables. This selects an existing
part for the loaner wherever the game uses the same preset. Keep
the [shared block](../code_progress.md#race-defaults) at its current size.

```sh
ninja mod
python tools/check_story_race.py build/eur/mod --loaner-side 4
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --loaner-side 4
```

| Loaner side part | Life | Steering step | Return | Limit | Green bar |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0, none | 70 | 596523 | 298261 | 17894604 | 14 pixels |
| 4, Side Armor I | 100 | 149130 | 74565 | 4473651 | 20 pixels |

The [extra load](#raise-the-load-capacity-of-a-frame) raises the excess
from 10 to 40. The ARM check reads the resulting steering settings and
life, verifies that the opponents still have 70, 70 and 50 life and
checks the 38 profile bytes after exit. It also clears the loaner flag
through a separate script edit in memory. In that case three profile
loadouts still give 50, 80 and 100 life. Presentation, the flag read
during setup, cleanup and result export use the same intercepts as
the [profile test](#keep-the-players-equipment-in-torus-race).

The melonDS check uses an unarmored Alpha Frame I in a temporary
English save. It reads the green bar at the start and after four
and eight pixels of minimap travel. It stops on the opening straight.
Restore the side part to zero, run `ninja sha1 mod` and repeat both
commands with `--loaner-side 0`.

## Win and return the loaner

The loaner should change the race without replacing the player's own
parts in the next save. Start from the original scripts and part tables.
Apply only the [row 120 finish](#finish-on-the-opening-straight) in
`race_finish.c`. Leave the side part in `race_defaults.c` at zero.

```sh
ninja mod
python tools/check_story_race.py build/eur/mod --loaner-side 0 --short-finish
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --loaner-side 0 --short-finish
```

Keep the short finish and [add Side Armor I](#give-torus-loaner-side-armor)
to the loaner. Only the side part differs between the two runs.

```sh
ninja mod
python tools/check_story_race.py build/eur/mod --loaner-side 4 --short-finish
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --loaner-side 4 --short-finish
```

| Loaner | First speed increment in ARM | Green bar in melonDS | Profile after saving |
| --- | ---: | ---: | --- |
| Beta Frame I | 42 | 14 pixels | Alpha Frame I without armor |
| Beta Frame I and Side Armor I | 18 | 20 pixels | Alpha Frame I without armor |

The ARM check starts from rest and applies one A input. It then supplies
positions at the midpoints of road segments 119 and 120. With one tick
left, 119 keeps the race active and 120 wins. At the exact limit, 120
times out. These checks use the loaner's actual starting life.

The melonDS check drives to the finish with the 180-second clock.
It requires Toru's line 100 and West's line 103 before saving at home.
Continue returns to the save point. A separate ARM load of the resulting
save checks that flag 0x2737 is clear and all 38 profile bytes match the
unarmored starting equipment. The shortened finish applies to course 1
in mode 0. This test does not cover a full lap.

Restore both C files, run `ninja sha1 mod` and check the original with
`python tools/check_story_race.py build/eur/mod --loaner-side 0`.

## Keep the player's equipment in Toru's race

Toru normally lends the player a Beta Frame I without side armor.
To race with the parts in the profile, start from a
[fresh script export](rpg_ws.md#edit-script-operands-and-data).
Keep the original course and part tables. In
`RPG_SCRIPT_J/crs01.lzws/code.csv`, set **value** at 0x4BBA from
`0x1` to `0x0`. The edited row reads

```csv
0x4bba,"mov bx, imm16",0x0
```

This changes one byte of script code at 0x4BBB. The call at 0x4BBD
writes zero to variable 0x2737. Leave the other two flags (0x2788 and
0x2836) and the reset at 0x4BF6 alone. With 0x2737 clear, overlay 29
skips the equipment substitution before overlay 28 calculates stats.
The player needs usable parts in the profile. This edit grants none.

```sh
ninja mod pac
python tools/check_story_race.py build/eur/mod --equipment-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --equipment-rom build/eur/pac/yugioh2011_eur.nds
```

Both checks require this exact NitroFS change. The ARM check feeds
the setup record and flag from each script into the race initializer.

| Saved parts | Original life | Edited life |
| --- | ---: | ---: |
| Alpha Frame I without side armor | 70 | 50 |
| Alpha Frame I and Side Armor I | 70 | 80 |
| Alpha Frame I and Side Armor III | 70 | 100 |

The other three riders keep 70, 70 and 50 life. ARM also checks the
maximum of 170, the gauge window and the equipment after the exit
handler. The test substitutes presentation, the flag read during race
setup, resource cleanup and result export.

The English melonDS check uses a temporary save with frame 1 and
side part 6. On the original track, the green bar measures 14 pixels
with the loaner and 20 with the saved equipment at the start and
after moving four and eight minimap pixels. The check stops on the
opening straight. To check a save, use the timed example below.

Restore the operand to `0x1` and run `ninja pac-sha1`.

## Save and reload the runner's equipment

Keep the same profile and course in both runs. First apply only the
[seven-second limit](rpg_ws.md#change-a-story-time-limit). Leave the
operand at 0x4BBA in `code.csv` set to `0x1` for the loaner.

```sh
ninja mod pac
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --loaner-save-rom build/eur/pac/yugioh2011_eur.nds
```

Now keep the timer and set that operand to `0x0` for the
[player's equipment](#keep-the-players-equipment-in-torus-race).

```sh
ninja pac
python tools/check_story_race.py build/eur/mod --equipment-save-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --equipment-save-rom build/eur/pac/yugioh2011_eur.nds
```

Both commands check the expected NitroFS contents. The ARM test compares
the two scripts with the same timer, including the flag read and exit
checks described above. The melonDS runs start with a temporary English
save containing Alpha Frame I and Side Armor III.

| Race equipment | Green bar at 0, 4 and 8 minimap pixels | Parts in the next day's save |
| --- | ---: | --- |
| Toru's Beta Frame I | 14 pixels | Alpha Frame I and Side Armor III |
| Player's Alpha Frame I and Side Armor III | 20 pixels | Alpha Frame I and Side Armor III |

After the timeout, melonDS displays loss line 104 and advances to the
next day. The test saves at home and restarts through Continue at the
same save point. A separate ARM instance loads the resulting cartridge
with transfers intercepted. It reads profile 1 and story 0, checks
`data/hom01.ws` and verifies that the loaner flag 0x2737 is clear.
All 38 bytes at profile offset 0x2E match the initial profile.

The first ten bytes hold seven part IDs and three colors. The next
seven words at 0x38 are still opaque. Overlay 29 copies them to
0x02180164 before checking the loaner flag, fills the profile words
with 0xFFFFFFFF for the loaner and restores them on exit. The ARM
test uses distinct values with Side Armor I to check word order.
The temporary melonDS saves use 0xFFFFFFFF in all seven positions.
The [short-finish victory test](#win-and-return-the-loaner) uses a
different profile. Winning with the player's own Side Armor III and
obtaining the parts through the garage remain untested.

Restore the operand to `0x1` and the time limit to 180, then run
`ninja pac-sha1`.

## Change life by equipment

Keep `RACE_COURSE1_START_LIFE` at zero so the player uses equipment
stats. Edit the line marked `// life` in row 4 of each table. These
are independent tables. ID 4 in one slot can be paired with any ID
in the other slot when testing the calculation.

| Slot | Source | Row 4 internal name | Default | Example |
| --- | --- | --- | --- | --- |
| 0 | [frames.c](../../src/ov028/frames.c) | Beta Frame I | 70 | 100 |
| 4 | [side_parts.c](../../src/ov028/side_parts.c) | Side Armor I | 30 | 20 |

The [part records](../../include/ov028/duel_runner.h) keep the original
Japanese labels. The names above translate those labels. The game reads
a signed integer at +0x2C in both tables. Leave ID zero empty. Keep
the combined life in 1–170 for a rider. With the original armor bonuses
of 30, 40 and 50, a frame value of 1–120 stays in range. The game
adds the values in single precision and converts the sum to an integer.
This changes every use of the selected equipment in this calculation.

```sh
ninja mod
python tools/check_story_race.py build/eur/mod --beta-life 100 --armor-life 20
```

Omit either argument if you leave that row unchanged. The ARM check
tests all 17 × 13 pairs, including empty slots, against the linked
equipment calculation. It supplies the part IDs in memory with story
flag 0x2737 clear. This covers table arithmetic without assuming that
every combination is obtainable in the garage.

| Frame ID | Side ID | Default | Both edits |
| --- | --- | --- | --- |
| 4 | 0 | 70 | 100 |
| 4 | 4 | 100 | 120 |
| 4 | 6 | 120 | 150 |
| 5 | 4 | 125 | 115 |
| 5 | 0 | 95 | 95 |

**Toru's race.** The [profile](save.md) stores seven part IDs at
+0x2E through +0x34. With flag 0x2737 set, overlay 29 saves these
bytes and the three colors at `gRaceState + 0x1C`. It substitutes
frame 4 and side 0 before calling `DuelRunner_ApplyEquipment`. The
stored frame in the test save is 1. Changing only armor has no
effect on this race.

Use the [same obstacle](#compare-the-life-gauge-in-melonds) on row
10 with stock damage and protection. Run the original screen check
before editing. With both rows edited, use the following commands.

```sh
ninja mod pac
python tools/check_melonds_race.py melonDS.exe build/eur/mod --impact-rom build/eur/pac/yugioh2011_eur.nds --start-life 100
```

In melonDS the green bar falls from 14 to 13 pixels with the original
parts and from 20 to 19 with the edited frame. The ARM check distinguishes
equipment life from the [course override](#change-starting-life-on-course-1).
Restore 70 and 30, run `python tools/configure.py eur` and
`ninja sha1 mod pac-sha1`, then repeat the ARM test without options.

## Change starting life on course 1

In [race_driver.c](../../src/ov029/race_driver.c), set
`RACE_COURSE1_START_LIFE` to 100. Zero keeps the equipment value.
An override from 1 to 170 sets current life when the race initializes.
It applies to any single-rider start on course 1 with mode 0 and
lineup 0, including retries with those settings. It leaves the maximum
at 170 and does not write equipment or save data.

```sh
ninja mod
python tools/check_story_race.py build/eur/mod --start-life 100
python tools/check_race_impact.py build/eur/mod
```

The [story check](rpg_ws.md#change-a-story-time-limit) supplies the
race flag and runs the lineup and equipment code. Overlay 29 at
0x0216A2B4 fills four 0x8C-byte records at settings +0x7C. In the
test profile the first life value starts at zero. Overlay 28 at
0x02153D38 writes 70 before the settings copy. The four values are
then 70, 70, 70 and 50. Only the first rider enters this race.
`Race_InitDrivers` copies life to driver +0x540 before the override.
The impact check supplies other courses, modes, lineups and rider counts
in memory. It runs opponent setup for three rivals, intercepting route
selection. It also checks the effect bar at half duration.

For the screen comparison, use the [row 10 obstacle](#compare-the-life-gauge-in-melonds)
and its configuration. Keep stock damage and protection. Run the
original check with the override at zero, then set it to 100 and repeat the check with the edited build.

```sh
ninja mod pac
python tools/check_melonds_race.py melonDS.exe build/eur/mod --impact-rom build/eur/pac/yugioh2011_eur.nds --start-life 100
```

| Starting life | ARM life after five damage | [WIN0H](../../src/ov029/race_gauge.c) before and after | Green pixels in melonDS |
| --- | --- | --- | --- |
| 70 | 65 | 0x152A to 0x142A | 14 to 13 |
| 100 | 95 | 0x1B2A to 0x1A2A | 20 to 19 |

The screen check measures the steady width at 8, 9 and 10 pixels
of minimap travel. The two test drivers support these two starting
values. Restore the define to zero and remove the obstacle edit.

```sh
python tools/configure.py eur
ninja sha1 mod pac-sha1
```

## Change protection after an obstacle hit

Set `RACE_OBJECT_COOLDOWN` in [race_impact.c](../../src/ov029/race_impact.c)
from 150 to 15. Use a positive number of driver updates. This changes
the protection started by types 0 through 3, including the independent
type 0 damage override. They share a counter with driver impacts.
Until it reaches zero,
another obstacle or a hit from a driver cannot take life through
`Race_ResolveImpact`. Contact can still slow the rider.

| Hit that starts protection | Default | Edited |
| --- | ---: | ---: |
| Obstacle, including types 0 through 3 | 150 | 15 |
| Driver impact or hit on the other driver | 150 | 150 |
| Direct damage (including type 8) or the separate fixed five-point impact | 150 | 150 |

The other driver receives the same event as an obstacle hit. The
wrapper preserves that event and sets the full duration only on a fresh
hit. Unblocked direct damage can replace an active counter.

```sh
ninja mod
python tools/check_race_impact.py build/eur/mod --object-cooldown 15
```

The ARM replay supplies driver settings and checks that `Race_InitDrivers`
clears the counter at driver +0x70C. It runs the object dispatcher and
the block at 0x02162780–0x021627EC in `Race_UpdateDriverEffects` with
periodic road damage off. Each update decrements a nonzero counter.
The display byte at model +0x5B is 1 when bit 1 of the new count is clear.

Starting with 42 life and five damage per hit, the first obstacle leaves
37. Repeating the contact with one update left keeps 37 and reduces
speed again. After the last update the same contact leaves 32. The test
also checks the reverse order, with a driver hit blocking an obstacle.

### Compare the protection settings in melonDS

Use the [single obstacle on row 10](#compare-the-life-gauge-in-melonds)
with the same JSON and `--race-gimmicks` configuration for both runs.
Leave damage at five. With the original duration of 150, run

```sh
ninja mod pac
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --impact-rom build/eur/pac/yugioh2011_eur.nds --object-cooldown 150
```

Change only the duration to 15, rebuild and repeat with
`--object-cooldown 15`. At four and five pixels of minimap travel, the
rider alternates between visible and hidden with 150. With 15 the rider
stays visible during that sampling window. At eight through ten pixels,
the life bar measures 13 pixels with 150 and 12 with 15, down from 14.
These are screen measurements. The ARM replay checks the exact life
values and the last protected update separately.

Restore 150, run `python tools/configure.py eur` and
`ninja sha1 mod pac-sha1`, then repeat the ARM check without overrides.

## Change the two type 3 impact zones

Edit [race_contact.c](../../src/ov029/race_contact.c). The inner zone
is always active. The outer ring starts at the specified animation
frame. A hit in the inner zone never adds the outer damage.

| Setting | Original | Example |
| --- | ---: | ---: |
| `RACE_TYPE3_INNER_DAMAGE` | 10 | 22 |
| `RACE_TYPE3_OUTER_DAMAGE` | 8 | 20 |
| `RACE_TYPE3_OUTER_FRAME` | 30 | 45 |

Use positive damage. A request for 5 uses the [common object
setting](#change-race-object-damage). Frame numbers are whole
numbers scaled by 4096 for the comparison. They refer to the
object's animation, which can start at different frames.

```sh
ninja mod
python tools/check_race_impact.py build/eur/mod --type3 edited
```

Omit `--type3 edited` with the original values. The test starts at
42 life and 12 effect ticks. At the center the original leaves 32 life
and 8 ticks, the edit 20 and 4. In the active ring the corresponding
results are 34 and 9, then 22 and 5.

| Distance in fixed-point units | Before the threshold | At the threshold |
| --- | --- | --- |
| Below 0x1E000 | Inner hit | Inner hit and event 0x200 |
| 0x1E000 through 0x2FFFF | Restore the previous contact point | Outer hit and event 0x200 |
| 0x30000 and above | Miss | Miss |

The ARM replay supplies graphics handles and animation time. After a
center hit with the constructed object it isolates each boundary at
the origin. The inner hit starts a 15-update display and uses a speed
factor of 0xB33. The outer hit uses 0xD9A. A separate segment test
distinguishes restoring the contact from keeping the adjusted point.

### Drive into a type 3 object

The stock tables have no slot 4 entries. Start with the original C
values and [export course 1](#compare-the-life-gauge-in-melonds)
to a fresh `extract/eur_pac/impact` directory. Remove the first point
from `slots["1"]` and set `slots["4"]` to
`[[-862550, 1310721, 18882560]]`. Leave all other slots unchanged.

```sh
python tools/configure.py eur --race-gimmicks extract/eur_pac/impact
ninja mod pac
python tools/check_race.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --placements --locate 1 -862550 1310721 18882560
python tools/check_melonds_race.py melonDS.exe build/eur/mod --type3-rom build/eur/pac/yugioh2011_eur.nds --type3 stock
```

Expect 81 placement points and row 10 on road 01_00. Apply the three
example values, run `ninja mod pac` again and repeat the screen command
with `--type3 edited`. The green bar starts at 14 pixels. At five,
six and seven pixels of minimap travel it measures 12 with the original
settings and 9 with the edit. The two zones give the same visible width
within each run. Use the ARM check for exact damage and frame limits.

Restore 10, 8 and 30, run `python tools/configure.py eur` and
`ninja sha1 mod pac-sha1`, then repeat the ARM test without overrides.

## Change type 8 damage and duration

In [race_hazards.c](../../src/ov029/race_hazards.c), set
`RACE_TYPE8_DAMAGE` to 15 and `RACE_TYPE8_DURATION` to 90.
The original values are 30 life points and 60 driver updates.
Use positive values. The duration controls both the visual effect
and the earliest possible repeat hit from **any** type 8 object.

```sh
ninja mod
python tools/check_race_impact.py build/eur/mod --type8 15 --type8-duration 90
```

With a prepared two-segment collision in ARM, the first hit reduces
speed from 0x5000 to 4095 and sets event bits 0xA0. The direct damage
path bypasses the common cooldown at driver +0x70C and resets it to
150. Effect 1 does not halve this damage. Active effects 2 and 3
block the hit but leave bit 4 set at +0x770. Type 7 uses a local copy
of the point, marks bit 3 and sets event 0x1000 when unprotected.

The display update copies the saved position and matrix from +0x71C
and +0x728 before decrementing +0x718. The last update still displays
the effect. With zero on entry it hides the effect and skips the copy.
The test checks a blocked contact at one and another hit at zero.

### Place a type 8 obstacle on the opening straight

The original tables contain four type 7 points in slot 8 of course 2
and two type 8 points in slot 9 of course 4. To compare the same hit
in melonDS, start from the original C values and
[export the course 1 JSON](#compare-the-life-gauge-in-melonds)
to a fresh directory named `extract/eur_pac/impact`. Remove the first
point from `slots["1"]` and add the following key and value to the same
`slots` object.

```json
{"9": [[-862550, 1310721, 18882560]]}
```

```sh
python tools/configure.py eur --race-gimmicks extract/eur_pac/impact
ninja mod pac
python tools/check_race.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --placements --locate 1 -862550 1310721 18882560
python tools/check_melonds_race.py melonDS.exe build/eur/mod --type8-rom build/eur/pac/yugioh2011_eur.nds --type8-damage 30
```

Expect row 10 of road 01_00 and 81 placement points. Apply the 15/90
edit above, rebuild with `ninja mod pac` and repeat the screen command
with `--type8-damage 15`. The driver checks the entire NitroFS against
the one replacement. At two pixels of minimap travel both life bars
measure 14 pixels. At four, five and six pixels the original measures
7 and the edit measures 10. The [gauge](../../src/ov029/race_gauge.c)
clips at X = 14 for 40 life and X = 17 for 55 life. The green strip
starts at X = 7. The screen comparison covers the first hit. The ARM replay checks the repeat interval.

Restore 30 and 60, run `python tools/configure.py eur` and
`ninja sha1 mod pac-sha1`, then repeat the ARM test without overrides.

## Disable only the type 4 slowdown

Set `RACE_TYPE4_SLOWDOWN` to 0 in
[race_patches.c](../../src/ov029/race_patches.c). Leave
`RACE_PATCH_FACTOR` at 3686. This removes one source of slowdown for
all riders and preserves the [slow road](#slow-the-opening-road)
penalty. Keep the original story script, road lists and objects.

```sh
ninja mod
python tools/check_race_edge.py build/eur/mod --clear-center --no-type4-slowdown
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --speed-link build/eur/mod
```

The patch still marks contact bit 0 at driver +0x770 for the
[effect timer](#change-contact-costs). Without protection it still
sets event 0x100 at +0x764 and +0x768. The edit skips setting bit 0
at +0x74C. It never clears a bit already set by the road.

| Contact at speed 0x5000 | Original | Edited |
| --- | ---: | ---: |
| Type 4 on ordinary road | 0x47FE | 0x5000 |
| Type 4 on slow road | 0x47FE | 0x47FE |
| Clear center on ordinary road | 0x5000 | 0x5000 |

The ARM test uses the constructed patch, a copy of the road descriptor
and a single object on the rider's row. It intercepts graphics calls
and measures one speed update without drag. With an active effect
of type 2 or 3 the patch still registers contact and skips both events.

Type 5 sets contact bit 1 and slows the rider on the next speed update.
Type 6 applies the same factor (3482/4096) immediately and starts a
300-count timer at +0x754. While the timer is nonzero a second hit
does not refresh it or apply another penalty. The timer also halves
the steering step. These checks use prepared contact positions in ARM.

In melonDS the patch stayed visible on the right and both builds
had identical NitroFS contents. With A held, the rider covered
5–6 minimap pixels in both runs at two seconds. At eight seconds
the original reached 20–21 pixels and the edited run reached 28.

Restore `RACE_TYPE4_SLOWDOWN` to 1, run `ninja sha1 mod` and repeat
the ARM test without `--no-type4-slowdown`.

## Change the patch speed factor

To keep full speed through the patch on Toru's opening straight, set
`RACE_PATCH_FACTOR` from 3686 to 4096 in
[race_impact.c](../../src/ov029/race_impact.c). Leave the road and
object files alone. Start with a verified base and the default options.

```sh
ninja mod
python tools/check_race_edge.py build/eur --clear-center
python tools/check_race_edge.py build/eur/mod --clear-center --patch-factor 4096
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --speed-link build/eur/mod
```

The [ARM test](../../tools/check_race_edge.py) uses the original patch
and a second layout with the center line clear as a control in memory.
On the original layout it checks that the same object still sets contact
bit 0. At an initial speed of 0x5000 the rider moves 0x47FE units with
the stock factor and 0x5000 with the edit. The clear path gives 0x5000
in both builds. The speed update skips this penalty at or below 0x2000.

The edit also applies on [slow roads](#slow-the-opening-road). It affects
driver 0 wherever the contact word equals 1, the
caller passes 3686 and the cooldown check is off. The factor is in
units of 1/4096. Bit 4 also uses 3686. The test checks bit 4 alone,
bits 0 and 4 together, a second driver and other factors. The shared
helper skips speeds at or below 0x1000. The damage tests cover life
loss, effect timers, a cooldown set to 150 and crash flags.

The [melonDS check](../../tools/check_melonds_race.py) uses a prepared
save for each run, holds A and checks that the patch remains on the
right. Both builds had identical NitroFS contents. At two seconds the
rider had covered 5–6 minimap pixels in both runs. At eight seconds
the original reached 21 pixels and the edit reached 27–28. These are
sample ranges on course 1. The check requires overlapping ranges at
two seconds and a clear lead at eight.

Restore 3686, run `ninja sha1 mod` and repeat the ARM test on
`build/eur/mod` without `--patch-factor 4096`.

## Widen a road and move an object

The following example moves one fixed object into a strip that originally
falls outside the road. It changes two files in `RACE.pac`.

| Input | Change |
| --- | --- |
| `roads/raceroaddatatbl01_00.lzbin.csv` | On rows with index 10 and 11, set `edge_a_z` from 19210240 to 19218432. Leave the centers and the opposite edge unchanged. |
| `gimmicks/racegimmickdata1.lzbin.json` | Replace the first point of `slots["5"]` with `[-862550, 1310721, 19214336]`. Keep the other points in order. |

Start with [clean PAC inputs](pac.md#build-a-rom-from-the-extracted-members).
Use a new directory. The [example](../../tools/check_race_edge.py) writes
both edited files for you. It also checks the original, the object moved
alone and the combined edit in memory. **Do not drive with the row 10 edit
unless you also widen the road.** The game reaches a call to `OS_Terminate` if this lookup fails.

```sh
ninja mod pac-sha1
python tools/check_race_edge.py build/eur/mod --export extract/eur_pac/wider
python tools/configure.py eur --race-roads extract/eur_pac/wider/roads --race-gimmicks extract/eur_pac/wider/gimmicks
ninja pac
python tools/check_race.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --placements --locate 1 -862550 1310721 19214336
python tools/check_race_edge.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
```

Expect row **10** on `01_00`, 81 successful lookups and all 42 successor
links. The last command requires exactly the example edits in NitroFS.
For other edits, use the general `--placements` check. To restore a clean
configuration, run `python tools/configure.py eur` followed by
`ninja pac-sha1`. Reapply any previous editor options you want to keep.

**Evidence and limits.** The test starts the object loader at 0x021751C8,
checks the request for `race_gim10.lznsbmd` and follows the first type 4
object into its constructor at 0x02174194. Model creation and the first six
ordinary objects are intercepted. The call at 0x0217420C uses the actual road
lookup. On success, the test follows the descriptor and index through the
subtraction of the selected center at 0x02174258. On failure it stops before
the termination call at 0x02174218. At the midpoint of rows 10 and 11 the
new edge passes and one unit farther fails. Rows 3 and 20, edge B and two
out-of-height probes serve as controls. The [driving test](#drive-the-opening-straight)
compares the two positions on screen.

## Drive the opening straight

Use standalone Windows melonDS 1.1 with the [combined edit](#widen-a-road-and-move-an-object)
still built. This comparison checks the original and the edited ROM with
separate temporary saves.

```sh
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --road-rom build/eur/pac/yugioh2011_eur.nds
```

The [driver](../../tools/check_melonds_race.py) signs an English save with
the path `data/crs01.ws`, story variable 0 set to 200, flag 0x2835 set and
the model byte at profile +0x2E set to 1. It selects Continue and Story,
walks right from the Crash Town gate, talks to Toru and accepts the race.
The fixture bypasses earlier story progression.

With A held from the starting line, the check compares the fixed part of
the minimap and tracks the rider marker for at least 16 pixels. On the
original dirt straight, a dark surface patch passes on the right. With
the widened road and relocated object it passes earlier on the left.
The test counts dark, near-neutral pixels in separate lane regions at
two ranges of marker travel. The changed road and point were tested
together. The result does not isolate a change in collision behavior.

To try a different track, [change the course in the story script](rpg_ws.md#change-a-story-race)
with the original road and object files. The `--course-rom` comparison
checks a different minimap and rider movement on course 2. Both edited
examples require a clean base and reject unrelated NitroFS changes.
To follow a timeout back to the story, use the separate
[seven-second example](rpg_ws.md#change-a-story-time-limit) with
`--limit-rom`. To test the other outcome, [shorten the race](#finish-on-the-opening-straight).

## Win a time trial by surviving

Set `RACE_COURSE_1_SURVIVAL_LIFE` in
[Race_CheckFinish](../../src/ov029/race_finish.c) to **70** to let a
rider with at least 70 life win when the clock expires. Zero disables
the rule. It applies to every mode 0 trial on course 1, regardless of
the time limit. Crashing still ends the race first. Finishing a lap
or reaching the end of the road before the deadline still wins.

To compare both outcomes quickly, run `ninja sha1` and apply only the
[seven-second example](rpg_ws.md#limit-torus-race-in-c) in
`StoryCmd_PrepareRace`. Keep that edit for both runs. Leave the scripts
and equipment unchanged.

```sh
ninja mod
python tools/check_story_race_limit.py build/eur build/eur/mod --expiry timeout --melonds C:/tools/melonDS.exe
# Set RACE_COURSE_1_SURVIVAL_LIFE to 70.
ninja mod
python tools/check_story_race_limit.py build/eur build/eur/mod --expiry survival --melonds C:/tools/melonDS.exe
# Restore zero and remove the seven-second override.
ninja sha1 mod
```

The [ARM check](../../tools/check_story_race.py) controls the clock
and movement. At the deadline the edited trial times out at 69 life
and clears at 70 and 71. A course 2 selector with the same geometry
still times out at 70. Zero life gives a crash. The test runs the
result exporter and the return to story variable 8. The clock stops
at the same limit for both outcomes.

The [melonDS check](../../tools/check_melonds_race.py) uses a prepared
English save and drives straight on the loaner. At seven seconds the
original rule gives the timeout message and Toru's loss line 104.
The survival rule gives Toru's victory line and West's line 103.
Both routes reach the next day, so that scene alone cannot establish
the outcome. Omit `--melonds` to run only the ARM checks.

## Finish on the opening straight

To shorten the course 1 time trial, edit the mode 0 branch of
[Race_CheckFinish](../../src/ov029/race_finish.c). It runs after
movement. Zero life ends the race first. At the exact time limit,
timeout wins even if the rider has reached the goal. Otherwise the
original rule accepts a completed lap or a road without a successor.

Start with the original code and files. Verify the base before editing.

```sh
ninja sha1
python tools/check_story_race.py build/eur
```

Replace the single `else if` line in case 0 with these two lines.

```c
        } else if (gRaceState.context->drivers[0]->laps > 0 || gRaceState.context->drivers[0]->road->end
                   || (gRaceState.context->settings->course == 1 && gRaceState.context->drivers[0]->roadIndex >= 120)) {
```

This keeps the two original ways to finish. The extra condition applies
to **every** mode 0 race on course 1. The index counts from zero within
the current road table. On this route the
rider starts on `01_00` and reaches row 120 before the first turn.
The course, time limit and story scripts stay unchanged.

```sh
ninja mod
python tools/check_story_race.py build/eur/mod --short-finish
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur --finish-link build/eur/mod
```

**ARM.** The [story check](../../tools/check_story_race.py) looks up
midpoints of segments 119, 120 and 121 on the loaded road. It supplies
the rider state to the linked frame update with movement and the clock
intercepted. Only the edited build finishes on 120 and 121. Row 119
and the course 2 selector stay active. The selector control reuses
the first course geometry. The check calls the result exporter and
[story transition](../../src/main/game_startup.c) separately, stopping
at the request for overlays 31 and 28. See the [outcome checks](../code_progress.md#race-finish).

**melonDS.** The [gate fixture](#drive-the-opening-straight) accelerates
on the same straight twice. The original rider advances at least 36
minimap pixels. In the edited race the rider advances 33 pixels, then
the scene returns to Toru. The check requires Toru's line 100 and
West's line 103 before the next day. The [timeout](rpg_ws.md#change-a-story-time-limit)
instead leads to line 104. Reaching the next day alone cannot distinguish
the results. To follow both outcomes through Save and Continue, try the
[victory write](rpg_ws.md#save-a-victory-variable) with the shortened race.
An unmodified full lap remains open.

To check the timeout with the new finish still in place, use the
[seven-second CSV edit](rpg_ws.md#change-a-story-time-limit) as well.
After configuring with `--rpg-ws`, change only the `crs01` limit and run these checks.

```sh
ninja mod pac
python tools/check_story_race.py build/eur/mod --short-finish --limit-rom build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --limit-rom build/eur/pac/yugioh2011_eur.nds
```

This comparison releases the accelerator after 16 pixels. The mod with
180 seconds is still racing at eight seconds. The combined build times
out at seven seconds and returns through Toru's loss dialogue. Restore
`seconds` to 180 before checking the original ROM.

To restore the game, remove the extra condition and close the original
line with `) {` after `->end`.

```sh
ninja mod sha1 pac-sha1
python tools/check_story_race.py build/eur build/eur/mod
```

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

The slot traversal test fixes `rand` at 99, substitutes resource setup, road lookup,
intersection and ordinary object construction, and checks polygon data,
constructor arguments and total counts. It observed 73 objects across
the original tables and 74 after the insertion in both the base and
`shift-handoff` links. The same test also checked a one-unit X edit
in the first polygon of file 1 and in slot 8 of file 2. Only those
three members changed. Reverting the JSON restored the exact ROM.

**Open questions.** The other object types, pool capacity and collision
behavior still need in-game checks. Keep counts
unchanged for gameplay experiments until those limits are known.
