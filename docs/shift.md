# Editing code and data

## Build a local change

Start with the [normal setup](../INSTALL.md). Run `ninja sha1` before editing. Pick a
source listed as `complete` in its module's `delinks.txt`. For example, an edit to
`src/main/deck_list.c` or `src/main/card_lists.c` goes into the ROM. An incomplete
unit still links its original object.

```sh
ninja mod
```

Open `build/eur/mod/yugioh2011_eur.nds` in the emulator. Use a separate test save.
Inspect `build/eur/mod/arm9.o.xMAP` for the new addresses. The matching and mod
links share compiled objects but keep their linker scripts, binaries, ROM metadata
and ROMs separate. Running the default build after editing checks the edited
sources against the original again.

Keep the ranges in `delinks.txt` in **original ROM coordinates**. The linker handles
growth. When a compiled object gains its first `.rodata`, `.data` or `.bss` section,
the mod link includes it at the end of that section in the owning module, before
the final alignment. Existing sections stay in their original object order.
Use symbolic references from C, including for pointers in tables. Adding a new
translation unit still requires the [normal workflow](../CONTRIBUTING.md).

## Repeat the relocation test

Run this on the matching sources. It requires the ordinary ROM to pass SHA-1.

The checker also compares two [packed index tables](dsd_fixes.md#15-sound-work-buffer)
byte for byte. In the main growth test the tables move by 96 bytes.
The old relocation records added 96 to four words inside them.

The eight [story option loads](dsd_fixes.md#16-story-duel-options) also
exercise the main growth test. The literal at 0x020170A0 stays in place
while its value changes from 0x020B8F24 to 0x020B8F84. The seven literals
in overlays 3, 6 and 42 point to the same shifted word. In `shift-ov006`
the five sites in overlay 6 move by 96 bytes and still point to 0x020B8F24.

The [player slot setters](code_progress.md#player-slots) and the
[partner and opponent setters](code_progress.md#partner-and-opponent-slots)
follow the main code insertion. In `shift` all 79 pointer literals move
by 64 bytes. The targets move by 96 bytes for the game state, duel setup
and display effects, and by 128 for `gSaveProfile`.
The [test](../tools/test_transition_overlays.py) changes each shifted
pointer in isolation and checks that the diagnostic identifies its site.

```sh
ninja shift
python -m pytest -q tools/test_shift.py tools/test_transition_overlays.py
```

The generated `build/eur/shift/link.lcf` reserves space directly after four object
sections. The inputs under `src/` and `config/` stay untouched.

| Module | After | Extra bytes |
| --- | --- | ---: |
| main | `deck_list.o(.text)` | 64 |
| main | `card_lists.o(.rodata)` | 32 |
| main | `deck_list.o(.bss)` | 32 |
| overlay 1 | `func_ov001_02141708.o(.text)` | 64 |

The first overlay group moves by 128 bytes. The groups originally at 0x0214c840
and 0x0215ca40 move by 192 bytes because they follow overlay 1. The end of the
largest branch of the [load tree](rom.md#arm9-overlays) moves from 0x0239a120
to 0x0239a1a0. Check the addresses in the map if an anchor is renamed or a unit
is merged. Update the fixture and its independent expectations together.

`tools/check_shift.py` reads the ROM header, module parameters, all 50 overlay
records and both sets of uncompressed module binaries. It decodes the original
and shifted branch destinations, checks the instruction modes and checks the
change in each address against the target module and insertion point. Multiple
candidate owners must agree on the displacement. It also checks the arena
boundary, selected menu references and 18,051 Thumb pointers in the read-only
tables of overlays 3 and 5 independently of the relocation list.
[Analysis fixes](dsd_fixes.md#9-references-exposed-by-the-shift-test) explain
how those references were recovered.

## Grow each duel overlay separately

Run `ninja shift-duel` to build and check two more ROMs. Each target can
also run on its own. Its output directory is `build/eur/<target>/`.

| Target | 64-byte insertion | Expected effect |
| --- | --- | --- |
| `shift-ov003` | Before the first read-only table at 0x0226c210 | Overlay 3 code stays put. Its tables, initializers, data and BSS move together with overlays 5, 41, 47, 48 and 49. |
| `shift-ov005` | Before the first instruction at 0x022c5900 | Overlay 5 keeps its load address. Its code and tables move within the module. All other overlays stay put. |

Both links move the arena boundary to 0x0239a160. A table in overlay 5
changes its absolute address in both tests, but its offset in the module
changes only in the second. Pointers back to code in overlay 3 must keep
their original values. Each test checks the table slots and destinations
separately, along with the same relocation, header and module checks as
`ninja shift`. These are static checks. A duel in the emulator still needs
to exercise the calls in both directions.

## Separate overlays 47 and 49

Both overlays load at 0x022DC640. Moving the common base by itself
cannot detect a reference assigned to the wrong overlay. Run
`ninja shift-aliases` to build three links with different amounts of
space before the original contents. The targets also run individually.

| Target | Before overlay 47 code | Before overlay 49 data | Overlay 48 base |
| --- | ---: | ---: | --- |
| `shift-ov047` | 64 bytes | 0 | 0x022DE680 |
| `shift-ov049` | 0 | 64 bytes | 0x022DE640 |
| `shift-shared` | 64 bytes | 128 bytes | 0x022DE680 |

Overlay 48 follows the end of 47. The arena boundary stays at
0x0239A120 in all three links. In addition to the relocation checks,
`tools/check_shift.py` checks the original and shifted values of
[40 literal sites](dsd_fixes.md#10-overlays-47-and-49) independently
of the owner list. It compares all 256 bytes of the command table.
Run `python -m pytest -q tools/test_shared_overlays.py` for the
regression tests, including wrong-owner and damaged-table cases.

Extracting each of the three packaged ROMs into a fresh directory
with `dsd rom extract` reproduced all 50 linked overlay binaries.
In Unicorn, the ITCM loop at 0x01FFD4F4 read the table at the expected
address in each link. A synthetic stream covered all 14 command values
used by [the geometry editor](../tools/geometry.py) and two commands
with opcode 0x30. The loop advanced by the expected number of words
and updated only the two intended parameter halfwords. This isolated
test does not exercise overlay loading or rendering in the game.

## Follow the transition from overlay 2 to 16

Run `ninja shift-transitions` on matching sources. The terminal request
in overlay 2 and its first local stage both point to 0x02151B00 in BYYP.
They [belong to different overlays](dsd_fixes.md#11-overlay-2-terminal-callback).
Eight links test startup and title pointers. The ninth, [New Game](#new-game),
changes two overlays loaded after the title screen. Two more test the
[main menu destinations](#main-menu-destinations). All eleven insert
space before the first instruction of each selected overlay.

| Target | Bytes added | Terminal request | First local stage | Callback in overlay 31 |
| --- | --- | --- | --- | --- |
| `shift-ov000` | 32 | 0x02151B20 | 0x02151B20 | 0x0217D094 |
| `shift-ov002` | 64 | 0x02151B00 | 0x02151B40 | 0x0217D094 |
| `shift-ov016` | 128 | 0x02151B80 | 0x02151B00 | 0x0217D094 |
| `shift-ov028` | 192 | 0x02151B00 | 0x02151B00 | 0x0217D154 |
| `shift-transition` | All four above | 0x02151BA0 | 0x02151B60 | 0x0217D154 |
| `shift-ov006` | 96 | 0x02151B00 | 0x02151B00 | 0x0217D094 |
| `shift-ov031` | 224 | 0x02151B00 | 0x02151B00 | 0x0217D174 |
| `shift-handoff` | All six overlays | 0x02151BA0 | 0x02151B60 | 0x0217D234 |

Overlay 0 moves the load address of both 2 and 16. Overlay 28 moves
the load address of 31. In either combined link, read the first two
pointers at offsets 0x894 and 0x8A4 in the linked overlay 2 binary.
The 64 bytes added inside overlay 2 move the sites in the file.
The 32 bytes added in overlay 0 only move its base in RAM.

In `shift-handoff`, the callback in overlay 31 moves by 192 + 224 bytes.
Six pointers must follow it. Their original addresses are 0x021522C8 in
overlay 2, 0x02191798 in 6, 0x02151B1C in 16 and 0x0215F734, 0x0217E530
and 0x0217F8F4 in 31. The checker verifies these sites independently
of the relocation list.

The [story entry replay](formats/rpg_ws.md#dispatching-registered-entries)
checks the selector and registration table in overlay 31. The table
moves from 0x021BCB78 to 0x021BCC58 in `shift-ov031` and 0x021BCD18 in
`shift-handoff`. The script offsets stored there remain relative to the
script code. The static check covers 22 additional references. In
`shift-ov031` the replay rejected six isolated one-bit changes to the
two selector inputs, copied state, argument truncation, array clear
and field bounds.

The [case 5 replay](formats/rpg_ws.md#following-command-3) checks a
stack copy, the aligned script data base and two map path buffers.
The static checker also covers 18 references in the interpreter
adapters and model handlers. Flipping bit zero at each site in an
isolated copy failed the check in `shift`, `shift-ov031` and
`shift-handoff`. The linked replay also rejected seven individual
instruction changes in `shift-ov031`. In `crs01`, they changed the
copy source or destination, a register or stack argument to 0x0217173C,
the model path pointer or the flags. In `pop01`, the changed instruction
shifted the animation pointer by four bytes.

The [map loading replay](formats/rpg_ws.md#map-loading-for-command-0x80)
continues into overlay 28 and returns through the slot release in 31.
The static check covers another 31 sites in 28 and 17 in 31. These
include the file reader, constructors, callback, shared allocator and
layer lists. Flipping bit zero at each site failed independently in
`shift`, `shift-ov028`, `shift-ov031` and `shift-handoff`.
In `shift-handoff`, the `pop01` replay also caught 13 individual
instruction changes affecting allocation counts, the initial vector,
layer links, callbacks, path copies, reference counts and release.

The [map replacement replay](formats/rpg_ws.md#releasing-and-replacing-map-slots)
adds 20 pointer checks in overlay 31 for the interpreter, countdown,
list heads and reset calls. Flipping bit zero at each site separately
failed in `shift`, `shift-ov031` and `shift-handoff`. The base replay
of `dae05` caught seven separate instruction changes in RAM. Five
affected VM suspension, the wait state, its gate, decrement or resume.
Two shortened the slot loop or changed the node field used to find
the layer owner.

The [multi-slot replay](formats/rpg_ws.md#loading-several-map-slots)
checks both links as layers enter and leave nonempty lists. In the
base link, replacing one store at a time with a no-op caught six
errors in `crs01`. Stores at 0x02173300, 0x02173308 and 0x02173310
set the owner, previous node and ordinal. Stores at 0x021733D8,
0x021733DC and 0x021733E4 update the next pointer, head and previous
pointer on removal. Changing the first four bytes of slot 2's model
after releasing slot 1 also failed the comparison.

The [script branches](formats/rpg_ws.md#a-conditional-release-in-dae05)
exercise ten more pointers in overlays 28 and 31, including the Thumb
entry points for the Y rotation and variable setter. Flipping bit zero
at each site failed individually in `shift`, `shift-ov028`, `shift-ov031`
and `shift-handoff`. The base and `shift-handoff` replays each detected
12 isolated instruction changes in RAM. They affected the rotation
matrix, position, layer fields, scene words, language mask, region
offset and variable reads or writes.

The [background selection branch](formats/rpg_ws.md#background-selection-in-dae05)
adds five overlay 31 pointers. The literal at 0x02163A08 targets the
angle setter at 0x0216D48C. Four literals at 0x0216D3F8, 0x0216D42C,
0x0216D458 and 0x0216D4DC point to the actor array at 0x021BD348.
Giving any of them only the 192 bytes of growth inherited from
overlay 28 in `shift-handoff` fails the static check. A one-bit change
at each site also failed individually in `shift`, `shift-ov028`,
`shift-ov031`, `shift-handoff` and `shift-menu`. The base and
`shift-ov031` replays each rejected seven changes in memory affecting
the two position copies, two angle copies, background callback, BG3
control and resource release.

The [minimap and dialogue branches](formats/rpg_ws.md#minimap-and-dialogue-in-dae05)
add 30 checks for pointers in overlay 31, including both VM wait
references, the minimap enable word and the localized message paths.
Flipping one bit in each pointer failed independently in the same
five layouts. In the base and `shift-ov031` links the replay rejected
nine instruction changes per link affecting the divisor, signed origin
scale, BG2 scroll, marker visibility, index length, name ID, wait
state, choice copy and optional third argument. The origin test uses
a nonzero X. The original zero masks a wrong shift. The wait check
runs at dispatch return as well as after the VM yields, since the
later state alone can hide a wrong value written by the handler.

The caption adds 17 pointer checks in overlay 31. In `shift-handoff`
the key halfword at 0x0215B928 moves by 192 bytes with overlay 28,
the caption object at 0x021BCF00 moves by 416 bytes with overlay 31
and the font flag at 0x020B2474 stays in place. Each of the 17
one-bit changes failed separately in all five layouts. The base and
`shift-ov031` replays each rejected six instruction changes affecting
the glyph X position, color, A button, map state, clear range and
interpreter call.

The [static check](../tools/check_shift.py) tracks 91 literals from
0x020030EC to 0x02007950 for the font loaders, page helpers,
[LCFont readers](formats/lcfont.md#drawing-into-tiles),
[shared renderer](arm9_main.md#text-layout-and-wrapping), [drawing passes](arm9_main.md#text-drawing-passes),
[measurements](arm9_main.md#text-measurements-and-line-breaks) and
[formatted output](arm9_main.md#formatted-output). In `shift`
all sites and the targets of 26 Thumb pointers stay fixed. The mask tables
and font names move by 64 bytes, the paths, text state and sheet
pointers by 96 bytes and the profile at 0x0212406C by 128 bytes.
Changing one bit at each site separately failed all 1,547 checks
across the 17 layouts. The [test](../tools/test_shift.py) also exercises
every site with synthetic input.

The [text page unit](arm9_main.md#text-page-helpers) adds four
checks alongside the language pointer at 0x02003480. Two literals
point to the default page's color pair and three to the renderer
state. Both targets move by 96 bytes in `shift`. All 85 single-bit
changes to these five literals failed across the 17 layouts.

The [page break replay](formats/rpg_ws.md#page-breaks-in-dae05) also
checks the preserved prefix of sub BG memory and the cursor across
confirmation. With a 255-byte edit that fills the last page, all
four tested links resume after message 451. If the reader consumes
the terminator first, the cursor instead reaches the neighboring
buffer. The [editor](formats/rpg_text.md#confirmation-of-system-message-451)
checks for this case.

Two more pointers at 0x021CF230 and 0x021CF240 in overlay 6 refer to
local ARM functions at 0x021522F4 and 0x02152364. Overlay 2 uses those
addresses for its dispatcher and stage table. The two functions in 6
move by 32 + 96 bytes to 0x02152374 and 0x021523E4. The symbols in 2
move by 32 + 64 bytes instead. Extracting the eight ROMs with
`dsd rom extract` reproduced all 50 linked overlays in each case.

Run the regression tests without ROMs or use the optional CPU test
on the generated BYYP links. The latter requires Unicorn (tested with
`unicorn==2.1.4`) in the active Python environment.

```sh
python -m pytest -q tools/test_shift.py tools/test_transition_overlays.py
python tools/check_transition.py build/eur build/eur/shift-transition build/eur/shift-handoff build/eur/shift-setup
```

The CPU test runs `Startup_InitDisplays` in isolation with overlays 0
and 2 resident. It supplies two allocations, synthetic Slot-2 metadata at
0x02FFFC30 and the presence result at 0x02091F6C. Eleven cases exercise
the actual predicate at 0x02011B84, including a match on an extra ID.
The actual ARM and Thumb code clears VRAM, OAM and palettes, sets the
bank registers and initializes the sprite buffers. The test checks the
two transfer callbacks, display flags, brightness and initial logo pair
in regions 0–3. RAM stands in for video memory and registers. This
does not simulate display timing or the hardware effects of bank mapping.

The [sprite test](code_progress.md#sprite-buffers) also allocates both
screens with a single mask, fills 32 affine slots and queues 128 sprites
per screen. It checks rejection of sprite 129, bucket order, intact
coefficients, the other screen's OAM and the reset state. It records
`DC_FlushRange` and disables DMA so both GX callbacks execute the real
CPU copy path. Cache effects, DMA timing and rendered pixels remain untested.

Two negative checks used independent copies of the reference link in
emulated RAM. Changing the copy length at 0x020159EA from six to eight
overwrote the affine coefficients and failed the OAM comparison. Lowering
the allocation limit at 0x02015996 from 128 to 127 failed the final
record address check.

The [touch test](code_progress.md#touch-input) substitutes the panel
initialization, sample request and raw result. It supplies reciprocal
scales of 2^18 so that the linked SDK converts four raw units to one
pixel. It checks retries, both axis limits, invalid samples, one-pixel
movement, lid closure, deferred edges and the 30-update tap window.
It also checks the pointer at 0x02168B28 in overlay 29. In `shift`,
that pointer follows `gTouch` from 0x020B6A30 to 0x020B6A90.
The test ran on the base, mod and 17 shifted links. Physical sampling
and calibration against a real panel remain untested.

Three independent changes in emulated RAM failed the expected checks.
Extending the mask at 0x02015C60 to 31 bits triggered a spurious double
tap. Clearing the validity field instead of contact at 0x02015A88
failed the lid test. Raising the threshold at 0x02015AB6 to two
left X at 41 when the next accepted value should have been 43.

The [frame test](code_progress.md#main-frame-helpers) fixes VCOUNT at
190, 191, 192, 199 and 200 with idle queue stubs. It checks the callback
slot, interrupt mask and early exit. It resets each bank assignment in
isolation, checks both engines' scroll words and exercises the adjacent
duplicate remover with three-byte records and guard bytes. It compares
the population count with Python's `int.bit_count()`. Twelve
[sorted searches](code_progress.md#sorted-array-search) check the order
of comparator arguments, every probe, the saved index and the return
value. Cases include a single record, eight equal records and a run
starting at index 1. Both key and records must stay unchanged.
Seven independent changes in `shift` RAM failed these checks. Removing
the initial decrement at 0x02015168 still returned the correct first
index for `aaa` but repeated the comparison at index 1. Changing the
lower bound test at 0x0201517C caused a probe before the first record.
The other cases changed the backward branch, result increment, saved
index on hits or misses, and return value on misses.

For both texture load wrappers, the test fixes VCOUNT at 191, 192, 204 and
205. It stubs the two synchronization calls and checks their order and the
frame counters, including the unsigned decrement from zero. The actual GX
code saves the bank mask and returns the bank to LCDC on both paths.

The queue test removes the idle consumer stub and runs all five transfer
kinds. It records file processing and release calls, checks full and empty
queues, cancellation, completion, cursor updates and guards around the
0x72C-byte reset. With the DMA channel at 0x020AEA38 set to −1, the GX
routines copy a word through `MIi_CpuCopy32` into simulated LCDC memory.
The test checks the destination offset and restored bank mask for texture,
texture palette and both extended palette paths. DMA and rendering are untested.

The [gradient test](code_progress.md#main-frame-helpers) compares every
color and both guards for seven inputs. A write hook checks bank I during
each store. A separate run starts at 0x02183D10 in overlay 3 and stops at
0x02183E30. It substitutes `File_Load` with decompressed members of the
linked ROM's `duel2d.pac` and supplies white as the input color. All 16
[file choices](formats/ntbg.md#edit-colors) are checked byte for byte,
including the four files that must remain unchanged. This covers the
selection and palette update before rendering.

Ten [post-duel cases](code_progress.md#interrupt-setup-and-duel-records)
exercise the linked story writer, reward check, event append and
transition request. The test supplies January 2, 2000 to `RTC_GetDate`
and starts with empty event stamps. It checks day 1 and order 0 for
event 0x142, preservation of unrelated reward bits, and the pending
callback for both (7, 42) and (31, 28). The check ends before loading
the destination or saving to backup memory.

Three independent changes in emulated RAM failed the first case.
Changing the unsigned branch to a signed one at 0x02015D94 lost the
request, replacing event 0x142 with 0x143 left the stamp unset, and
changing the second index from 42 to 41 failed the destination check.

The startup test runs `Game_Init` with synthetic J, E, P, K and unknown
region bytes. It runs the ROM header accessor, interrupt setup,
[task initialization](arm9_main.md#frame-task-manager), heap callback
setters, language mapping, VRAM clear and transition request. Each case
overwrites the 0x4F4 bytes of task state with 0xA5 before startup and
compares the full result, including 25 list heads, twelve masks and
both relocated heap callbacks. It also checks the state boundary,
neighboring profile bits and both request indices. The signature error
case must skip the profile probe. Hardware initializers, owner data,
backup operations, error handlers and the region-zero probe use test
doubles. These cases check routing only.
Four separate changes in copies of the base ARM9 failed the test as
expected. They assigned P to region 3 at 0x02015F02, inverted the branch
at 0x02015F56, shortened the clear by four bytes at 0x02015F94 and
advanced the dispatcher pointer at 0x02015FC8 by four bytes.

The dispatcher test reads the callback at 0x02015FC8 in main and checks
the [startup dispatcher](code_progress.md#overlay-2-startup-logos).
It supplies zero and one to test each of the first three stages,
executes stage 3 and checks that both display buffers are freed
before the transition groups. Stage 4 is the null entry. Separate calls
execute stages 1 and 2, sample brightness at both ends and the midpoint
of each fade in regions 0 and 1, and exercise both profile outcomes.
The test substitutes file, card, save, input and display operations.
It also runs the loader separately for regions 0 through 3 and an
out-of-range value of 4. A file hook supplies decompressed members of
`logo.pac` from each test ROM. The actual string comparison, target
initializer and graphics dispatcher run. Hooks on the PALT and BGDT
handlers check block order and layer selection before each file release.
No pixels are rendered by this test.
After main consumes the request, the test replaces overlay 2
with 16 in memory and calls the installed function. It then loads 31
and 28 and executes the dispatcher in 31. Only a stage result of one
advances the index. In stage 1 the middle of three calls supplies that
result. The test makes the final call return a conflicting value.

The jump table at 0x0217D134 selects the next request using the word at
0x021CAB5C. The [title test](../tools/check_title.py) runs 0x0217A4E0
separately and records the sprite slot and path passed to 0x02167644.
For language IDs 0–6 the suffixes are `j`, `EN`, `GE`, `FR`, `IT`, `SP`
and `KR`. Addresses in this table refer to the unshifted link.

The [title graphics replay](formats/nclr.md#title-copyright-palette) runs
all nine loads in 0x0217A4E0 for languages 0–5 and the separate caller at 0x0217919C.
Slot 4 uses a two-way choice independent of the four label slots below.
Slots 5 and 6 load the [same bike files](formats/multicell.md#title-bike)
and select different groups. The [localized labels](formats/multicell.md#localized-title-labels)
load in order 2, 1, 0, 3. The last request for language 6 has no matching
graphics in BYYP. Slots 8 and 9 load the [wing and wireless icon](formats/multicell.md#selection-wing-and-wireless-icon).
The static check covers 31 pointers for the labels and 18 for the last
two slots, including the profile language, coordinate table and draw state.
Two further pointers at 0x0217B638 and 0x0217B63C select the bank
owner and position record for the [final copyright draw](formats/multicell.md#title-menu-draw-order).

| Value | Sprite prefix after `/data/title_` | Requested indices | Loaded IDs | Next callback |
| --- | --- | --- | --- | --- |
| 0 | `newgame_` | 7, 13 | 1, 13 | 0x0214CEF4 in overlay 13 |
| 1 | `newgame_ex_` | 7, 18 | 1, 18 | 0x0214E104 in overlay 18 after a call to 0x0217CFB4 |
| 2 | `continue_` | 7, 18 | 1, 18 | 0x0214E104 in overlay 18 |
| 3 | `wifi_` | 6, 1 | 6, 0 | 0x0219155C in overlay 6 |

Value 4 queues no request. Each valid exit unloads 31 then 28 and
installs the next callback. A second consumer call stays idle. A separate
loop checks all 50 index mappings with a null callback. The callback
setters run against memory-backed interrupt registers. This pass stubs
the overlay 31 stage handlers and sets the selection directly.

A second test runs the three title stages with synthetic save data.
Without a profile the menu starts at 0 and skips 1 and 2. A profile
starts at 2 and enables 1 only when story flag 0x2C0F is set. For all
four combinations, Start skips the intro. Up and Down stop at the ends
of the list and A confirms Wi-Fi. A separate touch run rejects (47, 128)
and accepts (48, 128) on release. Both paths check the confirmation
timer, brightness on both screens, buffer releases and request (6, 1).

Without a profile, two more runs confirm New Game with A or touch.
The hit box includes X = 48–208 and Y = 48–80. Dragging one pixel
past any edge before release leaves −1 at context + 0x1C and cancels
the selection without another backup probe or a reset.

Input at 0x0217BCDC sets context + 0x0C. The next Down+A cannot change
the choice. On every update 0x02179768 reads the counter at +0x10
before 0x0217CA10 increments it. Only the selected row blinks, using
sequence 0 when the counter is divisible by four. Other rows use
sequence 1. After 21 draws the counter wraps and the signed fade at
+0x08 reaches −2. Both master brightness registers advance from 0x8002
to 0x8010 as stage 5 ends on draw 35. See the
[New Game screen test](formats/multicell.md#new-game-confirmation) for the pixel checks.

The static checker tracks the four sprite prefixes, the selection and
profile pointers at 0x0217BFA0–0x0217BFB4 and references to the menu,
buttons and brightness values at 0x0217CA00–0x0217CB58.
Scene construction, audio, save I/O, allocation, cache and physical
overlay operations are stubbed.

On exit 3, the test replaces the modules in RAM, clears their BSS and
runs 0x0219155C in overlay 6. Bits 8–10 of the word at
`gSaveProfile + 0x2438` map to utility language IDs `0, 1, 3, 2, 4, 5, 6, 1`.
For each tested region (0, 1, 2), only ID 0 gets flag 0x10. The Thumb
entry at 0x021B1884 validates the arguments and installs the callback
at 0x021B2225. Six invalid argument pairs return −1 before the first frame.
The static checker tracks six more literals in overlay 6. The one at
0x02191794 points into main. The other five point into overlay 6,
including the callback whose address must retain its Thumb bit.

Across all 24 region and language combinations, the real interrupt
wrappers run before and after the utility. IME is zero and the CPU IRQ
mask is set during the simulated frame. On return, IME is one, IE is
0x400A1 from an initial 0xA0, the CPU mask is clear and the first DTCM
handler points to `Game_HandleVBlank` with its Thumb bit set.

A separate [startup test](code_progress.md#interrupt-setup-and-duel-records)
checks both IE writes, the neighboring DTCM pointer, DISPSTAT and all
eight combinations of VBlank callbacks. Calling the handler directly
increments the pending frame count before visiting slots 3, 2 and 1
in that order. The scanline slot stays idle. The DTCM flag at
0x027E3FF8 changes after the callbacks. The test uses memory-backed
registers and does not simulate IRQ timing.

With the flag at `gDuelSetup + 0x7A0` set and BG3 hidden, a counter
of 60 at +0x7A4 sets BLDALPHA to 0x10 and enables BG3. The counter
resets to 1 and advances to 2 in the same call. The test covers a full
44-frame cycle with BG3 visible, zero and wraparound. Remainders 19–43
copy ten colors from six successive rows of `sVBlankPalettes` to 0x050001E2.
The test checks the linked table and the destination independently.
Row zero is white. Each successive row replaces one more white pair
with 0x294A and 0x3DEF, starting at the left.
The first five rows last four frames each and the last lasts five.
Changing the length at 0x02016098 to 22 bytes or pointing the first
row at the second failed the guarded copy check at frame 19. Zeroing
the second color in row 1 in emulated RAM failed the table check
before the first frame.

The test intercepts the heap calls and probes the reward check with
one missing result at a time, then selects every single and ordered pair
and one unknown pair using a synthetic profile.
Four independent changes in a RAM copy of `shift` failed the checks
as expected. They cleared the handler's Thumb bit, changed heap group
3 to 2, skipped single 73 instead of 72 and moved the pair base forward
by one record.

The test substitutes the utility's initialization, frame and cleanup
handlers. After one simulated frame it checks restoration of the pointer
at 0x020AC2B4, release of the 256 KiB work buffer, palette clearing and
brightness writes. The loader receives unloads for 6 and 0, then loads
for 28 and 31, reversing the earlier order from overlay 16. After the
last case, the test loads the two binaries and runs stage 0 of the
dispatcher again.

### Main loop

The same replay runs [heap routing and group cleanup](code_progress.md#heap-routing-and-cleanup)
on two expanded heaps before the main loop checks. This separate CPU
instance uses the linked allocator, visitor and interrupt routines.
It then runs [overlay initialization and loading](code_progress.md#overlay-loading)
with synthetic overlay sizes and arena limits. The file table size
query returns 0x1800. The next call passes that size and the linked
8 KiB buffer. Overlay metadata, file operations, the two overlay 41
callbacks, IRQ mask setup and cache writeback are controlled.

The [linked heap setup](code_progress.md#overlay-loading) starts after overlay 49 at startup and at the
arena low address for the duel pair. Request 31 queries 31 and 47 but
uses the end of 31. The test checks the new heap header each time.
Rejecting 31 still attempts overlay 1 and leaves the previous IDs
with the loaded flag clear. A separate extra load changes the DMA
field in emulated RAM and checks the retained second ID on unload.

With the actual overlay table from each ROM, the test exercises all
five special indices in each slot. Pairing each with 30 checks table
priority. Index 20 alone must leave the special layout despite the
sixth pair in the table. The test allocates a block in the restored
heap, repeats the same request and checks both the payload and the
used-block list before freeing it. It also checks the order of the
overlay 41 callback calls. Eight independent base RAM mutations failed
the replay, covering loop bounds 4 and 6, second-slot comparison,
both callbacks, heap reuse, the shared handle and the active flag.

The [sound checks](code_progress.md#sound-initialization-and-timer)
run the linked VBlank setter, check initialization on success and failure,
and verify shutdown. They cover a two-frame countdown, immediate expiration
at 0 and −2, repeated polls and reset while active. The ARM sound routines
are intercepted, so the checks establish call order and arguments only.
Audio output remains untested. In separate RAM tests, changing the fifth
argument from 24 to 25, decrementing twice per frame or skipping the cue
clear each failed its corresponding check.

The [model overlay test](code_progress.md#duel-model-overlays) uses
the overlay table from each tested ROM for queries about 5 and 49.
On the base link the secondary heap starts at 0x022E2820, after
overlay 49 including BSS, and ends at 0x0239A120, the image end of
overlay 5. The test allocates and frees a group 5 block, then repeats
the model load. The second load increments +0x18. The first unload
restores overlay 5 and retains the heap. The second releases it.
With +0x34 set, loading 49 skips heap creation and unloading 49
leaves the second slot empty.

File operations, cache writeback and link mode are controlled.
In separate base RAM tests, changing the excluded mode from 12 to 13,
using the image size in place of the BSS length or incrementing the
depth by two failed the checks.

The frame tests below substitute callbacks to isolate loop behavior.

`Game_MainLoop` at 0x02016394 checks the function pointer at
0x020B910C + 0x28 on every iteration. When it is null, `Game_RunFrame`
at 0x020162E4 updates input, applies the pending transition, checks
the lid and dispatches the current overlay callback once. After
[queue processing](#frame-queue-processing), a signed transfer cursor
below 51 repeats the updates and queue processing without dispatching
the overlay callback again.

With the alternate handler installed, the loop calls overlay 28 at
0x0214CA5C before applying the transition and checking the lid. After
the overlay callback, it reads the handler again. If the pointer has
been cleared, the loop synchronizes and accounts for pending frames
instead of invoking the handler.

Both paths use the first nonzero request word in the following order
after a nonzero callback return. The loader translates request indices
to ROM overlay IDs.

| Offset from `gDuelSetup` | Request indices | ROM IDs | Callback |
| --- | --- | --- | --- |
| +0x7E4 | 22, 1 | 21, 0 | 0x02152804 |
| +0x7AC | 7, 18 | 1, 18 | 0x0214E104, or 0x0214E1F4 when the halfword at 0x020B910C + 0x2E is nonzero |
| +0x7C4 | 31, 28 | 31, 28 | 0x0217F7A4 |

The [loop test](../tools/check_transition.py) stops at the next
iteration in 20 cases per link. It runs the linked request writer,
substitutes updates and callbacks, and supplies transfer cursors
−1, 50 and 51. Separate changes in `shift` RAM that changed request
22 to 21, lowered the threshold to 50, used an unsigned comparison
or subtracted two pending frames each failed a check. This tests
dispatch order and accounting with controlled timing.

### Frame queue processing

The [frame test](../tools/check_transition.py) runs the linked
`Game_ProcessFrameQueues` with two script requests in slots 143 and 0,
one file transfer in slot 3 and a simulated scanline counter. The real
[script ring](../src/main/script_load.c) wraps at 144. The real
[transfer consumer](../src/main/display_transfer.c) scans 51 slots.
The test substitutes file loading, graphics application, release,
synchronization and the busy responses at 0x020019EC and in ITCM.

Each call tries to load the oldest request in mode 1 before accounting
for pending frames. With `waitForIdle` set and a nonzero overlay mode,
the busy checks at 0x01FFB854 and 0x01FFBA68 must both return zero in
one pass. A busy first check skips the second. The caller clears the
flag even when mode zero bypasses both checks.

| Case | Expected work after frame accounting |
| --- | --- |
| Forced drain on line 100 | Finish display transfers, then try mode 2 (apply) before mode 1 (load). Release both requests and leave the head and tail at 1. |
| Normal poll on line 191 | Apply slot 143, leave slot 0 unloaded and process the display transfer. |
| Line changes from 191 to 200 during a busy check | Keep the loaded handle in slot 143 and the display transfer pending. Both cursors stay at their initial positions. |

The two queue paths also run with and without the extra busy check
at 0x01FFBD00. In separate trials in `shift` RAM, changing mode 2 to
1 in either path exceeded the instruction limit. Redirecting the
wait-flag clear or admitting line 200 also failed the test. Actual
interrupt timing and ITCM completion on hardware remain unverified.

### Lid handling

The [frame test](../tools/check_transition.py) runs `Game_UpdateLid` at
0x020160E4 with both states of bit 15 at 0x02FFFFA8. It runs the linked
save-word getter, `Link_GetMode`, the LCD power-bit reader, `GX_DispOn`
and both brightness writes. It substitutes the power requests at
0x0208C43C and 0x0208C790 and supplies samples at 0x0208C7DC.

| Closed-lid condition | Observed behavior |
| --- | --- |
| Word at 0x02122980 and link mode both zero | Request sleep with arguments (12, 0, 0) immediately. |
| Mode 3, or mode 0 with a nonzero save word | Request power off without sampling. |
| Mode 1 or 2 | Retry failed queries. A sample of 1 increments the signed count at 0x020B6A7C. Other values clear it. Request sleep at 10 or above and power off below 10. |

All three paths turn the display on after the request returns and clear
0x020B6A80. An open lid increments that word and leaves the sample count
intact. With POWCNT1 bit 0 clear, the test observes a power-on request
followed by writes of 0x8007 and 0x400C for saved brightness −7 and +12.
With the bit set, both registers keep their old values. In `shift`,
`gFrameState` moves from 0x020B6A74 to 0x020B6AD4. In separate trials
in emulated RAM the test rejected a threshold of 11 and a redirected
subscreen write to the main brightness register. Physical sleep, wake
timing and the meaning of the sample value remain unverified.

### New Game

#### Existing profile warning

With an existing profile, selecting New Game takes the branch at
0x0217BE2C in overlay 31. The [title test](../tools/check_title.py)
runs all seven profile languages with and without story flag 0x2C0F,
using both keys and touch. To repeat the 28 cases per build, run
`python tools/check_transition.py build/eur build/eur/shift-ov031`.

* The menu starts on Continue. Up reaches New Game in one or two steps.
  Pressing B together with A blocks the warning. Touch selects New Game
  at (128, 48) or (128, 32) with the extra item visible. Release opens it.
* The warning sets both words at context +0 and +4 to 1 and enables
  layers 0xB00. Neither A nor Down confirms. B clears both words,
  restores 0x800 and requests sound 0x4B. The test watches the whole
  0x3338-byte profile for writes, compares its bytes and checks that
  no reset or second backup probe occurred. A can reopen the warning.
* **START takes precedence over B inside this warning.** The handler
  at 0x0217B9E0 displays the initialization message, calls `Save_Reset`
  and then `Save_InvalidateBackup`. It sets context +0x2C to 1 and the
  dispatcher increments it to 2 on the same update. B cannot cancel
  during the countdown. The update starting at 180 calls
  `Save_InitProfile`, then `Save_Reset`, sets +0x0C and begins the fade.

The [two GAME strings](formats/game_text.md#new-game-warning) share
the frame loader at 0x021799E0. It submits the first row of
`/common/MojiWaku.LZ5bg` at Y = 6, repeats the middle row 12 or 4 times
and submits the bottom row at Y = 19 or 11. The test checks both
PALT and BGDT dispatches per row. The text destinations are +0x40
and +0x3040 relative to the sub engine's BG0 character base. The intro
can leave that base at 0x06204000 instead of 0x06200000.

During initialization the test invokes the installed VBlank callback at
0x02178FF8 once before each update from timer 3 through 180. The helper
at 0x02178E18 increments the menu counter at +0x28 and writes one RGB555
color to 0x05000424. Each channel moves halfway from 0x28C0 toward
white over 32 ticks and returns over the next 32. The test checks all
178 samples and the removal of the callback on confirmation.

The static check covers five more pointers in overlay 31. The CPU
test detected nine single-bit changes in `shift-ov031` RAM. It uses
synthetic profile bytes, intercepts save operations and checks the
arguments to the text renderer. It stops before the next scene.
The [melonDS check](formats/multicell.md#new-game-confirmation) covers
the separate route without a profile.

#### New Game EX

Run `python tools/check_transition.py build/eur build/eur/shift-ov031`.
The [EX test](../tools/check_title_ex.py) adds 14 cases per build.
With a synthetic profile and story flag 0x2C0F set, Up from Continue
or a tap at (128, 64) selects route 1. B vetoes A on the menu.
At 0x0217BEF4 the game probes the backup, opens a ten-row frame
with [GAME 7511](formats/game_text.md#new-game-warning) and clears
bit 3 at profile +0x32E5. The test starts this byte at 0xAD or 0xA5,
checks the one-byte write of 0xA5 after each probe and watches the
rest of the profile for writes. Cancellation leaves the bit clear.

The answer handler at 0x0217B9E0 starts on No. START leaves the
prompt open. Left or Right toggles the choice. When A and B arrive
together inside the prompt, A selects the highlighted answer.

| Input | Touch area, inclusive | Result |
| --- | --- | --- |
| Yes | X 56–97, Y 98–121 | Probe again, request sound 0x4A and start the confirmation timer |
| No | X 144–185, Y 98–121 | Close with sound 0x4B and no extra probe |
| B | Either choice | Cancel with sound 0x4B and no extra probe |

Moving outside before release cancels the tap. Both buttons submit
sprite records on each answer update. The pressed button uses a tile
offset of eight. With no contact the cursor submits three more records
at X = 55, 71 and 83 for Yes or 88 pixels farther right for No.
0x0217903C animates entries 1 and 15 of the second sub OBJ palette,
reaching white at tick 16 and returning to the starting colors at tick
32. The test supplies the frame counter and checks the palette writes.
Closing the prompt requests a reload of copyright slot 4.

The linked loader opens and decompresses the frame, localized buttons
and cursor from Common. Korean retries the missing button member in
English. The test checks [tile transfers](formats/ntbg.md#edit-object-tiles)
and sprite records in memory. Seven additional pointer sites cover
the images and both palette effects. Eleven single-bit changes in
`shift-ov031` RAM were detected on the EX paths.

On the Yes frame the prompt still owns the screen and no menu labels
are submitted. The next 34 updates follow the ordinary blink and fade
sequence. Down+A cannot change the confirmed route. After releasing the
two display buffers, the dispatcher reaches stage 3 and calls 0x0217CFB4
at 0x0217D158. The [story reset](formats/save.md#new-game-ex-story-reset)
runs before the request for (7, 18). The transition consumer unloads 31
and 28, loads 1 and 18 and installs 0x0214E104. A second call stays idle.
In the separate dispatcher test Continue requests the same pair and
leaves both save sections intact.

Eight more pointer checks cover cleanup, the reset and dispatch. Twelve
single-bit changes in separate copies of `shift-ov031` RAM were detected,
including edits to the path, variable limits and second request index.
The test intercepts backup access, final transfers and text drawing.
Persistence and the EX prompt in melonDS remain open.

#### Setup after selection

`ninja shift-setup` grows overlay 13 by 64 bytes and overlay 18 by 160.
Both start at 0x0214C840. Check the two pointers at 0x0217D1AC in overlay 31.
They change from 0x0214CEF4 and 0x0214E104 to 0x0214CF34 and 0x0214E1A4.
The literal at 0x0214CF54 in the original overlay 13 must also point to
the new entry in 18. The fifth stage at 0x02153690 still points into
overlay 1 at 0x021469DC. The static check covers both stage tables,
three nested tables in overlay 13, the name table in overlay 1, their
terminators and the dispatchers' state pointers. The appearance screen
adds 21 literal checks. For example, 0x02151890 points to the VBlank
callback at 0x02151674 in overlay 13. Both move by 64 bytes in this layout.
Inside that callback the words at 0x02151680 and 0x02151684 refer to
0x0214C2C8 and 0x02143EE0 in overlay 1, which stay put.

Without a profile, the CPU test selects New Game with A or a touch
released at (48, 64). It rejects (47, 64), checks cue 0x55 and intercepts
one call to `Save_Reset`. Request (7, 13) loads overlays 1 and 13.
The dispatcher indexes eight entries at 0x02153680. A zero result keeps
both words at 0x02154104 intact. Results 1 and 2 advance the index and
clear the second word. The null entry requests (7, 18). The loader
unloads 1 and 13 before loading 1 again with 18.

Overlay 18 indexes three entries at 0x0215C0B0. The test checks one
initialization, the update and sprite calls for both displays, and a
call to 0x02033B5C with 0x08F00000 when entering stage 2 with the word
at 0x0215E694 clear. Setting it to 1 suppresses that call. The final
stage skips the display calls on completion. The next invocation returns
1. These dispatcher tests substitute stage results to exercise each path.

#### Country selection

The transition test runs [check_country.py](../tools/check_country.py) on a
copy of RAM after the title hands control to overlay 13. To compare the
original link with both ways of moving overlay 13, run

```sh
ninja sha1 shift shift-setup
python tools/check_transition.py build/eur build/eur/shift build/eur/shift-setup
```

Stage 0 reads bits 8–10 of the word at `gSaveProfile + 0x2438` and bits
0–2 of the byte at +0x0C. The test tries all 64 pairs. If both fields
are zero or both are nonzero, the game copies the string at +0x0D to
0x02154110. Otherwise it clears 32 bytes. Overlay 1 receives this buffer
and a separate 512 KiB workspace.

Stage 1 runs the three handlers at 0x02153778. With no previous choice,
region 2 selects JPN, GBR, DEU, FRA, ITA, ESP, JPN or JPN for language
values 0 through 7. Regions 0, 1 and 3 select JPN, USA and KOR. The test
checks seven graphics requests and four cursor paths against the ROM's
PAC directories. Both the D-pad and touch traverse the 42 codes at
0x02153828. The first 32 × 24 touch target begins at (4, 4). Targets
repeat every 36 pixels across and 28 down. Gaps reject input. After confirmation,
32 blink frames and 16 fade frames precede cleanup. The halfword at
0x02154134 holds the choice and overrides the default on re-entry.

#### Home region

Stage 2 uses the last highlighted index at 0x021D42CC. Only the eight
countries below enter the table at 0x02153F44. Confirming SWE with A
skips it. A synthetic press on USA followed by release on ARG stores ARG
but opens the US list. The test also presses and releases each eligible
flag without changing targets.

The three handlers at 0x02151CF8, 0x02152448 and 0x021529A8 run on ARM.
The first requests prompt 0x6D6 before switching the profile language.
Each list starts with [GAME message](formats/game_text.md) 0x1749 for
an unspecified region. The counts include that row.

| Country | Temporary language | Rows | Remaining message IDs |
| --- | --- | ---: | --- |
| FRA | 3 French | 27 | 0x170D–0x1726 |
| DEU | 2 German | 17 | 0x170D–0x171C |
| ITA | 4 Italian | 21 | 0x170D–0x1720 |
| JPN | 0 Japanese | 48 | 0x170D–0x173B |
| KOR | 6 Korean | 17 | 0x170D–0x171C |
| ESP | 5 Spanish | 19 | 0x170D–0x171E |
| GBR | 1 English | 11 | 0x173F–0x1748 |
| USA | 1 English | 51 | 0x170D–0x173E |

The test supplies the GAME tables from each build's `bin2.pac` and checks
the addresses returned by `GameText_Get` for all six visible rows on each
redraw. Left and Right scroll six rows at a time, clamped to the first
and last full pages. Up and Down move one row. Overlay 1 owns the scroll
state at 0x0214C22C and the update at 0x02141730. Five literal sites in
overlay 13 check these references when the overlays move independently.

A waits another 29 frames before the blink phase. Touch release inside
a row enters it immediately. The first target spans x = 12–223 and
y = 28–41 inclusive, repeating every 24 pixels down. On the first blink
frame the game writes the zero-based row plus the scroll offset to the
halfword at `gSaveProfile + 0x2C`. After 32 blink frames and 16 fade
frames, cleanup restores the original language and frees both display
buffers. The next call advances to stage 3.

#### Gender selection and name entry

The test continues through stages 3 and 4 after all ten country routes,
including SWE without a region list. In stage 3, 0x0214EB28 reads two
halfwords at 0x021D41A8 for the handler index and substate. The table at
0x021539A4 runs initialization, input and cleanup. The first handler asks
for GAME prompt 0x6AA and `GenderButton.LZ5bg`. The two touch targets
span x = 56–95 and 158–197, both at y = 76–115 inclusive. The test
checks the opposite corners and rejects coordinates just outside each
edge. Either horizontal direction toggles the choice. A or a release
inside a button starts 32 blink frames followed by a 16-frame fade.

Cleanup at 0x0214EA58 stores the choice at 0x02154130 and sets the
[profile colors and defaults](formats/save.md#new-game-profile-fields).
The test seeds both initial choices and checks that the country, region
and neighboring halfwords survive. The next frame advances to stage 4.

In overlay 1 the dispatcher at 0x021469DC uses the table at 0x0214BA88.
The three handlers at 0x02146458, 0x02146950 and 0x021469A0 run on ARM.
With profile language 5 and a synthetic initial name of `Test`, B deletes
the last character. Start selects button 3 and A confirms. The game checks
`Tes` with the [name filter](formats/pac.md#name-filter-tables) from the
linked ROM. Use [`--filter-rom`](formats/pac.md#edit-the-name-filter) to
test edited BW tables with the same code. Only cleanup copies the edited string from 0x0214C470 to
0x02154110. The terminator clears the scratch pointer and size at
0x0214C3BC and 0x0214C3C0. Overlay 13 then advances to stage 5.

The keyboard setup at 0x02147764, drawing at 0x02146D54 and 0x02148850,
glyph widths, file I/O, sprite submission and audio use test doubles.
A separate [keyboard check](formats/pac.md#add-a-western-name-prefix)
verifies rejection, deletion and acceptance in English in melonDS.
It stops at appearance selection. Hardware input and the persistence
of this corrected name remain untested.

#### Appearance and confirmation

The CPU test runs stages 5 through 7 on each of the ten routes above.
Each starts from a copy of main RAM so a previous name or pending overlay
request cannot affect the next run. The separate dispatcher test still
substitutes stage results to exercise other return values.

Stage 5 at 0x0214CC30 clears the country, gender and region workspaces
(40, 40 and 168 bytes) while preserving the selections and edited name.
At 0x0214FAD0 the first 16 sub-screen colors at 0x05000400 run from
white to black. Before the frame ends, 0x02150620 replaces them with
black to white and adds a second gradient from 0x2CC0 to 0x7AE8.
The test checks all three palettes. For internal entries 1–14 the game
interpolates each five-bit channel in sixteenths, rounding to nearest.
Entries 0 and 15 hold the exact endpoints.

Stage 6 at 0x0214CD20 fades in over 16 frames. After eight more frames
the opening dialog accepts A. The test changes and restores three
appearance options with Down, Right and A. Start selects the confirmation
row. The test opens the dialog, cancels with B, reopens it and confirms
with A. It checks the Spanish button resource, the final fade and the
[in-memory profile](formats/save.md#new-game-profile-fields).

Stage 7 at 0x0214CE60 starts a countdown of 30. The test calls
`Sound_Update` once per frame to advance it. Cleanup clears the VBlank
callback, releases display buffers 2 and 1 and requests text, card and
heap cleanup. The terminator then requests (7, 18) with the relocated
overlay 18 entry point. The test substitutes graphics transfers, avatar
drawing, audio and resource releases. It neither renders the character
nor writes a save.

#### Main menu initialization

[check_overlay18.py](../tools/check_overlay18.py) runs separately from
the dispatcher test. It starts with the button route's pending request,
applies the transition and runs the first stage with the original profile
in a private copy of RAM. Bytes +0x0C through +0x7B, including the edited
name, region and appearance, survive the transition to stage 1.

The stage at 0x0214D8B0 jumps to 0x0214CF98 with argument zero. Its
literal at 0x0214D8BC moves with overlay 18, targeting 0x0214D058 in
`shift` and 0x0214D038 in `shift-setup`. The static tests check 39
additional literals, including the profile in main and local menu assets.

Four synthetic profiles exercise the following paths in each link.

- Delays of 30 and 1 at 0x020A9E94 leave the stage and delay unchanged.
  Zero plays the pending cue through a stub and clears it to −1. A delay
  of −1 bypasses the cue. Bit 7 at 0x020B98FC gates the two overlay 1
  checks at 0x02146374 and 0x02146400.
- Modes 0x7003, 0x5003 and 0x3004 set both screens to −16 brightness.
  Mode zero preserves the test values +3 and −7. The menu consumes
  `gGameState + 0x12B0` and selects pages 6, 4, 2 and 0 respectively.
- The [collection check](formats/save.md#profile) uses the linked ROM's
  card properties and internal IDs. The test sets acquisition flags
  independently of owned copies, including excluded cards below the cutoff.
- The game resets OAM, LCDC memory and bank masks. It requests two
  graphics from Common and eleven from MainMenu. The test decompresses
  these files, checks block dispatch and releases, and verifies three
  RGB555 gradients at 0x05000680 and the enabled display planes.

#### Main menu input and exits

The test replays the profile from setup. Stage 1 at 0x0214D8C0
runs the input handler at 0x02153E44 with the menu at 0x02236450.
The first update after the fade consumes the mode. Zero opens the eight-item grid,
0x7003 selects state 4 after 11 waiting updates and the tested modes 0x5003 and 0x3004 select
state 2. Separate replays confirm the grid and [submenu](#main-menu-submenus) actions.

Queued notifications take priority over navigation. The setup route
opens notice 26. The synthetic profile at the collection threshold opens
7, 15 and 26 in order. The test checks the Spanish text pointers from
the linked ROM, the OK button and frame graphics, and the eight opening
and closing updates. A confirms the first two notices. The last calls
`Save_CommitProfile` once through a stub. Its closing callback clears
`gGameState.pendingSave` at +0x34. The no-notice route issues no save call.

The [notice queue](../src/ov018/menu_notices.c) holds 27 halfwords.
`MainMenu_QueueNotice` ignores duplicates and a full queue.
`MainMenu_ShowNextNotice` installs the two callbacks for notice 26.
[Skipping capped results](formats/save.md#skip-capped-results-in-the-main-menu)
grows `MainMenuDialog_Update` from 1,264 to 1,312 bytes and moves
`gMainMenuDialog` from 0x02236D40 to 0x02236D80. With the defaults
restored, test the queue and both callback pointers after relocation.

```sh
ninja shift-menu
python tools/check_menu_results.py build/eur/shift-menu
python tools/check_overlay18.py build/eur/shift-menu
```

Run `python tools/check_overlay18.py build/eur` to start at the menu
with a synthetic setup profile. The [dialog](../src/ov018/menu_dialog.c)
installs `MainMenuDialog_SaveVBlank` for the profile commit and clears it
before closing. The check calls the handler directly for 64 updates.
Palette entry 0x52 on the sub screen reaches 0x524F halfway through
the cycle and returns to 0x28C0. Both adjacent colors stay unchanged.
A separate check exercises the one-shot actions at the start of opening
and end of closing. For the actual linked write and reload, use the
[download test](formats/save.md#change-only-the-main-menu-limit).

Left and right wrap between items 0 and 7. Up and down change rows by
four. Y toggles the word at menu offset +0xA0. The touch test visits
both corners of each inclusive 41 × 41 hit box, starting at (23, 51)
with steps of 56 and 68. Dragging just outside before release cancels
confirmation. Releasing inside confirms the selection.

Both direct exits hold the counter at 32 during the fade. After 11
updates it starts counting down, then state 7 advances to stage 2.
Cleanup at 0x0214D950 disables both displays' planes, releases resources
and writes the action to `gGameState + 0x12B0`.

| Input | Action | Requested overlays | Callback in BYYP |
| --- | --- | --- | --- |
| A on item 0 | 0x1000 | 31, 28 | 0x0215F568 in overlay 31 |
| Release on item 7 | 0x8000 | 35, 28 | 0x021650C8 in overlay 35 |

The first exit arms a 30-frame delay. The second leaves the delay intact.
The static tests check 56 more pointers, including six submenu tables
and both outgoing callbacks. In `shift-handoff`, the first callback
moves by 416 bytes while the referring instruction and literal stay put.
In `shift-setup`, the literal moves by 160 bytes and the callback stays put.

For a negative check, change notice 26's text ID at 0x0215C1EC from
0x2E to 0x2F in a private copy of the base link's RAM. The replay failed
at `dialog text`. Moving either callback by four bytes at 0x0214E070
or 0x0214E100 in separate copies failed at `next callback`.

The test substitutes file access,
graphics and text drawing, audio, some menu helpers, unrelated reward
checks, resource releases and cartridge writes. It checks neither the
displayed image nor save persistence.

#### Move the main menu save text

Change `DIALOG_SAVE_TEXT_X` from 2 to 10 in
[menu_dialog_layout.c](../src/ov018/menu_dialog_layout.c).
This moves both English lines eight pixels right inside the same frame.
The value is an absolute pixel coordinate inside the text page. It
applies to save dialogs (notice 26), including those queued after duels.

```sh
ninja mod
python tools/check_overlay18.py build/eur/mod --save-text-x 10
python tools/check_melonds_menu_save.py C:/tools/melonDS.exe build/eur/mod --save-text-x 10
```

`MainMenuDialog_Show` grows from 1,264 to 1,272 bytes. BG0 holds a
30 × 16 tile text page. BG1 repeats the middle row of the frame around
the text and any buttons. Leave room for the outline and check wrapping
in each language when moving the origin or changing the message.

The ARM replay intercepts `TextPage_DrawOutlined`. It expects x = 10
for saving, x = 2 for ordinary notices and the tutorial prompt, y = 2
and size 12 throughout. Omitting the option rejects the edited build
at `dialog text x`. The [post-duel replay](formats/save.md#change-only-the-main-menu-limit)
checks the profile and result writes with dialog drawing intercepted.

On first Continue the English melonDS check recognizes the pack and
structure deck notices in order. It follows the save
text outline at the new position and samples the pulsing background
at two fixed points. It checks the new profile and unchanged story
copies. The screen check supports x = 2 through 34 to keep the probes
clear. Restore 2, rebuild and repeat without the option.

#### Change the main menu save color

In [menu_dialog.c](../src/ov018/menu_dialog.c) set `DIALOG_SAVE_RED`
to 10, keep `DIALOG_SAVE_GREEN` at 6 and set `DIALOG_SAVE_BLUE` to 0.
Each channel accepts 0 through 31. This gives an amber background
behind “Saving Data...” on first Continue. It leaves the text, button
palettes and length of the profile write alone.

```sh
ninja mod
python tools/check_overlay18.py build/eur/mod --palettes-only --save-rgb 10 6 0
python tools/check_melonds_menu_save.py C:/tools/melonDS.exe build/eur/mod --save-rgb 10 6 0
```

| RGB555 channels | Start and end | Peak | Peak with `--dim-save` |
| --- | --- | --- | --- |
| 0, 6, 10 | 0x28C0 | 0x524F | 0x3D87 |
| 10, 6, 0 | 0x00CA | 0x3E54 | 0x1D8F |

The amber edit fits the instruction at 0x02156DBC. Other colors may
change the size of the function. For a constant color near white,
use the ARM check. The emulator test needs a visible rise and fall.
To try the last column, also apply the [dimmer pulse](#dim-the-main-menu-save-pulse)
and add `--dim-save` to both commands. Restore 0, 6, 10 and shift 1,
rebuild and omit the extra options. The original palette check must
reject the amber build on the first update.

#### Dim the main menu save pulse

The background behind “Saving Data...” on the lower screen changes
color while the menu commits profile unlocks. In
[menu_palette.c](../src/ov018/menu_palette.c), change
`SAVE_PULSE_SHIFT` from 1 to 2. Keep the 64-update period, the base
color in [menu_dialog.c](../src/ov018/menu_dialog.c) and the separate
button animation unchanged.

```sh
ninja mod
python tools/check_overlay18.py build/eur/mod --palettes-only --dim-save
python tools/check_melonds_menu_save.py C:/tools/melonDS.exe build/eur/mod --dim-save
```

For each RGB555 channel, the pulse covers half the remaining distance
to white, or a quarter with the edit. Round that distance down before
scaling by the phase. Only six shifts in overlay 18 change, one per
channel on each half of the cycle.

| Callback count | Original | Dimmed |
| --- | --- | --- |
| 31 and 33 | `0x4E2E` | `0x3966` |
| 32 | `0x524F` | `0x3D87` |
| 64 | `0x28C0` | `0x28C0` |

The ARM check calls the linked VBlank handler directly. It compares
every step and both neighbors of palette entry 0x52, tests other
source colors and checks that the counter keeps increasing past 64.
The buttons use the low five bits of the word at `gGameState + 0x38`.
Their two colors brighten over 16 ticks and return over 16 more.
Closing restores the original colors immediately. The test checks
bank 2 and a second bank, including untouched entries.

The [melonDS check](../tools/check_melonds_menu_save.py) creates a
temporary English save, selects Continue and dismisses the unlock
notices. It identifies the stationary text outline and samples the
background as it brightens and fades. Sampling can miss the exact
peak. Once Story is selected, it checks the new profile and directory
and verifies that the story and previous copies are intact. The test
stops before entering Story. The credits use a separate indicator.

Restore `SAVE_PULSE_SHIFT` to 1, run `ninja mod sha1` and repeat both
commands without `--dim-save`. The original control must reject
the dimmed build and vice versa.

#### Main menu submenus

The eight grid rows at 0x0215C5B0 have a 20-byte stride. Rows 1–6
give a child count at +12 and a pointer at +16. The child records use
the same stride. Their first three words hold the action and signed
offsets from GAME message 3000 for the label and description.

| Grid row | Child table | Actions after setup | Extra actions with test flags |
| --- | --- | --- | --- |
| 1 | 0x0215C3A8 | 2001, 2006 | 2002–2005 |
| 2 | 0x0215C498 | 3001, 3002, 3005, 3006 | 3003, 3004, 3007 |
| 3 | 0x0215C420 | 4001, 4004–4006 | 4002, 4003 |
| 4 | 0x0215C524 | 5001–5006, 5008 | None |
| 5 | 0x0215C344 | 6001–6005 | None |
| 6 | 0x0215C308 | 7001–7003 | None |

Action IDs are hexadecimal. The builder at 0x021550A4 compacts visible
row pointers at menu +0x38 and stores the count at +0x18. It loads
`sita_subtitle.lz5bg`, then 0x021552E8 uses `sita_bar.lz5bg` once per
visible row from a single load. The CPU test checks the Spanish text
pointers, wrapping in both directions and the inclusive hit boxes from
X = 6 to 222 and Y = 8 + 24 × row through Y + 20. Dragging to X = 223
cancels a touch. B enters state 8, then 12 updates in state 9 precede
the return to the same grid item.

For a second replay, set profile +0x2444 to 0x11F, profile +0x854 to
one and the words at 0x0215E68C + 0x1C and +0x20 to one in test RAM.
The filter at 0x0215555C now admits all 34 actions. For 0x2003 and
0x2004 a zero selection at profile +0x2440 still queues notice 2.
Selection 64 passes both checks against the table at 0x0215B8B4.

The [replay](../tools/check_overlay18.py) restores each open page before
confirming a row. A selects ordinary rows and touch release selects each
last row. It checks all 33 requests against `SUBMENU_EXITS` through the
saved action, requested indices and callback. Action 0x7003 enters state
4 locally for [tutorial selection](#tutorial-selection). Actions 0x3001–0x3004 arm a
30-frame delay before requesting indices (6, 1). The test observes the
wait and supplies timer expiry. Only 0x3003 keeps the display planes
enabled during cleanup. No destination is loaded in these replays.

The static checks cover ten more submenu references and all four delayed
callbacks. In separate RAM copies, changing 0x5008 to 0x5007 at 0x0215C59C,
removing the branch at 0x0214D99C, adding four to the callback at 0x0214E08C
and changing the row type at 0x0215C418 each failed its corresponding check.

#### Tutorial selection

The [overlay 18 replay](../tools/check_overlay18.py) runs the initializer
at 0x02158EB8, input at 0x0215962C and cleanup at 0x021593B8. The list
at 0x0215CE08 has 23 visible entries after setup. Setting profile bit
0x04 at +0x2444 exposes two more, IDs 16 and 123. A separate resume
case starts with ID 18 at `gGameState + 0x12B6`. The selection returns
to visible row 5 with scroll offset 17. Both are zero-based.

The fresh profile tests the edges of all six touch rectangles, dragging
outside, declining the prompt, replaying the same selection and backing
out to submenu row 2. B at the prompt leaves the list open. B in the
list returns to the submenu without a request. The expanded profile
checks each description and replays all 25 confirmations independently.
The confirmation text is 0xC95. The test checks the Spanish yes/no
graphic, eight opening updates, a 32-update wait after A and eight
closing updates.

Confirmation stores the lesson ID and sets duel mode 9. The setup index
is ID minus 1 for IDs below 100 and ID minus 97 for the higher IDs.
Indices 15 and 26 also set the pair flag and initialize slots 2 and 3.
State 7 leads to a direct Thumb callback at 0x02019358. Its next update
requests indices (2, 4) and the overlay 3 callback at 0x0214651C.
The test saves main RAM here and replays each request separately.

All 19 links passed. The static check also follows 37 literals in
overlay 18 and the overlay 3 pointer at 0x02019624 in main. The harness
supplies the touch work pointer at menu +0xBC normally installed by
0x02152D34, intercepts sprite loading and participant setup, and
substitutes the language suffix in the file hook. Rendering and actual
tutorial gameplay remain untested.

#### Link duel return

The [link replay](../tools/check_link_duel.py) runs the start of the
same Thumb callback at 0x02019358. Duel modes 8 and 12 skip the link
check. For other modes, a nonzero result from `Link_GetMode` enables
the exit predicate at 0x0201932C. It tests 0x0200FF68 and 0x02010170
in order before comparing the participant count with 2 or 4 according
to setup +0xBC. The replay supplies both predicate results and the
count. It checks which calls are skipped. The [link message tests](code_progress.md#link-duel-messages)
also run the count routine against all 16 peer masks in modes 1 and 2.

When the predicate requests an exit, the callback clears setup +0xA8,
queues a transition and returns zero. One exception requires all three
conditions at once. The word at 0x020B988C +0x78 must be nonzero,
setup +0x84 must equal 18 and the pointer at 0x020B988C +0x74 must
refer to a nonzero word. The replay stops bypasses at 0x0201939A.

The helper at 0x020192E8 requests indices (6, 1). Link modes 1, 2 and
3 select overlay 6 callbacks 0x02151FB8, 0x021A369C and 0x02152150
respectively. The test checks the relocated addresses and the saved
previous index. Other raw modes tested (0 and 4) leave the request
unchanged. Live wireless sessions and the return screens remain untested.

#### Save variable access

The transition tests run the [save variable replay](../tools/check_save_variables.py)
in a fresh ARM9 instance. The map for each build supplies the function and
buffer addresses. Run `python tools/check_transition.py build/eur build/eur/shift`
to check the original layout and a shifted one.

The replay fills story and profile memory with different bit patterns.
For all [80 variables and 1,530 flags](code_progress.md#save-variables)
it checks the address, width and order of accesses, the stored value and
the full return register. A flag update must read and write a single
byte and preserve the other bits. Invalid values and eight out-of-range
IDs must cause no writes. The replay uses RAM only. It does not exercise
cartridge persistence.

#### Display target addresses

The transition tests run the [display replay](../tools/check_display_targets.py)
in fresh ARM9 memory. The [target initializer](code_progress.md#display-targets)
must clear a nonzero buffer, set both dimensions to 32 and preserve
the words on either side. The two OBJ slots move from 0x02111154 to
0x021111D4 under `shift`. Different initial values expose swapped
slots. The overlay 2 logo test runs the real setter twice and checks
that both values become two.

The address tests run all sixteen SDK helpers against memory-backed
display registers. In modes 0–5, each BG has a different screen and
character block. Only main adds the DISPCNT screen and character
offsets. With BG control bit 7 set, BG3 in modes 3–5 and BG2 in mode 5
use a bitmap base and return a null character pointer. The mode 6
case checks main BG2 at 0x06000000 and a null main BG3. These checks
cover pointer calculation without reading pixels from VRAM.

The two portrait calls at 0x02017D20 and 0x02017E42 stay in place
under `shift`. Their [object tile accessor](code_progress.md#ntbg-block-lookup)
moves from 0x0201B5B4 to 0x0201B5F4. The five accessors call
`Ntbg_FindBlock` at 0x0201B554 in this layout. A check of all 19 links
also followed the two calls from 0x0201CBA0, using each caller's own
link address. The [graphics test](formats/ntbg.md#block-lookup) checked
all 4,509 members on the base, `shift`, `shift-handoff` and `mod`
links, using the repacked PAC image for `mod`.

#### Palette and screen copies

Run `python tools/check_plain_graphics.py build/eur build/eur/shift --all-blocks`.
The [replay](../tools/check_plain_graphics.py) disables GX DMA and
records the cache flush requests. It executes the SDK copies into
emulated memory and checks every video write, the bytes on both sides
of the destination and the restored VRAM bank masks.

* **Four dispatch cases.** Trace the default walk with a nonstandard
  header size, an unknown block, a trailing decoy and palette offsets
  −1 and −2. Intercept the alternate reader and verify its return value.
* **Six alternate loads.** Enter through `Display_LoadGraphics` with
  [synthetic BGDT blocks](formats/ntbg.md#alternate-background-loading).
  Check all 16 source palettes, both flip bits, a repeated tile,
  indices 0 and 1023, and guard bytes around the expanded tiles.
  Main BG0 uses a two-row map at (3, 5). Main OBJ uses a null screen
  pointer. Both exercise bit 17 at target +0x1C set and clear.
  The 33- and 64-byte cases take the ordinary GX upload path.
  The shifted link also checks all eight table literals. Corrupting
  each literal separately failed the static check. Changing one entry
  in each of the three tables separately failed the pixel comparison.
* **31 palette cases.** Each of the ten layers gets a normal load
  and a shortened extended load. The latter use E and F on main, H
  and I on sub. Negative slots or offsets and a zero size skip the
  flush and leave the last byte count alone. An explicit size can
  override a zero color count. Layer 15 updates the count and
  flushes the source without copying.
* **13 screen cases.** Separate screen blocks identify the eight BG
  destinations. Both OBJ layers skip the copy. A synthetic offset of
  0xFFFF0 still uses the BG base. The direct copies to 0x00100000
  and 0x02230000 bypass both the flush and the layer switch.
* **40 tile cases.** Distinct character and screen bases separate the
  destinations on both engines. Check BGDT modes 9 and 10, OBJD with
  the BGDT skip bit set, layer 15, empty tables, disabled uploads,
  alignment and the last tile byte count before the flush.
* **Eight packed clears.** Compare all 4,096 bytes and both guards for
  the two [overlay 8 rectangles](code_progress.md#ntbg-graphics-loading),
  odd edges, single pixels and empty rectangles.
* **Nine texture controls.** Check [independent transfers](formats/ntbg.md#texture-transfers)
  of texels and colors, then the two descriptor destinations for a
  rectangular 4×4-compressed image.
* **200 block offsets.** Eight width and height combinations include
  31, 32, 33 and 64 cells. Each axis uses −1, 0, 31, 32 and 63.
* **27 map cases.** Eight inputs each run on a BG screen and in RAM.
  Eleven more place a cropped rectangle before, on and across seams.
  The test checks scratch allocation, unchanged input, the ordered copy
  arguments and final bytes. This includes [overlapping rows](formats/ntbg.md#background-map-transfers)
  that a final screen comparison alone would miss.

With `--all-blocks`, the test also sends all 555 OBJD members through
the default reader with palettes disabled. At the GX boundary it checks
the main OBJ transfer against the editor's tile offset and byte count,
then verifies the table pointer, entry count, shape, mode and columns.
It also runs the 49 NTTX members through both type 0 queues.

The [graphics loader](code_progress.md#ntbg-graphics-loading) moves to
0x0201BA44 in `shift`, `Display_LoadTexture` to 0x0201C0F4 and
`gLastTileSize` to 0x021111E0. All 50 references in the unit and the
two main calls to the texture loader resolve in each of the 19 layouts.
The replay detected separate single-bit changes to 21 instructions in
shifted RAM and twelve more in the base texture loader.
Starting with both mode bits set and all pixel bits set catches
incomplete masks that would otherwise leave zero bits unchanged.

In `shift`, [all four functions](code_progress.md#palette-and-screen-transfers)
move by 64 bytes to 0x0201B620, 0x0201B740, 0x0201B7E0 and 0x0201B9F0.
Across the base, mod and 17 shifted layouts, the eight calls from the
BGDT handler and both calls to `Display_CopyScreen` reach their linked
targets. The tests detected 21 single-bit changes in separate copies of
`shift` RAM. The 33-cell cases catch a threshold change from 32 to 33
that the ordinary 32- and 64-cell sizes missed.

The three literals at 0x0201B6FC,
0x0201D8A8 and 0x0201D970 move with the code and point 128 bytes
farther into RAM at 0x021111DC. The addresses above use the base
link for the literal sites. These checks cover CPU copies and register
state. DMA timing and the displayed pixels remain outside this replay.

#### Tile copies and cells

```sh
python tools/check_display_cells.py build/eur build/eur/mod build/eur/shift build/eur/shift-ov003 build/eur/shift-handoff
```

The [replay](../tools/check_display_cells.py) compares the ordered
halfword writes with a pixel model in 258 cases. It checks scratch
allocation, clearing, release and guards across tile boundaries and
at the right edge. Overlay 3's ARM routine at 0x021509D4 runs all
four combinations of flags 4 and 8 plus the opposite-side exit.
The query result and heap addresses are supplied by the test. The
OBJD lookup, tile copies and VRAM clear run from the linked image.

A two-frame fixture exercises the [cell player](code_progress.md#tile-copies-and-cell-animation),
including a rejected frame, pause and resume. Six lists exercise
both engines with 3, 128 and 129 source objects, null transforms and
palette offsets 511, 512 and 1536. The test checks the staged OAM
attributes, untouched affine halfwords, bucket links and returned head.
The other 22 lists exercise the animated and horizontally clipped paths.
The checks cover the twelve shape and size pairs, exact left and right
edges, negative fractional positions, a 129-object input, a clipped first
object and an empty result. A quarter turn with X scale 2 and Y scale
−0.5 distinguishes matrix order and row scaling. The test supplies the
hardware division result. The linked code resets the player transform,
computes both reciprocals and writes the four coefficients. The test
compares the entire OAM buffer, staging area and sprite list on both
engines. These checks end in emulated memory before hardware rendering.

The seven resource loaders run 21 cases with file reads and heap release
intercepted. Each real G2D reader skips a dummy block, resolves offsets
in a synthetic payload or reports a missing block. A missing file bypasses
the reader. Changing the KBEC tag in the reader, the coefficient shift or
the left-edge branch independently in memory caused the replay to fail.

In `shift`, all six literals move 64 bytes. The pointers at 0x0201D090
and 0x0201D3E0 follow the pixel shifts and sine/cosine table by 96 bytes.
The literal at 0x0201D0A4 follows the ARM frame setter by 64 bytes.
The shared buffer referenced at 0x0201D1A0, 0x0201D3DC and 0x0201D6A0
moves by 128 bytes. Flipping one bit in each linked pointer separately
failed the static check in `shift`,
`shift-ov003` and `shift-handoff`.

#### Item graphics in overlay 38

The [cell check](#tile-copies-and-cells) also runs the ARM selector
at 0x0214F150 and cleanup at 0x0214F59C on all 19 links. The test
supplies the two index words, profile bit 20 at +0x54 and the flag
at 0x02153AD2 plus the index. The linked formatter builds four paths
under `/RPG2D/` for each of 24 selections.

Decoding the linked calls on those same layouts gave 210 destinations
in the last four cell functions. Another 83 literals point to the
palette size, tile size, wait flag and object buffer. In `shift`,
the code moves by 64 bytes, the four globals by 128 and overlay 38
by 192. The wait flag moves to 0x021111E4.

| Index | Profile bit clear | Profile bit set | Flag set |
| ---: | ---: | ---: | ---: |
| 10 | 26 | 27 | 36 |
| 11 | 46 | 47 | 36 |
| 12 | 28 | 29 | 36 |
| 13 | 30 | 30 | 36 |
| 14 | 31 | 31 | 36 |
| 15 | 34 | 34 | 36 |
| 16 | 48 | 49 | 36 |
| 17 | 50 | 50 | 36 |

Each number selects an `item%02d` stem. The test supplies decompressed
PAC members at `File_Load` and runs the linked [cell loaders](code_progress.md#cell-resources-and-palette-uploads).
It checks the first frame and cell, the 9,216 tile bytes and 512
palette bytes at the GX calls, and the order of the flushes, wait and
transfers. The two bank files outlive the tile and palette files.
A nonzero byte at owner +0x44 inhibits cleanup. With this byte clear,
the caller releases the players and both files and clears the handles.
A second call leaves the allocation log unchanged.

Another 48 cases use item 26 with one bank path absent. They combine
the three destinations, both extended and wait flags and signed counts
−1, 0, 32 and 512. The tests check both display control words, unchanged
bank outputs and the full size even when no palette bytes are sent.
Three proxy tests check the selected location and untouched entries.
Four release masks check the separate file handles. Changing each of
17 instructions in isolation failed in both the base and `shift` links.

The test intercepts the background helpers, file reads, heap operations,
cache flush, VBlank wait and GX transfers. Screen pixels and timing in
a live item menu remain open.

#### Move the profile Wi-Fi notice

In [save_notice.c](../src/main/save_notice.c), set `WIFI_NOTICE_ROWS`
from 3 to 5. This moves the starting line of message 1614 up by one
font height. It preserves the message, line breaks and A button behavior.
The later acknowledgement uses a separate eight-row layout.

```sh
ninja mod
python tools/check_save_notices.py build/eur/mod --wifi-rows 5
```

The setting accepts 3 through 8. It centers a box of that many rows
on a 192-pixel screen. It does not limit how many lines can be drawn.

| Box height | Start Y in Korean | Start Y in the other six languages |
| --- | --- | --- |
| 3 | 78 | 75 |
| 5 | 66 | 61 |
| 8 | 48 | 40 |

Five rows change only the byte at 0x0201DFC0 in the linked ARM9 image.
Eight rows shorten `SaveNotice_WaitForWifiButton` by four bytes.
The [ARM test](../tools/check_save_notices.py) checks the ink bounds
and compares the cropped palette indices in each language against
the original. It also checks that holding A on entry leaves immediately.

To preview the screen in melonDS, prepare a temporary build. In
[`Save_InitLanguage`](../src/main/save.c) change the condition just
before `SaveNotice_WaitForWifiButton()` from `data_020a930c == 3`
to `data_020a930c != 3`. Use 8 rows and the original menu colors.

```sh
ninja mod
python tools/check_melonds_menu_save.py C:/tools/melonDS.exe build/eur/mod --preview-wifi-rows 8
```

The English text occupies rows 42 through 123 on the lower screen
instead of 77 through 158. The check compares the entire text image,
presses A and follows the temporary profile through first Continue.
The preview was tested with [amber](#change-the-main-menu-save-color)
using `--save-rgb 10 6 0` and with the original colors at three rows.
It does not reproduce startup status 3 naturally. Restore the original
comparison and three rows, then run `ninja mod sha1` and repeat the
ARM check without `--wifi-rows`.

#### Save notice input and display

```sh
python tools/check_save_notices.py build/eur build/eur/mod build/eur/shift build/eur/shift-handoff
```

The [test](../tools/check_save_notices.py) reads `bin2.pac` from the
first ROM and runs each link's ARM9 code against the same seven
localized GAME index and text pairs. Pass the base build first.
Each link runs eight register cases and 56 [notice paths](code_progress.md#save-and-wi-fi-notices).
The two fatal paths stop on the second task call. Recovery covers
both signature results. The Wi-Fi tests distinguish a held A button
from a new press and keep the release loop active with a stylus
contact followed by B. The loop can sample twice before VBlank.

Both drawing paths reset the first VBlank callback and the scanline
callback while preserving the other two slots. The test checks the
interrupt masks, bank assignments, VRAM and palette clears, hidden
OAM entries, scroll offsets, blending and both BG1 maps. The maps
use palette 15 and 24 rows. The Korean font is 12 pixels with 27
tiles per row and a left margin of 37 pixels. The other six use
14 pixels, 29 tiles and a margin of 22 pixels. The linked text
reader fetches two adjacent offsets and then the corresponding bytes.
The test checks the text and coordinates at `TextPage_Draw`. For both
Wi-Fi paths it continues into the linked renderer and ITCM glyph code
with the original font data.

The static check covers ten literal addresses. In `shift`, the pools at
0x0201DC18 and 0x0201E06C reference brightness state (+96), the profile
(+128), the text page (+96) and its palette (+64). The literals at
0x0201DD50 and 0x0201DDE0 follow `gDuelSetup + 0x40` by 96 bytes.
Changing each of eight halfwords in memory individually failed in
both the base and `shift` links. These changes targeted screen routing,
the two BG1 masks, the recovery message, delay and lid triggers, and
the two button offsets.

File I/O, font allocation, drawing for the other notices, GX calls,
IRQ masks, touch samples, waits, tasks, audio, link cleanup and save
operations are intercepted. This ARM test never writes a save. Sleep
and recovery on a live system remain unverified.

#### Script backgrounds on both engines

Run the [type 4 replay](../tools/check_script_bg.py) after building
the corresponding links.

```sh
python tools/check_script_bg.py build/eur build/eur/mod build/eur/shift
```

The test feeds synthetic command words to the linked ARM9. It enters
through `Script_CreateObjects` and uses the [background pool and command
runner](code_progress.md#script-backgrounds). All eight layers are
checked with bank values 0, 0x20 and 0x21. For each case the test
captures three halfword writes to the selected register. Configuration
keeps the previous priority and mosaic bits, resets priority, then
command 0x88 sets it to two. The palette slot in the target is checked
independently of bit 13. Script layers 4–7 become display targets 5–8
because target 4 is OBJ.
The test checks priority, signed nine-bit scroll wrapping, visibility,
movement and release. Layers 8 and 0xFFFF leave the registers alone.

A null name or two skipped destinations leave the request ring untouched.
An empty string also leaves it untouched, but the caller sets the loading
bit after the rejected request. Cancelling via 0x83 clears both target
offsets to −1 and removes the callback and its argument, leaving that
bit set. The test checks these cases separately from normal completion.
Palette tests compare uploaded bytes for standard and extended slots
and both signs of a four-frame brightness pulse.

In `shift`, 0x0201E0C8, 0x0201E0CC, 0x0201E114, 0x0201E15C and
0x0201E160 move by 64 bytes and point to a pool that moves by 128.
The callback at 0x0201EB24 retains its Thumb bit as the address
0x0201EB29 moves by 64. The static test corrupts each site in turn.
In separate in-memory trials on both the base and `shift` links,
the replay caught all 18 changes per link. Each trial changed one
scroll or priority register address, the scroll mask, or the callback
Thumb bit.

The replay loads `/trunk/detail_base01.LZ5BG` on main BG2 and
`/trunk/detail_base03.LZ5BG` on sub BG1. The [PAC index](formats/pac.md#verify-the-linked-index-cache)
opens once. Mode 2 of `ScriptLoad_RunNext` cannot apply an unloaded
request. Mode 1 reads the header and the whole member. Repeating mode 1
reuses the decoded buffer. Command 0x71 waits until mode 2 sends the
palette, 32×24 map and tiles to the correct engine, frees the image and
calls `ScriptBg_FinishLoad`. The test compares each upload with the
corresponding NTBG bytes. It supplies SDK file calls, `RomFile_Read`,
heap and cache services and GX transfers. A running scene remains to be
checked in melonDS.

The PAC lookup normalizes case. The loader detects compression using
the literal `.LZ` in the input path. The lowercase `.lz5bg` control
therefore returns the packed bytes through `File_LoadInto`. Command
0x70 reloads the uppercase path with 256 bytes of scratch space, so the
streaming decoder must reproduce the same NTBG as the whole-file path.
The 16 or 256 cached colors survive five frames at brightness +8. The
middle two uploads share the peak. A negative duration frees the cache.

Static checks cover 44 more literals in the file loaders, PAC cache,
`RomFile` wrappers and queue. In `shift` the pointer at 0x020246E0
moves by 64 bytes and still names the Thumb entry of `RomFile_Lookup`.
Its cache pointer at 0x020246C4 moves by 64 bytes while the cache moves
by 128. Changing one bit at each of the 44 sites failed the linked check.
On base and `shift`, separate in-memory changes to eight control masks,
four bank comparisons and nine decode, upload, release or callback sites
also failed the replay.

The replay intercepts heap operations, cache flushes and palette
transfers. It checks the color bytes passed to each engine. Reading
the file through the game filesystem and rendering the scene in play
remain separate checks.

#### Script sprites on both engines

Run the [type 5 replay](../tools/check_script_sprites.py) on linked
ARM9 binaries. It uses synthetic commands for isolated cases and
reads the original type 5 programs from overlay 8.

```sh
python tools/check_script_sprites.py build/eur build/eur/mod build/eur/shift
```

With [sprite buffer management](code_progress.md#script-sprites)
disabled, the test fills zero and 128 slots, rejects an extra creation
and reuses the last slot after deleting single OBJs and animated cells.
It checks both display registers, movement slots and owned allocations.
With option 0 set, starting the first 2D context sets both OBJ targets
to 2 and changes only bits 4 and 20–21 of each display control word.

Two objects use 0x97 to select the engine, 0x90 to configure an
8×8 OBJ and 0x71 to wait. Both type 2 requests enter the real ring.
The replay supplies their callbacks directly. A null name or two
disabled destinations skip the queue. An empty path is rejected
but still sets the object's loading bit. The draw test also checks
that waiting can suppress an OBJ while still updating its palette.

`Script_Draw` flushes both displays before clearing either buffer.
The replay compares all 1,024 OAM bytes per engine, including the
127 hidden entries. Stopping the last context clears both buffers
before the final flush and releases them afterward. Heap operations,
3D reset, cache flushes and palette updates are intercepted in this
dispatch check. A separate draw of frame three covers all twelve
sizes and both color depths on both engines. It checks centering,
coordinate wrap, the 128-byte tile mapping and translucent mode on
sub. All 48 cases compare the full OAM buffer after a CPU copy.

A second OBJ stream configures a copy with 0x91
and changes the live offsets with 0x95. Command 0x96 clears the
callback and its argument, leaving the request and its original offsets
in the ring. The script continues on the other screen. A separate 0x6F
fill changes exactly six bytes on each engine.

The cell replay supplies the decompressed NCER, NANR, NCGR and NCLR
members of `RPG2D/item26` at `File_Load`. One run uses 0x92 on main,
another uses 0x93 on sub with an extra 128 bytes of tile offset.
Each compares 9,216 tile bytes and 512 palette bytes in emulated VRAM
and palette memory. Command 0x94 on the other engine shares the banks
and allocates a separate player. The test compares both full OAM buffers
over three updates using the four source NCER entries. It checks object
attributes only on the borrowing engine. A two-frame fixture exercises
all 24 slots including masking, pause, restart and last-frame hold.

A synthetic borrower issues 0x96 and reaches the end of its script.
The call at 0x0201FC6E passes its player pointer to `Heap_Free` and
leaves the pointer in the slot. Stopping the context without configuring
the sprite again passes the same pointer to `Heap_Free` a second time.
The replay records both calls with an intercepted heap.

Overlay 8 passes lists at 0x02177D80 and 0x0217AA40 to `Script_Start`
through the literals at 0x02158C68 and 0x02163F7C. The replay reads
zero-based entries from the linked lists and starts each sprite in
isolation. It checks all 44 word-aligned occurrences of 0x96000000
in this overlay against the command pointers at `ScriptSprite_ReleaseObj`.

| List and entries | Release sites | Observed behavior |
| --- | ---: | --- |
| First list 1, second list 0 | 2 | Setting local bit 0 opens the gate. The card picture supplies 256 colors. Each engine receives the original colors at 0x400 and half-intensity colors at 0x600. Release frees the cache before the script ends. |
| First list 4–43 | 40 | Each script uses a different 0x400-byte tile range. Clearing the bit during the shared wait at 0x02178AF0 leads back to the gate through release. |
| First list 85 | 2 | Two load waits precede two releases. The third configuration reads the sort image and sends its darkened palette to sub at 0xA00. |

The picture path runs `Card_LoadPicture24` with the actual index and
compressed record at `File_ReadPart`. The sort path supplies the decoded
`trunk/sort.lz5bg` at `File_Load`. The real brightness loop runs in
both cases. The test supplies completion callbacks for entry 85 and
captures extended palette uploads before hardware transfer.
Each case deletes the slot and checks for repeated frees. All 44 sites
release single OBJs. None exercises the synthetic cell borrower above.
Other encodings, the live allocator and the on-screen scene remain open.

On both base and `shift`, the replay rejected six independent changes in
memory to width, height, tile offset, brightness, release and load wait.

In `shift`, five pool references at 0x0201F01C, 0x0201F020,
0x0201F098, 0x0201F108 and 0x0201F10C move by 64 bytes and point
128 bytes further into RAM. The [graphics table](dsd_fixes.md#script-sprite-path-formats)
moves by 96 bytes. The checker follows all eleven references, including
the two dimension pointers at 0x0201FA08 and 0x0201FA0C and the
card prefix at 0x020200EC. The static test changes one bit at each
site independently. The same change at each of the 17 sprite sites
in all 17 shifted binaries was rejected in 289 in-memory trials.
The callback at 0x0201FA88 keeps its
Thumb bit as 0x0201FA91 moves by 64. On both base and `shift`, the
replay rejected individual changes in memory to the mapping mask,
mapping value, prefixed path format, callback bit and command
pointer clear. Ten further instruction changes per link tested
configuration, cancellation, OBJ release, palette upload, animation
restart, the 24-player bound, masking, ticking, drawing and cell release.

#### Object damage in overlay 29

The [equipment tables](formats/race.md#change-life-by-equipment) move with
overlay 28. Run `python tools/check_story_race.py build/eur/shift-ov028`
after `ninja shift-ov028` with original stats. This covers the cross-overlay
call, the profile offset, the frame flag and both relocated arrays.
The example stat edits change only bytes at 0x021592E4 and 0x02159DAC
in the normal overlay 28 layout.

The [starting life edit](formats/race.md#change-starting-life-on-course-1)
grows `Race_InitDrivers` by 56 bytes. `Race_InitOpponents` moves from
0x021660A4 to 0x021660DC, `Race_UpdateLifeGauge` from 0x02166F44 to
0x02166F7C and `gRaceState` from 0x0218010C to 0x0218014C. The shifted
gauge runs in the ARM story replay and in the obstacle test in melonDS.

The [shorter protection edit](formats/race.md#change-protection-after-an-obstacle-hit)
adds eight bytes to `Race_ResolveImpact` and 32 to `Race_HitOtherDriver`.
The object dispatcher moves from 0x021772DC to 0x02177304 and
`gRaceState` from 0x0218010C to 0x0218012C. The ARM replay checks both
driver hit paths, the relocated object contacts and the display timer.

The [combined damage edit](formats/race.md#change-race-object-damage)
adds eight bytes to `Race_ApplyObjectImpact`. The type 2 handler moves
from 0x021761D8 to 0x021761E0 and the dispatcher from 0x021772DC to
0x021772E4. The handler also reads an animation frame in overlay 28.
The [type 0 override](formats/race.md#compare-the-life-gauge-in-melonds)
alone adds 40 bytes. Type 1 moves from 0x02175F98 to 0x02175FC0,
the dispatcher to 0x02177304 and `gRaceState` from 0x0218010C to
0x0218012C. Check both timed handlers with the animation reader
relocated after restoring the default damage values.

```sh
ninja shift-ov028
python tools/check_race_impact.py build/eur/shift-ov028
```

#### Patch speed in overlay 29

[Changing the speed factor](formats/race.md#change-the-patch-speed-factor)
from 3686 to 4096 adds 64 bytes to `Race_ScaleSpeed`. The update that
calls it moves from 0x0217049C to 0x021704DC, and `gRaceState` moves
from 0x0218010C to 0x0218014C. The [story check](../tools/check_story_race.py)
exercises the finish logic with the shared driver layout in both builds.

```sh
python tools/check_story_race.py build/eur build/eur/mod
```

#### Download order in overlay 6

[Prioritizing code 10](formats/save.md#list-one-opponent-first) moves
the start of `DownloadList_UpdateFiles` by 284 bytes and the request
handler by 316 bytes. The mode selector and frame dispatcher precede
this change. The ARM check reaches the moved handler through the
dispatcher. With the switch restored to zero, check the whole overlay
shift as well.

```sh
ninja sha1 mod shift-ov006
python tools/check_download_order.py build/eur/mod build/eur/shift-ov006
```

With both [order and protection](formats/save.md#protect-a-saved-opponent)
set to 10, the confirmation moves from 0x0216EBB0 to 0x0216ED50.
The request handler moves from 0x0216EDD8 to 0x0216EFB4. Code 11
still reaches it and updates the saved record. After restoring both
switches and rebuilding as above, check the displaced overlay too.

```sh
python tools/check_download_confirmation.py build/eur/mod build/eur/shift-ov006
```

#### Download row labels in overlay 6

The [temporary alias](formats/save.md#show-a-temporary-download-alias)
moves the table importer and queue by 132 bytes. With the
[alias on draw](formats/save.md#reapply-an-alias-on-redraw), the importer
moves by 104 bytes and the page functions move by 160 bytes. To grow
both modules, enable the alias on draw in overlay 6 and the counter
reset in main for code 10 as described in the linked guide.

```sh
ninja mod
python tools/check_download_page.py build/eur/mod --alias
python tools/check_download_refresh.py build/eur/mod --alias --reset-code 10
```

The name changes only in the displayed row. The three counters change
only in the saved record. Restore all three settings to zero before checking
the shifted overlay.

```sh
ninja sha1 mod shift-ov006
python tools/check_download_refresh.py build/eur/shift-ov006
python tools/check_download_page.py build/eur/shift-ov006
```

#### Download refreshes in overlay 6

[Resetting counters for code 10](formats/save.md#reset-one-downloads-counters)
grows `Save_WriteDownload` in main from 624 to 672 bytes. With the
original setting restored, check the table importer, row status and
uncoded writer across both layouts.

```sh
python tools/check_download_refresh.py build/eur/shift build/eur/shift-ov006
```

#### Peer imports in overlay 6

The [optional code check](formats/save.md#reject-conflicting-peer-imports)
grows `Duelist_ImportPeer` from 300 to 328 bytes. The
[owner check](formats/save.md#protect-the-owner-of-a-peer-code) alone
grows it to 368 bytes, or 396 with both guards enabled.
[Clearing unused cards](formats/save.md#clear-unused-cards-on-peer-import)
alone grows it to 336 bytes. With all three edits it reaches 428 bytes
and both deck handlers move by 128 bytes. Both calls
and the local setup callback move with the following code. The ARM
check decodes the call destinations, checks the callback pointer and runs
the loop at 0x021640A0 through the linked import and save functions.

```sh
python tools/check_peer_import.py build/eur build/eur/shift-ov006
```

#### Reward dialog in overlay 6

[Shortening the reward flash](arm9_main.md#shorten-the-reward-confirmation-flash)
to 16 grows `peer_reward_dialog.o` from 32 to 72 bytes. The mod link
reserves the original span at 0x0218FC70 and places the wrapper at
0x021C5A40 when edited alone. Overlay 6 grows by 96 bytes including
alignment. A scan of the original overlay found one incoming ARM
call at 0x0218FC24 and no pointers into the span. The replay decodes
the linked call. Both outgoing calls and the shared dialog pointer
were checked against their linked addresses.

#### Two-choice dialog in overlay 6

[Shortening the two-choice flash](arm9_main.md#shorten-two-choice-confirmations)
to 16 grows `dialog_input.o` from 964 to 972 bytes. With this edit
alone, the mod link reserves the old span at 0x02192024 and moves
`LinkDialog_Update` to 0x021C5A40. Overlay 6 grows by 992 bytes
including alignment. The replay decodes all nine incoming ARM calls
found in the original bytes. The moved routine preserves the targets
of its fourteen calls and the pointer to `gDuelSetup`.

#### Peer confirmation in overlay 6

[Keeping the first quantity](arm9_main.md#use-the-first-card-quantity-in-a-peer-offer)
grows `peer_confirm.o` from 544 to 552 bytes. The mod link reserves
the old span at 0x0215F85C and places the function at 0x021C5A40.
Overlay 6 grows by 576 bytes including alignment. The preceding
function returns at 0x0215F858. Scanning the original overlay for
branches and pointers into the span identified two ARM calls, at
0x0215F324 and 0x0215F66C. The replay decodes both destinations
before exercising the tap path. All 18 outgoing relocations in the
edited function were checked against the linked symbols and addends.

#### Deck checks in overlay 6

Run the [deck replay](../tools/check_deck_limits.py) as part of the transition tests.

```sh
python tools/check_transition.py build/eur build/eur/shift build/eur/shift-ov006 build/eur/shift-handoff
```

The static checks follow two references to `gGameState` at 0x02157F64
and 0x0215ADD4 and one to `gSaveProfile` at 0x02188618. The replay uses
the linked addresses. At 0x021884DC, an input of 1 picks the deck at
profile +0x1E4 and 0 picks +0x108. The call at 0x021884F4 uses the
[current list](code_progress.md#deck-limits). The four cases set the
high bit of the index to check byte truncation and start with error
mask 0x10. Failure adds bit 3, giving 0x18.

At 0x02157C74 and 0x0215A8BC the test enters after the preceding checks
with two named decks and player index zero. Each path reads the selection
at `gGameState + 0x1C0C` and checks the decks at record offset 0x1C in
order. Seven cases per path check the arguments and exit branch.
An unavailable saved list skips both calls. A failure on the first deck
skips the second. Success reaches 0x02157D0C or 0x0215A94C, and failure
reaches 0x02157C98 or 0x0215A39C respectively.

Unicorn uses the ROM card tables and the September 2010 list. The test
intercepts file loading and release, padding the temporary list buffer
for the original 0x88-byte overread. Selection 5 uses a synthetic cached
list in saved slot 2. This leaves cartridge access and wireless play
untested. In separate copies of the shifted code, the replay detected
14 single-bit changes in main and one in the profile error path.

#### Duel stages

The [same replay](../tools/check_link_duel.py) also runs the callback
through its return instruction and checks stack restoration. Stages
0–2 clear the counters, optionally request (7, 5), then request (2, 4)
or (2, −1). The latter skips the second overlay for link play and modes
10–12. Stage 3 handles the return from overlay 3.

With a cursor at 0x020B988C +0x78 and status zero at setup +0x84, stage 3
writes the byte distance from the record base at +0x74 into the first
word of that record. Distances of 0xEFC or more write zero. The test
checks 4, 0xEFB, 0xEFC and 0xEFD. Link play or setup +0xB4 enables
bit 16 at +0x6C and sets +0x68 to 10800 for modes 1, 2 and 4 or 3600
otherwise. With both conditions clear it clears the bit and timer.
Status 18 keeps the ARM callback at 0x02148628 while the length is nonzero.

The replay checks [opponent selection](code_progress.md#duel-round-progression),
requests for overlays 40, 42 and 46, the stage 4–5 trip through overlay 8,
and stage 10 returning to stage 2. It intercepts player and opponent
loading, story flags, link status and the post-duel story handoff.
These checks cover the requests in private RAM. Playing successive
rounds in the emulator remains open.

#### Tutorial duel dispatch

The [transition test](../tools/check_transition.py) consumes all 25
requests. It checks that overlays 1 and 18 unload in order and that
indices 2 and 4 select physical overlays 3 and 5. It copies in the linked
images, clears BSS and checks the player identity, lesson ID, index,
mode and pair flag. The callback at 0x0214651C uses a private stage
counter at 0x022943F8, separate from the main overlay counter.

| Table slot at 0x0228FAA8 | ARM target | Role |
| ---: | --- | --- |
| 0 | 0x02142AC4 | Initialize the displays and duel resources |
| 1 | 0x02144D40 | Prepare duel state and load graphics |
| 2 | 0x02145FC0 | Update the duel |
| 3 | 0x021462A0 | Fade out, release resources and install the return callback |
| 4 | 0 | Return 1 without a call |

With controlled stage returns, zero preserves the stage and timer.
Either 1 or 2 advances the stage and clears the timer. The dispatcher
returns zero whenever it called a stage. The static check also tests
1,103 pointer sites and the terminator, including 11 for the duel start,
12 for the timer draw and player queries, 14 for the BG0 controls,
seven for the rotation matrices and side markers, 30 for phase buttons,
30 for [phase selection and playback](#phase-selection-and-playback),
52 for [phase command dispatch](#phase-command-dispatch),
56 for [phase graphics and completion](#phase-display-notifications),
171 for [response scans](#phase-response-scans),
four for [response order](#response-order-after-the-banner),
four references to the OAM managers
during initialization and drawing, six in the
window and button constructors, four in the initial text layout, two
in the continuation routine, four in the border and touch routines,
eight in the button draw and erase routines and their asset table,
five in the cursor loader and sprite drawing routines,
the graphics list,
the [character offset path and participant slots](formats/opponents.md),
12 [battle effect pointers](formats/battle_effect.md#evidence-from-overlay-3),
seven [battle monster path references](formats/monbattle_index.md#graphics-selection),
the field and command path templates, the field state, all four command
halfwords, the queue, the interpreter cursor, dialogue lookup,
the effect target, three references used on message dismissal, ten
sites for the window update, close request and background path, and
21 references for input and choice activation.
In `shift-ov003` the table and
counter move by 64 bytes while all four targets retain their addresses.
The combined main and overlay 1 growth moves these ARM targets by 128
bytes and the Thumb return pointer 0x02019359 by 64. The 37 graphics
sites include the start button, LP selection and second phase paths
that these lessons skip.

For all 25 selections, the test then runs the first two stages.
It checks VRAM bank assignments, palette and OAM
clears, display planes, four 512-byte allocations and the VBlank
callback at 0x021425D8. The next stage requests five members of
`duel2d.pac` in order. The harness supplies decompressed `mini_num_bg`,
`mini_num_bg02`, `icon_pal256`, `mini_num_obj` and `icon_pal16` LZ5BG
members from the linked ROM. They stay allocated until exit.

The call at 0x02145114 runs the graphics loader at 0x02141818.
Each lesson loads 27 more LZ5BG files and two uncompressed NTPL palettes.
The [test](../tools/check_transition.py) assigns each temporary load
a distinct address and checks the exact path, graphics and palette
offsets, layer and mode. The effect icon, result window and both
`.5pl` files each use two targets. The 33 calls to `Display_LoadGraphics`
dispatch 24 PALT, 17 BGDT and 12 OBJD blocks. The test checks each
block pointer against the [member layout](formats/ntbg.md#verified-layout)
and intercepts the transfer routines. A palette offset of −1 skips PALT.
Each `File_Free` must pass the same handle to the heap before the next load.

The loader also sets BG0 control to 0x2091 and vertical scroll to 8.
It fills 992 map entries at 0x06000040 with 0x706F, leaving the first
row and the guard after the map intact. Separate changes in emulated
`shift-ov003` RAM redirected the circle path to the number graphic,
moved the cursor target by four bytes, cleared the release argument
and changed the fill value. Each failed its corresponding check.
The test checks the next 12 setup calls in order. It runs the
[BG0 control initializer](#tutorial-bg0-controls) and substitutes the other 11.

The [lesson loader](formats/tutorial.md#evidence-from-overlay-3) formats
the field path, reads a [YDQ scenario](formats/ydq.md#verification-and-limits)
and frees its buffer. The test checks the phase, both life totals and
every eight-byte record in the initial queue at 0x02299B68. It also checks
the command buffer and cursor for the 18 scripted lessons. Stage 1 must
advance to stage 2 with timer zero.

#### Tutorial duel start

Stage 1 calls 0x02168644 with the owner at 0x022956C4, state 2 and
parameter 0. In mode 9 the initializer at 0x0215FBE4 immediately
requests state 3. The second initializer at 0x0216011C loads both
`/duel2d/duel_start_#1_2011.LZ5bg` and `/duel2d/duel_start_#2_2011.LZ5bg`
before dispatching either one. The harness supplies the corresponding
members for each of the seven language codes in `jegfisk` at the
`File_Load` boundary. It checks the PALT and BGDT pointers and each
release. BG2 and BG3 use graphics offsets 0x3000 and 0x9000 respectively,
both with palette offset 0x200.

The [replay](../tools/check_lesson.py) calls 0x02168820 and 0x021688DC
in pairs before processing the queue. The update leaves the clock at
owner +0xCF0 unchanged. In state 3 at +0xCE8 the draw calls 0x021603E4,
which advances the clock. No pair submits a sprite to the OAM manager.

| Draw | Observed register changes and sound requests |
| --- | --- |
| 1–8 | BG2 horizontal offset decreases by 32 per draw. Sound 0x5D on draw 1. |
| 15–22 | BG3 horizontal offset increases by 32 per draw. Sound 0x5D on draw 15. |
| 31–42 | Main brightness rises to 10 on draw 36 with sound 0x5E, then falls to zero. |
| 54 | The main and sub plane masks become 0x1F and 0x13. Both engines darken by 16. |
| 55–68 | The backgrounds move apart vertically. Darkening falls to 3, then the main engine switches to alpha blending on draw 61. |
| 69 | Both blend controls clear. The main plane mask ends at 0x17 after the BG3 reset. |

The last draw clears 4 KiB each at 0x06001000 and 0x06002000, sets
0x022943F8 +0x14C to 1 and resets the state and clock. The test checks
both map boundaries and follows 0x021467F0 through the palette, map and
tile transfers for `thinking_bg.LZ5bg`. The two dispatchers then run
in state 0 during the scripted frames. Removing any one of 12 instructions
in emulated `shift-ov003` RAM failed the replay, including each sound
request, each map clear and the BG3 reset call.

These are isolated callback pairs. The test intercepts the sound calls,
0x02184064, 0x02148670 and 0x0216E690, and stops graphics transfers at
the block handlers or SDK calls. The timing relative to the live duel
queue and the visible result in melonDS remain unverified.

#### Tutorial frames and first dialogue

The [frame test](../tools/check_lesson.py) continues through stage 2
at 0x02145FC0 in all 19 links. It checks the update and draw call order
with controlled results. In mode 9, 0x021460A4 calls 0x0219513C before
the Thumb update at 0x0219D470. The latter runs 0x021C4028 to copy the
first queued record to 0x02299B60 and shift every remaining record down.
The test acknowledges the active record at 0x021C3C3C without applying
its effects. It checks the active record, remaining count and bytes
after each update.

Once the queue empties, 0x0214C1C8 forwards to 0x021958EC. For indices
0–17 the state stays at 2 while the final probe at 0x0214B490 returns
busy for slot 78. When all slots 0–78 are clear, 0x021964D8 sets state
1. Both scans leave the cursor unchanged. Indices 20–26 skip the scan
and never request text during the replay.

On the next frame, state 1 enters 0x0219639C. The [opening commands](formats/tutorial.md#opening-commands)
reach a message within two interpreter calls. The test rotates the
language setting across the seven tables by file index. It supplies
the original PAC bytes at the file API, checks both seeks and reads,
and compares the message bytes, pointer and style passed to 0x02153E70.

For each first message, 0x02153E70 initializes the window at 0x022952E4.
The type 0x23 branch at 0x02154DCC calls 0x02152F2C twice. The replay
checks the first eight words of each slot and the count of two at +0x26C.
It also checks the file requests, transfer targets and buffer releases.

| Slot | ID | Graphic under `/duel2d/` | Offset | Layer |
| --- | --- | --- | --- | --- |
| +0x270 | 1 | `dlg_btn_ok_2011.LZ5bg` | 0xBA40 | 3 |
| +0x29C | 21 | `dlg_btn_right_2011.LZ5bg` | 0xC040 | 2 |

The test substitutes the shared text lookup for ID 0x3A and checks that
the constructor restores the previous buffer. It runs 0x02156B90 with
the linked ITCM code and serves the original font bytes at `File_ReadPart`.
Japanese uses `fw_r1212a.bin`, Korean uses `lc_kor12.bin` and the other
five languages use `fw_r1212l.bin`. The replay intercepts the
notification at 0x0217A148.

The linked border builder at 0x02155CE0 requests
`/duel2d/dialog_base_2011.LZ5bg`. The test supplies the decoded member
and checks the 0x1800 bytes of tiles sent to offset 0xA240. It redirects
the screen base to scratch memory and compares every 32-entry row
against the original map plus 0x2289. The first and last rows appear
once and the center row repeats. The builder stores the total height
in rows at window offset +0x3C on both the initial layout and redraw.

The type 0x23 path sets a 26 by 14 tile area at 0x020B2534 and stores a
copy of the message at window offset +0x84. For the 18 sampled openings,
the pointer at layout offset +0x44 reaches the trailing zero. The game
clears window offset +0x88 and enables OK. Both buttons use row
`1 + ((height + 20) >> 3)`, where height is the word at layout offset +0x10.
The 15 regular dismissals release the message copy before the BG3 buffers.

For each language the replay restores the first lesson's menu snapshot.
After the initial queue drains, it moves the script cursor past records
0–37 to the original message 20 command. The first page ends inside
the copy. The game saves the first unread byte's address at +0x88,
enables the arrow and uses row `1 + ((height + 8) >> 3)`. The offsets
below are relative to the copy and heights are in pixels.

| Language | Japanese | English | German | French | Italian | Spanish | Korean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First unread byte | 283 | 259 | 252 | 264 | 270 | 255 | 231 |
| First height | 109 | 109 | 109 | 109 | 109 | 109 | 105 |
| Second height | 25 | 49 | 61 | 85 | 49 | 73 | 40 |

At full opacity, A and a Right press at `gDuelSetup` +0x54 alone
leave the arrow idle. Supplying Right (0x10) at +0x56 as well starts
the arrow at tick 15 with delay 2. At tick 16 the update sets window
offset +0x90 to one. The draw routine consumes this request, calls
the border helper with row 19 and runs 0x02157994.

The replay checks that 0x02006FEC receives the exact unread suffix,
including its terminator, and the tile destination 0x06002040. It
checks the 32-byte palette request at 0x02083250 without executing
the transfer. The layout cursor reaches the terminator, +0x88 clears,
the arrow resets and OK becomes selectable at index zero. A now
dismisses the window. The next command queued is 0x0027.

Each translation also runs from the menu snapshot without button
presses. The test feeds raw samples through `Touch_Update` and SDK
calibration. For type 0x23, 0x021584C8 subtracts half the window height
from 88 or 104 depending on bit 12 at 0x0212606C +0x438. Alternating
this bit across translations puts the 19-row window at y=12 or 28.
On both pages the active button occupies column 14, row 15.
The hit test at 0x02153000 uses the 32 by 24 pixel size from 0x02153260.
That gives x=112 through 143 and y=132 through 155 or 148 through 171.

For each button, pressing the top left pixel highlights the slot.
Dragging one pixel above and left clears the highlight and releasing
there leaves the tick at zero. Pressing just beyond the bottom right
corner and dragging to the last pixel highlights it again. Releasing
there starts the arrow at tick 15 or OK at tick 1. In separate base RAM
tests, shrinking either dimension by one pixel or moving the window
down one pixel failed the highlight check. Redirecting the height store
from +0x3C to +0x38 failed the border check.

Three independent changes in base RAM failed the key input sequence. Changing
the direction mask to Left prevented activation. Reading +0x84 instead
of +0x88 repeated the first page's start. Writing the selection index
at +0x18 left +0x14 at 0xFFFFFFFF.

The constructor loads `dlg_btn_ok_2011.LZ5bg` and `dlg_btn_right_2011.LZ5bg`
from `duel2d.pac`. Each holds two 4 by 3 tile frames at 8 bits per pixel.
The test passes the decoded members to the linked `Display_LoadGraphics`
and compares all 0x600 bytes per button at the BG3 and BG2 transfer calls.
The offsets are 0xBA40 for OK and 0xC040 for the arrow.

With test screen bases at 0x06030000 for BG3 and 0x06030800 for BG2,
0x02153420 draws the active slot at column 14. The first screen entry
is 0x22E9 for OK or 0x2301 for the arrow. At tick zero the highlight
selects the second frame, 12 tiles later. During activation the second
frame appears when bit 2 of the tick is clear. The test records the
12 halfword writes in order. Turning the page draws the arrow at tick
16 before 0x0215359C clears it with 0x2080. Closing clears both slots
and redraws OK in the same frame. Comparing only the final screen
would miss both transient writes.

In separate base RAM tests, changing the animation mask from 4 to 2,
moving the layer cutoff from 18 to 22 or replacing the clear tile
0x80 with 0x81 each failed the write comparison.

Three independent changes in `shift-ov003` RAM failed the replay.
Setting the count to one failed the slot count check. Replacing ID 21
with 1 changed the second filename. Comparing +0x88 with one instead
of zero changed the index at +0x14 from zero to 0xFFFFFFFF.
Three more changes targeted layout. Reducing the row count from 14 to
12 failed the size check. Increasing the final-page adjustment from
20 to 28 moved the border down a row. Redirecting the continuation
store from +0x88 to +0x84 corrupted the copy pointer only in the
multi-page case.

For subsequent messages the test supplies status and type. The linked
query at 0x02158904 returns the first word for type 0x23 in the second
word. A nonzero status keeps state 3, the next record pointer and the
word at lesson offset +0x2C unchanged for another frame. Clearing the
status releases the message. In separate cases for indices 0, 1 and 2,
types 0x0D, 0x20 and 0x25 release it even with status 1. These types
are synthetic inputs to the query.

On release, 0x021963EC writes the word at 0x0229DC94 + 0x134 plus one
to lesson offset +0x2C, including wraparound from 0xFFFFFFFF. It sets
state 1 without consuming a record. The next frame runs the
[following command](formats/tutorial.md#opening-commands). Six separate
changes in `shift-ov003` RAM failed the replay. Three doubled the cursor
step, skipped slot 78 or halved the index read. The other three changed
the increment to two, resumed in state 2 or replaced the type 0x0D
comparison with 0x0E.

For indices 3–17 the test varies the OK result at +0x28C to cover
counter wraparound. Stage 2 runs the window update
at 0x02159F1C and the draw routine at 0x0215DA58. The test supplies
previous, held and newly pressed buttons at `gDuelSetup` offsets
+0x50, +0x52 and +0x54. It checks the following 30 frames.

1. The first six draws raise +0x40 through 3, 6, 9, 12, 15 and 16.
   The constructor sets the delay to eight. One waiting frame leaves
   seven, then the six draws leave one. For indices 3–5 the test clears
   the delay after the waiting frame to isolate the opacity check.
   At opacity 9, 0x02159398 ignores A. Holding it across the threshold
   of 12 produces no new press. The test releases A on frame 6.
2. Pressing A again calls 0x0215309C. The slot tick at +0x288 starts
   at 1 and the delay at 0x022943F8 + 0x124 becomes 16. Through tick 15
   the previous selection remains intact.
3. At tick 16 the type 0x23 branch copies +0x28C to 0x0229DC94 + 0x134.
   The call to 0x02153A6C sets +0x4C to one. Starting on this frame,
   eight draws lower opacity by two each. The lesson stays in state 3
   with the same cursor and counter throughout the fade.
4. The next update clears the status and type before the lesson query.
   At 0x021467F0 it requests `/duel2d/thinking_bg.LZ5bg`, resets BG3
   scroll and clears blend control.

Each fade step writes the opacity and 16 minus the opacity to the
two bytes at 0x04000052. Three independent changes in `shift-ov003`
RAM failed the test. Accepting input at 9 or testing bit 1 instead
of bit 0 changed the call sequence. Limiting opacity to 15 failed the
sixth draw.

The file hook supplies the decoded PAC member. The linked graphics loader
passes 32 palette bytes to offset 0x1E0, 768 screen entries to offset zero
and 22 tiles to offset 0x5000. The test compares every byte at the SDK
calls. Each screen entry gains 0x280 tiles and palette bank 15. The
0x2000-byte scratch buffer is released before the file buffer. Three
separate changes in `shift-ov003` RAM failed this check. Lowering the
threshold to 15 changed the call order, changing the tile base to
0x6000 altered the map, and moving the palette to 0x1D0 failed the
destination check.

Returning 1 from 0x0214586C takes the short exit. Both screens dim
for 15 updates. Update 16 releases the four initial buffers, five
graphics and any command buffer, clears the VBlank callback and restores
brightness. The Thumb callback at 0x02019358 then returns 1 without
another load request. The 19-link test substitutes allocation, file I/O,
card and script initialization, and engine notifications at 0x0219C99C
during setup. The [phase replay](#phase-display-notifications) runs two
notifications separately.
Card queries, the effect call at 0x0218C758 and `CardInfo_DrawPanel`
at 0x02022380 are controlled. A [separate replay](arm9_main.md#card-description-pages)
executes the panel entry. The tutorial test also substitutes 0x02034B80.
Hardware input, visible rendering and duel play remain open.

#### Tutorial dialogue sprites

The [frame replay](../tools/check_lesson.py) runs 0x0215D098 from
0x0215DA58. At opacity 9 on the way in, window +0x50 is still set.
0x02153AE8 requests `/duel2d/btn_cur_2011.LZ5bg` once. The linked
`Display_LoadGraphics` sends 32 palette bytes to OBJ offset 0xE0 and
0x800 tile bytes to 0x15D80. The test supplies the decoded file,
models the palette transfer to 0x050002E0 and checks the file release
and the copy at window +0x14C.

With duel state +0x120 equal to 2, the cursor appears in the sprite
list for OK at opacity 8 or higher, including 8 on the way out.
It is absent while another page is pending and while a held touch
misses OK. Releasing outside restores the cursor without selecting OK.
The test advances `gGameState` +0x38 once per draw. Bit 4 switches the
tile index from 0x2C3 to 0x2BB. For a button at screen coordinates
(112, y), the cursor starts at (111, y − 1).

The [card state replay](formats/tutorial.md#card-state-icon) also
loads `/duel2d/card_state_2011.LZ5bg` in the constructor. Its palette
offset is −1. Only the 0x600 tile bytes transfer to OBJ offset 0x16D80.
The icon appears at (32, y) even at opacity 3 and follows the cursor
when both are present. The test runs `NNS_G2dEntryOamManagerOam`
at 0x0203F398 in the base link. Each call supplies manager 0x0229444C
in overlay 3, one sprite and the following three halfwords.

| Sprite | Attribute 0 | Attribute 1 | Attribute 2 |
| --- | --- | --- | --- |
| OK cursor | 0x4000 + y − 1 | 0xC06F | 0x72C3 or 0x72BB |
| Card state | 0x2400 + y | 0x4020 | 0x42DB |

Eight independent changes in `shift-ov003` RAM failed the replay.
The cursor cases changed the opacity threshold, palette offset, X
position, palette bank and animation mask. The icon cases changed
its tile offset, palette skip flag and X position.

#### Tutorial OAM transfers

The [OAM checks](../tools/check_lesson_oam.py) use the managers created
by the linked duel initialization. Overlay 3 calls 0x0203F000 once,
then 0x0203F0D4 twice to reserve objects 0–127 and affine matrices 0–31
on each engine. Each reservation table contains the owner ID at manager
+0x10. The next object and matrix indices start at zero.

| Engine | Manager | Staging buffer | Emulated OAM |
| --- | --- | --- | --- |
| Main | 0x0229444C | 0x02129920 | 0x07000000 |
| Sub | 0x02294468 | 0x02129E60 | 0x07000400 |

During each dialogue draw, 0x02146190–0x021461BC queries both remaining
capacities, uploads both images and then resets both managers. The test
checks the next indices at all six calls. It compares all 1,024 bytes
per engine after transfer, including inactive objects. The upload uses
the table at 0x020ABE68 to copy six attribute bytes per object, then
two bytes for each affine coefficient via `MIi_CpuCopy16`. Reset writes
192 to attribute 0 of each staged object and rewinds both indices.
Attributes 1 and 2 can still contain the previous frame's values.

In the first lesson, a separate probe sets each next index to 126.
A batch of three fails without a partial write. Two objects fit,
preserving the fourth halfword in each eight-byte entry. At index 128,
a single object fails and an empty batch succeeds. Distinct test
coefficients in the last slot verify both transfer destinations.
The probe restores the initial images before the lesson continues.

In `shift`, the copy callbacks move by 64 bytes, the dispatch table by
96 and the staging buffers by 128. In `shift-ov003` the two managers
move by 64 bytes while those main addresses stay fixed. The static
checker follows 19 main pointers for this path independently of
`relocs.txt`. Eleven separate changes in `shift-ov003` RAM failed
the checks, covering capacity, batch stride, attribute and matrix
copies, reset and omission of either engine's upload.

#### Duel timer sprites

Before the dialogue draw, stage 2 calls 0x0216E41C with 0x022963F8.
If the word at 0x0228FA60 is 6, the routine returns immediately.
With the tutorial value of 9, it calls 0x0216D59C and 0x02170860.
The latter checks `gDuelSetup` +0xB4 (`gGameState` +0xBB4).
The ordinary tutorial frames retain the [reset values](../src/main/duel_setup.c)
of zero for that flag and −1 for the limit. No timer sprites are submitted.

The [0xA81 test](formats/rpg_ws.md#deck-selection-in-0xa81) checks
where the flag and limit come from in mode 1. Separately, the dialogue
replays in seven languages supply controlled values for the duration
of 0x0216E41C only. All timer objects go to the sub engine. The test
compares each submission index and both full OAM images on every draw.

| Timer objects | Coordinates | Tiles |
| --- | --- | --- |
| Overall minutes and seconds | X 84, 92, 103, 111 at Y 160 | 0x5F + digit |
| Left and right counters | X 17, 26, 32 and 219, 228, 234 at Y 184 | 0x13A + digit |
| Separators | X 20 and 222 at Y 184 | 0x144 |
| Final pair | X 38 and 209 at Y 184 | 0x137 and 0x138 |

The counters use 60 ticks per second. With the display enabled, a
nonpositive limit or mode 2 suppresses the overall digits, leaving
ten objects. A positive limit in mode 1 adds three or four digits
because the leading zero is omitted. Each lower counter shows one
minute digit and two second digits. The replay checks both player
indices at 0x021BAD9C. For a highlighted counter the palette alternates
between 3 and 4 using bit 3 of `gGameState` +0x38 below one minute and
bit 5 otherwise. The idle palette is 2.

All four sub-engine counts (0, 10, 13 and 14) occurred with zero,
one and two main-engine objects in `shift-ov003`. The cursor still
occupies slot 0 when present. Eleven independent RAM changes failed
the replay, including a switch to the main manager, a repeated player
index and an extra leading zero. This checks emulated memory
with controlled busy responses. The replay does not establish a timed
tutorial in normal play or verify visible priority against the rest of
the scene in melonDS.

#### Tutorial BG0 controls

The [stage 1 replay](../tools/check_transition.py) runs 0x02179E8C
on the block at 0x02296DF8. It checks two seven-word arrays at +0x10
and +0x48 and the words at +0x68 and +0xA4 for −1. In these mode 9
lessons the initializer clears +0x98 and copies 32 bytes from
0x0209B4B4 to OBJ palette RAM at 0x05000260. The test checks both
neighboring palette slots for overwrites.

After the dialogue draw, 0x0217B758 increments seven counters at
+0x2C through +0x44. Calls to 0x02178B6C select controls 7, 5, 6 and
3 in order. Only control 3 changes the map in these cases. Its nine
entries start at column 29 of row 1. The [frame replay](../tools/check_lesson.py)
checks the entire screen block and the following row before 0x0216E444.

| Value at +0x74 | Row 1 | Row 2 | Row 3 |
| --- | --- | --- | --- |
| 0 | 0x70A9–0x70AB | 0x70AC–0x70AE | 0x70B5–0x70B7 |
| 5 | 0x70AF–0x70B1 | 0x70B2–0x70B4 | 0x70BE–0x70C0 |

BG0 starts at 0x06000000. During button tests the harness moves it to
0x06031000 to keep it separate from BG3 and BG2. Replays of messages
20 and 469 inject 5 for two consecutive draws and return to 0 for two.
The cursor, card icon and timer checks still pass on both OAM managers.
Twelve separate instruction removals in `shift-ov003` RAM failed the
initializer, draw order, counter or map checks. The selection input,
other branches that submit sprites and the visible result in melonDS
remain unverified.

#### Duel rotations and side markers

During dialogue dismissal the [frame replay](../tools/check_lesson.py)
follows the call at 0x02146138 to [DuelField_Draw](../src/ov003/duel_field_draw.c)
at 0x0216E444. It receives the same
0x022963F8 block as the timer draw. First, 0x0214F0C4 reads pairs of
signed halfwords at 0x0209E568 and 0x020A0568 and calls 0x0203F540 twice
on the main OAM manager. The two indices at 0x02295140 are 0 and 1.
The [OAM comparison](../tools/check_lesson_oam.py) expects the fourth
halfwords of objects 0–7 to hold two quarter turns in opposite directions,
`(0, 256, -256, 0)` and `(0, -256, 256, 0)`. Both matrices survive
upload and reset. The sub engine uses no matrices in these frames.

After the intervening draws, [DuelHand_GetSlotCount](../src/ov003/duel_hand_slots.c)
at 0x02151EAC reads two records starting at
+0x610 with a stride of 0x144. It adds one to the word at record +0x11C
when the mode at `gGameState + 0xB80` is 10. A marker requires a result
above 7, a matching side in bit 0 of +0x8B8 and a value of 11 in bits
1–5. The low bit at 0x02299118 swaps the sides. Only a change to the
flags at +0x970 or +0x974 calls 0x021712D4.

| Slot | BG0 rows | Columns 3 and 4 | Columns 27 and 28 |
| --- | --- | --- | --- |
| 0 | 23, 24 | 0x9191–0x9194 | Same pairs in reverse order with horizontal flip |
| 1 | 1, 2 | 0x9191–0x9194 | Same pairs in reverse order with horizontal flip |

Clearing a marker writes 0x706F to all eight positions. The ordinary
tutorial leaves both flags clear. Replays of messages 20 and 469 vary
the side, player, count, mode, tag and previous flags at the first query.
The test compares the full BG0 block, then restores the map and injected
fields before 0x0217F068. These inputs establish the drawing conditions.
The [six-card edit](#show-arrows-with-six-cards) also checks the
visible result in a live duel.

Fourteen separate instruction removals in `shift-ov003` RAM failed
the replay. They covered matrix construction and index writes, draw
order, both side queries, the mode adjustment, tag and flag checks,
and the writes that set or clear the markers. Restoring the original
instructions and flushing the translation cache restored the result.

#### Duel phase buttons

The [phase replay](../tools/check_lesson_phase.py) calls 0x0217EB80
directly before dialogue dismissal. The loader at 0x0217E920 follows
six stems at 0x02292A60, from `/Duel2D/phase_btn01` to `phase_btn06`.
Each slot keeps its NCER and NANR buffers and releases its NCGR buffer
after requesting a tile transfer. The first slot also requests its NCLR
and `ph_color_change.LZ5bg`. The test supplies all 20 decoded files from
`duel2d.pac` and checks transfer arguments, releases, the unload of
overlay 47 and the call to `Overlay_RestoreDuelSecond`. These operations
are intercepted. The linked code unpacks the cells and animations.

The setter at 0x0217E814 hides a slot for sequence 0 by setting its bit
at 0x02296ED8 + 0x3CC. Initialization sets all six bits. A nonzero
sequence clears the bit and starts the animation at +0x6C + 0x58 × slot.
At 0x0217F068, state 8 at 0x022956C4 + 0xCE8 skips the entire draw.
Otherwise each visible slot submits one object to the main manager and
calls 0x020403A4 with a step of 0x1000. The submissions follow the
cursor and card state icon when present. The [OAM test](#tutorial-oam-transfers)
checks both complete images after upload and reset.

| Slot | OBJ byte offset | Tile bytes | Sequence 3 cells, eight ticks each |
| --- | --- | --- | --- |
| 0 | 0x11780 | 0x400 | 0, 1 |
| 1 | 0x11B80 | 0x600 | 0, 1, 0, 2 |
| 2 | 0x12180 | 0x600 | 0, 1, 2, 1 |
| 3 | 0x12780 | 0x800 | 2, 3 |
| 4 | 0x12F80 | 0xA00 | 2, 3, 4, 3 |
| 5 | 0x13980 | 0xC00 | 3, 4, 5, 6 |

The position is (2 + 44 × slot, 88). Each cell advances the tile
index by four from the OBJ offset divided by 128, except that cells
0 and 1 of slot 5 share the same first tile. Priority is 2. Palette
bank 1 applies when the side equals the low player bit at 0x02299118,
bank 2 otherwise. The hit test at 0x0217ED44 takes an **inclusion**
mask. Each rectangle includes the top and left edges and excludes
the edges at x + 32 and y + 16. The replay checks seven cases per slot.

Replays of messages 20 and 469 inject sequences 1–3, hidden slots,
side changes and the state 8 guard. The ordinary initialization leaves
the slots hidden. A separate probe in `shift-ov003` RAM checked all
64 visibility masks and detected 17 isolated changes to initialization,
hit testing, drawing and animation.

#### Phase selection and playback

`check_transition.py` runs 17 gestures before installing the lesson frame
hooks that skip 0x0217EDD0. Each gesture starts with the initialized
buttons and a controlled empty field. Even this field needs the linked
`card_prop.bin` and `card_intid.bin` tables from `bin2.pac`. The test
restores the display registers and the next lesson reloads its menu
snapshot. The input cases passed separately in all 19 links.

With the gate at 0x0229DD94 + 0x54 enabled, 0x0224C46C reads the phase
at +0x4C and the side at +0x74. Set 0x0229DD14 + 0x48 to the same phase.
The update writes the mask at 0x02296ED8 + 0x3D4 and its six-bit
complement at +0x3CC.

| Phase | Word at 0x0229DD14 + 0x40 | Mask | Available slots |
| --- | --- | --- | --- |
| 2 | 1 | 0x28 | 3, 5 |
| 2 | 0 | 0x20 | 5 |
| 3 | 1 | 0x30 | 4, 5 |
| 4 | 1 | 0 | None |

With phase 2 and the word set to 1, adding a [slot 11 record](formats/cards.md#internal-ids)
with key 0x0EB7 and kind 5 removes slot 3. Kind 6 leaves it available.
Mode 10 still queries the mask but displays no buttons. Setting
0x022943F8 + 0x120 to 2 or +0x124 to 1 skips the query.

Feed `Touch_Update` a press at (134, 88), drag to (165, 103) and release.
With slot 3 enabled, 0x0217EDD0 calls 0x0217A664 on release. Dragging
from slot 4 to slot 5 in phase 3 cancels the selection. In mode 9 the
selector calls 0x02195254 with `(player, 13, 0, slot + 13)`. With stage 3
at 0x022985F4, index 19 at +0x0C blocks the request and 20 allows it.

On acceptance, 0x0224C4CC clears +0x4C and +0x58 in the query, writes
`slot + 13` at +0x6C and copies the player from 0x0229DD14 + 0x34 to
+0x74. The selector resets the controls at 0x02296DF8 and the two words
at 0x022963F8 + 0x8B0 and +0x8B4. The test intercepts sound request 74.

0x0219E59C passes action 7 to the writer at 0x0214C0AC. The first byte
is 0x07 or 0x87 according to the player. The second is the slot. The
cursor at 0x020B9904 advances by two and the count at 0x022943F8 + 0x1A0
increases by one. Setting 0x02299114 + 8 to 4 suppresses recording while
allowing the request.

Rewind the cursor, clear the count and reset the query. In that same
suppressed state, 0x0219E684 leaves the bytes pending for the other
player in mode 1 and for the matching player in mode 0. For the matching
player in mode 1 it consumes both bytes and restores the request through
0x0224C4CC. The test checks the cursor, count, record and adjacent bytes
after each call. It caught 12 isolated instruction changes in
`shift-ov003` RAM.

#### Phase command dispatch

The [phase test](../tools/check_lesson_phase.py) also runs the duel update
at 0x0219D470 with the real command dispatcher. Start with an empty field,
8,000 LP per side at 0x0229AC94 (stride 0xB3C), phase 2 and turn word 1.
Zero LP can end the duel before the phase handler runs. The test starts
at stage 3, step 2 in 0x0229DD14 (+0x74 and +0x78). It intercepts sound.
The overlay handles the first [field check prompt](#field-check-prompt)
and the [phase and turn notifications](#phase-response-scans).

The first update reaches 0x0219D320 through the table at 0x0226D2B0.
Stage 3 calls 0x0225694C through 0x0226D2C8. It opens query 2 via
0x0224B970 and advances to step 3. On the second update 0x0219DAA4
enables the buttons and sends notification 4. At tutorial index 19,
releasing slot 3 leaves the query open for all nine further updates
and the action buffer untouched.

At index 20, 0x02256AB6 reads the request at 0x0229DD94 + 0x6C,
subtracts 13 and calls 0x02256F38 to recheck availability. The following
paths run for either player. The command has bit 15 set for player 1.

| Slot | Request | Stage/step after selection | Waiting | Stage/step at enqueue | Command | Source of command |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | 16 | 3/21 | 3/215 | 3/22 | 13 | 0x02253834 dispatches 0x0224E12C through 0x0228E1B8 |
| 5 | 18 | 3/30 | 3/31 | 4/1 | 15 | Stage 4 starts at 0x022564EC via 0x0226D2CC |

The third waiting update sends notification 54 in live play. An extra
update while the window is open leaves the log unchanged. The first
update after dismissal records action 8 for the other side.
For player 0 choosing slot 3 and the other side declining, the record starts with
`07 03 88 00`. Rewind to the open query before notification 4, keep the captured
bytes and set both words at 0x0229911C and 0x02299120 to 4. Playback
consumes both actions without notification 54 or a second write.

The phase at 0x0229DD14 + 0x48 stays at 2 through enqueue. On the next
update 0x021C4028 copies the eight-byte command from 0x02299B68 to
0x02299B60. The dispatcher at 0x021C3C3C selects 0x021C1204 or
0x021C121C. Both enter 0x021C115C, which sends notification 5 and
writes the new phase at 0x021C118E. The command remains active while
the [display updates](#phase-display-notifications) run.

The two veto cases and four accepted choices passed on all 19 links.

#### Field check prompt

The [response replay](../tools/check_response_window.py) runs inside
`python tools/check_transition.py build/eur build/eur/shift-ov003`.
Both players choose Battle and End with two initial HUD states. Each of
the eight combinations runs twice, once declining immediately and once
[inspecting the field](#leaving-field-inspection). The 16 live cases
cover seven languages. Playback skips the windows.

1. With no available response, 0x02239FE4 selects dialogue 204.
   The call at 0x02239FFA enters 0x0219AAC4 with the other side, 1 and 0.
   The query at 0x0229DD94 has type 3 at +0x2C and the side at +0x30
   and +0x74. A zero mode at 0x0229911C + 4 × side enables notification
   54. The ARM dispatcher calls 0x02153E70 at 0x02149AF8 and returns 1.
2. The three tokens at query +0x3C are 0x100000CC, 0x20000000 and
   0x100000CE. The [text reader](../src/main/card.c) joins messages
   204 and 206 with a newline. The first explains that no card can be
   activated. The second asks whether to check the field. Each call
   reads eight bytes from `bin2/DLG_Indx_#.bin` at +0x330 or +0x338,
   then the span identified by that pair of offsets in `bin2/DLG_Text_#.bin`.
   The [file replay](../tools/check_turn_display.py) supplies bytes at
   the RomFile boundary and checks both absolute seeks and read sizes.
3. The type 3 window at 0x022952E4 uses a six-row layout and a ten-row
   border. Text height is 27 in Korean and 25 otherwise. The game loads
   `dlg_btn#_yes_2011.LZ5bg` and `dlg_btn#_no_2011.LZ5bg` from `duel2d.pac`.
   Korean dialogue uses the Korean index and text. Both Korean button
   files are absent, so the linked loader retries each open in English
   on the same handle. The two 0x600-byte transfers target BG3 offsets
   0xBA40 and 0xC040. Slot values are 1 and 0 at columns 10 and 18.
4. With the window open, the busy test at 0x0214B6A8 reads its status.
   A selects Yes (slot 0) and B selects No (slot 1). Both request sound
   74. Only the selected button advances its animation, at window +0x288
   or +0x2B4. On update 16 the lesson check at 0x02195B6C accepts the
   selection and 0x0215B0F4 writes one word to query +0x34. A writes 1
   and B writes 0. Watching that store catches a missing write even when
   the previous answer was already zero. The dispatcher releases the
   window once opacity reaches zero.

The [shift check](../tools/check_shift.py) covers ten references in
the response and lesson handlers. Six single-bit changes in `shift-ov003`
RAM were detected, including a one-byte displacement of the answer store.
The replay supplies the fade endpoints,
outer delay countdown, font reads, heap storage and background restore.
It checks button transfer payloads in RAM. The same test runs for
[both players after the banner](#response-order-after-the-banner).

#### Leaving field inspection

The first update after Yes records action 8 with value 1 **before**
opening the field. The response handler reads the answer at 0x0223A006.
Its step at 0x0229ABFC +0x58 changes from 2 to 10. The next update opens
query 4 for the responding side through 0x0224B970 and advances to step 11.

Notification 4 enables input and loads the [selection cursor](#phase-cursors-and-main-phase-2).
The game checks zones 12, 13 and 14 with masks 0x100 and 0x200 in each
zone. Each pair makes 0, 12 and 96 speed checks respectively. Both
field masks stay clear in this empty-field test. An idle update leaves
the log at two actions.

At lesson setup index 19, B leaves the query open. At 20, B from the
wrong local side and an A press and release from the responding side
also leave it open. The test gives the responding side local control.
On B, 0x0216CCE8 calls 0x0217A55C. The check at 0x021792F0 reads
query +0x50 via 0x0229DC94 +0x150. With a nonnegative selection,
0x0224C3B8 records action 6, clears query +0x4C and +0x6C and returns
success. The caller disables the controls and requests an eight-frame delay.

Step 5 runs the scan again. Notification 54 now has a final argument
of 4. The window reloads both messages and buttons while the old answer
is still 1. B changes it to 0. The next update records the second action
8. For player 0 choosing Battle, the captured stream is seven bytes long.

| Bytes | Meaning |
| --- | --- |
| `07 03` | Player 0 chooses Battle |
| `88 01` | Player 1 accepts inspection |
| `86` | Player 1 leaves the field |
| `88 00` | Player 1 declines further inspection |

With both controller modes set to 4, playback consumes the same bytes,
skips both windows and the cursor load, and queues the same phase
command. Both paths continue through the banner. The shift test
checks 19 more pointers for inspection.
Eight single-bit changes in `shift-ov003` RAM were detected, including
a change from B alone to either A or B. Populated fields and the
on-screen prompt in melonDS remain open.

#### Duel file tables

The [loader replay](../tools/check_duel_loader.py) starts at 0x02145118
in overlay 3. The call at 0x0214511C enters 0x02194658 with the pool at
0x02298570. It clears 16 pairs and one trailing word, initializes two
six-word tables on first use and copies both to live storage on every
call. The test observes the cache writes on a cold start and checks that
the second call restores both live tables without rewriting the caches.

| Operation | Cache | Live table | Final ARM entry |
| --- | --- | --- | --- |
| Release | 0x02294098 | 0x02294558 | 0x02146718 |
| Load | 0x02294080 | 0x02294570 | 0x0214673C |

Both first words start 0x200 below their final entries. Four graphics
routines register two callbacks each in overlay 47. The test checks the
linked calls in setup order, then executes the registration blocks and
the callback that advances both addresses by 0x80. It checks all twelve
live words, the counter at 0x02294588 and both five-byte flag arrays
after each step.

| Setup call | Registration block starts | Callback pair |
| --- | --- | --- |
| 0x0214512C | 0x0218D268 | 0x0218CF50, 0x0218CF80 |
| 0x02145134 | 0x02183910 | 0x02183404, 0x02183434 |
| 0x021451B8 | 0x0214EE64 | 0x0214EDD0, 0x0214EE00 |
| 0x021451C8 | 0x0216A1A4 | 0x02169F60, 0x02169F90 |

The harness loads the linked overlay 47 image on request, supplies the
live registers after unrelated graphics work and tests both slot orders.
It models dispatch at the overlay 47 entry. The alternate callbacks,
the hardware choice of callback and a complete graphics startup remain
untested. In `shift-ov003`, the replay rejected twelve single-bit changes
in RAM, one in each flag assignment and address increment. Three more
changes to the initial HUD enable, player and phase values also failed.

#### Phase display notifications

Run the [display replay](../tools/check_phase_display.py) with the
[transition checks](../tools/check_transition.py).

```sh
python tools/check_transition.py build/eur build/eur/shift-ov003
```

In the controlled mode 9 field, notification 5 enters 0x0219C99C with
the acting player, the new phase and zero. The ARM dispatcher at
0x02148AA0 checks the lesson at 0x02195598. The replay runs the start
of 0x0218347C up to the graphics call at 0x0218352C. This enables the HUD
at 0x022972D4 and sets its player to -1 and both phase fields to 7.
Each accepted choice also runs with player 0 already shown. The indirect calls
at 0x021608BC and 0x0216093C use the [live load entry](#duel-file-tables).
The replay checks both return addresses as the wrapper runs through to
the intercepted `File_Load`.

The two phase tables at 0x02292CBC and 0x02291160 both contain
`dp`, `sp`, `m1`, `bp`, `m2`, `ep` in order. With the local player set
to the acting side, the following requests use [NTBG](formats/ntbg.md)
members from the linked ROM's `duel2d.pac`.

| Step | Assets and checks |
| --- | --- |
| Name and buttons | 0x02184A88 copies 0x600 bytes from `phase_name_bp` or `phase_name_ep` to 0x06608580 with guards on both sides. 0x0217EC54 changes the selected button and reloads `duel_stage_phase1_P` tiles at +0xF2C0. |
| Banner | State 4 starts at 0x021607F8. The `phase_*_a_2011` map has nine rows of 22 cells. Add 0x1240 to each cell and send each 44-byte row at a 64-byte pitch. Tiles start at +0x9000. The `phase_*_c_2011` palette and objects go to +0xE0 and +0x15D80. Only phase 3 requests sound 95. |
| Animation | 0x02168820 dispatches 0x02160A48. Clocks 35–52 submit two sprites per update to the main OAM manager. The two tile and palette words are 0x72BB and 0x72BF. The affine bit turns on at 45. |
| Cleanup | 0x0215FBC0 resets the banner state, restores `thinking_bg` and reloads `chain_anime_pal16`. Notification 38 requests `info_icons_3` and `info_icons_31`. |

Poll 0x021C4028 before each pair of updates at 0x02185690 and
0x02168820. The busy check at 0x0214B490 waits for both the banner and
the counters at 0x022972D4. The phase counter at +0x20 falls by eight
from 256. The setter at 0x02184BDC starts the side counter at +0x1C
at 128 for the first player and 256 when switching players. It stays
at zero for the same player. This counter falls by four per update.
End, Draw, Standby and Main Phase 1 skip ten clock values
after update eight. The first idle poll sends notification 38 with
the phase plus one and clears the active flag.

| Phase | Banner updates | First player shown | Same player | Switch players |
| --- | ---: | ---: | ---: | ---: |
| Battle (3) | 59 | 59 | 59 | 64 |
| End (5) | 49 | 49 | 49 | 64 |

Touch and playback passed for both players and phases in both initial
states, for 16 transitions per link across all 19 links.
Through the first notification 38, each transition checks eight file
releases and two map buffer releases. The next command reloads and
releases both icons again.
The test rejected 18 single-bit changes in `shift-ov003` RAM. The file,
heap, cache, graphics transfer and OAM hooks check the requests and
payloads. The name copy runs directly in emulated RAM. The update counts
refer to this polling order. A full turn on screen remains unverified.

#### Phase response scans

The [phase test](../tools/check_lesson_phase.py) continues the same
empty-field replay by calling 0x0219D470 after notification 38. The first
battle update includes a field scan before it reaches the response table.
The original 200,000-instruction limit stopped at the call to
`Card_GetSpellSpeed` at 0x0224C8E4. The test now allows up to 3,000,000
instructions for the scan and localized prompt. It checks the calls
and state after each update.

The dispatch at 0x02243F38 receives the side, 0xFFFE, key 14 and index
0x56B. The 12-byte entry at 0x022713C4 + 12 × 0x56B points to the
Thumb wrapper at 0x02243A9C. It passes the side, zero and key 14 to
0x0224C820. The [static check](../tools/check_shift.py) covers 51
pointer sites around the dispatcher and scan, plus both Thumb pointers
in every 16-byte row at 0x0228DDF8.

| Rows (zero-based) | Key | Callback pair | Speed checks per scan |
| --- | ---: | --- | ---: |
| 0–5 | 13 | 0x0224C63D, 0x0224C7C1 | 0 |
| 6–8 | 14 | 0x0224C63D, 0x0224C7C1 | 3 |
| 9–10 | 13 | 0x0224C55D, 0x0224C669 | 0 |
| 11–14 | 14 | 0x0224C55D, 0x0224C669 | 0 |
| 15–59 | 14 | 0x0224C591, 0x0224C6C1 | 45 |

On the direct No path the test compares 48 card IDs in order for each of three scans.
The other side responds before the phase change. After it, the active
side responds first and the other side follows. Each new response
records action 8 with value zero. For player 0 entering battle the first
eight bytes are `07 03 88 00 08 00 88 00`. Playback consumes all four actions
without recording new responses. The test checks the count, cursor and
bytes on either side of the record.

* **Battle.** Stage 3, step 22 queues command 20. Notifications 10 and
  38 accompany its completion. Query +0x4C is now 3 and +0x74 names the
  acting player. Live input gets notification 4 on the next update and
  +0x54 becomes 1. Playback takes the fifth action from the log to
  [enter Main Phase 2](#phase-cursors-and-main-phase-2).
* **End.** Stage 4 reaches steps 20 and 21 before stage 5 queues command
  3. It completes with notifications 76 and 38. Command 4 changes the
  player, advances turn 1 to 2 and sets phase 7. Notification 6 names
  the new player. Command 2 then runs for that player and stage 1 queues
  command 10 for the [draw phase](#draw-phase-after-a-turn-change).

The replay executes notifications 4, 5, [6](#turn-change-banner), [10, 14](#battle-and-end-commands),
38, [54](#response-order-after-the-banner) and 76 during these phase changes.
It intercepts the other notifications and sound requests.
The response checks detected 12 single-bit changes in
separate copies of `shift-ov003` memory. The field has no playable cards.
Responses with cards in play and a visible turn in melonDS remain open.

#### Response order after the banner

Run `python tools/check_transition.py build/eur build/eur/shift build/eur/shift-ov003`.
The call at 0x021D6D82 enters 0x0223A1C4. The selector byte at
0x0229AB9C + 0x18 determines which side gets the first prompt.

| Point in the turn | Selector | Order while waiting at 0x0229ABFC + 0x5C |
| --- | --- | --- |
| Before Battle or End | 3 or 5 | 3 for the opponent |
| After the Battle or End banner | 4 or 6 | 1 for the turn player, then 3 for the opponent |
| After closing Battle | 24 | 3 for the opponent |

After the banner the order starts at zero. The calls at 0x0223A23A
and 0x0223A26C pass the turn player from 0x0229DD14 + 0x34 and its
complement to 0x02239EF0. The step at 0x0229ABFC + 0x58 is 2 while
waiting. An idle update leaves the cursor, action count and bytes
unchanged. Yes keeps the same responder through inspection. No
advances the order to 2 or 4. After the second pass the next update
clears both 0x0229AB7C + 0x30 and 0x0229ABFC + 0x60.

For player 0 entering Battle and inspecting at every opportunity,
the ten actions occupy 17 bytes. The first seven cover selection and
the opponent's inspection. The next five belong to player 0 and the
last five to player 1.

```text
07 03 88 01 86 88 00   08 01 06 08 00   88 01 86 88 00
```

The [window test](../tools/check_response_window.py) runs the localized
prompt and reads the buttons on live input. Playback consumes the same
bytes without opening a window. Both paths reach the Battle query or
queue command 4 at End. The test covers both players and two initial
HUD states. Nine single-bit changes in separate copies of `shift-ov003`
RAM were detected. Selecting the adjacent word instead of the turn
player was visible only on player 1 because both words were zero on
player 0. The [draw prompts](#draw-and-effect-prompts) use the same
notification with a separate countdown check.

#### Turn change banner

The [turn replay](../tools/check_turn_display.py) continues from command 4.
Run it on the original layout and three shifted layouts with
`python tools/check_transition.py build/eur build/eur/shift build/eur/shift-ov003 build/eur/shift-handoff`.
Each link exercises both players, both initial HUD states and touch or
playback. The eight paths cycle through seven profile languages.

Notification 6 reaches 0x021492E4 and starts state 5 at 0x02160FCC.
The HUD changes from End (5) to 7, with the other player as owner.
The replay checks sound request 96 and the following transfers when
switching away from the local player.

* The linked loader replaces `#` in `/duel2d/nextturn_#_a_2011.LZ5bg`
  and its B counterpart. The test supplies compressed PAC members at the
  cartridge read boundary and checks both decoded buffers. The game adds
  0x10C0 and 0x1240 to the two 32 × 4 maps. Tile offsets are 0x3000
  and 0x9000 respectively.
* The test supplies decoded `nextturn_wnd_a` and `nextturn_wnd_b` at
  `File_Load`. The first supplies 4,096 bytes of OBJ tiles at +0x15D80
  and a palette at +0xE0. Both palettes also go to +0x100 and +0x120.
  The transfer hook copies them into emulated OBJ palette memory.

Each poll calls 0x0219D470 before the HUD and display updates. The
animation at 0x02161350 submits four 64-pixel-wide sprites on updates
1–55. Both affine matrices scale down through update 16. During updates
17–24 the game interpolates RGB555 channels toward the second palette.
Only entries 1–15 are written. The test checks every halfword address
because writing the next bank's transparent entry can leave its value
unchanged. At update 40 the first layer turns off. The second scales up
through update 56. Update 57 clears the banner and restores
`thinking_bg` and `chain_anime_pal16`. The phase timer expires at
32 and the side timer at 64. Command 2 stays busy for all 64 polls.
The next poll reaches stage 1, step 0. One more queues Draw.

The empty-field check at 0x022481C0 reads the pending flag at
0x0229DD94 +0x18. It compares the new side at 0x0229DD14 +0x34 with
+0x38, initially zero in the fixture. The first call visits all 181
rows only when switching to player zero. After the wait both paths
visit all rows, then return with the pending flag clear on the next
call. Each row at 0x02275510 contains a Thumb callback and its argument.
The replay checks their order at 0x02248214. There are 67 distinct targets.

Static checks cover the 181 callback pointers and 18 literals. Fourteen
single-bit changes in separate copies of `shift-ov003` RAM failed the
replay. The reverse banner order, actual audio and on-screen output
remain untested.

#### Draw phase after a turn change

The [phase test](../tools/check_lesson_phase.py) continues from End
without changing the local player. The stage 1 table entry at 0x0226D2C0
points to 0x02253A05, the Thumb handler at 0x02253A04. Command 10 carries
the new side in bit 15. The first update at 0x0219D470 sends notification
5 with that side, phase 0 and zero. The HUD now holds previous phase 7.

The [display replay](../tools/check_phase_display.py) checks the following
requests against the linked ROM. On the other player's turn the stage
tiles switch from set 1 to set 2 and the map suffix changes from A to B.

| Request | Observed on the other player's Draw |
| --- | --- |
| Name and stage | `phase_name_dp` and `duel_stage_phase2_P` |
| Banner map and objects | `phase_dp_b_2011` and `phase_dp_c_2011` |
| Restore and completion | `thinking_bg`, `chain_anime_pal16`, `info_icons_3` and `info_icons_31` |

Clock 8 advances to 18. Two sprites appear at clocks 35–52, initially
at x = 55 and 116. The phase timer expires after 32 updates. The banner
ends after 49. The [turn banner](#turn-change-banner) already switched
the HUD owner, so the side timer stays at zero. The next poll sends notification 38 with final
argument 1. These counts use the [same polling order](#phase-display-notifications)
as Battle and End.

Stage 1 then takes steps 2, 4 and 7. The query at 0x0229DD94 has the
new side at +0x74 and selection −1 at +0x50. The paths diverge at
0x0224B970.

* With live input, query 1 stays open. Notification 4 carries
  `(1, 0, 0xFFFFFFFF)` and enables input at +0x54. With selection −1,
  0x0224C3B8 returns zero and leaves the query open.
* In playback, controller 4 calls 0x0224C28C with the side, 13, 0 and
  12. It writes request 12 at +0x6C, sets +0x58 and clears +0x4C.

Both paths preserve the four actions, eight bytes and cursor.

The button check at 0x0224C448 accepts the ready Battle query and
rejects Draw. The [automatic selector](#hand-selection-and-playback)
at 0x0224C3EC tests up to eleven positions per side and submits
request 11 on the first hit. The [shift test](../tools/check_shift.py)
checks six query pointers, the stage 1 entry and ten pointers in
its two literal pools.

#### Draw icon and deck selection

The [draw prompt replay](../tools/check_draw_icon.py) runs the live
notification 4 with argument 1. At 0x021496F8 overlay 3 enables the
controls, calls the icon loader at 0x0216D1B4 and rebuilds the two
field masks at 0x0216D24C. Playback answers the query before this prompt.

The loader selects `/Duel2D/draw_icon_#_2011.LZ5bg` when the controls
are enabled and the query is 1. The test starts with profile language
zero. The linked [file loader](code_progress.md#localized-file-loading)
tries `j` and falls back to `e` because the European PAC has no Japanese
icon. Direct calls then exercise the other six settings in order
(`e`, `g`, `f`, `i`, `s`, `k`). Disabling the controls or changing the
query to 2 selects `/Duel2D/cursor_sel_2011.LZ5bg` without substitution.

| Asset | Decoded bytes | Tile offset | Tile data |
|---|---:|---:|---|
| Draw icon | 2,628 | 0x244 | 32 tiles at 8 bits per pixel |
| Selection cursor | 2,232 | 0x6C | 64 tiles at 4 bits per pixel |

The replay supplies compressed PAC members through the RomFile calls.
It gives side zero enough temporary space for the whole member and side
one 256 bytes to exercise streaming. Both linked decoders must reproduce
the entire file inside guarded buffers. The display loader submits 2,048
bytes to main OBJ offset 0x15D80 without a palette upload. The test checks
the payload and both releases. It intercepts allocation, cache operations
and the graphics API. It does not show the resulting pixels.

The field asks 0x0224BC40 about positions 0–10 and 12–14 for each side.
For positions 12–14 of the acting player, 0x0224B838 adds 0x100 and
0x200 in separate scans. Each flag gives zero, six and 48 spell speed
calls respectively. The test temporarily sets the count at player +0x18
to one so position 12 returns 2. At 0x0216D2D0 the field ignores bit 1.
Only the deck at position 13 returns 0x1000 and sets a bit in the mask.
The acting side gets 0x2000 at field +0x8B0 or +0x8B4, the other gets
zero. At +0x8B8 the low halfword is 0x401A OR the player bit and the
high halfword is 0x1A OR that bit.

The [shift checks](../tools/check_shift.py) cover 48 more pointers.
Ten single-bit changes in the shifted overlay each broke the replay,
including removal of the bit 1 filter. With both counts zero that change
had gone undetected.

#### Deck taps and card transfer

The [phase test](../tools/check_lesson_phase.py) continues the ready
query for each player. After the [draw prompt](#draw-icon-and-deck-selection)
enables input, the test temporarily gives the new player local control
to exercise manual input. At lesson stage 3 the same tap
is ignored with setup +0x88 set to 19 and accepted at 20. This field
is separate from the lesson index at 0x022985F4 +0xC.

The test supplies raw touch samples to the field update at 0x0216D624.
The upper left deck at (32, 32) selects the opposite side and leaves
the query open. Pressing the lower right deck at (224, 160) selects
0x401A OR the player bit at field +0x8B8. Releasing at (225, 160)
passes the tutorial gate and closes the query. Both paths into
0x0224C28C pass the player, 13, 0 and 12. The replay checks the return
addresses after the ARM call at 0x0217A3CC and the Thumb call at
0x0224B9B6. The separate control list call at 0x0217B11C was inspected
only. The test restores the local player before running the command.

At stage 1 step 7, 0x02253D7E calls 0x021D0950. The next step is 8
with command 0x56 queued, the player in bit 15 and quantity 1.
Each case starts from the same accepted query with controlled card
words in the player records at 0x0229AC94, stride 0xB3C.

| Initial deck | Initial hand | Observed result |
| --- | --- | --- |
| Empty | Empty | The side's +0x24 and duel +0x70 become 1. Stage 1 returns to step 0, then queues command 5 for the other side. |
| 0x1567 | Empty | The hand receives 0x1567. The deck count reaches zero without triggering the empty deck result. |
| 0x1567, 0x1234 | 0x1144 | The hand keeps 0x1144 and appends 0x1567. The deck moves 0x1234 to the front and clears its old slot. |

Notification 67 precedes the transfer. On the next poll, 0x021A7C94
removes the first deck entry at +0x304 and decrements +0x10.
0x021B1FA4 appends to the hand at +0x124 and increments +0xC.
Notification 26 reports the source and destination, including the
hand index in bits 6 and above. The next poll runs 62 spell speed
checks across 52 response rows. The other player's cards, all four
recorded actions and the cursor stay unchanged.

The [static test](../tools/check_shift.py) also checks 56 pointers
in these routines. Rendering the draw and a full turn in the emulator
remain open.

#### Responses after a draw

Run `python tools/check_transition.py build/eur build/eur/shift build/eur/shift-ov003`.
The [phase test](../tools/check_lesson_phase.py) runs nine cases for
each combination of player, initial HUD state and live input or playback.
All 72 cases start from an accepted draw request. Playback receives the
bytes recorded by the corresponding live case.

After command 0x56, stage 1 step 8 scans the drawing player and then
the opponent. Each scan makes 62 speed checks. Each pass records action
8 with the side in bit 7 and a zero argument. Without an effect, step 9
repeats the pair with 48 checks per side. The cursor has now advanced
from eight to sixteen bytes. Step 10 leads to stage 2, which queues
Standby command 11 with the drawing side in bit 15.

For the field cases, the test places Arcana Force XXI - The World
(CID 0x1DA5) in an opposing slot before the draw. Slot offsets below
are relative to the player record plus 0x14 times the slot number.
The card word at +0x34 includes the opponent's side in bit 14.
The test sets +0x3C to 1 and supplies the eight bytes requested by
`Card_GetGenres` from the linked `bin2/CARD_Genre.bin` at 0x5580.

| Opposing slot | +0x40 | +0x44 before the check | Result |
| --- | --- | --- | --- |
| 0 or 4 | 1 | Clear | Set bit 27, queue command 0x29 and stay at step 8 |
| 0 | 0 or 2 | Clear | Evaluate the effect and continue to step 9 |
| 0 | 1 | Bit 27 | Skip the effect and continue to step 9 |
| 4 | 1 | Bit 26 | Skip the effect and continue to step 9 |

At 0x02253E76 the handler calls 0x02253994 with the other side and
CID 0x1DA5. The loop checks slots 0–4. The callback at 0x021FDFCC
accepts value 1 for effect 1. In that case the pending count at
0x0229A9FC +0x54 becomes 1. The call at 0x022539E6 requests bit 27
through 0x021D2A40. The queue holds the side in bit 15, the slot in
the upper halfword and 0x0001001B in the argument word. The action
cursor stops at twelve bytes.

The [static check](../tools/check_shift.py) covers 18 additional
pointers including both Thumb entries at 0x0228ABF8 and 0x0228AC10.
Eight single-bit changes in isolated shifted overlay 3 memory failed
the replay up to these queued commands.

#### Draw and effect prompts

The [response test](../tools/check_response_window.py) runs notification
54 for each pass after a successful draw. The turn change at 0x02149344
writes 10800 to both +0x12C and +0x130 of 0x022943F8. In this mode 9
setup, calling 0x02153E70 with the window owner and (3, 1, 0) at 10800
or 11 clears 0x0229DC94 +0x134 and leaves the window closed. The test
skips the intervening frames. The turn clock at 0x02143268, called
from 0x02145FDC, leaves 11 unchanged in the lesson because
`gGameState + 0xBB4` is zero. The test enables the clock and sets
0x0229DD94 +0x4C and +0x74 to 1 and the viewer's side for the input
query. A nonzero window owner +0x50 pauses it. With that flag clear,
`gGameState + 0x2C` of 1 takes 13 to 11 and zero takes 11 to 10.
The test restores those controls. At 10 the comparison at 0x02154114
allows the prompt to open. The original value at +0x130 survives.
The [hand delay](#hand-edits-and-input) also sits at offset +0x12C
but belongs to a separate record.

| Stage and step | Selector | Dialogue IDs | Live prompts per link |
| --- | --- | --- | --- |
| Draw 1/8 after transfer | 27 | 204, 206 | 64 |
| Draw 1/8 during The World | 27 | 205, 206 | 16 |
| Draw 1/9 | 1 | 204, 206 | 64 |
| Standby 2/3 | 2 | 204, 206 | 64 |

The drawing player responds first in every pair. The ordinary order
at 0x0229ABFC +0x5C advances from 1 to 2 and from 3 to 4. During the
effect, calls at 0x021D494A and 0x021D497A enter 0x02239EF0 directly.
The ordinary order stays at 4 and both enable flags stay clear.
The effect step at 0x0229AAFC +0x60 starts at 11, waits at 12 and 14,
and advances to 13 and 15 on the two answers.

Both dialogue pairs run in seven languages across the cases. Each
window stays open for an idle update before B selects No. The test
checks the composed text, button tiles, action 8 and cursor after each
answer. Playback consumes the same 208 answers without opening a window.
Eight isolated single-bit changes in `shift-ov003` memory failed these
checks, four in the countdown path and four in the effect steps.

#### Resolving the field effect

The [effect test](../tools/check_draw_effect.py) continues the same
draw without replacing the queue. At 0x0219D388 the duel update calls
0x021D6D34. The pending count at 0x0229A9FC +0x54 drops from 1 to 0
as 0x021D6B44 moves the card ID, side, slot and effect to 0x0229A7FC.
The flags at 0x0229AAFC +0x5C and +0x64 select the response routine
at 0x021D3E78 and the resolution routine at 0x021D49D4 in turn.

| Command | Argument | Observed result |
| --- | --- | --- |
| 0x29 | 0x1001B | Notification 38 reloads the two information icons. The pending entry becomes active. |
| 0x2D | 0x1DA5 | Bit 27 is set in the command. Notifications 71 and 34 identify the side and card. |
| 0x10 | 0x10000 | Notification 51 opens the response sequence. Both players pass with mask 0x2000E. |
| 0x11 | 0x11DA5 | Notification 52 reports the source side, slot and effect 1. |
| 0x12 | 0x10000 | The queue also contains 0x35. Reload the icons and move the second command to the front. |
| 0x35 | 0x1FA5 | Append a record to side zero's slot 11 and reload the icons again. |

The first five commands carry the opposing side in bit 15 and the
source slot in bits 16–23. Notification 34 uses 0x4000 plus twice the
slot for side zero. Side one takes the generic location branch at
0x021C0124 and reports 0x4021 for either slot in this setup.

At 0x021D610E the call to 0x021D2584 builds command word 0x010B0035.
The handler at 0x021BE044 calls 0x0219F190. The first free record
in the [effect table](formats/cards.md#internal-ids) is index 2.
Record 1 already holds key 0x1911 on the drawing side. When side zero
drew, record 1 now links to 2 through its final halfword. Otherwise
side zero's empty list receives 2 as its head. The new record holds
key 0x1FA5, kind 1 and a zero next index. Resolution reaches step 104
and clears its active flag. The draw window closes at stage 1 step 9.

Across each set of 72 cases, eight empty decks follow the result path.
Sixteen draws trigger the effect and 48 continue without it. All 64
successful draws run commands 11 and 12 through the [banner checks](#phase-display-notifications).
The Standby and Main Phase 1 assets use `sp` and `m1`, respectively.
Each banner takes 49 updates. Before the affine change the two sprite
X coordinates are 37 and 131 for Standby, 56 and 173 for Main Phase 1.
Standby adds a pair of passes. The action log reaches 20 bytes without
the effect and 24 with it. Both paths open query 2 for the drawing
player. Selecting End adds two bytes, giving 22 and 26 respectively.
Playback consumes the same record for each field setup.

The static tests cover 113 more pointers in 15 overlay 3 routines.
Twelve single-bit changes to commands, notifications and the list
insertion failed the shifted replay.

#### Field effect animation

The [display replay](../tools/check_effect_display.py) follows all 16
activations above, including playback. Notification 71 at 0x0214AC7C
resolves entry zero from argument 0x8000. Notification 34 at 0x0214A284
sets display state 6 and model state 5. The location passed to the
dispatcher and the selection stored at 0x022963F8 +0x8B8 can differ.
The next halfword holds the source without bit 14.

| Source side and slot | Argument | Selection | Source | Draw position |
| --- | --- | --- | --- | --- |
| 0, slot 0 | 0x4000 | 0x4000 | 0 | (62, 123) |
| 0, slot 4 | 0x4008 | 0x4008 | 8 | (194, 123) |
| 1, either slot | 0x4021 | 0x0017 | 0x21 | (128, 96) |

Run 0x02168820 and 0x0218D324, then draw through 0x021688DC.
The first update starts display state 16. With the first update
numbered zero, the renderer receives `Effect001` on ticks 13–72.
Side one also submits `ef_card1_2011` and `ef_card2_2011` on ticks
1–73. Each uses six banks from `duel2d/effect2d.pac`. The two paths
submit 60 and 206 draws respectively. Twelve palette transfers fade
entries 1–255 to white and back. The display releases its animation
buffers and restores the thinking background and chain graphics on
tick 74. Command 0x2D stays active for 77 busy polls before it can
finish and queue 0x10.

For the centered card, the last 16 colors of `card_frame48_kouka`
replace the last bank of [picture record](formats/cards.md#fixed-size-picture-records)
0xAB0. The game expands the low nibble first and adds the tile's
DFPL bank in the high nibble. The test compares all 4,096 bytes at
0x0641F000 and guards on both sides. The slot-local branch leaves
that range untouched.

The test supplies palette buffers and ROM data at `File_Load` and
`Card_LoadPicture64`. It intercepts uploads, palette queues and the
renderer at 0x0215F9B8. Five isolated bit changes in `shift-ov003`
failed checks for the dispatcher return, generic location, model
source, tile offset and palette offset. Summoning the card and the
final on-screen result remain open.

#### Effect chain selection

Run `python tools/check_transition.py build/eur build/eur/shift build/eur/shift-ov003`.
The [effect replay](../tools/check_draw_effect.py) follows commands
0x10 and 0x11 through the Thumb wrapper at 0x0219C99C and the ARM
dispatcher at 0x02148AA0. Both notifications return 1. Offsets below
are relative to the field at 0x022963F8 in the base link.

For each activation of The World, notification 51 at 0x02149C3C writes
one halfword at +0x8EC. Both players pass before notification 52 at
0x02149C64 writes the selection, source and selection copy in that order.
The test traces writes as well as values. Side zero in slot zero writes
zero over an existing zero.

| Side | Slot | Selection through both passes | Saved source | Selection after 52 |
| --- | --- | --- | --- | --- |
| 0 | 0 | 0x4000 | 0 | 0x4000 |
| 0 | 4 | 0x4008 | 8 | 0x4008 |
| 1 | 0 | 0x0017 | 1 | 0x4001 |
| 1 | 4 | 0x0017 | 9 | 0x4009 |

Side one's generic source at +0x8BA stays 0x21 through the responses.
After 52 this halfword holds the actual saved position. Both +0x8B8
and +0x8BC hold the position with bit 14 set.

A separate test invokes the wrapper with **two synthetic levels**.
The first entry leaves +0x90C at zero. The second writes 2 there and
at +0x96C, sets +0x910 to 16 and requests sound 0x199. Slot 11 on
side one becomes position 0x21. An out-of-order 52 updates the
selection but leaves the level alone. A matching 52 decrements it,
sets +0x910 to −16 and requests the same sound. With nine cards and
first index 2 on side zero, the visible hand index is 5. The visible
selection and source become 0x0156 and 0x0160.

Display state 6 requests mode 5 unless that mode is already active.
With the gate at duel state +0x14C clear, +0x150 receives 6. With
the gate set and mode 4 active, the call at 0x021466A0 enters
[`Display_LoadGraphics`](code_progress.md#ntbg-graphics-loading).
The test supplies `/Duel2D/num_font0_128.LZ5bg` at `File_Load` and
checks the 1,792 bytes at member +0xCC passed to `GXS_LoadOBJ` at
offset 0x8B80, the buffer release and both mode stores. The card
panel is inactive. Sound and transfer calls are intercepted.

The static test covers the four literals at 0x021466C4–0x021466D0.
In `shift` the field moves by 128 bytes and the graphics loader by
64. In `shift-ov003` the field moves by 64 bytes and the loader
stays put. Eight isolated one-bit changes in the latter layout
failed the replay, including the slot conversion, closing motion
and sub OBJ destination. A playable two-card chain remains open.

#### Field position lists

Run `python tools/check_transition.py build/eur build/eur/shift build/eur/shift-ov003`.
The [list replay](../tools/check_field_lists.py) runs after the
[duel file tables](#duel-file-tables) are registered. It sets up three
field records and submits one command at a time to 0x021C3C3C.
The Thumb wrapper at 0x0219C99C and ARM dispatcher at 0x02148AA0 run in
the linked image. All six notifications return 1.

| Command | Handler | Notification | Operation |
| --- | --- | --- | --- |
| 0x49 | 0x021C2580 | 42 | Read the position from the field record and append it once. |
| 0x45 | 0x021BF5E4 | 44 | Wait one step, then remove the supplied position. |
| 0x4A | 0x021C25DC | 45 | Save the record and write a position at the supplied index. |
| 0x4B | 0x021C2760 | 47 | Resolve the record again, wait for poll 24 and mark the indexed position. |

The calls at 0x02149780 and 0x02149804 enter the insert and remove
functions at 0x0216CE30 and 0x0216CF2C. Offsets below refer to the field
at 0x022963F8. The local list starts at +0x8C8. Adding 8, 13, 2 and 13
leaves three halfwords. Removing 13 swaps it with the last position,
leaving 8 and 2 active. A second removal leaves both intact. The counts
at +0x8DC and +0x8E0 agree and the cursor at +0x8E4 holds −1.

The indexed commands pass the index in the high halfword and the
position in the low halfword. With head 127 at 0x0229AA54, indices
2, 0 and 1 address slots 1, 127 and 0 of the 128-halfword ring at
0x0229AA58. Inserting index 2 first sets both counts to 3. Removing
indices 1, 0 and 2 decrements the active count, sets the cursor to
index plus one and marks bit 15 in the ring. The final removal clears
the marks within the saved extent and zeroes +0x8E0. The replay checks
all 256 bytes, including pre-set bits outside the extent. When position
13 disappears before removal, the low 14 bits of the word at
0x0229C33C + 8 × 13 supply the ID for the saved record at 0x0229945C.

Step 2 of 0x0225B160 emits 43. The test calls the wrapper directly for
46 because its producer remains unknown. Both dispatch to 0x02149798
and clear the active count while preserving the extent and cursor.

For both removal commands, side 1 and slot 4 give selection 9 even
when the list position is 13. The three halfwords at +0x8B8 become
0x4009, 9 and 0x4009. Display mode 7 at 0x021916C0 requests effect 22.
At 0x02164514 the effect initializer adds 27 to the variant number.
The loader at 0x02168254 reads six members of `duel2d/effect2d.pac`
for each variant. It retains NCER, NANR, NMCR, NMAR and 184 bytes of
work memory. The test checks the NCGR upload of 4,096 bytes at main
OBJ offset 0x15D80 and 32 NCLR bytes at palette offset 0x180. The
temporary upload buffers are released before the first draw.

The test calls 0x02168820, 0x0216D624 and 0x0218D324 in the order
seen at 0x02146034–0x02146074. It polls the command before each draw
at 0x021688DC. With one update per draw, sound 0x190 is requested at
counter 3. Poll 24 reports busy during the first 32 field updates.
The [NMAR duration](formats/multicell.md#nmar) controls the number
of submissions to 0x0215F9B8, independently of the field timer.

| Animation | Draws | Flag at view +0xCEC | Final update index |
| --- | ---: | --- | ---: |
| Effect027, notification 44 | 33 | Stays clear | 36 |
| Effect028, notification 47 | 33 | Set at 25 | 36 |
| Effect027, edited duration | 45 | Set at 45 | 48 |

Updates start at zero. For the original members the last draw at 32
invokes the callback at 0x0215F900. The replay verifies the five
releases, restoration of the thinking background and chain graphics,
and effect 22 clearing at 34. At 35 the view enters cleanup. At 36 it
clears the flag and leaves mode 7. The edited control changes only
the duration in memory. The original Effect027 finishes before its
threshold of 45 at this cadence.

Command 0x4B finishes when the view returns. Command 0x45 enters
step 3. The first list cases stop there to reuse the same card.
The [movement cases](#field-movement-and-command-waits) continue
through step 4 and the next command with fresh records.

The static check covers 70 literals, including the Thumb callback at
0x0225B284 whose target stays fixed when only overlay 3 data moves.
Changing each of the 26 new literals separately failed the static
check in `shift-ov003`. The replay rejected changes to both thresholds,
the two upload offsets, callback reset, command exit and both original
durations. File reads supply decoded PAC members. Allocations, GX
transfers, renderer submission and sound are intercepted. Pixel output
and the timing of a playable duel remain open.

#### Field movement and command waits

Run the [field replay](../tools/check_field_lists.py) as part of the transition tests.

```sh
python tools/check_transition.py build/eur build/eur/shift build/eur/shift-ov003 build/eur/shift-handoff
```

The replay restores overlay 3 BSS after file registration before each
case. Notification 29 places a display record, then a field update
completes placement. Command 0x49 adds the position to the list.
After the mode 7 animation, step 3 of 0x45 sends notification 26 at
0x021BF850 and requests sound 0x62. The command's destination argument
is zero in these cases. The game writes the 20-byte card record back
to slot zero on its side. The display has its own 40-byte records.

| Side and source slot | Position | Notification 26 arguments | Display destination relative to field | Final X, Y |
| --- | --- | --- | --- | --- |
| 0, 2 | 8 | 0x80008, 4, 0 | +0x000 | 62, 123 |
| 1, 4 | 13 | 0x8000D, 9, 1 | +0x1B8 | 194, 69 |
| 0, 0 | 2 | 0x80002, 0, 0x40 | +0x028 | 95, 123 |

With the high halfword set to 8, the dispatcher calls 0x0216AE4C.
The replay watches the writes in order. The source counter at +5
becomes 8 at 0x0216AB44. The copy at 0x0216ACAC propagates it to
the destination. The source becomes inactive at 0x0216AE08, then
0x0214F160 writes −1 to the destination counter. Step 4 ends the
command while poll 24 still returns 1 with the list timer at zero.
An indexed removal on the opposite side waits at step 1 on repeated
dispatch. One field update at 0x0216D624 clears the negative byte at
0x0214F198 and places the object at its final coordinates. Poll 24
returns zero, so 0x4B can send 47 and start a new 32-update timer.

Poll 24 enters 0x0216B344. It checks +0x898, +0x8E8 and +0x910 and
waits in state 4 at +0x954 while +0x958 is below 256. Polls 23, 26
and 28 skip these checks. All four reach the scan at 0x0216B39C.
Each side has seven hand entries and a hand delay, eleven field
slots and four pairs of records. The test isolates all 52 entries.
At 0x0214F138 an inactive
entry returns zero. An active entry with a nonzero word at +0x10
returns 1. Otherwise it returns the signed byte at +5.

Direct notification controls cover a pending selection that cancels
the transfer, a two-card swap (27) and an orientation change (28).
When the scan is clear, poll 26 checks for view 12 at 0x0214B9B0
and poll 28 checks for view 11 at 0x0214B984. The switch entries are
at 0x0214B590 and 0x0214B598. Pausing the view for nine field updates
separates the two waits. In either case poll 24 clears and only the
poll for the active view still returns 1.

**Movement with the view running.** Notification 26 with arguments
13, 9, 1 starts view 12 for card 0x1234. The replay updates the cache,
effects, field and view in the order of the calls at 0x0214602C–0x02146074.
The first call through 0x0218D324 reaches 0x02191C78. It keeps the source
at (−142, 1, −38), raises the destination from (143, 1, −38) to
(143, 3, −38) and clears the view mode. The same update decrements
the new countdown at view +0xC80 from 12 to 11.

| Update | Counter at record +5 | X at +6 | View mode | Countdown | Polls 24, 26, 28 |
| --- | --- | --- | --- | --- | --- |
| Before updates | 8 | 62 | 12 | 0 | 1, 1, 1 |
| 1 | 7 | 62 | 0 | 11 | 1, 1, 1 |
| 2–7 | 6 through 1 | 79, 96, 113, 130, 146, 162 | 0 | 10 through 5 | 1, 1, 1 |
| 8 | −1 | 178 | 0 | 4 | 1, 1, 1 |
| 9 | 0 | 194 | 0 | 3 | 0, 0, 0 |
| 10–11 | 0 | 194 | 0 | 2, 1 | 0, 0, 0 |
| 12–13 | 0 | 194 | 0 | 0 | 0, 0, 0 |

The same values hold with and without the draw calls at 0x02146118,
0x02146120 and 0x02146138. The [OAM checks](#tutorial-oam-transfers)
compare both 1,024-byte uploads and the reset buffers for all 13 draws.
Two fixed objects precede the moving card. Its X field is the record
coordinate minus 16. On update 8 the priority changes from 1 to 2
(attribute 2 goes from 0x3590 to 0x3990). The replay also checks a
512-byte clear at 0x0640EE00.

Separate controls set slot 11 at either endpoint. At 0x02191CB8 and
0x02191D10 this adds 29 to the corresponding height. These controls
leave the hand empty. The [hand replay](#hand-edits-and-input)
covers transfers into a populated hand separately.

**Turning a card.** Notification 28 with arguments 0xC004, 1, 0 sets
flag 2 for card 0x1DA5 using the linked card database reader and an
isolated profile byte. Once the field is still, three view updates
through 0x02191BA4 leave the stage at 1, 2 and 2. On the third update
the word at 0x022972D8 becomes 1, mode 11 clears and poll 28 returns
zero with 11 ticks left on the countdown.

**Stack depth.** With the individual card hidden at face step 4, the
paired record draw at 0x021524A8 submits one object for ten or more
cards. Attribute 2 is 0x69B0 for 10–19, 0x69B8 for 20–29 and 0x69C0
from 30 up. The replay checks both sides of slot 12 through 60 cards
and the positions for slots 10, 13, 14 and 15 at a count of 30.

The selection checks cover all 256 horizontal touch coordinates on
both sides with bit 11 at 0x0212606C +0x438 clear and set. Setting it
adds 24 before the 33-pixel column calculation. The three
[card readers](code_progress.md) apply the subindex at slot 9 for
offset 1 and discard it for offset 2. Separate copies of `shift`,
`shift-ov003` and `shift-handoff` rejected a one-bit change at each
of 35 pointers in these paths and 70 more in the view and drawing
paths. These are controlled CPU tests.
The appearance of the moving cards in a playable duel remains open.

#### Field card pictures

The [transition command above](#field-movement-and-command-waits)
also runs [the picture replay](../tools/check_card_pictures.py) in a
fresh ARM9 instance. It supplies PAC reads, heap storage and cache
maintenance calls. The linked code resolves the CID, decompresses
the [picture record](formats/cards.md#picture-records), writes the
profile flag and runs the GX CPU copies and both OAM managers.

Overlay 3 stores 50 CIDs at 0x02295148 and 50 ages at +0xC8.
0x0214EFC4 increments ages only for occupied slots. A request at
0x0214EF30 returns a byte offset in main OBJ memory.

| Request | Result |
| --- | --- |
| CID zero | Return 0xC800 without loading anything. |
| Hit | Clear only that age, even with an earlier hole. Leave bit 1 of the profile byte alone. |
| Miss with space | Take the first empty slot. The cold test uses slot 0 and the field draw uses slot 7 ahead of 30. |
| Full cache | Take the first maximum signed age. With ages 99 at 17 and 45, slot 17 wins. An age of 0x80000000 loses. |

On a miss, 0x0214ECF4 calls [`Card_LoadPicture24`](../src/main/card.c)
and `Display_LoadGraphics`. For CID 0x1DA5 the internal ID 0x8AB0
selects record 0xAB0. The loader sets bit 1 and sends 1,024 tile
bytes to the selected slot. The replay also loads record 1 and the
last record, 4,305. With no resident index it checks the separate
eight-byte read of the last offset pair and a subsequent hit.

For a separate sweep, invert `card_intid.bin` with
[`cids_by_index`](../tools/card_prop.py) and start with an empty
`CardPictures` cache. Call `lookup` for records 1 through 4,305 in
order, calling 0x0214EFC4 once after each lookup. For record `i` the
expected slot is `(i - 1) % 50`. All 4,305 transfers matched the
decompressed tiles with the index resident in the base link and
with `resident=False` in `shift-ov003`.

Passing −1 to 0x0214ECF4 runs setup. Four bytes at `gGameState`
+0xF2C select the backs at offsets 0xC800, 0xCC00, 0xD000 and 0xD400.
The test uses picture zero and `prot_01`, `prot_07` and `prot_20`.
It checks `common.5pl` at 0x1A00, picture zero's palette at 0x600
and 0x1E00 in bank F, and the 512-byte RAM copy through 0x022943E8.

Notification 29 with selection 0x4009 and position 13 places the
card face up on side 1, slot 4. After the field update, the draw at
0x0214F450 submits two sprites. Attribute 2 is 0xB5EC for the
indicators and 0x3838 for the card. In 128-byte units their tile
indices select 0x0640F600 and 0x06401C00 respectively. The replay
checks the indicator clear and four tile copies against a pixel
model using `icon_pal16` and `mini_num_obj` from the last two file
slots set at 0x021450F8. This first control uses CID 0x1DA5 with
an empty underlying duel record, so both numbers are zero.

Two more draws populate the duel record for CID 0x0FA7, internal
index 0xF5. The linked stat reader at 0x021B44B4 supplies ATK 3,000
and DEF 2,500. Selection 0x4009 draws the attack icon and 3000.
Selection 0xC009 rotates the card, switches the icon and draws 2500.
Both show level 8. The replay derives the expected values from
[`card_prop.bin`](formats/cards.md#edit-card-properties-in-csv) and
checks the displayed words, the seven tile copies and both sprites.
In all three cases the next draw after aging produces the same OAM
images without further tile or palette writes.

Each of 23 additional literal sites rejected a one-bit change in
`shift`, `shift-ov003` and `shift-handoff`. The replay rejected 13
instruction changes in both the base and `shift-ov003`, including
an exchange of ATK and DEF at 0x02150274. DMA timing and the visible
result during play remain open.

#### Hand edits and input

Run the [preview command](#hand-card-previews) below. Its
[hand checks](../tools/check_duel_hand.py) run edits on both sides
with side 0 as viewer, then replay cursor movement from both viewpoints.
They supply card IDs and the two backing tables before a refresh.
The test intercepts the HUD redraw at 0x02189500 to check all four
arguments. The BG0 marker writer runs against mapped memory.

| Path | Observed behavior |
| --- | --- |
| Place and remove at 0x0216A7E8 and 0x0216A8E0 | With five cards, placing the sixth record then deactivating it leaves the count at five in mode 0. Mode 10 calls the [C functions](code_progress.md#overlay-3-hand-records) from 0x0216A8B0 and 0x0216A94C, taking the count to six and back. |
| Move at 0x0216AA38 | Moving a card from zone 2 to zone 11 takes seven cards to eight, scrolls the first index to one and clears the field slot. Moving it back restores that slot and the window. Token 0xF3C leaves the field without entering the hand. |
| Append and remove | At eight cards the flag at field +0x970 + 4 × side is set. Both [mirrored arrow pairs](#duel-rotations-and-side-markers) appear. Returning to seven replaces all eight tiles with 0x706F. The test checks the exact BG0 write addresses, including repeated edits at the same count threshold. |
| Reveal at 0x02151F98 | Zero leaves the entire hand intact. One sets the flip counter to eight. With indices 27–33 visible, 0x02152084 writes 0xF8000000 and 3 into the first two mask words. When the hand delay drops from nine to eight it clears all four words and rebuilds the visible records. |

The window stores seven cards but the masks at +0x134 track absolute
indices. Appending clears the new bit. Deleting index 31 leaves the
low 31 bits in word zero and clears its top bit. Bit zero of word one
is discarded. Deleting index 32 instead preserves word zero. The test
seeds all four words and checks the resulting locations and CIDs.

The field dispatcher at 0x0216B450 and 0x02151920 agree on signed
coordinates. A centered row has 24 pixels between cards. A scrolled
row spans X 56–200 with the far side reversed. A selected center card
in a five-card row moves its neighbors four pixels outward. At X 112
and 144 a touch at Y 155 still selects it. At X 111 and 145 the
neighboring cards first accept the touch at Y 161. In mode 10 the
extra slot also accepts X 24 and 232 outside the regular row. After
the seventh visible slot, 0x02151BB4 returns −1 while 0x02151ED0
can still return the last absolute index.

With ten cards per player, 0x0216B614 tests the two hands and writes
the current halfword at field +0x8B8. A hit packs 0x4016, the side in
bit zero and the absolute index starting at bit six. The saved position
at +0x8BC stays unchanged. For windows starting at 0, 1 and 3 the
bottom row accepts X 44–211 and the top row accepts X 45–212 in
reverse order. In mode 10, touching X 24 or 232 selects index 10 and
moves the first index to 4. The seventh display slot is inactive.

When the window changes, 0x0216D24C refreshes the high halves of the
two masks at +0x8B0 and +0x8B4. A type 7 query callback supplies a different
set of legal indices per player. The game scans the acting player
first, visiting absolute indices in descending order. Each set bit
in the high half denotes a visible column. The callback never sees
index 10. Disabling controls preserves both words. With controls on
and the callback disabled, the high halves clear.

The replay feeds raw samples through `Touch_Update` and runs the field
update at 0x0216D624. Both [arrow pairs](#duel-rotations-and-side-markers)
include the far edge at X + 16 and Y + 16. Disabled arrows reject the
same points. Holding right on the bottom row or left on the top row
moves from index 6 through 7, 8, 9 and 0 on alternate updates. The
timer alternates between two and one. The pressed tiles 0x9195–0x9198
are written once and restored on release. The D-pad crosses the seam
in both directions. The test checks both cursor halfwords, each window,
the exact BG0 writes and one sound request for ID 73 per move.

In both the base and `shift-ov003` builds, five in-memory changes
broke the marker threshold, mask merge, horizontal flip, hand delay
and reveal counter checks. Eight more per build changed the first X
coordinate, row conversion, hit width, timer decrement, timer reload,
two mask refresh calls and the D-pad gate. Each failed independently.

#### Move the hand arrows

Change `MARKER_COLUMN` from 3 to 2 in
[duel_hand_markers.c](../src/ov003/duel_hand_markers.c). The left
arrow moves from X=24 to 16 and the right from X=216 to 224.
Each image is two tiles wide. The initial drawing, clearing, press,
release and [touch table](code_progress.md#overlay-3-hand-records)
all use the same inset. The seven card slots stay in place.

```sh
ninja mod
python tools/check_card_preview.py --marker-column 2 build/eur/mod
```

This runs the [hand checks](#hand-edits-and-input) on the linked ARM
code. Both rows must accept the new corners, reject points one pixel
outside and leave BG0 alone on repeated presses. The same command
with column 2 on the original ROM fails on the BG0 tile positions.

For a live check, temporarily replace
`gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);` with
`gDuelSetup.firstTurn = 0;` in
[story_duel.c](../src/main/story_duel.c) so the player goes first.
Keep the inset edit and run the following on Windows.

```sh
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --marker-column 2
```

The test creates an isolated English save with a non-regulation deck
of 40 copies of Graceful Charity. Draw the sixth card against Narumi
and activate the spell. With eight cards and two discards pending,
the test checks both arrow images and the opposing hand. A tap at
(236, 184), past the original right edge of 232, must move the cursor
away from the center. The test stops before discarding. Use column 3
and the player-first change alone for the original positions and a
tap at (228, 184). Restore both source values and run `ninja sha1 mod`.

#### Show arrows with six cards

Set `DUEL_HAND_MARKER_MIN` to 6 instead of 8 in
[duel_hand.h](../include/ov003/duel_hand.h). Leave `DUEL_HAND_VISIBLE`
at 7. That value also sizes the display array and controls scrolling.
The new threshold lets a player use the arrows before the hand fills
the screen.

[Append and removal](../src/ov003/duel_hand.c) use the card count
immediately. On each [field draw](#duel-rotations-and-side-markers),
the cursor must point to the same side in zone 11. Moving off the hand
clears its arrows. Mode 10 counts an extra slot during the draw, so five
cards reach the edited threshold there.

```sh
ninja mod
python tools/check_card_preview.py --marker-column 3 --marker-min 6 build/eur/mod
```

This runs both slot queries and the BG0 writes in ARM. It intercepts
the rotation and sprite passes, checks their order and requires a
second draw with unchanged flags to leave BG0 untouched. Use
`--marker-min 8 build/eur build/eur/shift-ov003` for the original rule.

For the live test, add the temporary [player-first change](#move-the-hand-arrows)
and keep the original three-tile inset.

```sh
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --marker-column 3 --marker-min 6
```

The arrows appear beside the six cards when the activation menu opens.
With the original threshold and `--marker-min 8`, both regions show
the background instead. After Graceful Charity draws three cards, both
builds show the arrows at the discard prompt and a tap moves the cursor.
Restore the threshold and turn order and run `ninja sha1 mod`.

#### Slow down hand scrolling

In [duel_hand_markers.c](../src/ov003/duel_hand_markers.c), set
`HAND_REPEAT_TICKS` to 30 instead of 2. Keep `MARKER_COLUMN` at 3.
For the Windows test, also use the temporary player-first assignment
in [the arrow placement example](#move-the-hand-arrows).

```sh
ninja mod
python tools/check_card_preview.py --marker-column 3 --hand-repeat 30 build/eur/mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --marker-column 3 --hand-repeat 30
```

The first touch still moves the cursor. Holding the arrow now advances
one card every 30 field updates. The original handler stores 2 at
0x0216DA30 and tests for exactly 2 at 0x0216DAA8 before playing sound
73 and saving the cursor. On the next held sample the C update uses
a negative count from −29 through −1 so it cannot collide with that
value. At zero the handler accepts another move. Lifting the stylus
during the wait leaves 1 for the release and zero on the next update.
The compiler rejects intervals below two.

At 30 updates the marker unit grows from 0x280 to 0x2B0 bytes.
The [mod linker](../tools/link_layout.py) leaves its previous span
reserved and places the four functions at the end of overlay 3 code.
All five incoming calls follow the move. The next original function
stays at 0x0217139C and the coordinate table moves to 0x02291F30
in this example.

The ARM check follows both rows through the wrap, including the saved
cursor, window, sound, BG0 writes and a D-pad reversal immediately
after release. In melonDS, hold the right arrow during Graceful Charity's
discard prompt. The highlight stays on X=152 before moving to 176.
It stays at 176 when released. The test uses a 0.2 second threshold
between observed moves to distinguish the two settings. Only the ARM
check measures the exact update count. For the control, use 2 in the
source and both commands with the same player-first setup. Restore
both files and run `ninja sha1 mod`.

#### Hand selection and playback

```sh
python tools/check_query_selection.py build/eur build/eur/shift-ov003
python tools/check_card_preview.py build/eur build/eur/shift-ov003
```

The [query test](../tools/check_query_selection.py) calls 0x0224BA14
to set type 7, selection −1, the acting side and the callback at
0x0229DE14 + 0xC. It supplies the ready and input flags separately.
All eight direct calls to the setter in overlay 3 use field callbacks.
The test passes those same functions to the setter with empty field
slots and ten hand entries per side.

| Call sites | Thumb callback | Accepted slots in the fixture | First automatic choice |
| --- | --- | --- | --- |
| 0x02217F00, 0x0224B2A0 | 0x0224BC14 | 5–9 | 7 |
| 0x0225906A | 0x02258FA8 | 0–4 | 2 |
| 0x0225C22A | 0x0225C1F0 | 1 and 8 with mask 0x102 | 1 |
| 0x022673F0, 0x02267C52, 0x0226882A, 0x02268DCC | 0x022656DC | 0–4 | 2 |

Each callback tests the sum of zone and index before checking the
slot. For zone 11 and a nonnegative hand index this exceeds every
accepted range. Both sides reject all ten indices at 0x0224BC40.
At 0x0225C1F0, bit 15 of the halfword at 0x0229DE54 + 0x22
selects a side. Bits 0–9 select slots. The second step at 0x0225C218
copies the chosen slot to +0x24 and clears the ready flag.
The type 7 hand cases use a test callback to supply a mask. The
[type 8 test](#choosing-a-spirit-monster) uses the game's own predicates.

Notification 4 goes through 0x0219C99C and 0x02148AA0. With game
mode zero, two paths lead out of 0x02149668.

* With bit 13 clear at 0x0212606C + 0x438, or with 3 at
  0x0229DC94 + 0xD4, 0x0224C3EC starts at side 0 regardless of the
  acting player.
  Each side visits zones 2, 3, 1, 4, 0, 7, 8, 6, 9, 5 and 12 in that
  order, always with index zero. A match stops the scan immediately.
  A callback accepting only hand cards leaves the query pending and
  the controls disabled. Zone 11 is absent from this scan.
* With bit 13 set and the state word zero, the dispatcher requests
  a type 37 notice, enables the controls, loads the cursor icon and
  refreshes both masks. The query test intercepts the notice and
  icon loader. The [Machina Cannon test](#paying-for-machina-cannon)
  runs both. For each side in the query test, starting with the acting
  player, the callback receives zones 0–10 and 12–14 followed by hand
  indices 9–3.
  Accepting 7 and 4 puts the cursor on 7 and sets columns 4 and 1.
  Zone 12 on the other side remains available.

The separate [hand test](../tools/check_duel_hand.py) starts with
controls enabled and scrolls to the window beginning at index 3.
It feeds raw touches to both rows from both viewpoints. The test
intercepts sound and primes the picture cache. The action writer,
reader and query handler run from the linked binaries.

When a coordinate repeats the last release, `Touch_Update` defers
each edge by one sample. The first sample without contact still
counts as held. It sets field +0x8C0 when the two cursors agree.
The next sample releases the card and clears that word. Moving
both coordinates allows a short tap to release with +0x8C0 still zero.

| Release | Result |
| --- | --- |
| Allowed card | 0x0216D3E8 checks bit `16 + index - first`. Even a short tap reaches 0x0217A2DC, disables input, clears both masks and requests sound 74. |
| Blocked card | The query stays open. With +0x8C0 set and a nonempty control list, 0x0217A224 requests sound 74, sets the delay to at least six and writes 4, 0, 2 at control +0x64. A short tap or an empty list leaves those fields alone. |
| Injected mismatch at +0x8BC | Releasing an allowed card skips the predicate and calls 0x0217A224 with argument zero. The middle feedback word becomes −1. |

Separate calls check the silent counterpart at 0x0217A184 and both
seven-slot resets. In mode 10, setting mask bit 11 makes the predicate
accept only the extra index 10. With that bit clear the normal column
test applies and query types 2–6 block selection.

On acceptance 0x0224C28C receives `(side, 11, index, 11)` and stores
`11 + index` at 0x0229DE18. The four recorded bytes preserve more
information. The first byte is 1 with the acting player in bit 7,
the second is 11 and the little-endian halfword is
`(index << 6) | (11 << 1) | side`. Rewinding the cursor and calling
0x0219E684 in mode 0 leaves the record pending. Mode 1 consumes all
four bytes for either player. Only the matching player reaches the
handler with the original arguments. Recording is suppressed during
playback and the test checks both adjacent bytes.

In the base and `shift-ov003` links the tests detected 16 independent
changes to release and playback instructions and 15 changes to
query setup, field callbacks, dispatch, scan order and cursor
initialization per link. The static checker caught changes at 19
literal sites in each of `shift`, `shift-ov003` and `shift-handoff`.

#### Change which card reveals both hands

In [duel_hand_visibility.c](../src/ov003/duel_hand_visibility.c), change
`BOTH_HANDS_REVEAL_CID` from Ceremonial Bell (0x1340) to Jurassic World
(0x1AA7). While that Field Spell is active, both hands are revealed.
This replaces the check for Ceremonial Bell. It does not change the
card text or the other reveal rules.

```sh
ninja sha1 shift-ov003
python tools/check_card_preview.py build/eur build/eur/shift-ov003 --hand-visibility bell
# Replace 0x1340 with 0x1AA7.
ninja mod
python tools/check_card_preview.py build/eur/mod --hand-visibility jurassic
# Restore 0x1340.
ninja sha1 mod
```

The three visibility checks grow from 332 to 336 bytes together.
The mod layout keeps their old span free and moves them to 0x0226C210,
0x0226C230 and 0x0226C2AC. This preserves the following code at
0x021B2684. All 26 calls to the three functions, including three
from overlay 5, reach the moved entries.

**In melonDS.** Use the [fixed deal](#confirm-the-first-spell-in-melonds)
with Narumi first, seed 44967, original decks and original rule order.
In both builds, set the Fossil Dig minimum to 16. Narumi has 15
targets and activates Jurassic World. Only change the reveal CID
between the two runs.

```sh
# Start with 0x1340 and the fixed story turn and seed.
python tools/ai_priority.py --minimum 0x20A0 16 --write
ninja mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --first-spell jurassic --jurassic-hand hidden
# Change BOTH_HANDS_REVEAL_CID to 0x1AA7.
ninja mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --first-spell jurassic --jurassic-hand revealed
# Restore 0x1340 and the story reads of offsets 0x12 and 0x16.
python tools/ai_priority.py --minimum 0x20A0 0 --write
ninja sha1 mod
```

After Narumi summons Jurrac Iguanon, the top row on the touch screen
changes from four card backs to four visible faces. Her deck still
has 34 cards. The player's five cards stay the same. The screen test
checks what the player can see. The ARM check covers both sides and
the cleanup after the effect ends.

**How the rule works.** The current state and the desired state are
separate. Bit 1 of the flags for slot 11 at player +0x120 reveals the
whole hand. This test precedes the index check. Otherwise only valid
indices with effect key 0x0FE0 or 0x1DB9 for that exact instance pass.
The tests distinguish instances 510 and 511 of the same card.

| Active card | Whose hand must stay open |
| --- | --- |
| Clear World | A player with a qualifying LIGHT monster and no active Clear Vice Dragon on their field |
| The Eye of Truth, Mind on Air or Thousand-Eyes Jellyfish | The opponent of the controller |
| Ceremonial Bell (Jurassic World in the edit) | Both players |
| Respect Play | The turn player |

The [update](../src/ov003/duel_hand_visibility_update.c) at 0x02247ECC
checks the turn player first and stops after queuing a command.
[Command 83](../src/ov003/duel_hand_visibility_queue.c) opens a hand
or closes it if no continuous effect keeps it open. It skips redundant
requests. Closing clears bit 1 but leaves bit 2 set. On the next pass,
[command 79](../src/ov003/duel_hand_shuffle.c) takes the low and high
halves of the duel seed. In the five-card test, seed 0x12345678 gives
order 0, 3, 1, 4, 2 and advances to 0xE0A1FCBC. The shuffle clears
bit 2. A further pass handles the other player.

#### Guess hidden hand types without reading cards

[duel_ai_hand_guess.c](../src/ov005/duel_ai_hand_guess.c) controls the
AI's Monster, Spell or Trap declaration for Ominous Fortunetelling
(0x1519) and Ordeal of a Traveler (0x153F). Set
`DUEL_AI_BLIND_HAND_GUESSES` to `TRUE` to estimate every hidden slot.
The default is `FALSE`.

* If [continuous effects](#change-which-card-reveals-both-hands) reveal
  the hand, both builds use the actual card at the requested index.
  Neither spends a random draw on the answer.
* Otherwise the original reads the first half of the hand, rounding
  up. Both rules estimate any remaining slots. A coin flip gives
  Monster on a hit. On a miss, another flip chooses Spell or Trap.
  The final draw samples the resulting category counts. Order within
  the hand can therefore affect the original guess.
* The switch changes only this prediction. Earlier processing for
  Ominous Fortunetelling can still read cards. The extra draws advance
  the shared duel random sequence and can affect later choices.

To force a particular call, set `DUEL_AI_HIDDEN_HAND_CALL` to 0 for
Monster, 1 for Spell or 2 for Trap. This takes precedence over blind
sampling and skips all draws in the hidden prediction. A continuous
reveal still takes priority. The default `(-1)` selects the sampler.

For a three-card hand of Skull Servant, Archfiend's Oath and The Eye
of Truth, both callers produce the following answers in ARM. The seed
is the state immediately before the request, independent of the story
shuffle. Changing the requested index alone leaves a hidden guess unchanged.

| Seed | Original hidden | Blind hidden | Revealed, indices 0 to 2 |
| ---: | --- | --- | --- |
| 0 | Spell | Trap | Monster, Spell, Trap |
| 1 | Monster | Spell | Monster, Spell, Trap |
| 6 | Trap | Monster | Monster, Spell, Trap |

```sh
python tools/check_hand_guess.py build/eur
# Enable DUEL_AI_BLIND_HAND_GUESSES.
ninja mod
python tools/check_hand_guess.py build/eur/mod --blind
```

To try Ordeal of a Traveler in melonDS, set the blind option to
`FALSE` and `DUEL_AI_HIDDEN_HAND_CALL` to 1.
Use the [shop deal](#choose-the-defender-for-an-ai-attack) with the
player first and shuffle seed 44967. Create a new disposable save.

```sh
ninja mod
python tools/check_hand_guess.py build/eur/mod --fixed 1 --save ../ordeal.sav
```

The synthetic deck contains 32 copies of Skull Servant followed by
eight of Ordeal of a Traveler. It bypasses normal deck limits. Use a
fresh copy for each run, with the same basename as the ROM in an
isolated folder. Choose Continue, then 5D's Story. At the shop counter,
choose the third option and accept Narumi's duel. Draw and set the
rightmost card. End the turn with five copies of Skull Servant in hand.
When Jurrac Dino attacks, accept the prompt, select the face-down
Trap and activate it. To compare, leave the same deal in place, restore `(-1)`,
rebuild with `ninja mod` and run the check without `--fixed 1` or `--save`.

In melonDS the original and blind samplers both called Monster in
this deal. Dino dealt 1700 damage, leaving 6300 LP. With the fixed
Spell call, Narumi guessed wrong. Dino left the field and the player
kept 8000 LP. Use the ARM cases above to distinguish the two samplers.

Restore `FALSE`, `(-1)` and both story reads, then run `ninja sha1 mod`.

#### Choose a hidden type for Ordeal alone

Set `DUEL_AI_ORDEAL_HIDDEN_CALL` in
[duel_ai_effect.h](../include/ov005/duel_ai_effect.h) to 1 for Spell.
Use 0 for Monster, 2 for Trap or the default `(-1)` to share the
[general rule](#guess-hidden-hand-types-without-reading-cards).
A continuous reveal still wins. The override skips the random draws
for this guess, which can change subsequent duel randomness.

```sh
ninja mod
python tools/check_hand_guess.py build/eur/mod --ordeal 1
```

With the three-card hand above and seed 6, Ordeal calls Spell
without sampling. Ominous still calls Trap and advances the seed.
With The Eye of Truth active, both return Trap for slot 2 without a
draw. These comparisons use linked Thumb code with prepared hands.

The call at 0x0238F528 belongs to a larger switch in overlay 5.
The literal at 0x0238F3F4 is 0x144A. Adding 0xF5 selects card
0x153F and the branch at 0x0238F1CA reaches 0x0238F522.
It passes the opposite side and the requested slot to
`DuelAI_GuessHandCardType`. The edit keeps that entry and sends
Ominous through `DuelAI_GuessOminousType` with the general rule.
Both entries use the same reveal and sampling code. The surrounding
switch at 0x0238F0FC still runs from the original object.

For the [shop duel above](#guess-hidden-hand-types-without-reading-cards),
keep `DUEL_AI_HIDDEN_HAND_CALL` at `(-1)`, use the same first turn
and seed and replace `--fixed 1` with `--ordeal 1` when creating a
fresh save. In melonDS, Dino left the field and the player kept
8000 LP. The original prediction in that deal left 6300 LP.
Restore `DUEL_AI_ORDEAL_HIDDEN_CALL` to `(-1)` and both story
reads, then run `ninja sha1 mod`.

#### Extend Pyramid Energy through the next turn

In [duel_stat_effects.c](../src/ov003/duel_stat_effects.c), set
`PYRAMID_ENERGY_EXTRA_TURNS` to 1. The default 0 removes the ATK
or DEF bonus at the end of the activation turn. With 1, the monster
keeps the bonus through the next turn if it stays on the field.
The setting accepts 0 through 15 and leaves the card text unchanged.

```sh
python tools/check_pyramid_energy.py build/eur
# Change PYRAMID_ENERGY_EXTRA_TURNS to 1.
ninja mod
python tools/check_pyramid_energy.py build/eur/mod --extra-turns 1
# Set PYRAMID_ENERGY_EXTRA_TURNS to 15.
# In duel_apply_slot_effect.c, set PYRAMID_ENERGY_BOOSTS to 2.
ninja mod
python tools/check_pyramid_energy.py build/eur/mod --extra-turns 15 --boosts 2
# Restore 0 extra turns and 1 boost.
ninja sha1 mod
```

Command 53 carries the countdown in the top four bits of its
second halfword. The effect byte becomes 0x12 for one extra turn.
At the first turn end, `Duel_ExpireTurnEffects` changes it to 0x02.
At the second, [node removal](../src/ov003/duel_effect_remove.c)
reconnects the list to its successor. Each application has its own node.

The ARM test places Dark Magician on the field in Main Phase and
adds a synthetic kind 3 DEF effect after the ATK bonus. At the first
Draw Phase after activation, expect 2700 / 2600 with one extra turn.
At the next, expect 2500 / 2600. With the combined edit, expect
2900 / 2600 for fifteen draws and 2500 / 2600 on the sixteenth.
The DEF control stays linked throughout. The test drives phase changes
in ARM and supplies the player's answers directly.

#### Watch Pyramid Energy expire in a replay

Use the [Garnet duel](#replay-a-direct-attack-with-pyramid-energy) to
compare expiration with the same cards, choices and damage. Keep
`PYRAMID_ENERGY_BOOSTS` at 1 and let DEF follow ATK. Only change
`PYRAMID_ENERGY_EXTRA_TURNS` in [duel_stat_effects.c](../src/ov003/duel_stat_effects.c).

```sh
ninja sha1
python tools/check_pyramid_replay.py build/eur --extra-turns 0
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur --pyramid-duration 0
# Set PYRAMID_ENERGY_EXTRA_TURNS to 1.
ninja mod
python tools/check_pyramid_replay.py build/eur/mod --extra-turns 1
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --pyramid-duration 1
# Restore PYRAMID_ENERGY_EXTRA_TURNS to 0.
ninja sha1 mod
```

Garnet attacks on turn 2. Player 0 ends the turn, player 1 passes and
discards to the hand limit, then player 0 surrenders in Main Phase 1
on turn 4. Each choice gives the same 66 recorded actions across the two
builds. Only the time of removal changes.

| Choice | Opposing LP after attack | Turn 3 draw, original | Turn 3 draw, edited | Turn 4 draw, both |
| --- | --- | --- | --- | --- |
| ATK | 5900 | 1900 / 0 | 2100 / 0 | 1900 / 0 |
| DEF | 6100 | 1900 / 0 | 1900 / 500 | 1900 / 0 |

The table shows current ATK / DEF. The ARM check reads both stats during
recording and playback. The English melonDS replay checks the ATK choice
on screen. It requires the turn number, Draw Phase label and Garnet's
ATK in one frame at each draw.

#### Time the ATK and DEF bonuses independently

In [duel_stat_effects.c](../src/ov003/duel_stat_effects.c),
`PYRAMID_ENERGY_DEF_EXTRA_TURNS` defaults to `PYRAMID_ENERGY_EXTRA_TURNS`.
Replace that alias with 1 and leave the general setting at 0 to extend
only the DEF choice. Both settings accept 0 through 15. The resolver
reads the stored choice (1 for ATK, 2 for DEF) when it builds command 53.
This leaves the choice menu, AI preference and card text unchanged.

```sh
ninja mod
python tools/check_pyramid_energy.py build/eur/mod --def-extra-turns 1
```

The [ARM test](testing.md) stages two separate applications on Dark
Magician during Main Phase. It supplies the answers directly. One activation
still grants only the selected stat. The ATK node expires first and the
DEF node becomes the head of the list.

| Point in the duel | ATK | DEF |
| --- | ---: | ---: |
| After both applications | 2700 | 2600 |
| First following Draw Phase | 2500 | 2600 |
| Second following Draw Phase | 2500 | 2100 |

For the reverse order, set the general duration to 15 and the DEF override
to 0. Set `PYRAMID_ENERGY_BOOSTS` to 2 in
[duel_apply_slot_effect.c](../src/ov003/duel_apply_slot_effect.c).
Run `ninja mod` and check with
`python tools/check_pyramid_energy.py build/eur/mod --extra-turns 15 --def-extra-turns 0 --boosts 2`.
Both DEF nodes expire at the first turn end. ATK stays at 2900 through
the fifteenth draw and returns to 2500 at the sixteenth.
Restore the alias, 0 extra turns and 1 boost, then run `ninja sha1 mod`.

#### Extend Alien Infiltrator's movement

In [duel_zone_move.h](../include/ov003/duel_zone_move.h), change
`ALIEN_MOVE_RANGE` from 1 to 2. This adds destinations two slots away
for Alien Infiltrator (0x1AF1). The destination must be available
on the same side. The [filter](../src/ov003/duel_zone_filter.c) lets
the card jump over an occupied slot. The [activation check](../src/ov003/duel_zone_check.c)
also accepts this move when both adjacent slots are occupied.

| Starting zone | Original choices | Extended choices |
| --- | --- | --- |
| 0 | 1 | 1, 2 |
| 2 | 1, 3 | 0, 1, 3, 4 |
| 4 | 3 | 2, 3 |

These examples assume all other monster zones are available.
Effect keys 0x1AEF and 0x1AF0 still use the original distance.

```sh
python tools/check_zone_move.py build/eur
# Set ALIEN_MOVE_RANGE to 2.
ninja mod
python tools/check_zone_move.py build/eur/mod --distance 2
# Restore 1.
ninja sha1 mod
```

[The selector](../src/ov003/duel_zone_select.c) installs the filter
for query 9. On confirmation it queues command 40 and saves the side
and zone. [The resolver](../src/ov003/duel_zone_move.c) rechecks
the source and destination availability before queuing command 60.
It trusts the supplied distance. The [ARM check](../tools/check_zone_move.py)
sets up an active query and checks the moved card and its instance.
The [marker callback](../src/ov003/duel_slot_marker.c) queues command
53 with key 0x0FB6. The marker follows the card to its new zone.
[The guard](../src/ov003/duel_slot_guard.c) prevents another activation
until turn cleanup removes it.

The [AI](../src/ov005/duel_ai_alien.c) looks for an available zone
with both opposing slots empty. It checks higher numbers first at
each distance. If the current column is already clear, it returns
no proposal. Otherwise the original callback proposes one step
toward its target, even when that step is occupied. At range 2 it
tries two steps when the target is at least that far away, then
one step. If neither step in that direction is available, it declines.

For example, place the card in zone 2 with allies in 1 and 3 and
an opposing monster in 2. Leave all other slots clear. The original
activation fails. Calling the AI separately yields zone 3. With the
edit, activation succeeds and the AI proposes zone 4. The ARM check
exercises the callbacks and dispatcher with prepared state. The
[fixed Narumi duel](#jump-over-gilasaurus-in-narumis-duel) tests the
local menu. A complete AI turn remains unverified.

With this edit alone, overlay 3 grows by 224 bytes. The activation
check moves to 0x0226C210 and the filter to 0x0226C284. Overlay 5
starts 224 bytes later and grows by 288 bytes. Its column search
and move proposal move together. The check verifies the shared
callers as well as the table entries.

#### Jump over Gilasaurus in Narumi's duel

Use a temporary fixed deal. In [story_duel.c](../src/main/story_duel.c)
replace the assignments that read the story record at offsets 0x12
and 0x16 with the following lines. Keep the 0x14 assignment between
them unchanged.

```c
gDuelSetup.firstTurn = 0;
gDuelSetup.unk_0B4 = Bytes_ReadLE16(record + 0x14);
gDuelSetup.shuffleSeed = 44967;
```

The [duel test](../tools/check_alien_duel.py) uses a disposable
English save with 20 copies each of Alien Infiltrator and Gilasaurus.
This synthetic deck bypasses normal copy limits. Leave Narumi's
deck unchanged. Run the same hand twice with the two settings in
[duel_zone_move.h](../include/ov003/duel_zone_move.h).

```sh
# Start with ALIEN_MOVE_RANGE 1 and the fixed deal.
ninja mod
python tools/check_alien_duel.py build/eur/mod --emulator /path/to/melonDS.exe
# Set ALIEN_MOVE_RANGE to 2. Keep the same deal.
ninja mod
python tools/check_alien_duel.py build/eur/mod --distance 2 --emulator /path/to/melonDS.exe
# Restore range 1 and the two reads from the story record.
ninja sha1 mod
```

Omit `--emulator` to run only the ARM controller. It deals the hand,
summons both cards and activates the effect without setting up a
query in memory. In melonDS, the test taps the rightmost monster
zone in both runs. Count zones from 0 on the left.

| Range | Destinations reported by the controller | Result in melonDS |
| --- | --- | --- |
| 1 | 1 | Tapping 4 leaves selection open. Tap 1 to move there. |
| 2 | 0, 1, 4 | Tapping 4 moves Alien over Gilasaurus. |

Alien starts in zone 2 with 800 ATK. Check that the center is empty
after the move and Gilasaurus still has 1400 ATK in zone 3. Neither
run ends the turn or tests the opponent's next decision.

#### Keep Pyramid Energy on a field move

Set `PYRAMID_ENERGY_KEEP_ON_MOVE` from 0 to 1 in
[duel_move_effects.c](../src/ov003/duel_move_effects.c). Command 60
copies a field slot. For a transfer from zones 0–4 to 5–10, it calls
`Duel_FilterMovedEffects` on the destination. The edit keeps type 2
Pyramid Energy records with value 1 or 2. It preserves their remaining
duration. A move between monster zones already skips this filter.

```sh
python tools/check_moved_effects.py build/eur
# Set PYRAMID_ENERGY_KEEP_ON_MOVE to 1.
ninja mod
python tools/check_moved_effects.py build/eur/mod --keep-pyramid
# Restore 0.
ninja sha1 mod
```

With the original boost counts and durations, a face-up Dark Magician
starts at 2500 ATK and 2100 DEF. Resolve one choice and move it out of
zone 2 and back on the same turn.

| Route | ATK choice on return | DEF choice on return |
| --- | ---: | ---: |
| Via zone 4, either build | 2700 | 2600 |
| Via zone 5 or 10, original | 2500 | 2100 |
| Via zone 5 or 10, edited | 2700 | 2600 |
| After turn cleanup, either build | 2500 | 2100 |

The [ARM check](../tools/check_moved_effects.py) builds the field,
calls the move producer at 0x021C5C04 and runs the dispatcher. It
also supplies zone 5 to Alien Infiltrator's effect callback. On return
to zone 2 the monster has 800 ATK originally and 1000 with the edit.
A stale instance or occupied destination prevents the move. These
are supplied choices. Alien Infiltrator's selector rejects zone 5
in both builds. A normal route across this boundary remains unverified.

The original filter checks the low nibble of the type and the source
key. For types below 6, five keys survive unconditionally. Key 0x0FB6
also survives on card 0x20C8. These numeric comparisons alone do
not establish which cards create the records. Other nodes go through
ordinary removal, which can leave a replacement.

The edited routine grows from 136 to 164 bytes. With this edit alone
it moves from 0x0219F480 to 0x0226C210. Overlay 3 grows by 160 bytes.
The original Thumb call at 0x021BD522 follows it. The call to
`Duel_RemoveEffectNode` and the relocated pool pointer were checked
against the linked symbols.

#### Double just one Pyramid Energy option

In [duel_apply_slot_effect.c](../src/ov003/duel_apply_slot_effect.c),
`PYRAMID_ENERGY_BOOSTS` sets the ATK count and
`PYRAMID_ENERGY_DEF_BOOSTS` defaults to that same count. Each accepts
1 or 2. To give +400 ATK or +500 DEF, set the first to 2 and the
second to 1. Leave both duration settings at zero.

```sh
ninja mod
python tools/check_pyramid_energy.py build/eur/mod --boosts 2 --def-boosts 1
python tools/check_pyramid_replay.py build/eur/mod --boosts 2 --def-boosts 1
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --pyramid-energy 2
```

With a single free effect record, the ATK choice skips the target
and DEF still applies once. With two free records, ATK uses both.
The card still emits a single command per eligible target.
[Removal by value](../src/ov003/duel_effect_filters.c) can remove
one or all ATK nodes while leaving DEF in the same list. The pool
scans skip slot links. The list filter by value has no kind check.

The [direct attack](#replay-a-direct-attack-with-pyramid-energy)
uses the same 44 recorded actions as the original for each choice.
Garnet deals 2300 damage with ATK and 1900 with DEF. The command
above follows the ATK choice. For DEF, [check the card panel](#check-garnets-def-in-a-replay).
The ATK-only edit moves `Duel_ApplySlotEffect` from 0x021BE044
to 0x0226C210 and grows it from 112 to 224 bytes. The Thumb call at
0x021C3E68 follows the new address. The original handler has no
other direct Thumb callers or aligned pointers in overlay 3.

For +200 ATK or +1000 DEF, use 1 and 2 instead and run the two
ARM checks with `--boosts 1 --def-boosts 2`. To restore the original,
set `PYRAMID_ENERGY_BOOSTS` to 1, restore the DEF macro to
`PYRAMID_ENERGY_BOOSTS` and run `ninja sha1 mod`.

#### Check Garnet's DEF in a replay

Leave `PYRAMID_ENERGY_BOOSTS` at 1. In
[duel_apply_slot_effect.c](../src/ov003/duel_apply_slot_effect.c),
change only `PYRAMID_ENERGY_DEF_BOOSTS` from `PYRAMID_ENERGY_BOOSTS` to 2.
Keep the original link in `build/eur`.

```sh
ninja mod
python tools/check_pyramid_energy.py build/eur/mod --boosts 1 --def-boosts 2
python tools/check_pyramid_replay.py build/eur/mod --boosts 1 --def-boosts 2
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur --pyramid-defense 1
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --pyramid-defense 2
```

Both replays select the second option from the same 44 recorded actions.
Just before Garnet attacks, the upper screen briefly shows the current
DEF above the printed 0. It reads 500 in the original and 1000 in the edit. Garnet stays
in attack position with 1900 ATK. The direct attack still deals 1900
damage and leaves 6100 LP in both runs. These are controls for ATK.
A battle against a defending monster would require a different replay.

Restore the DEF macro to `PYRAMID_ENERGY_BOOSTS` and run `ninja sha1 mod`.

#### Double the Pyramid Energy bonus

Set `PYRAMID_ENERGY_BOOSTS` to 2 in
[duel_apply_slot_effect.c](../src/ov003/duel_apply_slot_effect.c).
The original value is 1. Leave the DEF count at its default to change both options.
The producer still checks target protection and queues one command 53
per eligible slot. When that command runs, the handler checks for two
free records in the shared pool. If both fit, it applies the ordinary
effect twice before refreshing the field. Otherwise it skips that slot.
An earlier command may have used a record since target selection.

This guarantee applies separately to each slot. A full command queue
can still reject a target. The instance route, other cards and other
effect kinds keep the original behavior. The card text and the
constants in the stat evaluator stay unchanged.

[The selection callback](../src/ov003/duel_labeled_option.c)
announces a zero-based index with command 8 and stores the index
plus one on the effect source. With a face-up Dark Magician and
no other modifiers, the resulting current stats are as follows.

| AI answer | Stored value | Original ATK / DEF | Two applications |
| --- | ---: | ---: | ---: |
| 0 | 1 | 2700 / 2100 | 2900 / 2100 |
| 1 | 2 | 2500 / 2600 | 2500 / 3100 |

```sh
python tools/check_pyramid_energy.py build/eur
# Change PYRAMID_ENERGY_BOOSTS from 1 to 2.
ninja mod
python tools/check_pyramid_energy.py build/eur/mod --boosts 2
# Also enable DUEL_AI_PYRAMID_SECOND in duel_ai_preliminary.c.
ninja mod
python tools/check_pyramid_energy.py build/eur/mod --boosts 2 --pyramid-second
# Restore 1 and FALSE.
ninja sha1 mod
```

The ARM test stages the field and the AI context. The game builds
the two-option mask, runs the AI job and updates the actual stats.
The face-down monster and the opponent's monster stay at 2500 / 2100.
The combined edit [prefers DEF](#prefer-the-second-pyramid-energy-option)
in both test situations. The [duration test](#extend-pyramid-energy-through-the-next-turn)
covers turn cleanup. The capacity test stages the last of 256 command
entries and tests both one and two free nodes among indices 1 through
255. An instance command ahead of the bonus takes one of the two.
In that case the double bonus leaves the last node free.

#### Replay a direct attack with Pyramid Energy

To see how a [double bonus](#double-the-pyramid-energy-bonus) changes
damage, run the same duel on both links. Start with the original settings
in `src/ov003/duel_apply_slot_effect.c`. Each optional `--export` needs a
new directory.

```sh
ninja sha1
python tools/check_pyramid_replay.py build/eur --export ../pyramid-original
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur --pyramid-energy 1
# Set PYRAMID_ENERGY_BOOSTS to 2.
ninja mod
python tools/check_pyramid_replay.py build/eur/mod --boosts 2 --export ../pyramid-double
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --pyramid-energy 2
# Restore PYRAMID_ENERGY_BOOSTS to 1.
ninja sha1 mod
```

The test replaces the only 0x15A8 in a memory copy of
`rpg001_0_syoki.ydc` with Pyramid Energy (0x153D). It keeps the other
deck (`rtlr009.ydc`) intact. With seed 10, player 1 passes. On turn 2
player 0 summons Gem-Knight Garnet (0x22BD) to slot 2, activates the
spell from hand index 3 in slot 7, chooses a bonus and attacks directly.
Player 0 then surrenders. Read the opponent's LP after damage, before
the surrender sets the other counter to zero.

| Choice | Original ATK / DEF | Original LP left | Double ATK / DEF | Double LP left |
| --- | --- | --- | --- | --- |
| ATK | 2100 / 0 | 5900 | 2300 / 0 | 5700 |
| DEF | 1900 / 500 | 6100 | 1900 / 1000 | 6100 |

The exported `atk.bin` and `def.bin` are unpacked replay entries of
873 bytes each. All 44 actions match apart from the argument at 0x33F
following tag 8. The entries for a given choice are identical across
builds. The link determines the bonus at playback.

The [ARM test](testing.md) covers both choices during recording and
playback. The English melonDS check uses the ATK replay in an isolated
save. It checks the spell title, direct damage, remaining LP, victory
and return to the replay list. This route ends before turn cleanup.

#### Prefer the second Pyramid Energy option

Set `DUEL_AI_PYRAMID_SECOND` to `TRUE` in
[duel_ai_preliminary.c](../src/ov005/duel_ai_preliminary.c).
The AI now chooses index 1 for Pyramid Energy (0x153D) when the
mask is exactly 3. This changes the choice after the card is selected.
[Candidate order](#try-pyramid-energy-first-in-battle-simulations)
and the [general fallback](#choose-a-fallback-effect-option) have
separate settings.

```sh
python tools/check_hand_guess.py build/eur
# Set DUEL_AI_PYRAMID_SECOND to TRUE.
ninja mod
python tools/check_hand_guess.py build/eur/mod --pyramid-second
# Restore FALSE.
ninja sha1 mod
```

A matching saved option wins first if its bit is available, the
request flags allow reuse and the saved choice is enabled. Otherwise
the original multi-bit rule returns 1 when the defender matches
`source->side ^ source->targetSideXor` and the defended slot's
`unk_06` is nonzero. The meaning of this halfword is still open.

| ARM request | Original | Edited |
| --- | ---: | ---: |
| Mask 3, matching defender, zero field | 0 | 1 |
| Mask 3, matching defender, nonzero field | 1 | 1 |
| Mask 3, valid saved option 0 | 0 | 0 |
| Mask 1, only the first option | 0 | 0 |
| Mask 5, matching defender, nonzero field | 1 | 1 |

The last case preserves a quirk. For multiple bits the original
Pyramid Energy rule can return 1 even when bit 1 is clear. The test
stages these inputs in ARM and checks the index written to the
request. The [stat effect test](#double-the-pyramid-energy-bonus)
also observes mask 3 generated by the linked selection code.

#### Choose a fallback effect option

Set `DUEL_AI_DECLARATION_FALLBACK` in
[duel_ai_declaration.c](../src/ov005/duel_ai_declaration.c) to an
option index from 0 to 3. The original value 0 chooses the lowest
available option. With 1, the AI prefers the second option if bit 1
is set. If the preferred option is missing, the original order applies.
Bit 12 (0x1000) declines the fallback. Without that bit or any low
option bits, the original return value is zero.

```sh
python tools/check_hand_guess.py build/eur
# Change DUEL_AI_DECLARATION_FALLBACK from 0 to 1.
ninja mod
python tools/check_hand_guess.py build/eur/mod --fallback 1
# Restore the definition to 0.
ninja sha1 mod
```

With mask 3 and an empty field, Koitsu reaches the fallback after
the Union handler declines. The stored option changes from 0 to 1.
[DuelAI_RecordEffectOption](../src/ov005/duel_ai_effect_option.c)
writes the high byte of the current request at +0x0C. A negative
answer leaves the request intact.

Check which path the caller uses before editing a card. In the ARM
fixture, Pyramid Energy with mask 3 changes from 0 to 1 when called
through `DuelAI_ChooseDeclaration` directly. Through
`DuelAI_SelectEffectOption`, an earlier rule returns 0 in both builds.
A registered rule such as Poison of the Old Man can also choose an
option before bit 12 is tested. These examples stage the requests
in memory. They do not establish which masks a live duel will offer.

#### Use individual reveal marks for Ominous Fortunetelling

Set `DUEL_AI_OMINOUS_USE_MARKS` to `TRUE` in
[duel_ai_ominous.c](../src/ov005/duel_ai_ominous.c). The original
callback sends the opposing side and chosen index to the
[shared predictor](#guess-hidden-hand-types-without-reading-cards).
It ignores individual reveal marks.

With the edit, Ominous Fortunetelling checks the selected card's
nine-bit instance ID for a reveal effect (0x0FE0 or 0x1DB9). If the
type is allowed by the request, the AI declares it without drawing
a random number. This takes priority over a fixed hidden call or
blind sampling. A mark on another copy of the same card does not count.
The whole-hand flag by itself is not an individual mark. Continuous
reveals still work through the shared predictor. Ordeal of a Traveler
does not use this callback.

```sh
python tools/check_hand_guess.py build/eur
# Enable DUEL_AI_OMINOUS_USE_MARKS.
ninja mod
python tools/check_hand_guess.py build/eur/mod --ominous-marks
# Also enable DUEL_AI_BLIND_HAND_GUESSES in duel_ai_hand_guess.c.
ninja mod
python tools/check_hand_guess.py build/eur/mod --ominous-marks --blind
# Restore both switches to FALSE.
ninja sha1 mod
```

The ARM test stages two copies of The Eye of Truth with Archfiend's
Oath between them. Only the last copy has a mark. With seed 1 and
all three types available, the original calls Spell for either copy
and ends at seed 0x18BE873A. With only the Ominous edit, selecting
the first copy gives the same answer and seed. Selecting the last
gives Trap and leaves the seed at 1. Excluding Trap restores the
original prediction. The test stages these requests directly in ARM.

#### Keep an open hand revealed after Fengsheng Mirror

Set `FENGSHENG_MIRROR_KEEP_REVEALED` to 1 in
[duel_hand_request.c](../src/ov003/duel_hand_request.c) to leave an
already revealed opposing hand open after the discard. A hidden hand
still opens and closes. Mystical Refpanel still redirects the choice
to the acting player. This is a staged ARM test. It does not establish
how to reach the initial reveal in a normal duel.

```sh
ninja sha1 shift-ov003
python tools/check_card_preview.py build/eur build/eur/shift-ov003 --hand-requests stock
# Set FENGSHENG_MIRROR_KEEP_REVEALED to 1.
ninja mod
python tools/check_card_preview.py build/eur/mod --hand-requests keep-revealed
# Restore 0.
ninja sha1 mod
```

The test opens the hand with command 83 before entering the effect.
Bit 1 at player +0x120 is the reveal flag read at 0x021B2538. In
the original job 6, 0x021D25E4 skips the redundant opening command
but still queues the close, leaving flags 4. The edit clears bit 0
of the request argument only for Mirror (0x1509) on an open hand.
Job 6 then uses query value 29, skips both visibility calls and leaves
flags 6. The Spirit filter still reads the original source CID.
Notification 26 gains bit 14 in its source location. The other
argument bits and D.D. Designator's filter are unchanged.

This edit changes the timing of the close. In the staged test,
calling [the next visibility update](../src/ov003/duel_hand_visibility_update.c)
after the discard closes the hand and then schedules a shuffle.
A continuous effect already prevents the original close while active.
The original and edited jobs can therefore leave the same final flags.

The four request functions grow together from 88 to 128 bytes,
including alignment. The mod link moves them to 0x0226C210,
0x0226C224, 0x0226C264 and 0x0226C278 and reserves the old span.
The neighboring jobs stay in place.

#### Choosing a Spirit Monster

The [hand selection test](../tools/check_hand_selection.py) runs as
part of `check_card_preview.py`. The table entry at 0x02280764 pairs
Fengsheng Mirror (CID 0x1509) with the Thumb entry at 0x02214860.
Stage 128 in 0x0229AAFC + 0x70 examines the opponent's hand, or the
acting player's hand when 0x021D2D40 returns Mystical Refpanel
(0x12DA). The fixture supplies the latter CID at context +0x24 with
byte +0xF set to one. The other hand always has eligible cards.

An empty target returns 0. A two-card hand with no Spirit returns
100. With ten cards, 0x021B22F8 applies the predicate at 0x020230D4
to the CIDs. Maharaghi, Inaba White Rabbit and Hino-Kagu-Tsuchi
occupy indices 2, 4 and 7. The effect starts a job and returns 127.

| Target | Job at 0x0229DE14 + 0x74 | Predicate | Steps before polling |
| --- | --- | --- | --- |
| Opponent | 6 | 0x0225A238 | Message 244, command 83 with value 1, type 8 |
| Acting player | 7 | 0x0225A3F0 | Count matches, message 41, type 8 |

Job 7 calls 0x0219DA5C at 0x0225A59E. It visits both players in
order, starting at side 0, with zone 11 and ascending indices.
Both jobs install a Thumb pointer at 0x0229DE14 + 12 through
0x0224B9F0. Polling twice at 0x0219DAA4 sends notification 4 once
with arguments 8, 0x1509 and 0. The predicate returns 0x800 for each
eligible position. At window start 3 only indices 4 and 7 are
visible, giving mask 0x120000 on the target side.

A tap on index 5 leaves the query open. Releasing index 4 calls
0x0224C28C with the target side, 11, 4 and 11. The four-byte action
uses the same encoding as type 7. Type 8 stores the absolute index
at 0x0229DE14. The answer at 0x0229DD94 + 0x64 contains CID
0x14FE, instance `8 | side` and zone 11. The job saves index 4
at 0x0229DE94 + 6, then enqueues command 40 with the instance.
Job 6 also queues command 83 with value 0. Resuming the effect at
stage 127 passes the saved index to 0x021C6D58 and queues command 62.

In a second fixture, indices 2 and 4 both hold Inaba White Rabbit.
Swapping their packed entries makes the instance at index 4 equal
to `4 | side`. The same tap discards that copy and leaves the other
one in hand. Job 7 writes the index at result +6 and the instance
at +8 (0x0225A842 and 0x0225A854). Job 6 writes only the index,
leaves a sentinel at +8 untouched and reads the instance from the
hand when it queues command 40.

With no eligible Spirits, job 7 returns index 0xFFFF and instance
zero. At the answer step an absent answer or a zone other than 11
restarts Mirror and Helping Robo at step zero. CIDs 0x0DFA and
0x198D finish with 0xFFFF and zero under the same conditions.
These tests inject the answer state directly.

The harness supplies the continuation stage and acknowledges display,
sound and icon requests. The game builds the selection mask and runs
the command queue at 0x021C4028. Each command leaves the queue on the
first tick. The active copy stays busy until its handler finishes.

| Command | Handler | Ticks | Observed result |
| --- | --- | ---: | --- |
| 83 | 0x021C1C38 | 2 | Notification 20. Opening the other hand changes the flags at player +0x120 from 0 to 6. Closing it clears bit 1 and leaves 4. |
| 40 | 0x021BE63C | 3 | Notification 25 identifies zone 11 and index 4. Neither hand changes. |
| 62 | 0x021BC4B8 | 3 | On tick two, 0x021B2010 compacts the hand and 0x021B104C appends the chosen card to the graveyard. Notification 26 identifies the instance and both locations. |

For Mirror the final command argument is 1. The graveyard word
retains the original CID, side and instance bits and gains 0x80000.
The check compares both players' counts and the first ten words in
each zone on every tick, including the vacated slot.

The second tested call to 0x0219DA5C is at 0x0225D472. With a free
field and a source in slot zero, 0x0225E51C returns 4 when the cost
can be paid and 0 when it cannot. Both sides are tested with a valid
payment on the opposite side in every case. The test checks the
selected predicate and restoration of 64 bytes at 0x02298A28.

| Source | Required hand cards besides the source |
| --- | --- |
| Dark Grepher | One DARK monster of Level 5 or higher |
| Montage Dragon | Three monsters |
| Hardened Armed Dragon | One monster of Level 8 or higher |
| Quickdraw Synchron | One monster |
| Swap Frog | One WATER monster |
| Egotistical Ape, Machina Cannon | One monster of the source's Type |
| Power Giant | One monster of Level 4 or lower |

#### Paying for Machina Cannon

The [preview check](#hand-card-previews) starts the special summon at
0x02261444 with arguments `(1, 1, 0)` and the acting player's first hand
card. The hand also contains a non-Machine, one to three copies of
0x1145 and a Spell. The opposite hand always has three eligible
Machines. The update at 0x02268918 dispatches the last row of the
[cost table](dsd_fixes.md#overlay-3-hand-commands) at 0x0228F578.
It pairs CID 0x24DA with `DuelHandCost_Update` at 0x022625DC.

1. State 0 opens a type 8 hand query and reaches state 3. Only the
   acting player's copies of 0x1145 pass `DuelHandCost_SameRace`.
   The test acknowledges message 58 and calls the game's selection
   routine at 0x0224C28C for slot 2.
2. The job calls 0x021C6E74 to queue command 62 with final argument 0.
   The BL at 0x0226282E counts matches **before** the selected card
   leaves the hand. A count of one leads to state 4. Larger counts
   lead to state 5. The dispatcher moves the card to the graveyard
   without setting the 0x80000 bit seen with Mirror. Slot 2 now holds
   the next card, so successive payments move different instances.
3. State 5 calls 0x0219A980 for dialogue type 2, message 83. The game
   reads one localized string into `sCardTextBuffer`. The window uses
   three rows in Japanese and Korean and five in the other five
   languages. Korean uses the English button graphics. A selects Yes
   and B selects No. Only the selected button advances. The store at
   0x0215B0F4 writes the answer once, on update 16.
4. While the window is open, 0x0219AF00 returns 1. After it closes,
   the next poll records action 8 and clears the query. State 6 sends
   Yes back to state 2 and No to state 4. A second prompt retains the
   previous Yes until the next answer commits. State 4 returns 1 to
   0x02264DC0. The parent resets the step and local count at context
   0x02298A28 + 0x24 and +0x26 but keeps the total at +0x30.

For example, side 1 pays twice, declines a third payment and
summons in position 1. The record is 17 bytes.

| Bytes | Action |
| --- | --- |
| `81 0B 97 00 88 01` | Select hand slot 2 and accept another payment. |
| `81 0B 97 00 88 00` | Select the new occupant of slot 2 and decline another payment. |
| `88 01` | Move right and confirm position 1 with A. |
| `83 0B 21` | Automatically select monster slot 2. |

**Position.** The call at 0x02268CA8 reaches 0x0219AD50. With a local
controller it opens dialogue type 8, message 247. The window at
0x022952E4 holds `0x10000 | instance` at +8 and CID 0x24DA at +0x10.
It uses three rows in Japanese, Italian, Spanish and Korean and five
in English, German and French. Both buttons load
`dlg_btn_space_2011.LZ5bg` and send 0xC00 bytes to BG3 offset 0xBA40.
Their return values are 0 on the left and 1 on the right.

The initial cursor is on the left. B leaves the window open. Right
at `gDuelSetup` +0x54 alone leaves the cursor still. With Right also
at +0x56 the cursor moves and requests sound 73. A confirms either
choice. The window writes the result on update 16. The record cursor
advances by two bytes only when 0x0219AF00 consumes the answer.

**Monster zone.** Command 97 runs before the [field scan](#hand-selection-and-playback).
The example above clears bit 13 at 0x0212606C + 0x438 and the scan
chooses slot 2. With the bit set, the same type 7 query gives the
acting player mask 0x1F and the opponent zero. The initial cursor
points to slot 0. Query +0x60 holds the instance, which equals the
player number here because the source starts in hand slot 0.

**Placement notice.** At 0x021496CC notification 4 calls the dispatcher
again with arguments 54 and 37. Instance 0 passes message ID 326.
For instance 1, 0x021496A0 looks up the artwork CID and 0x021496B8
formats message 327 with the localized card name on the stack. The
window constructor backs up all 0x800 bytes of `sCardTextBuffer`,
compares the string with message 58 and restores the buffer before
layout. This path makes six localized reads including the comparison.
The ID path makes two. Neither notice has a button.

The [window test](../tools/check_response_window.py) checks the string,
the end pointer, the 26 × 18 BG2 map at 0x06001046 and nonempty glyph
data at 0x06002040 in the test display configuration. It compares
the BG3 border with the rows of `dialog_base_2011.LZ5bg`.

| Message | Four border rows, y = 57 | Six border rows, y = 49 |
| --- | --- | --- |
| 326 | English, German, Italian, Spanish, Korean | Japanese, French |
| 327 with Machina Cannon | Korean | Japanese, English, German, French, Italian, Spanish |

The border adds one row to the three or five rows at window +0x38.
At 0x02149708 the same poll enters the [icon loader](#draw-icon-and-deck-selection).
The test pauses there to switch file hooks and resumes with the same
stack and return address. It supplies the compressed selection cursor
from the PAC, using full and 256-byte streaming buffers on sides 0
and 1 respectively. The linked CPU transfer must write exactly 2,048
bytes at 0x06415D80 and preserve the 16 bytes on either side.

**Input and drawing.** The [placement test](../tools/check_hand_selection.py)
runs the window update at 0x02159F1C, field update at 0x0216D624,
window draw at 0x0215DA58 and field draw at 0x0216E444 in that order.
The outer countdown starts at eight and decreases before each update.
A tap in slot 4 during the delay leaves the cursor in slot 0 and the
query open. Opacity rises through 3, 6, 9, 12, 15 and 16. BG3 stays on
and BG2 appears at opacity 8 or higher. Both layers use the same vertical
offset. The type 37 notice leaves the field controls available.

- Touching (62, 69) in the opposing row moves the cursor without accepting
  the release. Touching `(63 + 33 * slot, 120)` in the local row lowers
  opacity by two on each update through release. A tap submits slot 0
  at opacity 12. A four-frame hold submits slots 1–4 at opacity 6 on
  release.
- Right in `gDuelSetup` +0x54 and +0x56 leaves the field cursor still.
  Setting bit 4 at +0x58 moves it one slot. Pressing A saves the location
  at field +0x8BE. Moving before releasing A cancels the press. Releasing
  over the saved slot submits it at opacity 16.

Both methods reach 0x0224C28C with `(side, slot, 0, 11)` and clear both
masks. The ready word at 0x0229DD94 + 0x58 is already 1 from the last
payment. The query type changes from 7 to 0 at 0x0224C310. On the next
window update 0x0215A820 requests closure. Each draw subtracts two
from the opacity until zero. The following update clears the window
and its type. The parent clears the ready word at 0x02268DEA.

**Placement sprites.** The [field check](../tools/check_summon_field.py)
supplies the last two sheets from the loop at 0x021450DC,
`mini_num_obj` and `icon_pal16`. The draw at 0x02146138 reserves the
two quarter turns and reaches 0x0216FB74. Its first call to 0x0217023C
selects hand markers, so the five monster zone bits produce no objects
in that pass. The hands draw in player order. The pointer and ring then
follow the cursor, including the reversed slots in the opposing row.
The ring centers are at x = 62 + 33 × screen column and y = 123 or 69.

The call at 0x02170834 selects the other zones. With the local mask
at 0x1F, the five objects have attributes `0x006B`, `0x802E + 33 * slot`
and `0x0ABB + 4 * frame`. Each 32 × 32 frame uses 512 bytes from
`cursor_sel_2011`. The test checks all 2,048 bytes in OBJ VRAM while
the mask is active. The counter at field +0x8A4 advances once per
field update. In this setup it starts placement at 1 + 10 × payments.

| Input | Marker frame for counter t |
| --- | --- |
| Idle or press in the opposing row | All five use `(t >> 1) & 3`. |
| Local touch or A held | The saved slot uses `t & 3`. The other four keep the slower rate. |
| A held while moving right | The pointer moves. The faster marker stays at the press origin until release cancels it. |
| Accepted release | All five markers disappear immediately. The pointer and ring remain during the fade. |

During the opening delay the touch location at field +0x8BC still
holds slot 0. With two payments, the tap in slot 4 on tick 26 draws
frame 2 in slot 0 and frame 1 in the other four. The key path uses
+0x8BE instead. Holding A for eight ticks exercises two fast cycles
and one slow cycle.

The graveyard count and picture draw last. Depending on the remaining
hand size, the main engine receives 21, 23 or 25 objects before
acceptance and five fewer afterwards. The sub engine receives none.
The test compares both 1,024-byte OAM uploads and both buffers after
reset, preserving attributes 1 and 2 of hidden objects for the next
draw. These checks cover sprite attributes and cursor tiles in Unicorn.
Screen composition during play remains open.

To check the rate test, change the load at 0x021703A4 in memory from
`[sp, #0x14]` to `[sp, #0x18]` before the first draw. This makes the
pressed marker use the idle frame. Both a touch and an A press in
slot 4 failed the submission check with one payment. Separate one-bit
changes to the first cursor byte and to attribute 2 in the first
object of each software buffer failed the tile and upload checks.
All five cases were rejected in the base, `shift-ov003` and
`shift-handoff` builds. Use the same offset from 0x0217023C in each
link.

**Placement records.** The final byte of action 3 is `(slot << 4) | side`.
Side 1 placing the card in slot 4 records `83 0B 41`. A four-byte
action 1 can also reach slot 2 on playback. For each player the test
compares seven pairs of manual records spanning all five slots, then
checks three automatic cases. A fresh instance replays each distinct input
stream with controller mode 4. It skips the prompts and must reproduce
the discards, action count, final cursor and field state.

For a separate sweep, run `HandSelection.cannon` with one available
Machine, one payment and language 5. Vary the player, position and
slot independently. Compare the default touch path with `buttons=True`
and pass the common record back as `playback` on a fresh instance.
All 20 combinations per link produced identical nine-byte records
with both input methods and replayed correctly in the base and
`shift-ov003` builds. Each build drew 928 manual placement frames.
Of these, 656 carried 21 objects and 272 carried 16, for 18,128
main engine objects in total.

| Command | Ticks | Observed result |
| --- | ---: | --- |
| 97 | 1 | Carries the chosen position. Notifications 68 and 9 precede the field selection result. |
| 44 | 51 | Takes the payment total from 0x02268F1E. The first dispatch moves the source to the field and stores the total at monster record +0x0C. ATK is still zero when the command ends. |
| 68 | 1 | Clears bit 21 at record +0x10. The summon finishes at step 23. |

The check calls 0x021B44B4 after command 44 and again after the
summon returns 0. The second call reaches 0x021B5A62 and multiplies
the counter by 800. One, two and three payments give 800, 1,600 and
2,400 ATK. Base ATK stays zero and both DEF values stay at 2,200.

**Card movement.** The [display check](../tools/check_summon_display.py)
runs notifications 26, 38 and 57 in the same machine as the hand commands.
After each move it compares both displayed hands with the logical records,
including the location, visibility and CID of each active slot. The high
half of notification 26's first argument after the opcode selects the
movement mode. The low half identifies the original instance.

| Command | Mode | Source | Destination | Field updates to idle |
| --- | ---: | --- | --- | ---: |
| 62 | 0 | Hand slot 2 | Next graveyard index | 9 |
| 44 | 2 | Hand slot 0 | Selected monster zone | 1 |

At 0x02148D3C a nonzero word at 0x02296DF8 + 0x84 takes precedence
over both modes. It removes the current selection and skips the transfer.
The word is zero in these tests. For each payment, view 12 starts with
CID 0x1145. The call at 0x02148E18 moves the display record and compacts
the hand. The test supplies the decoded `mini_num_bg.LZ5bg` at the first
number sheet pointer. It checks all four BG0 tiles at offset 0x4C40
against the 5 × 7 glyph for the new graveyard count at pixel (11, 6).

The test calls 0x0216D624 between movement polls of type 24. Counter 8
keeps the hand coordinates. Counters 7 through 1 interpolate toward
(223, 120), rounding signed offsets toward zero. Counter −1 still reports
busy. The next update places the card at its destination and clears the
counter. Mode 2 calls 0x0216AE4C at 0x02148E30. It requires an active
source, moves Cannon and sets the counter directly to −1. The final
coordinates are (62 + 33 × slot, 123), with angle index 0 or 24.

Commands 44 and 68 each send notification 38. Both refresh card info
slots 0, 8, 4 and 5 and reload `info_icons_3.LZ5bg` and
`info_icons_31.LZ5bg`. The test checks both releases, the writes to
sub OBJ offsets 0x200 and 0x380 and the shared palette at offset 0x1C0.
Notification 57 in command 44 sets Cannon's second flag and starts
effect 6 (variant 4) and view 1 (variant 1). Setting the word at
0x022952E4 + 0xAC to −1 on entry suppresses this path.

**Command waits.** During each payment and summon, the check now runs
the effect update, field update and view update between dispatches,
then draws the effect. This follows the order of the calls at
0x02146034, 0x0214604C, 0x02146074, 0x021460CC and 0x02146120.
The dispatcher at 0x021C4028 runs once per tick, with the fast path
at 0x021460BC disabled. Tick 0 is the dispatch that removes the command
from the queue. The active copy stays at step 1 on that tick and
step 2 from tick 1 through completion.

The check records both the argument at 0x0214B490 and the return
value at each call site. A nonzero result blocks progress.

| Command | Ticks | Polls in order | Result |
| --- | --- | --- | --- |
| 62 | 0 | 0 | Starts the command. |
| 62 | 1 | 0, 24 | Both return zero before the transfer. Notification 26 starts view 12. |
| 62 | 2–9 | 0 | Busy even though the view has cleared. The card is still moving. |
| 62 | 10 | 0, −1 | Both return zero. The dispatcher clears the active command. |
| 44 | 0 | 0, −1 | Both return zero. Notification 26 moves Cannon to the field. |
| 44 | 1 | 0 | Movement has finished. Notifications 38 and 57 start the icon load, effect 6 and view 1. |
| 44 | 2–49 | 0, 57 | Poll 0 passes. Poll 57 keeps the command busy through view stage 21. |
| 44 | 50 | 0, 57 | The view has cleared. Both polls return zero and the command ends. |

The three-tick discard under [Fengsheng Mirror](#choosing-a-spirit-monster)
acknowledges display requests immediately. With the display running,
the same handler at 0x021BC4B8 needs eleven ticks per payment.

**Extra dispatches.** At 0x021460AC a nonzero word at
`gGameState` +0xF54 enables four extra calls to 0x0219D470.
It also changes 0x0214B490 itself. To separate these effects,
set the word only for command 44 and run one or up to five dispatches
per update, stopping at the first idle return. Repeat with the word
clear, keeping the 43-frame asset. The base, `shift-ov003` and
`shift-handoff` builds agreed for both players and on playback.

| +0xF54 | Dispatches per update | First idle tick | View at that dispatch |
| --- | --- | ---: | --- |
| 0 | 1 or up to 5 | 50 | Cleared |
| 1 | 1 or up to 5 | 49 | Mode 1, stage 21 |

With the word clear, poll 57 tests the effect at 0x0214BA9C and
view 1 at 0x0214BAAC. With the word set, the path at 0x0214B4C4
checks the effect, field, word at 0x02296DF8 and window for every
query. Poll 0 blocks through tick 48. On tick 49 both polls pass
while view 1 is still active. The next view update clears it.
All four combinations gave the same 43 draws and 90 sprites.
This experiment forces the word in memory. Its use during play
remains open.

**Summon sprites.** The [animation check](../tools/check_summon_animation.py)
calls 0x0215F9F0 with the effect owner at 0x022956C4. The initializer
sets up a renderer and surface at +0xBC4 and +0xC5C. It reads
`duel_start_#1_2011` and `resultwin_#_a_2011` and writes two 512-byte
palettes to each of extended background slots 2 and 3. The static
check covers both manager and SDK pointers at 0x0215F930–0x0215F94C,
the two renderer callbacks and the two paths.

| Tick | Observation |
| --- | --- |
| 2 | View 1 enters stage 11. Effect 6 has advanced once. |
| 3 | 0x0218F1EC replaces effect 6 with effect 19. Stage 12 loads the six `Effect017` members from `duel2d/effect2d.pac`. The loader retains four banks and 644 work bytes, uploads 8,192 bytes at main OBJ offset 0x15D80 and 32 palette bytes at 0x180. |
| 4–46 | 0x0215F9B8 draws once per tick at (62 + 33 × slot, 123). Tick 46 releases the four banks and the work area after the final draw. |
| 47–48 | Submissions stop. The draw on 48 restores `thinking_bg` and `chain_anime_pal16` and clears the effect. |
| 49–50 | The view reaches stage 21 and then returns to idle. |

For each draw, the test decodes seven [child sequences](formats/multicell.md)
in reverse sequence order. It computes the sprite centers from the
forward transforms and the texture coordinates from the inverse scales
and rotations. A hardware division hook supplies the result register
for `FX_Inv`. The linked renderer submits 90 double-size affine objects
across the 43 frames. Each draw shares the main OAM buffer with the
[field pass](#field-and-effect-in-one-frame).

The following counts use the transferred 4bpp tiles and the checked
object transforms. Count each screen pixel once if any effect object
has a nonzero palette index there. Frame 0 is the draw on tick 4.

| Frame | Opaque pixels on the isolated effect layer |
| --- | ---: |
| 0 | 1,063 in slot 0, 1,066 in slots 1–3, 1,061 in slot 4 |
| 8 | 112 |
| 17 | 292 |
| 24 | 277 |
| 42 | 1,183 |

In a separate experiment, change only the duration of the sole NMAR
frame in memory before unpacking, then let the dispatcher run until
it returns zero. Keep the seven child tracks unchanged. With one
payment, both players reproduced the following timing with fresh
inputs and playback in the base, `shift-ov003` and `shift-handoff`
builds. Durations above 43 let the child sequences loop.

| NMAR duration | Last draw and release | First idle dispatch | Sprite count |
| ---: | ---: | ---: | ---: |
| 32 | 35 | 39 | 69 |
| 43 | 46 | 50 | 90 |
| 54 | 57 | 61 | 125 |

In those three builds, the unmodified test rejected fifteen faults
per build. These included changing individual poll arguments, skipping
the wait branch at 0x021C32BE, omitting translation or drawing,
corrupting tiles, palette, matrix or sprite attributes, skipping a
field rotation index store or a release and extending the duration without adjusting the check.
The static check rejected a one-bit change at each of the eight
renderer and palette references in `shift`, `shift-ov003` and
`shift-handoff`.

These are controlled CPU runs with file and heap buffers supplied
by the test. The payment and position windows still use controlled
fade endpoints and countdowns. The placement background and sound
calls are intercepted. The test does not composite other layers,
simulate blending or verify the final image in a live duel.
**Placement background.** The call at 0x0215A1F8 runs on the update
after the placement notice fades to zero opacity. To check it, run that update inside
[`check_background`](../tools/check_lesson.py) with `closing=False`
instead of installing the restore hook. The type 37 notice has no private
message copy to release. The routine requests `/duel2d/thinking_bg.LZ5bg`
and passes 32 palette bytes, 768 cells adjusted by 0xF280 and 22 tiles
to the SDK. It resets BG3 scroll to zero and changes the word at
0x04000050 from 0x10003F4C to 0x10000000. Both players passed in
Japanese, Spanish and Korean with two payments, position 1 and slot 3
in the base, `shift-ov003` and `shift-handoff` builds. Skipping the
call on that update removed all three transfers in each build. Skipping
it earlier also affects the position question.

Negative controls in the base and `shift-ov003` links include
skipping the calls at 0x022627F4 and 0x0226282E, the repeat prompt
at 0x02262852 and the action writer at 0x0219E9A8. Suppressing the
answer store fails on update 16. Zeroing the count at 0x02268F1E
changes command 44. Changing the immediate at 0x021B5A62 from 50
to 49 gives 1,568 instead of 1,600 ATK. The placement checks detect
skipped position and field prompts, suppression of the slot store at
0x0224C308 and changes to either choice in the replay. The static
checker rejects individual one-bit changes to 28 pointers in all 17
shift layouts, including the reference at 0x0215AE44 to 0x022972D4.

Eight further in-memory tests each skip one call in the base,
`shift-ov003` and `shift-handoff` builds. All 24 runs failed the
corresponding check.

| Call site | Missing operation |
| --- | --- |
| 0x021496CC | Nested placement notice |
| 0x02153F4C | Text buffer restoration |
| 0x02157688 | Text tilemap |
| 0x02149708 | Cursor load |
| 0x0216D218 | Cursor graphics dispatch |
| 0x0215A820 | Notice close request |
| 0x0216CC24 | Confirmation after releasing A |
| 0x0215E9B4 | Blend coefficients |

##### Field and effect in one frame

The [preview test](../tools/check_card_preview.py) runs 54 summons plus
[eight countdown cases](#summon-controls-and-countdown) per build. Each player's seven manual cases run with touch, buttons and
playback. Three automatic cases run with fresh input and playback.
On all 51 ticks of command 44 the [frame check](../tools/check_summon_controls.py)
enters the linked ARM caller at 0x02146104. It pauses at each return
to verify the callee, first argument, return address and stack pointer.
The caller keeps the field pointer in r7 across the middle three calls.

| Call site | Target | First argument |
| --- | --- | --- |
| 0x02146118 | Timer at 0x0216E41C | 0x022963F8 |
| 0x02146120 | Effect at 0x021688DC | 0x022956C4 |
| 0x02146128 | Idle dialogue at 0x0215DA58 | 0x022952E4 |
| 0x02146130 | BG0 controls at 0x0217B758 | 0x02296DF8 |
| 0x02146138 | [Field](../tools/check_summon_field.py) at 0x0216E444 | 0x022963F8 |

Addresses here refer to the base link. The normal path ends at
0x0214613C, before the phase draw. Before each summon the check also
sets the model state at `gOverlayState + 0x4C` to 1 and 2 in turn.
Both skip the entire group and reach 0x02146144. The test restores
the initial zero before the first tick.

The effect writes N objects directly into the main buffer. The field
then reserves rotations N and N + 1 at 0x0214F0C4. The test reads the
indices at 0x02295140 and checks each subsequent submission, both
1,024-byte uploads and both resets. The sub buffer contains the timer
sprites in 26 summons and stays empty in the other 28. Unused
attributes and matrix words survive reset.

| Tick | Field objects |
| --- | --- |
| 0 | Cannon still draws at the old hand coordinates. Its indicator has the destination zone's tile number. |
| 1–47 | The pointer and ring disappear. Hand, graveyard and monster indicators move down one priority. In defense the card references matrix N + 1. |
| 26–36 | The monster indicator disappears. Cannon's picture uses palette 15 and keeps its thumbnail slot. |
| 48–50 | The pointer and ring return. In defense the ring also rotates. |

Manual placement caches Cannon first. Automatic placement and playback
start with an empty thumbnail cache, so the two hands and graveyard
draw before Cannon takes slot 3. Repeated CIDs share one thumbnail.
The test compares file reads, allocations, the cache and graphics
writes, including both cursor colors. It rebuilds the hand indicators
and the level 8 monster's tiles from the two object sheets. The tiles
encode 0 ATK or 2,200 DEF here. The ATK bonus activates later.

With automatic placement the mask at field +0x8B0 + 4 × player still
contains the last Machine choices. For three Machines and one payment,
bits 18–20 remain set. The compacted hand has four cards. The loop
at 0x021705DC visits indices 3 and 2 in that order and skips index 4.
Playback leaves the mask clear. These are sprite submissions. The
automatic path does not load the placement cursor in this test.

A separate sweep used three Machines, one payment and language 4.
Vary the player, position and slot independently, using buttons in
odd slots and touch in even slots. Each of the 20 cases per build
produced 915 field objects and 90 effect objects. The field contributed
20 objects on four ticks, 18 on 36 ticks and 17 on eleven ticks.

To test the matrix index, call `HandSelection.cannon(1, 3, 1, 1, 1)`
on a fresh preview. Automatic placement picks slot 2. At tick 4 four
effect objects precede the field and the last object's attribute 1
is 0x8A70. Flip bit 11 in the main software buffer after the field
draw. This selects matrix 1 in place of matrix 5 and fails the upload
comparison. This case and eleven other one-bit changes failed their
respective checks in the base, `shift-ov003` and `shift-handoff`
builds. The other changes targeted the hand mask, cursor palette,
thumbnail ID and tiles, level tiles, an affine coefficient, a rotation
index, the sub buffer, the main reset, the flash palette and the ring.
Final composition and blending in a live duel remain open.

**Call targets.** The [shift check](../tools/check_shift.py) scans
16 ARM functions covering the frame, field, effect, controls and clock.
The original ranges in `DUEL_FRAME_RANGES` combine adjacent entries
from [symbols.txt](../config/eur/arm9/overlays/ov003/symbols.txt).
The scan decodes 284 BL and 77 immediate BLX instructions. Two calls
target ITCM, 98 target main and 261 stay in overlay 3. It follows
positive and negative PC-relative LDR offsets to 97 literal words
pointing into main RAM. Of these, 21 point into main and 76 into
overlay 3. This interpretation of address-like constants applies to
the inspected ranges only.

Each site must have the expected kind, target including any addend
and owner in [relocs.txt](../config/eur/arm9/overlays/ov003/relocs.txt).
For example, the word at 0x0217B508 is `gGameState + 0x1200`.
Omitting any one of the 458 entries from the in-memory table failed
the check, including calls whose source and target shift together.
All targets also passed the displacement checks in the 17 layouts.

**BG0 controls.** The draw replay isolates BG0 at 0x06031000 and
initializes the panel at 0x02296DF8 with 0x02179E8C. The idle dialogue
leaves graphics memory untouched. The test checks the seven panel
counters, records every halfword store during 0x0217B758 and compares
the resulting map. Two independent inputs affect the result.

* With the first panel word clear, the delay at 0x02296DE4 reaches
  ten on tick 9. Control 0 then writes 0x7082–0x7093 into the first
  three columns of rows 1–6. With the word set to 1, the delay stays
  at zero. On tick 0 the game writes 0x706F in columns 29–31 of rows
  3–5 before drawing control 3 over the first of those rows.
* Bit 13 at `gSaveProfile + 0x2438` selects the second pattern for
  [control 3](#tutorial-bg0-controls). With the bit set, tick 0 writes
  both patterns in sequence. Reading only the final map misses the first.

To separate the inputs, invert either, both or neither for the duration
of each control draw and restore them before the field pass. Fresh
automatic placement starts with the panel word set and bit 13 clear.
Manual placement and playback start with the opposite pair. For each
player the test distributes all eight combinations of the two inversions
and timer enable across the placement cases. Two more automatic cases
preserve both inputs, one with the timer enabled and one without.

An earlier experiment varied both inputs with the timer disabled.
Four cases covering both players, both positions and one to three payments ran
with fresh input and playback in the base, `shift-ov003` and
`shift-handoff` builds. All 96 runs preserved the field and effect
checks across 51 ticks. This experiment excludes the control input update.

**Timer highlight on the last draw.** The same 96 cases also ran
with [timer sprites](#duel-timer-sprites) enabled during 0x0216E41C.
The guard at 0x0228FA60 starts at 9 even though `gGameState + 0xB80`
starts at zero. Keep the guard and both queue flags live. For each
draw, set `gGameState + 0x38` to the tick and use the eight time
triples from [the timer check](../tools/check_lesson_oam.py) in a
cycle. Enable the timer, use mode 2 on ticks 12, 28 and 44 and mode 1
otherwise. Set 0x022956C4 + 0xCE8 to 3 when bit 1 of the tick is set
and to zero otherwise. Inject 1 at 0x022943F8 + 0x154 before each
timer draw and restore the changed fields before drawing the effect.

On ticks 0–49 the word at 0x0229A360 + 0x0C is 1. Both player queries
at 0x021BAD9C return early and the injected word keeps the left timer
highlighted. On tick 50 the queue has cleared. The first call to
0x0214B490 clears the word at 0x022943F8 + 0x154 at 0x0214B4A0,
so the left timer uses palette 2. With fresh input both player
queries poll 54 then 55. On playback the active player's mode is
4 at 0x0229911C + 4 × player. Its query polls only 54. In the first
automatic case on the base link, returning zero immediately from
the poll lost that write and left palette 3 in place of palette 2.
These cases supply time values for the draw only. The [countdown
cases](#summon-controls-and-countdown) run the clock update itself.

**Negative checks.** In emulated memory, replace one instruction at
a time with an ARM NOP. Skipping any of the five calls fails the
target check. Skipping the store at 0x0214B4A0 leaves the highlight
set on tick 50. For a manual placement with the timer enabled, skip
the store at 0x021789E4. The write of 0x70A9 to 0x0603107A disappears
even though 0x0217903C later writes 0x70AF there. The tick 0 write
trace detects the missing halfword. All seven changes failed their
respective checks on the base, `shift-ov003` and `shift-handoff` links.

##### Summon controls and countdown

The [frame test](../tools/check_summon_controls.py) starts with
the dispatch and draw at tick 0. On ticks 1–50 it executes the call at
0x02146054 to 0x0217A6F8 between the field and view updates. It checks
the owner at 0x02296DF8, return address, stack and graphics writes.
The test supplies the outer delay decrement, button snapshot and raw
touch samples. The linked `Touch_Update` handles contact and release.

With fresh input the saved cursor at panel +0x0C starts at 0x3E.
Playback starts at zero. In automatic placement with a fresh input,
tick 1 copies the field selection into the panel and sets the delay
to one. The call at 0x0217A9FC reaches 0x02179D18, which copies
`gTextGrayPalette` to 0x05000260 before the icon reload. The check
accounts for exactly those 32 extra bytes. Manual placement and
playback keep their cursors and skip the copy.

**Input.** The test leaves the layout bits clear. Control 5 occupies
X 232–255 and Y 0–21. In these cases the draw at 0x0217C5CC highlights
control 3 when the press is active or profile bit 13 is set. Only a
change in the highlight redraws its nine tiles after tick 0.

| Ticks | Input and expected result |
| --- | --- |
| 12–14 | Hold (240, 12) for two samples. Release toggles bit 13 at 0x0217AAC8. |
| 16–18 | Press SELECT and hold for one more tick. The edge at `gDuelSetup + 0x54` restores the option at 0x0217AB30. Holding and releasing leave it unchanged. |
| 20–22 | Press (232, 21), drag left to (229, 21) and release. The option stays unchanged. The automatic panel retains target 5 at +0x74 with +0x80 clear. The manual panel reports −1. |

**Clock.** Eight additional summons cross both players, fresh input
and playback with two clock setups. Start mode 1 with the display
enabled and both player counters at 10,800. The test enters the
call at 0x02145FDC to 0x02143268 before each of the 50 updates,
then checks the [timer objects](#duel-timer-sprites) on all 51 draws.
The busy command queue blocks both players' queries during each update.
Both counters stay at 10,800. On the final draw the queue is already
idle, so the player queries reach the notification polls.

The overall limit at `gGameState + 0xBB8` loses one plus the word at
+0x2C per update. Automatic placement starts at the [mode 1 limit](formats/rpg_ws.md#deck-selection-in-0xa81)
of 144,000 and ends at 143,950. Manual placement starts at 43 and
uses a step of two. It reaches one at tick 21 and stays there. The
word at 0x0229DC94 + 0xC4 is zero. A [separate replay](#overall-duel-clock-expiry)
checks the expiry path when initialization leaves 0xFFFF there.
The full frame loop and the final screen in play remain open.

**Negative checks.** In emulated memory, independently skip the
control call, cursor store, delay store, palette copy, either toggle
or the drag comparison branch. Also read held buttons instead of edges
or drop the active press from the highlight. For the clock, skip the
call, force a step of one, skip the decrement store or skip the clamp.
All 13 changes failed checks on the base, `shift-ov003` and
`shift-handoff` links.

#### Overall duel clock expiry

```sh
python tools/check_duel_expiry.py build/eur build/eur/shift-ov003
```

The [replay](../tools/check_duel_expiry.py) starts in the ARM setup
branch at 0x021453C8 and stops at 0x021455D4. It supplies the mode,
player fields and empty deck buffers. It intercepts the six display
notifications at 0x0219C99C and checks the two initial life totals of
8,000 and the arguments of the other four notifications. The game writes
the opening queue. Command 1 precedes two draws of five cards, one
for each side, with the turn player first. Each row runs for both
players. In modes 3 and 4 the test assigns the first turn to the
other player.

| Mode at `gGameState + 0xB80` | Input | Thumb entry | Commands after both draws | Guard |
| --- | --- | --- | --- | --- |
| 1 | +0xBBC clear | 0x0219B1AC | None | 0xFFFF |
| 1 | +0xBBC set | 0x0219B21C | None | 0xFFFF |
| 2 | Player byte clear | 0x0219B1BC | 9 | 0 |
| 2 | Player byte set | 0x0219B2D8 | 0x43, 0x8043, 0x13, 9 | 0 |
| 3 and 4 | +0xBBC clear | 0x0219B2C4 | 0x43, 0x8043, 0x13 | 0xFFFF |
| 3 and 4 | +0xBBC set | 0x0219B33C | 0x43, 0x8043, 0x13 | 0xFFFF |

The player byte is at `gDuelSetup + 0x2D0 + side`. Command 9 carries
the turn player in bit 15. The two 0x43 commands and 0x13 reference
CID 0x0D48. The word at 0x0229DC94 + 0xC4 is also 0x0229DD14 + 0x44.
The store at 0x0219B0C8 sets it to 0xFFFF. Both mode 2 paths clear
it after the shared setup.

**Clock updates.** Enable the clock with one tick left and call from
0x02145FDC twice per setup. The opening queue blocks both player
queries. At 0x02143474 a positive overall limit loses the frame step.
A result of one or less is clamped to one. The game then takes the
following steps.

1. For a guard of exactly 0x0000FFFF, call 0x0219EFCC. It adds one
   to the value read at 0x02298E58 + 0x38 if 0x0229DD14 + 0x64 is
   nonzero and the word at 0x0229911C indexed by the player at
   0x0229DD14 + 0x38 equals 2. A positive sum stops the request.
2. When 0x0219EFCC returns zero, raise the signed counter at
   0x022943F8 + 0x124 to at least one and call 0x0219CEE0.
3. That call checks the word at 0x02298E58, the same guard and the
   request flag at 0x0229DD14 + 0x3C. If the guard still equals
   0xFFFF and the other two words are zero, 0x0219CF00 writes one
   to the flag. The second update reaches the helper but leaves
   the flag alone.

The 16 setups and 52 updates include a disabled clock, nonpositive
limits, a two-tick step, a guard of 0x1FFFF, both player indices and
independent blockers. The test watches the calls and stores, including
the intermediate decrement before the clamp. The [opening replay](#opening-draw-and-clock-request)
continues from the flag to the display notification in mode 1.

**Relocations and negative tests.** The ten Thumb functions add 38
calls and 26 distinct RAM literals to the [shift check](../tools/check_shift.py).
Removing each record separately failed all 64 checks. On the base,
`shift-ov003` and `shift-handoff` links the replay rejected ten changes
in memory per link. They skipped either guard store, bypassed the
guard comparison, skipped either Thumb call or the counter store,
changed the player mode or sum input, reversed the flag test or
suppressed the final flag store.

#### Opening draw and clock request

```sh
python tools/check_duel_opening.py build/eur build/eur/shift-ov003
```

For a mode 0 deal from the opponent menu, [replace one card in a download](formats/save.md#change-one-card-for-the-duel-only).
That check carries the menu's setup into overlay 3 and compares the two
opening hands before and after the edit. When the opponent starts,
it also checks the first order from overlay 5 and the card that reaches
the field. Seed 82 isolates the [target minimum](#change-the-target-minimum)
on the same six-card hand with 18 eligible targets.
[Change priority for download 189](formats/save.md#give-one-downloaded-opponent-an-extra-priority-card)
to select Stauriko instead of Ptera from those targets.

The [opening replay](../tools/check_duel_opening.py) supplies two
40-card decks from [deck.pac](formats/cards.md), `rpg001_0_syoki.ydc`
and `wcs053_sinparadox.ydc`, and the card property and ID tables
from `bin2.pac`. It runs the mode 1 setup for both local sides,
both first turns and seeds 0 and 0x12345678. The test checks the
post-shuffle seed and every hand and deck slot used by these draws
after each update. It models one initial random step, then 40 swaps
per player, starting with the turn player. For each remaining length
`n` the index is `(random15 * n) >> 15`, including the step at n = 1.

The ARM block at 0x021460A8–0x021460D4 calls 0x0219D470 once per
pass, or five times with `gGameState + 0xF54` set. That update runs
the command dispatcher at 0x021C4028. The replay compares a disabled
clock with a request raised by two [clock updates](#overall-duel-clock-expiry).
It checks both speeds for the pending request.

| Update, counting from 1 | Pending request |
| --- | --- |
| 1–23 | Notification 1 and ten draws (notification 26), five for each player. No read of 0x0229DD50. |
| 24 | 0x0219D3E8 reads one at 0x0229DD14 + 0x3C. With the guard still 0xFFFF, 0x0219D3F0 copies +0x40 to +0x44 and queues command 9 with three zero arguments. |
| 25 | The handler at 0x021C18B4 repeats the guard store at 0x021C18DC and issues notification `(65, 0, 396, 0)`. |
| 26–30 | Commands 2 and 10 carry the first turn in bit 15. Notifications 5 and 38 follow. The flag stays set but the guard prevents another request. |

Command 9 here uses the local side at setup +4 in bit 15, even
when the other player goes first. The replay checks the normal
replacement value of zero and injects two in selected fast cases
to distinguish a copy from a clear. With the clock disabled the
reads at updates 24, 25, 26 and 28 all return zero. The game skips
command 9 and reaches the same stage in 28 updates.

**Empty deck controls.** With either deck absent the update returns
one after 20 calls. With both absent it takes ten. Command 5 reports
1 if the local side wins, 2 if the other wins and 3 if both draws
fail. At 0x021C0FBA the command writes reason 2 to 0x02299414 + 0x34.
The final update writes the result at +0x30 and repeats the reason
store. The request remains unread in all six cases.

**Coverage.** Each of 19 links runs 24 deals and six controls, or
804 updates. The [shift check](../tools/check_shift.py) also requires
the pointers at 0x0226D2B4 and 0x0226D2BC. The new instruction ranges
use 41 Thumb BL calls (five to main), six BLX calls to ARM and 39
distinct RAM literals. Removing each record in turn failed all 86
checks. The replay rejected 13 changes in memory on each of the base,
`shift-ov003` and `shift-handoff` links, including either missing
guard store and either missing reason store. The opening replay intercepts
notifications at 0x0219C99C. The [timeout replay](#duel-timeout-notices)
keeps the display path for notification 65.

#### Duel timeout notices

```sh
python tools/check_duel_timeout.py build/eur build/eur/shift-ov003
```

The [timeout replay](../tools/check_duel_timeout.py) continues the
mode 1 opening after ten draws. The local side and first player
differ. The wrapper at 0x0219C99C forwards `(65, 0, 396, 0)` to
0x02148AA0. At 0x0214B204 the dispatcher clears the positive limit
at `gGameState + 0xBB8` only for subcode zero. It opens window type
1 at 0x022952E4 with the third argument as the dialogue ID and
0xFFFFFFFF as the last argument.

The constructor at 0x02153E70 reads the localized index and text from
`bin2.pac`. It sets the timer at window +0x64 to 240 for IDs 396–399.
The direct controls for 397–399 supply notification 65 with subcodes
1–3 and a live limit of seven. Each leaves that limit intact.

| Dialogue | Meaning | Border rows in J, E, G, F, I, S, K order |
| --- | --- | --- |
| 396 | Time expired, extra turns pending | 7, 6, 7, 9, 7, 7, 4 |
| 397 | Extra turns begin | 9, 9, 12, 10, 9, 10, 4 |
| 398 | Sudden death begins | 7, 9, 10, 9, 9, 10, 4 |
| 399 | Extra duel begins | 9, 9, 12, 10, 9, 10, 4 |

The test checks the border from `dialog_base_2011.LZ5bg`, all 468
BG2 map entries and 29,952 bytes of 8bpp text at 0x06002040. It
paints the [FW glyphs](formats/fw_font.md) independently, using
the observed line breaks, the Latin width table and six pixels per
space. Three outline passes use intensity 1 wherever the source
reaches 4, covering three adjacent columns. The foreground starts
one pixel to the right and down. Escapes `@0`, `@2` and `@3` choose
banks 15, 13 and 12. The four Korean entries start with a zero byte.
The linked code draws the frame and leaves the text blank.

**Waiting and cleanup.** For ID 396 the test runs the delay, window
update, command and draw blocks in frame order. The first draw occurs
on the notification frame. Opacity grows by three up to 16. At nine
the window loads `btn_cur_2011.LZ5bg` but submits no cursor sprite.
The countdown at 0x0215B540 pauses on touch contact. Three A presses
do not dismiss the notice. The last decrement requests closure,
disables the controls and raises the UI delay to eight. Opacity falls
by two on each draw. The update after the transparent frame restores
`thinking_bg.LZ5bg` and clears the active flag.

Each poll from 0x021C190E runs the check at 0x0214B6A4. Command 2
enters the queue on poll 248, or 251 with three contact samples.
The test continues through command 10 and notifications 5 and 38.
With the five-update flag set, the constructor returns at 0x02154024.
The limit still clears and the first poll releases command 9.

**Track selection.** The opening setup at 0x021456F4 and the timeout
at 0x0214B21C both call 0x02142444. With equal LP in mode 1, the opening uses
the supplied track at `gGameState + 0xBCC`. Clearing the guard selects
18. The dispatcher calls 0x02034DF4 even if 18 was already selected.
Only a change adds calls to 0x02035474 for the old and new tracks.
See [selection thresholds](code_progress.md#duel-track-selection).

**Mode 1 checks.** The [shift check](../tools/check_shift.py) requires 24 ARM
BL calls, ten ARM BLX calls, one Thumb BLX call and 19 RAM literals
in the added ranges. Removing any one record failed the check.
Sixteen mutations per link failed on the base, `shift-ov003` and
`shift-handoff`, including a premature poll return, a wrong tile byte
and omitted timer, control, track and restore operations. Invalidate
translated blocks before testing changes to instructions already run.

**Extra duel from setup.** Both mode 2 paths in the [opening queue](#overall-duel-clock-expiry)
put command 9, subcode 3, after the draw requests. The test varies
the local side and first player independently. The turn player
occupies bit 15 of command 9. The byte indexed by the local side
selects the path.

| Player byte | Setup call | After the ten draws | Update that sends `(65, 3, 399, 0)` |
| --- | --- | --- | --- |
| Clear | 0x021454E0 to 0x0219B1BC | Command 9 | 25 |
| Set | 0x021454D8 to 0x0219B2D8 | 0x43, 0x8043, 0x13, then 9 | 29 |

Each 0x43 takes one update and sends notifications 29 and 38.
The arguments to 29 are `(0x4014, 0x0D48, 90)` and
`(0x4015, 0x0D48, 107)`. Command 0x13 takes two updates, sending 7
then 38. Both routes keep LP at 8,000 each. The two clock updates
leave the limit at one and the request flag and guard at zero.
During dispatch the game neither reads that flag nor writes the
guard. Both the setup and the window select track 18 with track 5
configured. Without touch input, poll 248 releases the window.
The replay follows commands 2 and 10 through notifications 5 and 38.

**Extra turns and sudden death.** For 397 the replay supplies action
16 to 0x0219E59C. It records a single byte, 0x10 or 0x90 depending on
the side. The test rewinds the cursor at 0x020B9904 and sets
0x02299114 + 8 to four for playback. The reader at 0x0219E684 leaves
the byte pending for the opposite side or mode 1. With the same
side and mode 16 it consumes the byte once and queues command 9,
subcode 1. For 398 the test supplies subcode 2 directly to the
command writer at 0x021C3BC8.

In both cases 0x021C4028 dispatches the command and leaves it waiting
for the window. The limit stays at seven. For 397 the handler at
0x021C18B4 copies the word at 0x0229DD14 + 0x40 minus one into the
guard at +0x44. Inputs zero and seven give 0xFFFFFFFF and six. No
second record appears. Track 18 plays. For 398 the guard stays at
0xFFFF and the game requests the configured track, 5.

The [first turn check](#first-replay-actions-and-the-end-of-the-log)
reaches mode 16 at 0x02256842. The other four direct calls pass
modes 1, 8, 9 and 14. The same turn handler issues subcodes 1 and
2 under different counter conditions.

**Coverage.** Each link retains the 28 original draws, 1,745 polls
for 396, two fast deals and 212 track checks. The command paths add
14 draws for 397–398 and 14 complete waits for 399 in seven languages.
That makes 56 draws and 5,217 polls per link. The [shift check](../tools/check_shift.py)
covers the earlier 54 sites and 48 more across action recording,
playback and dispatch. The latter comprise 16 Thumb BL calls, 21
Thumb BLX calls and 11 RAM literals, skipping five jump tables.
Removing each new record separately failed the check. Eight more
mutations per link failed on the same three builds, including changes
to the action length, side, subcodes and guard decrement.

The replay supplies input samples, uncompressed graphics and font
reads. It checks SDK transfers and audio requests at their call sites.
Full frame scheduling, sound playback and a timed duel in game remain
open.

#### Linked duel notices

```sh
python tools/check_duel_notice_link.py build/eur build/eur/shift-ov003
```

The [two-instance test](../tools/check_duel_notice_link.py) relays
the bytes passed to `Link_Send` and `Link_Receive` in memory. It runs
each instance separately and controls when each message arrives.
The first cases supply two connected players in slots 1 and 3, their local
slot IDs and a successful link status. It sets the flag at
0x0229DD14 + 0x64. Setup at 0x0214CBBC reads the player count and
slot list through the [overlay session](../src/main/overlay_session.c).
Each instance starts with 8,000 LP per side and a live limit of seven.

The sender uses the same [inputs for 397 and 398](#duel-timeout-notices).
For each notice the test runs English to Italian and German to Spanish,
reversing the sender slot and command side. The two instances render
their own text, frame and background. The receiver obtains the command
only through the message reader.

| Step | Observed behavior |
| --- | --- |
| Broadcast | 0x021C4028 passes the active command to 0x0219EA84. The type 5 payload to slot 4 (all peers) is five little-endian halfwords, `5, 9 \| (side << 15), subcode, 0, 0`. |
| Receive | 0x0219EB08 scans slots through 0x0214CBD0. The branch at 0x0219EF50 copies four halfwords through 0x021C3C1C to 0x02298E58 + 0x3C. It sets +8 to one and clears +0x44. |
| Display | 0x021C3FB8 copies eight bytes to the active command at 0x02299B60. Both sides dispatch 9 and send notification 65. The receiver records one byte for 397 and none for 398. |
| Local close | After 248 polls, the local command clears its busy word. The sender stays at step two at 0x0229DE14 + 0x14 for three further dispatches with no reply. |
| Remote close | Three touch samples extend the wait to 251 polls. The receiver sends `6, 0, 0, 0` to the original slot, also with type 5. The pending flag clears. |
| Release | The reply sets 0x02298E58 + 0x0C. The next local dispatch returns zero and clears the transmit step. |

The word at 0x02298E58 + 0x38 goes from zero to one on the sender
and to 0xFFFFFFFF on the receiver. Both return to zero after the
reply. The classifier at 0x0219F004 maps message 5 to class 1 and
message 6 to class 2. These select the broadcast and reply routes
at 0x0214C9A8 and the corresponding receive states at 0x0214CA48.

These four late replies cover eight windows and 1,996 command
polls per build. The shift check adds 22 Thumb and 22 ARM sites, including the
separate slot selector at 0x0214CB6C for class 3. The latter is
covered statically. Each missing record failed independently. Eight
instruction changes per build failed on the base, `shift-ov003` and
`shift-handoff`, including a short payload, a misdirected reply and
an early release.

**Reply before local close.** Reverse the three touch samples to
hold the sender open. On poll 248 the receiver's type 6 message
reaches 0x0219EB08 inside the duel update at 0x0219D470. The sender
records the reply and clears the balance. The command at 0x021C4028
still returns one through poll 250. On poll 251 it returns zero,
clears the transmit step and lets the update call 0x0219D320 through
the pointer at 0x0226D2B0. The step at 0x0229DD14 + 0x78 advances
from zero to one. The check observes both returns and the turn entry
on every update.

Two further cases configure slots (1, 3, 0) and (1, 3, 2, 0).
They reuse the receiver's reply for the extra slots. At 0x0214CA48
the word at 0x022949F8 + 0x0C + 4 × slot records each reply.
A duplicate from slot 3 on poll 249 leaves the other reply words clear.
The scan skips the local player. Only the last required slot clears
all four words and passes the message to the acknowledgement handler.
Five touch samples delay the local close to poll 253.

**Changed player count.** Start a two-slot session, close the sender
and withhold the reply. An empty receive normally lets the update poll
the command. When `Link_GetPlayerCount` reports one or three,
0x0214CC10 returns zero. The reader sets 0x0229DD14 + 0x68 to one.
The update returns one without dispatching, even on the next empty
receive with two players again. A direct call to 0x021C4028 still
waits at two players and releases at the mismatched count, leaving
the acknowledgement clear. This last call isolates the inner wait
that the update skipped.

Each link covers ten exchanges, two count changes, 22 windows and
5,490 command polls. On the base, `shift-ov003` and `shift-handoff`
links the checks rejected eight more instruction changes per link,
including a premature turn step, a missing slot reset and a lost
connection flag. The transport, clock synchronization, actual loss of
a player and a live multiplayer duel remain untested.

#### Duel exit after a player count change

Run the [stage 2 check](../tools/check_duel_notice_exit.py) after building
the links. It follows the dispatcher at 0x0214651C through the return
from the frame at 0x02145FC0. Each case starts with two players and
a closed 398 window waiting for an acknowledgement. The transport is
simulated. The clock, script update, receive, command and exit checks run
in the linked code. The replay skips unrelated visual and OAM calls.

```sh
python tools/check_duel_notice_exit.py build/eur build/eur/shift-ov003
```

With the early result path disabled by setting `gGameState + 0xBA4`
to one, the frame runs one update or five if +0xF54 is set. It ignores
the first four results at 0x021460C0 and saves the final result at
0x021460D0. A zero increments 0x022943F8 + 0x13C. A one skips this
increment and reaches the exit tests after drawing.

| Input | Observed result |
| --- | --- |
| No reply, count changes to one or three | Each empty scan sets 0x0229DD14 + 0x68. The command still awaits its reply when the stage advances to 3. |
| Type 6 reply on the first scan with the changed count | The command completes and the turn advances. At normal speed the next frame sees the first empty scan. At high speed the second scan in the same frame already sets the flag. |
| Reply after the flag is set, count restored to two | The reply allows one turn step. The flag stays set. The next empty scan returns zero from receive and one from the update. |

At 0x021461D8 a missing record gives −1 and ends the stage. To hold the
stage through a late reply the replay populates slot zero at 0x0212746C
with a record at 0x021278A0. Its ID 5 selects three-byte row 5 and
then ten-byte record 3 in two test tables. The low nibble of byte 1
reaches 0x021461EC. Values 0 and 2 hold the stage, while 1 ends it.
On exit the dispatcher advances 2 to 3 and clears the stage timer.

All 19 links checked 12 sessions, 30 frames and 12 transitions each.
The base, `shift-ov003` and `shift-handoff` checks each detected nine
in-memory changes, including a lost reply, one fewer update and a
missing timer reset. The selected records are controlled inputs.

#### Duel cleanup and return to setup

The [cleanup check](../tools/check_duel_cleanup.py) continues from a
missing reply. It changes the slot flags at 0x020B69B0 + 4 in link
modes 1 and 2. Mode 3 uses a single connection predicate and reports
either one or two players. The replay supplies the transport, active
predicates and error status. The linked count routine runs in both
the last stage 2 frame and the setup path when reached.

```sh
python tools/check_duel_cleanup.py build/eur build/eur/shift-ov003
```

At 0x021462A0, ticks 1 through 15 set both master brightness values
to the negative tick number. Tick 16 clears the first VBlank slot,
releases four buffers and scans all five optional slots. The test
populates slots 0, 2 and 4. It checks the seven frees in order, two
intercepted table releases and the three further heap releases in
groups 2, 0 and 1. Only the group 3 allocation remains. Both palettes
clear, the scroll registers reset except for main BG0, the blend
brightness magnitude reaches 16 and both master values return to zero.
The stage still reads 3 with timer 16. The dispatcher returns zero
and the game callback now points to `DuelSetup_Update` in Thumb mode.

The replay calls that pointer. With duel mode 1, setup stage 3 and
a log cursor at +0x238, the next action depends on the new count
and the phase at `gDuelSetup + 0x84`.

| Conditions | First setup tick |
| --- | --- |
| Still missing or extra player, phase 0 or phase 18 with a zero length | Reset the setup stage and request indices 6 and 1. Link modes 1, 2 and 3 select 0x02151FB8, 0x021A369C and 0x02152150 in overlay 6, respectively. |
| Two players again, phase 0 | Write length 0x238, set the timer to 10,800 and enter phase 18 with callback 0x02148628. |
| Still one player, phase 18 with length 0x238 | Keep that callback and leave the timer untouched, even if the mode 3 predicate failed. |
| Two players again, phase 17 or 19 | Clear the phase and request indices 7 and 46 with callback 0x0214D0E4. Phase 17 alone skipped the log tail write at +0x234 during cleanup. |

All 19 links checked 21 exits, 336 cleanup frames and 210 heap
releases each. The base, `shift-ov003` and `shift-handoff` checks
each rejected 13 changes in memory, including one fewer optional
slot, a duplicate palette clear and a reversed log-length test.

**Replay prompt.** The [return check](../tools/check_duel_return.py)
runs in the same command. Twelve cases reach phase 18 and call 0x02148628.
Its first table entry at 0x02146DFC sets the VBlank handler to
0x021425D8, resets touch state, selects the profile language and
binds the card files at 0x02294408. The test compares all 4,096 bytes
of the group 2 LC08 prefix with the [decompressed sheet](formats/lcfont.md).

The [next stage](../tools/check_replay_prompt.py) at 0x02147050
reads the length at the start of the log. When the second player
returns in phase 0, the cursor determines which prompt appears.

| Cursor from log start | Stored length | GAME row | Button graphics |
| --- | --- | --- | --- |
| 0x238 or 0xEF8 | Cursor offset | 1838 | Yes and No |
| 0xEFC | 0 | 1837 | OK |

At the cutoff, the timer still reads 10,800 but the prompt clears
bit 16 at `gGameState + 0x1C6C`. The three prompts starting in phase 18
keep a zero timer and flags. The check compares all ten decompressed
graphics at `Display_LoadGraphics`. Mode 2 opens the `wf` icons and
the others use `wl`. Korean tries its own button files before falling
back to English. Its original [GAME row is blank](formats/game_text.md#replay-save-prompt).

The prompt calls `GameText_Get` on demand, draws at 0x06010020 and
fills a 30 × 8 map at 0x06001A02 with a stride of 32 entries.
The check compares the text, pen, tile CRC32, palette and map. Over
17 ticks both engines go from blend level 16 to 0. The dispatcher
then enters stage 2 at 0x021477E0. Each link checked 12 LC08 prefixes,
120 graphics loads and 204 ticks, including one edited Korean prompt.

**Replay decisions.** The [input and save check](../tools/check_replay_choice.py)
continues the same twelve cases. At 0x021477E0 the words at
`gDuelSetup + 0x68`, +0x6C and +0x70 hold the exit counter, prompt
and selection or remaining delay.

| Prompt | Input and result |
| --- | --- |
| 0, OK | A at +0x54 alone has no effect. A at +0x52 starts the fade. |
| 1, Yes or No | A on the first choice tests capacity. Left or right toggles the cursor before A is considered. B or A on No calls `Save_Reload`. |
| 2, saved | The counter at +0x70 starts at 90. Its last tick draws level zero of the exit fade. |
| 3, insufficient space | A on the first choice preserves the log and requests (7, 43, 0x0214D814) after the fade. The second choice clears the request and log. |

For prompt 1, the contact and release handlers at 0x02146C00 and
0x02146CE0 use inclusive rectangles at x = 60–102 or 156–198 and
y = 96–120. The test touches just outside each button before hitting
the edge and releasing. In prompt 3 the second button includes
(214, 132). With one tick left in prompt 1, no input produces cues
0x68 and 0x4B and follows the cancellation path. The twelve cases check
both engines at levels 0 through 16. Nine continue through
`Card_FreeAll` and return to `DuelSetup_Update`. Three continue
into space management.

**Replay storage.** The check supplies synthetic log bytes after the
length word, fixed clock readings and a private 64 KiB cartridge.
It uses the [linked list writer](../src/main/save.c) to fill space
before the prompt. After `Save_ResetDirectory` there are 190 available
128-byte blocks, excluding the reserve. The test leaves these capacities.

| Replay bytes | Blocks needed | Available before selection | Result |
| --- | --- | --- | --- |
| 0x238 | 5 | 190 | First entry |
| 0x238 | 5 | 5 | Eighth entry |
| 0xEF8 | 30 | 30 | Seventh entry |
| 0x238 | 5 | 4 | GAME 2954, manage space or cancel |
| 0xEF8 | 30 | 10 | GAME 2954, manage space |

The check at 0x02146B38 rounds the length plus four bytes up to
blocks. Insufficient space sets the low two bytes at
`gGameState + 0x1C6C` to 5 and the number needed. A successful
selection blends for nine ticks. On tick ten the game fills the
four words at log +0x224 with month, day, hour and minute, then
calls `Save_WriteList5` with the current count, log, length and tag
zero. It clears the pending length and shows GAME 1839.

After the return to setup, the test resets the in-memory directory
and lists, reads and checks the published directory, runs
`Save_RepairDirectory` and reads every record through `Save_ReadList5`.
It compares all bytes and tags, including those of the older records,
and checks that reload leaves the cartridge unchanged. Each link
covers three prompt writes and 16 record reads. The other nine
decisions perform no cartridge transfers after the fixture is ready.
The prompt uses save mode zero, where `Save_Reload` clears the timer
flag without loading a profile.

**Overlay return.** The [return check](../tools/check_duel_return.py)
applies twelve transitions from physical overlay 3 with no second overlay,
the normal heap and overlay 41 active. On the way to space management,
`Heap_FreeTransitionGroups` releases the group 2 LC08 prefix at
`gFontSheets + 44` (byte offset). In all twelve cases the group 3 allocation
survives on the same heap. `Overlay_ApplyTransition` unloads overlay 3
and selects DMA channel 2 before each load. The test supplies both
linked images, clears their BSS and discards translated code at the
reused addresses. It then runs the installed callback.

| Path | Physical overlays | Object and card files in the original link |
| --- | --- | --- |
| Link modes 1 and 3 | 6, 0 | A 0x20C0-byte object in separate slots at 0x021D4C80 + 4 or + 0x20. Byte +0x20B6 distinguishes the modes. Files at 0x02257308. |
| Link mode 2 | 6, 0 | A 0x1524-byte object at the pointer in 0x02259248 and a tag of 2 at `gGameState + 0x1C11`. Files at 0x02259250. |
| Phases 17 and 19 | 1, 46 | Touch state cleared and files at 0x02150D0C. |
| Replay space management | 1, 43 | Touch state cleared, files at 0x02150B18 and the context pointer at 0x02150B00 set to 0x02150B5C. |

For the last row, logical index 7 selects physical overlay 1. At
the call to `GameText_Load` both master brightness registers read
0x8010. The log and request survive the transition.

The eight buffers cover card properties, internal IDs, the small
picture index, localized index, names and sort data plus the dialogue
index and text for messages 500–578. `GameText_Load` adds the full
localized GAME index and text at file table offsets +0x1C and +0x20.
The test compares both buffers with the PAC and calls `GameText_Get`
for row 1838. The result points into the resident text without another
file open. Including the extra [manager to list transition](#replay-list-in-overlay-46),
each link checks 26 overlay loads, 104 card buffers and 26 GAME
buffers across all seven languages.

After `Font_Reset` clears the 24 sheet pointers, the callbacks pass
the following buffers to `Font_LoadInto`. Addresses are for the
original link. The test resolves each buffer in the incoming overlay.

| Overlay | Cases | Mask | Buffer | Capacity | [FW pairs](formats/fw_font.md#storage-and-lookup) |
| --- | --- | --- | --- | --- | --- |
| 6 | 7 | 4 | 0x021D54BC | 0x80000 | 12 × 12 |
| 43 | 3 | 6 | 0x02152894 | 0xD7000 | 10 × 10 and 12 × 12 |
| 46 | 3 | 6 | 0x02151518 | 0xD7000 | 10 × 10 and 12 × 12 |

For each pair the game checks and loads the Latin sheet before the
wide one. The next address advances by the file size rounded up to
four bytes. Each link checks all 38 sheets against the PAC, including
the read order, occupied and empty pointers and buffer bounds.
The check verifies the profile language and single-byte flag after
`Font_SetLanguage`. The overlay 6 check stops there.

The base, `shift-ov003` and `shift-handoff` checks each detected
13 further changes in the loader, log dispatcher and returning
callbacks and nine in GAME lookup, prompt drawing and fading. Each
also caught 12 changes to the log, timestamp, tag, directory, cues,
space management and fade. Six more checks per link caught changes
to the pending length, request flags, overlay 43 context, wide sheet
bytes, sheet pointers and profile language.

#### Replay space management

The [management check](../tools/check_replay_management.py) continues
the same command in overlay 43. Remove the overlay 3 frame intercepts
before loading the new images. In the original link the old update
at 0x0214EFC4 now falls inside the cursor callback at 0x0214EFB8.
Resume the first call to 0x0214D814 on its live stack before calling
`GameText_Get` separately.

At 0x0214D5A8 the initializer copies bits 8–15 of the request at
`gGameState + 0x1C6C` to the low byte of 0x02150B04 + 8. This is
the number of blocks needed for the entire pending replay. Bit 8 in
the destination enables the link icon in modes 1 and 2. At 0x0214F12C
six callbacks from 0x021509D0 + 0x1C, stride 32, fill the count and
block pairs at 0x022298A0 + 0x20. The sum goes to +0x50. The private
directory holds only replays.

| Mode | Log size | Request | Result at +8 | Records | Blocks used of 190 | Missing | Icon |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0xEF8 | 0x11E05 | 0x11E | 6 | 180 | 20 | `wl` |
| 2 | 0x238 | 0x00505 | 0x105 | 7 | 186 | 1 | `wf` |
| 3 | 0x238 | 0x10505 | 0x005 | 7 | 186 | 1 | None |

Request bit 16 selects the timer independently of the link icon.
The timed cases start with 10,800 ticks at +0x54 and set save mode 1.
The untimed case starts with −1 and leaves save mode zero. The test
checks the [GAME rows and format arguments](formats/game_text.md#replay-save-prompt),
11 graphics loads across the three cases, the two sprite resource
sets per case and CRC32 of both engines' BG and OBJ windows. The
first callback leaves 23 allocations. The first four updates hold
brightness at −16 and the next eight raise it to zero.

* In mode 1, Up wraps from category 0 to 4. Right selects 5. A fades
  both engines to white and requests (7, 46, 0x0214D1A4) with 10,783
  ticks left. This entry differs from the phase 17 and 19 callback.
* In mode 2, contact at (255, 190) misses Back. Moving to (254, 190)
  selects it. Releasing there fades both engines to black.
* In mode 3, B also fades to black. The timer returns to
  `gGameState + 0x1C68` with 10,787 ticks left and save mode becomes 2.
  Both Back paths request (2, −1, `DuelSetup_Update`).

In all three cases 13 allocations remain after the menu fade. The
next tick releases the display, font and card resources, leaving
only the original group 3 block. The test compares the full pending
log and its flags before and after the request. The base, `shift-ov003`
and `shift-handoff` checks each detected 16 changes to the request,
payload, usage, icon flag, brightness, input, timer, save mode, font
release and destination.

#### Replay list in overlay 46

Run the [list check](../tools/check_replay_list.py) with
`python tools/check_duel_cleanup.py build/eur build/eur/shift-ov003`.
The manager unloads physical overlays 1 and 43 and loads 1 and 46
on the same heap. Its original cartridge, pending log, request and
timer stay live. Phases 17 and 19 come directly from overlay 3 and
use separate test cartridges. All three visits reload eight card
buffers, both GAME tables and four FW sheets.

| Entry | Callback | Records | Remembered index | First visible index and selected row |
| --- | --- | ---: | ---: | --- |
| Management, mode 1 | `ReplayList_UpdateFromManager` at 0x0214D1A4 | 6 | 0 | 0, 0 |
| Phase 17, mode 2 | `ReplayList_Update` at 0x0214D0E4 | 0 | 6 | 0, 0 |
| Phase 19, mode 1 | `ReplayList_Update` at 0x0214D0E4 | 7 | 6 | 1, 5 |

Both callbacks dispatch through 0x02150AE0. The manager entry sets
0x02150D04 + 0x4C to one. The direct entry clears it. The call at
0x0214DDF4 passes the 0x4A8-byte work area at 0x02228524 to
`ReplayList_LoadRecords`. It counts [kind 5 records](formats/save.md#replay-records),
asks for each payload size, allocates a four-byte aligned buffer
and calls `Save_ReadList5`. The loader ignores its return value.

| Work offset | Meaning |
| --- | --- |
| +8 + 4 × i | Pointer to the complete payload for record i |
| +0x300 + i | Block count including four checksum bytes |
| +0x470 | Record count |
| +0x474 and +0x478 | First visible index and selected row, both zero-based |
| +0x4A0 and +0x4A4 | Initial brightness for the two screens, +16 from the manager and −16 from the direct cases |

An out-of-range byte at `gGameState + 0x1C7C` resets to zero. With
seven entries, `ReplayList_InitScroll` calls overlay 1 at 0x02141708.
The control at 0x0214C22C receives first index 1, maximum first
index 1, page size 6 and row 5. The other visits skip this call.
After the opening fade, Down selects the second managed entry.
Six Up presses in phase 19 move from the last entry to the first.
Only the sixth changes the page. The test checks the [labels and
selected name](formats/game_text.md#replay-save-prompt) and compares
the main detail tiles and sub BG window before and after navigation.

B fades both screens to white. The call at 0x0214E260 stores the
absolute index, removes the VBlank callback and frees the record
buffers in order. Only the group 3 allocation remains. The manager
path requests (7, 43, 0x0214D814) with 10,779 ticks left and save
mode 1. The direct paths make no request and return one on the next
dispatch. The list never writes to the cartridge in these cases.

#### Replay deletion and return to the duel

The same command runs [three additional cases](../tools/check_replay_delete.py)
on separate cartridges. Y has no effect on the empty list. Pressing
and releasing A leaves the managed list active. On each nonempty list, Y
(bit 0x800 in both input halfwords at +0x52 and +0x54) opens GAME
7350. The dialog at 0x022289D8 tracks activity at +0x60, selection
at +0x68 and the counter at +0x74. With Y at tick zero, the opening
counter stops at eight. B at tick 25 closes the dialog at tick 33
without changing the list or cartridge. The check opens it again
and presses A at tick 25. The 40-tick countdown ends at tick 65.

The call at 0x0214F790 passes the absolute index to
`Save_DeleteList5` (0x0202F63C). The list frees the selected buffer,
compacts the pointer and block tables and redraws the details.
Phase 19 removes index 6, moves the page back to (0, 5) and
selects Guest6. The manager removes index 0 and selects Guest2
at (0, 0). The [cartridge checks](formats/save.md#publishing-a-replay-deletion)
distinguish the immediate directory write from the pending change.

Both managed cases spend 104 ticks in the list and request overlay
43 with 10,679 left. The loader replaces 1 and 46 with 1 and 43.
The manager shows GAME 2761, occupancy 150/190 and 2:58. The
formatter at 0x0214F018 rounds the remaining ticks up to seconds.
B requests physical overlay 3 alone with 10,666 ticks left.
`DuelSetup_Update` resumes phase 18 at stage 3. The second prompt
uses GAME 1838 and reads one FW sheet. B restores the original
list. A saves the pending log after the five surviving entries.
Both return to setup with normal save mode and no retry flag.

The base, `shift-ov003` and `shift-handoff` checks each detected 18
changes to the buffer and block tables, read requests and errors,
text, VRAM, pending log, timer, exit state and cartridge contents.
Each also detected 28 changes to the deletion checks, including
the publication order, generation, capacity, payloads, tags,
selected names, messages and sounds.

The phases and log bytes are fixtures. The test uses CPU graphics
copies and supplies overlay images and button states. It skips
constructors, touch hardware, audio and wireless communication.
Playback of a recorded duel and a real disconnect remain open.

#### Replay timer expiry

Run the [expiry check](../tools/check_replay_expiry.py) with Unicorn
2.1.4. Use the same built links as for the cleanup check.

```sh
python tools/check_replay_expiry.py build/eur build/eur/shift-ov003
```

All seven cases use the timed mode 1 request for 30 blocks. The
test runs the start of 0x02144D40 in overlay 3 through the stores
at 0x02144EFC and 0x02144F00. The record pointer and cursor at
`gGameState + 0x1C74` and +0x1C78 both start at 0x020B6D90.
This matters on timeout. Overlay 43 writes the length through the
buffer symbol and `DuelSetup_Update` reads it through the pointer.
The test supplies the final cursor, duel results and log contents.

**In the list.** Opening the input gate consumes one of the 10,783
ticks from the manager. The test shortens the timer at
`gGameState + 0x1C68` just before Y. The calls at 0x0214E660
(navigation) and 0x0214DEE4 (dialog) share 0x0214FA60. It checks the
manager entry flag and request bit 16. The decrement from one to
zero still allows input. The next decrement clamps the timer to
zero and signals expiry.

Y is tick 0. If the dialog is still open, send A at tick 25.

| Ticks before Y | Effect on GAME 7350 | First forced No | Automatic Back |
| ---: | --- | ---: | ---: |
| 0 | Navigation exits before opening the question | — | 0 |
| 1 | Opening completes at tick 8 | 9 | 17 |
| 25 | Expiry takes priority over A | 25 | 33 |
| 26 | A starts a 40-tick countdown | 26 | 66 |
| 57 | Last tick that can change Yes to No | 57 | 66 |
| 58 | Delete index 0 in RAM at tick 65 | — | 66 |

The call at 0x0214DEF4 forces No only in dialog phase 1. At tick 57
the update at 0x021501E0 moves to phase 2 with eight ticks left.
Expiry one tick later cannot change the selection. In that case the
list shows Guest2 first and reports 40 free blocks. In the other five
cases Guest1 stays first and only ten blocks are free. All six return
to overlay 43 with zero time, save mode 1, the full pending log and
the original cartridge.

**In the manager.** The seventh case stays in overlay 43. Set the
local counter at 0x022298A0 + 0x54 to one after the first active
tick, then wait one tick. The shared counter still reads 10,800.
In all seven cases pressing A with the local counter at zero reaches
the timeout branch at 0x021500BC. It selects [GAME 1631](formats/game_text.md#replay-save-prompt),
clears the log length and shared timer and calls `Save_Reload` at
0x02150140. The [retry](formats/save.md#publishing-a-replay-deletion)
restores all six records, including the deferred deletion.

Action 4 holds for 180 ticks before the 12-tick fade. The manager
requests (2, −1, `DuelSetup_Update`). Phase 18 sees a zero length,
skips the second save question and requests (6, 1, 0x02151FB8).
The check follows physical overlays 6 and 0 through font setup.
The timer runs in the linked code with simulated input and cartridge
transfers. The separate melonDS check below covers the Records menu.

In separate base runs, the manager idled for 10,798 updates after
the first active tick and the list idled for 10,724 after the input
gate. These reached one and 58 ticks respectively without setting
the timer manually. The manager timeout and deferred deletion
followed the same paths as in the shortened tests. The base,
`shift-ov003` and `shift-handoff` checks each rejected 19 changes
to the clock, forced selection, log, list display and retry.

#### Starting a replay from the list

```sh
python tools/check_replay_start.py build/eur build/eur/shift-ov003
```

The [start check](../tools/check_replay_start.py) follows A from the
Spanish phase 19 list. It keeps first index 1 and selects rows 0, 1
and 5 in separate runs. The empty phase 17 list ignores A. The
[managed list](#replay-deletion-and-return-to-the-duel) also ignores
A on a record because 0x02150D04 + 0x4C is set.

For a direct selection, 0x0214EA00 calls `Save_GetList5EntrySize`
with the absolute index. The call at 0x0214EA24 copies that buffer
to the [shared log](#replay-timer-expiry). The test checks the
[rounded length](formats/save.md#replay-records) and four untouched
bytes after the copy. The list sets +0x50, plays sound 0x4A and
fades both screens to black. It remembers the absolute index and
frees all seven buffers.

At 0x0214D0A8 the exit calls `DuelSetup_ResetStory`. It sets mode 13
and stage zero and installs `DuelSetup_Update`. With link mode 1
and two reported players, setup reaches stage 3 and requests
(2, −1, 0x0214651C). Physical overlay 3 replaces 1 and 46. The copy
survives the transition. There are no more cartridge transfers after
the list loads. The check stops at callback installation because the
synthetic records lack playable decks and actions. On the same
three links the check rejected nine changes per link, including a
wrong index, missing alignment, a reversed manager check, changes
to the copy and guard, and a lost log during the transition.

#### Recording and reading replay decks

```sh
python tools/check_replay_decks.py build/eur build/eur/shift-ov003 build/eur/shift-handoff
```

The [deck check](../tools/check_replay_decks.py) takes four decks
from the first ROM and runs the linked overlay 3 code for each
build. It checks the first two targets of the table at 0x0228FAA8.
The sections at 0x02142CF8–0x0214303C and 0x02144D40–0x02145030
handle the [deck stream and header](formats/save.md#decks-and-actions-in-a-replay).
The end addresses are exclusive. Both sections skip modes 8–12.
They also skip flags 1 and 3 at game state +0xF58 when the halfword
at +0x12AA is zero. The first leaves the log intact. The second
clears both pointers and preserves the action count.

For recording, setup +0xBC selects two or four slots. An empty main
deck contributes no bytes. The check compares all 0xEFC bytes with
a Python encoder, including repeated cards in both main and side,
the side bitmap and the three bytes before the actions. It checks
the sorted live decks separately. Mode 13 reads all four lengths.
An empty slot keeps its original deck and only three or four nonzero
lengths set +0xBC. The second section restores the original mode,
sets phase 17 and resets the cursor and action count.

Five layouts cover full and sparse slots. Each records two
[phase changes](#phase-selection-and-playback) through 0x0224C4CC
and reads them through 0x0219E684. The wrong player or request
mode leaves the cursor stationary. The matching request consumes
two bytes, increments the count and applies the slot to the current
player. The resulting four bytes are `07 01 87 02`.

The two complete layouts also pass through the linked cleanup and
save prompt. The check supplies a turn count and clock, commits a
story and appends the captured log after six shorter entries. A new
CPU runs `Save_Load` on that cartridge and opens the Spanish list
at the seventh row. It checks the displayed player or team, the
[mode 13 handoff](#starting-a-replay-from-the-list), both decks or
all four, and the two actions again. This path uses the linked heap
and card file readers. The isolated encoder checks use a test heap
and supply the card tables at file load. These are controlled
snapshots with simulated backup transfers. They skip rendering the
duel, playing a full turn and the intervening network traffic.

On the base, `shift-ov003` and `shift-handoff` links, the checks
rejected 24 mutations each. These included a changed length, bitmap,
padding, initial word, cursor, table target, marker, phase slot and
player bit. Damage to a stored deck also made the list lose the entry
during directory repair.

#### First replay actions and the end of the log

Run the [action check](../tools/check_replay_actions.py) on linked
images with Unicorn 2.1.4.

```sh
python tools/check_replay_actions.py build/eur build/eur/shift-ov003
```

The two-deck case above starts its actions at +0x30C. With either
player going first, the check transfers the header, sorted decks,
seed and cursor to a fresh engine. It skips display setup and
acknowledges notifications. It runs the initialization code through
0x021456A8, then calls the update through the ARM frame at 0x021460A8.
It verifies the shuffled piles and both five-card hands. After update
24 it calls 0x0219CF38 for the turn player to represent a surrender.
Command 0x22 records action 17 on update 26. Command 5 records action
18 on update 30. The result on update 33 has reason 13.

The two 782-byte logs end in `11 12` and `91 12`. Each goes through
the [cartridge and list path](#recording-and-reading-replay-decks),
including the controlled cleanup time and turn. The list copies 784
bytes, with two distinct regions beyond the record, `69 69` from the
heap and four untouched `A5` bytes in the destination. The replay
engine starts from the restored setup snapshot. Phase 17 sets all
four controllers to 4 and reads the two LP halfwords at +0x220.
The test supplies neither a current player nor a pending phase query.

The first entry of the turn table at 0x0226D2BC points to
[0x022567A8](dsd_fixes.md#overlay-3-turn-start). On update 25 the
call at 0x02256842 passes the turn player and mode 16 to 0x0219E684.
The mode-independent action 17 consumes one byte, clears the query
and calls 0x0219CF38 for the **requesting** player. Reversing bit 7
and restoring different LP values (4,300 and 7,500) preserves that
choice. The writers run at updates 26 and 30 without appending data.
The replay produces the same result at update 33 with the cursor
still pointing at 0x12. The initial byte read and the copy routine's
halfword read both start at +0x30C. No later read starts at +0x30D.

**Boundary controls.** These change only the in-memory copy or cursor.

| Input at +0x30C | Observed requests and reads |
| --- | --- |
| Null cursor or byte zero | Mode 16 retries at updates 25–30. Only the non-null case reads a byte each time. |
| 0x12, 0x92 or 0x69 | Mode 16 advances without consuming a byte. Six mode 8 requests and a mode 1 request through update 63 leave it in place. |
| Action 7 for the turn player, slot 5 | Mode 1 consumes two bytes on update 63 and selects phase value 18. Mode 8 peeks at the first padding byte on update 67. |
| Same action, then action 17 for the other player in padding | Mode 8 consumes a third byte. That player's surrender leads to reason 13 on update 75. |

The ARM peek at 0x0214C040 and copy at 0x0214C05C use the cursor
without testing the recorded length. In the last two controls the
length stays 782. The latter is a malformed replay. Do not rely on
padding to terminate a stream. The reader explicitly returns zero
for action 18 after masking bit 7. A raw zero returns one instead.

**Clock controls.** With the matching player, action 16 in mode 16
queues command 9 with subcode 1. The opposite bit leaves the byte
pending. The same turn function has two further paths after the
reader returns zero. With the word at 0x0229DD14 +0x40 set to 7,
the check varies the guard at +0x44 and the flag at +0x54.

| Difference between +0x40 and +0x44 | Flag | Command 9 |
| ---: | --- | --- |
| 1 | 0 | Subcode 1, notification 65 with text 397 |
| 1 | 1 | None |
| 2, 3 or 5 | 0 | None |
| 4 | 0 or 1 | Subcode 2, notification 65 with text 398 |

These are controlled counter values. The [five-turn check](#five-turns-and-the-duel-clock)
follows both counters from the deal through a timed duel.

On the base, `shift-ov003` and `shift-handoff` links, the check
caught eleven individual changes per link, including the mode,
surrender reason, byte count, retry result and guard arithmetic.

#### Five turns and the duel clock

Run the [turn check](../tools/check_replay_turns.py) with Unicorn 2.1.4.

```sh
python tools/check_replay_turns.py build/eur build/eur/shift-ov003 build/eur/shift-handoff
```

With each starting player, the engine deals five cards per side
from the [two packed decks](#recording-and-reading-replay-decks).
The check acknowledges display notifications. It answers the input
requests for Draw, End and discard through the game's handlers.
It leaves the empty-field inspection answers at zero. Each side
discards hand index 4 when holding seven cards on its second End
Phase. The check compares both remaining hands with the shuffled
decks. At the fifth Main Phase 1 prompt, the check closes the
query and calls 0x0219CF38 for the turn player.

The recording enables the clock with three ticks remaining after
the deal and calls the [clock update](#overall-duel-clock-expiry)
twice. The turn counter and guard are never supplied. Offsets below
are relative to 0x0229DD14. Updates count from one after setup.

| Event | Recording | Playback | Observation |
| --- | ---: | ---: | --- |
| Limit reaches one | After 24 | — | 0x0219CF00 sets +0x3C. The store at 0x0219D3F0 writes zero to +0x44 on the next update. |
| Text 396 | 26 | — | Command 9, subcode 0. No recording action. |
| Turn counter becomes 1 | 87 | 83 | 0x021C1054 increments +0x40 on each turn change. |
| Text 397 | 89 | 85 | Subcode 1 stores the current counter minus one at +0x44. This is the first guard write in playback. |
| Counter becomes 2, 3 and 4 | 149, 221, 293 | 143, 212, 281 | One increment per change. Both runs reach 4 with the guard still zero. |
| Text 398 | 295 | 283 | Subcode 2 follows the difference of four. No action is needed here. |
| Result | 339 | 325 | Notification 2 gives the opponent the win with reason 13. The engine returns at updates 342 and 328. |

The linked writer produces [103 action bytes](formats/save.md#decks-and-actions-in-a-replay).
Cleanup takes the final zero-based turn from the engine and uses a
controlled timestamp. A fresh CPU loads the cartridge and opens the
seventh entry. The 883-byte record copies as 884 bytes, followed by
four unchanged guard bytes. In another engine, request mode 16 reads
action 16 at update 84 with +0x44 still 0xFFFF. This explains how the
replay reaches Extra Turns without first showing the expiry message.
The cursor advances by 102 bytes in 50 actions and stops at action 18.

#### Recorded list choices

The [same check](../tools/check_replay_turns.py) exercises the list
protocol separately after the deal. The dialogue poll at 0x0219AF00
waits for notification 54 to clear. It calls 0x0219E964 with the
responding player. With playback controller 4, query types 2–11
request mode 8 and types above 20 request mode 9. The type is at
0x0229DD94 +0x2C and the answer at +0x34. A zero return from the
dispatcher clears the type.

The call at 0x02256DD8 passes list kind 6 and CID 0x151E (Last Turn)
to 0x0219C430. The test enters the constructor directly and uses
the same filter for other list kinds as controls. The constructor
sets the type to 15 plus the kind. The test checks the candidates
against the remaining monsters in deck order for these two decks.
The local path sends notification 55. Playback omits it.

* Kind 6 takes a single visible row. The ARM handler at 0x0215C0C4
  stores the selected index and rank. The reader restores both.
* For kind 38 the check submits three unchecked rows through
  0x0215C00C, then confirms. The writer emits three actions in one
  poll. The reader needs three polls and keeps the query open on
  the first two. An empty confirmation clears the answer.
* Kind 76 supplies a CID through the visible card table. The
  handler resolves the base CID and the reader restores a halfword.

A different player leaves the first action untouched and closes the
query. A zero byte after the last choice keeps the query open. The
tests supply the window rows and cursor. The [Last Turn check](#last-turn-and-the-replay-result)
below opens kind 6 through the effect itself.

The static check covers 14 calls and 17 RAM literals in the poll,
list helpers and dispatcher. Removing each relocation separately
failed the check. The turn and list checks also rejected 13 changes
in memory per link on the base, `shift-ov003` and `shift-handoff`
builds. These included a changed mode, selection count, player check,
retry result, turn increment and guard write.

#### Change Narumi's first hand choice

In [duel_ai_candidate.c](../src/ov005/duel_ai_candidate.c), the opponent
tries a rule for a particular card. `Duel_FindHandName` looks up the
first matching name. If the slot and the next two checks pass, the rule
can submit an action from zone 11. Restrict this path to slots 0 through
3 to make Narumi pass over Fossil Dig and play Jurassic World instead.

Start with an unmodified European link and its original card and deck files.

```sh
ninja sha1
python tools/check_duel_ai.py build/eur
```

In `DuelAI_TryHandCard`, replace only `index >= 0` with
`(u32)index < 4`. Converting to unsigned keeps a missing card (−1)
outside the limit. A signed upper bound alone would admit it.

```sh
ninja mod
python tools/check_duel_ai.py build/eur/mod --hand-slots 4
```

Raise the limit from 4 to 5 and rebuild.

```sh
ninja mod
python tools/check_duel_ai.py build/eur/mod --hand-slots 5
```

Restore `index >= 0` and check both links.

```sh
ninja mod sha1
python tools/check_duel_ai.py build/eur build/eur/mod
```

The [check](../tools/check_duel_ai.py) follows story row 22 through
deck setup, fixes the seed at 0x12345678 and gives Narumi the first turn.
Her hand after drawing is 2176, 1FA2, 2030, 1AA7, 20A0, 20CD (hex CIDs).
The local control gets the same hand, confirms the draw and waits for
query 2. Under computer control, the linked code chooses and records
the action without an input from the test.

| Allowed slots in this helper | First activation | Action bytes at update 89 | Notice 72 | Notice 51 |
| --- | --- | --- | --- | --- |
| Original or 0–4 | Fossil Dig, slot 4 | `81 03 17 01` | Update 95 | Zone 7 |
| 0–3 | Jurassic World, slot 3 | `81 03 D7 00` | Update 92 | Zone 10 |

Both versions try the rule for Fossil Dig. Only the four-slot version
continues to the second rule. Checking that build with the original
expectation fails at the choice, as does expecting Jurassic World with
five slots. The edit uses the two alignment bytes at the end of the
unit. It leaves the following function at 0x023468E4. No hand size or
deck data changes. Other AI paths can still use higher slots.

This runs ARM and Thumb code with intercepted display calls and genre
file reads. The [shop route](formats/cards.md#duel-narumi-from-the-shop)
also reached turn 1 in melonDS with the four-slot build, nine opposing
extra cards and trophy value 1330. That run lets the game decide turn
order and shuffle. It does not confirm the same activation on screen.

#### Grow the hand check

Start with the unmodified hand search, rule order and decks. For
`DuelAI_TryHandCard` in [duel_ai_candidate.c](../src/ov005/duel_ai_candidate.c),
use `index >= 0 && index < 4` in place of `index >= 0`. Unlike the
single unsigned comparison, the two signed comparisons move the next
function by four bytes with the reference compiler. The start of the
hand check stays at 0x0234688C. The rule table moves to 0x023945E0.

```sh
ninja mod
python tools/check_duel_ai.py build/eur/mod --hand-slots 4 --grown-hand
```

Raise the signed upper bound to 6 so all six opening slots qualify.
Combine the expansion with [a higher target minimum](#change-the-target-minimum).

```sh
python tools/ai_priority.py --minimum 0x20A0 17 --write
ninja mod
python tools/check_duel_ai.py build/eur/mod --minimum 17 --grown-hand
```

The check decodes [44 calls](dsd_fixes.md#overlay-5-hand-growth)
across the split in both directions. The first edit skips slot 4.
The second reaches that slot and rejects Fossil Dig by target count.
Both play Jurassic World for seed 0x12345678. This is a bounded ARM
test of internal movement. Other paths may still have missing calls.
The parameter changes in place and the table keeps its size.

Restore `index >= 0` and reset the parameter before testing other edits.

```sh
python tools/ai_priority.py --minimum 0x20A0 0 --write
ninja mod sha1
python tools/check_duel_ai.py build/eur build/eur/mod
```

#### Change AI rule priority

[The main table](../src/ov005/duel_ai_main_rules.c) has 1,240 ordered
rules. An earlier rule gets a chance to act first on this path. It can
still fail. Move the entire row, including its callback and parameter.
The list is shared, so this edit can affect other players and encounters.

From the repo with [bin2 extracted](formats/pac.md#build-a-rom-from-the-extracted-members),
look up a card by name or hexadecimal CID. The [editor](../tools/ai_priority.py)
prints zero-based physical rows and source line numbers. Use `--language s`
for Spanish names. The preview leaves the file alone. It refuses to reorder
a missing CID, a CID with multiple rules, or the same card twice.

```sh
ninja sha1
python tools/ai_priority.py --find "Fossil Dig"
python tools/ai_priority.py --language s --find 0x1AA7
python tools/ai_priority.py --prefer 0x1AA7 0x20A0
python tools/ai_priority.py --prefer 0x1AA7 0x20A0 --write
ninja mod
python tools/check_duel_ai.py build/eur/mod --prefer-jurassic
```

This swaps rows 34 and 1208. Repeating the same command leaves the
order unchanged. The only changes in the linked overlay are the two
eight-byte records. The 188 shared rules at the start of the logical
list stay in place. See [rule lookup](code_progress.md#ai-rule-lists).

The [linked check](../tools/check_duel_ai.py) gives Narumi the first
turn with six fixed deals. The local control waits for the player in
each case. Slots count from zero, including the first draw as slot 5.

| Seed | Fossil Dig slot | Jurassic World slot | Original first play | Edited first play |
| --- | --- | --- | --- | --- |
| 0x12345678 | 4 | 3 | Fossil Dig | Jurassic World |
| 44967 | 1 | 2 | Fossil Dig | Jurassic World |
| 10195 | 2 | 1 | Fossil Dig | Jurassic World |
| 7362 | 1 | 2 | Fossil Dig | Jurassic World |
| 2600 | absent | 3 | Jurassic World | Jurassic World |
| 282 | 1 | absent | Fossil Dig | Fossil Dig |

Seeds 44967 and 10195 swap just the two spells in Narumi's hand. The
player's cards differ between seeds. Each comparison uses the same
seed on both builds. A slot alone cannot identify the spell, so the
test also checks the rule, callback, recorded bytes and notices 72,
34 and 51. Under the [slot limit](#change-narumis-first-hand-choice)
both spells still qualify in the paired deals. Fossil Dig wins both.

To restore the original order after this example, run the reverse
preference and verify the source and both builds.

```sh
python tools/ai_priority.py --prefer 0x20A0 0x1AA7 --write
ninja mod sha1
python tools/check_duel_ai.py build/eur build/eur/mod
```

#### Change the effect mode for one card

Keep both decks and the rule order intact. Salida Noula's first
hand with seed 201 contains Future Fusion in slot 0 and Reinforcement
of the Army in slot 1. The AI checks Reinforcement first because its
main rule is at row 40, ahead of Future Fusion at row 84.

The [effect-mode callback](../src/ov005/duel_ai_effect_mode.c) uses
the third field as a mode selector. Values from 0 through 6 all reach
mode 6. Mode 39 returns zero on entry to the evaluator, so this rule
declines the card. Other rules can still consider it. The change
applies to any opponent using this row.

```sh
ninja sha1
python tools/check_salida.py build/eur
python tools/ai_priority.py --effect-mode 0x14D0 39
python tools/ai_priority.py --effect-mode 0x14D0 39 --write
ninja mod
python tools/check_salida.py build/eur/mod --mode 39
```

The editor accepts 0, 6 and 39 for unique CIDs using this callback.
All 30 main rows that use it start at 0. Only the selected row
changes. To check the explicit default, write 6 instead, rebuild
and pass `--mode 6`. The check reads the linked rule before accepting
the result.

| Mode | Rules tried for these spells | Recorded hand choice | First activation |
| --- | --- | --- | --- |
| 0 or 6 | 40 | Slot 1 on update 85 | Reinforcement of the Army on update 99 |
| 39 | 40, then 84 | Slot 0 on update 86 | Future Fusion on update 100 |

In this deal the recorded activation changes from four bytes
(`81 03 57 00`) to three (`83 03 B1`). The 21 preceding bytes
stay identical. The [ARM check](../tools/check_salida.py) compares
the entire stream from the first action. It fixes the seed and starting
side, supplies file reads and observes the AI's own command and the
first activation event. All eleven cards in the two hands stay the
same across the edit. The [Rossi deck control](formats/cards.md#change-salida-noulas-deck-in-the-shop)
still plays Terraforming. After the decision, separate probes intercept
the argument lookup and evaluator to check the mode boundary, side
selection and explicit argument path.

**Check the first spell in Windows melonDS 1.1.** Run the ARM checks
above first. They expect the original turn option in the story setup.
For the emulator only, use the [fixed deal procedure](#confirm-the-first-spell-in-melonds)
in `src/main/story_duel.c` with `firstTurn = 1` and **`shuffleSeed = 201`**.
Keep the read at 0x14 intact. Use a temporary English save for each run.
The driver prepares one at Salida's counter.

```sh
python tools/ai_priority.py --effect-mode 0x14D0 0 --write
ninja mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell reinforcement
python tools/ai_priority.py --effect-mode 0x14D0 39 --write
ninja mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion
```

Look for the same five visible cards, Salida's three extra cards and
her draw from 35 to 34. In Main Phase 1, check the selected title before
her spell announcement. Afterward the original deal shows Reinforcement
again. The edit shows Arcana Knight Joker, the monster revealed by
Future Fusion. The check stops there.

Restore both original reads in `Story_PrepareDuel`, then restore the rule.

```sh
python tools/ai_priority.py --effect-mode 0x14D0 0 --write
ninja mod sha1
```

#### Require more candidates for Reinforcement

Edit `AI_REINFORCEMENT_MIN_ROWS` in
[duel_ai_effect_targets.c](../src/ov005/duel_ai_effect_targets.c).
Keep the original main rules, decks, story reads and retry setting.
Start with 13 and run the first pair of commands. Change it to 14
and run the second pair.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --minimum-rows 13
ninja mod
python tools/check_salida.py build/eur/mod --minimum-rows 14
```

With seed 201, Salida has 13 rows when the mode 6 search for
Reinforcement of the Army (5328) reads its limit. She can pick one.
At 13 she activates Reinforcement on update 99. At 14 the search
fails, she reaches row 84 and activates Future Fusion on update 100.
She reveals Arcana Knight Joker and sends three materials to the
graveyard. Rossi still plays Terraforming. The minimum applies to
this card and mode for any AI using the search. It counts rows
before scoring, including repeated names. It leaves the selection
limit and the card's effect unchanged.

To change retries separately, keep 14 and set `AI_ALLOW_SHORT_RETRY`
to 0. This affects **all** [exact-count modes](code_progress.md#ai-effect-modes)
from 7 through 38.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --minimum-rows 14 --strict-retry
```

The same spell wins. After the deal, the ARM probe supplies one row
for mode 8, which normally needs two. The first pass fails. On retry
the original code accepts one and the strict version still needs two.
With two rows, selecting both succeeds across two updates. If the
chooser stops after one, the retry fails even with the original code.
Omitting `--strict-retry` on this build must fail the one-row check.

With either minimum alone, the search moves to 0x02391590 and the
main rules to 0x023947D0. With 14 and strict retries the rules start
at 0x023947BC. The step stays at 0x023683E8. The test checks the
[three calls](dsd_fixes.md#target-search-calls-in-overlay-5) in each link.

For melonDS 1.1, restore `AI_ALLOW_SHORT_RETRY` to 1. Follow the
[seed 201 procedure](#change-the-effect-mode-for-one-card) above
with the original rule rows. Rebuild for each run. Use minimum 0
with `--first-spell reinforcement` and 14 with `--first-spell fusion`.
This checks the first spell on screen. The short retry is a separate
ARM test with supplied inputs.

Restore minimum 0, retry 1 and both story reads. Run `ninja sha1 mod`
and `python tools/check_salida.py build/eur/mod`.

#### Teach the AI to play D.D. Designator

The original main table has no entry for D.D. Designator (0x16D3).
Set `AI_PLAY_DD_DESIGNATOR` to 1 in
[duel_ai_rules.h](../include/ov005/duel_ai_rules.h) to append an
eight-byte rule after the 1,240 original entries. It accepts a legal
candidate without an extra strategy check. The original rows keep
their indices. The [priority editor](../tools/ai_priority.py) edits
only those unconditional rows. The new rule applies to any AI deck
using the main list. [Select one deck](#choose-which-deck-plays-dd-designator)
to narrow the rule to a specific opponent.

To change what the AI declares, set `AI_DESIGNATOR_GUESS` in
[duel_ai_effect_targets.c](../src/ov005/duel_ai_effect_targets.c)
to a valid card ID. Zero keeps the original result. The override
runs after a successful mode 77 choice, preserving the random draw.
It uses a fixed guess without reading the opponent's hidden hand.
By default the guess is global. You can [limit it to one deck](#limit-the-dd-designator-guess-to-one-opponent-deck).
It does not affect the other five users of the
[shared selector](../src/ov003/duel_effect_name.c).

For a controlled shop duel, export a fresh deck list and start with
the original build options. Keep any earlier edits separate.

```sh
ninja sha1
python tools/deck.py export extract/eur/files/Data_arc_pac/deck.pac extract/eur_pac/Data_arc_pac/bin2/card_intid.bin ../decks.jsonl
```

1. In `rpg024_8_narumi.ydc`, replace only `main[21]` (0x20A0) with
   `"0x16D3"`. Leave the second Fossil Dig in place.
2. In [story_duel.c](../src/main/story_duel.c), temporarily set
   `gDuelSetup.firstTurn = 1;` and `gDuelSetup.shuffleSeed = 74;`
   in place of the reads at 0x12 and 0x16. This affects other story
   duels as well. Keep the intervening read.
3. Enable the rule and leave the guess at zero. Use melonDS 1.1 on
   Windows for the screen checks.

```sh
python tools/configure.py eur --decks ../decks.jsonl
ninja mod pac
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --designator-rom build/eur/pac/yugioh2011_eur.nds --first-spell designator-miss
# Set AI_DESIGNATOR_GUESS to 0x152B.
ninja mod pac
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --hit
python tools/check_oath.py build/eur/mod --fixed --designator-hit
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --designator-rom build/eur/pac/yugioh2011_eur.nds --first-spell designator-hit
```

In ARM the original chooser declared Verdant Sanctuary. Narumi
banished Survival Instinct from her hand. The fixed guess declared
Swarm of Locusts and banished it from the player's hand. The replay
supplies the deal seed and declines response prompts. The random
state at the declaration prompt is 0x47CFE74B in both runs.
The screen test checks the declaration box and the two hand counts
after the spell reaches the Graveyard. A random guess can vary.
The hit test also requires the exact Swarm of Locusts message and
the player's banished card.

The fixed guess grows the target search from 468 to 500 bytes and
moves it to 0x02391590. The extended main table moves from 0x023945DC
to 0x023947D0. Restore both switches to zero, the two story reads
and the original configure options. With a stock configuration run
`python tools/configure.py eur`, then `ninja sha1 mod pac-sha1`.

#### Choose which deck plays D.D. Designator

Use `AI_PLAY_DD_DESIGNATOR` in [duel_ai_rules.h](../include/ov005/duel_ai_rules.h)
to decide whether the AI should play a legal copy. This leaves the
[activation condition](#require-a-larger-hand-for-dd-designator) and
the [choice of name](#limit-the-dd-designator-guess-to-one-opponent-deck)
independent. No card needs to be removed from a deck.

| Setting | Main rules | Effect |
| --- | ---: | --- |
| 0 | 1,240 | Original list |
| 1 | 1,241 | Accept a legal candidate for any deck |
| 2–300 | 1,241 | Accept it only for the selected opponent deck row |

The filter checks the resolved row for side 1 in mode 0, with two
players and the saved player in slot 0 using row 0. It has no effect
on what the human player may activate. The other rules still use their
original callbacks. The [priority editor](../tools/ai_priority.py)
leaves the optional last row in place.

Use the [Narumi deal](#teach-the-ai-to-play-dd-designator) with one
Fossil Dig replaced, turn 1 and seed 74. Keep both guess settings at
zero and the original hand threshold. Use the same `--decks` build
options for both runs.

```sh
# Set AI_PLAY_DD_DESIGNATOR to 23 (Salida).
ninja mod pac
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --play-row 23
python tools/check_designator_activation.py build/eur/mod --minimum 1
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --designator-rom build/eur/pac/yugioh2011_eur.nds --first-spell designator-blocked
# Change only AI_PLAY_DD_DESIGNATOR to 22 (Narumi).
ninja mod pac
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --play-row 22
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --designator-rom build/eur/pac/yugioh2011_eur.nds --first-spell designator-miss
```

With row 23, Narumi keeps the spell and summons Jurrac Velo. With
row 22 she plays the spell and loses a card on a miss. Both screen
tests use Narumi. The ARM replay distinguishes the two ways to get
the same summon. With a six-card minimum the spell never reaches
the AI rule. With the deck filter it reaches rule 1,240 twice and
fails both times. Jurrac Velo leaves the hand on update 179 instead
of 177. The replay also changes the row in memory and checks both
sides and the original unconditional rule at index 50.

In these builds the target search moves to 0x02391590. The 56-byte
callback follows it at 0x02391764. The table starts at 0x023947E8. Restore the
switch to zero, the story reads and the original configure options.
Run `ninja sha1 mod pac-sha1`.

#### Limit the D.D. Designator guess to one opponent deck

Keep the [Narumi test deal](#teach-the-ai-to-play-dd-designator) with
the extra rule, seed 74 and `AI_DESIGNATOR_GUESS` set to `0x152B`.
In [duel_ai_effect_targets.c](../src/ov005/duel_ai_effect_targets.c)
set `AI_DESIGNATOR_DECK_ROW` to 22. This is Narumi's resolved deck list
row. Her participant ID is 31. The check compares the row stored by
[duel setup](../src/main/duel_slot.c), so changing the file behind
that row keeps the preference. It does not inspect the opposing hand.

| Row setting | Narumi's choice in the ARM replay | Card banished |
| --- | --- | --- |
| 0 (global) | Swarm of Locusts | Player's Swarm of Locusts |
| 22 (Narumi) | Swarm of Locusts | Player's Swarm of Locusts |
| 23 (Salida) | Verdant Sanctuary | Narumi's Survival Instinct |

A nonzero setting requires mode 0, two players, the saved player
in slot 0 with row 0 and the AI acting on side 1. The setting accepts
[opponent rows 2 through 300](formats/cards.md#deck-filename-index).
It only filters the declaration. Narumi can still activate the spell
when the filter selects Salida. A zero guess always keeps the game's
answer, even with a matching row.

```sh
# Row 22 with the same --decks configuration as above.
ninja mod pac
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --hit
python tools/check_oath.py build/eur/mod --fixed --designator-row 22
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --designator-rom build/eur/pac/yugioh2011_eur.nds --first-spell designator-hit
# Change only AI_DESIGNATOR_DECK_ROW to 23.
ninja mod pac
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --other-row
python tools/check_oath.py build/eur/mod --fixed --designator-row 23
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --designator-rom build/eur/pac/yugioh2011_eur.nds --first-spell designator-miss
```

Both screen tests play against Narumi. The miss check verifies the
penalty by hand counts. Only the ARM replay requires the exact wrong
guess. The separate scope check substitutes the row in memory and keeps
the same participant, cards and random state. It also checks the other
side, a different mode, a four-player setup and other mode 77 effects.

The filtered build moves the 552-byte search to 0x02391590 and the
extended rule table to 0x02394804. Restore the row, guess and rule
to zero, restore both story reads and reconfigure without the deck edit.
Run `ninja sha1 mod pac-sha1`.

#### Require a larger hand for D.D. Designator

Edit `DD_DESIGNATOR_MIN_OTHER_HAND` in
[duel_designator_check.c](../src/ov003/duel_designator_check.c).
The original minimum is one. Set it to two to require at least two
cards in the opposing hand. Run `ninja mod` for a code-only edit.
The upper bound of 120 is the hand array capacity.

Both the activation check and stage 128 of the resolver consult the
same condition. Imperial Iron Wall still prevents banishing. The
[caster must have another card](../src/ov003/duel_both_hands.c)
even when the miss penalty is disabled. A second copy counts because
the game excludes only the activating instance. The other three users
of the shared condition (0x1462, 0x15E8 and Mind Crush, 0x1803) keep
their one-card minimum.

For a visible boundary, start with the [Narumi miss setup](#teach-the-ai-to-play-dd-designator).
Check the original play before setting the minimum to six. Keep
the AI rule enabled and the original guess and penalty.

```sh
python tools/check_designator_activation.py build/eur build/eur/shift-ov003
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds
# Set DD_DESIGNATOR_MIN_OTHER_HAND to 6.
ninja mod pac
python tools/check_designator_activation.py build/eur/mod --minimum 6
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --blocked
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --designator-rom build/eur/pac/yugioh2011_eur.nds --first-spell designator-blocked
```

With this edit the condition grows from 30 to 64 bytes and moves
from 0x021F7624 to 0x0226C210. The ARM duel checks two attempts
against five opposing cards, then a Jurrac Velo summon with the spell
still in hand. The screen check requires Velo on the field and an
empty Graveyard. Restore the minimum to one and undo the Narumi setup.

#### Keep the hand on a miss

Set `DD_DESIGNATOR_KEEP_ON_MISS` to 1 in
[duel_designator.c](../src/ov003/duel_designator.c) and run `ninja mod`.
This changes the spell for either duelist. The original value is zero.
The edit takes effect after the reveal and the 30-frame wait request.
It sends a miss directly to stage 100, which restores visibility.
Returning zero immediately would skip that cleanup.

| Matches | Stages after 128 | Result |
| --- | --- | --- |
| None, original | 120, 119, 118, 100 | Prompt the caster and banish one of their cards. |
| None, option enabled | 100 | Spend the spell and keep the remaining hand. |
| One | 126, 100 | Banish the matching card automatically. |
| More than one | 127, 126, 100 | Select one matching card from the opposing hand. |

Start from the [Narumi miss setup](#teach-the-ai-to-play-dd-designator)
with the AI rule enabled and the guess at zero. Keep the deck and story
settings unchanged. Enable the option and run these checks.

```sh
ninja mod pac
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --keep-miss
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --designator-rom build/eur/pac/yugioh2011_eur.nds --first-spell designator-keep
# Set AI_DESIGNATOR_GUESS to 0x152B for a single match.
ninja mod pac
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --hit
# Set AI_DESIGNATOR_GUESS to 0x19C9 for two copies of Saber Beetle.
ninja mod pac
python tools/check_designator.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --copies
```

On the edited miss both hand counters show five after the spell reaches
the Graveyard. The ARM replay checks the reveal and hide commands,
both banished counts and the remaining cards. In the two-copy replay
the AI picks instance 28 and leaves instance 30. Restore the penalty
switch to zero and undo the Narumi setup as above.

#### Choose a name for Archfiend's Oath

The AI has two separate decisions. To change the first, set
`AI_OATH_DECK_THRESHOLD` in [duel_ai_oath.c](../src/ov005/duel_ai_oath.c)
from 20 to 25. The main rule now accepts a deck with 20 to 24 cards
left as well. The comparison is strict. Values from 1 to 120 fit the
deck storage. Other activation requirements still apply.

For the declaration, set `AI_OATH_PREFERRED_CID` in
[duel_ai_effect_targets.c](../src/ov005/duel_ai_effect_targets.c)
from 0 to 8563 (Jurrac Dino). Keep the original story settings.

```sh
ninja mod
python tools/check_oath.py build/eur/mod --threshold 25 --prefer-dino
```

The ARM test starts the request after the first prompt. It uses
two remaining cards from Narumi's deal and controls the duel seed.
Both builds take one random sample. The preference only replaces a
successful mode 77 answer for this source when the exact ID is present.

| Cards from the top | Seed | Original declaration | Preferred declaration |
| --- | --- | --- | --- |
| Dino, Ptera | 15040 | Ptera, miss | Dino, hit |
| Ptera, Dino | 25074 | Ptera, hit | Dino, miss |
| Ptera, Velo | 15040 | Velo, miss | Velo, miss |

On a hit the top card reaches the hand. On a miss it goes to the
Graveyard. The last case leaves Dino just outside the active deck.
Dropping `--prefer-dino` on the edited build must fail on the declared
ID. Dropping `--threshold 25` must fail at 20 cards.

The preference grows the search from 468 to 560 bytes and moves it
to 0x02391590. The main rules move to 0x0239480C. The threshold
change keeps the 36-byte callback in place. Restore 20 and 0, run
`ninja sha1 mod`, then `python tools/check_oath.py build/eur/mod`.

#### Play Archfiend's Oath from the shop

Give Narumi one copy and change her decision on turn 1. Start with the
original sources and a new export path. Keep your own configure options
and any earlier deck edits separate.

```sh
ninja sha1
python tools/deck.py export extract/eur/files/Data_arc_pac/deck.pac extract/eur_pac/Data_arc_pac/bin2/card_intid.bin extract/eur_pac/oath.jsonl
python tools/configure.py eur --decks extract/eur_pac/oath.jsonl
ninja pac-sha1
```

1. In `rpg024_8_narumi.ydc` in the JSONL, change only `main[21]` from
   `"0x20A0"` to `"0x169D"`. Leave the second Fossil Dig at index 22.
2. In [story_duel.c](../src/main/story_duel.c), temporarily set
   `gDuelSetup.firstTurn = 1;` and `gDuelSetup.shuffleSeed = 74;`
   in place of the reads at offsets 0x12 and 0x16. These affect other
   story duels too. Keep the read between them.
3. In [duel_ai_oath.c](../src/ov005/duel_ai_oath.c), set
   `AI_OATH_DECK_THRESHOLD` to 35. Leave the preferred ID at 0.

```sh
ninja mod pac
python tools/check_oath_duel.py build/eur/mod build/eur/pac/yugioh2011_eur.nds --fixed --outcome miss
python tools/check_melonds_shop.py /path/to/melonDS.exe build/eur/mod --oath-rom build/eur/pac/yugioh2011_eur.nds --first-spell oath-miss
```

The [ARM check](../tools/check_oath_duel.py) compares the whole PAC
ROM to the matching mod ROM with just that slot changed. It follows
the shop scripts through deck loading, supplies the starting side and
shuffle seed at the recording boundary and declines response prompts.
`--fixed` also verifies the two settings read from the story setup.
The AI plays Oath in zone 7 with 34 cards left. Playing the spell
and paying for its effect are separate decisions.

Rebuild both targets after each edit. Use the same hand and change
`--outcome` to match the row. The preferred ID is in
[duel_ai_effect_targets.c](../src/ov005/duel_ai_effect_targets.c)
and the keep switch is in [duel_oath.c](../src/ov003/duel_oath.c).

| Threshold | `AI_OATH_PREFERRED_CID` | `OATH_KEEP_MISS_ON_TOP` | Outcome | Narumi's LP | Jurassic World |
| --- | --- | --- | --- | --- | --- |
| 34 | 0 | 0 | `pass` | 8000 | Still on top, no payment |
| 35 | 0 | 0 | `miss` | 7500 | Graveyard |
| 35 | 0 | 1 | `keep` | 7500 | Revealed and still on top |
| 35 | 6823 | 0 | `hit` | 7500 | Sixth card in hand |

For the last row, use `--first-spell oath-hit` with the same Windows
melonDS command. The isolated English save starts in the shop. Check
the declaration of Jurassic World, its reveal, six cards in hand,
33 left in the deck and an empty Graveyard. With the original chooser,
the ARM run named Jurrac Iguanon and a melonDS run named Jurrac Guaiba.
The shuffle seed fixes the deal. The miss check in melonDS accepts
different wrong names and requires Jurassic World in the Graveyard.
A correct guess cannot serve as a miss. The pass and keep rows were
checked in ARM only.

Restore both story reads, the threshold of 20, both zero settings
and the original Fossil Dig. Run `ninja sha1 mod pac-sha1`, then
restore your original configure options and check the base again.

#### Change how many cards Graceful Charity draws

Set `GRACEFUL_CHARITY_DRAW` in
[duel_draw_counts.c](../src/ov003/duel_draw_counts.c) to 2. This changes
both the minimum deck size for activation and the number of cards drawn.
The other 188 rows stay identical. Keep the table sorted by unsigned card
ID. The count is signed. A negative count checks the opposite player's
deck. Cards missing from the table may have a dynamic count.

The [activation check](../src/ov003/duel_draw_check.c) rejects zero,
combines the source side with the target flip and calls `Duel_CanDraw`.
The [permission check](#require-more-cards-to-activate-graceful-charity)
and the [dynamic count lookup](#refill-to-one-card-with-card-of-sanctity) link from C.
Only the values 2 and 3 have been tested here for Charity. The positive
halfword guard checks storage limits, not the safety of a larger hand.

```sh
ninja sha1 shift-ov003
python tools/check_draw_counts.py build/eur build/eur/shift-ov003
# In src/main/story_duel.c temporarily replace the firstTurn read
# with gDuelSetup.firstTurn = 0; for both runs.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-draw 3
# Set GRACEFUL_CHARITY_DRAW to 2.
ninja mod
python tools/check_draw_counts.py build/eur/mod --charity-draw 2
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-draw 2
# Restore 3 and gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);
ninja sha1 mod
```

The Windows shop check uses an isolated English save and a test deck of
40 copies of Graceful Charity against Narumi. After the opening draw,
activating the spell leaves five cards in hand. Compare the screen when
the game asks which cards to discard.

| Draw count | Cards in hand | Cards left in deck | Discards requested | Hand arrows |
| --- | --- | --- | --- | --- |
| 3 | 8 | 31 | 2 | Visible |
| 2 | 7 | 32 | 1 | Hidden |

With three draws, the test selects both discards and checks the
[return to the field](#keep-two-of-graceful-charitys-three-draws).
With two draws, it stops at the prompt unless you also supply the
[updated card description](#match-the-description-to-the-draw-count).
The resolver calculates the discard request separately. Other cards
in hand can affect it.

#### Block an AI Gemini summon

To let the AI summon Phantom Dragonray Bronto from the hand but
prevent its second Normal Summon, set `DUEL_AI_SKIP_GEMINI_CID`
to `0x1CAB` in [duel_gemini_summon.c](../src/ov003/duel_gemini_summon.c).
Leave the overlay 5 settings at their defaults. Zero restores the
original rule.

`Duel_CanGeminiSummon` checks the remaining Normal Summon count.
The edit then rejects the physical CID only for an AI controller.
Other controllers and direct queries to `Duel_CheckGeminiSummonZone`
keep the original rules. This matters because the AI has another
chance to summon after combat.

Use the [Bronto duel](#skip-a-second-gemini-summon) below. Run the
original controls and use the same test deck, first turn and seed.
In step 2 use only the edit above. After building, run this check
instead of the one for the search exclusion.

```sh
python tools/check_attack_target.py build/eur/mod --fixed-deal --summon block-bronto --deck-rom build/eur/pac/yugioh2011_eur.nds --save ../block-bronto.sav
```

Open the PAC ROM with a private copy of that save. After the second
hit, check Bronto again at the player's next draw. The two search
edits and this action edit produce the same damage.

| Setting | Second summon | Player LP | Bronto ATK at turn five |
| --- | --- | ---: | ---: |
| Original | Before combat | 5900 | 2300 |
| Either overlay 5 search edit | After combat | 6700 | 2300 |
| Overlay 3 action edit | None through the next draw | 6700 | 1500 |

The edited PAC ROM in melonDS 1.1 showed 7900 LP after the first
hit, then 6700 LP and 1500 ATK at the turn five draw. The other
rows are ARM controls for this change. The deck and deal are
prepared for this example.

See [ARM controls](testing.md#gemini-summon-search) for the controller
and field cases, and [the link checks](dsd_fixes.md#gemini-summon-actions)
for the moved code. Set the CID back to zero and restore the deck
row and both story assignments. Run `ninja mod sha1 pac-sha1` before
restoring your configure options.

#### Change the hand simulation flags

Set `AI_HAND_SIMULATION_FLAGS` in
[duel_ai_hand_summon.c](../src/ov005/duel_ai_hand_summon.c)
to 2 to change which simulations run before Narumi picks a monster.
The setting affects alternate slots and single-card previews.
Ordinary slots still pass 6. Leave the other AI settings unchanged.

Zero uses the engine default, normally 3. It does not turn off
simulation. The setting accepts 0 through 7. Only 0 and 2 have
been checked through the turn below.

```sh
ninja sha1
python tools/check_attack_target.py build/eur --summon guaiba
# Set AI_HAND_SIMULATION_FLAGS to 2.
# In story_duel.c set firstTurn to 0 and shuffleSeed to 44967.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --summon phases-2 --save ../phases.sav
# Check the turn in melonDS before restoring all three settings.
ninja sha1 mod
```

Use a new save path and the [shop setup](#choose-the-defender-for-an-ai-attack).
Special Summon Gilasaurus, Normal Summon Skull Servant and end the
turn. With the original AI, Guaiba destroys Gilasaurus for 300 damage.
With 2, Narumi summons Dino. Check the name because both monsters
have 1700 ATK. In melonDS Dino attacked Gilasaurus and the player
started turn three with Skull Servant and 7700 LP. The
[ARM test](testing.md#hand-simulation-flags) checks that the AI
still proposes Guaiba and stops at Dino's summon.

#### Lower the level check for hand action 2

In [duel_ai_hand_action.c](../src/ov005/duel_ai_hand_action.c),
`AI_HAND_ACTION_MIN_LEVEL` sets the lowest printed level the AI
will consider for action 2. Try 4 instead of 5. The accepted range
is 1 through 12. Leave the other summon settings at their defaults.

```sh
ninja sha1
python tools/check_attack_target.py build/eur --summon level-5
# Set AI_HAND_ACTION_MIN_LEVEL to 4.
ninja mod
python tools/check_attack_target.py build/eur/mod --summon level-4
# Restore 5.
ninja sha1 mod
```

This changes one byte at 0x0230CA44. The AI now estimates ATK
when asked to preview action 2 for either level 4 monster in the
[hand test](testing.md#hand-action-level-and-tributes). It still
checks the action mask, source and tribute options. The engine's
summon rules and the monster summoned in this turn stay the same.

#### Restrict a single-card summon preview

In [duel_ai_hand_summon.c](../src/ov005/duel_ai_hand_summon.c),
`AI_HAND_PREVIEW_ACTIONS` selects which actions the AI can try
when previewing a hand slot without a specific action. The default
7 enables all three bits. Set it to 5 to skip action 1. Keep all
other summon settings at their defaults.

```sh
ninja sha1
python tools/check_attack_target.py build/eur --summon preview-7
# Set AI_HAND_PREVIEW_ACTIONS to 5.
ninja mod
python tools/check_attack_target.py build/eur/mod --summon preview-5
# Restore 7.
ninja sha1 mod
```

The preview tries actions in descending order. An explicit request
for action 0, 1 or 2 always selects just that bit. Every other
request, including −1, uses the configured mask. Action 1 requires
zero estimated tributes and a zero plan CID. By default, action 2 requires
level 5 or higher. Action 0 needs a plan CID. Other checks can
still reject an action.

In the [two-card test](testing.md#single-card-summon-preview),
only action 1 supplies an attack estimate. The edit changes a single
byte at 0x0230E86E. It affects calls to `DuelAI_PreviewHandSummon`.
The ordinary turn search still summons Apocatequil. A visible
change during normal play has yet to be demonstrated.

#### Break a tie between alternate summons

Enable `AI_LAST_ALTERNATE_ON_TIE` in
[duel_ai_hand_options.c](../src/ov005/duel_ai_hand_options.c) to
keep the later hand slot when the highest alternate priorities tie.
The original keeps the first. Leave the other summon settings at
their defaults. The switch applies to any tied cards in this search.

Each pair of bits describes one hand slot. The even bit lets the
AI consider the card. The odd bit changes the simulation argument
from -1 to 0. When all counted alternatives have priorities above 1,
the AI keeps only the highest alternate. A nonpositive priority
clears the alternatives above 1. A priority of 1 is skipped without
counting or clearing that bit. The ordinary options always survive.

Start with the unmodified sources. Both [ARM checks](testing.md#alternate-summon-ties)
can supply the test deck in memory.

```sh
ninja sha1
python tools/check_attack_target.py build/eur --summon alternate-first
# Set AI_LAST_ALTERNATE_ON_TIE to TRUE.
ninja mod
python tools/check_attack_target.py build/eur/mod --summon alternate-last
```

With this deal, Narumi originally summons Apocatequil. The edited
search chooses Phantom Skyblaster and activates its effect. The
[code change](dsd_fixes.md#alternate-summon-options) affects just
one byte of overlay 5.

To watch the result, use fresh paths for the deck file and save.

```sh
python tools/deck.py export extract/eur/files/Data_arc_pac/deck.pac extract/eur_pac/Data_arc_pac/bin2/card_intid.bin ../tie.jsonl
```

1. In `rpg024_8_narumi.ydc`, replace `main` with 20 copies of
   `"0x21B9"` followed by 20 of `"0x1CD8"`. Empty `extra` and `side`.
2. In [story_duel.c](../src/main/story_duel.c) replace the assignments
   reading 0x12 and 0x16 with `gDuelSetup.firstTurn = 0;` and
   `gDuelSetup.shuffleSeed = 44967;`. Keep the tie switch on.
3. Preserve any other configure options.

```sh
python tools/configure.py eur --decks ../tie.jsonl
ninja mod pac
python tools/check_attack_target.py build/eur/mod --fixed-deal --summon alternate-last --deck-rom build/eur/pac/yugioh2011_eur.nds --save ../tie.sav
```

Open the PAC ROM with a private copy of the save in melonDS. Duel
Narumi at the shop, Special Summon Gilasaurus, Normal Summon Skull
Servant and end the turn. In melonDS Narumi summoned Phantom
Skyblaster with 1100 ATK in the center. A Skyblaster Token with
500 ATK and 500 DEF appeared beside it before battle.

Restore the switch to `FALSE`, both story assignments and the
original configure options without the test deck. Run
`ninja sha1 mod pac-sha1` after restoring the deck or `ninja sha1 mod`
if you only used the in-memory checks.

#### Choose the last copy in hand

Set `AI_PREFER_LAST_HAND_COPY` to `TRUE` in
[duel_ai_hand_options.c](../src/ov005/duel_ai_hand_options.c) to make
the AI consider the last occurrence of each card ID during an
unrestricted summon search. Leave the other summon settings at their
defaults. This changes which physical card the AI tries. It still
evaluates a single copy per ID and can reject that copy.

```sh
ninja sha1
python tools/check_attack_target.py build/eur --summon double
# Change AI_PREFER_LAST_HAND_COPY from FALSE to TRUE.
ninja mod
python tools/check_attack_target.py build/eur/mod --summon last-copy
# Restore FALSE.
ninja sha1 mod
```

The [ARM check](testing.md#hand-copy-selection) supplies the same
mixed deck as the Double Summon test in memory. Narumi takes
Gem-Knight Garnet from hand slot 4 instead of 0. Both copies have
the same appearance and stats. Use the recorded hand command and
instance number to tell them apart. Jurrac Guaiba stays eligible
and battle begins at update 308 in both runs.

A filter or a nonnegative slot request preserves the first-copy
check. In particular, asking for a later duplicate does not make
it eligible. The search examines at most 60 slots. See the
[relocation checks](dsd_fixes.md#hand-option-builder-growth) before
changing the size of this code.

#### Preview a second Normal Summon

Set `AI_PREVIEW_DOUBLE_SUMMON` to `TRUE` in
[duel_ai_summon.h](../include/ov005/duel_ai_summon.h) to let the AI
plan a summon from hand before Double Summon resolves. Keep the
other summon settings at their defaults. The switch is off in BYYP.

The [rule](../src/ov005/duel_ai_double_summon.c) checks that the
normal allowance is spent. The original search then asks which
actions are available **now**. Garnet and Guaiba have no extra
summon source, so [the availability check](../src/ov003/duel_summon_actions.c)
returns zero for both. Raising the threshold cannot give them a plan.

The [preview](../src/ov005/duel_ai_summon_search.c) passes a filter
for hand zone 11 and action 0x10. The [AI selector](../src/ov005/duel_ai_summon_actions.c)
uses the base action mask for that simulation. The spell must still
resolve before the ordinary search can use the second summon.
Chain Summoning retains the original filter. The player rules stay
unchanged.

Start with the unmodified sources and use a fresh deck file and save.

```sh
ninja sha1
python tools/check_attack_target.py build/eur --summon double
python tools/deck.py export extract/eur/files/Data_arc_pac/deck.pac extract/eur_pac/Data_arc_pac/bin2/card_intid.bin ../double.jsonl
```

1. In `rpg024_8_narumi.ydc`, set `main` to 15 copies of `"0x1C33"`,
   then 10 of `"0x20CD"`, then 15 of `"0x22BD"`. Empty `extra` and
   `side`. This artificial deck makes the hand reproducible.
2. Enable the switch. In [story_duel.c](../src/main/story_duel.c),
   replace the assignments reading offsets 0x12 and 0x16 with
   `gDuelSetup.firstTurn = 0;` and `gDuelSetup.shuffleSeed = 44967;`.
3. Preserve any other configure options.

```sh
python tools/configure.py eur --decks ../double.jsonl
ninja mod pac
python tools/check_attack_target.py build/eur/mod --fixed-deal --summon preview-double --deck-rom build/eur/pac/yugioh2011_eur.nds --save ../double.sav
```

The [ARM test](testing.md#double-summon-activation) follows activation,
resolution and both summons. For the screen check, run the PAC ROM
with a private copy of the save in melonDS. Duel Narumi at the shop.
Special Summon Gilasaurus, Normal Summon Skull Servant and end the turn.
In melonDS Narumi summoned Gem-Knight Garnet, activated Double
Summon and summoned Jurrac Guaiba. Both monsters were on the field
before battle with 1900 and 1700 ATK respectively.

Restore `FALSE`, the two original assignments and the original configure
options without the test deck. Run `ninja sha1 mod pac-sha1`.
See [the call checks](dsd_fixes.md#summon-action-masks) for code growth.

#### Raise the extra summon threshold

In [duel_ai_double_summon.c](../src/ov005/duel_ai_double_summon.c),
`AI_EXTRA_SUMMON_MINIMUM` sets the lowest signed value that lets the AI
look for a useful extra Normal Summon. The original minimum is 1.
[Chain Summoning](../src/ov005/duel_ai_chain_summoning.c) checks the
active side first, then uses the same rule. This edit affects both cards.

```sh
ninja sha1
python tools/check_attack_target.py build/eur --summon immediate
# Change AI_EXTRA_SUMMON_MINIMUM from 1 to 129.
ninja mod
python tools/check_attack_target.py build/eur/mod --summon extra-129
# Restore 1.
ninja sha1 mod
```

The [prepared duel](testing.md#extra-summon-rules) gives Narumi a value
of 128. At 129 the rule skips both immediate searches after summoning
Bronto. Neither original search found a plan, so battle still starts
at update 300. This tests when the AI considers an extra summon.
For a successful activation, use the [mixed deck preview](#preview-a-second-normal-summon).

The comparison reads signed bits 12 through 21 of the word at
`0x022C3DD8 + side * 0x1A0` in the matching link. The meaning of the
value is open. The supported minimum range is 1 through 511. The
example changes only the byte at 0x02328D3A in overlay 5. Larger
constants can change code size and need separate relocation checks.

#### Skip field simulations in immediate searches

Set `AI_IMMEDIATE_HAND_ONLY` to `TRUE` in
[duel_ai_summon_search.c](../src/ov005/duel_ai_summon_search.c).
Keep `AI_SUMMON_HAND_ONLY` at `FALSE`. The first switch affects queries
that return a plan in one call. The second controls the ordinary
search across turn updates.

```sh
ninja sha1
python tools/check_attack_target.py build/eur --summon immediate
# Enable AI_IMMEDIATE_HAND_ONLY.
ninja mod
python tools/check_attack_target.py build/eur/mod --summon immediate-hand
# Restore FALSE before the matching and shift checks.
ninja sha1 mod shift-ov005
```

The [ARM check](testing.md#immediate-summon-search) prepares a shop
duel with Double Summon and Phantom Dragonray Bronto. Narumi summons
Bronto from the hand. The original Double Summon rule then simulates
a second summon in zone 2 twice, rejecting it each time. The edit
skips both simulations. Narumi still enters battle at the same time.

To see a different decision, the check also calls the automatic
wrapper directly on a turn-four field. The original returns a plan
for zone 2. The edit returns no plan. This second call is staged.
Narumi's regular turn can still summon Bronto again.

#### Limit the turn search to the hand

Set `AI_SUMMON_HAND_ONLY` to `TRUE` in
[duel_ai_summon_search.c](../src/ov005/duel_ai_summon_search.c)
to exclude **all** Gemini monsters from this search for a second
Normal Summon. The field step receives
mode 1 and returns immediately. The next update still considers
the hand. Leave `AI_SUMMON_AUTO_ACTIONS` at `0xFFFF`. This asks
the initializer to derive the available actions from the field.
Clearing a bit in that constant would bypass the calculation.

Use the [Bronto duel](#skip-a-second-gemini-summon) below, including
the original ARM controls, deck edit and fixed deal. In step 2 apply
only the switch above. Leave both CID exclusions at zero. After
`ninja mod pac`, replace the edited ARM command with this one.

```sh
python tools/check_attack_target.py build/eur/mod --fixed-deal --summon hand-only --deck-rom build/eur/pac/yugioh2011_eur.nds --save ../hand-only.sav
```

Play the same turns with that save. Both edits delay Bronto's
second summon. It attacks with 1500 ATK and leaves the player at
6700 LP. **Watch Main Phase 2 as well.** With the switch enabled
in melonDS, Narumi summons Bronto again after combat. It reaches
2300 ATK before the next draw. Neither edit bans the summon.

To distinguish the two edits, the
[ARM check](testing.md#gemini-summon-search) also calls the field
search directly. Bronto remains eligible with this switch. The
synchronous caller at 0x0230EA28 passes its own mode and is
unchanged. This setting does not restrict human players.

Restore `AI_SUMMON_HAND_ONLY` to `FALSE`, the original deck row
and both story assignments before running `ninja mod sha1 pac-sha1`.
Restore your configure options.

#### Skip a second Gemini summon

To keep an AI-controlled Phantom Dragonray Bronto at 1500 ATK
through its attack on Skull Servant,
set `AI_GEMINI_EXCLUDE_CID` to `0x1CAB` in
[duel_ai_gemini.c](../src/ov005/duel_ai_gemini.c). This excludes
the physical card from the AI's search for a second Normal Summon
on the field. The initial summon from the hand, player choices and
card effect stay intact. Zero disables the exclusion. The rule applies
to either side when the AI starts evaluating a zone.

**Reproduce the difference.** Start with the unmodified sources.
The two ARM controls supply the same test deck in memory.

```sh
ninja sha1 shift-ov005
python tools/check_attack_target.py build/eur --summon bronto
python tools/check_attack_target.py build/eur/shift-ov005 --summon bronto
python tools/deck.py export extract/eur/files/Data_arc_pac/deck.pac extract/eur_pac/Data_arc_pac/bin2/card_intid.bin ../decks.jsonl
```

1. In `rpg024_8_narumi.ydc`, replace `main` with 35 copies of
   `"0x0FA7"` (Blue-Eyes White Dragon) followed by five copies of
   `"0x1CAB"`. Empty `extra` and leave `side` empty. This artificial
   deck gives Narumi just one low-level monster through turn four.
2. Apply the exclusion above. Use the [shop setup](#choose-the-defender-for-an-ai-attack)
   with first turn 0 and seed 44967 in `story_duel.c`. Leave the hand
   search and attack settings at their defaults.
3. Preserve existing configure options and pick a fresh save path.

```sh
python tools/configure.py eur --decks ../decks.jsonl
ninja mod pac
python tools/check_attack_target.py build/eur/mod --fixed-deal --summon skip-bronto --deck-rom build/eur/pac/yugioh2011_eur.nds --save ../bronto.sav
```

Run the PAC ROM in melonDS with a private copy of that save. Special
Summon Gilasaurus, Normal Summon Skull Servant and end the turn.
Bronto destroys Gilasaurus on turn two, leaving 7900 LP. End turn
three without playing a card. Watch the attack on Skull Servant.

| AI field search | Bronto ATK | Second hit | Player LP |
| --- | ---: | ---: | ---: |
| Original | 2300 | 2000 | 5900 |
| Exclude Bronto | 1500 | 1200 | 6700 |

The [ARM check](testing.md#gemini-summon-search) covers both rows
with the same card instance. It also checks the second summon
after combat in Main Phase 2 with the exclusion enabled. In
melonDS the edited ROM showed 1500 ATK during the attack and
6700 LP after the hit. The edit grows the
function by 12 bytes and the aligned overlay by 32. See
[the call checks](dsd_fixes.md#gemini-summon-search-growth) before
combining edits that change size. Restore the original deck row, set
the exclusion back to zero, restore both story assignments and run
`ninja mod sha1 pac-sha1`. Restore your configure options.

#### Exclude one hand summon

To let Narumi keep Jurrac Dino even when Guaiba wins the comparison,
set `AI_HAND_SUMMON_EXCLUDE_CID` to `0x20CD` in
[duel_ai_hand_summon.c](../src/ov005/duel_ai_hand_summon.c).
Use the physical source CID. Zero disables the exclusion. The AI
still simulates the card. Only the hand search skips submitting
that result to the shared plan selector. The separate search for a
second summon of a Gemini monster on the field keeps its own call.

Use the [shop setup](#choose-the-defender-for-an-ai-attack) with
the original attack and score settings. Keep the two story assignments
unchanged for the first three commands. Pick a fresh save path.

```sh
ninja sha1 shift-ov005
python tools/check_attack_target.py build/eur --summon guaiba
python tools/check_attack_target.py build/eur/shift-ov005 --summon guaiba
# Set AI_HAND_SUMMON_EXCLUDE_CID to 0x20CD and fix first turn and seed to 0 and 44967.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --summon exclude-guaiba --save ../hand.sav
# After the emulator test restore 0 and the two original story assignments.
ninja sha1 mod
```

In melonDS use the edited ROM with a private copy of that save.
Special Summon Gilasaurus, Normal Summon Skull Servant and end the
turn. Look for Jurrac Dino on turn two. It destroys Gilasaurus,
leaving Skull Servant and 7700 LP. The [ARM check](testing.md#ai-summon-comparison)
also distinguishes a missing proposal from a rejected one.

The exclusion applies to both sides and both callers of the hand
search. Other ways to summon the same card remain available. This
deal has no Gemini monster on the opponent's field. It exercises
entry to the field search without a field proposal. The example
grows the function by 12 bytes and the aligned overlay by 32.
See [the relocation checks](dsd_fixes.md#hand-summon-search-growth)
before combining it with another size change.

#### Ignore a value gain in the summon search

Set `AI_SUMMON_IGNORE_VALUE` to `TRUE` in
[duel_ai_summon.c](../src/ov005/duel_ai_summon.c).
Keep `AI_VALUE_GAIN_FLAG` at `HIGHER_VALUE` in the
[shared comparator](#change-an-ai-summon-on-a-tied-field-score).
The comparison still reports a value gain as bit 4. Only the
restricted branch of `DuelAI_TrySaveSummonPlan` stops accepting it.
Other accepted bits can still replace the plan. The rule applies
to both callers and either player, including comparisons with
unequal scores.

Start with the unmodified sources. For the edit, follow the
[shop duel setup](#choose-the-defender-for-an-ai-attack) and use
a fresh save path.

```sh
ninja sha1 shift-ov005
python tools/check_attack_target.py build/eur --summon guaiba
python tools/check_attack_target.py build/eur/shift-ov005 --summon guaiba
# Set AI_SUMMON_IGNORE_VALUE to TRUE and fix the first turn and seed to 0 and 44967.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --summon local-dino --save ../local-dino.sav
python tools/check_ai_candidate_cids.py build/eur/mod
# Restore FALSE and the two story assignments.
ninja sha1 mod
```

With Gilasaurus and Skull Servant on the player's field, Narumi
summons Jurrac Dino instead of Guaiba. Either monster attacks
Gilasaurus for 300 damage. The [ARM check](testing.md#ai-summon-comparison)
distinguishes the two edits even though the same monster appears
on screen. It also exercises both players, the two special scores
and the effect of Frozen Soul.

#### Change an AI summon on a tied field score

In [duel_ai_compare.c](../src/ov005/duel_ai_compare.c), change
`AI_VALUE_GAIN_FLAG` from `HIGHER_VALUE` (4) to `MORE_MONSTERS` (2).
This merges two signals for all 62 calls to the comparator. A higher
simulation value now sets the same bit as a larger monster count.
The rule applies whenever the comparison reaches the value check,
including when the candidate has a higher field score.

For a reproducible duel, use the [fixed deal and shop
setup](#choose-the-defender-for-an-ai-attack) with the original
defender preference. Start with the unmodified sources.

```sh
ninja sha1 shift-ov005
python tools/check_attack_target.py build/eur --summon guaiba
python tools/check_attack_target.py build/eur/shift-ov005 --summon guaiba
# Set the flag to MORE_MONSTERS and fix the first turn and seed to 0 and 44967.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --summon dino --save ../summon.sav
python tools/check_ai_candidate_cids.py build/eur/mod
# Restore the flag and both story assignments.
ninja sha1 mod
```

Use a new save path. Before restoring the sources, run the edited ROM
in melonDS with a private copy of that save. Special Summon Gilasaurus,
Normal Summon Skull Servant and end the turn. Watch the first summon
on turn two. Both Jurrac Dino and Jurrac Guaiba have 1700 ATK, so
check the monster itself. Both destroy Gilasaurus and leave 7700 LP.
The edited run in melonDS showed Jurrac Dino in the middle zone.

In the [ARM trace](testing.md#ai-summon-comparison) both options score
1700. The proposed replacement increases the value from 2800 to 4500.
Narumi's mask accepts bit 4 and ignores bit 2. The original result
of 6 replaces Dino with Guaiba. The edited result of 2 keeps Dino.
Other callers may use different masks or weight the flags numerically.

#### Try Pyramid Energy first in battle simulations

Set `AI_PYRAMID_ENERGY_FIRST` to 1 in
[duel_ai_candidate_cids.c](../src/ov005/duel_ai_candidate_cids.c).
When the AI adds Pyramid Energy (0x153D) to its list, the previous
first card moves to the free slot. For example, adding it after A
and B yields Pyramid Energy, B, A. Repeated IDs keep their slots.
A full list still rejects a new card. The hand stays in its original
order. Every reader of this shared list sees the new order.

```sh
ninja sha1 shift-ov005
python tools/check_ai_candidate_cids.py build/eur build/eur/shift-ov005
# Set AI_PYRAMID_ENERGY_FIRST to 1.
ninja mod
python tools/check_ai_candidate_cids.py build/eur/mod --pyramid-first
python tools/check_speed_spells.py build/eur/mod
# Restore AI_PYRAMID_ENERGY_FIRST to 0.
ninja sha1 mod
```

The [ARM test](testing.md#ai-candidate-order) prepares a hand with
Karakuri Gold Dust first and Pyramid Energy second. The linked hand
scan admits both cards. With equal supplied battle scores, the
comparison retains Karakuri Gold Dust originally and Pyramid Energy
after the edit. A higher score wins in either order. This tests the
retained plan with controlled scores. It does not show that a live
duel produces a tie or that the AI plays the card.

#### Keep one Speed Counter in reserve for the AI

Set `AI_KEEP_SPEED_COUNTER` to 1 in
[duel_ai_speed_counters.c](../src/ov005/duel_ai_speed_counters.c).
The AI now requires one counter left over when a Speed Spell has a
positive cost. A spell with a minimum and no cost still needs just
its minimum. The check caps projected balances at 12, so a cost of
12 can never leave a counter in reserve. The [game rules and
payment](#edit-speed-spell-requirements-and-costs) stay unchanged.

```sh
ninja sha1 shift-ov005
python tools/check_speed_spells.py build/eur build/eur/shift-ov005
# Set AI_KEEP_SPEED_COUNTER to 1, keeping the original card table.
ninja mod
python tools/check_speed_spells.py build/eur/mod --ai-reserve 1
# Restore AI_KEEP_SPEED_COUNTER to 0.
ninja sha1 mod
```

With two copies of Vision Wind in hand, the original AI hand query
finds both at two counters. With the edit it finds none at two and
both at three. The effect still requires a valid target. A separate
AI scan builds the following list from a hand of Vision Wind,
Limiter Removal and Speed Energy.

| Balance | Original candidates | With reserve |
| --- | --- | --- |
| 1 | None | None |
| 2 or 5 | Speed Energy | Speed Energy |
| 6 | Limiter Removal, Speed Energy | Speed Energy |
| 7 or 12 | Limiter Removal, Speed Energy | Limiter Removal, Speed Energy |

Vision Wind is filtered out earlier in that scan. The [ARM
check](testing.md#speed-spell-counters) observes these lists and
the effect of gaining a counter. The final choice in a Turbo Duel
remains unverified.

#### Edit Speed Spell requirements and costs

In [card_lists.c](../src/main/card_lists.c), set `VISION_WIND_COST`
to 1 and `SYNCHRO_RETURN_MINIMUM` to 2. Each accepts 0 through 12.
The two signed bytes in a [SpeedSpellRecord](../include/card_lists.h)
have different jobs. Both limit activation. Only the second is
subtracted. The last two bytes identify the source Spell, if any.

| Spell | Original | Edited | Balance after payment from 12 |
| --- | --- | --- | --- |
| Vision Wind (0x0DAD) | Needs and spends 2 | Needs and spends 1 | 10 becomes 11 |
| Synchro Return (0x0DB2) | Needs 3, spends 0 | Needs 2, spends 0 | Stays at 12 |
| Speed Energy (0x0DB3) | Needs 2, spends 1 | Unchanged | AI threshold checked only |

```sh
ninja sha1 shift-ov003
python tools/check_speed_spells.py build/eur build/eur/shift-ov003
# Change the two constants as above.
ninja mod
python tools/check_speed_spells.py build/eur/mod --wind-cost 1 --return-minimum 2
# Restore 2 for Vision Wind and 3 for Synchro Return.
ninja sha1 mod
```

The [ARM check](testing.md#speed-spell-counters) supplies a valid
target for each spell. With one counter, only the edited Vision Wind
passes. With two counters, the edit also makes Synchro Return
available. Neither spell can use Dark Magician as its target in
these setups. The edit leaves printed descriptions unchanged.
The test exercises the AI's counter check without predicting its move.

#### Waive the cost of Card of Sanctity

Set `SANCTITY_SKIP_COST` to 1 in
[duel_activation_cost.c](../src/ov003/duel_activation_cost.c).
This changes the effect with ID 0x1567. Both the activation check
and the payment callback consult the same rule. The original deck
minimum still applies. The spell draws only enough cards to reach
two in hand. With five remaining cards it draws none. The card
description is unchanged.

```sh
ninja sha1 shift-ov003
python tools/check_draw_counts.py build/eur build/eur/shift-ov003 --sanctity-field required
# Set gDuelSetup.firstTurn = 0; temporarily in src/main/story_duel.c.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --sanctity-hand 2
# Set SANCTITY_SKIP_COST to 1.
ninja mod
python tools/check_draw_counts.py build/eur/mod --sanctity-free
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --sanctity-free
# Restore 0 and gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);
ninja sha1 mod
```

With the default rule, set one copy before activating the next.
Five cards are banished and two are drawn. With the waiver, activate
the first copy directly. Five cards stay in hand, 34 stay in the deck
and the spell goes to the Graveyard.

Event 0x25 still waives the cost. For other events a Trap effect
can inherit a waiver from its registered instance. The instance must
be a Normal Trap copier or a general effect copier, and the active
effect must itself be outside the Normal Trap copier list. See the
[card predicates](../src/main/card_lists.c) and the
[call sites](dsd_fixes.md#activation-cost-exemptions).

#### Activate Card of Sanctity with an empty field

Set `SANCTITY_REQUIRE_FIELD` to 0 in
[duel_sanctity_check.c](../src/ov003/duel_sanctity_check.c).
The spell can now activate directly from the opening hand. It still
needs at least one other hand card and two cards in the deck. Other
field cards must still be eligible for banishment. Leave the
[refill size](#refill-to-one-card-with-card-of-sanctity) at two.
The printed card text stays unchanged.

```sh
ninja sha1 shift-ov003
python tools/check_draw_counts.py build/eur build/eur/shift-ov003 --sanctity-field required
# Set gDuelSetup.firstTurn = 0; temporarily in src/main/story_duel.c.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --sanctity-hand 2
# Change SANCTITY_REQUIRE_FIELD from 1 to 0.
ninja mod
python tools/check_draw_counts.py build/eur/mod --sanctity-field optional
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --sanctity-hand 2 --sanctity-empty
# Restore 1 and gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);
ninja sha1 mod
```

With 40 copies in a temporary save, the first menu originally offers
only Set. Set one copy and activate another. With the edit, choose
Activate on the first copy. Both paths banish five cards, leave the
spell in the Graveyard and finish with two cards in hand and 32 in
the deck. Only the original path needs a field card.

The [cost](../src/ov003/duel_sanctity_cost.c) first requests a transfer
for the player's field excluding the activating slot, even if the
field is empty. The next step removes hand index zero until the hand
is empty. An empty command queue alone does not establish that the
transfer finished. The ARM check waits for the banished count to
advance and checks each instance. The synthetic hand has five cards
in both runs, so the control with an extra field card banishes six.

The [hand counters](../src/ov003/duel_hand_cost.c) preserve an unusual
comparison. One searches for the source instance. The other compares
the low 14 bits of each hand entry (the card ID) with that instance
before checking eligibility. The original Thumb code makes this
distinction at 0x021F0192.

With the edit, the activation check shrinks from 180 to 172 bytes
and moves to 0x0226C210 on the mod link. The payment function stays
at 0x021E8C40.

#### Set the deck minimum for Card of Sanctity

Edit [duel_sanctity.h](../include/ov003/duel_sanctity.h). The two
settings control different stages of the spell.

| Setting | Default | When the game reads it |
| --- | ---: | --- |
| `SANCTITY_MIN_DECK` | 2 | The activation check asks whether the player can draw this many cards before paying. |
| `SANCTITY_HAND_SIZE` | 2 | The draw resolver refills the recipient's hand to this size after payment. |

The refill can be 1 or 2. Choose a minimum from the refill size
through 60. The compiler rejects a smaller reserve than the maximum
refill. Keep `SANCTITY_REQUIRE_FIELD` at 1 for the examples below.
The change is local to [this spell's activation check](../src/ov003/duel_sanctity_check.c).
The shared draw permission, cost and printed text stay unchanged.

**Use the last card.** Change the refill to 1 first. With the original
minimum the spell still needs two cards left in the deck. Lowering
the minimum to 1 allows a player with one card left to pay and draw
that card. An empty deck still blocks activation.

```sh
ninja sha1
# Set SANCTITY_HAND_SIZE to 1.
ninja mod
python tools/check_draw_counts.py build/eur/mod --sanctity-field required --sanctity-hand 1
# Also set SANCTITY_MIN_DECK to 1.
ninja mod
python tools/check_draw_counts.py build/eur/mod --sanctity-field required --sanctity-hand 1 --sanctity-min 1
# Restore both settings to 2.
ninja sha1 mod
```

The ARM check sets the deck counters after the opening deal. It
tests both players with an empty opposing deck, then restores the
opposing count. At the selected minimum it checks the cost, the
number of draw commands and the exact instances in the new hand.
Above 35 it checks activation only because the deal has 35 entries
left. An empty hand or a protected field card still blocks the cost.

**See the boundary in melonDS.** With the player going first, the
temporary 40-copy deck has 34 cards left after the first draw. The
first copy offers only Set because the field is empty. Set it, then
select a second copy. With a minimum of 34 the menu offers Activate
and Set. At 35 it offers only Set. The Windows check compares the
name, five-card hand, deck counter, action label and icons together.
It stops at this menu before committing a cost.

```sh
# Temporarily set gDuelSetup.firstTurn = 0; in src/main/story_duel.c.
# Set SANCTITY_MIN_DECK to 34 and keep SANCTITY_HAND_SIZE at 2.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --sanctity-min 34
# Change only SANCTITY_MIN_DECK to 35.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --sanctity-min 35
# Restore 2 and gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);
ninja sha1 mod
```

#### Refill to one card with Card of Sanctity

Set `SANCTITY_HAND_SIZE` to 1 in
[duel_sanctity.h](../include/ov003/duel_sanctity.h) and leave
`SANCTITY_MIN_DECK` at 2. In the [draw count](../src/ov003/duel_draw_count.c),
Card of Sanctity
(0x1567) now draws one card if the hand is empty after paying the cost.
It draws nothing if a card remains. Fabled Ragin (0x20DF) shares the
same branch and still refills to two. The edit leaves the card text
and the activation check unchanged. The latter requires two cards
left in the deck before paying the cost even with the smaller refill.

The [fixed table](../src/ov003/duel_draw_counts.c) is searched first.
A missing entry falls through to a switch with 20 card IDs. For hand
refills, start with the source side, apply the target flip and check
Mystical Refpanel. Subtract the current hand size from the target and
clamp the result at zero. Sasuke Samurai #3 uses the other hand and
negates the result. The [resolver](../src/ov003/duel_draw_resolve.c)
sends a negative count to the opposite player and queues its magnitude.
A zero count queues nothing.

| Effect | Input to the count |
| --- | --- |
| Card of Sanctity, Fabled Ragin, Yamata Dragon | Recipient's hand, normally refilled to two, two or five |
| Sasuke Samurai #3 | Opposite hand, refilled to seven |
| Good Goblin Housekeeping | Cards with the same name in the recipient's Graveyard, plus one |
| Hope for Escape | Absolute LP difference divided by 2,000, rounded down |
| Six Samurai United, Arcane Barrier, Karakuri Anatomy | Halfword at source offset 0x1E |
| Super Rejuvenation, Vylon Vanguard | Full event word at 0x20 or its high byte, respectively |

```sh
ninja sha1 shift-ov003
python tools/check_draw_counts.py build/eur build/eur/shift-ov003
# Temporarily set gDuelSetup.firstTurn = 0; in src/main/story_duel.c.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --sanctity-hand 2
# Set SANCTITY_HAND_SIZE to 1.
ninja mod
python tools/check_draw_counts.py build/eur/mod --sanctity-hand 1
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --sanctity-hand 1
# Restore 2 and gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);
ninja sha1 mod
```

The Windows driver uses a temporary save and 40 copies of Card of
Sanctity. With an empty field the first copy only offers Set. Set it
and activate another copy from the hand. The game banishes four cards
from the hand and the face-down spell. The activated spell goes to
the Graveyard. With the original setting the hand holds two cards
and the deck holds 32. With the edit the hand holds one and the deck
holds 33. The check stops after the refill.

The edited count function grows from 692 to 704 bytes. On this mod
link it moves to 0x0226C210. The 64-byte resolver remains at 0x022065B8.

#### Require more cards to activate Graceful Charity

Set `GRACEFUL_CHARITY_MIN_DECK` in
[duel_draw_check.c](../src/ov003/duel_draw_check.c) to 35. This changes
only the activation check for Graceful Charity (0x12CC). The minimum
is the larger of the setting and the actual draw count. Zero restores
the usual limit. Leave the draw count at three and the discard rule
unchanged. This example does not update the printed card text.

The [permission check](../src/ov003/duel_draw_permission.c) uses
the recipient's deck. It also checks Protector of the Sanctuary on
the opposing field outside the Draw Phase, Speed Spell - Power Baton
on the recipient and Penalty Game! with value zero during the Draw
Phase. A negative count selects the opposite side. A direct call with
zero checks restrictions without requiring cards. The activation
callback itself rejects a draw count of zero.

```sh
ninja sha1 shift-ov003
python tools/check_draw_counts.py build/eur build/eur/shift-ov003
# Set GRACEFUL_CHARITY_MIN_DECK to 35 and temporarily set
# gDuelSetup.firstTurn = 0; in src/main/story_duel.c.
ninja mod
python tools/check_draw_counts.py build/eur/mod --charity-min 35
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-min 35
# Lower only the minimum to 34.
ninja mod
python tools/check_draw_counts.py build/eur/mod --charity-min 34
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-min 34
# Restore 0 and gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);
ninja sha1 mod
```

The isolated Windows test uses 40 copies of the spell. After the
opening draw there are six in hand and 34 left in the deck. Check
the rightmost card's menu. A minimum of 35 leaves only Set. At 34
the menu offers Activate and Set. The test stops there. The ARM
check separately executes the resolver, verifies three cards drawn
and checks that Pot of Greed still needs two. The edited activation
callback grows from 28 to 48 bytes and moves to 0x0226C210 on this
mod link. The shared permission check stays at 0x021BAE30.

#### Keep two of Graceful Charity's three draws

Change `GRACEFUL_CHARITY_KEEP` from 1 to 2 in
[duel_draw_discard.c](../src/ov003/duel_draw_discard.c). Leave the draw
count at 3. The activation check still requires at least three cards in
the deck. In the example duel the player draws all three and discards
only one. This edit changes the rule alone. The English description
still gives the original discard count.

```sh
ninja sha1 shift-ov003
python tools/check_draw_counts.py build/eur build/eur/shift-ov003
# Temporarily set gDuelSetup.firstTurn = 0; in src/main/story_duel.c.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-draw 3
# Set GRACEFUL_CHARITY_KEEP to 2.
ninja mod
python tools/check_draw_counts.py build/eur/mod --charity-keep 2
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-draw 3 --charity-keep 2
# Restore 1 and gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);
ninja sha1 mod
```

Both melonDS runs use an isolated save and 40 copies of the spell
against Narumi. After drawing three, the player has eight cards
and both hand arrows are visible. With the original rule, tap the
middle card. The arrows disappear, the first card enters the
Graveyard and the prompt changes from two discards to one.
Tap the next card to the right. With the edit, the first tap
completes the choice.

| Cards kept from the gain | Discards | Hand on return | Deck | Graveyard including the spell |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 6 | 31 | 3 |
| 2 | 1 | 7 | 31 | 2 |

The hand and Graveyard animations can finish in either order.
The test waits for both results in the same frame and checks
that the opposing hand is unchanged. The identical copies make
the counts reproducible but cannot distinguish which copy moved.

The resolver saves the hand size at stage 0x80. At 0x7F it measures
the actual gain, which can differ from the requested draw. Graceful
Charity subtracts the configured amount from that gain. Treasure Map
and Spiral Spear Strike still subtract one. Each Parasite Paracide
mark beyond the first reduces the request by one more. A nonpositive
result skips the request. Mystical Refpanel can switch the recipient.
Speed Spell - Angel Baton uses selection mode 2. Helping Robo For
Combat and Good Goblin Housekeeping use a separate choice and return
the chosen card to the bottom of the deck at stage 0x7E.

**Layout.** The modified function grows from 368 to 380 bytes. On this
mod link it moves to 0x0226C210, leaving the surrounding code in place.
The draw table moves from 0x022704A4 to 0x02270620. Growing the function
in place left unresolved calls across its boundary and the test duel
did not reach the opening draw. Keep the [mod layout rule](../tools/link_layout.py)
until those calls have been recovered.

#### Identify both Graceful Charity discards

To see which monsters the [one-discard edit](#keep-two-of-graceful-charitys-three-draws)
saves, deal the same mixed hand in three duels against Narumi. In
[story_duel.c](../src/main/story_duel.c), temporarily set
`gDuelSetup.firstTurn = 0;` and `gDuelSetup.shuffleSeed = 42;`.
Keep the original draw count and the original effect trigger.

```sh
# Start with GRACEFUL_CHARITY_KEEP at 1 and the fixed deal above.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-mixed robo-ptera
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-mixed robo-stauriko
# Set GRACEFUL_CHARITY_KEEP to 2 in src/ov003/duel_draw_discard.c.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-mixed robo
# Restore 1 and the original turn and seed reads at offsets 0x12 and 0x16.
ninja sha1 mod
```

The check prepares a temporary English save with 37 copies of Graceful
Charity and one copy each of Helping Robo For Combat, Jurrac Ptera and
Jurrac Stauriko. [Save_PackDeck](../src/main/save.c) sorts card indices.
With seed 42 the [shuffle](../tools/check_duel_opening.py) deals slots
39, 38 and 40 first, counting from one. The first six cards are Ptera,
Robo, Stauriko and three spells. Activate the last spell and draw three.

Only seven of the eight cards fit on screen. Ptera is off the left edge.
Touch (56, 178) to discard Robo. With the original rule the arrows
disappear and Ptera takes that same position. The second touch decides
which monster stays.

| Option | Second touch | Monsters left alongside five spells | Graveyard including the spell |
| --- | --- | --- | ---: |
| `robo-ptera` | (56, 178) | Stauriko | 3 |
| `robo-stauriko` | (80, 178) | Ptera | 3 |
| `robo` | None | Ptera and Stauriko | 2 |

The deck stays at 31 after the draw and Narumi keeps five face-down
cards. The test identifies the three distinct monsters by the visible
hand before and after each choice. It does not distinguish individual
copies of the spell.

#### Return a card on top with Helping Robo

Set `HELPING_ROBO_RETURN_TO_TOP` to 1 in
[duel_draw_discard.c](../src/ov003/duel_draw_discard.c). Helping Robo
For Combat (0x15DC) puts the selected card on top instead of at the
bottom. The next draw recovers it if nothing else moves the deck.
Good Goblin Housekeeping (0x1888) uses the same choice and still puts
the card last. This changes neither the draw count nor the card text.

```sh
ninja sha1 shift-ov003
python tools/check_draw_counts.py build/eur build/eur/shift-ov003
# Set HELPING_ROBO_RETURN_TO_TOP to 1.
ninja mod
python tools/check_draw_counts.py build/eur/mod --robo-top
# Restore 0.
ninja sha1 mod
```

The ARM check starts at stage 0x7E after the opening deal. It injects
zero and one into the instance field to test the resolver's gate
with the third card selected. It compares all four remaining
hand entries and all 36 deck entries. After one draw it checks the five
cards in hand and the remaining 35 in order. It runs both effects on
both sides. The choice is injected directly, without a battle.

[Command 62](../src/ov003/duel_zone_transfer.c) identifies the card
by instance. Its first two arguments each pack a side in bit 0, zone
in bits 1–5 and a value in bits 6–15. The source uses hand zone 11 and
the instance. The destination uses the card owner's side, deck zone
13 and position 0 for top or 1 for bottom. The fourth halfword carries
flags. The new setting grows the resolver from 368 to 380 bytes. Only
the resolver moves to the end of the code. The transfer functions stay
at 0x021C6988 and 0x021C69D0.

#### Watch Helping Robo return a card in melonDS

Use a temporary spell trigger to reach the resolver on the first turn.
This test covers the hand choice and the next draw. It does not check
the battle trigger. Keep the card data and the other rule settings at
their original values.

In [story_duel.c](../src/main/story_duel.c), temporarily set
`gDuelSetup.firstTurn = 0;` and `gDuelSetup.shuffleSeed = 42;`. In
[duel_draw_discard.c](../src/ov003/duel_draw_discard.c), replace the
two declarations between `s32 side = source->side;` and the Mystical
Refpanel comment with this test setup.

```c
    s32 draw, gained, discard, marked, i;
    DuelEffectSource proxy;

    if (source->cid == 0x12CC) {
        proxy = *source;
        proxy.cid = 0x15DC;
        source = &proxy;
    }
    draw = Duel_GetDrawCount(source);
```

The Windows shop check uses an isolated save with 39 copies of Graceful
Charity and one Helping Robo. The fixed shuffle puts the monster third
in hand. Activating a spell now runs the draw and return steps for Robo.
Confirm the monster and activate a second copy of the spell. At the
second return prompt there are five cards in hand and 33 in the deck.
With the original setting the hand contains only spells. With the
edit the fifth card is the same monster.

```sh
# Use the temporary setup above with HELPING_ROBO_RETURN_TO_TOP at 0.
ninja mod
python tools/check_melonds_shop.py /path/to/melonDS.exe build/eur/mod --robo-return bottom
# Change only HELPING_ROBO_RETURN_TO_TOP to 1.
ninja mod
python tools/check_melonds_shop.py /path/to/melonDS.exe build/eur/mod --robo-return top
# Restore both source files, including the original turn and shuffle.
ninja sha1 mod
```

#### Match the description to the draw count

Start with the unmodified sources and [extracted PAC members](formats/pac.md#build-a-rom-from-the-extracted-members).
Use a fresh export directory. The commands below assume the default
build options. Preserve any other options you already use.

```sh
ninja sha1
python tools/card_text.py export extract/eur_pac/Data_arc_pac/bin2 extract/eur_pac/charity --language e
python tools/configure.py eur --card-text extract/eur_pac/charity
ninja pac-sha1
```

In `extract/eur_pac/charity/card_text_e.jsonl`, find internal ID 625
(CID `0x12CC`). Change only its `description` to
`Draw 2 cards, then discard 1 card.` Keep the name and both IDs.
Set [GRACEFUL_CHARITY_DRAW](../src/ov003/duel_draw_counts.c) to 2.
For the isolated duel, temporarily set `gDuelSetup.firstTurn = 0;`
in [story_duel.c](../src/main/story_duel.c).

```sh
ninja mod pac
python tools/check_draw_counts.py build/eur/mod --charity-draw 2
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --charity-draw 2 --charity-rom build/eur/pac/yugioh2011_eur.nds
```

The first check exercises the rule in ARM. The second compares the
entire packed ROM against the same code with only the expected English
text and index edits. In melonDS it checks the unchanged title and new
description above the discard prompt. It taps the middle card and waits
for Main Phase 1 to resume. Six cards remain in hand, 32 in the deck and
two in the Graveyard (the spell and the discard). All 40 cards in this
test deck are identical, so the screen cannot distinguish their instances.

Restore the count to 3 and the first turn to
`Bytes_ReadLE16(record + 0x12)`. Return to your original configuration
and rebuild. This leaves the separate export available for further edits.

```sh
python tools/configure.py eur
ninja sha1 mod pac-sha1
```

#### Change how Archfiend's Oath resolves

In [duel_oath.c](../src/ov003/duel_oath.c), set
`OATH_KEEP_MISS_ON_TOP` to 1 to leave the card on top after a miss.
Set `OATH_MATCH_ALTERNATE_ART` to 1 to compare the base IDs before
following the same-name links. Both options default to 0.
Keep the [AI settings](#choose-a-name-for-archfiends-oath) at 20 and 0
for this example.

```sh
ninja mod
python tools/check_oath.py build/eur/mod --keep-miss --alternate-art
```

| Top card and declaration | Original destination | Both options enabled |
| --- | --- | --- |
| Jurrac Dino and Jurrac Dino | Hand | Hand |
| Jurrac Dino and Jurrac Ptera | Graveyard | Top of Deck |
| Dark Magician 0x0FC9 and art 2 (0x142D) | Hand | Hand |
| Dark Magician 0x0FC9 and art 4 (0x0F0B) | Graveyard | Hand |

The ARM test supplies the artwork IDs after the deal. The original
same-name ring includes art 2. Art 4 requires the base ID lookup.
With both switches enabled, omit `--alternate-art` to catch the
art 4 difference or omit `--keep-miss` to catch the ordinary miss.

Keeping a miss shrinks the callback from 160 to 148 bytes. The mod
link moves it to 0x0226C210 and keeps the next callback at 0x0221943C.
To try the two overlay edits together, leave only the keep option
enabled here and apply the AI threshold of 25 and preferred ID 8563.
Run `ninja mod` and
`python tools/check_oath.py build/eur/mod --keep-miss --threshold 25 --prefer-dino`.
The AI search now starts at 0x02391630.

Restore both resolution switches to 0 and the AI settings to 20
and 0. Run `ninja sha1 mod` and `python tools/check_oath.py build/eur/mod`.

#### Skip duplicate picks for Dreadmaster

Set `AI_DREADMASTER_DISTINCT_TARGETS` to 1 in
[duel_ai_selection.c](../src/ov005/duel_ai_selection.c). Keep
`AI_FLEXIBLE_TARGET_CAP` at 0 and use the original card rules.
Build the edit and check the new behavior.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --copies distinct
```

Use `--copies stock` for the default setting of 0. The ARM check
puts two Diamond Dudes with different serials in a prepared graveyard
after Salida's opening. Both stay on the list. When the AI has another
optional pick, it blocks rows with the same card ID as any previous
pick. This runs after exclusions are refreshed and also on retry.

| Candidates in order | Mode | Stock ranks | Distinct ranks |
| --- | --- | --- | --- |
| Two Diamond Dudes | 41 or 72 | 1, 2 | 1, 0 |
| Two Diamond Dudes | 8 (exact pair) | 1, 2 | 1, 2 |
| Two Diamond Dudes, Doom Lord | 41 | 1, 2, 0 | 1, 0, 2 |

Rank zero means unselected. The last case distinguishes skipping a
duplicate from [capping the count](#cap-optional-ai-selections).
The controller check follows the selected copies onto the field.
It supplies the effect request, so it does not demonstrate the Clock
Tower Prison trigger in a live duel.

Restore the switch to 0, run `ninja sha1 mod` and repeat with
`--copies stock`.

#### Fix Dreadmaster's summon position

Change `DREADMASTER_POSITION` in
[duel_dreadmaster.c](../src/ov003/duel_dreadmaster.c) to 1.
Keep the original limit of two and the Destiny Hero filter.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --summon-position 1
```

The position belongs to the monster. The zone is the slot the AI
chooses for it. In this fixed deal, the zones stay the same even
when the position changes. Both numbers start at zero.

| Setting | Diamond Dude in zone 2 | Doom Lord in zone 3 |
| --- | --- | --- |
| 2 (controller chooses) | Position 0 | Position 1 |
| 0 | Position 0 | Position 0 |
| 1 | Position 1 | Position 1 |

Pass the matching number to `--summon-position`. For a negative
control, expect 0 on the build with 1. The first request differs.
To exercise all five zones, set the position to 0, the
[limit](#set-dreadmasters-summon-limit) to 5 and the
[filter](#change-dreadmasters-graveyard-targets) to Elemental Heroes.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --summon-position 0 --max-summons 5 --elemental-heroes
```

The [ARM test](../tools/check_dreadmaster.py) supplies graveyards
after the opening and updates each instance's card ID for the AI.
It steps the effect directly and supplies acceptance. Between targets
it runs normal duel updates until the summon finishes. Event 26 must
remove the chosen instance at its current graveyard index. Event 57
must place it in the same zone reported by event 26. The test checks
the field, the shortened pile and the opposing graveyard after every
transfer. It catches a reused zone even for copies of the same card.
The Clock Tower Prison trigger and the display in melonDS remain open.

Restore position 2, limit 2 and `ARCHETYPE_DESTINY_HERO`. Run
`ninja mod` and `python tools/check_salida.py build/eur/mod`.

#### Set Dreadmaster's summon limit

Set `DREADMASTER_MAX_SUMMONS` in
[duel_dreadmaster.c](../src/ov003/duel_dreadmaster.c) to 1.
The original value is 2. Use 1 through 5, one per monster zone.
Keep the original decks, story reads, graveyard rule and AI settings.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --max-summons 1
```

With two eligible cards and five free zones, the effect now queues
mode 40 and requests Diamond Dude alone. The stock check with
`--max-summons 2` expects mode 41 and fails on this edit. For a larger
limit, change the constant, rebuild and pass the new value to the test.
With 3 and 5, the test supplies extra copies with distinct instance IDs
and checks three and five requests respectively. Each edit changes only
the two immediates at 0x0222194E and 0x02221952 in overlay 3.

A full field prevents the offer. Declining it ends the effect. On
acceptance, the handler counts free zones again. If two zones were
open and only one remains, even a limit of 5 gives mode 40.
The AI can choose fewer targets than the effect allows. To try this,
set the limit to 3, apply the [Elemental Hero filter](#change-dreadmasters-graveyard-targets)
and set the [optional AI cap](#cap-optional-ai-selections) to 1.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --max-summons 3 --elemental-heroes --flexible-cap 1
```

The AI consumes mode 42 and asks for one summon. The earlier field
transfer still selects Queen's Knight and Avian from the five test
monsters. The separate AI evaluation for Clock Tower Prison still
uses mode 41. Restore all three settings and run `ninja mod` followed
by `python tools/check_salida.py build/eur/mod`.

#### Change Dreadmaster's graveyard targets

In [duel_target_rules.c](../src/ov003/duel_target_rules.c) set
`DREADMASTER_ARCHETYPE` to `ARCHETYPE_ELEMENTAL_HERO` (8). Leave
`AI_FLEXIBLE_TARGET_CAP` at 0 and keep the original decks and story
reads. The [archetype list](../include/card_archetype.h) supplies the
names. There is no need to change which cards belong to either group.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --elemental-heroes
```

Dreadmaster (6661) uses row 422, counting from zero. The only change
in the linked overlay 3 image is the byte at 0x0227278E, from 9 to 8.
The other 49 rows using the same callback retain their own parameters.
Fear Monger (6756) still looks for Destiny Heroes.

After Salida plays Reinforcement, the [ARM test](../tools/check_dreadmaster.py)
puts Diamond Dude, Queen's Knight, Doom Lord, Avian and Burstinatrix
in her graveyard. The other player gets Captain Tenacious and a
different copy of Burstinatrix.

| Check | Original | Edited |
| --- | --- | --- |
| Salida's Dreadmaster list | Diamond Dude, Doom Lord | Avian, Burstinatrix |
| Other player's Dreadmaster list | Captain Tenacious | Burstinatrix from that player's graveyard |
| Salida's summon requests in AI order | Diamond Dude, Doom Lord | Burstinatrix, Avian |
| Salida's Fear Monger list | Diamond Dude, Doom Lord | Diamond Dude, Doom Lord |

The test supplies the prompt answer and uses controller 4 to inspect
the immediate list. It then repeats the offer with the AI in control.
The game's queue processes mode 41 and ranks the targets. Steps 0x7D
and 0x7C consume the ranks and issue summon requests. The check compares
the source zone, instance, card and effect owner on each request. It
also probes the field transfer at step 0x80 separately. The Clock Tower
Prison trigger and final placement on screen remain unverified.

To combine the edit with [one optional pick](#cap-optional-ai-selections),
set `AI_FLEXIBLE_TARGET_CAP` to 1 in
[duel_ai_selection.c](../src/ov005/duel_ai_selection.c).

```sh
ninja mod
python tools/check_salida.py build/eur/mod --elemental-heroes --flexible-cap 1
```

The same two rows qualify. Only Burstinatrix gets a summon request.
Restore the cap to 0 and `DREADMASTER_ARCHETYPE` to
`ARCHETYPE_DESTINY_HERO`. Run `ninja sha1 mod` and
`python tools/check_salida.py build/eur/mod`.

#### Cap optional AI selections

In [duel_ai_selection.c](../src/ov005/duel_ai_selection.c), set
`AI_FLEXIBLE_TARGET_CAP` to 1. Leave both decks, the story reads,
the main rules and the search settings unchanged.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --flexible-cap 1
```

Zero preserves the original behavior. A positive cap from 1 through
128 lowers the number of targets the AI can select in modes 40–72.
Modes 40–71 still require at least one successful choice. Mode 72
allows zero. The cap applies across cards. It leaves single-target
and exact-count selection alone.

The call at 0x022FF616 in overlay 5 evaluates Destiny Hero - Dreadmaster
(6661) with mode 41 in the Clock Tower Prison path. After Salida's
first activation, the ARM test supplies a graveyard with Diamond Dude,
Queen's Knight and Doom Lord. It runs the linked effect check with
the original [target rules](../src/ov003/duel_target_rules.c), filter,
scoring and chooser. Only the two Destiny Heroes enter the list.

| Probe with the same two eligible rows | Original | Cap 1 |
| --- | --- | --- |
| Mode 41 | Diamond Dude, then Doom Lord | Diamond Dude |
| Mode 8, exact count control | Both | Both |
| Mode 72, zero allowed | Both | Diamond Dude |

With just Diamond Dude eligible, mode 41 succeeds and mode 8 fails.
With no candidates, mode 41 fails and mode 72 succeeds. The test
checks the order, number of picks and exclusion of the first row
before the second pick. The graveyard and the calls for modes 8 and
72 are test inputs. This part ends at the AI decision. The [mixed graveyard test](#change-dreadmasters-graveyard-targets)
continues through [placement on the field](#fix-dreadmasters-summon-position).

Try 2 with `--flexible-cap 2` to keep both choices. A separate probe
supplies three rows and chooser replies in mode 72 to distinguish a
cap of two from the original behavior.

**Combine with strict retries.** Set the cap to 1 and
`AI_ALLOW_SHORT_RETRY` to 0 in
[duel_ai_effect_targets.c](../src/ov005/duel_ai_effect_targets.c).

```sh
ninja mod
python tools/check_salida.py build/eur/mod --flexible-cap 1 --strict-retry
```

With cap 1 the three [selection functions](code_progress.md#multiple-targets)
move together to 0x02391590. Their original 500-byte span stays
reserved. The new unit takes 512 bytes and moves the main rules to
0x023947DC. With strict retries too, the search follows at 0x02391790
and the rules start at 0x023949A0. The test decodes the three incoming
search calls and the four calls to the single and multiple selectors.

For the single-target control in melonDS 1.1, restore retries to 1,
keep cap 1 and use the [seed 201 procedure](#change-the-effect-mode-for-one-card)
with `--first-spell reinforcement`. Salida still played Reinforcement
of the Army. The Dreadmaster case was checked only in ARM.

Restore cap 0, retry 1 and both story reads. Run `ninja sha1 mod`
and `python tools/check_salida.py build/eur/mod`.

#### Wait for Future Fusion in the same hand

Set `AI_WAIT_FOR_FUTURE_FUSION` to 1 in
[duel_ai_effect_mode.c](../src/ov005/duel_ai_effect_mode.c).
Keep the original rule list, decks and story settings for the ARM test.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --wait-for-fusion
```

With seed 201, Salida tries Reinforcement of the Army first. Its rule
still has parameter 0. The callback finds Future Fusion in slot 0 of
the same hand and passes mode 39 to the evaluator. Salida then tries
row 84 and activates Future Fusion on update 100. She reveals Arcana
Knight Joker and sends three cards to the graveyard. The Rossi control
still plays Terraforming.

The condition applies to any opponent using the default Reinforcement
rule in the hand. It checks for a matching name with
[`Duel_FindHandName`](code_progress.md#hand-searches-and-ai-candidates).
It does not check whether Future Fusion can resolve. A matching card
in the opposing hand alone has no effect. An explicit parameter of 6
keeps mode 6 even with both spells in hand.

After the deal, separate probes supply hands and intercept the evaluator
to inspect the mode. They vary the hand owner, side flip, zone, CID and
parameter. The test also checks the [77 incoming calls and 42 pointers](dsd_fixes.md#effect-mode-calls-in-overlay-5)
in the resized link. Passing `--mode 39` instead must fail on row 40.

For melonDS use the [seed 201 procedure](#change-the-effect-mode-for-one-card)
above. Leave both rows unchanged. Rebuild with the switch at 0 for
`--first-spell reinforcement` and 1 for `--first-spell fusion`.
In melonDS 1.1 the first run showed Reinforcement of the Army. The
second showed Future Fusion and then Arcana Knight Joker with the same
deal. Both used temporary English saves at the shop counter.
Restore the switch to 0 and both story reads. Run `ninja sha1 mod`
and `python tools/check_salida.py build/eur/mod`.

#### Require fusion materials before waiting

Set `AI_WAIT_FOR_FUTURE_FUSION` to 2 in
[duel_ai_effect_mode.c](../src/ov005/duel_ai_effect_mode.c).
Leave the story reads, both decks and rows 40 and 84 unchanged.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --require-materials
```

With seed 201, Salida holds both spells. Her Extra Deck contains
three copies of Arcana Knight Joker. Her Main Deck still has two
Queen's Knights, three Jack's Knights and three King's Knights after
the draw. She passes over Reinforcement of the Army and plays Future
Fusion on update 100. The check follows all three material transfers.

To remove one required material without changing the deal, edit just
Joker's row in [duel_fusion.c](../src/ov003/duel_fusion.c). Replace
`{ 6454, 5503, 5559, 5558 }` with `{ 6454, 5582, 5559, 5558 }`.
Salida has no Pitch-Dark Dragon (5582). Keep the switch at 2.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --require-materials --missing-material
```

Now Reinforcement plays on update 99. The check compares all eleven
cards in the opening hands, the recorded action and the first spell.
The Rossi deck still plays Terraforming. Restore the original recipe
before using this build for other duels. Editing a recipe changes the
requirements for both players.

The [deck counters](code_progress.md#main-and-extra-deck-counts) let
the rule check each Extra Deck recipe without running the target
selector twice. A repeated name needs a separate copy for each use.
The rule skips missing recipes and those with group keys 1–50. It
does not model substitutes, field restrictions or other activation
conditions. The game still evaluates the spell itself.

For melonDS follow the [seed 201 procedure](#change-the-effect-mode-for-one-card)
with the switch at 2. Run `--salida --first-spell fusion` with the
original recipe and `--salida --first-spell reinforcement` after the
single substitution. Rebuild with `ninja mod` between runs. In melonDS
1.1 the first run showed Future Fusion followed by Arcana Knight Joker.
The second showed Reinforcement with the same deal. Restore 5503,
both story reads and the switch to 0, then run `ninja sha1 mod`
and `python tools/check_salida.py build/eur/mod`.

#### Skip recipes with a material on the field

Set `AI_WAIT_FOR_FUTURE_FUSION` to 3 in
[duel_ai_effect_mode.c](../src/ov005/duel_ai_effect_mode.c).
Keep the original Joker recipe, rule order and decks. This adds a
preference to the [material check](#require-fusion-materials-before-waiting).
Even when all the required copies remain in the Main Deck, skip a recipe
if a matching name is already in one of the owner's five monster zones.
Another complete recipe can still qualify. The check uses the stored
card ID and the name ring regardless of position or disabled effects.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --avoid-field-materials
```

| Seed 201 after the draw | Queen's Knights in deck | First activation |
| --- | --- | --- |
| Empty field | 2 | Future Fusion on update 100 |
| One Queen's Knight placed in zone 0 | 1 | Reinforcement of the Army on update 99 |

The second ARM run transfers an existing card in memory after update
64. The eleven cards in hand stay identical. Separate callback checks
keep the decks fixed and vary the slot, owner and side flip. They cover
an unrelated monster, a spell zone and a second qualifying recipe.
The switch moves the effect mode unit to 0x02391590 and the main rule
table to 0x02394730, a shift of 340 bytes. The step at 0x023683E8
stays in place.

For the empty field, follow the [seed 201 procedure](#change-the-effect-mode-for-one-card).
Run `--salida --first-spell reinforcement` with the switch at 0 and
`--salida --first-spell fusion` at 3. Rebuild between runs. In melonDS
1.1 the first spell changed from Reinforcement to Future Fusion with
the same opening hand. The occupied zone was tested only in ARM.
Restore the two story reads and the switch to 0. Run `ninja sha1 mod`
and `python tools/check_salida.py build/eur/mod`.

#### Try Future Fusion first

To change Salida's first spell without changing either effect mode,
exchange the two complete rows in the [main rules](../src/ov005/duel_ai_main_rules.c).
This also changes their order relative to the intervening cards for
every opponent using this list. Start with the original story settings
and both rule parameters at zero.

```sh
ninja sha1
python tools/check_salida.py build/eur
python tools/ai_priority.py --prefer 0x1A7E 0x14D0
python tools/ai_priority.py --prefer 0x1A7E 0x14D0 --write
ninja mod
python tools/check_salida.py build/eur/mod --fusion-first
```

With seed 201, only the eight-byte rows at 0x0239471C and 0x0239487C
trade places in overlay 5. The first successful rule is still row 40.
It now runs [the fusion callback](code_progress.md#ai-fusion-checks)
on slot 0. The AI records `83 03 B1` on update 85 and activates
Future Fusion on update 99. The [mode 39 edit](#change-the-effect-mode-for-one-card)
takes one more update because the AI first tries Reinforcement.
The player hand, Salida's six cards and the Rossi control stay the same.

For a screen check, keep the swapped rows and use the fixed first turn
and seed 201 from the previous section only for melonDS. Run `ninja mod`
before the first check. Restore the rows with the reversed arguments.

```sh
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion
python tools/ai_priority.py --prefer 0x14D0 0x1A7E --write
ninja mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell reinforcement
```

If skipping melonDS, run just the reverse `--prefer` edit. Restore
both story reads if changed, run `ninja mod sha1` and check
`python tools/check_salida.py build/eur/mod` without any edit options.

#### Change a fusion material

[Overlay 3](../src/ov003/duel_fusion.c) stores fusion recipes shared
by both players. Start with the [priority swap](#try-future-fusion-first)
and the original story settings. Salida has three copies of Arcana
Knight Joker in her extra deck. The test changes which monsters go
to the graveyard while keeping the fusion monster, hand and deck fixed.

```sh
python tools/check_salida.py build/eur/mod --fusion-first
```

In `gDuelFusionShort`, find the row for 6454. Replace the first
material, Queen's Knight (5503), with Dark Blade (5581).

```c
    { 6454, 5581, 5559, 5558 },
```

Keep the rows sorted by fusion CID. The remaining fields are material
codes. The last may be zero for shorter recipes. Small codes can
represent groups, so use a known CID for this edit. The card description
and artwork are separate resources and stay unchanged.

```sh
ninja mod
python tools/check_salida.py build/eur/mod --fusion-first --dark-blade
```

The [ARM test](../tools/check_salida.py) declines the response to
Future Fusion and leaves target selection to the AI. On update 124
the selected fusion is 6454, instance 83. The engine sends three
cards on updates 143, 147 and 151. The transfer order differs from
the recipe order.

| First material | Deck slots before resolution | Graveyard from bottom to top |
| --- | --- | --- |
| Queen's Knight | 6, 19, 21 | Jack's Knight, King's Knight, Queen's Knight |
| Dark Blade | 6, 0, 19 | Jack's Knight, Dark Blade, King's Knight |

Both runs leave 31 cards in the deck, five in hand and three in the
extra deck. The test compares the exact copies moved and the remaining
deck. Omitting `--dark-blade` on the edited build must fail on the
selected materials.

For melonDS only, use the [fixed deal](#confirm-the-first-spell-in-melonds)
with first turn 1 and seed 201. Keep the priority swap. Run the first
check with Dark Blade. Restore 5503, rebuild and run the second check.

```sh
ninja mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --fusion-top king
# Restore 5503 in the recipe.
ninja mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --fusion-top queen
```

The screen test checks the reveal, the deck and graveyard counts,
the top card and the player's hand. It stops before the later summon.
Restore the story reads, the original recipe and the original rule
order as in the previous section. Run `ninja mod sha1` and
`python tools/check_salida.py build/eur/mod`.

#### Choose between two fusions

Give Salida a second legal target for Future Fusion, then change which
one the AI prefers. Start with the original [fusion recipes](#change-a-fusion-material)
and story settings. Use a fresh [deck export](formats/cards.md#edit-decks).
In `rpg026_8_sarida.ydc`, make these two replacements in the JSON Lines
file. The indices start at zero.

| Field | Original | Replacement |
| --- | --- | --- |
| `main[9]` | `0x15CD` Dark Blade | `0x15CE` Pitch-Dark Dragon |
| `extra[0]` | `0x1936` Arcana Knight Joker | `0x183C` Dark Blade the Dragon Knight |

One Dark Blade remains. Keep the two copies of Joker and all three
Knights. [Move Future Fusion ahead of Reinforcement](#try-future-fusion-first)
and build the edited deck on the same link.

```sh
ninja sha1
python tools/configure.py eur --decks extract/eur_pac/decks.jsonl
python tools/ai_priority.py --prefer 0x1A7E 0x14D0 --write
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --fusion-rom build/eur/pac/yugioh2011_eur.nds
```

In [DuelAI_ScoreTargetStats](../src/ov005/duel_ai_target_score.c),
insert this bonus immediately before `switch (cid)` inside the
`score < 0` branch. It applies to mode 0 for Future Fusion and only
to candidate 6204. Other opponents using the same combination also
receive the bonus. The monster's ATK and DEF stay unchanged.

```c
        if (mode == 0 && work->originalCid == 6782 && cid == 6204) {
            score += 2000;
        }
```

```sh
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --fusion-rom build/eur/pac/yugioh2011_eur.nds --prefer-dragon
```

The [ARM check](../tools/check_fusion_choice.py) requires exactly the
two deck edits relative to the mod ROM. The AI sees the Dragon Knight
first and two copies of Joker next. It scores the first copy of each
distinct CID in this deal. The same scores and selection appear during
the initial evaluation and again during resolution.

| Rule | Dragon Knight | Joker | Cards sent to the graveyard, in order |
| --- | ---: | ---: | --- |
| Original | 202,200 | 203,800 | Jack's Knight, King's Knight, Queen's Knight |
| Bonus | 204,200 | 203,800 | Dark Blade, Pitch-Dark Dragon |

Both runs use seed 201 and activate Future Fusion on update 99.
The negative control keeps the edited extra deck but removes Pitch-Dark
Dragon in memory. Only the two Joker copies remain eligible, even
with the bonus. Rossi still plays Terraforming. The bonus adds 36
bytes to the scoring function. Check the [calls across that change](dsd_fixes.md#calls-inside-the-fusion-evaluator)
before trying a different edit.

For melonDS only, use the [fixed deal](#confirm-the-first-spell-in-melonds)
with first turn 1 and seed 201. Leave both decks, the priority swap
and the recipes unchanged between runs. Remove just the bonus for
the second run.

```sh
ninja mod pac
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --fusion-rom build/eur/pac/yugioh2011_eur.nds --prefer-dragon
# Remove the bonus.
ninja mod pac
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --fusion-rom build/eur/pac/yugioh2011_eur.nds
```

Check the revealed title and the deck and graveyard counters. The
Dragon Knight leaves 32 and 2, with Pitch-Dark Dragon on top. Joker
leaves 31 and 3, with Queen's Knight on top. By default the check
stops here. Add [`--summon-turn 5`](#watch-the-two-target-deck-in-melonds)
to follow the duel through placement.

Restore the two story reads, remove the bonus if still present, undo
the two JSON edits and restore the original rule order. If copying a
backup preserved an older timestamp, save the restored JSON Lines
file again so Ninja rebuilds `deck.pac` before `pac-sha1`. Keep any
unrelated configuration options when returning to the normal build.

```sh
python tools/ai_priority.py --prefer 0x14D0 0x1A7E --write
ninja mod sha1 pac-sha1
python tools/configure.py eur
python tools/check_salida.py build/eur/mod
```

#### Summon Dragon Knight one standby earlier

Start with the [two-target deck and priority swap](#choose-between-two-fusions)
and the original story reads. Keep the two JSON replacements throughout.
Before adding the score bonus, run the turn 5 check without
`--prefer-dragon`. Then add the bonus, rebuild and repeat with the flag.

```sh
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --fusion-rom build/eur/pac/yugioh2011_eur.nds --summon-turn 5
# Add the Dragon Knight scoring bonus.
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --fusion-rom build/eur/pac/yugioh2011_eur.nds --prefer-dragon --summon-turn 5
```

In [Duel_QueueSlotEffect](../src/ov003/duel_slot_effect.c), insert this
before the command writer. This rule affects either player using Future
Fusion (6782) with Dark Blade the Dragon Knight (6204).

```c
    if (key == 6782 && effect == 0x41 && value == 6204) {
        effect = 0x21;
    }
```

```sh
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --fusion-rom build/eur/pac/yugioh2011_eur.nds --prefer-dragon --summon-turn 3
```

The spell registers the materials with effect 3, then the fusion CID
with effect `0x41`. Bits 4 through 7 count down once per turn change.
Keeping the low nibble and changing four to two makes the effect
ready in Salida's first Standby Phase after activation. The field
counter still increases by one each time. The scoring bonus chooses
the monster independently of this timer.

| Seed 201, Salida goes first | Materials sent | Monster placed | Turn |
| --- | ---: | --- | ---: |
| Two targets, original scores | 3 | Arcana Knight Joker | 5 |
| Score bonus only | 2 | Dark Blade the Dragon Knight | 5 |
| Bonus and shorter wait | 2 | Dark Blade the Dragon Knight | 3 |
| Both edits, no Pitch-Dark Dragon | 3 | Arcana Knight Joker | 5 |

The [ARM check](../tools/check_future_fusion.py) lets the AI select
the monster and materials. It then switches both sides to local
control, draws, passes, declines responses and places the monster in
slot 2. It checks the countdown, activation, transfer, placement and
remaining Extra Deck. Joker instance 85 is selected, but copy 87 is
first in the Extra Deck when the delayed effect looks up the CID.
Dragon Knight is instance 83 throughout.

A separate run injects command 54 at the first phase choice after the
materials leave the deck. It clears the effect list while keeping the
spell on the field. No summon occurs by the expected Main Phase 1.
This isolates the pending effect. For a response from the player's
hand, see [Interrupt Future Fusion on turn 2](#interrupt-future-fusion-on-turn-2).

The edited queue function grows from 48 to 80 bytes. The mod link moves
overlay 5 by 128 bytes in addition to the 36-byte score edit inside it.
Remove the timer edit and repeat the turn 5 check with the bonus before
[restoring the scores, deck and rule order](#choose-between-two-fusions).

#### Watch the two-target deck in melonDS

Use the [two-target deck](#choose-between-two-fusions) and the priority
swap above. Keep the player's original deck for all three runs. Leave
the story reads intact for each ARM check. For melonDS only, set first
turn 1 and seed 201, then rebuild both images after each edit.

| Score bonus | Shorter timer | Options after the PAC image | Monster on the field |
| --- | --- | --- | --- |
| No | No | `--summon-turn 5` | Arcana Knight Joker, 3800 ATK |
| Yes | No | `--prefer-dragon --summon-turn 5` | Dark Blade the Dragon Knight, 2200 ATK |
| Yes | Yes | `--prefer-dragon --summon-turn 3` | Dark Blade the Dragon Knight, 2200 ATK |

To check the AI path before starting melonDS, keep the original story
reads. Add `--ai-placement` to the corresponding ARM command. This
mode leaves Salida in control, answers the player's prompts and checks
the placement event, instance, spell and Extra Deck count. It skips
the separate negative controls. For example, with just the score bonus
and the priority swap, run

```sh
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --fusion-rom build/eur/pac/yugioh2011_eur.nds --prefer-dragon --summon-turn 5 --ai-placement
```

For melonDS with both the bonus and shorter timer, fix the story reads
as above and run

```sh
ninja mod pac
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --fusion-rom build/eur/pac/yugioh2011_eur.nds --prefer-dragon --summon-turn 3
```

Salida keeps playing after she reveals the monster on turn 1.
If the game stalls after her next spell, check the
[AI calls after the score edit](dsd_fixes.md#ai-decisions-after-future-fusion). The
driver draws and passes on turn 2. With the original delay, three
cards must remain in the Extra Deck through Main Phase 1 of turn 3.
The player draws and passes again on turn 4 and discards the seventh
card when prompted.

Look for the chosen monster's title during the requested Standby Phase.
In Main Phase 1, check its face and ATK in any of Salida's five monster
zones. Two cards must remain in the Extra Deck and Future Fusion must
still occupy the middle spell zone. Only the ARM check identifies which
copy of Joker moved. For a different player deck with a response on
turn 2, use [the separate Typhoon setup](#interrupt-future-fusion-on-turn-2).

Restore the story reads, timer, scores, priority order and deck using
the [two-target cleanup steps](#choose-between-two-fusions).

#### Interrupt Future Fusion on turn 2

Change the player's first draw while keeping both opening hands and
Salida's deck intact. Start with the original story reads, recipes,
scores and timer. Use a fresh [deck export](formats/cards.md#edit-decks).
In `rpg003_4_uryu.ydc`, replace `main[27]` (zero-based), originally
`0x140B` Insect Imitation. Choose one row at a time.

| Replacement | Draw on turn 2 | Result of activating it |
| --- | --- | --- |
| `0x12EB` De-Spell | Mystical Space Typhoon | Destroy Future Fusion in the middle spell zone. |
| `0x132E` Giant Trunade | Giant Trunade | Return Future Fusion to Salida's hand. |

The two test drivers copy this deck into a temporary player profile.
Editing that YDC alone does not replace a deck in an existing save.
The game sorts by internal card index before shuffling. With seed 201
and Salida going first, the sixth sorted card is drawn on turn 2.
Inserting De-Spell moves an existing copy of Typhoon into that position.

[Swap the priority rows](#try-future-fusion-first) once. Run the last
two commands again after changing the replacement.

```sh
ninja sha1
python tools/configure.py eur --decks extract/eur_pac/decks.jsonl
python tools/ai_priority.py --prefer 0x1A7E 0x14D0 --write
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --reply-rom build/eur/pac/yugioh2011_eur.nds
```

The [ARM check](../tools/check_fusion_reply.py) accepts only the single
deck substitution relative to the mod ROM. After Salida chooses Joker
and sends the three Knights, it controls both players. Passing with
the drawn spell available lets Joker enter monster zone 2 on turn 5.
Activating the spell leaves all three Jokers in the Extra Deck through
Main Phase 1 of turn 5. The materials stay in the graveyard either way.
Typhoon's targeting check rejects an empty zone next to Future Fusion.
Giant Trunade needs no target. Salida keeps the returned card and
discards another at the hand limit in this test.

For [melonDS](testing.md), fix the two [story settings](#confirm-the-first-spell-in-melonds)
to first turn 1 and seed **201**. Rebuild for each replacement.

```sh
ninja mod pac
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --reply-rom build/eur/pac/yugioh2011_eur.nds
```

The shop driver plays through the response on turn 2. Here the AI
continues playing after Future Fusion. It uses Reinforcement of the
Army and sets a card. Typhoon puts Future Fusion on top of Salida's
graveyard as the fifth card. Giant Trunade clears both spell zones,
taking her hand from three cards to five with four in the graveyard.
Only ARM follows these interruptions through turn 5. To leave Typhoon
in hand in melonDS, see [Joker's timer](#summon-joker-one-standby-earlier).

Restore the two story reads and `main[27]`, then undo the priority
swap and return to the original build options. Save the restored
JSON Lines file again if copying a backup preserved an older timestamp.
Otherwise Ninja can reuse the edited `deck.pac`.

```sh
python tools/ai_priority.py --prefer 0x14D0 0x1A7E --write
ninja mod sha1 pac-sha1
python tools/configure.py eur
python tools/check_salida.py build/eur/mod
```

#### Summon Joker one Standby earlier

Use the [turn 2 setup](#interrupt-future-fusion-on-turn-2) with De-Spell,
the swapped priority rows and Salida's original three Jokers. Leave the
story reads intact for ARM. Check the original delay first.

```sh
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --reply-rom build/eur/pac/yugioh2011_eur.nds --summon-turn 5
```

For melonDS, [fix the story settings](#confirm-the-first-spell-in-melonds)
to first turn 1 and seed 201, then run the following.

```sh
ninja mod pac
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --reply-rom build/eur/pac/yugioh2011_eur.nds --summon-turn 5
```

Restore the story reads. In [Duel_QueueSlotEffect](../src/ov003/duel_slot_effect.c),
add this before the command writer. This is a separate edit from the
[Dragon Knight example](#summon-dragon-knight-one-standby-earlier).
It changes the countdown from four turn changes to two for either
player registering Future Fusion (6782) with Arcana Knight Joker (6454).
The material records still use effect 3.

```c
    if (key == 6782 && effect == 0x41 && value == 6454) {
        effect = 0x21;
    }
```

Repeat both builds and checks with `--summon-turn 3`, fixing the story
settings again only for melonDS. The ARM check takes control of both
players after the materials reach the graveyard. Passing places copy
85 in monster zone 2, leaving copies 87 and 83 in the Extra Deck.
Activating Typhoon instead prevents placement through Main Phase 1
of turn 5 with either timer.

In melonDS the player passes with Typhoon and Salida keeps making
decisions. Both runs show Joker's name on turn 1 when Salida reveals
the card. Watch the Extra Deck count fall from three to two during
Standby and look for the face-up monster with 3800 ATK in Main Phase 1.

| Timer | Turn 3 | Turn 5 |
| --- | --- | --- |
| Original | One counter, three cards in the Extra Deck | Joker joins the other monsters on Salida's field. |
| Shortened | Joker enters an empty monster zone. | The check ends on turn 3. |

With the original delay, draw on turn 4, end the turn and discard
the rightmost card at the hand limit. The driver handles these inputs.
Remove the timer edit and [restore the story, deck, priorities and build options](#interrupt-future-fusion-on-turn-2).

#### Limit Typhoon to set cards

In [duel_field_targets.c](../src/ov003/duel_field_targets.c), replace
the body of `Duel_CheckSpellTrapDestructionTarget` with the following.

```c
{
    u32 mask = TARGET_SPELL_TRAP_ZONE | TARGET_EXCLUDE_SOURCE | TARGET_DESTROY_FLAGS;

    if (source->cid == 4909) {
        mask |= 0x008;
    }
    return Duel_CheckFieldTargetMask(source, side, slot, mask);
}
```

The original mask is `0x21440`. Bit `0x008` requires a zero position
halfword at field record offset 8. Test the source CID because 18 other
effect rows share this filter, including Breaker the Magical Warrior.
The separate return filter uses `0xA0040` and Major Riot uses `0x80010`.
Keep the unknown mask bits intact.

```sh
ninja mod
python tools/check_field_targets.py build/eur/mod --set-only
```

The unit grows from 48 to 64 bytes. All three functions move together.
The [ARM test](../tools/check_field_targets.py) looks up all 23 effect
rows and checks both the callbacks and the dispatcher for both players.
It covers empty zones, the source instance, ordinary monster slots,
Spell & Trap slots and the field slot. Special cards treated as traps
in monster slots are outside this fixture.

For a duel, use the [De-Spell replacement and priority swap](#interrupt-future-fusion-on-turn-2)
with the original story reads. Keep the C edit above.

```sh
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --reply-rom build/eur/pac/yugioh2011_eur.nds --set-only
```

With local inputs after the three Knights go to the graveyard, Future
Fusion is the only spell on the field. Typhoon loses its activation
command and stays in hand. Joker enters play on turn 5.

For melonDS, set first turn 1 and seed 201 as in the previous example.
The AI continues its turn and sets another card beside Future Fusion.

```sh
ninja mod pac
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --reply-rom build/eur/pac/yugioh2011_eur.nds --set-only
```

On turn 2, the driver tries Future Fusion first, then the set card.
Sakuretsu Armor becomes the fifth card in Salida's graveyard. Its
zone empties and Future Fusion remains in the middle zone. Restore
the original callback and follow the
[deck, priority and story cleanup](#interrupt-future-fusion-on-turn-2).
Run `python tools/check_field_targets.py build/eur/mod` without
`--set-only` to check the original masks.

#### Return only the selected spell to hand

Keep the original [field filters](#limit-typhoon-to-set-cards). Change
the **result** of Mystical Space Typhoon without changing the legal
targets. In [duel_destruction.c](../src/ov003/duel_destruction.c),
replace the call to `Duel_QueueTargetDestruction` inside
`Duel_DestroyFirstTarget` with this block.

```c
if (source->cid == 4909) {
    Duel_QueueFieldTransfer(source, 1u << (side * 16 + slot), FIELD_TO_HAND, 0);
} else {
    Duel_QueueTargetDestruction(source, side, slot);
}
```

The check above this block reads the selected instance again and
reapplies the target filter. Leave both checks in place. The transfer
uses one bit per slot, with the other player's bits starting at 16.
Destination 11 and flags 0 return the card to hand. Destruction uses
14 and `0x10000002`. Keep the CID guard, since Breaker and many other
effects use the same path.

```sh
ninja mod
python tools/check_destruction.py build/eur/mod --return-target
```

The edited unit grows from 176 to 212 bytes. The [ARM check](../tools/check_destruction.py)
follows 138 fixed calls and the hand action's transfer call. It checks the callback pointers in four
tables and the AI overlay. It checks the pending request for Typhoon,
Breaker and a multiple-target effect (CID 8977). A replaced instance
must be skipped. With two choices the single-target path uses only the
first, while the multiple-target path keeps each valid target.

For a duel, follow the [turn 2 setup](#interrupt-future-fusion-on-turn-2)
with De-Spell and the priority swap. Leave the story reads alone for
the first command after building.

```sh
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --reply-rom build/eur/pac/yugioh2011_eur.nds --return-target
```

The player still selects Future Fusion in slot 7. Salida gets instance
71 back. Typhoon goes to the player's graveyard and Joker stays in the
Extra Deck through turn 5. Passing still summons Joker. The ARM duel
uses local inputs for both sides after the material selection.

For melonDS set first turn 1 and seed 201, then rebuild.

```sh
ninja mod pac
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --reply-rom build/eur/pac/yugioh2011_eur.nds --return-target
```

On turn 2 Salida's hand grows from three to four cards. Her graveyard
stays at four. The middle zone empties and the set card stays on the
field. Giant Trunade would return both cards. Restore the original
destruction call and [undo the other changes](#interrupt-future-fusion-on-turn-2).
Run `python tools/check_destruction.py build/eur/mod` without the flag
to verify both original paths.

#### Banish the selected spell

Keep the original target filters and destruction callbacks. In
[duel_target_transfer.c](../src/ov003/duel_target_transfer.c),
replace the body of `Duel_QueueTargetDestruction` with the following.

```c
{
    u32 mask = 1u << (side * 16 + slot);

    if (source->cid == 4909) {
        Duel_QueueFieldTransfer(source, mask, FIELD_TO_BANISHED, 0);
    } else {
        Duel_QueueFieldTransfer(source, mask, FIELD_TO_GRAVEYARD, DESTRUCTION_FLAGS);
    }
}
```

The CID belongs to the spell that caused the transfer. Its target
can be any card accepted by the existing filter. Destination 15
with flags 0 banishes the target in this duel. Other sources still
use destination 14 with destruction flags. The unit grows from 152
to 176 bytes and moves to 0x0226C210 with this edit alone.

The [queue](../src/ov003/duel_field_transfer.c) copies the 36-byte
effect source and combines the slot bits with the pending mask.
An empty mask only resets two state words. A nonzero response word
at +0x28 adds flag 0x08000000. Its wider meaning is still unknown.
The [ARM check](../tools/check_destruction.py) tests both sides,
the empty mask, the extra flag, the slot 10 boundary and the deck
helper. Future Fusion requests the Main Deck (13), while Arcana
Knight Joker requests the Extra Deck (12).

```sh
ninja mod
python tools/check_destruction.py build/eur/mod --banish-target
```

For a full duel, follow the [turn 2 setup](#interrupt-future-fusion-on-turn-2)
with De-Spell and the priority swap. Keep the original story reads for ARM.

```sh
ninja mod pac
python tools/check_salida.py build/eur/mod --fusion-first --reply-rom build/eur/pac/yugioh2011_eur.nds --banish-target
```

Passing still summons Joker on turn 5. Activating Typhoon targets
slot 7. Future Fusion (instance 71) ends up in Salida's banished pile,
absent from her hand and graveyard. The three materials stay in her
graveyard, Typhoon goes to the player's graveyard and all three Jokers
remain in the Extra Deck through turn 5.

For melonDS set first turn 1 and seed 201, then rebuild.

```sh
ninja mod pac
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --salida --first-spell fusion --reply-rom build/eur/pac/yugioh2011_eur.nds --banish-target
```

The turn 2 check selects the banished pile and reads Future Fusion's
title. Salida keeps three cards in hand, four in the graveyard and
the set card on the field. The middle zone is empty. Restore the
original call, [undo the setup](#interrupt-future-fusion-on-turn-2)
and rerun `python tools/check_destruction.py build/eur/mod`.

#### Change the target minimum

Keep the original rule order and decks. In row 34, the third field is
the minimum number of targets for Fossil Dig. The
[linked predicate](../src/ov005/duel_ai_targets.c) treats zero as one.
The [editor](../tools/ai_priority.py) accepts a single matching row
with `DuelAI_HasEnoughEffectTargets` and a value from 0 to 16383.
Of the 49 rows using this predicate, 45 have a unique CID. The editor
rejects the other four. Other predicates can interpret the same bits
differently. This edit is shared by every user of the row. Only Narumi's
main deck contains Fossil Dig in the original deck archive.

With [bin2 extracted](formats/pac.md#build-a-rom-from-the-extracted-members),
preview the change, then build each boundary separately.

```sh
ninja sha1
python tools/ai_priority.py --minimum 0x20A0 15
python tools/ai_priority.py --minimum 0x20A0 15 --write
ninja mod
python tools/check_duel_ai.py build/eur/mod --minimum 15
python tools/ai_priority.py --minimum 0x20A0 16 --write
ninja mod
python tools/check_duel_ai.py build/eur/mod --minimum 16
```

With only the parameter changed, the first word of row 34 goes
from `0x0003E0A0` to `0x003FE0A0` and then `0x0043E0A0`. The rest of
overlay 5 stays identical. The ARM check reads the comparison operands
after the target count, then follows the decision and recorded command.

| Seed | Targets | Minimum 15 | Minimum 16 |
| --- | --- | --- | --- |
| 0x12345678, 44967, 10195 | 15 | Fossil Dig | Jurassic World |
| 7362 | 16 | Fossil Dig | Fossil Dig |
| 2600 | Fossil Dig absent | Jurassic World | Jurassic World |
| 282 | 14 | Other command | Other command |

With seed 44967, the higher minimum rejects Fossil Dig on update 93.
Jurassic World passes on update 94 and the recording ends in
`81 03 97 00`. Seed 7362 puts both spells in the same slots and still
passes at 16. At 17 the AI also tries Jurrac Aeolo in slot 3 before
choosing Jurassic World. Seed 282
has no Jurassic World. After two failed attempts, Narumi sends command
4 for slot 4 on update 171 (`81 04 17 01`).

Restore the original zero even though one gives the same decision.

```sh
python tools/ai_priority.py --minimum 0x20A0 0 --write
ninja mod sha1
python tools/check_duel_ai.py build/eur build/eur/mod
```

#### Change the Fossil Dig level limit

The [target table](../src/ov003/duel_target_rules.c) controls which cards
the duel engine lists. The [AI rule](../src/ov005/duel_ai_main_rules.c)
sets how many Narumi needs to activate Fossil Dig. These settings are
independent. For a visible comparison, hold the AI minimum at 15 in
both builds. Leave the two spells in their original order.

```sh
ninja sha1
python tools/ai_priority.py --minimum 0x20A0 15 --write
ninja mod
python tools/check_duel_ai.py build/eur/mod --minimum 15
```

Change `FOSSIL_DIG_MAX_LEVEL` from 6 to 5 in
[duel_target_rules.c](../src/ov003/duel_target_rules.c). This affects
users of the rule on either side. Keep the race and internal ID checks.

```sh
ninja mod
python tools/check_duel_ai.py build/eur/mod --minimum 15 --fossil-level 5
```

| Seed | Eligible at level 6 / 5 | First choice at minimum 15 |
| --- | --- | --- |
| 44967, 10195 | 15 / 14 | Fossil Dig changes to Jurassic World in both hand orders |
| 7362 | 16 / 15 | Fossil Dig at both limits |
| 0x12345678 | 15 / 15 | Fossil Dig at both limits, the level 6 monster is already in hand |
| 282 | 14 / 14 | Neither list reaches 15 and Jurassic World is absent |
| 2600 | Fossil Dig absent | Jurassic World at both limits |

The only excluded monster in the paired deals is CID 0x2176.
Row 965 changes from 0x48980002 to 0x48940002. Only the byte at
0x0227410A differs in overlay 3. The other 65 rows sharing
`Duel_ListDeckTargets` keep their masks. The [ARM check](../tools/check_duel_ai.py)
compares the ordered list, including duplicate instances, with the
remaining deck and card properties under local control. A separate
automatic run checks the count, first command and activation.
A synthetic deck isolates levels 5 and 6, another race and a spell.

To see the change in melonDS, use the [fixed deal below](#confirm-the-first-spell-in-melonds)
for both builds. Keep the minimum at 15. Run the shop check with
`--first-spell fossil` at level 6 and `--first-spell jurassic` at level 5.
Skip the priority swap. Restore the story turn and seed before running
the ARM checks. The screen check ends after the first activation.
For the subsequent selection, use the original minimum and the test below.
Other opponents remain untested.

Restore the maximum to 6 and reset the AI minimum.

```sh
python tools/ai_priority.py --minimum 0x20A0 0 --write
ninja mod sha1
python tools/check_duel_ai.py build/eur/mod
```

#### Follow the Fossil Dig search

Keep the original AI minimum of zero. With seed 44967, Narumi casts
Fossil Dig at all three limits below. Change `FOSSIL_DIG_MAX_LEVEL`
in [duel_target_rules.c](../src/ov003/duel_target_rules.c) to 2 to
exclude her usual choice. A limit of 5 removes a different monster
and leaves her choice unchanged.

| Level limit | Targets | Selected row | Added to hand | Instance | Transfer update |
| ---: | ---: | ---: | --- | ---: | ---: |
| 6 | 15 | 1 | Jurrac Ptera (0x202E) | 47 | 128 |
| 5 | 14 | 1 | Jurrac Ptera (0x202E) | 47 | 128 |
| 2 | 4 | 3 | Jurrac Gallim (0x2174) | 71 | 129 |

**ARM.** Keep the original story settings. The test supplies the turn
and shuffle after setup. Run each pair after setting its level in C.

```sh
ninja sha1
python tools/check_duel_ai.py build/eur --resolve-fossil 6
# Set the maximum to 5.
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 5
# Set the maximum to 2.
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 2
```

The [check](../tools/check_duel_ai.py) passes on the local response
window at update 113. It supplies no choice to Narumi. The resolver
builds the list and requests kind 6. The AI builds it again. The
[selected index](code_progress.md#single-target-ai-selection)
appears after byte 0x89 in the recording. Only that row gets rank 1.
The check follows the instance through notification 26 into hand slot
5, then checks the other five cards and the 33 remaining deck entries
after the shuffle. The ARM harness serves genre records from NitroFS.

**melonDS.** Start with the maximum restored to 6. Apply only the two
[fixed deal assignments](#confirm-the-first-spell-in-melonds). Keep
the original rule order, decks and minimum. Run the first command pair,
change the maximum to 2, then run the second pair.

```sh
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --first-spell fossil --fossil-target ptera
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --first-spell fossil --fossil-target gallim
```

The isolated shop duel shows the same spell, then the named monster.
Narumi's deck drops from 34 to 33 and her hand returns to six face-down
cards. The display identifies the card name. Instance numbers and
the extra update for Gallim come from the ARM run. The card's English
description still says level 6 after the rule edit.

Restore both story assignments and the level 6 maximum, then run
`ninja mod sha1`. The two test paths use different turn setup. Restore
the story reads before running the ARM check again.

#### Change the target scoring inputs

With the level limit held at 2, change which monster Narumi takes
without editing either deck, the eligible cards or their stats.
Keep the original AI minimum and use the same seed as
[the search test](#follow-the-fossil-dig-search).

In [duel_ai_target_score.c](../src/ov005/duel_ai_target_score.c),
swap the last two arguments of the call inside `DuelAI_ScoreTarget`.

```c
return DuelAI_ScoreTargetStats(index, mode, work, scores, defense, attack);
```

This changes every user of this callback. It exchanges the two inputs
to the existing evaluator. It does not change the stored ATK or DEF.
Other effects and opponents may respond differently.

| Row | Monster | ATK / DEF | Original inputs | Swapped inputs |
| ---: | --- | --- | --- | --- |
| 0 | Jurrac Aeolo | 200 / 200 | 200, 200 | 200, 200 |
| 1 | Jurrac Aeolo | 200 / 200 | Skipped | Skipped |
| 2 | Jurrac Stauriko | 500 / 400 | 500, 400 | **400, 500** |
| 3 | Jurrac Gallim | 1200 / 0 | **1200, 0** | 0, 1200 |

The winning row is in bold. The [ARM check](../tools/check_duel_ai.py)
compares all four instance words in order, reads the stats and checks
the values passed to the evaluator. Both outcomes reach the hand on
update 129. The instance changes from 71 to 65, with 33 cards left in
the deck. At level 6 the immediate choice of Ptera bypasses this callback.

Start with the original story settings and level limit 2.

```sh
# Original argument order
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 2
# Swap the scoring inputs and keep the same limit
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 2 --defense-first
# Restore level 6 with inputs still swapped
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 6 --defense-first
```

For melonDS use the [fixed deal assignments](#confirm-the-first-spell-in-melonds)
and limit 2. Run `ninja mod` after each edit. With the original argument
order use `--fossil-target gallim`. With swapped inputs run

```sh
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --first-spell fossil --fossil-target stauriko
```

Restore `attack, defense`, the level 6 limit and the two story reads.
Run `ninja mod sha1` to return to the original build.

#### Change the extra priority list

Keep Fossil Dig at its original level 6 limit. Narumi can take any
of 15 monsters. To give Stauriko priority in place of Ptera, change
one entry in the [extra list](../src/ov005/duel_ai_extra_priority_cids.c).
This list is shared across decisions. The [earlier checks](code_progress.md#priority-target-selection)
can still give priority to other cards.

Start with the original story setup. Preview the two card names before
writing. The editor keeps the 14 CIDs unique and sorted for binary search.

```sh
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 6
python tools/ai_priority.py --replace-target 0x202E 0x20CE
python tools/ai_priority.py --replace-target 0x202E 0x20CE --write
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 6 --priority-stauriko
python tools/ai_priority.py --replace-target 0x20CE 0x202E --write
```

Only byte 0x02397368 in overlay 5 changes, from 0x2E to 0xCE.
With seed 44967 the ARM test sees the same 15 rows in order. The
original check succeeds on Ptera. The edited check visits CIDs
0x202E, 0x1FA1, 0x20CD, 0x1FA0, 0x2175 and 0x20CE. Both choices
finish on update 125 without calling the fallback scorer.

| Extra list | Row (zero-based) | Instance | Sixth card |
| --- | ---: | ---: | --- |
| Original | 1 | 47 | Jurrac Ptera |
| Edited | 11 | 65 | Jurrac Stauriko |

For the visible result, apply only the two [fixed turn and shuffle
assignments](#confirm-the-first-spell-in-melonds). Keep the original
spell order. Both runs show Fossil Dig first, then the named monster
and six cards in hand with 33 left in the deck.

```sh
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --first-spell fossil --fossil-target ptera
python tools/ai_priority.py --replace-target 0x202E 0x20CE --write
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --first-spell fossil --fossil-target stauriko
python tools/ai_priority.py --replace-target 0x20CE 0x202E --write
```

Restore the two story assignments and run `ninja mod sha1`.

#### Grow the conditional priority list

Add Jurrac Stauriko to the [conditional check](code_progress.md#priority-target-selection)
without removing any of its 34 cards. Unlike replacing Ptera in the
[extra list](#change-the-extra-priority-list), this keeps the first
choice at level 6. Use the original extra list, scoring and AI rules.

Start with `ninja sha1`. Set `FOSSIL_DIG_MAX_LEVEL` to 2 in
[duel_target_rules.c](../src/ov003/duel_target_rules.c). Run the control
with the original story settings.

```sh
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 2
```

Change the length of `gDuelAIConditionalCids` in
[duel_ai_lists.h](../include/ov005/duel_ai_lists.h) from 34 to 35.
Insert one line in [the array](../src/ov005/duel_ai_conditional_cids.c)
in ascending CID order.

```diff
     0x2020, // Morphtronic Bind
+    0x20CE, // Jurrac Stauriko
     0x21B2, // Reptilianne Servant
```

```sh
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 2 --grown-conditional
# Restore the level limit to 6 and keep the new entry.
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 6 --grown-conditional
```

With seed 44967 the four level 2 rows stay in order. The original
check passes over Aeolo, Stauriko and Gallim. The fallback scores
three rows and chooses Gallim on update 126. With the new entry the
check accepts Stauriko on update 125 and skips scoring. The duplicate
Aeolo stays in the list. At level 6 Ptera still wins before the
search reaches Stauriko.

The reader passes 70 bytes instead of 68. The entry and two bytes of
padding move the next table from 0x02397A94 to 0x02397A98 and consume
four bytes of final alignment. The [ARM check](../tools/check_duel_ai.py)
compares all 63 affected pointers and every other byte of overlay 5
with the expected result. The file stays the same size. This example
tests one insertion in this layout.

To watch the choice, set the limit back to 2 and apply only the
[fixed turn and shuffle](#confirm-the-first-spell-in-melonds). Run
the first command pair with the extra entry still present. Then undo
both the insertion and the length change for the second pair.

```sh
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --first-spell fossil --fossil-target stauriko
# Restore the 34-entry list and its declaration.
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --first-spell fossil --fossil-target gallim
```

Both reveals end with six cards in hand and 33 in the deck. Restore
the level limit to 6 and both story assignments. Run `ninja mod sha1`.

#### Change Dragon Ravine scoring

Use the general score for Dragon Ravine in mode 1. This bypasses the
whole mode 1 handler for that effect, including the Dragunity adjustment.
Other effects still call it. The [ARM test](../tools/check_dragon_ravine.py)
uses Narumi with the game's `WCS055_Levatein` deck in slot 22, side 1
first and seed 43. It substitutes the deck index in memory. Keep the
original story setup and archives for this test.

```sh
ninja sha1 mod
python tools/check_dragon_ravine.py build/eur/mod
```

In [DuelAI_ScoreTargetStats](../src/ov005/duel_ai_target_score.c), add
a check of the original effect ID. A negative result selects the
general comparison below the switch.

```diff
     case 1:
+        if (work->originalCid == 0x2359) { // Dragon Ravine
+            score = -1;
+            break;
+        }
         score = DuelAI_ScoreMode1(index, mode, work, scores, &attack, &defense);
```

```sh
ninja mod
python tools/check_dragon_ravine.py build/eur/mod --general
```

The trial search on update 125 prefers Dux in both builds. Narumi
discards Darkspear on update 144. With the same 11 candidates the
second search scores four distinct cards on update 165.

| Row | Monster | Before discard | Original after discard | Edited after discard |
| ---: | --- | ---: | ---: | ---: |
| 0 | Legionnaire | 201200 | 82700 | 201200 |
| 1 | Phalanx | 200500 | 200500 | 200500 |
| 3 | Dux | 201700 | 82200 | **201700** |
| 4 | Darkspear | 201000 | **201000** | 201000 |

With bit 0x40 at work offset 8 set, the handler at 0x0235D86C
checks for a Dragunity monster of level 3 or lower with effective
Dragon race in the graveyard. In this example it adds 500 to Dux's
ATK and 1500 to Legionnaire's, then returns 80000 plus the adjusted
value. Both scores fall below the general tier. The original game
takes a second Darkspear (instance 53) after discarding instance 55.
The edit takes Dux (instance 41). Both finish with five cards in hand
and 33 in the deck.

A separate two-card test isolates Dux and Legionnaire. With Darkspear
in the graveyard the edit changes the winner to Dux. Gold Sarcophagus
still selects Legionnaire. Substituting Aeolo for Darkspear or placing
Zombie World on the field gives Dux the higher score in both builds.
These controls use synthetic positions. The automatic duel uses the
actual draws and choices. The edit grows overlay 5 code by 20 bytes.
[The checked calls](dsd_fixes.md#overlay-5-target-rows) cover this route.

##### Watch Dragon Ravine in melonDS

Use the [deck filename index](formats/cards.md#deck-filename-index)
with a fresh CSV. Start with the unmodified sources. Keep any existing
build options when configuring the project.

```sh
python tools/deck_index.py export extract/eur_pac/Data_arc_pac/bin extract/eur/files/Data_arc_pac/deck.pac ../ravine.csv
python tools/configure.py eur --deck-index ../ravine.csv
ninja pac-sha1
```

Change only `22,RPG024_8_Narumi` to `22,WCS055_Levatein` in the CSV.
In [Story_PrepareDuel](../src/main/story_duel.c), use
`gDuelSetup.firstTurn = 1;` and `gDuelSetup.shuffleSeed = 43;` in
place of the reads at offsets 0x12 and 0x16. Leave 0x14 intact.

```sh
ninja mod pac
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --ravine-target darkspear
# Apply only the scoring change above.
ninja mod pac
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --ravine-target dux
```

The check verifies the deck redirect and looks for the revealed
monster after the deck falls to 33. Restore the scoring and story
sources and row 22. Run `ninja mod pac-sha1`, then restore the original
configuration and run `ninja sha1`.

#### Change the field spell that sets graveyard race

[Duel_GetGraveyardRace](../src/ov003/duel_graveyard_race.c) checks
both sides of the field. For a monster, Zombie World wins if its order
is higher than the order of effect key `0x0EB4`. A positive tie goes
to the latter. Without either effect the function reads the printed
race. A non-monster always uses the card table.

Try making Dragon Ravine take Zombie World's place in this calculation.
Keep the original scoring code, turn and seed reads. Run the first
check, then change just the following constant.

```sh
ninja mod
python tools/check_dragon_ravine.py build/eur/mod
```

```diff
-#define ZOMBIE_WORLD_CID        0x1EB1
+#define ZOMBIE_WORLD_CID        0x2359
```

```sh
ninja mod
python tools/check_dragon_ravine.py build/eur/mod --ravine-world
```

The same deal now leads to a different effect. Narumi discards Dragunity
Arma Leyvaten and sends Red-Eyes Darkness Metal Dragon from the deck
to the graveyard. The ARM check declines a response, checks that nine
cards qualify, then follows instance 35 from deck slot 8 to the
second graveyard slot. The four cards in hand stay there. This edit
affects every caller of the graveyard function, including the AI.
Other Zombie World rules and the printed card data stay intact.

To compare in melonDS, restore the constant, follow the
[turn, seed and CSV setup](#watch-dragon-ravine-in-melonds) and run
the Darkspear check. Apply only the constant change on top of that setup.

```sh
ninja mod pac
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --ravine-target graveyard
```

Look for the message selecting the send effect, 33 cards left in the
deck and two in the graveyard. The ARM check identifies both instances.
Restore the constant, story setup, CSV row and build options as above.

#### Give DNA Surgery priority over Piaano

When Symphonic Warrior Piaano and DNA Surgery have the same order,
Piaano normally wins. To reverse only this tie, track the order of
the last successful DNA Surgery declaration. A strict comparison
against every effect would also break ties with other attached effects.

Start with the unmodified sources.

```sh
ninja sha1 mod
python tools/check_piaano.py build/eur/mod
python tools/check_field_race.py build/eur/mod
```

In [Duel_ResolveFieldRace](../src/ov003/duel_race_resolver.c),
initialize a separate order to -1. Zero is a valid order for Piaano
when there is no active field declaration. Save the order only when
DNA Surgery passes the eligibility checks.

```diff
     s32 order = 0;
+    s32 dnaOrder = -1;
     s32 cid = FIELD(side, zone).cid;
```

```diff
                     order = FIELD(player, i).order;
+                    dnaOrder = order;
                     race = FIELD(player, i).effectValue;
```

A later field source must have a greater order, so an old DNA Surgery
order can no longer tie it. D. Tribe and Alien Brain can replace the
declaration at the same order. Clear the saved order at the two shared
assignments so Piaano can still win against those effects.

```diff
             case CID_SYMPHONIC_WARRIOR_PIAANO:
-                if (effect->order >= order) {
+                if (effect->order >= order && effect->order != dnaOrder) {
                     order = effect->order;
```

```diff
             dragon:
+                dnaOrder = -1;
                 race = CARD_RACE_DRAGON;
```

```diff
             reptile:
+                dnaOrder = -1;
                 race = CARD_RACE_REPTILE;
```

```sh
ninja mod
python tools/check_piaano.py build/eur/mod --dna-first
python tools/check_field_race.py build/eur/mod --dna-first
```

The test gives DNA Surgery order 7 and declares Dragon. Command 53
still registers Sea Serpent for Piaano on both sides. Only the
effective type at order 7 changes.

| Piaano order | Original | Edited |
| --- | --- | --- |
| 0 or 6 | Dragon | Dragon |
| 7 | Sea Serpent | Dragon |
| 8 | Sea Serpent | Sea Serpent |

Piaano's base stays Machine. Excluding field order 7 or disabling the
trap restores Sea Serpent. The ARM checks supply a target and field
state. The DNA Surgery replay checks a single declaration without
Piaano. Undo the five changes and repeat the first three commands.

#### Change the type registered by Piaano

Symphonic Warrior Piaano (0x246E) records a target and a type. You can
change what the effect applies while keeping the player's answer intact.
Start with the unmodified sources.

```sh
ninja mod
python tools/check_piaano.py build/eur/mod
```

In [Duel_ResolveChoiceEffect](../src/ov003/duel_choice_effect.c),
add the card header and separate Piaano from the other cases that use
the second choice. Keep the original assignment for Drumss and its peers.

```diff
+#include "card.h"
 #include "variables.h"
@@
     case 0x246D: // Symphonic Warrior Drumss
+        value = source->choices[1];
+        break;
     case 0x246E: // Symphonic Warrior Piaano
         value = source->choices[1];
+        if (value == CARD_RACE_SEA_SERPENT) {
+            value = CARD_RACE_ZOMBIE;
+        }
         break;
```

```sh
ninja mod
python tools/check_piaano.py build/eur/mod --piaano-zombie
```

The test starts on each side with a selected target and DNA Surgery
set to Dragon at order 7. It supplies Sea Serpent through the local
type prompt. The recorded answer and command 8 still contain 5.
Command 53 now registers Zombie (2). The ten-byte list entry has
kind 3 and the current order. A Machine answer still registers Machine.
Drumss, Battle Tuned and Scrap Rage exercise the shared callback.

| Order of Piaano | Original effective type | Edited effective type |
| --- | --- | --- |
| 0 or 6 | Dragon | Dragon |
| 7 | Sea Serpent | Zombie |
| 8 | Sea Serpent | Zombie |

Piaano's base type stays Machine. Excluding field order 7 leaves the
list value even at order 0. The comparison itself still comes from
the original resolver. This ARM check exercises a prepared field and
the real queue. Whether these effects can tie in a live duel is open.

In the edited mod the callback grows from 148 to 160 bytes and moves
to 0x0226C210. The next function stays at 0x02208848. The check without
the flag now rejects command 53. Undo both edits, run `ninja mod sha1`
and repeat the first check.

#### Prefer the earlier field attribute

With two active DNA Transplant declarations, the later one normally
wins. To keep the earlier declaration, change the order check in the
zone loop of [Duel_ResolveFieldAttribute](../src/ov003/duel_attribute_resolver.c).
Start with the unmodified sources.

```sh
ninja sha1 mod
python tools/check_field_attribute.py build/eur/mod
```

```diff
-                || ((FIELD(owner, slot).flags >> 26) & 1) || FIELD(owner, slot).order <= bestOrder) {
+                || ((FIELD(owner, slot).flags >> 26) & 1) || !FIELD(owner, slot).order
+                || (bestOrder && FIELD(owner, slot).order >= bestOrder)) {
```

```sh
ninja mod
python tools/check_field_attribute.py build/eur/mod --earliest
```

The editable link moves the resolver from 0x021B8E48 to 0x0226C210
as it grows from 1,116 to 1,124 bytes. The ARM test puts WATER on side 0 in zone 9 and WIND on side 1 in
zone 5. It checks the following results on both sides.

| WATER order | WIND order | Original | Edited |
| --- | --- | --- | --- |
| 8 | 7 | WATER | WIND |
| 7 | 8 | WIND | WATER |
| 7 | 7 | WATER | WATER |
| 0 | 7 | WIND | WIND |
| 8 | 0 | WATER | WATER |

Order zero is inactive. Ties keep the first zone visited, even when
the monster belongs to side 1. Doriado's base stays LIGHT. Removing
both declarations restores its 0x7A mask. This edit affects the
zone scan, including the branch for CID 0xEAD, which has no card
record in BYYP. The later pass over effects attached to the monster
keeps its own comparisons. A supplied Symphonic Warrior Drumss
effect can still replace WATER with WIND at equal order.

Undo the edit and repeat the first two commands. The two-source
test supplies the field in memory. The DNA Transplant replay has
one declaration and cannot distinguish the two policies.

#### Ignore opposing monster effects for Spirit Reaper

To keep Spirit Reaper as a valid target but skip its reaction marker
when an opposing monster targets it, replace the two adjacent case
labels in [Duel_AppendFieldTarget](../src/ov003/duel_field_target.c)
with the following block. Keep the existing call after the second label.

```c
        case SPIRIT_REAPER:
            if (source->side != side && Duel_IsMonsterEffectSource(source)) {
                break;
            }
            // Fall through.
        case REAPER_ON_THE_NIGHTMARE:
```

```sh
ninja mod
python tools/check_field_target.py build/eur/mod --ignore-opposing-monsters
python tools/check_reaper.py build/eur/mod --ignore-opposing-monsters
```

The [ARM test](../tools/check_field_target.py) supplies a field slot
and source record, executes the target writer and drains its commands.
Command 40 identifies the target in every case. The table shows when
command 53 adds a field entry with key 0x1596, type 2 and the source
instance. The target occupies a monster slot with nonzero position.

| Target | Opposing monster | Same-side monster | Spell or trap |
| --- | --- | --- | --- |
| Spirit Reaper | Yes → No | Yes | Yes |
| Reaper on the Nightmare | Yes | Yes | Yes |
| Reptilianne Servant | No | No | Yes |
| Saber Beetle | No | No | No |

The test checks the entry with both the original instance and another
one. It also checks position zero, the slot 4/5 boundary, off-field
sources and both players.

The [resolution test](../tools/check_reaper.py) keeps the resulting
field and resumes at step 7 after the effect body. A matching source
instance turns the first marker into a request for key 0x1598. The
field scan removes that second marker and schedules a transfer.
Command 48 moves the target to the graveyard.

With the edit, Spirit Reaper stays in its slot against the opposing
monster. A friendly monster or an opposing trap still sends it to the
graveyard. Changing only the resolving instance leaves Spirit Reaper
on the field in both builds. Reaper on the Nightmare still moves.
The opposing monster that targets Reptilianne Servant occupies slot 4.
Its presence triggers a [separate check](#let-reptilianne-servant-ignore-opposing-monsters)
even without either marker. Servant stays when it is alone.

These are prepared ARM positions. The test supplies the source record,
serves file reads from the ROM and intercepts UI calls. It does not
play a legal activation from the start of a duel.

Remove the added condition and comment, run `ninja sha1 mod`, then
repeat both tests without the option.

#### Make Servant react to opposing monster effects

To change the targeting rule independently of the presence rule, edit
only the condition under `case REPTILIANNE_SERVANT` in
[Duel_AppendFieldTarget](../src/ov003/duel_field_target.c).

```c
            if (!Duel_IsMonsterEffectSource(source) || source->side != side) {
                Duel_QueueSlotEffect(side, slot, SPIRIT_REAPER, 2, source->instance);
            }
```

```sh
ninja mod
python tools/check_field_target.py build/eur/mod --rival-marker
python tools/check_reaper.py build/eur/mod --rival-marker
python tools/check_servant_equip.py build/eur/mod
```

The first test checks the target and marker while the second follows
the card to its final slot. A monster in the opposing center would
already make Servant leave by the [presence rule](#let-reptilianne-servant-ignore-opposing-monsters).
To isolate targeting, the resolution test leaves Servant alone and
supplies a monster source with slot 14. It resumes after the effect
body. These are prepared ARM cases. They do not demonstrate a live
activation in melonDS.

| Source targeting Servant | Original | Edited |
| --- | --- | --- |
| Opposing monster off the field | Stays | Goes to the graveyard |
| Same-side monster off the field | Stays | Stays |
| Opposing monster off the field, different instance at resolution | Stays | Stays |
| Opposing trap | Goes to the graveyard | Goes to the graveyard |

The edit preserves command 40. An opposing monster now also queues
the 0x1596 marker. Only a matching source instance converts it to
0x1598. The equipment test plays the same summons and spells for both
players. Axe of Despair still fails to keep Servant on the field.

Restore the original condition `if (!Duel_IsMonsterEffectSource(source))`,
run `ninja sha1 mod` and repeat the first two tests without `--rival-marker`.

#### Let Reptilianne Servant ignore opposing monsters

The field scan at 0x02245264 normally sends Servant to the graveyard
when either player has another face-up monster. To count only friendly
companions, edit [duel_field_effect_check.c](../src/ov003/duel_field_effect_check.c).
Keep the [monster counters](../src/ov003/duel_monster_count.c) unchanged.
Other rules and the AI use them too.

Replace the include with this block.

```c
#include "ov003/duel_field_transfer.h"
#include "ov003/duel_field_order.h"
#include "ov003/duel_field_resolver.h"

#define REPTILIANNE_SERVANT 0x21B2
#define RESOLVED_TARGET_MARKER 0x1598
```

In `Duel_CheckFieldEffectWithOption`, replace the return statement
with the following code.

```c
    if (source->cid == REPTILIANNE_SERVANT && source->side == side && source->slot == slot
        && mode == 0 && option == 0 && !Duel_HasSlotEffect(side, slot, RESOLVED_TARGET_MARKER)
        && Duel_CountMonstersByPosition(side, 1) == 1
        && Duel_CountMonstersByPosition(1 - side, 1) > 0) {
        return FALSE;
    }
    return func_ov003_021b021c(source, side, slot, mode, option, 0);
```

The check receives Servant as both source and target. One friendly
monster includes Servant itself. The check for key 0x1598 preserves
the [targeting reaction](#ignore-opposing-monster-effects-for-spirit-reaper)
when an opposing trap targets Servant while a monster is also present.
Both paths reach the same function with the same source and slot.

```sh
ninja mod
python tools/check_reaper.py build/eur/mod --friendly-only
```

| Other cards on the field | Original | Edited |
| --- | --- | --- |
| None | Stays | Stays |
| Opposing face-up Saber Beetle or Reptilianne Gorgon | Leaves | Stays |
| Friendly face-up Saber Beetle, with or without an opposing monster | Leaves | Leaves |
| Opposing trap targeting Servant, with or without an opposing monster | Leaves | Leaves |

The [ARM test](../tools/check_reaper.py) prepares both sides, runs the
field scan and follows queued transfers to the graveyard. The targeting
cases resume after the effect body. To see the presence check during
a duel, keep the edit for the following replay.

##### Replay two normal summons in melonDS

```sh
python tools/check_servant.py build/eur/mod --friendly-only
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --servant --friendly-only
```

The [recording test](../tools/check_servant.py) replaces the single
0x2226 in a copy of `rpg001_0_syoki.ydc` with 0x21B2. It leaves
`rtlr009.ydc` unchanged. The game sorts and shuffles the decks with
seed 0xABC123. Player 1 summons Gladiator Beast Laquari from hand
index 5 and ends the turn. Player 0 summons Reptilianne Servant from
index 0 and surrenders after the effect resolves. Both players choose
the center slot. The test checks the available commands before sending
the choices. It never writes either monster to a field slot.

The ARM run supplies controller replies and card file reads. Both
builds record the same 835 bytes. Playback uses the recorded actions.
The original sends instance 60 to the graveyard on turn 2. The edit
leaves it in the center slot. Both hands have five cards and both
decks have 34. Laquari stays on the field.

The [melonDS check](../tools/check_melonds_replays.py) opens the saved
replay through Records on a temporary English profile. After YOU WIN
clears, it checks both center slots and the opposing graveyard in one
frame before returning to the list. The result comes from surrender.
This replay covers the presence check. Targeting by a trap is still
tested with prepared positions.

Undo both source changes, run `ninja sha1 mod` and repeat the three
checks without `--friendly-only`.

#### Keep Axe of Despair on Reptilianne Servant

Use two edits together. Selecting Servant as a target queues a
reaction marker. Once the spell resolves, the [field scan](code_progress.md#target-reactions)
can also find the equipped card directly. Removing the marker alone
still sends both cards to the graveyard.

1. In [duel_field_target.c](../src/ov003/duel_field_target.c), add
   `#define AXE_OF_DESPAIR 0x10D6` next to the card IDs. In the
   `REPTILIANNE_SERVANT` case, replace the opening line of the
   monster-source check with these lines. Keep its body and closing brace.

```c
            if (source->cid == AXE_OF_DESPAIR && source->side == side) {
                break;
            }
            if (!Duel_IsMonsterEffectSource(source)) {
```

2. In [duel_target_reaction.c](../src/ov003/duel_target_reaction.c),
   include `"ov003/duel_field_order.h"` and add the same definition.
   Replace cases 10 and 11 with the following code.

```c
    case 10:
        if (*cid == REPTILIANNE_SERVANT) {
            s32 zone = node->source >> 8;

            if (zone >= 5 && zone <= 10 && Duel_GetFieldCid(node->source & 1, zone) == AXE_OF_DESPAIR) {
                return FALSE;
            }
        }
        // Fall through.
    case 11:
        return TRUE;
```

The first change skips the marker only for a same-side Axe of Despair.
The second skips the kind-10 node for that equipment in either player's
spell zone. The original marker still applies to an opposing source.

```sh
ninja mod
python tools/check_field_target.py build/eur/mod --allow-axe
python tools/check_servant_equip.py build/eur/mod --allow-axe
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --servant-equip --allow-axe
```

Use the [same two decks](#replay-two-normal-summons-in-melonds) with
seed 34. Player 1 passes, leaving the field empty. Player 0 summons
Servant from hand index 3, places the equipment in slot 7 and selects
Servant in slot 2. The [ARM test](../tools/check_servant_equip.py)
checks the controller options, accepted instance 60, command 40,
marker, successful equip and both final zones. It repeats the duel
with Lucky Iron Axe. The two logs differ by one hand selection byte.

| Equipment after the summon | Original | Edited |
| --- | --- | --- |
| Axe of Despair, hand index 2 | Both cards leave | Both stay |
| Lucky Iron Axe, hand index 3 | Both cards leave | Both cards leave |

The [melonDS test](../tools/check_melonds_replays.py) plays the
843-byte Axe of Despair recording through Records. After the surrender
banner clears, it checks the monster and spell slots and the graveyard
together. The edited result shows 1,100 ATK. The ARM checks also cover the opposing source and Lucky Iron Axe.
Undo both edits, run `ninja sha1 mod` and repeat the three commands
without `--allow-axe`.

#### Allow only the opponent's Axe

Start with [both edits above](#keep-axe-of-despair-on-reptilianne-servant).
In `Duel_AppendFieldTarget`, replace `source->side == side` with
`source->side != side`. Keep the kind-10 exception in
`Duel_IsTargetReaction` unchanged. The field scan can identify the
equipment from its slot. Only the earlier target check compares the
source and target sides.

```sh
ninja mod
python tools/check_field_target.py build/eur/mod --allow-rival-axe
python tools/check_servant_equip.py build/eur/mod --allow-rival-axe
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --rival-equip --allow-rival-axe
```

The opposing replay uses seed 66 and the same starter deck as above.
Replace the first card (0x1C77) in `rtlr009.ydc` with Servant (0x21B2)
in memory before sorting. Player 1 summons Servant from hand index 3
into slot 2 and passes. Player 0 activates Axe of Despair from index 1
in slot 7 and selects the opposing monster. Command 40 identifies
instance 77 on side 1. The original also queues command 53, and both
cards go to their respective owners' graveyards after the equip resolves.

The edited replay keeps the spell and the opposing monster on the
field. The melonDS check reads both slots and both graveyards in one
frame after the surrender banner clears. The ARM check plays both
sides of the rule and repeats each choice with Lucky Iron Axe.

| Rule | Own Axe | Opposing Axe | Lucky Iron Axe on either side |
| --- | --- | --- | --- |
| Original | Both leave | Both leave | Both leave |
| `--allow-axe` | Both stay | Both leave | Both leave |
| `--allow-rival-axe` | Both leave | Both stay | Both leave |

Undo both C edits, run `ninja sha1 mod` and repeat the three commands
without `--allow-rival-axe`. Keep `--rival-equip` to play the same
843-byte recording.

#### Limit and automatically select a revival target

The target rule controls which monsters qualify. The selection
callback controls when a player or the AI has to choose. You can
change either one without changing the AI's scoring formula.

In [duel_target_rules.c](../src/ov003/duel_target_rules.c), change
only the row for Call of the Haunted. Keep its original flags and
add an inclusive upper bound (bit 23) of level 5 (bits 18–21).

```c
    { 0x137D, -1, Duel_ListGraveyardTargets, 0x00010002 | (1u << 23) | (5u << 18) },
```

In [Duel_SelectEffectTarget](../src/ov003/duel_effect_target.c),
add this case immediately above Tuner Capture inside the
`count == 1` block.

```c
            case 0x137D: // Call of the Haunted
```

```sh
ninja mod
python tools/check_revival_selection.py build/eur/mod --level-five --auto-call
```

Use only the flag for the edit you made if testing one at a time.
The flags set expectations. They do not modify the ROM.

| Edits | Grasschopper (level 5) and Saber Beetle (level 6) | Saber Beetle alone |
| --- | --- | --- |
| None | AI selects Saber Beetle | AI selects Saber Beetle |
| Automatic only | AI selects Saber Beetle | Automatic Saber Beetle |
| Level only | AI selects Grasschopper | No target |
| Both | Automatic Grasschopper | No target |

The [ARM test](../tools/check_revival_selection.py) checks both orders,
each monster alone and an empty graveyard. Monster Reborn keeps the
original behavior. The automatic path sets index zero and skips the AI
job. The next callback still records the instance and queues command 40.
In this setup the first side 0 evaluation is −2000 on the automatic
path and −1300 after an AI request. The final prediction is the selected
monster's ATK in both cases. The effect is staged after the deal.
Activation and resolution in a live duel remain untested.

Undo both edits, run `ninja sha1 mod` and repeat the check without flags.

#### Follow the revival through placement

Use `--resolve` to see which monster leaves the graveyard. Start
with the stock rules, then apply the [level limit and automatic
selection](#limit-and-automatically-select-a-revival-target) in order.
Rebuild after each edit.

```sh
ninja mod
python tools/check_revival_selection.py build/eur/mod --resolve
# Apply only the level 5 limit.
ninja mod
python tools/check_revival_selection.py build/eur/mod --resolve --level-five
# Keep the limit and add the automatic choice.
ninja mod
python tools/check_revival_selection.py build/eur/mod --resolve --level-five --auto-call
```

With both monsters in the graveyard, either order gives these results.

| Effect and edit | Choice | Summoned | Left in the graveyard |
| --- | --- | --- | --- |
| Call of the Haunted, stock | AI | Saber Beetle | Grasschopper |
| Call, level 5 limit | AI | Grasschopper | Saber Beetle |
| Call, limit and automatic choice | Automatic | Grasschopper | Saber Beetle |
| Monster Reborn, all three builds | AI | Saber Beetle | Grasschopper |

With the limit, Saber Beetle alone gives Call no target and no summon.
The level edit changes one byte at 0x02271962. Adding the automatic
case moves the selector to 0x0226C210 on the editable link.

The [ARM test](../tools/check_revival_selection.py) stages the pending
effect and graveyard after the deal. During prediction the selected
instance appears in zone 3 while it remains in the graveyard. The
test checks that the [simulation rolls back](code_progress.md#ai-revival-preview)
before the game processes command 40. That command moves the chosen
instance to the end of the active graveyard.

The test then calls the effect's resolution callback and polls the
summon between duel updates. Events 26 and 57 must move that same
instance to zone 0. The game removes it from the graveyard and leaves
both existing monsters in place. The test supplies the dispatch
stages. A [separate check](#keep-the-monster-when-call-leaves-the-field)
covers the trap link. Live activation remains untested.

Restore both C files, run `ninja sha1 mod` and repeat the first check.

#### Keep the monster when Call leaves the field

To let a revived monster stay when Call of the Haunted goes to the
graveyard or back to the hand, edit
[duel_linked_removal.c](../src/ov003/duel_linked_removal.c).
This is a change to the removal rule. The game still establishes the
link after the summon.

First run the control with the original list.

```sh
ninja mod
python tools/check_revival_link.py build/eur/mod
```

Replace the **fifth entry** `CALL_OF_THE_HAUNTED` with a second
`0x1366`. Leave the definition at the top alone. The code searches
40 sorted IDs. Repeating the preceding value removes 0x137D from the
search without adding another card or changing the table size.

```sh
ninja mod
python tools/check_revival_link.py build/eur/mod --keep-monster
```

| First card sent to the graveyard | Original result | Edited result |
| --- | --- | --- |
| Call of the Haunted | Call, then Saber Beetle | Only Call. Saber Beetle stays on the field. |
| Saber Beetle | Saber Beetle, then Call | Saber Beetle, then Call |

The [ARM test](../tools/check_revival_link.py) runs each direction
through both the destruction and send-to-graveyard helpers. In this
position they produce the same moves. The final field check also
confirms that the surviving monster has no remaining link. The edit
changes one byte at 0x0226E948 on the regular layout.

The test prepares a pending effect, puts Saber Beetle in the graveyard
and uses a spare deck instance for Call in zone 5. It supplies the
target, then runs the [summon](#follow-the-revival-through-placement)
and checks the [link](code_progress.md#field-links) on the monster in
zone 0. Another copy of Call in the same slot cannot stand in for the
original instance. Monster Reborn places the monster without the link.
For a return to the hand, the test runs field action 3 through
0x0219DC4C. Its helper at 0x021CF538 queues destination 11 with flags
zero. Changing just the destination of a graveyard transfer would
leave different flags and can send Call to the graveyard by mistake.

| Card returned to hand | Original result | Edited result |
| --- | --- | --- |
| Call of the Haunted | Saber Beetle goes to the graveyard. | Saber Beetle stays on the field. |
| Saber Beetle | Call stays on the field. | Call stays on the field. |

In each case the selected instance joins the owner's hand and the
link is cleared. The other hand stays intact. The test supplies the
action directly. It does not activate the trap in a live duel.

Restore the fifth entry and run `ninja sha1 mod`.

#### Return Call to the deck in field action 3

Field action 3 normally returns a card to the hand. Action 4 returns
it to the deck. To redirect only Call of the Haunted in action 3, edit
[duel_hand_return.c](../src/ov003/duel_hand_return.c). The dispatcher
at 0x0219DC4C supplies a source CID of zero. Read the selected field
slot to identify the card.

Start with the unmodified removal list and run the control.

```sh
ninja mod
python tools/check_revival_link.py build/eur/mod
```

Add these lines after the card header.

```c
#include "variables.h"

#define CALL_OF_THE_HAUNTED 0x137D
```

After the local `DuelEffectSource source = { 0 };` declaration, add

```c
    s32 target = gDuelState.players[side & 1].field[slot].cid;
    s32 destination = target == CALL_OF_THE_HAUNTED ? FIELD_TO_DECK : FIELD_TO_HAND;
```

Change the final call to `Duel_QueueFieldTransfer(&source, mask, destination, 0);`.
Keep the flags at zero.

```sh
ninja mod
python tools/check_revival_link.py build/eur/mod --deck-call
python tools/check_destruction.py build/eur/mod
```

The hand action grows from 74 to 128 bytes and moves to 0x0226C210.
The original 76-byte aligned span stays empty. The [deck action](../src/ov003/duel_deck_return.c)
remains at 0x021CF5C8. The ARM check follows the selected instance
through command 63. It appears at index zero of the deck, preserving
the order of the other cards. Saber Beetle still goes to the graveyard.
Choosing Saber Beetle instead returns it to the hand and leaves Call
in play. Action 4 still returns either card to the deck.

The destination and the [removal list](#keep-the-monster-when-call-leaves-the-field)
can change independently. Apply both edits and run

```sh
ninja mod
python tools/check_revival_link.py build/eur/mod --deck-call --keep-monster
```

Now Call returns to the deck and Saber Beetle stays on the field
without a link. With the list edit alone, action 3 returns Call to
the hand and action 4 puts it in the deck. Both leave Saber Beetle
in play. The test supplies field actions after a prepared summon.
It does not cover live activation or other effects that queue a
transfer directly.

Restore both files and run `ninja sha1 mod`.

#### Return Laquari before the second summon

Start with the unmodified game rules. In the [two-summon replay](#replay-two-normal-summons-in-melonds),
Laquari occupies the opposing center when Servant enters play. Servant
goes to the graveyard. Move Laquari first and Servant stays in play.

Generate the recording and inspect its action boundaries. Choose new
output names for each run. Keep these files outside the repository.

```sh
ninja mod
python tools/check_servant.py build/eur/mod --export-entry ../base.bin
python tools/replay_returns.py ../base.bin --list-actions
```

Find `0x337  03 04 b0` in this recording. Insert a return immediately
before it, then change the destination in a second copy.

```sh
python tools/replay_returns.py ../base.bin --insert-before 0x337 --action hand --side 1 --zone 2 --output ../hand.bin
python tools/replay_returns.py ../hand.bin --offset 0x337 --action deck --output ../deck.bin
python tools/check_servant.py build/eur/mod --return-entry ../hand.bin
python tools/check_servant.py build/eur/mod --return-entry ../deck.bin
```

Each 839-byte entry must match the original 835 bytes apart from the
length and the inserted action. The ARM check plays from the opening
deal without supplying any choices. It tracks the returned instance
because another Laquari is already in hand. It checks the hand after
shuffling, the order of the deck, both centers and both graveyards.

| Return | Cards in hand | Cards in deck | Opposing center | Servant |
| --- | ---: | ---: | --- | --- |
| None | 5 | 34 | Laquari | Graveyard |
| Hand | 6 | 34 | Empty | Center |
| Deck | 5 | 35 | Empty | Center |

On Windows, run one replay at a time in melonDS.

```sh
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --servant --return-entry ../hand.bin
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --servant --return-entry ../deck.bin
```

Each run creates an isolated save, opens Records and checks the field,
hand and deck counter after YOU WIN. It returns to the list and reads
the saved entry back. This is a scripted replay action. It does not
grant a new command in a live duel. The offset and occupied slot are
specific to this recording. See the [entry format](formats/save.md#field-returns-in-a-replay)
before trying a different one.

#### Edit a recorded field return

Use [replay_returns.py](../tools/replay_returns.py) to list or edit an
[unpacked replay entry](formats/save.md#field-returns-in-a-replay).
The following example generates one from the linked game. Choose new
output names each time. Both tools refuse to overwrite existing files.

```sh
ninja mod
python tools/check_revival_link.py build/eur/mod --replay --export-return ../hand.bin
python tools/replay_returns.py ../hand.bin
python tools/check_revival_link.py build/eur/mod --play-return ../hand.bin
```

The example has a single return at `0x2e0` for side 0, zone 5. Use the
offset printed for your own entry. Change only the action to return
Call to the deck, or change only the zone to return Saber Beetle.

```sh
python tools/replay_returns.py ../hand.bin --offset 0x2e0 --action deck --output ../deck.bin
python tools/check_revival_link.py build/eur/mod --play-return ../deck.bin
python tools/replay_returns.py ../hand.bin --offset 0x2e0 --zone 0 --output ../beetle.bin
python tools/check_revival_link.py build/eur/mod --play-return ../beetle.bin
```

| Example | Call of the Haunted | Saber Beetle |
| --- | --- | --- |
| `hand.bin` | Hand | Graveyard |
| `deck.bin` | Deck index zero | Graveyard |
| `beetle.bin` | Field | Hand |

To distinguish a change to the recording from a change to the rules,
apply [both C edits](#return-call-to-the-deck-in-field-action-3) and
reuse the original file.

```sh
ninja mod
python tools/check_revival_link.py build/eur/mod --play-return ../hand.bin --deck-call --keep-monster
```

The same hand action now sends Call to the deck and leaves Saber
Beetle on the field. Restore both C files and run `ninja sha1 mod`.

The ARM check starts with a seeded deal and prepares the summon,
including the effect and target. The field dispatcher writes the
return and the game writer adds the end marker. The check fills in
the length normally set at cleanup. It recreates the position before
reading the return at the recorded cursor. The log alone cannot
reconstruct that position. `--play-return` accepts this example's
prefix with a single final return on side 0 in zone 0 or 5. It does
not play a full duel or load the file in melonDS.

#### Prefer Grasschopper for Call of the Haunted

Add this block just before `return score;` in
[DuelAI_ScoreTargetStats](../src/ov005/duel_ai_target_score.c).
It affects mode 0 for this source and target in the graveyard.
It leaves the monster's stats and the list of legal targets alone.

```c
    if (mode == 0 && work->originalCid == 0x137D /* Call of the Haunted */
        && zone == 14 && cid == 0x1C1F /* Grasschopper */) {
        score += 51;
    }
```

```sh
ninja mod
python tools/check_revival_selection.py build/eur/mod --bonus 51
```

The [ARM test](../tools/check_revival_selection.py) starts after
the local Narumi deal with seed 44967. It stages the field, graveyard,
AI controller and pending effect. The game's selection callback builds
the list, requests an AI decision and records the answer. The test
observes the scores and checks the chosen instance in the effect,
command 40 and the field prediction. It does not activate or resolve
the card in a live duel.

| Call bonus | Saber Beetle | Grasschopper | Target with both available | Predicted side 0 score |
| ---: | ---: | ---: | --- | ---: |
| 0 | 202400 | 202350 | Saber Beetle | 2400 |
| 50 | 202400 | 202400 | First in the graveyard | 2400 or 2350 |
| 51 | 202400 | 202401 | Grasschopper | 2350 |

For the tie, change 51 to 50 in C, rebuild and use `--bonus 50`.
The option only sets expectations. Both graveyard orders are tested.
Monster Reborn keeps the original scores. Both effects take a lone
Grasschopper and finish without a prompt for an empty graveyard.

Remove the block, run `ninja sha1 mod` and repeat the check without
`--bonus`.

#### Skip one revival in the AI preview

The AI can evaluate a pending effect as if its target were already
on the field. To ignore Call of the Haunted in that prediction,
insert the following block before `if (!started)` in
[DuelAI_PreviewFieldTarget](../src/ov005/duel_ai_field_preview.c).

```c
    if (sourceCid == 0x137D /* Call of the Haunted */) {
        return started;
    }
```

```sh
ninja mod
python tools/check_field_preview.py build/eur/mod --skip-call
```

The [ARM test](../tools/check_field_preview.py) takes three monsters
from the decks after the local Narumi deal with seed 44967. It puts
Level Eater on side 0, Jurrac Velo on side 1 and Saber Beetle in
side 0's graveyard. The game lists Saber Beetle as the only target.
The test supplies a pending effect with that target. The AI chooses
whether to evaluate again.

| Pending effect | Passes | Final score for side 0 | Rules 455, 456 and 457 for side 0 |
| --- | ---: | ---: | ---: |
| Call of the Haunted, one target | 2 | 2400 → −2000 | 1 → 0 |
| Monster Reborn, one target | 2 | 2400 | 1 |
| Call of the Haunted, zero or two targets | 1 | −2000 | 0 |
| Call of the Haunted, stale target zone | 2 | −2000 | 0 |

Side 1 sees the opposite scores and rule results. The edit changes
the simulated placement. The second pass still runs for a single
target. The actual field and active graveyard stay unchanged. These
checks do not cover trap activation or resolution in a live duel.

Remove the block, run `ninja sha1 mod` and repeat the test without
`--skip-call`.

#### Let Prime Material Falcon check its zone

Set `DUEL_AI_FALCON_ZONE_CHECK` to 1 in
[duel_ai_prime_material.c](../src/ov005/duel_ai_prime_material.c).
When the score difference is zero and the usual response check fails
against an opposing candidate, Falcon now gets the same extra check
as Dragon. The other candidate's mask must include the responding
card's zone. Both cards still have to pass the final check.

```sh
ninja mod
python tools/check_field_delta.py build/eur/mod --falcon-zone
```

[The ARM test](../tools/check_field_delta.py) places the responding
candidate in zone 2 on side 1 and uses an opposing Thousand-Eyes Idol
candidate in stack slot 4. Both primary scores are zero. Bit 18 selects
the responder's zone. In this example bit 27 lets the final check pass.

| Idol mask | Dragon before → after | Falcon before → after |
| --- | --- | --- |
| Bits 18 and 27 | 1 → 1 | 0 → 1 |
| Only bit 18 | 0 → 0 | 0 → 0 |
| Only bit 27 | 0 → 0 | 0 → 0 |
| Bits 19 and 27 | 0 → 0 | 0 → 0 |

The test observes the [rule and mask calls](code_progress.md#ai-field-scores)
with supplied candidates and scores. It does not play out a duel.
To combine this change with the [score edit](#break-field-score-ties-at-minus-one),
enable both options and pass both `--falcon-zone` and `--break-minus-one`.
Restore both defines to 0, run `ninja sha1 mod` and repeat the check
without flags.

#### Break field score ties at minus one

In [duel_ai_field_delta.c](../src/ov005/duel_ai_field_delta.c), set
`DUEL_AI_BREAK_MINUS_ONE_TIES` to 1. This extends the secondary
comparison to primary scores tied at −1. The original tie at −2
still uses the secondary scores. All six callers share the change.

```sh
ninja mod
python tools/check_field_delta.py build/eur/mod --break-minus-one
```

[The ARM test](../tools/check_field_delta.py) supplies current and
initial scores after preparing the local Narumi deal with seed 44967.
It uses flag 14 to keep the scores fixed. Prime Material Dragon and
Prime Material Falcon each face an opposing Thousand-Eyes Idol
candidate. Both rules produce these results on either side.

| Primary, initial → current | Secondary, initial → current | Difference before → after | Rule result before → after |
| --- | --- | --- | --- |
| −1 → −1 | 0 → 1 | 0 → 1 | 1 → 0 |
| −1 → −1 | 1 → 0 | 0 → −1 | 1 → 1 |
| −2 → −2 | 0 → 1 | 1 → 1 | 0 → 0 |
| −2 → −1 | 1 → 0 | 1 → 1 | 0 → 0 |

A worse secondary score can change the difference while leaving
the rule response intact. These are [rule calls](code_progress.md#ai-field-scores)
with prepared inputs. A live duel may present different candidates.
Restore the define to 0, run `ninja sha1 mod` and repeat the check
without `--break-minus-one`.

#### Accept direct attacks with zero predicted damage

Set `DUEL_AI_ACCEPT_ZERO_DIRECT` to 1 in
[duel_ai_battle_mask.c](../src/ov005/duel_ai_battle_mask.c).
This lets the AI count a direct attack when neither player would
take damage. It requires target 5, no status on the attacking side,
an empty zone mask and a zero outcome. The prediction stays intact.

```sh
ninja mod
python tools/check_battle_preview.py build/eur/mod --accept-zero
```

In separate positions with Thousand-Eyes Idol or Soitsu in zone 2 on
side 0, the target mask changes from 0 to 32. The [field score cache](code_progress.md#ai-battle-predictions)
now records bit 17 as accepted. Side 0 scores change from (−2, +1)
to (+1, +1) and side 1 scores from (−1, −2) to (−2, −2). Rules 455
through 457 each switch from 0 to 1. Laquari, Idol on side 1 and
Idol facing Laquari keep their original scores. The ARM test checks
prepared positions up to the rule response. It does not play a turn.

To combine this change with the [Idol preference](#value-one-direct-attack-in-the-ai-preview),
enable both options and pass both `--accept-zero` and `--prefer-idol`.
Idol then predicts one point and Soitsu still predicts zero. Both count.
Restore both defines to 0, run `ninja sha1 mod` and repeat the check
without flags.

#### Value one direct attack in the AI preview

In [duel_ai_battle_preview.c](../src/ov005/duel_ai_battle_preview.c),
set `DUEL_AI_DIRECT_ATTACK_CID` from 0 to `0x1283` (Thousand-Eyes Idol).
The AI now assigns one point of predicted damage to the opponent when
the selected card in a monster zone attacks target 5 and neither side
would take damage. The check uses the CID stored in the attacker's slot.
The option applies to every caller of this preview.

```sh
ninja mod
python tools/check_battle_preview.py build/eur/mod --prefer-idol
```

[The ARM test](../tools/check_battle_preview.py) starts each position
from a fresh local Narumi deal with seed 44967. With Idol in zone 2 on
side 0 and no defender, the AI now counts the attack. The primary
score changes during the first evaluation, before the refresh copies
it. Rivalry of Warlords, Gozen Match and Battle of the Elements each
return 1 instead of 0. Both life totals and the two tested slots
stay unchanged during the prediction.

| Position | Side 0 scores before | Side 0 scores after | Side 1 scores before | Side 1 scores after |
| --- | --- | --- | --- | --- |
| Idol on side 0 | −2, +1 | +1, +1 | −1, −2 | −2, −2 |
| Soitsu on side 0 | −2, +1 | −2, +1 | −1, −2 | −1, −2 |
| Laquari on side 0 | 1800, 1800 | 1800, 1800 | −1800, −1800 | −1800, −1800 |
| Idol on side 1 or Idol facing Laquari | −2000, −2000 | −2000, −2000 | 2000, 2000 | 2000, 2000 |

These are [AI estimates](code_progress.md#ai-battle-predictions) in
prepared positions. The test stops short of an actual attack or a live
AI turn. Restore 0, run `ninja sha1 mod` and repeat the check without
`--prefer-idol`. Each build must reject the other prediction.

#### Prefer immediate battle damage

Set `DUEL_AI_DAMAGE_FIRST` to `TRUE` in
[duel_ai_attack_compare.c](../src/ov005/duel_ai_attack_compare.c)
and enable [full comparison](#compare-all-attackers-before-choosing).
Leave the tie priority, score cap and order overrides at zero.
Use first turn 0 and seed 44967 in the [shop duel](#choose-the-defender-for-an-ai-attack).

```sh
# Full comparison alone with the fixed deal.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order compare
# Enable DUEL_AI_DAMAGE_FIRST as well.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order damage
# Restore both switches and the original deal.
ninja sha1 mod
```

The new comparison applies to different attackers facing the same
monster, including in simulations. Earlier decisions such as outcome,
priority and affected zone count still take precedence. If the hits
differ, the larger one wins before the full opposing score is compared.
Equal damage falls through to the original scoring rules. A single
attacker choosing a target and two direct attacks keep their old rules.

On turn 2 Guaiba still destroys Gilasaurus for 300 damage. End turn 3
without playing a card. With Dino, Guaiba and Protops on the field,
full comparison alone chooses Guaiba on turn 4 and leaves 2900 LP and
an extra Dino. The damage preference chooses Protops, leaving 2800 LP
and no extra Dino. Guaiba's extra term remains 2300 in both builds.
The comparator grows from 0x604 to 0x630 bytes and moves to 0x02391590.

In melonDS the edited build showed Protops attacking Skull Servant
for 1500, then Dino and Guaiba each hitting directly for 1700.
Three monsters remained on Narumi's field at the start of Main Phase 2.
Check those starting monsters before comparing damage across runs.

#### Cap Guaiba's extra score

To make Narumi prefer immediate battle damage in the three-attacker
example, enable [full comparison](#compare-all-attackers-before-choosing)
and set `DUEL_AI_GUAIBA_EXTRA_CAP` to 699 in
[duel_ai_attack_plan.c](../src/ov005/duel_ai_attack_plan.c).
Leave the tie priority and order overrides at zero. Zero disables
the cap. The planner limits only the opponent's extra term when
comparing multiple attackers, after an ordinary search returns a
monster target and the attacking side projects CID 0x20CD. The
condition uses the projected CID.
It can also affect simulated choices. The preview and damage rules
stay unchanged.

Use first turn 0 and seed 44967 from the [shop deal](#choose-the-defender-for-an-ai-attack).

```sh
# Full comparison on, cap zero.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order compare
# Set the cap to 699.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order cap699
# Restore the original deal, comparison switch and cap.
ninja sha1 mod
```

The [ARM check](../tools/check_attack_target.py) observes two additions
in the original preview. In this position the call at 0x022E3BD8
takes side 1 and CID 0x20CD and returns 1700. The store at 0x022E3BEE
adds that to the opposing side's extra term. The call at 0x022EAC7A
takes side 0 and zone 3 and returns 600 for Skull Servant. The store
at 0x022EAC8A adds it to the same term. Guaiba's prediction still
contains 2300. Protops receives only 600.

On turn 2, Guaiba still destroys Gilasaurus for 300 damage. On turn 4
the capped score is 1400 + 699, just below Protops at 1500 + 600.
Protops destroys Skull Servant, then Dino and Guaiba attack directly.
The player has 2800 LP and Narumi has no extra Dino. The test also
compares copies of the results with 699, 700 and 701. At equality
the incumbent Guaiba stays ahead. A higher attacker rank can reject
the candidate before the sum. In the Guaiba versus Dino control,
ranks 1–3 reject Guaiba unless bit 29 is set.

With the two options enabled, the planner moves to 0x023919C4 and
its step grows from 0x336 to 0x38C bytes. The comparator at 0x022F1C44
keeps the original scoring rules.

In melonDS with the capped build, the three-attacker field gave
the same sequence. The player's LP went from 7700 to 6200, 4500
and 2800. Narumi had three monsters at the start of Main Phase 2.
Check the field before comparing LP totals.

#### Prefer a monster on equal battle outcomes

Enable [full comparison](#compare-all-attackers-before-choosing) and
set `DUEL_AI_TIE_ATTACKER` in [duel_ai_attack_ties.c](../src/ov005/duel_ai_attack_ties.c)
to `0x1FA0` for Jurrac Protops. Keep the priority CID in the ordering
code at zero and the original strict tie break. This preference adds
a physical CID to the existing tie check. It applies to both sides
and simulations. A higher three-bit outcome always wins first.

Use the same [shop deal](#choose-the-defender-for-an-ai-attack) with
first turn 0 and seed 44967. The original turn 2 attack still deals
300 damage. End turn 3 without playing a card.

```sh
ninja shift-ov005
python tools/check_attack_target.py build/eur/shift-ov005 --attack-order first
# Enable full comparison, the Protops preference and the two deal settings.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order protops --save ../protops.sav
```

All three attackers receive outcome 3 against Skull Servant on turn 4.
The opponent's 17-bit value is zero in these predictions.

| Zone | Attacker | Damage | Extra term | Sum |
| --- | --- | ---: | ---: | ---: |
| 1 | Jurrac Dino | 1400 | 600 | 2000 |
| 2 | Jurrac Guaiba | 1400 | 2300 | 3700 |
| 3 | Jurrac Protops | 1500 | 600 | 2100 |

With full comparison alone, Guaiba wins and summons another Dino.
With the preference, Protops wins before the sum is compared. The
first plan still evaluates zones 1, 2 and 3. Expect attacks in zones
3, 1 and 2, no extra Dino and 2800 LP after two direct attacks.

Check the field before interpreting the result in melonDS. The seed
fixes the opening deal. Guaiba's effect shuffles the deck again after
the turn 2 attack. In one run Narumi activated Fossil Dig, summoned
Jurrac Brachis and Synchro Summoned Jurrac Giganoto on turn 4.
That battle started with two attackers and left 3300 LP. It does
not test the three-way tie. In a second run from a fresh save copy,
Narumi summoned Dino. Protops defeated Skull Servant for 1500 damage,
then Dino and Guaiba dealt 1700 each. Main Phase 2 began at 2800 LP
with no extra Dino. Use the ARM test for a repeatable comparison.

The [ARM test](../tools/check_attack_target.py) also reduces Guaiba's
extra term to 599 on a copy. Dino then wins their comparison.

The preference adds 52 bytes to the first tie check. The second check
still uses the opponent's slot marker and predicted damage. Restore
the tie CID to zero, full comparison to `FALSE` and both story
assignments. Run `ninja sha1 mod`.

#### Compare all attackers before choosing

Set `DUEL_AI_COMPARE_ALL_ATTACKERS` to `TRUE` in
[duel_ai_attack_order.c](../src/ov005/duel_ai_attack_order.c).
Keep the priority CID at zero and the tie break strict. This changes
when the [plan](../src/ov005/duel_ai_attack_plan.c) can stop looking.
It leaves the ordering and battle comparison rules intact.

The rule applies to multiple candidates for the active side in phase 3,
including simulated battles. A nonzero plan mask bypasses the adjustment.
The original special cases still request comparison even with the option
off. Applying the new rule to both sides also delayed the turn 2 summon
by three updates in this deal. Checking the active side avoids that change.

```sh
ninja shift-ov005
python tools/check_attack_target.py build/eur/shift-ov005 --attack-order first
# Enable comparison and use first turn 0 and seed 44967 in story_duel.c.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order compare --save ../compare.sav
```

Play the [shop deal](#choose-the-defender-for-an-ai-attack) from a
fresh copy of the save. Guaiba defeats Gilasaurus for 300 damage on
turn 2. Draw and end turn 3 without playing a card.

| Turn 4 | Ranked zones | First search evaluates | Actual attack order | Extra Dino |
| --- | --- | --- | --- | --- |
| Original | 1, 2, 3 | 1 | 1, 2, 3 | No |
| Compare all | 1, 2, 3 | 1, 2, 3 | 2, 1, 3 | Yes |

With comparison enabled, Guaiba defeats Skull Servant and summons
another Dino. The two direct attacks leave 2900 LP in either case.
In melonDS the edited duel showed Guaiba attacking Skull Servant,
the extra Dino appearing, then the original Dino and the third attacker
each dealing 1700 damage. The [ARM test](../tools/check_attack_target.py) distinguishes this
from [moving Guaiba to the front](#give-an-active-monster-attack-priority).
It checks the list and the low two bits at plan +0x67 on each search.
The extra evaluations in simulations delay the fourth battle phase
by nine updates in this fixture. The adjustment grows by 36 bytes.
Restore `FALSE` and the story assignments, then run `ninja sha1 mod`.

#### Give an active monster attack priority

Set `DUEL_AI_PRIORITY_ATTACKER` in
[duel_ai_attack_order.c](../src/ov005/duel_ai_attack_order.c) to
`0x20CD` for Jurrac Guaiba. With multiple candidates, the first
active match moves to the front. The others keep their relative
order. The rule uses [the field check](../src/ov003/duel_field_active.c)
and applies to both sides, including simulations. It replaces the
Breakthrough! effect priority check. Zero restores that check.
The later search can still reject the proposed attack.

Use the [shop deal](#choose-the-defender-for-an-ai-attack) with
first turn 0 and seed 44967. Keep the original strict comparison
in the [tie break](#break-a-tie-between-attackers) and both pass
and defender options at zero. Start with the unmodified link.

```sh
ninja shift-ov005
python tools/check_attack_target.py build/eur/shift-ov005 --attack-order first
# Set the priority and the two story assignments.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order guaiba --save ../priority.sav
```

With a fresh copy of the save, summon Gilasaurus and Skull Servant
as in the shop example. Guaiba is the only attacker on turn 2 and
deals 300 damage. Draw and end turn 3 without playing a card.

| Turn 4 policy | Attack zones in order | Attacks Skull Servant | Extra summon |
| --- | --- | --- | --- |
| Original | 1, 2, 3 | Jurrac Dino | None |
| Guaiba priority | 2, 1, 3 | Jurrac Guaiba | Jurrac Dino |
| Last equal minimum alone | 2, 3, 1 | Jurrac Guaiba | Jurrac Dino |

Both edits put Guaiba first in this deal. The second attacker
distinguishes the rules. Check the two direct attacks and 2900 LP
at the end of battle. The extra Dino cannot attack that turn.
The edited run in melonDS showed Guaiba, then the original Dino,
then the third attacker. The [ARM check](../tools/check_attack_target.py)
also checks the selected zones and the instance of the extra Dino.
It uses synthetic Breakthrough! entries only in separate field copies.
Restore the priority to zero and the two story assignments.

#### Break a tie between attackers

In [duel_ai_attack_order.c](../src/ov005/duel_ai_attack_order.c),
change `if (keys[j] < key)` to `if (keys[j] <= key)` to select the
last equal minimum on each pass. This applies to every caller of
`DuelAI_ListAttackers`, including simulations. It changes neither
the eligibility checks nor the scores. Later effects and the planner
can still change the choice.

For a control, leave the original comparison in place. Use the
[shop setup and two summons](#choose-the-defender-for-an-ai-attack)
below with first turn 0, seed 44967 and both attack options at zero.

```sh
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order first --save ../order.sav
```

Now change the comparison, keeping the same deal.

```sh
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order last
```

Guaiba attacks Gilasaurus for 300 damage on turn 2 in both cases.
Draw on turn 3 and end the turn without playing a card. On turn 4
the first two candidates tie at 0x001206A4. The third has 0x00140708.
Zone numbers below are zero-based, from Narumi's side.

| Comparison | Initial plan | Attack order | Monster that destroys Skull Servant | Monsters left on Narumi's field |
| --- | --- | --- | --- | --- |
| `<` | 1, 2, 3 | 1, 2, 3 | Jurrac Dino | 3 |
| `<=` | 2, 1, 3 | 2, 3, 1 | Jurrac Guaiba | 4 |

Guaiba summons another Jurrac Dino in zone 4 after destroying Skull
Servant. That copy does not attack this turn. Two direct attacks follow
the first battle in either case. Damage is 1400, 1700 and 1700, leaving
2900 LP. Check the field as well as LP. The ARM check follows the
linked game with file and presentation hooks. In melonDS, use a fresh
copy of the shop save with each ROM. The edited run showed Guaiba
attacking first and four monsters at 2900 LP. Restore the original
comparison and both story assignments after testing.

#### Pass instead of attacking with one monster

Set `DUEL_AI_PASS_ATTACKER` in
[duel_ai_attacker.c](../src/ov005/duel_ai_attacker.c) to `0x20CD` for
Jurrac Guaiba. This changes the answer **after** the AI has selected
an attacker. If the chosen monster has that physical card ID, the AI
returns −1 (no attacker). It does not try the runner-up. The rule
applies on the active side in phase 3 with both mode and option zero.
It can affect any opponent using that query. Zero disables the edit.

Use the [same two summons](#choose-the-defender-for-an-ai-attack) in
both builds. Leave `DUEL_AI_PREFERRED_DEFENDER` at zero and set the
story first turn to 0 and seed to 44967 as in that example. Start
with `DUEL_AI_PASS_ATTACKER` at zero.

```sh
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --save ../guaiba.sav
```

With a fresh copy of the save, enter the shop duel in melonDS. Special
Summon Gilasaurus, Normal Summon Skull Servant and end the turn.
Guaiba attacks Gilasaurus for 300 damage. Now set the attacker option
to 0x20CD, rebuild and repeat with another copy.

```sh
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --pass-guaiba
python tools/check_attack_target.py build/eur/mod --fixed-deal --salida
```

Narumi still summons Guaiba and enters the Battle Phase. She moves
on to Main Phase 2 without attacking. Both monsters survive and both
players have 8000 LP at the start of turn 3. The second command checks
Salida with the same player deck in ARM. She passes in both builds.

The [ARM test](../tools/check_attack_target.py) intercepts file access
and presentation. It follows Narumi's turn from the deal, then tests
copies of the position immediately before the attacker query. Changing
Guaiba to Laquari keeps the attack available. Adding Laquari in the next
zone leaves Guaiba first in the plan. The edit still returns −1. Modes
−1 and 1 and option 1 retain the original result. These position checks
do not establish how other cards or mandatory attacks behave.

Restore all three assignments, run `ninja sha1 mod` and check
`python tools/check_attack_target.py build/eur/mod`. The unmodified
selector must again produce the attack on Gilasaurus.

#### Adjust the battle status filter

To let the AI count a predicted status even when the cached filter
value is 1, set `DUEL_AI_STATUS_FILTER_TOLERANCE` to `1` in
[duel_ai_battle_status.c](../src/ov005/duel_ai_battle_status.c).
Choose 0 through 6. The original value of 0 suppresses the status
for every positive filter. The rule is shared by all callers of
`DuelAI_GetFilteredBattleStatus`. It leaves the raw prediction intact.
A [cached 7](code_progress.md#ai-battle-predictions) requests a new
calculation and is independent of battle outcome 7.

Keep the deal and all other AI options at their defaults.

```sh
ninja mod
python tools/check_attack_target.py build/eur/mod --status-tolerance 1
```

On turn 2 Narumi still attacks Gilasaurus for 300 damage. To isolate
the filter, the ARM test copies the two [forecasts](#choose-a-defender-by-damage)
from the target prompt. It gives Guaiba a predicted status of 14 only
against Gilasaurus and sets Guaiba's cached value. Counting that
status makes the attack on Gilasaurus less attractive.

| Cached value | Original target | Target at tolerance 1 |
| --- | --- | --- |
| 0 | Skull Servant | Skull Servant |
| 1 | Gilasaurus | Skull Servant |
| 2 or 6 | Gilasaurus | Gilasaurus |
| 7, recalculated to 0 | Skull Servant | Skull Servant |

These choices hold in both orders and with the force argument off
or on. The changed choice uses a prepared forecast in ARM. The
ordinary duel does not demonstrate a different attack in melonDS.

Restore the tolerance to 0 and run `ninja sha1 mod`.

#### Change one opponent's hidden monster estimates

To make Narumi more cautious about a set monster, edit
[duel_ai_hidden_stats.c](../src/ov005/duel_ai_hidden_stats.c).
Set `DUEL_AI_ESTIMATE_PARTICIPANT` to **31** and leave
`DUEL_AI_ESTIMATE_MODE_CAP` at **1**. Keep the original substitute
and leave both stat bonuses at zero. The participant setting defaults to
zero, which disables the edit.

Look up the second number in [deck_participants.inc](../src/main/deck_participants.inc).
Narumi is participant 31 on deck row 22. Salida Noula is 1031 on
row 23. The check compares the entire ID in `deckParticipants[1]`,
even if the deck row changes. It applies to the AI in slot 1 in
two-player mode 0 with the player in slot 0 and player deck row 0.
Any encounter matching these conditions can use the edit. The
compiler checks the signed ID range but cannot confirm a matching
opponent exists.

The cap is the highest allowed [estimate mode](code_progress.md#hidden-monster-estimates).
Lower modes predict stronger monsters. A cap of 1 turns modes 2
and 3 into 1 while preserving 0 and 1. At level 4, Narumi now
assumes at least 1800 before percentage adjustments. At 300 LP
she still assumes 2000. The setting accepts 0–3. Mode 3 as the
cap leaves all four bands unchanged. The edit only changes how the
AI reads the mode and leaves the stored field and battle threshold
alone.

```sh
python tools/check_hidden_field.py build/eur --profiles original
# Set DUEL_AI_ESTIMATE_PARTICIPANT to 31.
ninja mod
python tools/check_hidden_field.py build/eur/mod --profiles narumi
# Restore the participant to zero.
ninja sha1 mod
```

| Shop opponent | Original ATK/DEF estimate | With participant 31 capped at 1 | Turn two |
| --- | --- | --- | --- |
| Narumi | 1300/1300 | 1800/1800 | Guaiba destroys Skull Servant in the original. With the cap, Narumi sets two cards and passes. |
| Salida Noula | 1300/1300 | 1300/1300 | Same cards on the field and same turn-three draw in both ARM runs. |

For a visual check, follow the [shop opening](#change-how-the-ai-estimates-a-hidden-card)
with first turn 0 and seed 44967. Use the participant edit alone and
add `--fixed-deal` to the edited ARM command. Against Narumi, set
the third card in the middle zone and pass. Skull Servant should still
be there at the next draw, with 8000 LP on both sides. The ARM check
identifies the two face-down cards as Jurrac Aeolo and Seismic
Shockwave. Restore both story reads and participant zero afterwards.

#### Tune hidden ATK and DEF separately

In [duel_ai_hidden_stats.c](../src/ov005/duel_ai_hidden_stats.c),
`DUEL_AI_HIDDEN_ATK_BONUS` and `DUEL_AI_HIDDEN_DEF_BONUS` add points
to the AI's forecasts for hidden monsters. Both default to zero.
Each accepts 0–3000. The limits apply to the bonuses, not the final
stats. They apply across opponents. To change only the identity
used for the forecast, see the [substitute cards](#change-how-the-ai-estimates-a-hidden-card).

Keep the low substitute at 0x129F and the ATK bonus at zero. Change
only the DEF bonus to 1100. In the shop duel, Narumi still assumes
Alligator's Sword for a face-down Skull Servant, but the AI record
changes from 1300/1300 to 1300/2400. Revealing the card in a copy
of the ARM state gives 300/200 in both builds.

```sh
python tools/check_hidden_field.py build/eur
# Set DUEL_AI_HIDDEN_DEF_BONUS to 1100.
ninja mod
python tools/check_hidden_field.py build/eur/mod --defense-bonus 1100
# Restore the DEF bonus to zero.
ninja sha1 mod
```

For melonDS follow the [shop save and opening](#change-how-the-ai-estimates-a-hidden-card)
below. Keep the substitute unchanged. Use the same first turn (0)
and seed (44967), add `--fixed-deal` to the ARM check on each fixed
build and play the same third card face down in the center. With the
original bonuses Guaiba destroys Skull Servant. With the DEF bonus
Narumi summons Jurrac Dino in Attack Position, sets a back-row
card and passes. Skull Servant survives to turn three with both
players at 8000 LP. The ARM check identifies the back-row card as
Seismic Shockwave. Restore both story reads and the bonus afterwards.

The record check also accepts other bonus pairs. For example, set
only the ATK bonus to 3000, run `ninja mod` and check with
`python tools/check_hidden_field.py build/eur/mod --records-only --attack-bonus 3000`.
Restore zero and run `ninja sha1 mod`. This checks the calculations
without assuming a particular play for an arbitrary pair.

#### Change how the AI estimates a hidden card

In [duel_ai_field_cid.c](../src/ov005/duel_ai_field_cid.c), change
`DUEL_AI_HIDDEN_LOW` from 0x129F (Alligator's Sword) to 0x0FA7
(Blue-Eyes White Dragon). Narumi now leaves a set Skull Servant
alone on turn two. The actual card and its instance stay the same.

| Hidden zone | Setting | Original substitute |
| --- | --- | --- |
| Monster, level 1–4 | `DUEL_AI_HIDDEN_LOW` | Alligator's Sword |
| Monster, level 5–6 | `DUEL_AI_HIDDEN_MID` | Firewing Pegasus |
| Monster, level 7 or higher | `DUEL_AI_HIDDEN_HIGH` | Red-Eyes B. Dragon |
| Spell or Trap, zones 5–9 | `DUEL_AI_HIDDEN_BACK_ROW` | Mirror Force |
| Field, zone 10 | `DUEL_AI_HIDDEN_FIELD` | Umi |

Use an existing card of the right kind. The compiler checks only
the range 1–0x3FFF. The AI uses the substitute's level in its
battle forecast. In this duel the cached ATK and DEF both rise
from 1300 to 2400. These values depend on the opponent and
situation and can differ from the printed stats.

**ARM check.** The driver supplies the opening turn and shuffle.
It draws, sets Skull Servant in the middle zone and ends the turn.

```sh
python tools/check_hidden_field.py build/eur
# Change DUEL_AI_HIDDEN_LOW to 0x0FA7.
ninja mod
python tools/check_hidden_field.py build/eur/mod --blue-eyes
# Restore 0x129F.
ninja sha1 mod
```

**In melonDS.** Generate a fresh English shop save outside the repo
with the original build. The deck contains 20 copies each of Skull
Servant and Gilasaurus for testing. Use a separate copy of the save
for each run and give it the same basename as the test ROM.

```sh
python tools/check_attack_target.py build/eur --save ../hidden.sav
```

Use the [two story assignments](#confirm-the-first-spell-in-melonds)
with **firstTurn = 0** and **shuffleSeed = 44967** for both runs.
Build with `ninja mod` and check the control with
`python tools/check_hidden_field.py build/eur/mod --fixed-deal`.
After changing the low substitute, rebuild and add `--blue-eyes`
to that check. Play each build before replacing it.

Accept Narumi's shop duel, draw and select the third card from
the left. Choose **Set**, touch the middle monster zone and end
your turn. With 0x129F, Jurrac Guaiba attacks and destroys Skull
Servant. With 0x0FA7, Narumi sets a monster and a back-row card.
Skull Servant is still face down on turn three. Both players keep
8000 LP in either case. Restore both story reads and 0x129F, then
run `ninja sha1 mod`.

#### Break a tie between defenders

Change `DUEL_AI_TIE_DEFENDER` in
[duel_ai_attack_compare.c](../src/ov005/duel_ai_attack_compare.c)
from 0x139C (Patrician of Darkness) to 0x1522 (Vampire Lord).
Use a nonzero 14-bit CID. The range check alone cannot establish
that the card exists or qualifies for this comparison.

The optional final comparison gives each target one point. A field
monster that passes the [effect check](../src/ov003/duel_field_effect_monster.c)
gets another point, including Gemini monsters in this path. The
preferred CID gets a third point if the AI reads it. Other effect
monsters can still drop to zero under the original penalty rule.
The candidate must beat the current score to replace it. Earlier
comparisons, including the battle outcome, still take precedence.

```sh
python tools/check_attack_target.py build/eur --defender-tie patrician
# Set DUEL_AI_TIE_DEFENDER to 0x1522.
ninja mod
python tools/check_attack_target.py build/eur/mod --defender-tie vampire
python tools/check_attack_target.py build/eur/mod
# Restore 0x139C.
ninja sha1 mod
```

The ARM test stages Blue-Eyes White Dragon after the attack declaration.
It puts Vampire Lord in zone 2 and Patrician in zone 3 and refreshes the
AI records. Both defenders have 2000 ATK. An active Patrician lets its
controller choose the target, so the test sets bit 26 of its field flags
to suppress that effect. Patrician still counts as an Effect Monster.
The game runs the forced target search and resolves the battle.

| Setting | Removed defender | Surviving defender | Player LP |
| --- | --- | --- | ---: |
| 0x139C | Patrician in zone 3 | Vampire Lord | 7000 |
| 0x1522 | Vampire Lord in zone 2 | Patrician | 7000 |

Without the staged tie, Guaiba still attacks Gilasaurus for 300 damage.
This edit changes the attacker's preference only. It leaves Patrician's
own target selection effect intact.

#### Choose a defender by damage

To choose between two monster targets for one attacker, enable
`DUEL_AI_TARGET_DAMAGE_FIRST` in
[duel_ai_attack_compare.c](../src/ov005/duel_ai_attack_compare.c).
Leave the other AI options at their defaults, including the preferred
defender CID. Use the [shop deal and placement steps](#choose-the-defender-for-an-ai-attack)
with first turn 0 and seed 44967. The original turn 2 comparison sees
these two forecasts for Jurrac Guaiba.

| Defender | Zone | Outcome | Damage | Extra | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gilasaurus | 2 | 3 | 300 | 4500 | 4800 |
| Skull Servant | 3 | 3 | 1400 | 2300 | 3700 |

Both targets remain legal and both reach the comparator. The original
rule picks Gilasaurus. The new rule picks Skull Servant for the larger
hit, leaving Gilasaurus in play. It applies when the comparator's last
argument is nonzero, including forced target searches. It also applies
to other AI opponents and simulations that meet the same conditions.
It requires different monster zones, the same attacking zone and
equal nonzero outcomes. Earlier checks still take precedence. Equal
damage falls through to the original scoring rules.

```sh
# Fix the deal, leaving the damage preference off.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal
# Enable DUEL_AI_TARGET_DAMAGE_FIRST.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --target-damage
# Restore the switch and both deal settings.
ninja sha1 mod
```

The [ARM test](../tools/check_attack_target.py) checks the zone masks
and both forecasts at the prompt. It also reverses the pair, disables
the last argument and tests a tie in damage and a lower outcome.
On copies of this field, excluding either target leaves the other.
Excluding both leaves an empty candidate mask. The forced search
still tries the first legal monster, Gilasaurus. The ordinary search
goes straight to its final check.

In melonDS, Guaiba attacked Skull Servant on turn 2. The player had
6600 LP with Gilasaurus still in play.

#### Set a minimum damage advantage

Enable `DUEL_AI_TARGET_DAMAGE_FIRST` as [above](#choose-a-defender-by-damage)
and set `DUEL_AI_TARGET_DAMAGE_MIN_GAIN` in the same file. Use an integer
from 1 through 2147483647. The default 1 accepts any advantage.
The comparison uses the absolute difference in predicted damage,
so reversing the two candidates gives the same winner here.
Below the minimum, the original score decides.

On the fixed turn 2 field, Skull Servant takes 1400 and Gilasaurus
takes 300. Only the minimum changes between these runs.

| Minimum | Deciding comparison | Destroyed | Survivor | Player LP |
| ---: | --- | --- | --- | ---: |
| 1100 | Damage advantage reaches 1100 | Skull Servant | Gilasaurus | 6600 |
| 1101 | Total score favors Gilasaurus | Gilasaurus | Skull Servant | 7700 |

```sh
# Set first turn 0 and seed 44967, enable the switch and set the minimum to 1100.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --target-min-gain 1100 --melonds C:/tools/melonDS.exe
# Change only the minimum to 1101.
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --target-min-gain 1101 --melonds C:/tools/melonDS.exe
# Restore FALSE, minimum 1 and both story reads.
ninja sha1 mod
```

Omit `--melonds` and its path for ARM alone. The Windows melonDS 1.1
check uses a disposable English save, plays the setup and checks
Guaiba, the LP and both monster zones. The ARM check also varies
the gain from 1099 through 1102 in both orders with and without
the forced comparison. Both edited links move the comparator to
0x02391590 after the [last Thumb function](dsd_fixes.md#overlay-5-final-thumb-function).

#### Choose the defender for an AI attack

To make Narumi attack Skull Servant instead of Gilasaurus, set
`DUEL_AI_PREFERRED_DEFENDER` to `0x0FBE` in
[duel_ai_attack_search.c](../src/ov005/duel_ai_attack_search.c).
Zero keeps the original search. At the forced target prompt, the edit
checks opposing zones 0 to 4 in order. It keeps the first matching
face-up Attack Position monster that passes the game's eligibility
check and the attacker's exclusion mask. If none qualifies, the mask
stays unchanged. This affects other computer opponents too. It leaves
the earlier choice of attacker and the decision to enter battle alone.

For a repeatable shop duel, first leave the preference at zero. In
[story_duel.c](../src/main/story_duel.c), temporarily set the assignments
to `gDuelSetup.firstTurn` and `gDuelSetup.shuffleSeed` that read offsets
0x12 and 0x16 to 0 and 44967 respectively. Use a fresh save path.

```sh
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --save ../attack.sav
```

Now set the preference to 0x0FBE and keep the same deal.

```sh
ninja mod
python tools/check_attack_target.py build/eur/mod --fixed-deal --prefer-skull
```

In melonDS, test each ROM with a fresh copy of the same save in an
isolated folder. Match the ROM and save basenames. The synthetic deck
has twenty copies of each monster to control the opening hand. It
bypasses normal deck construction limits.

1. Choose Continue and 5D's Story. At the shop counter, select the
   third option and accept Narumi's duel. Tap the deck to draw.
2. Special Summon Gilasaurus in Attack Position, then Normal Summon
   Skull Servant. With automatic placement they occupy the middle
   zone and the zone immediately to its right.
3. End the turn. Watch Jurrac Guaiba's first attack on turn 2.

| Preference | Defender | Damage | Player LP | Survivor |
| --- | --- | --- | --- | --- |
| 0 | Gilasaurus | 300 | 7700 | Skull Servant |
| 0x0FBE | Skull Servant | 1400 | 6600 | Gilasaurus |

Both outcomes were observed in melonDS 1.1. The [ARM check](../tools/check_attack_target.py)
intercepts file access and presentation. It follows the shop setup and
the two summons through the AI turn, checks the attacker's identity,
and verifies which instance reaches the graveyard. After combat it
reuses a snapshot from before the prompt to test exclusions, an
unforced search, swapped cards and duplicate defenders. The duplicate
Skull Servants show the tie rule. The original picks zone 3 in that
position and the preference picks zone 2. Two Gilasaurus copies still
give zone 3.

Restore all three assignments and run `ninja sha1 mod`, then
`python tools/check_attack_target.py build/eur/mod`. Without
`--fixed-deal`, the ARM check supplies side 0 and seed 44967 between
setup stages. The unmodified story still uses its own turn selection.

#### Keep the higher field score after one pass

The [refresh](../src/ov005/duel_ai_field_refresh.c) usually copies
two signed scores for each side. Sometimes it runs a second evaluation
that includes candidates. To change only the single-pass result,
add this loop inside the `else` block in `DuelAI_RefreshFieldScores`,
just after the four assignments.

```c
        for (i = 0; i < 2; i++) {
            DuelAIFieldScores *scores = &FIELD_WORK->sides[i];
            if (scores->secondaryScore > scores->score) {
                scores->score = scores->secondaryScore;
            }
        }
```

```sh
ninja mod
python tools/check_field_race.py build/eur/mod --best-score
python tools/check_field_attribute.py build/eur/mod --best-score
```

On the local Narumi deal with seed 44967, put Thousand-Eyes Idol
(CID 0x1283) in zone 2 on side 0. Its side now reads +1 instead of
−2. Rivalry of Warlords, Gozen Match and Battle of the Elements
each return 1 instead of 0 for that side. The opposing score stays
at −1. Move the same card to side 1 in a fresh deal and its side
still reads 2000.

The ARM tests also supply a request for a second pass. In that case
side 0 keeps −2 and +1. The tests stage the monster and call the
rules directly. A replay plays back an existing decision.

Remove the loop, run `ninja sha1 mod` and repeat both tests without
`--best-score`.

#### Treat small positive field scores as neutral

Rivalry of Warlords, Gozen Match and Battle of the Elements all
use the [primary score](code_progress.md#ai-field-scores) to decide
whose monsters to examine. To change the score for **all** its
callers, edit [DuelAI_GetFieldScore](../src/ov005/duel_ai_field_score.c).
For a change limited to one rule, edit its comparison instead.

Declare `s32 score;` at the start of the function. Leave the refresh
in place and replace the return statement with these lines.

```c
    score = FIELD_WORK->sides[side].score;
    return score > 0 && score <= 1800 ? 0 : score;
```

```sh
ninja mod
python tools/check_field_race.py build/eur/mod --neutral-1800
python tools/check_field_attribute.py build/eur/mod --neutral-1800
```

The tests start from the local Narumi deal with seed 44967 and
place one monster in zone 2 before the first evaluation. These are
the results for a candidate on the monster's side.

| Monster | Side | Primary score | Phase rules | Result |
| --- | ---: | ---: | --- | --- |
| Darius | 0 | 1700 → 0 | 455 | 1 → 0 |
| Laquari | 0 | 1800 → 0 | 455, 456, 457 | 1 → 0 |
| Laquari | 1 | 2000 | 455, 456, 457 | 1 |
| Blue-Eyes | 0 or 1 | 3000 | 456, 457 | 1 |

With Laquari on side 0 the other side still reads −1800. The secondary
score on side 0 stays at 1800. Empty fields still score zero. These
are rule results in ARM execution with staged positions. They do
not predict the final play when other rules compete.

Undo both changes, run `ninja sha1 mod` and repeat both tests without
`--neutral-1800`.

#### Change field attributes

Dark Simorgh counts as DARK and WIND on the field. To make it count
only as DARK, remove these two lines from
[Duel_GetFieldAttributeMask](../src/ov003/duel_field_attribute.c).

```diff
-        case CID_DARK_SIMORGH:
-            return (1u << attribute) | (1u << CARD_ATTRIBUTE_WIND);
```

```sh
ninja mod
python tools/check_field_attribute.py build/eur/mod --dark-only
```

For a separate experiment, restore those lines and add a case above
them. Blue-Eyes White Dragon now counts as LIGHT and WIND.

```diff
+        case CID_BLUE_EYES_WHITE_DRAGON:
         case CID_DARK_SIMORGH:
             return (1u << attribute) | (1u << CARD_ATTRIBUTE_WIND);
```

```sh
ninja mod
python tools/check_field_attribute.py build/eur/mod --blue-wind
```

Both edits affect all users of the mask. The printed and single field
attributes stay the same. The [ARM test](../tools/check_field_attribute.py)
places one monster after a fresh deal and runs the AI evaluation.
Both [phase rules](code_progress.md#field-attributes-and-gozen-match)
return the following values for either player.

| Edit | Mask before → after | Own monster, positive score | Opposing monster, negative score |
| --- | --- | --- | --- |
| Remove WIND from Dark Simorgh | 0x44 → 0x04 | 0 → 1 | 1 → 0 |
| Add WIND to Blue-Eyes | 0x02 → 0x42 | 1 → 0 | 0 → 1 |

A staged DNA Transplant declaring WATER at order 7 gives Dark Simorgh
only WATER (0x08) in all three builds. The test checks the rule result
directly. It does not show the AI playing either card in a duel.

Remove the extra case and check the original behavior again.

```sh
ninja sha1 mod
python tools/check_field_attribute.py build/eur/mod
```

#### Let Laquari count as a Machine

A monster can satisfy more than one type check. Try giving Gladiator
Beast Laquari (0x1C76) Machine membership while keeping its printed
Beast-Warrior type. This changes every caller of the field mask,
including the [Rivalry of Warlords rule](code_progress.md#field-types-and-rivalry-of-warlords).
Start with the unmodified sources.

```sh
ninja mod
python tools/check_field_race.py build/eur/mod
```

Add one case in [Duel_GetFieldRaceMask](../src/ov003/duel_field_race.c).
Keep the eligibility checks and the return expression unchanged.

```diff
         case 0x0E6B:
+        case 0x1C76: // Gladiator Beast Laquari
             return (1u << (u8)race) | (1u << CARD_RACE_MACHINE);
```

```sh
ninja mod
python tools/check_field_race.py build/eur/mod --laquari-machine
```

The [ARM test](../tools/check_field_race.py) checks both players and
both branches of the AI callback. With one monster on the opposing
side the AI calculates a negative score for the candidate's side.
Phase rule 455 gives these results.

| Monster | Original mask | Edited mask | Original rule | Edited rule |
| --- | ---: | ---: | ---: | ---: |
| Laquari | 0x1000 | 0x1080 | 0 | 1 |
| Darius | 0x1000 | 0x1000 | 0 | 0 |

A separate duel summons Laquari and sets DNA Surgery. The extra bit is
present before activation. Declaring Dragon leaves only Dragon. The
test also checks the six original keys, four blocking flags and the
precedence of a change in the monster's effect list. The [melonDS
replay](#change-the-type-declared-by-dna-surgery) with `--dna-surgery`
checks playback with the Machine declaration. Neither a type mask nor
the AI rule result is visible on the card panel.

To test two growing units, keep this case and apply the [Machine to
Zombie edit](#change-the-type-declared-by-dna-surgery) below.

```sh
ninja mod
python tools/check_field_race.py build/eur/mod --laquari-machine --machine-zombie
```

The two code units grow from 208 to 220 and from 144 to 168 bytes.
The [mod layout](dsd_fixes.md#field-type-readers-and-rivalry) places
both at the end of overlay 3 code. Remove both edits, repeat the first
check and run `ninja sha1`.

#### Change a Dragon vote

In [duel_ai_race_preferences.c](../src/ov005/duel_ai_race_preferences.c),
replace the second entry of `gDuelAIFieldDragonVotes`, Lord of D.
(`0x128B`), with The Flute of Summoning Dragon (`0x12CA`). Keep 24
entries in ascending CID order. Both IDs fit between Dragon Seeker
and Buster Blader. Leave `DUEL_AI_DNA_HIGH_TIE` at `FALSE`.

```sh
ninja sha1
python tools/check_ai_races.py build/eur
# Change 0x128B to 0x12CA in the Dragon list.
ninja mod
python tools/check_ai_races.py build/eur/mod --flute
# Restore 0x128B.
ninja sha1 mod
```

With the normal shop settings, the [staged test](testing.md#check-the-dna-surgery-vote)
changes a six-to-six tie into a Dinosaur majority. The field type
lookup also serves hand and Synchro checks. Neither of these two CIDs
is a Synchro Monster. This edit does not change the cards' printed
types or the separate graveyard vote. The other 41 lists still come
from binary objects. Each list can contribute a bit to the vote.

#### Watch Narumi declare a type

Use a private copy of the shop save and an artificial deck that exceeds
the normal copy limit. Start with the original Dragon list and export
the decks to a new file.

```sh
python tools/deck.py export extract/eur/files/Data_arc_pac/deck.pac extract/eur_pac/Data_arc_pac/bin2/card_intid.bin ../votes.jsonl
```

1. In `rpg024_8_narumi.ydc`, set `main` to ten copies of `"0x128B"`,
   ten of `"0x1AA6"` and twenty of `"0x1357"`, in that order. Empty both
   `extra` and `side`.
2. In [story_duel.c](../src/main/story_duel.c), replace the assignments
   reading offsets 0x12 and 0x16 with `gDuelSetup.firstTurn = 0;` and
   `gDuelSetup.shuffleSeed = 44967;`. Keep any other configure options.

```sh
python tools/configure.py eur --decks ../votes.jsonl
ninja mod pac
python tools/check_ai_races.py build/eur/mod --deck-rom build/eur/pac/yugioh2011_eur.nds --save ../votes.sav
# Play the control before changing the Dragon list to 0x12CA.
ninja mod pac
python tools/check_ai_races.py build/eur/mod --deck-rom build/eur/pac/yugioh2011_eur.nds --flute
```

For each run, open the PAC ROM in melonDS with a fresh copy of the
same save. Continue the story and duel Narumi at the shop. Draw, Normal
Summon the third card (Skull Servant) in the center and end the turn.
Narumi sets a trap. Draw on turn three. Narumi activates DNA Surgery
and declares Dragon with the original list or Dinosaur with the edit.
The ten Lord of D. votes disappear, leaving ten Dinosaur votes from
Tail Swipe. Skull Servant still shows Zombie in its printed text.

Restore the Dragon list, both story assignments and the original
configure options without the test deck. Run `ninja sha1 mod pac-sha1`.

#### Break a DNA Surgery tie

In [duel_ai_race_rank.c](../src/ov005/duel_ai_race_rank.c), set
`DUEL_AI_DNA_HIGH_TIE` to `TRUE` to choose the highest eligible monster
type on a tie. Restore `FALSE` for the lowest. This also applies when
all eligible types have zero votes.

```sh
ninja sha1
python tools/check_ai_races.py build/eur
# Set DUEL_AI_DNA_HIGH_TIE to TRUE.
ninja mod
python tools/check_ai_races.py build/eur/mod --high-tie
# Restore FALSE.
ninja sha1 mod
```

The [ARM test](testing.md#check-the-dna-surgery-vote) stages six
Dragon votes and six Dinosaur votes. The original AI declares Dragon
(type 1). The edit declares Dinosaur (type 9). Laquari on the opposite
side gains the declared type and keeps Beast-Warrior on the printed card.

Each registered card can vote for several types. The votes come from
the AI's card lists, so a card's printed type alone cannot predict its
vote. Before counting votes, the AI checks for an active Solidarity
and a single monster type in its own graveyard. If the selection mask
allows that type, it wins outright.

The graveyard override key 0x0EB4 uses a separate vote and keeps the
lower type on ties. The test calls that routine directly. A playable
source for this key remains unknown.

#### Change AI attribute preferences

Try two independent inputs to the AI's answer for DNA Transplant.
Start with the unmodified sources.

```sh
ninja sha1 mod
python tools/check_ai_attributes.py build/eur/mod
```

The test deals Narumi's cards with seed 44967, then stages the trap
on side 1. It puts Laquari on side 0, then repeats the experiment in a
fresh duel with one Laquari on each side. Both runs choose LIGHT
because the registered cards on side 1 have no votes in the original
table. Laquari's base attribute stays FIRE.

First, make WATER win a tie for DNA Transplant alone. In
[duel_ai_attribute_rank.c](../src/ov005/duel_ai_attribute_rank.c)
add `#include "card.h"` above the registry header and change the
comparison inside the loop over eligible attributes.

```diff
-            if (best < 0 || scores[attribute] > scores[best]) {
+            if (best < 0 || scores[attribute] > scores[best]
+                || (cid == 0x171F && attribute == CARD_ATTRIBUTE_WATER && scores[attribute] == scores[best])) {
```

```sh
ninja mod
python tools/check_ai_attributes.py build/eur/mod --prefer-water
```

Both runs now choose WATER. The function grows from 204 to 224 bytes
and moves from 0x023909A4 to 0x02391590 in the editable link.

Keep that change. To give Laquari one WIND vote, raise the declared
bound of `gDuelAIAttributePreferences` from 133 to 134 in
[duel_ai_lists.h](../include/ov005/duel_ai_lists.h). Insert this row
in [the sorted table](../src/ov005/duel_ai_attribute_preferences.c)
immediately before Mormolith. The lookup uses the array size. This
table is shared by effects that reach the [ranking step](code_progress.md#ai-attribute-votes).

```c
    { 0x1C76, 0x40 }, // Gladiator Beast Laquari (WIND)
```

```sh
ninja mod
python tools/check_ai_attributes.py build/eur/mod --prefer-water --laquari-wind
```

The first answer stays WATER. With Laquari registered on side 1, the
reply changes to 0x40. Command 57 writes WIND to the trap and both
monsters acquire that attribute. The table grows from 532 to 536
bytes. Restricting the menu to 0xB4 gives DARK in all three builds.

This is an ARM test with a supplied effect source and intercepted
events. It checks the reply, command queue and field values. It does
not show the AI deciding to activate the trap in a live duel.
Undo the comparison, include, bound and row changes, then repeat
the first two commands.

#### Limit DNA Transplant choices

To prevent new WATER declarations while keeping existing replays,
change the allowed attributes when the effect starts. Begin with the
original sources and keep the original link for recording.

```sh
ninja sha1 mod
python tools/check_dna_surgery.py build/eur/mod --transplant
```

In [Duel_SelectEffectAttribute](../src/ov003/duel_effect_attribute.c)
replace the request in step 0. Bit positions 1 through 7 correspond to
LIGHT through DIVINE. Clearing bit 3 changes the mask from 0xFF to
0xF7 for DNA Transplant alone. Leave at least one choice enabled.

```diff
-        DuelSelection_StartAttribute(source->side, source->cid, 1, 0xFF);
+        DuelSelection_StartAttribute(source->side, source->cid, 1,
+            source->cid == 0x171F ? 0xFF & ~(1u << CARD_ATTRIBUTE_WATER) : 0xFF);
```

```sh
ninja mod
python tools/check_dna_surgery.py build/eur/mod --transplant --exclude-water build/eur
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --dna-transplant --exclude-water build/eur
```

The [ARM test](../tools/check_dna_surgery.py) checks the window
predicate with the event from the duel. Only the third cursor is
disabled. LIGHT and DIVINE still work through recording and playback.
The AI receives the reduced mask with a count of one. The test stops
at that request before the AI picks an attribute.

For WATER, the test records the original reply on the base build.
[Playback](code_progress.md#attribute-requests-and-field-choices)
skips the window and still applies WATER in the edited build. The
melonDS check plays that recording through the return to Records.
The replay does not display the disabled cursor.

Undo the replacement, run `ninja sha1 mod` and repeat the first ARM check.

#### Change the attribute declared by DNA Transplant

Try making a WATER declaration apply WIND instead. This changes
the effect on the field. The recorded input still selects WATER.
Start with unmodified sources.

```sh
ninja mod
python tools/check_dna_surgery.py build/eur/mod --transplant
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --dna-transplant
```

In [Duel_SelectEffectAttribute](../src/ov003/duel_effect_attribute.c),
change only the local value in step 1. Keep the card ID check because
[two other effects](code_progress.md#dna-transplant) use the same code.

```diff
         attribute = gDuelSelectionResult.attribute;
+        if (source->cid == 0x171F && attribute == CARD_ATTRIBUTE_WATER) {
+            attribute = CARD_ATTRIBUTE_WIND;
+        }
         if (!Card_GetInternalIdBit15(source->cid)) {
```

```sh
ninja mod
python tools/check_dna_surgery.py build/eur/mod --transplant --water-wind
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --dna-transplant --water-wind
```

The [ARM test](../tools/check_dna_surgery.py) prepares a deck, summons
Gladiator Beast Laquari and sets the trap from the opening hand. It
supplies a cursor to the attribute window on turn two and checks the
commands, field value and monster mask during recording and playback.
Laquari stays a Beast-Warrior with printed attribute FIRE.

| Declaration | Recorded byte | Original field mask | Edited field mask |
| --- | ---: | --- | --- |
| LIGHT | 0x02 | LIGHT (0x02) | LIGHT (0x02) |
| WATER | 0x08 | WATER (0x08) | WIND (0x40) |
| DIVINE | 0x80 | DIVINE (0x80) | DIVINE (0x80) |

The callback grows from 212 to 228 bytes. The [mod layout](dsd_fixes.md#dna-transplant-and-attribute-requests)
moves it to 0x0226C210 when this is the only edit.
The two WATER recordings are identical across all 844 bytes.
In melonDS the replay shows the trap activation, the DNA Transplant
and Darius titles, YOU WIN and the return to Records. These screens
confirm playback. Read the effective attribute in the ARM test.

Remove the added condition, run `ninja sha1 mod` and repeat the
original ARM check.

#### Change the type declared by DNA Surgery

[The choice callback](../src/ov003/duel_effect_race.c) runs after the
player activates the trap. Try making a Machine declaration apply Zombie
instead. Keep the six shared records, card tables and graveyard rule
unchanged. Start with the original code.

```sh
ninja mod
python tools/check_dna_surgery.py build/eur/mod
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --dna-surgery
```

Add this condition before the monster check in `Duel_SelectEffectRace`.
It changes the field value, the stored choice and the announcement
together. The CID guard keeps the other users of this callback intact.

```diff
     case 1:
+        if (source->cid == 0x1357 && data_ov003_0229de54.choice == CARD_RACE_MACHINE) {
+            data_ov003_0229de54.choice = CARD_RACE_ZOMBIE;
+        }
         if (!Card_GetInternalIdBit15(source->cid)) {
```

```sh
ninja mod
python tools/check_dna_surgery.py build/eur/mod --machine-zombie
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --dna-surgery --machine-zombie
```

The [ARM test](../tools/check_dna_surgery.py) prepares a deck and
supplies field inputs. The first player summons Gladiator Beast Laquari
and sets DNA Surgery in slot 7. After the other player draws, the
controller registers the effect and opens selection 6. The test supplies
the cursor to the window handler, then replays the duel without input.
The same 844-byte recording carries Machine (7) in both builds.

| Declaration | Original field type | Edited field type |
| --- | --- | --- |
| Dragon (1) | Dragon | Dragon |
| Machine (7) | Machine | Zombie (2) |
| Divine-Beast (22) | Divine-Beast | Divine-Beast |

The ARM check reads the field type and bit mask for Laquari. Its printed
type stays Beast-Warrior (12). In melonDS, look for the second turn,
the trap activation, the DNA Surgery and Darius titles, YOU WIN and the
return to Records. Darius is still in hand when Laquari is on the field. These screens confirm playback. The displayed card
description alone cannot distinguish the two effective types.

The edit grows the callback from 144 to 168 bytes. The [mod layout](dsd_fixes.md#resized-duel-choices)
moves this unit to the end of overlay 3 code. Remove the added condition,
run the first checks again and verify the base with `ninja sha1`.

#### Apply DNA Surgery to the graveyard

Make [the graveyard reader](../src/ov003/duel_graveyard_race.c) use the
type chosen for DNA Surgery. This replaces the original key for both
players and all callers. Keep the field commands and AI scores intact.
Run the reference check first.

```sh
ninja mod
python tools/check_field_value.py build/eur/mod
```

```diff
-#define GRAVEYARD_RACE_OVERRIDE 0x0EB4
+#define GRAVEYARD_RACE_OVERRIDE 0x1357
```

```sh
ninja mod
python tools/check_field_value.py build/eur/mod --dna-graveyard
```

The [ARM check](../tools/check_field_value.py) supplies an active slot,
an effect request and a local answer of 7. Both records store 7 through
[command 57](code_progress.md#ai-target-scoring-and-fallback). Only the configured
key changes the race of Dragunity Darkspear in the graveyard. With DNA
Surgery on the field the AI scores these two Dragon Ravine targets
in the same order in both runs.

| Build | Dux | Legionnaire | Choice |
| --- | ---: | ---: | --- |
| Original | 82,200 | 82,700 | Legionnaire |
| Edited | 201,700 | 201,200 | Dux |

The controlled 0x0EB4 case reverses those results. A newer Zombie
World still wins. The spell's own race stays unchanged. The test
intercepts display events and sets up the two candidates after the
deal. It does not show a natural activation of 0x0EB4 or a melonDS
playthrough. Restore the original constant and repeat the first check.

#### Change the attack bonus

Use the [same four candidates](#change-the-target-scoring-inputs)
and leave ATK and DEF in their original order. In the
[general evaluator](../src/ov005/duel_ai_target_score.c), find the
branch that adds 200,000. Change only its first comparison.

```diff
-        } else if (attack > 0 && attack > work->attackThreshold) {
+        } else if (attack == 200 && attack > work->attackThreshold) {
             score += 200000;
```

This restricts the bonus to **exactly 200 ATK** and keeps the threshold
test. It applies to every effect using this part of the evaluator.
The [earlier tiers](code_progress.md#ai-target-scoring-and-fallback)
still take precedence. Overlay 5 changes at 0x0235DEE0 and 0x0235DEE3
without moving any code.

| Row | Card | ATK / DEF | Original score | Edited score |
| ---: | --- | --- | ---: | ---: |
| 0 | Aeolo | 200 / 200 | 200200 | **200200** |
| 1 | Second Aeolo | 200 / 200 | Skipped | Skipped |
| 2 | Stauriko | 500 / 400 | 200500 | 120500 |
| 3 | Gallim | 1200 / 0 | **201200** | 121200 |

The [ARM test](../tools/check_duel_ai.py) observes the scores before
weighting and checks the chosen row, the transfer to the hand and the
remaining deck. Separate probes use one Stauriko with controlled
inputs of 199, 200 and 201 ATK. They also move the two thresholds
across 500 ATK. The LP probes in modes 0 and 1 compare attacks
at 7,999, 8,000 and 8,001 against 8,000 LP with offsets of zero,
one and −1. Only mode 0 awards 400,000 when the active threshold
is reached. A negative offset disables that comparison.
Run with the original story settings and AI minimum.

```sh
# Set FOSSIL_DIG_MAX_LEVEL to 2 with the original bonus.
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 2
# Apply the comparison above and keep the level limit at 2.
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 2 --bonus-200
# Restore level 6 while keeping the bonus edit.
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 6 --bonus-200
```

At level 6 the immediate selection takes Ptera before scoring.
For the screen check, set the limit to 2 and apply the
[fixed deal assignments](#confirm-the-first-spell-in-melonds).
Run `ninja mod` after each change. Use `--fossil-target gallim`
with the original comparison. With the new comparison run

```sh
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --first-spell fossil --fossil-target aeolo
```

Both searches return to six cards in hand and 33 in the deck.
Restore the original comparison, level 6 and the two story reads.
Run `ninja mod sha1`.

#### Limit the scoring change to Fossil Dig

The previous edit exchanges the inputs for every caller. To leave other
effects alone, start with the original argument order and insert this
branch just before the return in
[DuelAI_ScoreTarget](../src/ov005/duel_ai_target_score.c).

```c
if (mode == 1 && work->originalCid == 0x20A0 /* Fossil Dig */) {
    return DuelAI_ScoreTargetStats(index, mode, work, scores, defense, attack);
}
```

The check uses the original effect ID at +0x0C. The ID at +2 can have
been translated. Mode 1 belongs to the evaluator. The list kind is 6.

With the original story settings and AI minimum, set
`FOSSIL_DIG_MAX_LEVEL` to 2 for the first pair and 6 for the second.
Keep the branch in both builds.

```sh
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 2 --fossil-only
# Restore the maximum of 6.
ninja mod
python tools/check_duel_ai.py build/eur/mod --resolve-fossil 6 --fossil-only
```

The [test](../tools/check_duel_ai.py) varies both IDs independently
between 0x20A0 and 0x0DBF in modes 0, 1 and 2 on a disposable local
controller. Of these twelve probes, only the two matching the condition
pass 400 then 500 for Stauriko. A separate controller plays the fixed
deal. At level 2 the search takes Stauriko. At level 6 it takes Ptera
before scoring. The global edit uses `--defense-first` instead.

To see Stauriko in melonDS, keep the branch, use the level 2 limit
and apply the [fixed deal assignments](#confirm-the-first-spell-in-melonds).

```sh
ninja mod
python tools/check_melonds_shop.py path/to/melonDS.exe build/eur/mod --first-spell fossil --fossil-target stauriko
```

The shop duel reveals Stauriko, then returns to six cards with 33 in
the deck. Restore the story settings, level 6 and the original function
without the extra branch. Run `ninja mod sha1`.

**Growth.** The scoring function stays at 0x0235DF74 and grows from
58 to 84 bytes. It consumes two alignment bytes, so later code moves
24 bytes. The overlay image grows by 32 bytes including alignment.
[Four missing calls](dsd_fixes.md#overlay-5-target-priority-calls)
had to be relocated. The test also checks [ten calls to the stat
reader and scorers](dsd_fixes.md#overlay-5-target-scoring-calls).
The check covers the fixed deal and the named
call sites. Other paths through the overlay may still contain calls
that need relocation before this edit can be used there.

#### Confirm the first spell in melonDS

Use the original decks and rule order. For this test only, in
[Story_PrepareDuel](../src/main/story_duel.c) replace the assignments
that read offsets 0x12 and 0x16 with these two values. Keep the
intervening read of 0x14 intact. This affects story duels that use
these fields. It bypasses the turn order contest and fixes the shuffle.

```c
gDuelSetup.firstTurn = 1;
gDuelSetup.shuffleSeed = 44967;
```

With Windows melonDS 1.1 at the path you supply, test the control
first. Keep the same two assignments for the second build.

```sh
ninja mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --first-spell fossil
python tools/ai_priority.py --prefer 0x1AA7 0x20A0 --write
ninja mod
python tools/check_melonds_shop.py C:/tools/melonDS.exe build/eur/mod --first-spell jurassic
```

The [shop driver](../tools/check_melonds_shop.py) starts from a temporary
English save in car01. It follows the shop invitation, checks Narumi's
name, both decks at 35, her nine extra cards and the player's five
visible cards. Her draw leaves 34. In Main Phase 1 the first
“Activate Spell!” announcement is followed by the title **Fossil Dig**
on the original order and **Jurassic World** on the edited order. The
player's hand stays the same. Neither check supplies a duel action.
The hidden hand and callback identity are checked separately in ARM.

To isolate the target minimum, keep the same fixed deal and the
**original** order. Run `python tools/ai_priority.py --minimum 0x20A0 15 --write`
before the first build and use `--minimum 0x20A0 16 --write` in place
of the swap. The same two melonDS checks show Fossil Dig at 15 and
Jurassic World at 16. Reset the parameter to zero afterwards.

Restore `gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);` and
`gDuelSetup.shuffleSeed = Bytes_ReadLE16(record + 0x16);`. Undo the
preference if changed and verify both links as above. The ordinary shop check
without `--first-spell` uses the turn contest again.

#### Change the Fiend Comedian deck requirement

The [three adjacent checks](../src/ov003/duel_last_turn.c) run when
the field controller tests a trap for activation. Fiend Comedian
(CID 0x151D) needs at least one card in the opposing graveyard. The
original rule allows the player's deck to run out if the effect sends
as many cards as there are in that graveyard. To require a spare card,
change the final comparison in `Duel_CheckFiendComedianActivation`.

1. Start with a [configured checkout](../INSTALL.md). Run `ninja sha1`
   and `python tools/check_traps.py build/eur`.
2. Change `deckCount >=` to `deckCount >` in that one function. Leave
   the empty graveyard and field checks in place.
3. Run the following commands. The option tells the test what to expect.
   The compiled C comparison determines the result.

```sh
ninja mod
python tools/check_traps.py build/eur/mod --reserve 1
python tools/check_last_turn_battle.py build/eur/mod
```

| Cards in own deck | Cards in opposing graveyard | Original | With one card in reserve |
| --- | --- | --- | --- |
| 1 | 0 | Stays set | Stays set |
| 1 | 1 | Activates | Stays set |
| 2 | 1 | Activates | Activates |
| 1 | 2 | Stays set | Stays set |

4. Restore the original `>=`. Run `ninja mod sha1` and
   `python tools/check_traps.py build/eur/mod`. The unmodified build
   fails the reserve-one check and the edited build fails the default
   check. The edit changed one byte in decompressed overlay 3, at the
   branch at 0x021F59C0. This example keeps the code size fixed.

**What the test exercises.** The [ARM check](../tools/check_traps.py)
uses the same field inputs as the [Last Turn battle](#last-turn-with-a-defender).
Side 1 summons a defender and sets the trap in slot 7. At the turn change
the test moves cards from the ends of the decks to their owners' empty
graveyards to set up the four cases. It preserves draw order and card
instances. The controller checks the trap at update 138. When available,
the test accepts the prompt and chooses the slot. The controller rechecks
eligibility, then submits the request at update 144. When unavailable,
the trap stays set through Standby and no request is submitted.

Separate checks supply the field and the effect source to both the
callback and dispatcher. They cover both sides, both turn owners,
unsigned count limits and field restrictions. Imperial Iron Wall or
Dimension Fortress Weapon on either side blocks activation. Kycoo
blocks it on the opposing side. Necrovalley blocks it unless the opponent
has Gravekeeper's Chief. These observations refer to the tested field
states. The four activation cases stop before the toss. A separate set
of duels checks the effect itself.

#### Reverse the Fiend Comedian coin outcomes

In [duel_traps.c](../src/ov003/duel_traps.c), `Duel_ResolveFiendComedian`
uses a count of correct guesses. To banish cards on a miss, change only
`gDuelSelectionResult.coinMatchCount != 0` to
`gDuelSelectionResult.coinMatchCount == 0`. Keep the activation rule
and the coin toss unchanged.

1. Before editing, run `ninja sha1` and `python tools/check_traps.py build/eur`.
2. Make the edit above, then run these commands from the configured checkout.

```sh
ninja mod
python tools/check_traps.py build/eur/mod --reverse-coin
python tools/check_last_turn_battle.py build/eur/mod
```

3. To check the edited build in melonDS, run the second command in the
   [replay guide](#replay-fiend-comedian-in-melonds) before restoring.
4. Restore `!= 0`, run `ninja mod sha1` and repeat
   `python tools/check_traps.py build/eur/mod` without the option.

| Guess | Original effect | Edited effect |
| --- | --- | --- |
| Correct | Banish all three opposing graveyard cards | Send the top three cards of your deck to your graveyard |
| Incorrect | Send the top three cards of your deck to your graveyard | Banish all three opposing graveyard cards |

The option changes the expected transfers only. Each build fails the
other build's check. The edit changes one byte of the Thumb branch at
0x02214E56 in overlay 3. Drop Off and the separate Last Turn battle
still pass. This does not test growing the resolver.

The [ARM test](../tools/check_traps.py) sets up four cards in the
player's deck and three in the opposing graveyard at the turn change.
Seeds 0xABC123 and 0x2199 keep the same opening play and produce faces
0 and 1 respectively. Try both answers with each seed. At update 167
the window callback reads the choice at +0x20 for query 9, prompt 56.
The answer reaches `gDuelState.queryAnswer` (+0x3134). The game records
actions 8 and 14 and makes one random draw with bound 2. The test
observes the call without substituting a result. The halfwords at
`gDuelSelectionResult` +6 and +8 give the face and the match count
for this single toss.

The resolver steps from 128 down to 124. Stage 125 repeats for each
banished card, taking the last entry first and setting bit 19.
The other path sends cards in draw order. The test checks the transfer
events and both players' decks, graveyards and banished cards, including
the spent trap. Standby starts at update 218 after banishing or 211
after sending. This setup supplies player choices and stages piles.

#### Replay Fiend Comedian in melonDS

Use standalone Windows melonDS 1.1 and substitute its path below. The
first command checks the reference link. Run the second with the
[coin rule reversed](#reverse-the-fiend-comedian-coin-outcomes) in
`build/eur/mod`. Each command plays two separate duels.

```sh
python tools/check_melonds_replays.py C:/tools/melonDS.exe build/eur --fiend-comedian
python tools/check_melonds_replays.py C:/tools/melonDS.exe build/eur/mod --fiend-comedian --reverse-coin
```

The [recording code](../tools/check_traps.py) sets the trap and leaves
it on the field. The opponent draws a seventh card on turn four and
discards hand index 4 at the hand limit. This fills the graveyard
through play. Activate the trap on the next draw. With seed 0xABC123
the fifth-turn toss lands on heads. The two calls differ only at
action byte offset 115. For a given call the entire 915-byte recording
before saving is identical across the original and edited builds.
The rule in C determines the transfers during playback.

| Call | Original | Reversed |
| --- | --- | --- |
| Heads | Banish the discarded card. Keep 32 cards in the deck. | Leave it in the graveyard. Send one card from the deck. |
| Tails | Leave it in the graveyard. Send one card from the deck. | Banish the discarded card. Keep 32 cards in the deck. |

The ARM check compares the exact instances, the transfer order and
the contents of six piles. Recording writes 63 actions in 135 bytes.
Playback consumes 62 in 134. The [emulator driver](../tools/check_melonds_replays.py)
opens the eight-block recording in an isolated English save via
Continue → Records → View Replays. It checks the opposing graveyard,
activation, card title and call in order. In one frame it then checks
the trap owner's graveyard and deck count together with the location
of the opponent's card. Sending a card leaves 31 in the deck. The trap
owner surrenders in both cases. The test requires YOU LOSE, a return
to the list and an intact recording after reload.

The driver sends no controls during playback. These are recorded
choices, so this test does not show how an AI would call the coin.

#### Drop Off and the drawn card

[Drop Off](../src/ov003/duel_last_turn.c) (CID 0x151C) uses the same
opening with a different trap. The controller draws the sixth card on
side 0's turn without staging either pile. The response queue records
event 27 and a packed value. The low nine bits identify the instance,
bit 9 gives the side and bit 10 must be clear. Notification 26 reports
the transfer. It is separate from the event number used by the condition.

At update 135 the test checks the draw, the queued event and the new
hand entry. It accepts the response and selects the trap. At update 169
the original five cards remain in order and the drawn instance is in
the graveyard. The condition itself checks for an instance in hand.
Supplying an older card's instance can also pass that check. The draw
path supplies the specific card.

[Duel_ResolveDropOff](../src/ov003/duel_traps.c) looks up the same
instance again before discarding it. The ARM test ends the duel by
surrender at Main Phase 1 and records 31 actions in 66 bytes. Automatic
playback consumes 30 actions in 65 bytes. It draws at update 128,
activates at 136, discards at 161 and reports the result at 207.

To see the discard in standalone Windows melonDS 1.1, substitute the
path to the emulator and use a restored build.

```sh
python tools/check_melonds_replays.py C:/tools/melonDS.exe build/eur/mod --drop-off
```

The driver puts the recording in an isolated English save and opens
Continue → Records → View Replays. It checks the title when the trap is
set and again after the sixth card and the activation notice. The hand
shrinks to five, the trap reaches the graveyard and YOU WIN precedes
the return to the replay list. The screen does not identify the hidden
card. The ARM check establishes its instance.

These ARM tests use in-memory decks, supplied player inputs and
intercepted genre file reads. Neither tests the AI's choice.
For the callback addresses and relocation checks see
[the overlay 3 fixes](dsd_fixes.md#drop-off-and-fiend-comedian).

#### Last Turn and the replay result

Run the [Last Turn check](../tools/check_last_turn.py) with Unicorn 2.1.4.

```sh
python tools/check_last_turn.py build/eur build/eur/shift-ov003 build/eur/shift-handoff
```

The test deals five cards per player, changes the non-turn player's LP
from 8000 to 1000 and supplies a packed effect request to 0x021D32A0.
It uses CID 0x151E, that player's side in bit 31, slot 7, instance 3
and a final argument of zero. These are the fields passed at 0x0224B154.
The input bypasses the activation menu. The source trap is absent from
the field. Both instances start with the same setup, including the LP
change, which is outside the action stream.

**Lookup and eligibility.** The search at 0x0224A118 reads a CID and
five optional Thumb callbacks per row. The four sorted runs start at
0x02275C04, 0x02279D74, 0x0227E64C and 0x022860D4. They contain 698,
777, 1,307 and 1,334 rows respectively. Repeated CIDs are valid.
The third run holds Last Turn at zero-based index 365. Its entry at
0x02280890 points to `Duel_CheckLastTurnActivation` at 0x021F59D4.
The callback returns 2 when the source differs from the active side
and its LP plus the signed adjustment at 0x0229AB88 is at most 1000.
Otherwise it returns 0. The caller `Duel_CheckEffectActivation` at
0x0224AD94 only tries the next check for a return value of 1. Here it
accepts 2 directly and reports 1 to its own caller. Only the player
index uses the low bit of the source side. The turn comparison uses
the full byte. See [the state layout](dsd_fixes.md#shared-duel-state).
Even at 8000 LP the packed request can create the entry. It bypasses
the eligibility check.

**Resolution.** The request creates one 36-byte entry at 0x0229A7FC.
The dispatcher at 0x021D49D4 makes it current and initializes stage
0x80 at 0x0229AAFC + 0x70. The indirect call at 0x0224AF00 reaches
the [six-way switch](dsd_fixes.md#overlay-3-last-turn-callbacks).
The counts below include the 24 deal updates.

| Update while recording | Result |
| --- | --- |
| 28–42 | Notifications 71, 34, 51 and 52 identify the supplied source. Both players pass. |
| 45–46 | With an empty field, stage 0x80 returns 0x7D and 0x7D returns 0x7C. |
| 48–78 | Command 62 moves five cards from each hand to its graveyard in deal order, turn player first. Only the eleventh call at 0x7C returns 0x7B. |
| 79–80 | Command 53 carries 0x10B, the CID and instance 3. On the next update 0x0219F190 links effect 1 to slot 11 of the turn player. |
| 91–94 | The turn handler at 0x02256D4C requests message 285 and opens a kind 6 list. It passes the selected row to 0x0226925C with 0x151E0000 on the stack. |
| 96–101 | Command 97 carries the instance with bit 15 set. A type 7 prompt selects a slot. Command 44 transfers the exact instance from deck to field. |
| 102–114 | The engine registers the slot effect, skips battle on the first turn and removes the slot effect with command 54. The selected card remains on the field. |
| 116–167 | The engine draws the next remaining card. The local controller selects End in Main Phase 1. Both players pass again. |
| 170–179 | The game displays Last Turn, registers effect 5 and declares the controller of the only monster the winner with reason 6. |

**Recording and playback.** Each player goes first in six cases.
Rows 0–3 use the corresponding slots. Rows 0 and 3 also use slot 4.
The two decks supply different monsters. The test checks the deck
order and every monster slot after the transfer and after the draw.
The file hook serves the selected card's eight-byte genre record from
the ROM. CID 0x1C16 makes no such request in these runs.

For side 1, row 3 and slot 4, the selection and placement bytes are
`89 03 83 0B 41`. They follow four passes. Each recording takes
38 bytes for 19 actions. A fresh reader gets the actual recorded
bytes, skips the local prompts and reaches the same result at update
176. It consumes 37 bytes for 18 actions. The final callback for
action 18 leaves the last byte unread. The full log remains intact.
The check supplies local cursor and button choices and intercepts
display notifications. The [battle check](#last-turn-with-a-defender)
sets the trap and activates it with a defending monster in play.

**Regression checks.** The static check requires 12,037 non-null
callback relocations across the four runs. It also checks 71 calls
and 45 pointer loads in the new code ranges. Removing any one of
these 116 records or one of the three Last Turn pointers failed
validation. Twelve separate in-memory changes per link failed on
the base, `shift-ov003` and `shift-handoff` builds. These changed
LP eligibility, the player test, callback result, discard stages,
registration type, message, list kind, summon parameters, the
no-battle branch or removal parameter.

#### Change the Last Turn LP limit

Use an unmodified checkout with [the build configured](../INSTALL.md). First run
the reference check. Keep its artifacts in `build/eur`.

```sh
ninja sha1
python tools/check_last_turn_battle.py build/eur --lp-limit 1000
```

In [duel_last_turn.c](../src/ov003/duel_last_turn.c), set
`LAST_TURN_LP_LIMIT` to `1500` and rebuild the mod link. The option below
specifies the expected limit for the test. Only the C edit changes the rule.

```sh
ninja mod
python tools/check_last_turn_battle.py build/eur/mod --lp-limit 1500
```

The check runs the linked predicate and its dispatcher for both turn owners,
both source sides and adjustments of −1, 0 and +1. It then uses the
[set trap route](#last-turn-with-a-defender). These are the observed results
with side 1 defending on side 0's turn and no LP adjustment.

| Defender LP | Original | Edited |
| --- | --- | --- |
| 999 and 1000 | Activates | Activates |
| 1001, 1499 and 1500 | Stays set | Activates |
| 1501 | Stays set | Stays set |

For a blocked trap, the test checks the unavailable response, the absence
of a registration and the occupied slot at Standby. For an accepted trap,
it follows the battle and replays the actions. With the same choices, only
the two-byte LP field at 0x222 can vary in the recording. Both wins and the
draw were checked at each build's limit. Swapping the expected limits made
each build fail at 1000 LP with a +1 adjustment.

On Windows, use standalone melonDS 1.1 and a prepared, isolated save to
[play the recording](#last-turn-playback-and-lp-in-melonds).

```sh
python tools/check_melonds_replays.py C:/tools/melonDS.exe build/eur/mod --last-turn --last-turn-lp 1500
```

The edited link played the 1,500 LP recording to YOU LOSE, returned to
the replay list and then Records. The save reader recovered the same
record and 183 free blocks. Both on-screen labels still showed 8000.
The ARM check verifies the actual LP in the recording. The emulator
check covers playback, with the original inputs supplied by the test.

Restore `LAST_TURN_LP_LIMIT` to `1000` and run `ninja sha1 mod` again. Both
versions of this callback occupied 72 bytes. The two linked overlay images
differed only inside the callback. This example does not test arbitrary
growth of the surrounding effect code.

#### Reverse the Last Turn discard order

[The resolver](../src/ov003/duel_traps.c) empties one hand at a time
in `Duel_ResolveLastTurn`, case `LAST_DISCARD`. It checks the active
side first on every call. When a hand has cards, it sends the first
card and repeats the stage. To make the other side discard first,
visit the two sides in reverse order. Keep the active player and
the order of cards within each hand unchanged.

1. Run `ninja sha1` and the [battle check](#last-turn-with-a-defender).
   For the original replay, use the [melonDS command](#last-turn-playback-and-lp-in-melonds)
   with the path to standalone Windows melonDS 1.1.
2. In `LAST_DISCARD` alone, change `s32 i = 0;` to `s32 i = 1;` and
   `for (; i < 2; i++)` to `for (; i >= 0; i--)`. Keep `i` signed.
3. Build and check the edited link. The option only selects the
   expected order in the tests.

```sh
ninja mod
python tools/check_last_turn.py build/eur/mod --reverse-discards
python tools/check_last_turn_battle.py build/eur/mod --reverse-discards
python tools/check_melonds_replays.py C:/tools/melonDS.exe build/eur/mod --last-turn --reverse-discards
python tools/check_traps.py build/eur/mod
```

4. Restore the original loop, run `ninja mod sha1` and repeat
   `python tools/check_last_turn_battle.py build/eur/mod` without the option.

| Check | Original | Edited |
| --- | --- | --- |
| Empty field, either starting side | Active player discards five, then the other player discards five | Inactive player discards five first |
| Battle after the draw | Side 0 discards six, then side 1 discards four | Side 1 discards four, then side 0 discards six |
| At 1001 LP | No discard, trap stays set | Same |

Both ARM checks reject the opposite expectation on both builds.
The first checks command 62 and notification 26. The battle checks
the order of all ten transfers on recording and playback. The trap
itself has already moved to its owner's graveyard. Checking the final
piles alone would miss the edit. The three recordings, update counts,
final piles and winners are unchanged. Drop Off and Fiend Comedian
still pass. Six bytes change in the decompressed overlay. This tests
a fixed-size edit, not growth across the next function.

In the row 0 replay, watch the hands after activation. In the original
the top hand starts shrinking while all four lower cards remain. With
the edit, the lower hand starts shrinking while all six upper cards
remain. The driver compares both hands in the same frame. It checks
full strips before and after the discards and the receding edge against
the unchanged hand in between. The ARM checks establish the card
identities. The replay uses a prepared save and recorded inputs.

#### Change the Last Turn target filter

The trap owner normally keeps one monster. To make the summoned defender
in the [two-turn test](#last-turn-with-a-defender) ineligible, add
`| 0x008` to the mask in [Duel_CheckLastTurnTarget](../src/ov003/duel_last_turn_target.c).
This changes 0x811 to 0x819 without changing the size of the function.
Use a fresh recording for each build. The edit removes a choice from the log.

```sh
ninja mod
python tools/check_last_turn_battle.py build/eur/mod --no-defender
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --last-turn-no-defender
```

At 1,000 LP the trap still activates. The only defender has a nonzero
halfword at field record +8. The extra bit requires zero. The resolver
goes directly from 0x80 to 0x7D, skipping field query 9. The defender
enters the graveyard before the trap and the four hand cards. Side 0
still picks Ryko from row 3. With no battle, Ryko survives and side 0
wins by reason 6. The 862-byte recording contains 38 actions and ends
at update 290 (280 on playback). In melonDS check the activation,
both hands emptying, **YOU LOSE** and the return to Records.

Remove the extra bit and compare the same opening and attacker.

```sh
ninja mod sha1
python tools/check_last_turn_battle.py build/eur/mod
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --last-turn --last-turn-row 3
```

The defender now wins 1,800 to 200 and the screen shows **YOU WIN**.
At 1,001 LP both builds leave the trap set. The ARM check also exercises
a separate fixture with three occupied monster zones on each side.
It checks halfwords 0, 1 and 0x100, both values of source byte +6, an empty slot, occupied slot 5
and the veto in bit 21 of the flags at field record +16.

**Scope.** The pointer at 0x0228088C in effect row 365 leads to the
filter at 0x021DE730. During this duel `Duel_CountEffectTargets` calls
it on slots 0 through 10 of each side. The counter and
`Duel_CheckEffectTarget` both skip flagged slots before the callback.
For 0x811 the shared routine at 0x021D6E40 compares the candidate side
with source byte +2 XOR byte +6, requires an occupied slot below 5
and bypasses the check at 0x021AFCBC. The full meaning of the field
halfword and the other masks remains open. This test changes neither
the opponent's deck filter nor the LP threshold.

#### Last Turn with a defender

```sh
python tools/check_last_turn_battle.py build/eur build/eur/shift-ov003 build/eur/shift-handoff
```

The [battle check](../tools/check_last_turn_battle.py) edits a copy
of `rtlr009.ydc` in memory. It sorts the main deck by internal index,
replaces CIDs 0x1C74, 0x1C75 and one 0x1C76 with 0x1518, 0x0DE7 and
0x151E, then uses the normal recorder and shuffle. Side 1 opens with
Last Turn, draws 0x1C76, summons it in slot 2, sets the trap in slot 7
and ends the turn. No trap request or field entries are supplied.

**Starting LP.** At 0x02145618 the setup code checks signed halfwords
at `gStorySave` + 0x2E and +0x30 when the setup halfword at game state
+0x12AA is zero. It applies each nonzero value, sends notification 15
and clears that halfword. Set the second value to 1000 for the recording.
The game writes 8000 and 1000 at log offsets 0x220 and 0x222. Phase 17
loads them directly from the recording on playback.

**Activation.** After side 0 draws, the test at 0x021F59D4 runs at
update 138. Notification 54 has arguments (3, 1, 1). At 1001 LP the
last word is zero and passing leaves the trap set at the Standby Phase.
At 1000 LP the test answers Yes through the window callback. The load
at 0x0215C4A8 reads the answer at window offset 0x20 separately from
the cursor at +0x14. Field query 4 takes slot 7 and action 3.
The engine rechecks eligibility at update 143. The call at 0x0224B154
passes 0x8007151E, instance 33 and zero to 0x021D32A0. Playback makes
the two eligibility checks at updates 131 and 135 with no local input.

**Battle.** On the first turn 0x0224CD84 returns zero when
0x0229DD14 + 0x40 is zero and +0x54 differs from 4. A defender
alone cannot enable combat. On the second turn stage 0x80 reaches
0x7F and field query 9. Side 1 keeps slot 2. Stages 0x7E and 0x7D
mark that slot and exclude it from the field sweep. Side 0 loses six
hand cards. Side 1 loses the trap and four hand cards. Side 0 then
selects a monster from its deck and places it in slot 4. The stat
reader at 0x021B44B4 supplies current and base ATK for both monsters
at notification 12.

| Row | Attacker CID | ATK against 1800 | Winner, reason | Bytes, actions | Final update, recording / playback |
| ---: | --- | ---: | --- | --- | --- |
| 0 | 0x22BD | 1900 | Side 0, 6 | 111, 52 | 369 / 358 |
| 3 | 0x1DAB | 200 | Side 1, 6 | 113, 53 | 377 / 366 |
| 6 | 0x2399 | 1800 | Draw, 0 | 112, 53 | 399 / 388 |

Notification 13 reports 0x200, 2 or 0x202 respectively. Notification
32 identifies each lost instance. Each follows the discarded cards
in its owner's graveyard. LP stay at 8000 and 1000. Notification 63
names the surviving side only in the two wins. The check compares
the complete recording with the expected actions, restores the decks
and verifies the same field, graveyard, winner and reason on playback.
The row 6 tie includes a one-byte action 6. All three readers stop
before the final action 18. The [Garnet edit](formats/cards.md#change-a-battle-result-with-one-atk-edit)
also produces a tie, but keeps the original row 0 actions. The final
update moves to 375 for recording and 364 for playback.

Ten separate changes to the recording for row 3 failed the check
on the base, `shift-ov003` and `shift-handoff` builds. These altered
the summoned card, the defender's position, the set command or slot,
the Yes answer, the activation slot, the monster kept, the candidate
row (0 or 6) or the attacker's position.

#### Deleting a replay in melonDS

On Windows with melonDS 1.1, Unicorn and Pillow, run the
[Records menu check](../tools/check_melonds_replays.py) from the
repository root. Each link needs a built ROM.

```sh
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur build/eur/shift-ov003 build/eur/shift-handoff
```

The check signs an isolated save with six synthetic replays and
opens Continue in English on a private desktop. It keeps the frame
limiter on to avoid cursor auto-repeat. It accepts three
unlock notices, selects Records and opens View Replays. The story
title is already visible behind the last notice. The check waits for
the selected story icon too. If the duel disk notice is still visible
after three seconds, it retries A. It never retries an answer to a
deletion question. A [timing test](../tools/test_melonds_replays.py)
covers the overlapping screens with each save layout.

After Y and B, Guest1 and all six rows remain visible. After Y and A,
Guest2 appears first and the sixth slot is empty. The check exits
to Records and reads the resulting save on a fresh CPU. Generation
9 selects profile 0 and story 1. All five remaining records and
their tags match Guest2 through Guest6 and 40 blocks are free.

This exercises direct deletion from the menu. The managed return
to a pending duel save is covered by the linked-code checks above.

#### Recorded deck details in melonDS

```sh
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur build/eur/shift-ov003 build/eur/shift-handoff --decks
```

This option creates a separate signed save for each of the two
[recorded layouts](#recording-and-reading-replay-decks). Each
contains just the captured replay. On Windows with melonDS 1.1 the
check opens Continue → Records → View Replays in English. It checks
the detail panel and the visible rows against base ROM pixels.

| Decks | Displayed name | Blocks | Free after returning to Records |
| ---: | --- | ---: | ---: |
| 2 | Opponent's Name, Guest6 | 7 | 183 |
| 4 | Tag Team Name, Team1 | 8 | 182 |

Both entries show 12/25 18:52 and turn 100. After B returns to
Records, the linked reader opens the resulting save, checks
generation 3, profile 0 and story 1 and compares every byte of the
entry and its tag. This covers display and retention in the emulator.
The action dispatcher runs separately in Unicorn.

#### Playing five turns in melonDS

```sh
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur build/eur/shift-ov003 build/eur/shift-handoff --turns
```

This Windows check writes the [first player's recording](#five-turns-and-the-duel-clock)
to its own signed save. The header uses NPC appearances 7 and 8 and
one-based selectors. The byte pattern used to test copying setup
+0x38C in the deck check left a black screen when starting playback.
An all-zero block reached the field but stalled before the deal.
Keep those data controls separate from the playable fixture.

In English, the only entry shows Guest6, five turns and seven blocks.
The check selects it with A. It sends no input during playback. Native
screen crops must show the five turn numbers in order, Extra Turns
on turn 2, the sudden-death message on turn 5, zero LP on the right
and YOU WIN. The same row and details must reappear before B returns
to Records. The linked reader then checks the tag, record, directory
generation and 183 free blocks.

On the base, `shift-ov003` and `shift-handoff` builds, melonDS 1.1
played the duel and returned to the list. In a separate check with
captured frames, omitting each of the eleven playback checkpoints
or changing one pixel in its crop prevented completion.

The linked engine recorded the input sequence under Unicorn. Recording
a duel through the emulator controls and timing out in the list after
playback remain open.

#### Last Turn playback and LP in melonDS

```sh
python tools/check_replay_lp.py build/eur build/eur/shift-ov003 build/eur/shift-handoff
python tools/check_melonds_replays.py path/to/melonDS.exe build/eur build/eur/shift-ov003 build/eur/shift-handoff --last-turn
```

The [LP check](../tools/check_replay_lp.py) stops before the deal.
It compares the same header on the recording and playback paths
with starting totals of 8000/8000, 8000/1000, 1000/8000 and 4300/7500.
It forwards notification 15 through the Thumb wrapper at 0x0219C99C
and the ARM dispatcher at 0x02148AA0. Case 15 calls 0x02184C70 with
0x022972D4, the side and the new total. The handler subtracts the
current value at +0x24 or +0x28 and stores the signed difference at
+0x64 or +0x68. Both current words start at zero. A separate control
sets them to 3500 and 7500 through 0x02184C94, then requests 4300 and
1000. The differences are +800 and −6500.

**The displayed LP can disagree with the engine.** Both paths send
8000 for each side during initialization. In the 8000/1000 recording
the story override sends a third notification for 1000. In playback
the stores at 0x02145680 and 0x02145684 restore both totals from the
log without another notification. The pending display values remain
8000 and 8000. This difference is present in the base build.

The [Windows check](../tools/check_melonds_replays.py) uses the
[row 0 battle](#last-turn-with-a-defender) in a signed save. In
English Records, Guest6 has a two-turn replay in seven blocks. After
selecting the row, the check sends no input until the list returns.
It checks the turn numbers, the Last Turn title, the activation
dialogue, both 8000 labels and the [discard order](#reverse-the-last-turn-discard-order).
The battle shows 1900 against 1800.
Side 0 wins, so the local side 1 sees YOU LOSE. B returns to Records.
The linked reader verifies the record, tag, directory and 183 free
blocks. The check covers playback of a controlled recording. The
initial LP and the edited deck come from the recording setup.

The base, `shift-ov003` and `shift-handoff` builds all reached the
result, replay list and Records in melonDS 1.1. The simulated window
test corrupts each expected step separately and checks both hand
regions for each discard step. The driver requires both ATK values
in one frame and checks the list both before and after the duel.

For the other two outcomes on the reference ROM, select the attacker
by its zero-based position in the monster list.

```sh
python tools/check_melonds_replays.py C:/tools/melonDS.exe build/eur --last-turn --last-turn-row 3
python tools/check_melonds_replays.py C:/tools/melonDS.exe build/eur --last-turn --last-turn-row 6
```

| Row | ATK against 1800 | Local result | Record bytes | Blocks used / free |
| ---: | ---: | --- | ---: | ---: |
| 0 | 1900 | YOU LOSE | 891 | 7 / 183 |
| 3 | 200 | YOU WIN | 893 | 8 / 182 |
| 6 | 1800 | Draw | 892 | 7 / 183 |

All three saves require 22 reads on reload. The payload ends in
the seventh block. [Save_ReadEntryData](../src/main/save.c) reads the
checksum block separately. At 893 bytes, the last 125 payload bytes
leave only three bytes, so the four-byte checksum moves to the next
block. The extra allocation changes the list and free count without
adding a read. For a draw with the original row 0 save, try
[editing Garnet's ATK](formats/cards.md#change-a-battle-result-with-one-atk-edit).

#### Hand card previews

```sh
python tools/check_card_preview.py build/eur build/eur/mod build/eur/shift build/eur/shift-ov003
python tools/check_card_preview.py build/eur --all-cards
```

The [replay](../tools/check_card_preview.py) takes the PAC members from
the first ROM and runs each link's ARM9 and overlay 3. The regular
transition check includes the first set of cases. The extra sweep
inverts `card_intid.bin` and checks all 4,305 nonzero records in
one-card hands in the base and `shift-ov003` links. The expected
frame comes from bits 33–37 of
[the properties](formats/cards.md#edit-card-properties-in-csv).

**Selecting a record.** Each side has seven 40-byte display records at
field +0x610 + 0x144 × side. At 0x021514F8 the game reads the hand
count at +0x11C and stores the first displayed index at +0x120.
With nine cards, requesting start 8 gives start 2 normally and 3
in mode 10. In the latter case the seventh record is inactive even
though the range check at 0x021516A4 still spans seven positions.
0x0215170C moves the window before returning the selected record.

The fixtures exercise both viewers, the four visibility mask words
at +0x134 and the visibility check at 0x0214284C. 0x0214FD00 compares
the side, zone 11, bit 14 and index with the selection at 0x02296CB0.
The preceding index returns 2, the selected visible record returns 1
and the tested hidden, blocked or unrelated records return 0. Only
the matching record reaches 0x0214FB9C.

**Two uploads.** The cache initializer at 0x0214EE68 writes −1 at
0x02295148 + 0x190. An equal CID skips both loads. A miss copies
2,048 frame bytes to 0x0641A800 immediately, reads a [64×64 picture](formats/cards.md#fixed-size-picture-records)
and replaces its last 16 colors with those of the frame. The combined
palette is also copied to the buffer pointed to by 0x022943E0.

| Queue state | Observed result |
| --- | --- |
| Empty with both indices at 143 | [ScriptLoad_Queue](../src/main/script_interp.c) copies a type 3 request, advances the tail to zero and leaves the picture pending. |
| Another CID before consumption | The same layer and first path byte 0x61 replace the pending entry in place. The game frees the old picture, then calls the wrapper at 0x02146718 to free its 40-byte target. |
| Load only | The picture is already resident. The head and all request bytes stay unchanged. |
| Apply | [ScriptLoad_RunNext](../src/main/script_load.c) expands 4,096 bytes at 0x0641F000, copies 512 palette bytes to bank F +0x1800, releases the picture and target in that order and advances the head. |
| Full with 143 unrelated type 0 entries | The queue returns zero and remains unchanged. 0x0214FCEC still stores the CID. Neither allocation is released in this path. Repeating the selection skips the load. |

**Palette timing.** The test runs the block at 0x021633CC–0x021634E8
with the display and selection registers from the prologue. With
display +0xCC0 clear, 0x0215F594 uses the card back palette and
offset 0x1E00. With the flag set, 0x0215F6EC uses the combined
picture palette and offset 0x1C00. For each path the fixture sets
ticks 10–15 for the fade to white and 20–25 for the return. The
first color in the work buffer stays untouched. Each of the 255
other colors uses signed division toward zero on three channels.
All 24 requests pass through slot 3 of [the display queue](../src/main/display_transfer.c)
and the GX CPU transfer to bank F. The hand marker at +0x14 is set
at tick 10 and cleared at tick 25.

The regular cases passed on all 19 links. Eleven extra literal sites
reject individual bit changes in the shift fixtures. The base and
`shift-ov003` replays each detected 19 isolated instruction changes.
The test supplies hand data, the file lookup and cartridge bytes,
heap storage, locks and cache maintenance. It runs the linked seek,
queue, expansion and transfer code. Queue saturation during play,
DMA timing and the final pixels in a live duel remain open.

#### Phase cursors and Main Phase 2

Run `python tools/check_transition.py build/eur build/eur/shift build/eur/shift-ov003`.
The [prompt test](../tools/check_draw_icon.py) runs notification 4 at
0x021496F8. In these cases 0x0217A078 enables input, clears the words
at control offsets +0x78 and +0x7C and resets seven entries at +0x48
to −1. The test seeds both field masks with distinct bits before the
call. Both clear. The loader reads `/Duel2D/cursor_sel_2011.LZ5bg`
and sends 2,048 tile bytes to main OBJ at +0x15D80. At 0x0216D27C
queries 2 and 3 return before any zone check at 0x0224BC40. The
selection at 0x022963F8 +0x8B8 survives, including after a draw.

| Phase in the test | Query | Button mask at 0x0224C46C | Live prompts per link |
| --- | --- | --- | --- |
| Main 1 at the start | 2 | 0x28 (Battle, End) | 18 |
| Battle | 3 | 0x30 (Main 2, End) | 4 |
| Main 2 | 2 | 0x20 (End) | 4 |
| Main 1 after a successful draw | 2 | 0x28 (Battle, End) | 32 |

The [input test](../tools/check_lesson_phase.py) presses, drags and
releases each chosen button. The tutorial gate checks the local player.
Action 7 carries the turn player, which differs after a turn change.
Rewind before enabling manual input or playback will wait for a touch.

In Battle, slot 4 writes request 17. Stage 3 stays at step 22 while
command 29 sends notifications 14 and 38 and reloads both icons. The
opponent's response scan makes 62 speed checks. The live test declines
the [field check prompt](#field-check-prompt) with B. After the pass, step 2
queues command 14. Both commands encode the turn player in bit 15.
The [banner test](../tools/check_phase_display.py) checks the `m2`
files, both sprite positions (55 and 172) before the affine change
and all 49 updates. Notification 38 carries final argument 5.

For player 0 the log gains `07 04 88 00 07 05` for Main 2, the pass
and End. Live input and playback reach stage 3, step 30 with request
18 and seven actions in 14 bytes. The test checks both guards and the
cursor. Eight single-bit changes in separate copies of `shift-ov003`
RAM failed the checks for field scans, control resets and button masks.

#### Battle and End commands

Run the [phase cursor test](#phase-cursors-and-main-phase-2). The
[replay](../tools/check_lesson_phase.py) checks the return from
0x02148AA0 at 0x0219CA20, before notification 38 reloads the icons.
It records 32-bit writes to the four words at 0x022963F8 + 0x954.
Notification 5 already sets the Battle state to `1, 0, player, -1`.
Checking only the final values would miss a skipped write in command 20.

| Command | Handler | Notification | Writes relative to 0x022963F8 | Return |
| --- | --- | --- | --- | --- |
| 20 | 0x021BB0DC | 10 | Player at +0x95C, 1 at +0x954, then -1 at +0x960 | 1 |
| 29 | 0x021BC224 | 14 | Zero at +0x954, preserving the player and -1 | 1 |
| 3 | 0x021C12F0 | 76 | None in these four words | 0 |

Commands 20 and 29 write 1 and 10 respectively to 0x0229DD94 + 4.
Notification 76 takes the default return at 0x0214B440. The caller
then sets bit 21 in each counted word of two lists per player. From
0x0229AC94 with stride 0xB3C, the counts at +0x14 and +0x1C govern the
lists at +0x55C and +0x7B4 respectively.

With the initial HUD owner set to -1, all counts are zero. With player
zero already shown, the test supplies lengths 1 and 2 for side zero
and 2 and 1 for side one. Each two-entry list includes a word with
bit 21 already set. The test checks the counts, entries and one guard
per list, then restores the empty lists before the next player draws.

The static checks cover eleven additional pointers in the dispatcher
and three handlers. Ten single-bit changes in separate copies of
`shift-ov003` RAM failed the replay, including a redirected write that
left all four field values unchanged. The [turn banner](#turn-change-banner)
now runs before Draw. Attacks, playable responses and
a visible turn in melonDS remain open.

#### Main menu destinations

Run the two layouts alone or as part of `ninja shift-transitions`.

```sh
ninja shift-ov035 shift-menu
python tools/check_transition.py build/eur/shift-ov035 build/eur/shift-menu
```

In the original image, both callback addresses also fall in overlay 18's
BSS. The isolated layout adds 256 bytes to overlay 35. The combined layout
adds 96 to overlay 18 and 192 to overlay 28, moving the shared base of
31 and 35 by 192. Another 224 bytes in 31 and 256 in 35 give different
total shifts for the two callbacks. The static check covers the outgoing
literals and all 23 words in the two dispatchers' literal pools. Extracting
both test ROMs with `dsd rom extract` reproduced all 50 linked overlays
in each case.

| Layout | Button callback in 31 | Touch callback in 35 | Return from 35 to 18 |
| --- | --- | --- | --- |
| BYYP | 0x0215F568 | 0x021650C8 | 0x0214E104 |
| `shift-ov035` | 0x0215F568 | 0x021651C8 | 0x0214E104 |
| `shift-menu` | 0x0215F708 | 0x02165288 | 0x0214E164 |

The CPU test restores each exit's main RAM independently and runs
`Overlay_ApplyTransition`. Both release groups, unload 1 then 18,
load 31 or 35 followed by 28 and preserve the action and setup profile.
The loader calls are recorded. The harness places the linked images in
RAM, clears their BSS and executes the installed ARM dispatcher. Both
reset the word at 0x0215C64C in overlay 28 and advance only when the
stage returns one. The harness supplies stage results 0, 2 and 1 and
intercepts the shared update and ITCM calls.

Overlay 35 updates twice in stage 1. Only the first result controls
advancement. Stage 2 clears the action and requests (7, 18), loading
physical overlays 1 and 18. Overlay 31 selects an exit using the halfword
at 0x020B9138. Each replay starts just before finishing stage 2.

| Selector | Result |
| --- | --- |
| 0 | Install the Thumb callback at 0x02019358 without loading overlays |
| 1–5 | Request (29, 28), (7, 10), (7, 38), (7, 30) or (7, 23) |
| 6, 7 | Request 32 alone or (25, 7) |
| 8, 13 | Request (7, 8) with different callbacks |
| 9 | Request (7, 18) with the alternate callback at 0x0214E1F4 |
| 10–12 | Request (31, 28) for the title, credits or this dispatcher |
| 14 | No request, stage remains at 3 |

The test consumes each request and checks the physical IDs and callback.
It stops before running the next destination. The selectors are injected,
so this does not establish how to reach each route in play. In separate
RAM copies of `shift-menu`, applying 35's shift to the self-reference in
31 or leaving the return to 18 unshifted failed the callback check.
Testing the last update's result instead of the first at 0x021652F8
failed the stage check.

The [credits check](formats/rpg_ws.md#credits-and-the-return-to-the-title)
takes route 11 from the last `pit01` scene. Command 0xA8B supplies
the selector. After field teardown the call at 0x0215F6EC queues
(31, 28) with the credits callback at 0x0217E474. The check runs
`Overlay_ApplyTransition`, copies the linked images into RAM at their
new addresses and clears both BSS regions at the loader boundary.
It follows the installed callback through the staff roll and the
[automatic save](formats/save.md#automatic-save-after-the-credits).
The call at 0x0217E510 queues (31, 28) again, this time with
`Overlay31_RunThreeStages` at 0x0217D094. This last request remains
pending while the test checks the save with a normal load.
The [map check](formats/rpg_ws.md#six-map-changes-and-four-background-edits)
runs each of the six earlier changes through the first command of the
next scene. The [dispatcher check](formats/rpg_ws.md#script-command-dispatch)
compares all 177 handler targets with the linked addresses.
The [melonDS run](formats/save.md#ending-and-continue-in-melonds)
follows all six in sequence, then checks the ending and Continue
into `dae05` on the base, `shift-ov031` and `shift-handoff` builds.
Use `--map-changes` to apply the background, model and animation
edits together in the second run.

## Runtime checks and limits

On Windows, compare fresh saves with the standalone melonDS 1.1 executable.
Pass its path followed by the reference build directory and one or more
test directories. Build these examples with `ninja sha1 shift-transitions`.

```powershell
python tools/check_melonds_boot.py C:\tools\melonDS.exe build/eur build/eur/shift-transition build/eur/shift-handoff build/eur/shift-setup build/eur/shift-menu
```

Each run copies the emulator and ROM to a separate temporary directory
with an empty portable configuration. It runs offscreen for 14 seconds
by default (use `--seconds` to adjust), then stops the process. All four
combined layouts logged a boot and wrote the same nonblank 65,536-byte
save as the matching ROM. The separate `shift-ov002` and `shift-ov035`
layouts also passed. The delayed submenu targets in `shift-ov006`
and `shift-handoff` were tested in Unicorn. Both builds also matched
the initial save in melonDS. After linking touch input from C, the base,
`shift` and `shift-menu` builds again produced identical first saves.
After linking the interrupt wrappers, the base, `shift`, `shift-ov006`
and `shift-handoff` builds produced the same first save as each other.
The [tutorial dispatch](#tutorial-duel-dispatch) checks also included
isolated boots of the base, `shift-ov003` and `shift-ov005` builds.
All three produced identical saves.
For the [map loader](formats/rpg_ws.md#map-loading-for-command-0x80),
the base, `shift`, `shift-ov003`, `shift-setup`, `shift-ov028`,
`shift-ov031` and `shift-handoff` builds matched with `--seconds 24`.
This checks initial save creation only.
It cannot detect a later black screen or establish which overlays ran.

The separate [title screen check](formats/multicell.md#title-pixels-in-melonds)
compares the lower-screen menu and [three moving bikes](formats/multicell.md#moving-bikes-in-melonds)
after the intro. Run it on Windows with
Pillow and Unicorn in the same environment as the transition tests.

```powershell
python tools/check_melonds_title.py C:\tools\melonDS.exe build/eur/shift-ov031/yugioh2011_eur.nds build/eur/shift-handoff/yugioh2011_eur.nds build/eur/shift/yugioh2011_eur.nds
```

Open `build/eur/shift/yugioh2011_eur.nds` in melonDS with a fresh test save.
Wait for the title screen, select **New Game** and check for the country flags.
This is a manual check. A previous link played the intro and then stayed black
on that transition. The corrected fixture reached the flag selector in melonDS
1.1 on Windows.

A second test compiled temporary copies of the two code units above. Each gained
a function, a 19-word constant array, an initialized word and a 13-word zeroed
array. The mod layout placed all eight symbols in the intended modules. Main BSS
ended at 0x021417e0 and overlay 1 BSS at 0x0214ca20. The ROM reached the flag
selector and displayed the region list after selecting Spain.

These checks cover specific layouts and one startup path. Full duels, networking,
existing saves, hardware and independent growth of every overlay remain untested.
The alias and transition links still need in-game testing. An unrecorded
pointer outside the independently checked sites can survive the static test.
Monitor available RAM and branch ranges as code grows.
