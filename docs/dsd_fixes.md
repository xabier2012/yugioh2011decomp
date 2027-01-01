# Fixes to the dsd analysis

`config/eur/` was generated once by `dsd init` (v0.12.1) and is edited by hand from then on.
This file records every change that was needed to get a byte-identical rebuild, and why, so
that it can be redone if the configuration is ever regenerated.

## Generation

```sh
dsd rom extract --rom orig/baserom_eur.nds --output-path extract/eur
dsd init --rom-config extract/eur/config.yaml --output-path config/eur --build-path build/eur \
    --allow-unknown-function-calls
```

Without `--allow-unknown-function-calls`, init stops at the first call to an address that its
function analysis did not find:

```text
Local function call from 0x020128ec in ARM9 main to 0x02012a04 leads to no function
```

With the flag it inserts a placeholder symbol (`func_XXXXXXXX_unk`, size 0) for each such
target instead. There are 9; all were checked by hand:

| Module | Placeholder | Called from | Status |
| --- | --- | --- | --- |
| main | `func_02012a05_unk` (Thumb) | 0x020128ec | fixed (3) |
| main | `func_0206b015_unk` (Thumb) | 0x0206b4aa | fixed (3) |
| main | `func_0207b745_unk` (Thumb) | 0x0207b7ac | fixed (3) |
| main | `func_020321d8_unk` (ARM) | 0x020330c0 | cannot be fixed with dsd 0.12.1 (5) |
| main | `func_02035d38_unk` (ARM) | 0x02031f94 | cannot be fixed with dsd 0.12.1 (5) |
| main | `func_0209b251_unk` (Thumb) | 0x0209afdc | cannot be fixed with dsd 0.12.1 (5) |
| ov003 | `func_ov003_021b44c1_unk` (Thumb) | 0x02196b4e | open (5) |
| ov005 | `func_ov005_022e1de1_unk` (Thumb) | 0x022eec10 | open (5) |
| ov005 | `func_ov005_0236c609_unk` (Thumb) | 0x022daea4 | open (5) |

A placeholder only affects names: its bytes are still delinked with the rest of the section,
and the SHA-1 passes with them in place.

## Manual fixes

### 1. Overlay 5: one function split in two (verified)

`func_ov005_022f47c0` (0x115c bytes) and `func_ov005_022f591c` (0x37c bytes) are one function.
dsd split it at a `bl` that the compiler uses as a long jump inside a big Thumb function (a
Thumb `b` only reaches ±2 KB), and then could not delink it:

```text
Imported symbol .L_022f55e4 at 0x022f55e4 in overlay 5 is local, it cannot be used in
relocation from 0x022f5b82 in overlay 5
```

0x022f5b82 is a plain `b 0x022f55e4` from the second part back into the first, which a real
function boundary would not allow. Fix:

```sh
python tools/dsd_fix.py merge-function ov005 0x022f47c0 0x022f5c98
```

This makes `func_ov005_022f47c0` 0x14d8 bytes long, removes the second symbol and drops the 45
relocations that became internal to the merged function.

### 2. Overlays 5 and 41: shared label made local (verified)

Overlays 5 and 41 both load at 0x022c5900. Each has a label `.L_022c735c` that dsd exported as
a global symbol, so the link failed with `Multiply-defined: ".L_022c735c"`. In both overlays
the only reference is a `bl` long jump from inside the same function
(`func_ov005_022c66d8` and `func_ov041_022c69e0`), so the label is marked `local` in both
`symbols.txt` files.

### 3. ARM9 main: three Thumb entry points (verified)

0x02012a04, 0x0206b014 and 0x0207b744 are each the start of a Thumb function whose first
instructions end in a `b` forward to a loop (0x02012a04 is a leaf: `movs r3, #0; b ...`). dsd
decoded the entry as ARM, found a function only at the loop 4 bytes in, and left the real entry
as a placeholder:

```sh
python tools/dsd_fix.py merge-function main 0x02012a04 0x02012a50   # absorbs func_02012a08
python tools/dsd_fix.py merge-function main 0x0206b014 0x0206b086   # absorbs func_0206b018
python tools/dsd_fix.py merge-function main 0x0207b744 0x0207b760   # absorbs func_0207b748
```

(`merge-function` takes the end address, exclusive, including the literal pool.)

### 4. Symbols that compiled code needs (verified)

The compiler calls its signed division helper by name (`_s32_div_f`, quotient in r0,
remainder in r1). `Pac_HashDir` (0x02024318) uses `%`, so once it was built from C the link
needed the symbol: `func_020989a4` (ARM, 0x20c bytes) was renamed to `_s32_div_f` in
`symbols.txt`.
The unsigned divisions by 60 in the profile and event code likewise call `_u32_div_f`.
Its ARM entry was `func_02098bb0` in the initial symbol map. Both helpers stay delinked.
The compiler also calls `__clear` (formerly `func_0209a080`) to initialize the two
`BOOL` values in `Save_Load` at 0x0202d84a. This Thumb helper checks the destination
and length and clears one byte per iteration.

The [64-bit operations](arm9_main.md#64-bit-integer-arithmetic) use
[the names emitted by mwcc](toolchain.md#integer-runtime-symbols).
The two inner entries stay ARM labels so the shared code remains in
the original objects. No function boundary or relocation changed.
For a map that still uses the original names, the input to
`python tools/rename_symbol.py -n --map ../runtime.txt` is below.
Remove `-n` after checking the five changes.

```text
func_0209877c _ll_mod
.L_0209878c _ll_sdiv
func_0209893c _ll_udiv
.L_02098948 _ull_mod
func_02098984 _ull_mul
```

The [race gauge](../src/ov029/race_gauge.c) emits 20 calls to four
[single precision helpers](arm9_main.md). The original branch targets
match the compiler references after these renames. The routines remain
in their original runtime objects.

```text
func_020986ec _fflt
func_02098d94 _ffix
func_020992b4 _fadd
func_020994e4 _fsub
```

The two function-local buffers of `src/main/deck_list.c` were renamed from
`data_021110f4` and `data_02111114` to the compiler's names (`_ZZ20DeckList_GetFilePathiE4path`,
`_ZZ13func_020181f8iE4name`) and marked `local`; see CONTRIBUTING.md, "Data owned by a
unit".

### 5. Analysis problems left in place

`dsd delink` re-analyses every function and rejects two kinds of code, so these stay as dsd
generated them:

- **Inline jump tables (ARM).** `func_020321d8_unk` really runs from 0x020321d8 to 0x02032720;
  dsd split it into `func_020321f4`, `func_0203220c`, `func_020322c4` (4 bytes each) and
  `func_02032358`. `func_02035d38_unk` runs to 0x02035fc0 and swallowed `func_02035d7c`. Both
  dispatch a `switch` with `add r0, pc, r0, lsl #2; ldr r0, [r0, #4]; add pc, pc, r0`
  followed by a table of relative offsets. Merged, delink fails with
  `function func_020321d8 could not be analyzed: IllegalIns 0x0203233c`.
- **No epilogue (Thumb).** `func_0209b251_unk` is 0x36 bytes, calls 0x0209acdc and never
  returns (likely part of the C++ exception runtime). Merged, delink fails on the padding
  after it (`Thumb no-op 0000 at 0x0209b286`).
- **Large gaps in overlays 3 and 5 (open).** Merging fails each time:
  - `func_ov003_021b44c1_unk`: one function up to 0x021b7a1c (0x355c bytes)?
    Error: `0000 at 0x021b5e16`.
  - `func_ov005_022e1de1_unk`: up to 0x022e355c.
    Error: `BL/BLX not combined at 0x022e30ce`.
  - `func_ov005_0236c609_unk`: the region 0x0236c590-0x0236d038 holds two functions.
    Error: `0000 at 0x0236cf5e`.

  These need a closer look (or a newer dsd) before their code can be decompiled.
- **Possible mis-splits in overlay 6 (open).** Three `arm_branch` relocations (from 0x02195954,
  0x02199d6c and 0x021a3ab4) are plain `b` instructions that cross a function boundary. They
  may be tail calls or functions split in two like fix 1.

### 6. Struct fields with their own symbol, folded back into the struct (verified)

When code loads the address of a field of a global struct from a literal pool, dsd sees a
pointer into the middle of the struct and gives that address its own `data_` symbol. CodeWarrior
does this in two cases:

- a field reached with an index (`gState.vars[i]`): `&gState.vars` becomes one pool constant;
- an offset too large for the instruction: it splits `base + off` into a pool constant
  `base + (off & ~0x7F)` and an immediate. `data_0211f5e4` is `sScriptState + 0x1080`, used
  for `objCount` at +0x10B0 as `ldr rX, =0x0211f5e4` followed by `[rX, #0x30]`. Likewise
  `data_021219a4` is `sScriptState + 0x3440`, used for the request queue's tail and head
  (+0x3474, +0x3476) as `[rX, #0x34]` and `[rX, #0x36]`.

Kept as symbols, these force the C to name a "variable" that does not exist. Each one was
removed from `symbols.txt` and its relocations rewritten as `to:<struct> add:<offset>`, which
dsd supports. The commands are recorded with the names the symbols had when they were run,
which are the ones a fresh `dsd init` gives them. Three of the structs have a name now:
`data_0211e564` is `sScriptState`, `data_0211a79c` is `sScriptSystem` and `data_020b878c` is
`gDuelSetup`; of the fields in the comments, `unk_18` is now `initArgs`, `unk_3478` is
`cameraRotation`, `unk_0FC` is `names` and `unk_1E8` is `deckNames`.

```sh
python tools/dsd_fix.py fold-symbol main data_0211e56c data_0211e564   # vars, +0x8, 4 relocs
python tools/dsd_fix.py fold-symbol main data_0211e5ac data_0211e564   # slots, +0x48, 3 relocs
python tools/dsd_fix.py fold-symbol main data_0211f618 data_0211e564   # +0x10B4, 2 relocs
python tools/dsd_fix.py fold-symbol main data_0211a7a8 data_0211a79c   # unk_0C, +0xC, 2 relocs
python tools/dsd_fix.py fold-symbol main data_0211a7b4 data_0211a79c   # unk_18, +0x18, 1 reloc
python tools/dsd_fix.py fold-symbol main data_0211a7d0 data_0211a79c   # elems, +0x34, 2 relocs
python tools/dsd_fix.py fold-symbol main data_021219a4 data_0211e564   # +0x3440, 3 relocs
python tools/dsd_fix.py fold-symbol main data_021219dc data_0211e564   # unk_3478, +0x3478, 2 relocs
python tools/dsd_fix.py fold-symbol main data_020b88be data_020b8888   # row + 0x36, 1 reloc
python tools/dsd_fix.py fold-symbol main data_020b88bf data_020b8888   # row + 0x37, 1 reloc
python tools/dsd_fix.py fold-symbol main data_020b88c0 data_020b8888   # row + 0x38, 1 reloc
python tools/dsd_fix.py fold-symbol main data_020b8988 data_020b8974   # row + 0x14, 1 reloc
python tools/dsd_fix.py fold-symbol main data_020b880c data_020b878c   # +0x80, 21 relocs
python tools/dsd_fix.py fold-symbol main data_020b8884 data_020b878c   # unk_0F8, +0xF8, 15 relocs
python tools/dsd_fix.py fold-symbol main data_020b8888 data_020b878c   # unk_0FC, +0xFC, 19 relocs
python tools/dsd_fix.py fold-symbol main data_020b8970 data_020b878c   # unk_1E4, +0x1E4, 7 relocs
python tools/dsd_fix.py fold-symbol main data_020b8974 data_020b878c   # unk_1E8, +0x1E8, 14 relocs
python tools/dsd_fix.py fold-symbol main data_020b8a5c data_020b878c   # unk_2D0, +0x2D0, 4 relocs
python tools/dsd_fix.py fold-symbol main data_020b8a60 data_020b878c   # unk_2D4, +0x2D4, 5 relocs
python tools/dsd_fix.py fold-symbol main data_020b8b8c data_020b878c   # +0x400, 8 relocs
python tools/dsd_fix.py fold-symbol main data_020b8bcc data_020b878c   # +0x440, 4 relocs
python tools/dsd_fix.py fold-symbol main data_020b8c0c data_020b878c   # +0x480, 10 relocs
python tools/dsd_fix.py fold-symbol main data_020b8c18 data_020b878c   # decks, +0x48C, 12 relocs
python tools/dsd_fix.py fold-symbol main data_020b8f0c data_020b878c   # +0x780, 14 relocs
python tools/dsd_fix.py fold-symbol main data_02121a24 data_02121a1c   # tex, +0x8, 1 reloc
python tools/dsd_fix.py fold-symbol main data_0209c206 sArtworks       # record + 2, 1 reloc
```

The four `row +` folds are the same case with an array of rows: `data_020b8888` and
`data_020b8974` are tables of 0x3A-byte rows, and a byte at a fixed offset of row `i`
(`table[i][0x36]`) is reached as `(table + 0x36) + i * 0x3A`, with `table + 0x36` in the
literal pool.

`sArtworks` (0x0209c204, `src/main/card_lists.c`) is that case too, in `.rodata`: an array of
4-byte records whose second field `Card_GetArtwork` reads as `(sArtworks + 2) + i * 4`.

The last twelve are one struct, `gDuelSetup` at 0x020b878c (`DuelSetup`,
`include/variables.h`, at least 0x7E8 bytes) that dsd had cut into pieces; the two tables
above are fields of it, so their relocations end as `to:0x020b878c add:0x132` and so on. Both
cases appear: the per-slot deck tables are fields reached with an index, and the rest are
split offsets, +0x80, +0x400, +0x480 and +0x780 for words (an immediate reaches 0x7C) and
+0x440 for a byte at +0x458 (an immediate reaches 0x1F). That it is one struct is verified:

- compiled from the single struct definition, the 15 functions of `src/main/deck.c`
  and `src/main/duel_setup.c` match, and each of their 34 pool constants for it (the
  address of `gDuelSetup` plus the addend the compiler chose) equals the word in the ROM;
- no relocation points to the 0x8C bytes before `gDuelSetup`, so it does not start earlier.

The twelve commands rewrite 133 relocations, in main and in overlays 3, 6, 7, 8, 23 and 42.
The [save notices](code_progress.md#save-and-wi-fi-notices) identify another four references.

```sh
python tools/dsd_fix.py fold-symbol main data_020b87cc gDuelSetup
```

The literals at 0x02014FCC, 0x02014FEC, 0x0201DD50 and 0x0201DDE0
now point to `gDuelSetup + 0x40`. At 0x02014EFC, `Buttons_Update`
copies the held mask at +0x12 relative to that literal to +0x10,
updates the mask and stores new presses at +0x14. The other route to
the held mask uses `gGameState + 0xB52`, the same address as
`gDuelSetup + 0x52`. The two notice loops check bit 0 of the new
presses at +0x54, as does [overlay 2](../src/ov002/startup.c).
Leave the remaining interior symbols such as `data_020b881c` in
place until their callers establish the field offsets.

`data_0211f5e4` (+0x1080, 2 relocations from 0x02024e74 and 0x02024f10) was folded by hand
before the subcommand existed, with the same result. Removing a symbol without rewriting its
relocations makes `dsd delink` fail with `No symbol found for relocation from ... Perhaps you
want ... to:X add:Y`. `fold-symbol` checks that both names are data symbols of the module
and that the field lies after the struct; `python tools/dsd_fix.py -n fold-symbol ...` shows
the changes without writing them.

Overlay 2 accesses the profile flags through `gGameState.duelSetup`.
The ARM compiler splits the word offset +0x12B0 as +0x1000 and +0x2B0,
and the halfword offset +0x12AA as +0x1200 and +0xAA. The startup object
also addresses the logo sequence as `gStartupLogos + 4`. Its three
corresponding ELF addends match after these folds.

```sh
python tools/dsd_fix.py fold-symbol main data_020b8c8c gGameState
python tools/dsd_fix.py fold-symbol main data_020b8e8c gGameState
python tools/dsd_fix.py fold-symbol ov002 data_ov002_02152484 data_ov002_02152480
```

The last command precedes renaming the base to `gStartupLogos`.

The limit list cache is cleared as one 0x284-byte block. Its final four bytes hold two
halfword keys. The save system indexes two 0x18-byte sets of backup addresses and six
0x10-byte list descriptors. The overlay session is cleared as one 0x44-byte object.
The profile has a known base at 0x0212406c and spans 0x3338 bytes. The event history,
stamp and flag accesses use interior pointers to that buffer. One reference to
+0x3300 comes from overlay 6. The version, game id and genre path at 0x020abd4c,
0x020abd54 and 0x020abd5c form `sSaveStrings`. Five pointers in the save unit
address these strings, two of which advance as the signature is written.

```sh
python tools/dsd_fix.py fold-symbol main data_02122114 data_02121e94
python tools/dsd_fix.py fold-symbol main data_020abd24 data_020abd1c
python tools/dsd_fix.py fold-symbol main data_020abd28 data_020abd1c
python tools/dsd_fix.py fold-symbol main data_020abd2c data_020abd1c
python tools/dsd_fix.py fold-symbol main data_020abd30 data_020abd1c
python tools/dsd_fix.py fold-symbol main data_020abd84 data_020abd80
python tools/dsd_fix.py fold-symbol main data_020abd88 data_020abd80
python tools/dsd_fix.py fold-symbol main data_020abd8c data_020abd80
python tools/dsd_fix.py fold-symbol main data_021273a8 data_021273a4
python tools/dsd_fix.py fold-symbol main data_02126a0c data_0212406c
python tools/dsd_fix.py fold-symbol main data_02126a2c data_0212406c
python tools/dsd_fix.py fold-symbol main data_02126b2c data_0212406c
python tools/dsd_fix.py fold-symbol main data_02126b4c data_0212406c
python tools/dsd_fix.py fold-symbol main data_02126b8c data_0212406c
python tools/dsd_fix.py fold-symbol main data_021271ec data_0212406c
python tools/dsd_fix.py fold-symbol main data_0212720c data_0212406c
python tools/dsd_fix.py fold-symbol main data_0212724c data_0212406c
python tools/dsd_fix.py fold-symbol main data_020abd54 data_020abd4c
python tools/dsd_fix.py fold-symbol main data_020abd5c data_020abd4c
python tools/dsd_fix.py fold-symbol main data_0212408c data_0212406c
python tools/dsd_fix.py fold-symbol main data_021240ac data_0212406c
python tools/dsd_fix.py fold-symbol main data_021240c8 data_0212406c
python tools/dsd_fix.py fold-symbol main data_021240cc data_0212406c
python tools/dsd_fix.py fold-symbol main data_021240ec data_0212406c
python tools/dsd_fix.py fold-symbol main data_0212412c data_0212406c
python tools/dsd_fix.py fold-symbol main data_021242ec data_0212406c
python tools/dsd_fix.py fold-symbol main data_0212432c data_0212406c
python tools/dsd_fix.py fold-symbol main data_0212488c data_0212406c
python tools/dsd_fix.py fold-symbol main data_0212676c data_0212406c
python tools/dsd_fix.py fold-symbol main data_02126c6c data_0212406c
python tools/dsd_fix.py fold-symbol main data_02126c8c data_0212406c
python tools/dsd_fix.py fold-symbol main data_0212736c data_0212406c
python tools/dsd_fix.py fold-symbol main data_0212738c data_0212406c
python tools/dsd_fix.py fold-symbol main data_021263ec data_0212406c
python tools/dsd_fix.py fold-symbol main data_0212646c data_0212406c
```

The 51 display transfer records begin at 0x020B916C. The clear at
0x02015360 spans 0x72C bytes. Search and dispatch use the same records
through `gGameState + 0x14E0`. Fold the seven field labels before renaming
the base to `gDisplayTransfers` (25 relocations). Keep 0x020B988C separate
as an address anchor. It falls inside slot 50 but the save code also uses
it to reach a word beyond the queue at +0x6C.

```sh
python tools/dsd_fix.py fold-symbol main data_020b9170 data_020b916c
python tools/dsd_fix.py fold-symbol main data_020b9174 data_020b916c
python tools/dsd_fix.py fold-symbol main data_020b9178 data_020b916c
python tools/dsd_fix.py fold-symbol main data_020b917c data_020b916c
python tools/dsd_fix.py fold-symbol main data_020b9180 data_020b916c
python tools/dsd_fix.py fold-symbol main data_020b9184 data_020b916c
python tools/dsd_fix.py fold-symbol main data_020b9188 data_020b916c
```

The six literals at 0x020160C0–0x020160D4 select 20-byte rows of
`sVBlankPalettes` in descending order. Fold the five interior labels
into the first row before giving the table its local name. The resulting
addends are 0x64, 0x50, 0x3C, 0x28, 0x14 and zero.

```sh
python tools/dsd_fix.py fold-symbol main data_020a9c94 data_020a9c30
python tools/dsd_fix.py fold-symbol main data_020a9c80 data_020a9c30
python tools/dsd_fix.py fold-symbol main data_020a9c6c data_020a9c30
python tools/dsd_fix.py fold-symbol main data_020a9c58 data_020a9c30
python tools/dsd_fix.py fold-symbol main data_020a9c44 data_020a9c30
```

The frame poll passes two adjacent words to `Display_RunNextTransfer`.
The lid handler uses the next two words and startup writes the fifth.
Fold the texture count at 0x020B6A78 into the base before renaming it
to `gFrameState`. The literal at 0x020162DC now has addend 4. The
separate word at 0x020B6A88 has callers in overlays 3 and 7.

```sh
python tools/dsd_fix.py fold-symbol main data_020b6a78 data_020b6a74
python tools/rename_symbol.py data_020b6a74 gFrameState
```

The [frame loop](shift.md#main-loop) extends the same unit through
0x02016444. Both references at 0x02016378 and 0x0201642C already
target `gDuelSetup + 0x780`. Keep that addend when extending the C
structure to cover the request word at +0x7E4.

```sh
python tools/rename_symbol.py func_020162e4 Game_RunFrame
python tools/rename_symbol.py func_02016394 Game_MainLoop
```

The two heap handle literals address fields of `gOverlayState`.
The allocator selects their addresses and loads the handle after
disabling interrupts. The field offsets match the direct accesses
in the group visitor and the secondary heap range check. The folds
preserve five references to the primary field and four to the secondary.

```sh
python tools/dsd_fix.py fold-symbol main data_020b999c gOverlayState
python tools/dsd_fix.py fold-symbol main data_020b99c0 gOverlayState
```

The 50 overlay request entries have an eight-byte stride. The load
at 0x02016740 addresses the DMA field of the first entry. The next
literal addresses its ID. The C table owns all 400 bytes. The buffer
at 0x020B99C4 is local to the same unit and occupies 0x2000 BSS bytes.

```sh
python tools/dsd_fix.py fold-symbol main data_020a9cfc data_020a9cf8
```

The localized path helper uses 0x020A9CCC for the marker pointer and
the English fallback at +0x10. The indexed lookup at 0x020168E4 uses
the same settings object plus 12 bytes. Fold the array before naming
the base `gFileSettings`. Its ten data relocations precede the overlay
table in link order.

```sh
python tools/dsd_fix.py fold-symbol main data_020a9cd8 data_020a9ccc
```

The [Duel Runner equipment reader](formats/race.md#change-life-by-equipment) copies
ten bytes from `gSaveProfile + 0x2E`. Overlay 30 uses the same address
at 0x0215D978. In overlay 28 the literals at 0x02153EB8–0x02153ED8
address fields of frame zero. The reader adds the frame ID times 0x50
to each. Fold the fields before renaming the array to `gDuelRunnerFrames`.

```sh
python tools/dsd_fix.py fold-symbol ov028 data_ov028_02159c6c data_ov028_02159c40
python tools/dsd_fix.py fold-symbol ov028 data_ov028_02159c70 data_ov028_02159c40
python tools/dsd_fix.py fold-symbol ov028 data_ov028_02159c74 data_ov028_02159c40
python tools/dsd_fix.py fold-symbol ov028 data_ov028_02159c78 data_ov028_02159c40
python tools/dsd_fix.py fold-symbol ov028 data_ov028_02159c7c data_ov028_02159c40
python tools/dsd_fix.py fold-symbol ov028 data_ov028_02159c80 data_ov028_02159c40
python tools/dsd_fix.py fold-symbol ov028 data_ov028_02159c84 data_ov028_02159c40
python tools/dsd_fix.py fold-symbol ov028 data_ov028_02159c88 data_ov028_02159c40
python tools/dsd_fix.py fold-symbol ov028 data_ov028_02159c8c data_ov028_02159c40
python tools/dsd_fix.py fold-symbol main data_0212409a gSaveProfile
python tools/rename_symbol.py data_ov028_02159c40 gDuelRunnerFrames
```

The [engine and controller tables](formats/race.md#change-launch-acceleration)
already have separate base symbols. The two literals at 0x0215398C and
0x02153994 point at these bases. Keep the copies at 0x0215A24C and
0x0215A3CC separate for the part queries.

```sh
python tools/rename_symbol.py data_ov028_02158874 gDuelRunnerEngines --also tools/check_race_steering.py
python tools/rename_symbol.py data_ov028_02158c4c gDuelRunnerControllers --also tools/check_race_steering.py
```

The [booster records and duration table](formats/race.md#change-manual-boost)
use the existing base relocations at 0x021539B0 and 0x02170A90.

```sh
python tools/rename_symbol.py data_ov028_02158eac gDuelRunnerBoosters
python tools/rename_symbol.py data_ov029_0217ab64 gRaceBoostDurations
```

The [slot 6 table](formats/race.md#change-quick-chip-i) uses
the existing relocation at 0x021539B8. The equipment calculation
indexes 16 records of 0x40 bytes before the frame table.

```sh
python tools/rename_symbol.py data_ov028_02159840 gDuelRunnerChips
```

The [contact costs and intervals](formats/race.md#change-contact-costs)
use existing pointers at 0x021629A0, 0x021629A4 and 0x02171D30.
Each loop tests six bits and reads one word per slot.

```sh
python tools/rename_symbol.py data_ov029_0217772c gRaceContactRepeatCosts
python tools/rename_symbol.py data_ov029_02177744 gRaceContactIntervals
python tools/rename_symbol.py data_ov029_021778f0 gRaceContactEntryCosts
```

The [type 3 handler](formats/race.md#change-the-two-type-3-impact-zones)
extends the contact unit by 532 bytes. The dispatcher calls it at
0x021775DC. Its last two words hold speed factors 0xB33 and 0xD9A.

```sh
python tools/rename_symbol.py func_ov029_02176270 Race_CheckType3Contact
```

The [type 4 to 6 handlers](formats/race.md#disable-only-the-type-4-slowdown)
use the existing call relocations from the dispatcher. The last
literal at 0x0217660C belongs to the type 6 handler.

```sh
python tools/rename_symbol.py func_ov029_02176484 Race_CheckType4Contact --also tools/check_race_edge.py
python tools/rename_symbol.py func_ov029_02176534 Race_CheckType5Contact
python tools/rename_symbol.py func_ov029_021765a0 Race_CheckType6Contact
```

The [type 7 and 8 handlers](formats/race.md#change-type-8-damage-and-duration)
use the existing call relocations. The word at 0x02176828 holds
the type 8 speed factor, 0x333.

```sh
python tools/rename_symbol.py func_ov029_02176610 Race_CheckType7Contact
python tools/rename_symbol.py func_ov029_021766b0 Race_CheckType8Contact
```

The type 9 handler and road dispatcher load the same
[Turbo Jet table](formats/race.md#change-turbo-jet-duration) through
the relocations at 0x02176904 and 0x021776FC.

```sh
python tools/rename_symbol.py data_ov029_0217d578 gRaceTurboJetBonus
python tools/rename_symbol.py func_ov029_0217682c Race_CheckType9Contact
python tools/rename_symbol.py func_ov029_02176908 Race_CheckType10Contact
```

Keep the three [steering tables](formats/race.md#change-steering-by-course)
in overlay 29 separate. Each contains seven Q12 values. The return
and step tables have identical contents, so compare symbol addresses
as well as section bytes. With file IPA, defining the step table first
puts the return table at 0x0217AB9C and the step table at 0x0217ABB8.
The loads at 0x02170ABC, 0x02170AC0 and 0x02170AC4 refer to step,
return and limit respectively. No relocation changes are needed.

```sh
python tools/rename_symbol.py data_ov029_0217ab9c gRaceSteeringReturnFactors
python tools/rename_symbol.py data_ov029_0217abb8 gRaceSteeringStepFactors
python tools/rename_symbol.py data_ov029_0217abd4 gRaceSteeringLimitFactors
```

The four loads at 0x02170AA0 through 0x02170AAC select columns of
one [speed factor table](formats/race.md#change-throttle-and-early-acceleration) in overlay 29.
The row index advances each pointer by 16 bytes. Fold the three
interior labels before renaming the base. Keep addends 4, 8 and 12.

```sh
python tools/dsd_fix.py fold-symbol ov029 data_ov029_0217ac34 data_ov029_0217ac30
python tools/dsd_fix.py fold-symbol ov029 data_ov029_0217ac38 data_ov029_0217ac30
python tools/dsd_fix.py fold-symbol ov029 data_ov029_0217ac3c data_ov029_0217ac30
python tools/rename_symbol.py data_ov029_0217ac30 gRaceSpeedFactors
python tools/rename_symbol.py func_ov029_0217327c Race_UpdateOpponentKeys
python tools/rename_symbol.py func_ov029_021732a8 Race_ReadOpponentKeys
python tools/rename_symbol.py func_ov029_021732e8 Race_ReadPlayerKeys
```

The [race defaults](code_progress.md#race-defaults) at 0x02179388
are a shared base in overlay 29. The 20-byte unit has an absolute
pointer to `data_ov029_021798a0` at offset zero. Keep the following
tables at +0x14 and +0x154 even when the overlay moves.

```sh
python tools/rename_symbol.py data_ov029_02179388 gRaceDefaults
```

The [road effect table](formats/race.md#road-effects-and-driver-routes)
covers 0x0217879C–0x021792DC in overlay 29. Keep its 15 pointer
relocations to the road descriptors in BSS. Each descriptor starts at
0x0217DEEC plus the zero-based road number times 0x6C. The table base
has one load at 0x0215D180. Use the following pairs with
`python tools/rename_symbol.py --map`.

```text
data_ov029_0217879c gRaceRoadEffects
data_ov029_0217dfc4 gRaceRoad02
data_ov029_0217e030 gRaceRoad03
data_ov029_0217e09c gRaceRoad04
data_ov029_0217e108 gRaceRoad05
data_ov029_0217e24c gRaceRoad08
data_ov029_0217e2b8 gRaceRoad09
data_ov029_0217e324 gRaceRoad10
data_ov029_0217e3fc gRaceRoad12
data_ov029_0217e5ac gRaceRoad16
data_ov029_0217e618 gRaceRoad17
```

### 7. Long-jump `bl` relocations inside one function (verified)

A Thumb `bl` that the compiler uses as a long jump inside a big function (fix 1) gets a
`kind:thumb_call` relocation from dsd even when dsd did not split the function. The original
object then calls a local label where the compiled object has a plain branch, and objdiff
counts each one as a mismatch (`ScriptObj3d_Run` stayed at 99.9 % with identical code).
`merge-function` over the function's own range keeps the symbol as it is and drops those
internal relocations:

```sh
python tools/dsd_fix.py merge-function main 0x02026b40 0x0202771c   # 20 relocs dropped
python tools/dsd_fix.py merge-function main 0x02002478 0x02002f1c   # 1 reloc dropped
python tools/dsd_fix.py merge-function main 0x02003fc0 0x0200496c   # 3 relocs dropped
python tools/dsd_fix.py merge-function main 0x0200496c 0x02005318   # 3 relocs dropped
python tools/dsd_fix.py merge-function main 0x02005318 0x02005cc4   # 3 relocs dropped
python tools/dsd_fix.py merge-function main 0x02006274 0x02006e44   # 9 relocs dropped
```

In `Font_GetFWGlyph`, the jump at 0x020024A0 reaches the non-Korean
wide lookup at 0x02002DC4 in the same function. The compiled object
encodes that displacement directly. The call at 0x02002490 still
relocates to `Font_GetFWLatinGlyph`.

In each [LCFont reader](formats/lcfont.md#drawing-into-tiles), the
Thumb BL instructions at +0x9E, +0xAA and +0xB4 jump to the return
at +0x974, the glyph pointer addition at +0x942 and the non-Korean
lookup at +0x8C0. All nine displacements match before linking.
Keep each reader's six address literals and the calls to
`Font_ShiftKoreanGlyph` and the selected blitter.

In [TextPage_Render](arm9_main.md#text-layout-and-wrapping), seven
branches target the loop test at 0x02006E0A. The one at 0x020063E4
goes to the exit at 0x02006E16. The back edge at 0x02006E12 goes
to 0x02006328. All nine four-byte displacements match the compiled
object before linking. Its 16 external calls and six address literals
retain their relocations. The [shift checks](shift.md#repeat-the-relocation-test)
now cover 161,234 relocations per layout.

Other functions in main with internal call relocations include
`CardInfo_DrawPanel` (1),
`func_020614bc` (3), `func_02063714` (18). Apply the same command when one of them is
decompiled.

### 8. Local tables and pooled save variables (verified)

The 148 tables at 0x0209ba10-0x0209d298 belong to `card_lists.c` and
`card_archetype.c`. Mark their symbols `local`. The twelve halfwords starting at
0x0209bacc have no relocation to their start. Give them a separate local symbol
`sUnusedCids` after the six Guardian pairs. The two-byte gaps between some tables
are [section alignment](toolchain.md#data-verified-with-dsi12p1-and-the-flags-above).
The card database buffers, including `sLimitCache` at 0x02121e94, are local too.

The save unit pools 33 globals in `.bss` from 0x02122920 to 0x02122984 and eight
initialized scalars in `.data` from 0x020abcb8 to 0x020abcd8. Use the individual
symbols and offsets of the compiled object. `gSaveDirectoryGeneration` at
0x02122940 needs `kind:bss(size=0x2)`. The halfword loads and stores in
`Save_WriteDirectory` (0x0202bc74) agree with that size. The next word starts
at 0x02122944, so inferring the size from the next symbol incorrectly counts
two alignment bytes as part of the variable.

### 9. References exposed by the shift test

The BYYP relocation audit added 24,645 entries, changed 783 and removed 19.
The per-module files in `config/eur/arm9/` contain the exact sites. To verify
the corrections, run `ninja sha1 check dis report` and then
[`ninja shift`](shift.md). A matching link alone cannot distinguish owners
that originally shared an address.

**Arena boundary (verified).** Case 0 of 0x02051e50 returns the literal at
0x02051ed8. Its value, 0x0239a120, is the maximum of the overlay ends
(base + code + BSS). Use `kind:link_time_const(__CODE_HI)`. The dsd 0.12.1
LCF defines that name using `ADDR(SPACE)` before section placement. With this
linker the map and the literal both read zero. `tools/link_layout.py` instead
defines the symbol at the location counter of an empty final section in the
existing `SPACE` region. The shifted map and literal agree with the maximum
computed independently from the packaged overlay table.

**Duel code and tables (verified addresses, partial function boundaries).**
The gaps between functions in overlays 3 and 5 include live Thumb code.
For example, the word at 0x0224a114 disassembles as `movs r0, #2` and
`bx lr`. Tables repeatedly store 0x0224a115. Look for word-aligned Thumb
entry points with bit 0 set in the two read-only ranges and in literal
pools reached by Thumb PC-relative loads. Use the actual target symbol,
preserving bit 0. For cross-module calls, decode both halfwords of BL or
BLX and check the destination against the other module's instruction mode.
Overlay 5 also loads the BSS of overlay 3, including 0x0229ac94. Calls
between these overlays previously included 91 entries marked `module:none`.

The new entries in overlay 3 include 15,914 loads and 1,170 calls. Overlay 5
gained 4,775 loads and 2,725 calls. Most new Thumb symbols use dsd's
`size=0x0,unknown` convention until their ends are known. This changes
objdiff's inferred totals. At 0x0233bf90 and 0x023832b4 the full functions
include their trailing ARM pointer literals. Marking those boundaries and
the Thumb starts at 0x0233bb24, 0x02343690, 0x023580f8, 0x0235f430 and
0x023609cc preserved the BLX encodings and eliminated a 12-byte linker
veneer at the end of overlay 5.

**Overlapping overlays (inferred from callers, startup tested).** The
transition routine at 0x02016cf4 stores two [load indices](code_progress.md#transition-callers)
and a callback. Check r0 and r1 alongside the pointer in r2, or the three-word
records at 0x021506ac in overlay 43. For example, the new-game path in
overlay 2 passes 28 and 31 with 0x0217d094. The callback belongs to overlay
31. The indirect branch through the pool at 0x0216d988 in that overlay
targets 0x02151434 in overlay 28. Other calls to the same entry agree.
The globals at 0x0214c22c, 0x0214c29c and 0x0214c2c8 belong to overlay 1,
as shown by its clearing functions and static initializer. The first
two have matching C callers in that module. For the SDK calls to 0x022d5b88,
the string argument, default value and adjacent calls into overlay 41
identify its string lookup routine. The function at that address in
overlay 5 takes different arguments. The final 37 multi-owner references
are covered in [section 10](#10-overlays-47-and-49).

**Numeric data mistaken for pointers.** Drop the five relocations at
0x0209e408–0x0209e418 and the six at 0x020a06b8–0x020a06cc. The surrounding
pairs of signed halfwords form continuous trigonometric tables. At
0x020a3a10 the same field of successive 0x24-byte records holds values
such as 0x00800000, 0x01200000 and 0x02200000. At 0x0206a1a4 the caller
subtracts a hash constant. At 0x027e0068 the two consecutive halfwords
0x01ee and 0x0220 lie between 0x01c1 and 0x0256. In overlay 3, 0x0226c410
and 0x0226c620 are byte sequences, 0x0226edac is a packed record and
0x02273124 and 0x022736dc are flags next to handler pointers.

### 10. Overlays 47 and 49

Both modules start at 0x022DC640. Their consumers distinguish 37
`kind:load` entries previously marked `module:overlays(47,49)`.
The following changes use original BYYP addresses in `relocs.txt`.

* **Overlay 47** owns the twelve loads in each of main, overlay 3
  and overlay 31. Four per module point to the same entry points as
  direct calls to 0x022DD760, 0x022DD79C, 0x022DD7D8 and 0x022DD814.
  The other eight use the selector and callback slots at 0x022DE620
  and 0x022DE624. For example, main passes ID 47 to 0x02036D28 at
  0x0200F63A, accesses these slots through 0x0200F6AC and passes ID
  47 to 0x02081610 at 0x0200F686. The same load and unload calls occur
  at 0x021947B8 and 0x0217EC48 in overlay 3 and at 0x0216BBB0 and
  0x0216BC70 in overlay 31. Use `module:overlay(47)` and remove the six
  spurious ambiguous BSS symbols at those targets from overlay 49.
* **Overlay 49** owns the ITCM literal at 0x01FFD700. Use
  `module:overlay(49)`, remove the ambiguous marker at 0x022DC640 and
  rename the data symbol to `gGeometryCommandWordCounts`. Main requests
  ID 49 at 0x020175DC. ITCM uses the literal to index a signed byte by
  opcode and adds one plus that value to the word cursor at 0x01FFD520.
  The second loop at 0x01FFD628 does the same. The counts agree with all
  opcodes in `tools/geometry.py`. The adjacent literal references the
  BSS of overlay 49.

Three additional loads inside overlay 47 were assigned to overlay 49
alone. Each consumer subtracts 0x2100 before an indirect call. Use
`module:overlay(47)` with the following symbols and addends, preserving
the original words.

| Site | Target | Addend | Subtraction |
| --- | --- | --- | --- |
| 0x022DE5D8 | 0x022DCFBC | 0x2100 | 0x022DDACC |
| 0x022DE5E8 | 0x022DCC9C | 0x2100 | 0x022DCD30 and 0x022DCE60 |
| 0x022DE5F0 | 0x022DD034 | 0x2100 | 0x022DD9E4 |

The [independent shift checks](shift.md#separate-overlays-47-and-49)
list the exact sites in `SHARED_SITES`. No multi-owner relocation
remains in the ARM9 configuration. This checks recorded references.
The runtime load sequence remains to be verified in the game.

## 11. Overlay 2 terminal callback

In `overlays/ov002/relocs.txt` change the owner at 0x02152354 from
`module:overlay(2)` to `module:overlay(16)`. Keep the target 0x02151B00.
The null stage at 0x02152334 requests index 16 with no second overlay.
The same word at 0x02152364 starts the local stage table and still
belongs to overlay 2. Check both relocations in the delinked object.
Run [`ninja shift-transitions`](shift.md#follow-the-transition-from-overlay-2-to-16).
In `shift-ov016` only the terminal pointer moves, to 0x02151B80.
In `shift-ov002` the local pointer moves to 0x02151B40 and both sites
move by 64 bytes in the file.

## 12. Overlay 0 display state

The reset at 0x02141700 clears 0x5C bytes at 0x02146380. The window
writer indexes two 12-byte windows per 44-byte engine record starting
at offset 0x10. The idle check reads offset 0x58, the word used by the
fade start and update functions. Before naming the base `gDisplayEffects`,
fold both interior symbols with [dsd_fix.py](../tools/dsd_fix.py).

```sh
python tools/dsd_fix.py fold-symbol ov000 data_ov000_02146390 data_ov000_02146380
python tools/dsd_fix.py fold-symbol ov000 data_ov000_021463d8 data_ov000_02146380
```

In the original overlay 0, the literal at 0x02141944 takes addend 0x10
and those at 0x02141AAC and 0x02141B6C take 0x58. The next BSS object
starts at 0x021463DC. These fixes are already in the checked-in config.

## 13. Deck pair table

The only relocations to 0x0209B760 are the three loads at 0x02017780,
0x020177A4 and 0x020177DC in [duel_records.c](../src/main/duel_records.c).
Rename `data_0209b760` to `sDeckPairs`, mark it `local` and assign
0x0209B760–0x0209B824 to that unit's `.rodata`. The table ends at the
next symbol. Its 49 packed words match the delinked object byte for byte.

## 14. Overlay IDs in file system queries

The ordinary path of [overlay heap setup](../src/main/overlay_heap.c)
loads 49 from 0x020166D0 before calling `FS_LoadOverlayInfo` at 0x0201664C.
The ELF relocation at +0x124 targets `OVERLAY_49_ID`. The special path
uses the local table at 0x0209B670 and an immediate 47. Rename
`data_0209b670` to `sOverlayHeapRequests`, mark it `local` and assign
the 48 bytes through 0x0209B69F to this unit. Its only reference comes
from 0x020166C8. Keep the eight-byte `gOverlayContext` at 0x020B9924
global for users in main and overlays 28, 30, 32 and 34.

Three Thumb literal loads supply the third argument of
`FS_LoadOverlayInfo` in [overlay_models.c](../src/main/overlay_models.c).
The literal at 0x02017530 is 5. The pair at 0x0201763C and 0x02017644
is 5 and 49. The second query supplies the lower bound of the heap,
and the first supplies its upper bound. These values are the IDs
assigned in the generated linker script.

Use the following entries in the main relocation file, in address order.

```text
from:0x020166d0 kind:overlay_id to:0x00000031 module:overlay(49)
from:0x02017530 kind:overlay_id to:0x00000005 module:overlay(5)
from:0x0201763c kind:overlay_id to:0x00000005 module:overlay(5)
from:0x02017644 kind:overlay_id to:0x00000031 module:overlay(49)
```

The `to` field determines the symbol name in the delinked ELF.
Check for `OVERLAY_5_ID` at offsets 0x34 and 0x140 and `OVERLAY_49_ID`
at 0x148. The shift checker verifies the original ID, the declared
overlay and the unchanged value at the relocated site. The direct load
at 0x020175DA uses an immediate 49 and needs no relocation.

## 15. Sound work buffer

The call at 0x020176BA passes 0x020BB9C4 and size 0x55730, ending at
the first deck path buffer at 0x021110F4. Keep the relocation at
0x020176D4 to `gSoundWork`. Three spurious main loads point inside
the [sound buffer](../src/main/sound.c). Checking both tables in full
exposes a fourth pointing into earlier BSS. Remove all four loads.

| Site | Original word | Evidence |
| --- | --- | --- |
| 0x020AADA4 | 0x020B020A | Entries 42 and 43 are 0x020A and 0x020B. Remove the now unreferenced BSS label at 0x020B020A. |
| 0x020AADA8 | 0x020D020C | The table at 0x020AAD50 contains 256 halfwords. Entry `i` is `((i >> 4) << 8) \| (i & 15)`. The code using the literal at 0x0201C588 reads halfwords. |
| 0x020AADAC | 0x020F020E | The next two entries in the same row are 0x020E and 0x020F. |
| 0x020AE7A8 | 0x020F0C09 | The routine at 0x0207A9D0 indexes the 64 bytes at 0x020AE77C with byte loads. The third row is `(3*i + 5) % 16` for `i` from 0 through 15. |

After dropping those loads, no relocation targets any of the nine
interior BSS labels. Remove the labels from `symbols.txt`. Run
`ninja shift` to check both tables in full. Retaining those loads
would change the four low bytes to 0x6A, 0x6C, 0x6E and 0x69.

## 16. Story duel options

The literal at 0x020170A0 points to 0x020B8F24, inside `gDuelSetup`.
[Story_PrepareDuel](../src/main/story_duel.c) reads and writes this word
four times, replacing bits 9 through 12 while preserving the other bits.
Express the address as `gDuelSetup + 0x798` in all eight loads, including
one in overlay 3, five in overlay 6 and one in overlay 42.
These commands record the change from the original symbols. The checked-in
configuration already includes both edits.

```sh
python tools/dsd_fix.py fold-symbol main data_020b8f24 gDuelSetup
python tools/rename_symbol.py func_02016d68 Story_PrepareDuel
```

The [command replay](formats/rpg_ws.md#commands-0xa81-and-0xa82) checks
the resulting word against the low bits of four input halfwords.

## 17. Duelist profile fields

The literals at 0x02017FC4 and 0x02019AA8 both point to 0x0212414C,
inside `gSaveProfile`. The [player builder](code_progress.md#duelist-records)
uses this base for the byte at profile +0xE0 and the name language of
the first deck at +0xEC. The compiler shares a single literal for both
loads. The following change is already in the checked-in configuration.

```sh
python tools/dsd_fix.py fold-symbol main data_0212414c gSaveProfile
```

In `shift` the profile moves by 128 bytes. Both literals then point to
0x021241CC. The remaining profile subregions still need separate review.

The [peer profile commit](formats/save.md#require-more-space-for-a-new-peer)
in overlay 6 passes the identity buffer at profile +0x84 to the Thumb
copy routine in main. The load at 0x02155E64 already targets the
profile base. Both names use the existing relocations.

```sh
python tools/rename_symbol.py func_ov006_02155e20 Duelist_CommitPeerProfile --also tools/check_peer_import.py
python tools/rename_symbol.py func_0200d558 Peer_CopyIdentitySource
```

Overlay 6 calls `PeerRecords_Reset` at 0x02155304 and
`PeerRecords_Close` at 0x0215D628, 0x0215D6CC and 0x021A3710.
Close calls [the type 3 writer](formats/save.md#leave-space-after-saving-peer-records)
when changes are pending and always calls `PeerRecords_Free`.
The original ARM call relocations are unchanged.

```sh
python tools/rename_symbol.py func_ov006_02155e6c PeerRecords_Save
python tools/rename_symbol.py func_ov006_02155f38 PeerRecords_Reset
python tools/rename_symbol.py func_ov006_02155f74 PeerRecords_Free
python tools/rename_symbol.py func_ov006_02155f98 PeerRecords_Close
```

The Thumb call at 0x02014520 in main passes the 0x104-byte message
and a signed slot to [the profile update](formats/save.md#save-peer-name-changes-on-close)
in overlay 6. Both the update and the save call `PeerRecords_Refresh`
with a null duelist before using the table. The refresh remains in
the original object. No relocation changes are needed.

```sh
python tools/rename_symbol.py func_ov006_02155bb8 PeerRecords_ApplyProfile
python tools/rename_symbol.py func_ov006_021557dc PeerRecords_Refresh --also src/ov006/peer_records.c
```

The [mode 2 profile unit](arm9_main.md#keep-received-peer-options)
links 0x02014480–0x020145C8 in main. It keeps both ARM calls to
overlay 6 at 0x02014512 and 0x02014520 and the Thumb destination
in the literal at 0x02014488. The getter returns the same record
table used during the scan and the subsequent list update.

```sh
python tools/rename_symbol.py func_02014480 Link_SendProfile
python tools/rename_symbol.py func_0201448c Link_ReadPeerProfile --also tools/check_peer_records.py
python tools/rename_symbol.py func_02014588 Link_GetProfileSpan
python tools/rename_symbol.py func_ov006_0215527c PeerRecords_GetState --also tools/check_peer_records.py
```

Overlay 6 holds 32 profiles of 48 bytes at 0x022561E8. The
[profile publisher](arm9_main.md#clear-outgoing-profile-options)
copies all 21 bytes of the name into the first entry. Its literal
at 0x02157134 now targets `gPeerProfiles + 0x16`. The table ends
at 0x022567E8. The scan at 0x02158748 clears 32 entries at the same
stride. The literal at 0x0215712C still uses the original profile
subregion at 0x0212706C for the byte at +0x318.

```sh
python tools/dsd_fix.py fold-symbol ov006 data_ov006_022561fe data_ov006_022561e8
python tools/rename_symbol.py data_ov006_022561e8 gPeerProfiles
python tools/rename_symbol.py func_ov006_02156fb4 Peer_PublishProfile
```

## 18. Player slot fields

The [slot setters](code_progress.md#player-slots) index the same fields
from the profile and from deck selection. Sixteen BSS symbols inside
`gDuelSetup` at 0x020B878C now use the base plus an addend.

| Addends | Evidence |
| --- | --- |
| 0xE8 | Participant index used for the deck name lookup |
| 0x21E, 0x21F, 0x220 | Bytes 54, 55 and 56 of the deck name at +0x1E8, with a stride of 58 |
| 0x2DC, 0x2E4 | Halfword value and 12-byte identity |
| 0x38C, 0x39C, 0x3A4, 0x3AC | Appearance, two halfwords and 28 selectors |
| 0x41C, 0x420, 0x424, 0x428, 0x42C | Four profile options and the byte at profile +0x3318 |
| 0x430 | Five weights per slot |

For example, the original literal at 0x02018770 pointed to
`data_020b89ab`. The odd address is the second period in a truncated
name. It must keep its low bit. All 136 loads retain their original
targets, with 73 in main and 37, 12, 10, 1 and 3 in overlays 3, 6, 7,
23 and 42 respectively. The [growth test](shift.md) also checks the
two literal pools independently of the relocation files.

## 19. Partner slot options

The store at 0x02018964 indexes the four words at setup +0x468.
Its literal at 0x020189B4 must resolve to `gDuelSetup.slotOptions`,
the same array initialized by `DuelSetup_Reset`.

```sh
python tools/dsd_fix.py -n fold-symbol main data_020b8bf4 gDuelSetup
python tools/dsd_fix.py fold-symbol main data_020b8bf4 gDuelSetup
```

The fold preserves nine targets across main (three), overlay 3 (one)
and overlay 7 (five). The [partner replay](code_progress.md#partner-and-opponent-slots)
checks both parities and the final word independently of the flag at +0xBC.

## 20. Story duel labels

The [story setters](code_progress.md#story-modes-8-and-9) address slot 1
and two team labels through interior pointers. Fold the eight labels into
`gDuelSetup` at 0x020B878C. For instance, 0x020190C0 points at deck name
1 (+0x222), while 0x020190C4 points inside it (+0x240). The stores at
+0x18 through +0x1A from that second base terminate a shortened name.
The two team names at +0x316 and +0x350 follow signed language bytes
at +0x314 and +0x315. Both names also occur in `Story_PrepareDuel`.

```sh
for address in 886c 8b0c 89ae 89cc 896c 8a8c 8aa2 8adc
do
    python tools/dsd_fix.py -n fold-symbol main "data_020b$address" gDuelSetup
done
```

Repeat without `-n` to apply. The 33 references retain their original
targets in main (14) and overlays 3 (5), 7 (11), 21, 36 and 42 (one each).
The selector loop still uses `gGameState` +0xEC8, which aliases setup
+0x3C8. The static shift test covers 24 pointers in the three routines,
including the Thumb bit on the reset target at 0x020190E4.

## 21. Starter deck profile fields

The [starter deck initializer](code_progress.md#starter-decks-and-display-names)
uses three more bases inside `gSaveProfile` at 0x0212406C. The literal
at 0x02019AAC addresses +0x100, four bytes before the first deck's flag.
The literals at 0x02019AB4 and 0x02019AB8 address +0x1C0 and +0x1E0.
The second deck's language is at +0x1C8 and its flag is at +0x1E0.
Overlay 6 also loads the +0x100 base at 0x021A5CC4 to read the first
deck's marker CID at +0x102.

```sh
python tools/dsd_fix.py -n fold-symbol main data_0212416c gSaveProfile
python tools/dsd_fix.py -n fold-symbol main data_0212422c gSaveProfile
python tools/dsd_fix.py -n fold-symbol main data_0212424c gSaveProfile
```

Repeat without `-n` to apply. All four references now use the profile
symbol with explicit addends.

## 22. Duelist table alignment

The [duelist tables](../src/main/duelist_tables.c) own the 192 bytes
at 0x0209B6A0–0x0209B760. The deck list loads byte offsets at 0x0209B6A0
and word IDs at 0x0209B724. Between them the two [color readers](code_progress.md#duelist-colors)
index halfwords at 0x0209B6BA and 0x0209B6EE.

Use explicit symbol types `byte[25]`, `short[26]`, `short[26]` and
`word[15]` in address order. Inferring sizes from adjacent labels
includes one alignment byte after the offsets and two after the second
color table. That makes two individual symbol comparisons fail even
when the entire section matches. The [per-file compiler setting](toolchain.md)
keeps both halfword tables at their original offsets.

## 23. Participant switches

The [forward switch](../src/main/deck_participants.c) has a 301-entry
signed halfword table at 0x02019CBC. Add each offset to 0x02019CBE.
Rows 279, 281, 282, 284 and 285 reach five PC-relative loads of
1388, 1220, 5031, 1219 and 2220 at 0x0201A3F0–0x0201A404.
Extend the function to include this 20-byte pool. In the reverse
switch, two long branches at 0x0201A44C and 0x0201A470 stay within
the function. Remove their relocations as in fix 7.

```sh
python tools/dsd_fix.py merge-function main 0x02019ca4 0x0201a404
python tools/dsd_fix.py merge-function main 0x0201a428 0x0201ada8
```

Remove the unused labels at 0x0201AD88 and 0x0201AD92. Mark the first
Thumb instruction after each interior pool with a local `kind:label(thumb)`
at 0x0201A204 (row 171) and 0x0201AAA0 (ID 234). Mark the helper
at 0x0201ADA8 and its unit's path at 0x020AAC08 local.

dsd 0.12.1 still decodes the final five words as Thumb instructions.
The linked map shows a `$d` at 0x0201A3F0. Declaring a separate variable
there would overlap the function and fail the symbol check. Instead
[the objdiff configuration step](../tools/objdiff_config.py) verifies
the original branch destinations, five loads and return. It writes a
comparison copy under `build/eur/comparison` and moves one redundant
local `$d` from the last word of the first pool to the start of the
second. The only difference is one `st_value` in `.symtab`. Neither
the delink nor the compiler object changes. The linker reads neither
the comparison copy nor the objdiff report.

Without this mapping hint objdiff scored the forward switch at 99.137%
despite identical bytes and relocations. With it the whole unit scores
100%. Flipping one bit in each of the five compiled literals, a jump
offset or the first instruction after the interior pool lowered the score
in all seven trials. `ninja dis` still shows the last pool as instructions.

## Overlay 3 hand marker positions

The ARM loads at 0x02171214 and 0x02171218 use separate literals for
the X and Y coordinates. Both index by row times 16 plus arrow times
eight. The four signed coordinate pairs occupy 0x02291C90–0x02291CB0.
After naming the base `gDuelHandMarkerPos`, fold the second label into
the [table](../src/ov003/duel_hand_markers.c).

```sh
python tools/dsd_fix.py -n fold-symbol ov003 data_ov003_02291c94 gDuelHandMarkerPos
python tools/dsd_fix.py fold-symbol ov003 data_ov003_02291c94 gDuelHandMarkerPos
```

This changes one relocation at 0x0217126C to the table plus four.
The X literal at 0x02171268 still names the base. The [shift
check](../tools/check_shift.py) also checks the viewer reference at
0x02171264. All three targets move by 64 bytes in `shift-ov003`.

## Tile copy table

Keep the four words at 0x020AAC20 local to `display_expand.c` as
`sPixelShifts`. The literal at 0x0201D090 reads the base of this table
of shifts (0, 4, 8, 12). It precedes the three expansion tables in
data, while its only user follows their readers in code. Putting the
copier in a separate object creates conflicting section orders in dsd.
The combined unit spans 0x0201C1BC–0x0201D094 in text and
0x020AAC20–0x020AAF50 in data. Keep the 0x400-byte object buffer
at 0x02111168 global for all three cell drawing paths.

## Script sprite path formats

The [sprite unit](../src/main/script_sprite.c) owns the 168-byte
`sSpriteGraphics` at 0x020AAF50. The 12 pairs of 32-bit dimensions
occupy its first 96 bytes. Six word-aligned formats follow at
0x020AAFB0, then the padded `/card24/` string at 0x020AAFEC.
Keeping all three parts together preserves their order under file IPA.

| Literal sites | Addends from 0x020AAF50 | Use |
| --- | --- | --- |
| 0x0201FA08, 0x0201FA0C | 0, 4 | Width and height of the first pair |
| 0x0201FA80, 0x0201FA84 | 0x60, 0x68 | Prefixed path and bare name |
| 0x0201FC54–0x0201FC60 | 0x6C, 0x78, 0x84, 0x90 | Cell, animation, tile and palette paths |
| 0x020200E8–0x020200F0 | 0x60, 0x9C, 0x90 | Combined path, card prefix and palette path |

To reproduce the symbol change from the original split labels, first
preview the rename and each fold with `-n`. The commands below use the
original addresses directly. Apply the rename before previewing the folds.

```powershell
python tools/rename_symbol.py -n data_020aafb0 gSpriteFormats
python tools/rename_symbol.py data_020aafb0 gSpriteFormats
foreach ($field in "data_020aafb8", "data_020aafbc", "data_020aafc8", "data_020aafd4", "data_020aafe0") {
    python tools/dsd_fix.py -n fold-symbol main $field gSpriteFormats
    python tools/dsd_fix.py fold-symbol main $field gSpriteFormats
}
```

This first step changes six relocation targets. Two references already
use the base of the formats. From that intermediate state, fold the
height, formats and prefix into the dimensions. The tool adds 0x60
to each existing format addend.

```powershell
python tools/rename_symbol.py -n data_020aaf50 sSpriteGraphics
python tools/rename_symbol.py data_020aaf50 sSpriteGraphics
foreach ($field in "data_020aaf54", "gSpriteFormats", "data_020aafec") {
    python tools/dsd_fix.py -n fold-symbol main $field sSpriteGraphics
    python tools/dsd_fix.py fold-symbol main $field sSpriteGraphics
}
```

Mark `sSpriteGraphics` as `local` in the main symbol list. Assign
0x020AAF50–0x020AAFF8 to the combined unit in the delink map. The
first literal still points to the base and the other ten use addends.
Verify all eleven with `ninja shift`.

## Overlay 3 hand selection

The [type 7 and 8 checks](shift.md#hand-selection-and-playback)
exposed missing Thumb calls. Moving all of `.text` together preserves
their relative displacements, so a successful shifted build alone
cannot detect the omissions. The field setter at 0x0224BA14, for
example, has eight direct callers in BYYP. The previous five
relocations missed 0x02217F00, 0x0225C22A and 0x0226882A.

To reproduce the symbol changes on the previous configuration, use
the following command pair for each half-open interval below. The
first command previews the changes. Each entry had size zero with
the `unknown` flag. Keep the aligned start even when a pointer in a
literal pool has bit 0 set.

```sh
python tools/dsd_fix.py -n merge-function ov003 0x02214860 0x02214904
python tools/dsd_fix.py merge-function ov003 0x02214860 0x02214904
```

| Start | End | Name after merging |
| --- | --- | --- |
| 0x02214860 | 0x02214904 | `DuelEffect_FengshengMirror` |
| 0x0225A238 | 0x0225A2E4 | `DuelSelection_FilterOtherHand` |
| 0x0225A3F0 | 0x0225A570 | `DuelSelection_FilterOwnHand` |
| 0x0225C1F0 | 0x0225C218 | `DuelSelection_FilterFieldMask` |
| 0x0225C218 | 0x0225C25C | `DuelSelection_UpdateFieldMask` |
| 0x02260E48 | 0x02260EB0 | `DuelHandCost_DarkLevel5OrHigher` |
| 0x02260F08 | 0x02260F6C | `DuelHandCost_Monster` |
| 0x02260F6C | 0x02260FDC | `DuelHandCost_Level8OrHigher` |
| 0x02260FDC | 0x02261034 | `DuelHandCost_Water` |
| 0x022611F4 | 0x0226126C | `DuelHandCost_SameRace` |
| 0x022612B4 | 0x02261324 | `DuelHandCost_Level4OrLower` |

Add three Thumb entries in address order in `ov003/symbols.txt`.
The two job 7 wrappers end in `pop {r4, pc}` or `pop {r3, pc}`.
Their sizes exclude alignment. The third loads 0x0225BE7D, sets
arguments 1 and 0 and tail-calls it. Its size includes the literal.

```text
func_ov003_02259a24 kind:function(thumb,size=0x12) addr:0x02259a24
func_ov003_02259a38 kind:function(thumb,size=0x16) addr:0x02259a38
func_ov003_0225bf24 kind:function(thumb,size=0xc) addr:0x0225bf24
```

Scan the original overlay at halfword boundaries from 0x02141700 to
0x0226C210. For each pair matching `0xF000, 0xF800` under masks
`0xF800, 0xF800`, decode the signed displacement with
`destination("thumb_call", site, word)` in
[check_shift.py](../tools/check_shift.py). Keep calls to the following
targets and calls inside the eleven bodies above. Verify the decoded
instructions and destinations before inserting missing rows in
`ov003/relocs.txt` in address order.

| Target | Direct BLs | Added | Name |
| --- | ---: | ---: | --- |
| 0x0219DA5C | 3 | 1 | `Duel_CountHandMatches` |
| 0x0224B9F0 | 67 | 60 | `DuelQuery_SetType8` |
| 0x0224BA14 | 8 | 3 | Type 7 setter |
| 0x0225985C | 26 | 18 | `DuelSelection_Start` |
| 0x02259878 | 2 | 1 | Adjacent job wrapper |
| 0x02259A0C | 14 | 13 | `DuelSelection_StartOtherHand` |
| 0x02259A24 | 21 | 21 | `DuelSelection_StartOwnHand` |
| 0x02259A38 | 2 | 2 | `DuelSelection_StartOwnHandWithArg` |
| 0x0225BF24 | 35 | 35 | Tail call to 0x0225BE7C |

For [hand visibility](shift.md#change-which-card-reveals-both-hands),
run `python tools/dsd_fix.py merge-function ov003 0x02247ecc 0x02247f40`.
The original entry at 0x02275A50 points to Thumb code at 0x02247ECC.
The callback ends with three literal words. Its explicit 116-byte
size replaces an inferred 114 bytes in the report. Keep both loads
at 0x02247F34 and 0x02247F38. At 0x021B2554 and 0x021B25C4 use
`to:0x0229ac94 add:0x120` for the flags of slot 11. At 0x021B25C8
use `to:0x0229ac94 add:0xc` for the hand count. Other uses of
the original labels remain unchanged.

Scan overlay 3 from 0x02141700 to 0x0226C210 in halfwords as in
[the draw table scan](#draw-activation-and-count-table). Restore the
41 missing `thumb_call` records to these overlay 3 targets and check
the decoded destinations with `check_hand_calls`. Keep the three
ARM calls to 0x021B2538 and three overlay 5 calls to 0x021B25D4.

| Target | Local Thumb calls | Added | Name |
| --- | ---: | ---: | --- |
| 0x021B2538 | 3 | 1 | `Duel_IsHandRevealed` |
| 0x021B2558 | 14 | 8 | `Duel_IsHandCardRevealed` |
| 0x021B25D4 | 3 | 2 | `Duel_ShouldRevealHand` |
| 0x021D25E4 | 27 | 23 | `Duel_QueueHandVisibility` |
| 0x021D2738 | 8 | 7 | `Duel_QueueHandShuffle` |

Use `tools/rename_symbol.py --map` for the new names above except
the existing 0x021D25E4. Rename 0x02247ECC to `Duel_UpdateHandVisibility`,
0x021AC204 to `Duel_CountActiveCopiesOnBothFields`, 0x021ACDB0 to
`Duel_CountMonstersWithAttribute` and 0x021C3BC8 to `Duel_QueueCommand`.
Include `--also tools/check_duel_timeout.py --also tools/check_field_value.py --also tools/check_future_fusion.py`
for the command writer.

The [hand request unit](../src/ov003/duel_hand_request.c) now links
0x022599F8–0x02259A50. The 11 calls to the penalty wrapper at
0x022599F8 were recovered separately for D.D. Designator. Together
with the 14, 21 and 2 calls above, all 48 target the moved functions
in the [Mirror edit](shift.md#keep-an-open-hand-revealed-after-fengsheng-mirror).
The four calls to 0x0225985C are at 0x02259A04, 0x02259A1C,
0x02259A30 and 0x02259A48 in the base link. Each function has two
bytes of trailing alignment. No new relocation records are needed.

The nine targets account for 178 sites. The eleven bodies contain
35 calls, four already counted above. Of the 209 distinct sites,
39 already had relocations. Keep the 15 calls to main in those
bodies. All 170 additions are local, including 16 to other targets.
For example, the field mask update needs this row.

```text
from:0x0225c22a kind:thumb_call to:0x0224ba14 module:overlay(3)
```

Use one `func_ov003_XXXXXXXX Name` pair per line with lowercase hex
addresses for the eleven merged entries, the six named targets above
and these seven existing functions.

```text
func_ov003_021b22f8 Duel_CountHandCids
func_ov003_021c7600 Duel_QueueCardPosition
func_ov003_0225965c DuelSelection_Update
func_ov003_0225981c DuelSelection_Begin
func_ov003_0225a2e4 DuelSelection_UpdateOtherHand
func_ov003_0225a570 DuelSelection_UpdateOwnHand
func_ov003_0225d430 Duel_CanPayHandCost
```

Preview the 24 pairs with `python tools/rename_symbol.py -n --map names.txt`
and apply the same map without `-n`. Verify with
`ninja sha1 check shift shift-duel`.
The added `.rela.text` entries in `_dsd_gap@ov003_4.o` have type 10
and addend −4. The shift checker independently decodes all 209
sites and checks 89 related pointers.

## Overlay 3 hand commands

Three consecutive Thumb callbacks share the table at 0x0228F158.
The first clears a halfword at effect context +8. The second calls
0x021CF924 with 1000 or 500. The last handles payments for thirteen
CIDs including [Machina Cannon](shift.md#paying-for-machina-cannon).
The last row at 0x0228F578 has CID 0x24DA and pointer 0x022625DD.
Each function includes its own literals and ends at the next entry.

Preview each merge, then repeat without `-n`. Rename the last entry
after merging, again previewing first.

```sh
python tools/dsd_fix.py -n merge-function ov003 0x022625a4 0x022625b4
python tools/dsd_fix.py -n merge-function ov003 0x022625b4 0x022625dc
python tools/dsd_fix.py -n merge-function ov003 0x022625dc 0x022628b8
python tools/rename_symbol.py -n func_ov003_022625dc DuelHandCost_Update
```

Add the missing entry between 0x021C6DB4 and 0x021C6E4C in
`ov003/symbols.txt`. BLs at 0x0223B1DE and 0x02262562 target its
push. It reads a hand record, optionally tests for an Extra Deck
monster, calls 0x021C6B00 and returns at 0x021C6E3E. Include the
three literal words at 0x021C6E40.

```text
func_ov003_021c6dd8 kind:function(thumb,size=0x74) addr:0x021c6dd8
```

Repeat the [hand selection scan](#overlay-3-hand-selection) for all
BLs inside the four recovered bodies and all calls to these targets.

| Targets | Calls | Added |
| --- | ---: | ---: |
| 0x021B104C, 0x021B2010, 0x021B93CC | 21 | 0 |
| 0x021BC4B8, 0x021BE63C, 0x021C1C38 | 3 | 0 |
| 0x021C6B00 | 8 | 1 |
| 0x021C6D58, 0x021C6D90, 0x021C6DB4, 0x021C6DD8 | 39 | 31 |
| 0x021C6E4C, 0x021C6E5C, 0x021C6E74, 0x021C6E98 | 78 | 72 |
| 0x022651B8 | 4 | 2 |
| Other targets called from the recovered bodies | 13 | 9 |

The two existing calls to main in these bodies reach
`Card_IsExtraDeckMonster` and `Card_GetLevel`. All 115 new rows in
`ov003/relocs.txt` use `thumb_call` and `module:overlay(3)`.
For example, the payment job now has this row.

```text
from:0x022627f4 kind:thumb_call to:0x021c6e74 module:overlay(3)
```

The 166 sites overlap the earlier 209 at 0x022148D2, 0x02262700
and 0x0226282E. `check_hand_calls` checks all 372 distinct sites.
The 115 new entries in `_dsd_gap@ov003_4.o` have relocation type
10 and addend −4. The shift checker also follows 36 more literal
loads. Its existing table scan covers all 19 pointers to the three
callbacks. Flipping one bit at each of the 55 sites independently
failed the checks in `shift`, `shift-ov003` and `shift-handoff`.

## Card panel paths and animation slots

`CardInfo_LoadAnimation` reads four path formats from 0x020ab144.
Each occupies 12 bytes including the terminator and padding. The literals
at 0x02020614, 0x02020620, 0x02020630 and 0x02020634 now refer to
`sCardInfoPaths` with offsets 0, 0x0c, 0x18 and 0x24. Four fixed-size
fields preserve the last two padding bytes in the 48-byte section.

At 0x02021138 the original pointer 0x021115f8 lands on the sequence
field of animation 1. Stores at +4 and +0x18 set the alpha values of
animations 1 and 2. Keep the 0x1c addend relative to the start of the
array. These are the folds on the original labels, before renaming.
Use `-n` before the subcommand to preview each change.

```sh
python tools/dsd_fix.py fold-symbol main data_020ab150 data_020ab144
python tools/dsd_fix.py fold-symbol main data_020ab15c data_020ab144
python tools/dsd_fix.py fold-symbol main data_020ab168 data_020ab144
python tools/dsd_fix.py fold-symbol main data_021115f8 data_021115dc
```

The [animation unit](../src/main/card_info_animation.c) owns the full
0x02111578–0x02111bc8 range. The nine words at 0x021115b8 remain
accessible to [the panel helpers](../src/main/card_info.c). The first
alpha at 0x021115e8 must stay 0x70 bytes after `sCardInfoSprites`.
Check the [BSS layout](toolchain.md#data-verified-with-dsi12p1-and-the-flags-above)
and the [caller cases](arm9_main.md#card-information-panel) together.

## Card panel graphics paths

The [setup unit](../src/main/card_info_panel.c) reads six paths from
0x020ab174–0x020ab220. Each string includes its NUL and enough padding
to reach a word boundary. The first pair belongs to `CardInfo_SetEnabled`
and the last four to `CardInfo_LoadLinkIcons`. Separate character arrays
compiled in a different order. A single 172-byte structure preserves
the order and the offsets of all six references.

| Literal address | Offset in `sCardInfoGraphics` | Request |
| --- | --- | --- |
| 0x02020ba0 | 0x00 | OBJ page controls |
| 0x02020ba4 | 0x1c | BG page controls |
| 0x02020cb8 | 0x34 | OBJ link icons, mode 2 |
| 0x02020cbc | 0x54 | OBJ link icons, other nonzero modes |
| 0x02020cc0 | 0x74 | BG link icons, mode 2 |
| 0x02020cc4 | 0x90 | BG link icons, other nonzero modes |

Apply the folds to the original labels before renaming the base.
Preview each command with `-n` before `fold-symbol`.

```sh
python tools/dsd_fix.py fold-symbol main data_020ab190 data_020ab174
python tools/dsd_fix.py fold-symbol main data_020ab1a8 data_020ab174
python tools/dsd_fix.py fold-symbol main data_020ab1c8 data_020ab174
python tools/dsd_fix.py fold-symbol main data_020ab1e8 data_020ab174
python tools/dsd_fix.py fold-symbol main data_020ab204 data_020ab174
```

Name the base `sCardInfoGraphics` and mark it `local` in `symbols.txt`.
Keep the panel at 0x02111bc8 global. The [setup check](arm9_main.md#card-information-panel)
exercises all six paths, including the distinction between `wf_icons_obj16`
and the separate `wf_icons16obj` member.

## Card panel fields and the text page

The [page renderer](../src/main/card_info_pages.c) accesses one pen
through several Thumb literals. At 0x020213a4 the literal at 0x02021584
addresses the panel. Its +0x4c and +0x50 fields are the pen coordinates.
The literal at 0x02021590 addresses the embedded page at +0x40. Its
halfword at +0x32 stops the loop. The literal at 0x02021588 addresses
panel +0x80. Its +4 field is the resume pointer, at page +0x44.
`TextPage_Init` clears 0x58 bytes, including that pointer. This places
the next counter at panel +0x98. The panel BSS now ends just before
the buffer at 0x02111c7c. The default page also contains its color pair,
written by `TextPage_SetColors` at 0x020033fc.

The [text page unit](../src/main/text_page.c) owns the 0x58-byte page
at 0x020B2534 and the adjacent 0x60-byte font sheet table.
Keep both references at 0x0200340C and 0x02003434
as `gTextPage + 0x40`. The three literals at 0x02003410, 0x02003428
and 0x02003480 address the external `gTextState` at 0x020B2468.
Preserve the independent `gTextSingleByte` symbol at 0x020B2470.

The [font loaders](arm9_main.md#font-sheet-loaders) clear 12 pairs
of pointers at 0x020B258C. Fold the wide pointer of row 0 and
the Latin pointers of rows 5 and 8 into `gFontSheets`. The eight
references keep offsets +4, +0x28 and +0x40. Mark the 21 word-padded
stems and three path tables from 0x020A26A0 to 0x020A27B0 local.
Keep `gFontNames` visible to the earlier FW readers.

The [description copy](arm9_main.md#description-fragments) in
`CardInfo_DrawPanel` spans two BSS symbols. The literal at 0x02022A0C
addresses `sCardInfoDescriptionText` at 0x02111C7C. The next literal
addresses `sCardInfoDescription` at 0x02112448. Its first 0x34 bytes
complete the 0x800-byte window, starting 0x7CC bytes into the copy.
The mask follows at 0x0211247C. The replay checks the entire window
and guards the mask and the two words after it. Both symbols remain
in one delinked object. Preserve their adjacency when moving the BSS
to source.

The sprite path in `CardInfo_DrawName` stores 1 at sprite state +0x4c,
which is slot 3 of the nine words reached from 0x021115b8. Represent
the intervening banks and file pointers as fields of the same
[structure](../include/card_info.h). These folds preserve the targets
of 40 address loads. Preview each with `-n` before the subcommand.

```sh
python tools/dsd_fix.py fold-symbol main sCardInfoSlots sCardInfoSprites
python tools/dsd_fix.py fold-symbol main sCardInfoAnimBanks sCardInfoSprites
python tools/dsd_fix.py fold-symbol main sCardInfoCellFiles sCardInfoSprites
python tools/dsd_fix.py fold-symbol main sCardInfoAnimFiles sCardInfoSprites
python tools/dsd_fix.py fold-symbol main sCardInfoCells sCardInfoSprites
python tools/dsd_fix.py fold-symbol main sCardInfoDisplay sCardInfoPanel
python tools/dsd_fix.py fold-symbol main data_02111c08 sCardInfoPanel
python tools/dsd_fix.py fold-symbol main data_020b2574 gTextPage
python tools/dsd_fix.py fold-symbol main data_020b2590 gFontSheets
python tools/dsd_fix.py fold-symbol main data_020b25b4 gFontSheets
python tools/dsd_fix.py fold-symbol main data_020b25cc gFontSheets
```

The 80 bytes at 0x0209b8dc are the local frame initializer copied to
the stack by `CardInfo_DrawPageIndicator`. Its only reference is the
literal at 0x02021884. Use the compiler's local name in `symbols.txt`
as described in [the data rules](../CONTRIBUTING.md).

### Card panel icon data

The seven [icon functions](arm9_main.md#card-panel-icons) use three
tables of pointers, one array of pairs of signed coordinates and
six paths. Inspect the literal at 0x02021d34 and compare its indexed
load with 0x02021d2c. They read Y and X with the same four-byte stride.
The two literals for `attr16` refer to the same format string.

| Base symbol in main | Address | Size | Original references |
| --- | --- | ---: | --- |
| `sCardInfoSuffixes` | 0x020aaff8 | 288 | 37 pointers at 0x0209b834, 0x0209b84c and 0x0209b92c |
| `sCardInfoPositions` | 0x020ab118 | 12 | X at +0, Y at +2 |
| `sCardInfoIconPaths` | 0x020ab248 | 156 | Eight loads in 0x02021970–0x02021e04 |

After naming the three bases, fold the remaining 41 interior symbols
into them. This rewrites 42 loads and preserves all their targets.
For the suffixes, the first string occupies four bytes and the next
34 occupy eight each. The last string starts at +0x114. To reproduce
from the separate field symbols, run the following from the repository
root with `-n` first, then repeat without it after inspecting the output.

```python
import subprocess
import sys

groups = [
    ("sCardInfoSuffixes", range(0x020AB10C, 0x020AAFF8, -8)),
    ("sCardInfoPositions", [0x020AB11A]),
    ("sCardInfoIconPaths", [0x020AB2C8, 0x020AB2AC, 0x020AB290, 0x020AB278, 0x020AB260]),
]
for base, addresses in groups:
    for address in addresses:
        subprocess.run([sys.executable, "tools/dsd_fix.py", "-n", "fold-symbol",
                        "main", f"data_{address:08x}", base], check=True)
```

Mark `sCardInfoRaceNames` and `sCardInfoIconPaths` local. The three
frame numbers at 0x0209b8d0 are the local initializer copied by
`CardInfo_DrawInfoSprite`. Use the compiler's local names for this
initializer and the one at 0x0209b8dc. The [resource order](toolchain.md#data-verified-with-dsi12p1-and-the-flags-above)
also affects the quad renderer in the intervening original object.

### Card panel statistics strings

The [statistics unit](../src/main/card_info_stats.c) owns the genre
order at 0x0209b984 and the six writable strings at 0x020ab2e4.
The literal loads at 0x0202216c–0x02022178 reference the ATK and DEF
strings. The loads at 0x020222dc and 0x020222e8 select the star path
and level format. Preserve the word alignment of each string in the
68-byte structure. Preview these folds with `-n` before `fold-symbol`
on the original labels.

```sh
python tools/dsd_fix.py fold-symbol main data_020ab2f0 data_020ab2e4
python tools/dsd_fix.py fold-symbol main data_020ab2f8 data_020ab2e4
python tools/dsd_fix.py fold-symbol main data_020ab304 data_020ab2e4
python tools/dsd_fix.py fold-symbol main data_020ab30c data_020ab2e4
python tools/dsd_fix.py fold-symbol main data_020ab324 data_020ab2e4
```

Name the bases `sCardInfoGenreBits` and `sCardInfoStats` and mark
both local. Keep `gTextSingleByte` at 0x020b2470 as a separate symbol.
The statistics code loads this address directly at 0x02022164 and
0x020222e4. Access through the base at 0x020b2468 changes the code.

## Replay list symbols

The two size queries use `Save_GetListEntrySize`. The old names
suggested directory IDs. See the [payload boundary checks](formats/save.md#replay-records)
and the [overlay 46 dispatch and list checks](shift.md#replay-list-in-overlay-46).
These are symbol changes only. The addresses, object boundaries and
relocation targets are unchanged.

Save the following pairs in `names.txt` outside the repository.

```text
Save_GetList4Id Save_GetList4EntrySize
Save_GetList5Id Save_GetList5EntrySize
func_ov046_0214d0e4 ReplayList_Update
func_ov046_0214d1a4 ReplayList_UpdateFromManager
func_ov046_0214ea78 ReplayList_InitScroll
func_ov046_0214f15c ReplayList_DrawLabel
func_ov046_0214f208 ReplayList_DrawLabels
func_ov046_0214f308 ReplayList_DrawDetails
func_ov046_0214f634 ReplayList_LoadRecords
func_ov046_0214f728 ReplayList_FreeRecords
```

From the repository root, pass the path to the list and include
the Python callers explicitly.

```sh
python tools/rename_symbol.py -n --map ../names.txt --also tools/check_duel_cleanup.py --also tools/check_link_duel.py --also tools/check_overlay18.py --also tools/check_replay_list.py --also tools/check_replay_management.py
```

Review the preview and remove `-n` to apply the names to an older
checkout with the original symbols. Run `ninja sha1 check` afterwards.

## Overlay 3 turn start

The [replay check](shift.md#first-replay-actions-and-the-end-of-the-log)
reaches a fifth direct call to 0x0219E684. The original turn table
at 0x0226D2BC points to 0x022567A9. The Thumb function starts at
0x022567A8 and returns at 0x022568AA, followed by five literal words.
The next function returns at 0x02256938 and has four literals after
alignment. Preview the changes, then repeat without `-n`.

```sh
python tools/dsd_fix.py -n merge-function ov003 0x022567a8 0x022568c0
python tools/dsd_fix.py -n merge-function ov003 0x022568c0 0x0225694c
```

Insert the missing target of 0x022567F8 between the two adjacent
functions in `ov003/symbols.txt`. It loads three literals and jumps
to 0x0214C1D4 to clear 0x279C4 bytes starting at 0x0229DEAC.

```text
func_ov003_0226b93c kind:function(thumb,size=0x14) addr:0x0226b93c
```

Use the [Thumb BL scan](#overlay-3-hand-selection) over the first
two bodies and add these 13 `thumb_call` records to `ov003/relocs.txt`
in address order. All targets belong to `overlay(3)`.

| Call site | Destination |
| --- | --- |
| 0x022567EA, 0x0225687A, 0x022568A4 | 0x021C3BC8 |
| 0x022567F8 | 0x0226B93C |
| 0x02256810, 0x0225681E, 0x022568D6 | 0x021A1430 |
| 0x0225682C | 0x021D29E8 |
| 0x02256842 | 0x0219E684 |
| 0x022568FC | 0x021ACF68 |
| 0x0225690A | 0x021AE4AC |
| 0x0225691C | 0x021B22B4 |
| 0x0225692A | 0x021AC0C8 |

Keep the seven existing RAM literals. The shift check scans all
three bodies up to the start of their pools or alignment. Deleting
any one of the 20 records fails the check. Moving the entire overlay
together preserves the relative calls even when the records are absent.

## Overlay 3 main phase controller

The turn table entry at 0x0226D2C8 points to Thumb code at
0x0225694C. The controller checks for player mode 1 at 0x02256A60,
calls 0x0226A444 and can [choose a hand card](shift.md#change-narumis-first-hand-choice)
before displaying a local query. Recover its full extent with a preview,
then repeat without `-n`.

```sh
python tools/dsd_fix.py -n merge-function ov003 0x0225694c 0x02256c9c
```

The eleven signed halfwords at 0x0225699A follow the dispatch at
0x02256998. Skip them and resume decoding at 0x022569B0. The branch at
0x02256C22 skips nine words and resumes at 0x02256C48. The last return
at 0x02256C96 precedes one literal. Keep the table pointer odd.

Insert the missing functions in address order in `ov003/symbols.txt`.
The first saves two query fields and restores both after testing the
action mask. The second compares the phase with 6. The third handles
values 3 and 5, writing step 21 or 30 when its check passes.

```text
func_ov003_0224bbcc kind:function(thumb,size=0x44) addr:0x0224bbcc
func_ov003_02256f24 kind:function(thumb,size=0x14) addr:0x02256f24
func_ov003_02256f38 kind:function(thumb,size=0x44) addr:0x02256f38
```

Run the [Thumb BL scan](#overlay-3-hand-selection) over the controller
and these three functions. Add 27 `thumb_call` records in address order
in `ov003/relocs.txt`, all targeting `overlay(3)`. The shift check
excludes the pools and the switch offsets from its instruction scan.
It also checks the existing loads at 0x0224BC08, 0x0224BC0C and 0x02256F34.

| Call site | Destination |
| --- | --- |
| 0x0224BBEC | 0x0224BC40 |
| 0x02256972 | 0x021A1430 |
| 0x02256A0E, 0x02256A32, 0x02256BEE, 0x02256C10 | 0x021C3BC8 |
| 0x02256A6A | 0x0226A444 |
| 0x02256A8A | 0x0224B970 |
| 0x02256AA0 | 0x0224BBCC |
| 0x02256ABC, 0x02256B2C | 0x02256F38 |
| 0x02256ACA, 0x02256AFE, 0x02256F5E | 0x0224CFDC |
| 0x02256AD8, 0x02256B0C, 0x02256B92, 0x02256F44 | 0x0224CD6C |
| 0x02256AF0, 0x02256B1C | 0x0219AC90 |
| 0x02256B58, 0x02256C5A | 0x022391CC |
| 0x02256B78, 0x02256C7A | 0x0219A980 |
| 0x02256BAA | 0x02253834 |
| 0x02256BC0 | 0x021AC204 |
| 0x02256BCE | 0x021CF898 |

## Overlay 5 AI scan

Between the end of 0x02346F2C and the start of 0x02346FA8, the
function at 0x02346F78 saves the pointer at 0x022C572C +0x70 and
temporarily points it to 0x0229DEAC +0x278F4. It passes the caller's
fifth argument as the rule list and a final argument of 0 or −1 to
`DuelAI_ScanRules`. The return at 0x02346F9A precedes three literals.
Keep the existing loads at 0x02346F9C and 0x02346FA0. The third word
is a relative offset. Add this entry to `ov005/symbols.txt`.

```text
DuelAI_ScanWithSavedState kind:function(thumb,size=0x30) addr:0x02346f78
```

Recover the 17 missing `thumb_call` records in `ov005/relocs.txt` in
address order. All targets are in `overlay(5)`. Decode the pairs of
Thumb halfwords as in the [hand selection scan](#overlay-3-hand-selection).
The callers set up the arguments before the call and test the result
against zero or one.

| Call sites | Target |
| --- | --- |
| 0x0233C03C, 0x0233C06C, 0x0233C0B6, 0x0233C322, 0x0233C608, 0x0233C650 | 0x02346F78 |
| 0x023411E8, 0x02341206, 0x023422CA, 0x023430D0, 0x0234313E, 0x023431CC | 0x02346F78 |
| 0x023432C6, 0x02343498, 0x02343562, 0x023877F8 | 0x02346F78 |
| 0x02346F94 | 0x02346D64 |

[check_shift.py](../tools/check_shift.py) requires all these records,
including calls between sites that move by the same amount. It also
checks all 2,472 callback relocations across the 15 [rule tables](code_progress.md#ai-rule-lists).
The [priority example](shift.md#change-ai-rule-priority) changes order
without moving any surrounding code or expanding a table.

## Overlay 5 hand growth

A four-byte expansion at the end of the candidate unit moves only one
end of each of 44 Thumb calls on the tested paths. For example, the
call at 0x02387878 used to move to 0x0238787C while retaining the old
displacement. It entered 0x0230EB04, skipping the first two instructions
of 0x0230EB00. The halfword read at 0x0230EB0A then faulted in the
[opening decision test](shift.md#grow-the-hand-check). Moving the entire
overlay together leaves that displacement valid and hides the omission.

Add these function entries to `ov005/symbols.txt`. The start addresses
are executed BL targets. The returns and final PC-relative literals
bound each function. In particular 0x023430F8 and 0x023431F4 start
other routines.

| Address | Size including literals |
| --- | --- |
| 0x0230EB00 | 0x104 |
| 0x0234174C | 0x1C |
| 0x02341768 | 0x23C |
| 0x023430B0 | 0x48 |
| 0x023431AC | 0x48 |
| 0x02343260 | 0x0C |
| 0x0234326C | 0x144 |
| 0x02347318 | 0x2E0 |
| 0x02384944 | 0x84 |
| 0x023849C8 | 0x164 |

Use `DuelAI_StepSummonSearch kind:function(thumb,size=0x104) addr:0x0230eb00`
as the pattern. Merge the following output in address order into
`ov005/relocs.txt` from the repo root.

```sh
python -c "import sys; sys.path.insert(0, 'tools'); from check_shift import AI_HAND_CALLS; print('\n'.join(f'from:{a:#010x} kind:thumb_call to:{b:#010x} module:overlay(5)' for a,b in AI_HAND_CALLS))"
```

The six opening deals exercised 20 sites. After the target minimum rose
to 17, the retry on seed 282 exposed another 24. The check decodes
the linked halfwords and requires the original relocation records.
This list covers those paths only.

## Overlay 5 AI list calls

The six list helpers have 190 Thumb BL callers in the original code
up to 0x02391590. Decoding the branches and comparing their targets
with the overlay 5 relocation records exposed 54 missing calls.

| Destination | Address | Calls | Restored |
| --- | --- | ---: | ---: |
| `DuelAI_ResolveSpeedSpell` | 0x022DBF2C | 43 | 16 |
| `DuelAI_CardListContains` | 0x02347DD4 | 133 | 35 |
| `DuelAI_FindCardPair` | 0x02347DF4 | 5 | 2 |
| `DuelAI_IsPrimaryDefenseCard` | 0x0235A9D8 | 3 | 0 |
| `DuelAI_IsDefenseCard` | 0x0235A9EC | 4 | 1 |
| `DuelAI_IsExtraPriorityCard` | 0x0235AA14 | 2 | 0 |

[The check](../tools/check_shift.py) scans the original text again
and requires a matching `thumb_call` record for every site. Moving
the entire overlay preserves distances between callers and callees,
so comparing only the shifted binary would miss these omissions.

The [conditional priority check](code_progress.md#priority-target-selection)
at 0x022DA6EC has two callers. Its list reader at 0x0235AA28 has one.
All three calls already had relocations. The outer predicate at
0x022DA7A8 had only four of its 13 calls recorded. Restore Thumb calls
at 0x0231F29E, 0x0231F2DA, 0x0231F3D0, 0x02321CBA, 0x0235E7CA,
0x02362A70, 0x0236CE5A, 0x0236F2CA and 0x02388358. Eight callers
compare the return value with zero. The one at 0x0236F2CA adds it to
another score. The scan now covers 206 calls across nine entries.

## Overlay 5 target rows

[Four row readers](code_progress.md#ai-target-scoring-and-fallback)
have 144 Thumb callers. Decoding the original instructions recovered
61 missing calls to 0x0235C2DC, four to 0x0235C310 and 20 to
0x0235C320. The one call to 0x0235C2EC was present. The original
text scan checks both the decoded destinations and relocation records.

Growing the evaluator for [Dragon Ravine](shift.md#change-dragon-ravine-scoring)
exposed a further 11 missing Thumb calls across 0x0235DFB0. The first
failure was an invalid fetch during the trial choice on update 125.
The reference run executed each site below. Without its relocation,
a call from moved code would land 20 bytes beyond the intended entry.

| Original sites | Destination |
| --- | --- |
| 0x0236CD48 | 0x022D7A8C |
| 0x0236CE4C | 0x022D3D68 |
| 0x0236CE74 | 0x022C9A34 |
| 0x0236CEA2 | 0x02355F60 |
| 0x02380F0C | 0x02347B8C |
| 0x02382BFE | 0x022C5AA4 |
| 0x02382C5C, 0x02382C90, 0x02382CA8 | 0x0230EC04 |
| 0x02389CB6 | 0x022DAEF0 |
| 0x02389D94 | 0x02310904 |

The check accounts separately for growth of the evaluator and its
wrapper. Only the former moves the wrapper's entry and both callback
pointers. Other candidate crossings still need instruction and caller
verification before arbitrary edits can be considered safe.

## Overlay 5 target scoring calls

Ten Thumb calls after 0x0235DFB0 return to code before that boundary.
They kept the right displacement in the original layout even without
relocation records. Add the following entries to overlay 5 in source
address order, all with kind `thumb_call` and module `overlay(5)`.

| Callee | Target | Call sites |
| --- | --- | --- |
| `DuelAI_GetTargetStats` | 0x0235C344 | 0x0235EA90, 0x0236136A |
| `DuelAI_ScoreTargetStats` | 0x0235DDD4 | 0x0235E034, 0x0235E992, 0x0235E9AA, 0x0236121A, 0x023613B0 |
| `DuelAI_ScoreTarget` | 0x0235DF74 | 0x02361132, 0x02361502, 0x02361544 |

Decode the two Thumb halfwords in the extracted overlay at each site.
Check the instructions that set up the arguments. The evaluator takes
two more stack arguments than its wrapper. At 0x0235E034 the second
one is −1. The calls at 0x0235E992 and 0x0235E9AA both use mode 0.
The [shift checker](../tools/check_shift.py) checks these destinations
in the original layout. The [Fossil Dig experiment](shift.md#limit-the-scoring-change-to-fossil-dig)
moves the callers by 24 bytes while the targets stay put. Other pairs
of halfwords resembling calls still need instruction and target checks.

## Overlay 5 target priority calls

The Thumb function at 0x023629E8 ends with a return at 0x02362A40.
Replace the unknown-size record with
`DuelAI_FindPriorityTarget kind:function(thumb,size=0x5a) addr:0x023629e8`.
The two alignment bytes precede the entry points at 0x02362A44 and
0x02362A50. Their loads at 0x02362A4C and 0x02362A58 point to
0x023629E9 with the Thumb bit set.

Four BL pairs in this function lacked records. All four call back
across the end of [the scoring unit](shift.md#limit-the-scoring-change-to-fossil-dig).
In the level 2 deal the monster filter reaches the first two. Calling
the unrestricted entry point on the same list also reaches the last two.
Merge these lines into `ov005/relocs.txt` in address order.

```text
from:0x023629fc kind:thumb_call to:0x0235c464 module:overlay(5)
from:0x02362a06 kind:thumb_call to:0x0235c2dc module:overlay(5)
from:0x02362a1c kind:thumb_call to:0x022da7a8 module:overlay(5)
from:0x02362a2a kind:thumb_call to:0x023481bc module:overlay(5)
```

[The shift check](../tools/check_shift.py) also checks the two direct
calls to the scoring function and both callback pointers. Moving the
entire overlay preserves the relative distance of internal calls.
The 24-byte insertion tests the change in distance across this cut.

## Overlay 3 field slots and graveyard race

The first slot starts at `gDuelState + 0x34`. Its flags at +0x10 and
the disabled zone mask at +0x1680 had separate symbols inside the
state. To reproduce the folds on a tree with the old symbols, preview
both commands with `-n`, then repeat without it.

```sh
python tools/dsd_fix.py -n fold-symbol ov003 data_ov003_0229acd8 gDuelState
python tools/dsd_fix.py -n fold-symbol ov003 data_ov003_0229c314 gDuelState
```

The first fold redirects 359 loads in overlay 3 and 121 in overlay 5.
The second redirects 179 and 13. All 672 retain their original
destinations including any existing addends.

[check_shift.py](../tools/check_shift.py) scans the original Thumb
calls as well as checking relocated destinations. A call within a
block can keep its displacement even when its relocation is missing.
Of 165 calls in overlay 3, 66 needed records. These comprise 46 to
`Duel_IsFieldCardActive`, two each to `Duel_GetLastFieldOrderOnSide`
and `Duel_GetLastFieldOrder`, and 16 to `Duel_GetGraveyardRace`.
Overlay 5 already had all 23 calls to the active card check and 34
to the race reader.

## Overlay 3 target rules

The literal at 0x02243FA4 points to the first callback field at
0x022713C8, four bytes into the [rule table](code_progress.md#duel-target-lists).
The preceding literal points to the start of row zero. Fold the
interior symbol before renaming the base to `gDuelTargetRules`.

```sh
python tools/dsd_fix.py fold-symbol ov003 data_ov003_022713c8 data_ov003_022713c4
```

Only the load at 0x02243FA4 changes to use addend 4. The relocation
**from** 0x022713C8 stays a Thumb pointer to 0x0223CBEC. The table
ends at 0x022754E0. The comparison covers all 1,389 pointer relocations
and the 12 relocations of the three functions at 0x02243F38–0x0224401C.
The last word at 0x02244018 is the byte offset of the count field.

## Overlay 3 summon requests

The Thumb entry at 0x0226925C takes a face-up flag and a separate
position. Its wrapper at 0x02269314 passes 2 for the position.
Decoding the original overlay gives 35 Thumb calls to 0x0226925C.
Only the Last Turn call at 0x02256DF6 and the wrapper at 0x0226931A
already had relocations. The other 33 now have `thumb_call` records
in overlay 3. The [linked request unit](../src/ov003/duel_summon_request.c)
uses the existing relocations at 0x02269048–0x022690F0.

The [position edit](shift.md#fix-dreadmasters-summon-position) grows
the handler from 0x104 to 0x108 bytes. Moving subsequent code by four
bytes breaks the opening deal. The preceding function returns before
its pool. The only two pointers into the handler both target the Thumb
entry, and no direct branches enter it. The [mod layout](../tools/link_layout.py)
keeps the original space and places the resized handler at 0x0226C210
when this is the only resized unit. The [ARM check](../tools/check_dreadmaster.py)
verifies both pointers against the linked symbol.

## Overlay 3 Dreadmaster resolution

Both 0x0226D858 and 0x022892E8 contain the Thumb pointer 0x022218B9.
The placeholder `func_ov003_022218b9_unk` had no size. Check the
range with `python tools/dsd_fix.py -n merge-function ov003 0x022218b8 0x022219bc`
before applying it. The Thumb dispatch at 0x022218D0 adds one of
five signed halfwords at 0x022218D2 to 0x022218D4. They point to
cases within the function. The three pool words at 0x022219B0,
0x022219B4 and 0x022219B8 belong to the same unit.

The two Thumb wrappers at 0x021CF310 and 0x02269314 each span
12 bytes. Decoding the original BL instructions gives 135 missing
`thumb_call` records in overlay 3. Of these, 51 target the first
wrapper and 72 target the second, including one call each from
Dreadmaster. The remaining records cover the handler's other 11
calls and the call at 0x0226931A to 0x0226925C. The call at
0x021CF316 already had a relocation. Check the moved module with
`ninja shift-ov003` and the [summon limit test](shift.md#set-dreadmasters-summon-limit).

## Overlay 3 target reaction predicate

Expand the zero-size placeholder at 0x022460C0 to 0x02246128.
The Thumb jump table at 0x022460D6 has 12 byte offsets. Both literals
at 0x02246120 and 0x02246124 belong to the function. The preceding
routine returns before its literal at 0x022460BC. The only incoming
reference found is the existing Thumb pointer at 0x022462BC.

[link_layout.py](../tools/link_layout.py) reserves the 104-byte span
for a resized predicate in mod links. The [equipment example](shift.md#keep-axe-of-despair-on-reptilianne-servant)
moves the 228-byte target writer to 0x0226C210 and the 160-byte
predicate to 0x0226C2F4. Check the pointer against the linked entry
with bit zero set. The inferred total code size changes by two bytes
when the new unit splits the gap.

## Overlay 3 monster counts and field checks

Five [functions](code_progress.md#monster-counts-and-field-checks) have
40 direct Thumb calls in overlay 3 and 56 from overlay 5. Add 27 missing
overlay 3 calls, respectively 2, 10, 3, 4 and 8 to 0x021AD334,
0x021AD380, 0x021AD3C8, 0x021B0828 and 0x021B0838.

Growing the last two functions' unit first exposed a stale BL at
0x02246B68 to 0x021A36EC. A scan found 3,751 missing backward calls
across 0x021B0828–0x021B0848 to 245 existing Thumb functions, including
that call. The [Servant example](shift.md#let-reptilianne-servant-ignore-opposing-monsters)
grows the unit by 100 bytes. [Its test](../tools/check_reaper.py)
independently decodes all 7,099 crossing Thumb calls in both directions
and checks their new destinations. Start at 0x02196848 to exclude
earlier ARM BLX instructions that resemble Thumb BL pairs.

The [two-turn replay](shift.md#replay-two-normal-summons-in-melonds)
also needs seven Thumb BLX records. At the first Draw Phase, the
call originally at 0x021C11B2 moved by 100 bytes but kept its old
displacement. It landed at 0x0214B4F4 instead of 0x0214B490.
Add this call and the calls at 0x021C38DA, 0x021C38F8 and 0x021C391E
to the same function. The remaining sites at 0x02217E60, 0x02218072
and 0x022422F8 call `Duel_ClearMemory` at 0x0214C1D4. The growth test
now checks all 138 Thumb BLX calls from the following code back to
the initial ARM region, using the aligned PC.

### Field checks with a temporary source

The third entry at 0x021B0848 has 20 direct calls in overlay 3 and
two in overlay 5. Only 0x021CC404 and 0x021CE60E had records in
overlay 3. Decode Thumb BL pairs from 0x02196848 to 0x0226C210
(exclusive) with [check_shift.py](../tools/check_shift.py). For each
missing call to this entry, add `kind:thumb_call to:0x021b0848 module:overlay(3)`
at the original site in overlay 3's relocation list.

The 18 sites are 0x021C4602, 0x0223F270, 0x02244E4C, 0x02245896,
0x022458C4, 0x02245B82, 0x02245E00, 0x02245E26, 0x02245EBC,
0x02246346, 0x02246426, 0x022468B2, 0x0224696E, 0x02246AA8,
0x02246B9A, 0x022503CE, 0x02255442 and 0x02257902. Keep the existing
overlay 5 records at 0x022DD8E4 and 0x0231D0D6. Run
`ninja sha1 shift-ov003 shift-ov005` to check both caller sets.

## Overlay 3 effect lookups

The two [reader units](code_progress.md#effect-lookups) have 852 direct
Thumb calls within overlay 3 and 179 from overlay 5. Decoding the BL
destinations identified 308 missing overlay 3 relocations. Add one
to 0x021A1238, 228 to 0x021A1430 and 79 to 0x021A14B4. All overlay 5
calls already have records. [The shift check](../tools/check_shift.py)
checks the counts by destination in each caller overlay.

## Overlay 3 field targeting

Bound the field choice writer at 0x02234634 to 0x108 bytes including
the pool at 0x02234720. Add its nine incoming overlay 3 calls and
the outgoing call at 0x02234714. Add three calls to the source test
at 0x021D2AD8 and one to the field CID reader at 0x021A36EC.
Overlay 5 already references the choice writer sixteen times and
the source test twice.

The [field target edit](shift.md#ignore-opposing-monster-effects-for-spirit-reaper) grows
0x022347B0 from 0xD0 to 0xE0 bytes. The mod link keeps the original
span reserved and places the new code at 0x0226C210. Check its 30
incoming calls and decode the resized body separately. The overlay 5
probe moves the callers within the image while keeping the same
overlay load address.

## Overlay 3 single-target selector

Bound 0x02235604 to 0xFC bytes including its literal pool. The previous
routine returns at 0x022355F2 before its own pool. The four effect
tables already have 71, 61, 93 and 92 Thumb pointers to this selector
at row offset +0x14. Add the seven missing direct calls and twelve
missing outgoing calls. One of the latter targets the newly bounded
field helper at 0x022347B0 (0xD0 bytes). Add its other 29 incoming
calls as well.

The [single-target edit](shift.md#limit-and-automatically-select-a-revival-target) grows the selector by
16 bytes. The mod link reserves its old span and places the resized
routine at 0x0226C210. Check all 317 pointers and seven direct calls
against the linked address. The normal link keeps the original layout.

## Overlay 3 instance targets

Bound the Thumb function at 0x0223473C to 0x74 bytes and add
0x02234880 (0x40) and 0x021C750C (0x2A). The last unit ends at
0x021C7538 after alignment. These boundaries remove 278 bytes
from the inferred code total. The old span from 0x0223473C to
0x02234904 counted 456 bytes where the two functions cover 180.
The command wrapper accounts for the other two bytes of alignment.

The overlay 3 scan adds six, twenty and two Thumb calls to those
entries respectively, plus the call from 0x021C7530 to 0x021C3BC8.
Overlay 5 already references 0x0223473C. Check both shifted links
with the [selection test](../tools/check_revival_selection.py).

## Overlay 3 graveyard targets

Size the five Thumb placeholders. The first is a predicate shared
by several list builders. The other four callbacks serve 45, 50, 78
and 27 rows of the target table, respectively.

```sh
python tools/dsd_fix.py merge-function ov003 0x0223c824 0x0223c838
python tools/dsd_fix.py merge-function ov003 0x0223c9d0 0x0223c9ea
python tools/dsd_fix.py merge-function ov003 0x0223c9ec 0x0223ca10
python tools/dsd_fix.py merge-function ov003 0x0223ca10 0x0223ca2c
python tools/dsd_fix.py merge-function ov003 0x0223ca2c 0x0223ca50
```

Replace the old odd-address placeholder names in the rule table
with the four [callback names](../src/ov003/duel_graveyard_targets.c).
Keep the existing Thumb pointer relocations. The word at 0x0223C834
points to `Card_IsInArchetype` and the words at 0x0223CA0C and
0x0223CA4C point to the predicate.

In `overlays/ov003/symbols.txt` add the Thumb function at 0x0223C4E8
with size 0x42, ending after its return. Add zero-size Thumb placeholders
at 0x0223C1C4, 0x0223C52C and 0x0223C6AC to separate the surrounding
code. Each starts with a register save. The two bytes at 0x0223C52A
and the two at 0x0223C9EA are alignment. The report now excludes these
four bytes from its inferred code total. The six linked functions
add 212 matched bytes.

Decode Thumb BL pairs on halfword boundaries in the original overlay.
The 164 calls to 0x0223C4E8 span 0x0223C9AC through 0x02243A90.
Add their `thumb_call` records to `overlays/ov003/relocs.txt` with
owner `overlay(3)`. The calls at 0x0223C508 and 0x0223C520 inside
the dispatcher both need records targeting 0x0223C1C4. Check the
linked image with `ninja sha1 shift-ov003`.

## Overlay 3 field target filters

The adjacent callbacks have zero sizes in the initial symbol list.
Each ends with a mask literal. Set their bounds before splitting out
`src/ov003/duel_field_targets.c`.

```sh
python tools/dsd_fix.py merge-function ov003 0x021db3bc 0x021db3cc
python tools/dsd_fix.py merge-function ov003 0x021db3cc 0x021db3dc
python tools/dsd_fix.py merge-function ov003 0x021db3dc 0x021db3ec
```

Add Thumb BL relocations at 0x021DB3C0, 0x021DB3D0 and 0x021DB3E0
to `Duel_CheckFieldTargetMask` at 0x021D6E40 in the same overlay.
The existing 25 Thumb pointers include 23 effect rows and two literals
at 0x021D985C and 0x021DE4FC. Preserve them when the
[unit grows](shift.md#limit-typhoon-to-set-cards).

## Overlay 3 destruction callbacks

The two effect callbacks end with a Thumb return and two bytes of
alignment each. Exclude padding from the function sizes and include
it in the 24-byte unit.

```sh
python tools/dsd_fix.py merge-function ov003 0x02204898 0x022048a2
python tools/dsd_fix.py merge-function ov003 0x022048a4 0x022048ae
```

Add the missing Thumb symbols at 0x02204674 (0x44 bytes), 0x022046B8
(0x6C) and 0x021CF388 (0x18), including their literal pools. The first
two form the target selection and transfer unit. The last now links
with the other [field transfers](#overlay-3-field-transfers). Restore 53 Thumb calls within overlay 3.

| Destination | Sites |
| --- | --- |
| 0x02204898 and 0x022048A4 | 12 and 6 direct calls in [CALLS](../tools/check_destruction.py) |
| 0x02204674 and 0x022046B8 | 25 and 2 other direct calls in the same list, plus 0x0220489A and 0x022048A6 respectively |
| 0x022349B0 | 0x02204682 and 0x022046C8 |
| 0x0224A924 | 0x022046A0 and 0x022046E8 |
| 0x021CF388 and 0x021CDD4C | 0x022046AE and 0x02204714 respectively |

Keep the existing 206 table pointers and the two comparisons at
0x021A8C94 and 0x021A8C98. Overlay 5 also loads the single-target
callback at 0x02315274. Check that literal after
[growing overlay 3](shift.md#return-only-the-selected-spell-to-hand).

## Overlay 3 field transfers

Add Thumb functions at 0x021CF374 (0x14 bytes), 0x021CF3A0 (0x48)
and 0x021CF3E8 (0x24). Keep the existing 0x021CF388 symbol and the
literal pools. These four functions form one unit ending at 0x021CF40C.
The separate 0x021CDD4C function copies 36 bytes to the selection
block at offset 0x20. Fold the interior label and preserve all eight
references to the copied source.

```sh
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229de34 gDuelFieldSelection
```

The selection storage has other uses. Keep the existing aliases for
race selection at 0x0229DE54 and response handling at 0x0229AB9C.

Decode the Thumb BL pairs in the original overlay. For each of the
following targets add the missing `thumb_call` records in module
`overlay(3)`. The 86 additions bring these destinations to 100 calls.

| Target | Total calls | Added |
| --- | ---: | ---: |
| 0x021CDD4C | 50 | 37 |
| 0x021CF374 | 37 | 37 |
| 0x021CF388 | 10 | 9 |
| 0x021CF3A0 | 1 | 1 |
| 0x021CF3E8 | 2 | 2 |

[CALLS](../tools/check_destruction.py) lists the 94 sites outside
resizable units. The other six are the four calls to 0x021CDD4C
at 0x021CF382, 0x021CF396, 0x021CF3D8 and 0x021CF402, plus the
two calls from the destruction unit at 0x022046AE and 0x02204714
listed above. Verify the base, the main and overlay 3 shifts and
[the resized target unit](shift.md#banish-the-selected-spell).

## Overlay 3 Last Turn callbacks

The lookup at 0x0224A118 searches tables of 24-byte records. The row at
0x02280884 holds CID 0x151E, three Thumb pointers and two nulls. The
pointers led to three zero-size placeholders. The following ranges
include the literal pools and end at the next function.

```sh
python tools/dsd_fix.py merge-function ov003 0x021de730 0x021de740
python tools/dsd_fix.py merge-function ov003 0x021f59d4 0x021f5a1c
python tools/dsd_fix.py merge-function ov003 0x02214ee4 0x0221500c
```

The first callback in table order, 0x02214EE4, skips nonzero effect kinds
and dispatches stages 0x7B through 0x80. The six halfwords starting at
0x02214F04 are signed offsets from 0x02214F06. Instructions resume at
0x02214F10. The common return ends at 0x02214FEC, followed by eight
words. The call at 0x02214FC4 already had a relocation.

| Missing Thumb call sites | Destinations in the same order |
| --- | --- |
| 0x02214F20, 0x02214F2C, 0x02214F38, 0x02214F44 | 0x0224AA94, 0x0219A818, 0x0224BA34, 0x0224BBB0 |
| 0x02214F70, 0x02214F90, 0x02214FE0 | 0x021C479C, 0x021CF75C, 0x021D2584 |
| 0x021CF762, 0x021DE734 | 0x021CDD4C, 0x021D6E40 |

Two destinations had no symbol. The 12 bytes at 0x021CF75C pass 14
and 0 as the last two arguments before returning. The 36 bytes at
0x0224BA34 set up field query 9 and end with the two existing pointer
loads at 0x0224BA50 and 0x0224BA54. The callback at 0x021DE730
passes 0x811 to 0x021D6E40. The third callback at 0x021F59D4 compares
adjusted LP and the active side. Its three RAM pointers already had
relocations.

The two new entries add 48 bytes to the report. The explicit extents
at 0x021DE730 and 0x02214EE4 each add two bytes to the previous
inferred sizes. [The LP check](../src/ov003/duel_last_turn.c) and
[resolver](../src/ov003/duel_traps.c) link from C. The [target filter](../src/ov003/duel_last_turn_target.c)
now links from C as well. The Thumb pointer at 0x0228088C selects it.
Its call at 0x021DE734 matches the single relocation at offset 4. The
literal at 0x021DE73C is the [target mask](shift.md#change-the-last-turn-target-filter).
The two helpers still use original objects. The resolver adds 296 bytes to the preceding unit,
ending at 0x0221500C. Its eight Thumb calls and seven address literals
match the delinked object. The last word, 0xB3C, is a stride. The Thumb
pointers at 0x02280888 (effect row 365) and 0x0226DDEC (index 75 from
0x0226DCC0) both point to `Duel_ResolveLastTurn` with bit zero set.
See the [linked execution check](shift.md#last-turn-and-the-replay-result)
for the observed stages and the limits of the supplied request.

### Field target effects and command 53

Preview with `-n`, then run
`python tools/dsd_fix.py merge-function ov003 0x022087b4 0x02208848`.
The original placeholder covers a 148-byte Thumb callback including
its literal pool. Add Thumb entries at 0x021C47CC (72 bytes),
0x022078FC (10), 0x02207908 (192) and 0x022079C8 (62). Keep two
bytes of padding after each short function ending at a halfword boundary.
The three C units have 15 relocations, including the selection result
at 0x02208844. The compiler and delinked objects agree on every target.

The new records restore 352 Thumb calls in overlay 3. Scan the original
text for calls to 0x021C479C, 0x021C47CC, 0x022078FC, 0x02207908,
0x022079C8 and 0x022087B4. Including existing records, the counts
are 362, 65, 10, 7, 5 and 1. Also check the outgoing calls in the
three units. The [Piaano test](../tools/check_piaano.py) checks
the direct call at 0x02209482, 27 table pointers and the literal
at 0x02315294 in overlay 5 after moving the callback.

For mod placement, round each input text section up to four bytes
before summing. The three choice routines occupy 268 bytes rather
than the 264 bytes of instructions. Ignoring either gap would move
the unit even in an unedited mod.

### Resized duel choices

Size the shared callback with `dsd_fix.py merge-function ov003 0x02236618 0x022366a8`
after previewing with `-n`. The two adjacent entry points in the symbol
list start at 0x02236538 and 0x022366A8. Add the choice writer at
0x022345F4 (64 bytes) and the request at 0x0225BE1C (16 bytes).
Restore all 20 Thumb calls to the writer and four to the request.
The calls at 0x0223461E and 0x0223668C target 0x021C3BC8. The call at
0x0225BE26 targets 0x0225BD40. Six table pointers target the callback
with the Thumb bit set. The [ARM check](../tools/check_dna_surgery.py)
reads all six, including those outside the trap table.

Growing the [callback](shift.md#change-the-type-declared-by-dna-surgery)
in place by 24 bytes broke the opening deal. Many Thumb calls across
this range still lack relocation records. For mod links only,
[link_layout.py](../tools/link_layout.py) reserves the original span of
a resized choice unit and places its code before `OV003_TEXT_END`.
The edited callback starts at 0x0226C210 when it is the only change.
The following routine stays at 0x022366A8. This costs the full size
of the moved unit. The reference and shift links keep the original
ordering. The [field type readers](#field-type-readers-and-rivalry) also
use this layout. Check incoming
calls, pointers, control flow across both boundaries and section
alignment before adding other units.

### Field type resolver

Keep 0x021B88F0–0x021B8D78 together. The two literal pools and the
jump table at 0x021B8C3C belong to the same function. The existing
19 Thumb calls and nine address loads match the C object, including
the recursive call at 0x021B89D6. The [tie edit](shift.md#give-dna-surgery-priority-over-piaano)
grows the function from 1,160 to 1,184 bytes and moves it to 0x0226C210.
The field test checks the calls at 0x021B4576, 0x021B73C0, 0x021B8D9A
and 0x021D7E9E and the Thumb pointers at 0x021B8D80 and 0x021B8D8C.

### Field attribute resolver

The field slot's effect list head at offset 0x0A sits at
`gDuelState + 0x3E` for the first slot. The literal at 0x021B9150
loads this address. On the old configuration, preview the fold with
`-n` after the script name.

```sh
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229acd2 gDuelState
```

This changes 80 loads in overlay 3 and 11 in overlay 5. All 28
relocations in the resolver match, including its recursive call
at 0x021B8F2E. The [priority test](shift.md#prefer-the-earlier-field-attribute)
checks the three incoming calls at 0x021B31B2, 0x021B4582 and
0x021B92C4 and the two Thumb pointers at 0x021B92AC and 0x021B92B8
after moving the function.

### AI revival preview

```sh
python tools/rename_symbol.py func_ov005_02351484 DuelAI_HasSingleTarget
python tools/rename_symbol.py func_ov005_02351498 DuelAI_PreviewFieldTarget
python tools/rename_symbol.py func_ov005_022dc528 DuelAI_BeginSimulation
```

The first reader takes 0x12 bytes. Keep the two alignment bytes
before the next function at 0x02351498. The four outgoing Thumb
calls belong to the second function. Add the missing overlay 5
`thumb_call` at 0x023154B8 targeting 0x02351484. Its other callers
are 0x0235164E and 0x023831FA. Both calls to the preview at
0x023516A4 and 0x02351A9A already have records.

The [Call of the Haunted edit](shift.md#skip-one-revival-in-the-ai-preview)
grows the preview by 12 bytes. The two entries move to 0x02391590
and 0x023915A4. Check all five calls against the linked addresses.

### AI field score refresh

```sh
python tools/rename_symbol.py func_ov005_023830f4 DuelAI_RefreshFieldScores
python tools/rename_symbol.py func_ov005_02351508 DuelAI_EvaluateFieldScores
```

The 448-byte unit at 0x023830F4 has 14 calls and seven loads.
Preserve the two BSS bases used by the copy path. The addresses
0x022C3DAC + 0x24 and 0x022C3F6C + 4 also equal the start of each
side in the work area based at 0x0229DEAC. Replacing the two bases
with the work area changes the relocations.

Add overlay 5 `thumb_call` records at 0x0232FB70 and 0x023795EA
targeting 0x023830F4. The preceding instructions pass 1 and 0.
The [higher score edit](shift.md#keep-the-higher-field-score-after-one-pass)
adds 32 bytes and moves the function to 0x02391590. Verify all
15 calls, including the ones at +0x10 in both readers.

### AI field score readers

```sh
python tools/rename_symbol.py func_ov005_023511fc DuelAI_GetFieldScore
python tools/rename_symbol.py func_ov005_0235122c DuelAI_GetSecondaryFieldScore
```

Keep the two 0x30-byte functions together. The next entry at
0x0235125C falls outside this unit. Both functions already have
calls to 0x0226969C and 0x023830F4 and a load of 0x0229DEAC.
Scan the original overlay 5 text on halfword boundaries for Thumb
BL pairs. Add 144 missing calls to 0x023511FC and four to 0x0235122C
as `thumb_call` records in overlay 5. The latter four sites are
0x02322EEA, 0x02327850, 0x02328DC4 and 0x02351280.

The [score edit](shift.md#treat-small-positive-field-scores-as-neutral)
grows the first function by 16 bytes. The mod link moves the two
entries to 0x02391590 and 0x023915D0. Both field tests decode all
239 primary and 12 secondary calls against the linked addresses.

### AI attribute ranking and preferences

Preview each rename with `-n` after the script name.

```sh
python tools/rename_symbol.py func_ov005_023909a4 DuelAI_RankAttributes
python tools/rename_symbol.py func_ov005_0235aae4 DuelAI_GetAttributePreference
python tools/rename_symbol.py data_ov005_023983fc gDuelAIAttributePreferences
```

The existing Thumb calls at 0x0239135E and 0x023909E8 target the
ranker and lookup. The literal at 0x0235AB00 points to 133 sorted
CID and mask pairs at 0x023983FC–0x02398610. Keep the existing
relocations. Both code objects match all six relocations and the
table matches all 532 bytes. The [tie change](shift.md#change-ai-attribute-preferences)
exercises the caller after moving the ranker.

### Attribute selection and the field prompt

Preview each command with `-n` after the script name.

```sh
python tools/dsd_fix.py merge-function ov003 0x0225c81c 0x0225c8f0
python tools/rename_symbol.py func_ov003_0219ad0c Duel_RequestAttributes
python tools/rename_symbol.py func_ov003_0225b6a0 DuelSelection_UpdateAttributes
python tools/rename_symbol.py func_ov003_0225c81c DuelSelection_ChooseFieldAttribute
```

Recover the Thumb calls from 0x0225C882 and 0x0225C896 to
`Duel_CountBits` at 0x021A1A84 and from 0x0225C8B6 to
`Duel_RequestAttributes` at 0x0219AD0C. The table pointer at
0x0228EFA0 already targets 0x0225C81D. The dispatcher calls
0x0225B6A0 from 0x02259768. The three objects match all 16
relocations. The [menu edit](shift.md#limit-dna-transplant-choices)
grows the separate effect callback from 212 to 220 bytes and moves
it to 0x0226C210 in the mod link.

### DNA Transplant and attribute requests

Preview the following commands with `-n` after the script name. Before
the second rename, add the missing symbol
`func_ov003_02259a9c kind:function(thumb,size=0x22) addr:0x02259a9c`.
The unit ends at 0x02259AC0 after two padding bytes.

```sh
python tools/dsd_fix.py merge-function ov003 0x022378e4 0x022379b8
python tools/rename_symbol.py func_ov003_022378e4 Duel_SelectEffectAttribute
python tools/rename_symbol.py func_ov003_02259a9c DuelSelection_StartAttribute
```

Restore nine Thumb calls to 0x02259A9C at 0x02210030, 0x02210044,
0x0221D2D0, 0x02220B72, 0x0222A880, 0x02236F9C, 0x02237940,
0x02237DB4 and 0x02238EBA. The call at 0x0223798E targets 0x021C3BC8.
The [ARM test](../tools/check_dna_surgery.py) checks the three pointers
at 0x0227CCC8, 0x02281618 and 0x02288FC8 after moving the callback
with the [mod layout](#resized-duel-choices).

### Field attribute readers and Gozen Match

On the original symbols, preview each command with `-n` after the script
name. The overlay 5 unit ends at 0x0232D8FC, two alignment bytes past
the callback.

```sh
python tools/dsd_fix.py merge-function ov005 0x0232d878 0x0232d8fa
python tools/rename_symbol.py func_ov003_021b8e48 Duel_ResolveFieldAttribute
python tools/rename_symbol.py func_ov003_021b92a4 Duel_GetFieldAttribute
python tools/rename_symbol.py func_ov003_021b92b0 Duel_GetFieldBaseAttribute
python tools/rename_symbol.py func_ov003_021b92bc Duel_GetFieldAttributeMask
python tools/rename_symbol.py func_ov003_021b938c Duel_HasFieldAttribute
python tools/rename_symbol.py func_ov005_0232d878 DuelAI_CheckGozenMatch
```

Restore the Thumb call at 0x021B4582 to 0x021B8E48 and 4, 21 and 49
calls to 0x021B92A4, 0x021B92BC and 0x021B938C in overlay 3.
In overlay 5, 0x0232D88E calls 0x023511FC. The calls at 0x0232D89C
and 0x0232D8D0 target 0x022C6474.

The [ARM test](../tools/check_field_attribute.py) decodes 137 references
to the four readers in overlay 3 and 35 in overlay 5, including the ARM
BLX at 0x021730BC and the pointer at 0x02379AD4. In the two
[resizing examples](shift.md#change-field-attributes) the readers move
to 0x0226C210. Removing a case shrinks the unit from 256 to 240 bytes
and moves the callback to 0x0232D958. Adding a case grows the unit to
264 bytes and moves the callback to 0x0232D978.

### Field type readers and Rivalry

On the original symbols, preview each command with `-n` before the
subcommand. Keep the final two alignment bytes in the overlay 5 unit,
outside the 130-byte function. Ending the unit at 0x02320BBA moves the
next entry from 0x02320BBC to 0x02320BBE.

```sh
python tools/dsd_fix.py merge-function ov003 0x021b8d78 0x021b8d84
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229acd0 gDuelState
python tools/dsd_fix.py merge-function ov005 0x02320b38 0x02320bba
```

The position halfword at +0x3C has 237 loads in overlay 3 and 141
in overlay 5. Restore 2, 3, 18 and 101 Thumb calls in overlay 3 to
0x021B88F0, 0x021B8D78, 0x021B8D90 and 0x021B8E30 respectively.
In overlay 5, 0x02320B4E calls 0x023511FC. The calls at 0x02320B5C
and 0x02320B90 target 0x022C6474.

The [field test](../tools/check_field_race.py) decodes 187 references
to the four readers in overlay 3 and 16 in overlay 5. These include
an ARM BLX at 0x02173268 and a pointer at 0x02379AD0. In the
[combined edit](shift.md#let-laquari-count-as-a-machine) the readers
start at 0x0226C210 and the choice callback follows at 0x0226C2EC.
The Rivalry callback moves from 0x02320B38 to 0x02320CB8.

### Field value commands

Fold the first slot's value back into the player block. On the old
symbols, preview with `-n` before the subcommand.

```sh
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229acd4 gDuelState
```

This preserves 88 loads in overlay 3 and 58 in overlay 5 with addend
0x40. The command handler uses this literal at 0x021BE2D0. Scan Thumb
BL pairs through the end of overlay 3 text at 0x0226C210. There is one
call to 0x021BE254, 54 to 0x021C7CAC and five to 0x021C7CDC. Restore
44 missing `thumb_call` records to the setter, including 0x02236654,
and two to the adder. All target overlay 3. The [shift check](../tools/check_shift.py)
compares the decoded sites with the relocation records.

### Shared duel state

The LP load indexes `gDuelState` (0x0229AC94) by side with a stride of
0xB3C. The turn comparison uses a literal for base + 0x3080 and a load
at +0x34. Accessing `activeSide` at 0x30B4 in the [shared declaration](../include/variables.h)
reproduces both offsets. The same block contains the token count at
0x3138 and the tokens at 0x313C, read by `Text_Get` in main.

On the original split symbols, preview each command with `-n` before
the subcommand. Use the current base name if it has already been renamed.

```sh
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229dd14 data_ov003_0229ac94
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229dd94 data_ov003_0229ac94
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229ddd0 data_ov003_0229ac94
```

The new addends are 0x3080, 0x3100 and 0x313C. All 1,283 loads retain
their destinations and module ownership, including 935 in overlay 3,
347 in overlay 5 and one in main. The callback object has three absolute
relocations at +0x38, +0x40 and +0x44, to `gDuelResponse`, `gDuelState`
and `gDuelState + 0x3080`. The 0xB3C stride at +0x3C stays a literal.
The block's full extent and token capacity remain open. The next
observed field after the tokens is the query kind at +0x314C. The
declaration spans four words between these offsets. No bounds check
is implied. The selection handler at 0x0224C314 stores the zone at
+0x317C and the index at `gDuelFieldSelection` (+0x3180 from the base).

The Last Turn resolver reads flags at +0x1678 through a load at
+0x78 from an interior pointer. Preview this fold with `-n` on the
old symbols. It preserves 110 destinations in overlay 3 and three
in overlay 5. The resulting literal at 0x02214FF0 has addend 0x1600.

```sh
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229c294 gDuelState
```

### Drop Off and Fiend Comedian

Rows 363 and 364 of the third effect table (0x02280854 and 0x0228086C)
hold CIDs 0x151C and 0x151D. Each has a resolver at +4, zero at +8
and an activation callback at +12. A callback result of 1 allows a second
check if one exists. Neither row has one. Last Turn has one but returns
2 on success. The [three conditions](../src/ov003/duel_last_turn.c) now
link in one 256-byte unit with nine relocations. The original source
file boundary is unknown.

The [resolvers](../src/ov003/duel_traps.c) also link from C. The unit
starts at 0x02214DC0 with `Duel_ResolveDropOff` (38 bytes, two calls).
Two alignment bytes precede `Duel_ResolveFiendComedian` at 0x02214DE8
(252 bytes, seven calls and five address literals). All 14 relocations
match the delinked object. The next resolver, Last Turn, starts at
0x02214EE4 and now shares this unit. The 150 graveyard words
in the player layout span +0x55C up to the banished pile at +0x7B4.
That spacing alone does not establish a gameplay limit.

The four callbacks below had zero-size Thumb placeholders. On the old
symbols preview these commands with `-n` before the subcommand.

```sh
python tools/dsd_fix.py merge-function ov003 0x021f591c 0x021f596c
python tools/dsd_fix.py merge-function ov003 0x021f596c 0x021f59d4
python tools/dsd_fix.py merge-function ov003 0x02214dc0 0x02214de6
python tools/dsd_fix.py merge-function ov003 0x02214de8 0x02214ee4
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229aca4 gDuelState
python tools/dsd_fix.py fold-symbol ov003 data_ov003_0229aca8 gDuelState
```

The two fields at +0x10 and +0x14 count the player's deck and graveyard.
The folds preserve 171 loads in overlay 3 and 77 in overlay 5. The hand
search at 0x021A25A0 returns the index or −1. The checks at 0x021BAC00
and 0x021BA9AC test field restrictions on removing cards from the graveyard
and sending cards from the deck. The second receives a side but ignores it.

Five additional Thumb callees start at 0x021C7098, 0x021D2094, 0x021D2138,
0x021D2148 and 0x02259B88. The first takes a graveyard entry. The middle
three include two wrappers around the same deck transfer. The last packs
the slot and two nibbles for selection 17. Their sizes are 108, 164, 14,
32 and 64 bytes. These new symbols and the resolver boundaries add 384
bytes to the report's coverage. The rebuilt image retains its original size.

[The shift checker](../tools/check_shift.py) validates 22 additional Thumb
calls, three in the two conditions, eight in the resolvers and eleven in
the five callees. It skips the five signed offsets at 0x02214E02 and
stops before the literal pools. Removing any one of the new records fails
the check. The [play test](shift.md#change-the-fiend-comedian-deck-requirement)
uses a same-size edit. Moving the whole overlay would preserve internal
branch distances even if a relocation were missing. Arbitrary growth
inside this unit still needs checks for calls crossing it from other code.

## Frame task manager

`Task_Init` clears 0x4F4 bytes starting at 0x020B46F0. The loop
initializes twelve groups at offset 0x14 with a stride of 0x64.
The final list head follows at 0x4C4. The literal at 0x020099F0
points to offset 0x480. The next load adds 0x48 to reach the
`next` field of that final head. Keep the two offsets separate
to reproduce the instruction and the relocation.

On a checkout with the original split symbols, name the base
`sTasks` and the twelve bytes at 0x020A8B64 `sTaskMasks`. Both are
local to [task.c](../src/main/task.c). Preview the three folds
after naming the base.

```sh
python tools/dsd_fix.py -n fold-symbol main data_020b4704 sTasks
python tools/dsd_fix.py -n fold-symbol main data_020b4b70 sTasks
python tools/dsd_fix.py -n fold-symbol main data_020b4bb4 sTasks
```

Check for four loads at +0x14, one at +0x480 and three at +0x4C4.
Apply without `-n`. The eight targets retain their original addresses.
Verify the [group and retirement links](arm9_main.md#frame-task-manager)
in both the base and shifted builds.

## Ad-hoc parent data

The two literals at 0x0200F3C4 and 0x0200F400 point to the 64-byte
parent parameters at 0x020A9310. Their first word and the literal
at 0x0200F3FC point to the 112-byte buffer at 0x020B4CC0. Keep
both symbols local to [link_adhoc_params.c](../src/main/link_adhoc_params.c).
The code ends at 0x0200F404, the initialized data at 0x020A9350 and
the buffer at 0x020B4D30. All seven relocations agree, including
the pointer in the initializer. The separate send buffer starts at
0x020B4C40. Keep the task pointer at 0x020B4C2C visible to the
[separate control and discovery units](arm9_main.md#ad-hoc-game-code-in-c).
These changes need no relocation edits.

## Overlay 3 fusion recipes

The Thumb entry at 0x02231ECC scans both tables, writes each matching
fusion CID once and returns the count. The call at 0x0236AD26 in
overlay 5 already targets it. The two literals at 0x02231F48 and
0x02231F4C end immediately before the next function. Give the
placeholder its full extent before naming it `Duel_ListFusionsForMaterial`.

```sh
python tools/dsd_fix.py merge-function ov003 0x02231ecc 0x02231f50
```

After naming the short table `gDuelFusionShort`, fold the unreferenced
label at byte 0x447. It lands in the high byte of the final halfword
of zero-based row 136, whose values are 7616, 6315, 26 and 26.
The linked table has no separate object there.

```sh
python tools/dsd_fix.py fold-symbol ov003 data_ov003_02270fdb gDuelFusionShort
```

## Overlay 5 fusion calls

Restore the two zero-size entries in overlay 5 before renaming them.

```sh
python tools/dsd_fix.py merge-function ov005 0x02313bfc 0x02313c28
python tools/dsd_fix.py merge-function ov005 0x02313c34 0x02313c98
```

Add the Thumb entry `func_ov005_023139d1_unk` at 0x023139D0 with
`size=0x0,unknown`. Decoding the Thumb BL pairs gives three missing
`thumb_call` records in `overlays/ov005/relocs.txt`, all in module
`overlay(5)`.

| Site | Destination |
| --- | --- |
| 0x02313C18 | 0x023139D0 |
| 0x02313C52 | 0x02313BFC |
| 0x02331D18 | 0x02313C28 |

The call at 0x02345EA4 already targets 0x02313C28. Keep the odd
Thumb pointer at 0x02313C30 to 0x02313BFD. The [shift check](../tools/check_shift.py)
scans the original text for all four direct calls, including both callers
of the ordinary callback in the [fusion unit](code_progress.md#ai-fusion-checks).

### Calls inside the fusion evaluator

Set the full extent of `DuelAI_TryFusion` before naming it. The last
literal is at 0x02313BF8. The previous unknown entry had an inferred
size of 554 bytes. The exact span is 556.

```sh
python tools/dsd_fix.py merge-function ov005 0x023139d0 0x02313bfc
```

Record three 12-byte Thumb wrappers at 0x0230F2FC, 0x0230F308
and 0x0230F314. Their literal loads already point to 0x0230F1D5.
The separate routine at 0x0230F320 occupies 0x2C bytes including
the literal at 0x0230F348. Keep it in the original object.

The original BL instructions give these missing `thumb_call` records
in overlay 5. All targets are in the same overlay.

| Site | Destination |
| --- | --- |
| 0x02313A34 | 0x02310CA8 |
| 0x02313A40 | 0x02310888 |
| 0x02313A52 | 0x0230EC04 |
| 0x02313A5E | 0x0230F2FC |
| 0x02313A74 | 0x0230EC04 |
| 0x02313A90 | 0x022D72B0 |
| 0x02313AC4 | 0x022DBF64 |
| 0x02313AD2 | 0x022DBF64 |
| 0x02313ADC | 0x0238064C |
| 0x02313AF2 | 0x023108D8 |
| 0x02313B7C | 0x02368724 |
| 0x02313BA0 | 0x02310A4C |
| 0x02313BA6 | 0x02380698 |

When [target scoring grows](shift.md#choose-between-two-fusions),
the destinations of the calls at 0x02313ADC, 0x02313B7C and
0x02313BA6 move. Before these corrections, the first call reached
the old address and faulted during Salida's first decision.
`check_ai_fusion_calls` checks the original records and the linked
destinations after growth.

### AI decisions after Future Fusion

The [two-target test](shift.md#watch-the-two-target-deck-in-melonds)
keeps Salida under AI control. With the 36-byte score bonus, the
first broken call occurs after Reinforcement of the Army resolves on
turn 1. The instruction at 0x02384972 moves to 0x02384996. Its old
displacement lands at 0x022C5AC8 instead of 0x022C5AA4.

Add two Thumb function symbols to overlay 5. The 12 bytes starting
at 0x023430F8 clear the halfword at 0x022C422C + 0x2C and return,
including the literal at 0x02343100. The next 0xA8 bytes at
0x02343104 read that state and dispatch a rule scan at 0x0234313E.
The final literal at 0x023431A8 precedes the existing function at
0x023431AC. Both routines remain in the original object.

Record the following `thumb_call` sites with owner `overlay(5)`.
The first two are local calls in the second routine. The remaining
24 are original BL pairs executed across the score change while
following the AI through turn 5. The [score check](../tools/check_shift.py)
checks their destinations after growth, including when overlay 3
also moves overlay 5.

| Original sites | Destination |
| --- | --- |
| 0x02343108 | 0x02355B68 |
| 0x02343172 | 0x02342490 |
| 0x0236AC2C | 0x022CEA44 |
| 0x0236DF36 | 0x022CCA50 |
| 0x02384972 | 0x022C5AA4 |
| 0x02386710, 0x02386738, 0x02386762, 0x023867F4, 0x023873C4 | 0x02355ED8 |
| 0x02386806 | 0x023430F8 |
| 0x02386812 | 0x02343104 |
| 0x02386822, 0x02387358 | 0x0234174C |
| 0x02386830, 0x02387368 | 0x02341768 |
| 0x02386848 | 0x02351294 |
| 0x02386A7C | 0x02355D80 |
| 0x02386A8A | 0x02355DB8 |
| 0x02386AF6, 0x023878B0 | 0x0230AC18 |
| 0x02387022 | 0x0234ECB0 |
| 0x0238737E | 0x02343260 |
| 0x02387390 | 0x0234326C |
| 0x023876BC | 0x02356C94 |
| 0x023876D2 | 0x022C64B0 |

Also record the neighboring branches in the AI turn dispatcher.
These sites are verified by disassembly separately from the trace.

| Original site | Destination |
| --- | --- |
| 0x023867D2 | 0x0230A4AC |
| 0x02386890 | 0x02343260 |
| 0x0238689A | 0x0234326C |
| 0x023868B2 | 0x023431AC |
| 0x023868E4 | 0x0230A4AC |

Two calls in the opposite direction matter on turn 3. The shop duel
in melonDS reached the field decision at 0x02342070 from 0x0234231E.
Unlike the preceding sites, the callers stay put while their targets
move. Add these `thumb_call` records in overlay 5 as well.

| Original site | Original target | Target after the score bonus |
| --- | --- | --- |
| 0x023421EC | 0x023808A0 | 0x023808C4 |
| 0x02342214 | 0x02380908 | 0x0238092C |

Without the correction, the second call reaches what was originally
0x023808E4, partway through the previous function. Its return pops
registers that this path never saved. The ARM duel can take a different
branch, so check both destinations even when that duel passes.

The counter checks in the routine at 0x0238EBC0 also need
`thumb_call` records in overlay 5. The call at 0x0238EBC6 reads the
limit at 0x02355B68. The one at 0x0238EBEE increments the counter
at 0x02355B88 after a successful result. With 36 extra bytes, the
uncorrected first call enters 0x02355B8C and skips two literal loads.

Check two contiguous regions of turn logic in the original overlay.
The large selector starts with a 0x1F4-byte stack allocation and ends
with the matching release and return at 0x0238E3DE. Keep its long
internal BL branches separate from calls back across the score edit.

| Original range (end excluded) | Backward calls across 0x0235DF74 | Added records |
| --- | ---: | ---: |
| 0x02386A00–0x0238784C | 59 | 36 beyond the trace above |
| 0x0238B2A8–0x0238E3E0 | 216 | 215 |

For these 251 additional sites, disassemble the Thumb BL pair in the
original image and record its target as `thumb_call` in overlay 5.
The new targets without established extents use the existing
`size=0x0,unknown` convention. The entry points have Thumb prologues.
The exact sites are in [the overlay records](../config/eur/arm9/overlays/ov005/relocs.txt).
`check_ai_turn_calls` checks the original instruction pairs against
those records during shift tests. The two-target check also compares
the linked calls with the original overlay after resizing the score
function. One execution covers only a subset of the branches.

Moving the entire overlay leaves these relative calls unchanged.
Testing internal growth is necessary to expose this failure. Other
decisions can still reach unrecorded calls.

### Target search calls in overlay 5

The Thumb BL at 0x023683D8 in the routine just before the effect step
encodes 0xFF00F7FF. It targets the start of the search at 0x023681DC.
Add this missing record in `overlays/ov005/relocs.txt`:

```text
from:0x023683d8 kind:thumb_call to:0x023681dc module:overlay(5)
```

The two calls at 0x023684F4 and 0x02368522 already have records.
The apparent short branch at 0x02368594 is part of the 0x0229E6AC
literal. No external short branch enters the unit. When the search
changes size, [the mod layout](../tools/link_layout.py) reserves its
468-byte span and moves it to the end of code. The [candidate count
test](shift.md#require-more-candidates-for-reinforcement) decodes all
three linked calls, including the one outside the effect step.

### Effect mode calls in overlay 5

The two entries at 0x023108D8 and 0x02310904 occupy 64 bytes.
The preceding function returns at 0x023108D4 followed by padding.
The second entry tail-calls the first through the literal at 0x02310914.
There are no incoming short branches or calls into the middle of the unit.

Decode the Thumb BL pairs in the original overlay at halfword offsets.
Add the missing `thumb_call` records to `overlays/ov005/relocs.txt` with
owner `overlay(5)`. The first entry needed 16 of its 20 calls and the
second needed 45 of its 57. [The shift check](../tools/check_shift.py)
requires every original record, even when both ends move together.

Growing the unit in place broke the opening duel. In a mod link,
[move this unit](../tools/link_layout.py) to the end of the overlay's
code when its size changes. Reserve its original span to preserve
other relative calls. The [hand condition](shift.md#wait-for-future-fusion-in-the-same-hand)
adds 44 bytes to the unit. Its entries move to 0x02391590 and
0x023915BC, and the rule tables move by 108 bytes.
[The deal check](../tools/check_salida.py) decodes all 77 linked
calls and checks 42 callback pointers against the new entry points.

### Prime Material rule and candidate masks in overlay 5

The Thumb callback ends with a return at 0x0232AFC8, a padding
instruction and the Dragon CID 0x1D8F at 0x0232AFCC. The next
callback starts at 0x0232AFD0. Replace the inferred size with 0x90.

```sh
python tools/dsd_fix.py merge-function ov005 0x0232af40 0x0232afd0
python tools/rename_symbol.py func_ov005_0232af40 DuelAI_CheckPrimeMaterial
python tools/rename_symbol.py func_ov005_02358008 DuelAI_GetCandidateFieldMask
```

Keep the two Thumb pointers at 0x02393070 and 0x02393078 and the
call to the score difference at 0x0232AF50. Decode the original
Thumb BL pairs at halfword offsets. Add the following `thumb_call`
records in [overlay 5](../config/eur/arm9/overlays/ov005/relocs.txt)
with owner `overlay(5)`.

| Target | Additional call sites |
| --- | --- |
| 0x02310D3C | 0x0232AF84 |
| 0x02315878 | 0x0232AFBA |
| 0x02358008 | 0x023154CA, 0x02316206, 0x023163AE, 0x0231D1B0, 0x02329D46, 0x0232AF98, 0x0232BDF4, 0x0233BDDE, 0x02379806, 0x0238F426 |

The eleventh mask call at 0x023532C2 was already recorded.
The [Falcon edit](shift.md#let-prime-material-falcon-check-its-zone) grows the callback
from 144 to 152 bytes and moves it to 0x02391590 in the mod link.
Check both table pointers and locate the outgoing calls by destination.

### Field score difference in overlay 5

The gap after the two score readers contains a Thumb entry at
0x0235125C. Its return at 0x0235128A precedes the work area pointer
and the 0x25F28 field offset. Add `DuelAI_GetFieldScoreDelta` with
size 0x38 to [symbols.txt](../config/eur/arm9/overlays/ov005/symbols.txt).
This adds 56 bytes to the reported total as well as the matched code.

Decode the original Thumb BL pairs on halfword boundaries. Add
`thumb_call` records to 0x0235125C in [overlay 5](../config/eur/arm9/overlays/ov005/relocs.txt)
from 0x0231B604, 0x02329CEA, 0x0232AF50, 0x0232BE00, 0x0232F6BA
and 0x0232F8F2. Keep the two reader calls and the pointer relocation
at 0x0235128C. The [tie edit](shift.md#break-field-score-ties-at-minus-one)
moves the secondary call from 0x02351280 to 0x0235127E within the
same 56 bytes. Locate both calls by destination in the linked code.

### AI attack targets in overlay 5

The original Thumb BL pairs identify four more `thumb_call` records in
[overlay 5](../config/eur/arm9/overlays/ov005/relocs.txt), all owned by `overlay(5)`.

| Target | Additional call sites |
| --- | --- |
| 0x02352638 | 0x02389504 |
| 0x02352678 | 0x0237A24C, 0x0237AB08, 0x0237B11E |

The three calls to 0x023512D4 were already recorded.
[The battle check](../tools/check_battle_preview.py) verifies the
three calls to the mask, four to `DuelAI_HasAttackTarget` and 19 to
`DuelAI_IsAttackTarget`.
When the mask grows, locate the call to the preview by decoding
its destination inside the relocated function. The original call
offset changes when the direct attack option is enabled.

### Battle predictions in overlay 5

Decode the original Thumb BL pairs at halfword offsets. Add the
following missing `thumb_call` records in [overlay 5](../config/eur/arm9/overlays/ov005/relocs.txt)
with owner `overlay(5)`.

| Target | Additional call sites |
| --- | --- |
| 0x022DC804 | 0x0236EEFE, 0x0236EF1E |
| 0x022DC82C | 0x022E214C, 0x022E33B8, 0x0238EF5E |
| 0x022DC8D8 | 0x022E326E |
| 0x022DC984 | 0x022E353A |
| 0x022DC9D4 | 0x0238AA3E |
| 0x022F0524 | 0x0236EEBC, 0x02377A92, 0x02377D40, 0x02377DE6, 0x02378040, 0x0238A8EC |

The [shift check](../tools/check_shift.py) covers 359 calls to the
19 entries. Growing the preview in place left 0x022E2E90 calling
the old address 0x0235A6A8 during a battle against a defender.
[Move resized units](../tools/link_layout.py) to the end of the code
and reserve 0x1FC bytes for the result helpers and 0x9C for the preview.
The [Idol edit](shift.md#value-one-direct-attack-in-the-ai-preview)
moves the preview to 0x02391590 and grows it from 156 to 240 bytes.
The [ARM check](../tools/check_battle_preview.py) decodes all twelve
calls to the preview and exercises the defender path.

### Download priority in overlay 5

The [optional priority for one download](formats/save.md#give-one-downloaded-opponent-an-extra-priority-card)
moves code after `DuelAI_IsPriorityCard` by 32 bytes. Trace Thumb BL
pairs across 0x022DA7EC in the original overlay. The download and story
searches expose three missing calls. The six story deals also reach
three in the Jurassic World callback. Add these `thumb_call` records to
[overlay 5](../config/eur/arm9/overlays/ov005/relocs.txt) with owner
`overlay(5)`. All destinations already have Thumb function symbols.

| Original sites | Destination |
| --- | --- |
| 0x022E1E4A, 0x022E1E5A | 0x022CC958 |
| 0x02314056 | 0x022C5B18 |
| 0x02314074 | 0x022C5B5C |
| 0x023140AE, 0x02341810 | 0x022C5AA4 |

Without the first record the resized caller branches to 0x022CC978.
`check_download_deck.py` decodes all six calls at their linked addresses.
Run `python tools/check_duel_ai.py build/eur/mod` as a separate control
for both single-spell hands. These checks cover the observed paths only.

### Duel result and pending download

The [save dialog](arm9_main.md#shorten-the-choice-confirmation) reads
two fields inside `gDuelSetup` at 0x020B878C. Fold both interior labels
into the parent with `tools/dsd_fix.py fold-symbol main` and keep the
field offsets as addends on all six loads.

| Former label | Field | Load sites by overlay |
| --- | --- | --- |
| `data_020b8f6c` | `pendingDownload` (+0x7E0) | 7 at 0x0215527C, 18 at 0x021572C4 |
| `data_020b8f1c` | `result` (+0x790) | 3 at 0x0214497C, 6 at 0x0215DF98, 7 at 0x02155280, 18 at 0x021572C8 |

The main BSS layout stays the same. The dialog clears the pending
request before testing the result or attempting to read a download.

## Overlay 18 dialog palette indices

The load at 0x02157710 points at two halfwords, 1 and 15, used by
`MainMenuDialog_UpdateButtonPalette`. The next symbol starts at
0x0215BC60. Assign 0x0215BC5C–0x0215BC60 in `.rodata` to
[menu_palette.c](../src/ov018/menu_palette.c) with the two contiguous
ARM functions at 0x021575BC–0x02157838. The preceding text gap stays
in the original object.

In `config/eur/arm9/overlays/ov018/symbols.txt`, replace
`data_ov018_0215bc5c` with the compiler's local initializer name
`@405` and mark the symbol `local`. This is an anonymous array
initializer, outside the C identifier syntax of `rename_symbol.py`.
Check the emitted name with
`python tools/mwcc_scan.py src/ov018/menu_palette.c MainMenuDialog_UpdateButtonPalette --show dsi/1.2p1`
and verify the local symbol and existing relocation with `ninja check`.

## Overlay 42 tile effects

The calls at 0x0215FF6C and 0x02160068 lead to the same tile handler.
It sets the selected tile to state 2 and branches by kind. Cases 4
and 5 display GAME 4016 and 4017. The call at 0x0215F960
passes 1 or 3, respectively, to `MemoryGame_RevealRandom`
(0x0215F7BC). The
[hint tests](formats/rpg_ws.md#give-a-new-board-a-single-card-hint)
check both messages and the number of timers set. The handler
remains in the original object. Reproduce the name change with

```sh
python tools/rename_symbol.py func_ov042_0215f834 MemoryGame_FlipTile --also tools/check_memory_prizes.py
```

## Overlay 7 duelist list

[duelist_list.c](../src/ov007/duelist_list.c) covers the single ARM
function at 0x0215CB28–0x0215CB74. The nine incoming calls in overlay 7
keep their original relocations. The helper has no outgoing relocations.
The caller at 0x02156DD4 uses its return value as a halfword index into
the [original positions](formats/save.md#how-a-list-selection-becomes-a-request).
The view at 0x021610A0 spans multiple BSS symbols. Leave those boundaries
intact and describe only the known prefix in [the header](../include/ov007/duelist_list.h).

The adjacent functions at 0x0215AD24 and 0x0215AD70 share
[duelist_selection.c](../src/ov007/duelist_selection.c). Use
`tools/rename_symbol.py func_ov007_0215ad24 DuelistList_ScrollToPage`
and `tools/rename_symbol.py func_ov007_0215ad70 DuelistList_ApplySelection`
on the original symbol table. Keep the existing BSS labels at
0x020B8AA0 and 0x0212606C. They address the team language bytes at
`gDuelSetup + 0x314` and the profile at `gSaveProfile + 0x2000`.
The original literals use those symbols directly at 0x0215AF84 and
0x0215AF80. All seven pointer relocations in the selection function
retain the original symbols and addends.

## Overlay 31 caption drawing

Keep the separate literal for the wide Latin flag at 0x020B2474.
It aliases `gTextState[TEXT_WIDE_LATIN]`. Both the character and
speaker paths set it for the text draw and restore it after resume.
At 0x021874BC the pointer at +4 selects the writable glyph buffer at
+8. Keep its original relocation.

Apply these names with `tools/rename_symbol.py --map` and include
`--also tools/check_story_text.py` for the two data references.

```text
func_ov031_0217451c StoryCaption_DrawSpeaker
func_ov031_02175ae0 StoryCaption_ReadTwoDigits
func_ov031_02175b18 StoryCaption_ReadThreeDigits
data_ov031_021874bc gCaptionGlyphBuffer
data_020b2474 gTextWideLatin
```

## Overlay 31 caption tags

The language load at 0x02175324 uses the same profile subregion as
overlay 7. Keep the shared declaration of `data_0212606c` in
`variables.h`. Its language field at +0x438 is the one at
`gSaveProfile + 0x2438`. The two glyph drawing paths also use
the same sub BG tile base. Name the adjacent accessor with
`python tools/rename_symbol.py func_ov031_02175338 StoryCaption_GetTiles`.

## Overlay 31 speaker columns and direct strings

Both units already have their relocations. Keep the 76-byte column
writer separate from the original frame routine at 0x021745E4.
The direct string initializer ends at 0x02175FF8 and takes a fifth
argument on the stack that it does not read. The prefix stays in the
original data object. Preview the map with
`tools/rename_symbol.py -n --map names.txt` and apply it without `-n`.

```text
func_ov031_02174598 StoryCaption_DrawFrameColumn
func_ov031_02175e28 StoryCaption_OpenStrings
data_ov031_02187544 gCaptionNamePrefix
```

## Overlay 31 message initialization

The ARM unit at 0x02175FF8..0x0217623C has two incoming calls at
0x021647BC and 0x021648A4. Keep all original relocations. Preview
the mapping with `tools/rename_symbol.py -n --map names.txt`, adding
`--also` for each Python file that reads the body symbol, then apply
it without `-n`.

```text
func_ov031_02175ff8 StoryCaption_OpenMessage
func_ov031_021745e4 StoryCaption_DrawSpeakerFrame
data_ov031_02187548 gCaptionEmptyText
data_ov031_021c9cac gCaptionBodyText
```

The empty string is also used by the direct string path at 0x02175E28.
Leave it and the 256-byte body buffer in the original objects. The body
precedes the lookup scratch buffer in BSS but its reader follows the
lookup in code. Assigning it to the reader creates a link order cycle.
The updated header renumbers nine compiler labels as recorded below.

## Overlay 31 localized lookup

Preview the two BSS names with the following command and apply it
without `-n`. The table stays in its original object. Mark
`sCaptionEntry` as `local` in the overlay symbol list.

```sh
python tools/rename_symbol.py -n --map names.txt --also tools/check_story_rewards.py --also tools/check_story_dialogue.py
```

```text
data_ov031_021c9a68 gCaptionCards
data_ov031_021c9dac sCaptionEntry
```

The unit at 0x02175C60..0x02175E28 owns the 256-byte entry at
0x021C9DAC and 80 bytes of aligned strings at 0x021874F4..0x02187544.
Replace the five generated data names at 0x021874F4, 0x02187508,
0x02187510, 0x02187520 and 0x02187534 with `@781` through `@785`
in order and append `local` to each. Compile this unit with
`-str reuse` so both paths refer to the same `system` string.
Objdiff credits the entry but omits the padded strings from its
matched data count. Check the linked bytes with `ninja sha1`.
The shared header also renumbers the labels in the next two units.

## Overlay 31 player name

The unit at 0x02175B74..0x02175C60 owns the 256-byte buffer at
0x021C9AAC and three strings at 0x021874E8, 0x021874EC and
0x021874F0. In the overlay 31 symbol list replace the generated
data names with `@677`, `@678` and `@679` in that order. Append
`local` to each line. These are compiler labels for `@J`, `@E` and
`@O`. Check the object symbols again if the declarations change.
Each string takes three bytes including the terminator. The compiler
emits separate data sections aligned to four bytes. Objdiff credits
the 256 bytes of BSS but omits the 12 bytes of padded strings from
the matched data count. Check the linked bytes with `ninja sha1`.

## Overlay 31 caption commands

The unit at 0x02174C90..0x021751FC also owns 16 bytes of read-only
data at 0x02181008. The compiler copies four decimal divisors to the
stack. Keep the existing load at 0x021751F4. In the overlay 31 symbol
list replace `data_ov031_02181008` with `@713` and append `local`.
This anonymous initializer is outside the C identifier syntax of
`rename_symbol.py`. Check the local name in the link map and run
`ninja check` after any change to the unit or its headers.

Preview the following map with `python tools/rename_symbol.py -n --map names.txt`
and apply it without `-n`. Update the Python readers of the two text
buffers separately.

```text
func_ov031_02174408 StoryCaption_CommandError
func_ov031_02175b74 StoryCaption_ReadFourDigits
func_ov031_02175bec StoryCaption_PreparePlayerName
func_ov031_02175c60 StoryCaption_LookupInsertion
data_ov031_021874c8 gCaptionCommandError
data_ov031_021c9aac gCaptionNameText
data_ov031_021c9bac gCaptionLookupText
```

## Overlay 31 caption update

Preview this map with `python tools/rename_symbol.py -n --map names.txt`
and apply it without `-n`. The update spans 0x0217579C to 0x02175AB8.
Its 20 calls include the recursive call at 0x021758E4. Existing
relocations cover the calls and three literals, including
`gCaptionScratch + 3` for the body glyph. The command reader remains
a separate object from the ROM.

```text
func_ov031_02174c90 StoryCaption_ReadCommand
func_ov031_0217579c StoryCaption_Update
```

## Overlay 31 field command tables

The [commands](../src/ov031/story_commands.c) at 0x02164B38–0x02165678
share one compilation unit. The race handler comes after the milestone
handler in code, but its shorter initializer comes first in `.rodata`.
Separating the two gives a cycle in the link order.

Claim 0x02180AD8–0x02180CA0 in the same unit. The last 296 bytes at
0x02180B78 are the independent story pack exclusions used by 0xB00. The local initializer at
0x02180AD8 is 32 bytes and the one at 0x02180AF8 is 128 bytes.
With `ov031/story_vm.h` included, mwcc names them `@1064` and `@897`.
Mark both `local` in the overlay symbols. These compiler names can
change with header declarations. Verify the offsets, sizes and
relocations before accepting new names from `ninja check`.

## Overlay 10 structure deck path

The [loader](../src/ov010/shop_structure_deck.c) owns the local
`sShopStructureDeckPath` at 0x02158764. Split the last 12 zero bytes
off as `data_ov010_02158774`. The original symbol ran to 0x02158780,
past the 16 bytes emitted by the compiler. Keep the relocation at
0x02157E00 pointing to the start of the format string.

## Overlay 1 shop pack lists

The [shop pack unit](../src/ov001/shop_packs.c) owns the 22 lists at
0x0214B760–0x0214B8CC. The contents agree with the corresponding
[story lists](#overlay-31-story-pack-lists). Equal-sized lists have a
different order. Check the linked addresses, including the pair tables
for packs 31, 35 and 36 at 0x0214B760, 0x0214B764 and 0x0214B768.

The 21 signed words copied to the stack occupy 0x0214B08C–0x0214B0E0.
With the current includes the compiler emits this local initializer as
`@962`. Split off the following four bytes as `data_ov001_0214b0e0`.
They are nonzero and do not belong to the initializer.

## Overlay 31 story pack lists

[Story pack checks](../src/ov031/story_packs.c) own the final 0xE3C
bytes of code and the 22 lists at 0x021882E8–0x02188454. Split the
last 12 zero bytes at 0x02188454 into their own symbol. They precede
BSS at 0x02188460 and fall outside pack 40's nine record indices.

Check the addresses of equal-sized lists in the linked map. With
file-level IPA, the compiler can permute them even if the symbols
and their individual contents match. For example, the single-pair
tables for packs 35, 36 and 31 must land at 0x021882E8, 0x021882EC
and 0x021882F0 respectively. Preserve their source declaration order
of 35, 31 and 36 with the current compiler settings.

## Overlay 31 caption scratch space

At 0x02175984 the body reader stores three bytes at offsets 3–5
from 0x021C9A40, then passes 0x021C9A43 to the glyph renderer. The
insertion reader uses the first three bytes. The speaker name starts
at offset 6 and the initializer clears 31 bytes. Keep the remaining
three bytes opaque. Linking just the first glyph realigns the next
BSS section to 0x021C9A44, moving the name and later buffers by one.

Before renaming the base to `gCaptionScratch`, fold the interior
symbols into the same allocation. With the original symbol names, run

```sh
python tools/dsd_fix.py fold-symbol ov031 data_ov031_021c9a43 data_ov031_021c9a40
python tools/dsd_fix.py fold-symbol ov031 data_ov031_021c9a46 data_ov031_021c9a40
```

The unit owns 0x021C9A40–0x021C9A68. Three references retain their
addends. Check the next symbol at 0x021C9A68 and run `ninja sha1`.

### Hand to deck and packed transfers

The two Thumb functions at 0x021C6988 and 0x021C69D0 occupy 70 and
60 bytes. Keep the two alignment bytes between them. The second
function ends at 0x021C6A0C. Its seven arguments describe command 62.
Use this map with `python tools/rename_symbol.py --map`, after a
preview with `-n`.

```text
func_ov003_0219ca28 Duel_GetZoneCard
func_ov003_021c69d0 Duel_QueueZoneTransfer
```

Repeat the [Thumb call scan](#draw-activation-and-count-table) for both
destinations. Restore 16 of the 18 incoming calls to 0x021C6988 and
two of the eight to 0x021C69D0 (0x021C72B2 and 0x021C739C).
Keep the existing outgoing calls at 0x021C6994, 0x021C69C0,
0x021C69C8 and 0x021C6A06. The [return check](shift.md#return-a-card-on-top-with-helping-robo)
exercises the original and shifted links. `check_hand_calls` also
checks calls whose relative displacement stays constant.

### Draw and discard resolution

Run `python tools/dsd_fix.py merge-function ov003 0x0220ca44 0x0220cbb4`
to replace the unknown Thumb entry. The previous callback returns at
0x0220CA2A before its literals. This one returns at 0x0220CB88 and has
ten literals after alignment. Add the missing Thumb function
`func_ov003_02259994` of size 0x34 before 0x022599C8. Use the following
map with `python tools/rename_symbol.py --map`. Preview both tools with
`-n` first.

```text
func_ov003_0220ca44 Duel_ResolveDrawDiscard
func_ov003_021d2d40 Duel_GetLinkedEffectCid
func_ov003_021d12f4 Duel_QueueEffectDraw
func_ov003_021c6988 Duel_QueueHandToDeck
func_ov003_022598a0 DuelSelection_StartDiscard
func_ov003_02259994 DuelSelection_StartDiscardMode2
```

As in the [draw activation scan](#draw-activation-and-count-table),
decode Thumb calls in overlay 3. Of 26 calls to 0x022598A0, 23 need
records. Add all 11 to 0x02259994. These include the calls at
0x0220CB6C and 0x0220CB3E. Restore four more inside the resolver.

| Call | Target |
| --- | --- |
| 0x0220CA4C | 0x02206304 |
| 0x0220CA54 | 0x021D2D40 |
| 0x0220CA8C | 0x021D12F4 |
| 0x0220CB80 | 0x021C6988 |

The literal at 0x0220CB98 is `gDuelState + 0xC`, the first hand count.
Use that base and addend for the C relocation. Keep the six loads of
0x0220CA45 in the effect tables. No direct Thumb calls or branches enter
this unit from outside. `tools/check_shift.py` checks the two helpers'
callers and the resolver's outgoing calls. On mod links only, move the
[resized resolver](shift.md#keep-two-of-graceful-charitys-three-draws) to the end of the code so
other calls across its original position keep their displacements.

### Card of Sanctity activation and cost

Size the existing Thumb entries with the following commands. Preview
each with `-n` before the subcommand. Insert two missing functions in
the overlay 3 symbol list before renaming. At 0x021CDE04 add
`func_ov003_021cde04` with size 0x40. At 0x021F0168 add
`func_ov003_021f0168` with size 0x58. Both use Thumb.

```sh
python tools/dsd_fix.py merge-function ov003 0x021f5d84 0x021f5e38
python tools/dsd_fix.py merge-function ov003 0x021f0134 0x021f0168
python tools/dsd_fix.py merge-function ov003 0x021e8c40 0x021e8cc8
```

Preview the following map with `python tools/rename_symbol.py -n --map`
before applying it without `-n`.

```text
func_ov003_021f5d84 Duel_CheckSanctityActivation
func_ov003_021f0134 Duel_CountOtherHandCards
func_ov003_021f0168 Duel_CountBanishableHandCards
func_ov003_021e8c40 Duel_PaySanctityCost
func_ov003_021cde04 Duel_QueueFieldTransferByCid
func_ov003_021c6e98 Duel_QueueHandBanish
func_ov003_021d2bc8 Duel_SkipsActivationCost
func_ov003_021babe8 Duel_CanBanish
func_ov003_021b08e8 Duel_CheckFieldBanish
```

Use the [Thumb call scan](#draw-activation-and-count-table) to add 26
calls to 0x021F0134, four to 0x021F0168 and three to 0x021CDE04.
Also add calls at 0x021E8C44, 0x021F01A0, 0x021F5D9A, 0x021F5DA4
and 0x021F5E0E. Their destinations are 0x021D2BC8, 0x021B945C,
0x021D2BC8, 0x021BABE8 and 0x021B08E8 respectively. At 0x021E8CC4
and 0x021F0164 replace the alias 0x0229ACA0 with `gDuelState` plus
0xC. Keep the existing Thumb pointers at 0x02280A40 and 0x02280A44.
The [optional field check](shift.md#activate-card-of-sanctity-with-an-empty-field)
can resize the activation unit on a mod link.

### Dynamic draw count and resolution

Run `python tools/dsd_fix.py merge-function ov003 0x022065b8 0x022065f8`
to size the resolver after the 692-byte draw count lookup. Use
`python tools/rename_symbol.py --map` with these pairs. Preview
both operations with `-n` before applying them.

```text
func_ov003_022065b8 Duel_ResolveDraw
func_ov003_021b13e0 Duel_CountGraveyardName
func_ov003_021acf28 Duel_CountOccupiedFieldSlots
func_ov003_021ad100 Duel_CountDistinctFieldMatches
```

Repeat the [Thumb call scan](#draw-activation-and-count-table)
for both entries. Keep the existing three calls to 0x02206304 and
restore the ones at 0x021F2810 and 0x022065C4. Restore all 28
calls to 0x022065B8 and the calls from 0x022065CC and 0x022065EC
to 0x021D2D40 and 0x021D12F4. Preserve the Thumb pointers to
0x022065B9. At 0x022065A4 and 0x022065B4 replace the aliases
0x0229ACA0 and 0x0229B794 with `gDuelState` plus 0xC and 0xB00.
The latter addresses the second player's LP with a further 0x3C.

Keep the count lookup and resolver in separate units. Only the
[resized count lookup](shift.md#refill-to-one-card-with-card-of-sanctity)
moves to the end of the code in the mod example.

### Draw permission

Link 0x021BAE30–0x021BAEDC as one Thumb function including its
literal pool. Use the [call scan](#draw-activation-and-count-table)
with destination 0x021BAE30. Add 18 missing calls to the existing
three at 0x021ED328, 0x021ED33C and 0x021F06AE. Keep the two loads
of `gDuelState` with addends 0x3080 and 0x10. The first loads a base
for the phase at offset 0x48. The second addresses the deck count.

Apply this map with `python tools/rename_symbol.py --map`, after a
preview with `-n`.

```text
func_ov003_021a151c Duel_HasZoneEffect
func_ov003_021a1550 Duel_HasZoneEffectValue
func_ov003_021ac0c8 Duel_CountActiveFieldCopies
```

The [activation minimum](shift.md#require-more-cards-to-activate-graceful-charity)
can grow the caller. Move a resized `duel_draw_check.o` to the end of
the overlay code on mod links. Keep its original slot when it is
28 bytes. The Thumb call check covers both functions and their callers.

### Draw activation and count table

Replace the zero-size Thumb entry at 0x021F069C with
`python tools/dsd_fix.py merge-function ov003 0x021f069c 0x021f06b8`.
Preview this and the following `python tools/rename_symbol.py --map`
operation with `-n`. Use these pairs in the map file.

```text
func_ov003_021f069c Duel_CheckDrawActivation
func_ov003_021bae30 Duel_CanDraw
func_ov003_02206304 Duel_GetDrawCount
data_ov003_022704a4 gDuelDrawCounts
```

Restore 54 incoming `thumb_call` records in overlay 3. Scan the extracted
overlay (base 0x02141700) at halfword intervals from 0x02196848 to
0x0226C210 for little-endian words with
`(word & 0xF800F800) == 0xF800F000`. Keep calls where
`destination("thumb_call", site, word)` in `tools/check_shift.py`
returns 0x021F069C. The first is at 0x021E5B4E and the last at 0x0221D52C.
Keep the 59 existing loads of 0x021F069D with their Thumb bit set.
Add outgoing calls at 0x021F06A0 to 0x02206304 and 0x021F06AE to
0x021BAE30. The literal at 0x02206578 points to 0x022704A4. The
lookup calls `CardTable_Find` at 0x02206328 with 189 four-byte rows,
placing the table end at 0x02270798. Check with `ninja sha1 shift-ov003`.

### D.D. Designator activation in overlay 3

Use `tools/dsd_fix.py merge-function ov003` for each exclusive range
below and `tools/rename_symbol.py --map` for the names. Preview each
operation with `-n`.

| Start | End | Name |
| --- | --- | --- |
| 0x021F4E24 | 0x021F4E58 | Duel_CheckBothHands |
| 0x021F7624 | 0x021F7642 | Duel_CheckDesignatorActivation |

The first function loads the hand count through 0x021F4E54. Express
0x0229ACA0 as `gDuelState + 0xC`, as at 0x021F0164. The second needs
Thumb call relocations at 0x021F762C to Duel_CanBanish (0x021BABE8)
and at 0x021F7638 to Duel_CheckBothHands. Its single incoming pointer
at 0x022813A0 already has a relocation. The two bytes at 0x021F7642
are alignment padding. Reserve 32 bytes when moving the resized object.

### D.D. Designator resolution in overlay 3

The word at 0x02281398 points to the Thumb resolver. After previewing
each change with `-n`, expand the two zero-size placeholders with
`tools/dsd_fix.py merge-function ov003` and these bounds.

| Start | Exclusive end | Name |
| --- | --- | --- |
| 0x02219E78 | 0x02219FC8 | Duel_ResolveDDDesignator |
| 0x0224A8A0 | 0x0224A8C0 | Duel_CheckEffectRowCondition |

The resolver includes the table at 0x02219EA0 and four literal words.
The condition helper calls the effect row's callback at offset 12 when
present. Both names and the four existing helpers below were applied
with `tools/rename_symbol.py --map` after a dry run.

| Missing Thumb call sites | Target |
| --- | --- |
| 0x02219EB6 | 0x0224A8A0 Duel_CheckEffectRowCondition |
| 0x02219ECA, 0x02219FAA | 0x021D25E4 Duel_QueueHandVisibility |
| 0x02219ED0 | 0x021D2890 Duel_QueueWait |
| 0x02219EDC | 0x021B22B4 Duel_CountHandName |
| 0x02219F72 | 0x022599F8 DuelSelection_StartHandPenalty |

The calls to 0x021C6E4C (Duel_QueueBanishHandEntry) already had
relocations. Add the missing Thumb symbol at 0x022599F8 with size
0x12, excluding the two padding bytes. Its call at 0x02259A04 passes
job 5. The neighboring wrappers start jobs 6 and 7. Restore the other
ten calls to job 5's wrapper at 0x021E8346, 0x0220C904, 0x0220F780,
0x02214C6C, 0x0221558A, 0x0221B7E6, 0x02222606, 0x0222307A,
0x022288FA and 0x0222EE3C. Check each target against the extracted
Thumb instruction before adding a relocation.

### Card name selection in overlay 3

The callback is shared by the six effect rows at 0x0227AB3C,
0x0227FCFC, 0x02280A4C, 0x02281394, 0x02281B14 and 0x02287B8C.
Each pointer at offset 20 holds 0x0223686D, including the Thumb bit.
Preview each command with `-n` before applying it.

```sh
python tools/dsd_fix.py merge-function ov003 0x0223686c 0x02236958
python tools/rename_symbol.py func_ov003_0223686c Duel_SelectEffectName
```

Update the selector in `tools/check_oath.py` from the old unknown
name. Add the missing `thumb_call` at 0x02236938 to 0x021C3BC8 in
overlay 3. This queues command 8 with the declared ID. Keep the two
loads at 0x02236944 and 0x02236954 and the next callback at 0x02236958.

### Archfiend's Oath resolution

The Thumb pointer at 0x0227AB40 is the entry at 0x0221939C plus one.
Run `python tools/dsd_fix.py merge-function ov003 0x0221939c 0x0221943c`
and rename the resulting function to `Duel_ResolveArchfiendsOath`.
Restore five `thumb_call` records in overlay 3.

| Call | Target | Symbol |
| --- | --- | --- |
| 0x022193A2 | 0x021BA9AC | `Duel_CanSendDeckToGraveyard` |
| 0x022193C4 | 0x021D2624 | `Duel_QueueDeckReveal` |
| 0x022193E8 | 0x021C7628 | `Duel_QueueDeckInstance` |
| 0x0221941C | 0x021C72CC | `Duel_AddCardToHand` |
| 0x02219428 | 0x021D2148 | `Duel_SendDeckToGraveyard` |

Keep the existing call into main at 0x02219402 and the two loads
at 0x02219434 and 0x02219438. The previous callback returns before
its literal at 0x02219398. The halfword there belongs to a pointer. On the mod link, reserve 160 bytes
when [the resolver changes size](shift.md#change-how-archfiends-oath-resolves).
Sliding the next callback back by 12 bytes breaks the opening deal.

### Archfiend's Oath and the duel random sequence

Main rule 765 points to 0x02321F85 through the Thumb pointer at
0x02395DC8. Recover the size of the original placeholder with
`python tools/dsd_fix.py merge-function ov005 0x02321f84 0x02321fa8`.
Rename the resulting symbol to `DuelAI_CheckArchfiendsOath` and update
the old `func_ov005_02321f85_unk` reference in the main rules.
Keep the existing load at 0x02321FA4 to `gDuelState + 0x10`.

In overlay 3, 0x0219C964 and 0x0219C98C are `Duel_NextRandom` and
`Duel_RandomBelow`. The 54 code bytes and two alignment bytes share
one unit. The literal at 0x0219C97C plus the Thumb offset 0x28
addresses the seed at `gDuelState + 0x30A8`. Keep the call relocation
at 0x0219C990.

### Duel target marks and card ID selection

The 300 [target marks](../include/ov003/duel_target_list.h) occupy
0x02299908–0x02299B60 in overlay 3. Keep the four accessors together
at 0x0219C5F8 and the two rank functions at 0x0219C88C. Use these
symbol names without changing either boundary.

| Original | Current |
| --- | --- |
| `data_ov003_02299908` | `gDuelTargetMarks` |
| `func_ov003_0219c618` | `Duel_IsTargetBlocked` |
| `func_ov003_0219c628` | `Duel_SetTargetBlocked` |
| `func_ov003_0219c8b8` | `Duel_GetTargetRank` |
| `func_ov005_02367c00` | `DuelAI_ChooseEffectCid` |

The last function stays in the original object. For modes 76 and
above, the [search](../src/ov005/duel_ai_effect_targets.c) tests
its return value for a positive card ID. The write at 0x02368194
sets the query answer directly, bypassing the ranked selection loop.

### Overlay 8 trade rewards

Run these renames from the repository root before adding the unit.

```sh
python tools/rename_symbol.py data_ov008_02173188 gTradeExcludedCids --also tools/check_exchange_menu.py
python tools/rename_symbol.py func_ov008_021615d0 Trade_NextRandom
```

The two ARM calls at 0x02158928 and 0x021591C0 enter the generator
at its start. The preceding function returns before its literal pool.
The 44-byte range ends at 0x021615FC. The pointer at 0x02159C4C
selects 74 words ending just before 0x021732B0. The loop bound at
the confirmation site is 0x4A. Keep 0x02159160 inside the existing
function at 0x02158C70. The [trade test](formats/rpg_ws.md#exclude-an-extra-trade-reward)
exercises both calls and the relocated table in the larger mod.

### Overlay 29 start boost

```sh
python tools/rename_symbol.py func_ov029_0216919c Race_UpdateStartBoost
python tools/rename_symbol.py data_ov029_021793e8 gRaceStartBoostLast
```

The player branch calls 0x0216919C at 0x02169638. There are no
interior entries. The preceding function returns before its literal
pool and the next begins at 0x02169290. Preserve the Thumb call to
`Save_GetVariable` at 0x021691C4 and the three pointer loads at
0x02169280, 0x02169284 and 0x0216928C. The last selects one of four
signed words in 0x021793E8–0x021793F8. In the [early start mod](formats/race.md#change-the-rapid-chip-start-window)
the resized function moves to the end of overlay 29 text. The
original slot stays reserved to keep neighboring code in place.

### Overlay 29 race input growth

The [player start boost cost](formats/race.md#change-the-start-boost-cost-during-player-input)
can grow `race_input.o`. Keep its original 0x8C-byte slot at
0x0217327C–0x02173308 reserved when moving the three functions.
The ARM calls at 0x02171038 and 0x02171048 must reach the player
and opponent readers respectively. Within the unit, check the
calls originally at 0x02173298 and 0x021732DC and the pointers
to the course and held buttons at 0x021732E4 and 0x02173304.
With the early start and a cost of 100 the input unit follows
`race_start.o` at 0x02177818. No relocation changes were needed.

## Overlay 5 attacker selection

The stock linker layout masks 46 missing Thumb calls to 0x02307A60.
They still reach the old address when
[the attacker selector](shift.md#pass-instead-of-attacking-with-one-monster)
moves to the end of overlay 5. Scan halfwords in the original overlay
from 0x022C5900 to 0x02391590. For each pair matching
`word & 0xF800F800 == 0xF800F000`, decode the Thumb BL displacement
and keep calls to 0x02307A60. The 65 sites include 19 existing records.
For each remaining address below, insert
`from:<site> kind:thumb_call to:0x02307a60 module:overlay(5)` in
address order in `config/eur/arm9/overlays/ov005/relocs.txt`.
Use lowercase hexadecimal in the file.

```text
0x02307A44 0x023131C0 0x023143AA 0x023146F0 0x02316C2A 0x023187A4
0x0231A360 0x0231BBF8 0x02322B36 0x023232EC 0x0232388A 0x02323C02
0x0232759C 0x02327976 0x0232A2D2 0x0232A8B4 0x0232CF2C 0x0232CFCE
0x0232DFE0 0x0232E366 0x0232EA92 0x02330542 0x023320E4 0x02334468
0x02337B0E 0x02337B52 0x02360EEC 0x0236FF80 0x023709C4 0x02370CF2
0x02370DB6 0x0237271A 0x02373BE4 0x02377C12 0x02377F04 0x02378370
0x0237846C 0x023789E6 0x02379116 0x0237A0E6 0x0237A3AE 0x0237A4B4
0x0237ABFC 0x0238A46C 0x0238A9F0 0x0238F87A
```

The [attack check](../tools/check_attack_target.py) verifies the
destination of all 65 calls plus the controller call from 0x0226A938
in overlay 3. Check both the shifted overlay and the grown selector.
The plan update at 0x022F3B78 already had both of its calls recorded.

## Overlay 5 battle status filter

The [status filter](../src/ov005/duel_ai_battle_status.c) occupies
0x022E0050–0x022E0080. The Thumb calls at 0x0236EEF2 and 0x0236EF12
both target 0x022E0050. Add the missing `thumb_call` records with
owner `overlay(5)`. The [shift check](../tools/check_shift.py)
scans all 229 calls, including ones whose relative displacement
stays constant when the whole overlay moves.

## Overlay 5 battle target marker

The literal at 0x022F1C40 in [the second tie check](../src/ov005/duel_ai_attack_ties.c)
now refers to `gDuelState + 0x3A`. This is the same address as the previous
label at 0x0229ACCE. The Thumb code indexes an opponent by 0xB3C and
a zone by 0x14, then reads a halfword. The first field slot starts at
+0x34 and `unk_06` is six bytes into that slot.

The [attack comparator](../src/ov005/duel_ai_attack_compare.c) uses
the same marker at 0x022F2240 and the hand count at 0x022F1FB4.
Use `gDuelState + 0x3A` and `gDuelState + 0x0C` respectively. The
second replaces the label at 0x0229ACA0. The position reference at
0x022F2234 already used +0x3C. The linked and extracted objects agree
on all 57 relocations, including the six loads in the two pools.
The [shift check](../tools/check_shift.py) counts three incoming calls.
The [ARM test](../tools/check_attack_target.py) checks their destinations
and the calls to the two tie helpers after the comparator grows.

## Gemini summon actions

```sh
python tools/rename_symbol.py func_ov003_021af0a8 Duel_CheckGeminiSummonZone
python tools/rename_symbol.py func_ov003_021af1cc Duel_CanGeminiSummon
python tools/rename_symbol.py func_ov003_021b9514 Duel_CountRemainingNormalSummons
python tools/rename_symbol.py func_ov003_021a14e8 Duel_HasSlotEffectKind
python tools/rename_symbol.py func_ov003_021b8064 Duel_GetFieldLevel
python tools/rename_symbol.py func_ov003_021acb94 Duel_CountActiveFieldCopiesWithValue
```

The [action edit](shift.md#block-an-ai-gemini-summon) grows the
28-byte predicate to 92 bytes. The mod link reserves the original
320 bytes and places the resized unit at the end of overlay 3 text.
The zone and action checks move to 0x0226C210 and 0x0226C334.
Overlay 5 starts 384 bytes later in this build.

Scanning original Thumb calls in both text sections found five external
calls to the zone check and seven to the action check. One internal
call connects them. The existing relocation records cover all 13.
`gemini_calls` in [check_attack_target.py](../tools/check_attack_target.py)
checks the external destinations relative to their linked callers.
The ARM controls exercise the internal call with a legal zone and
with a spent Normal Summon.

## Summon simulation calls

```sh
python tools/rename_symbol.py func_ov005_0230b590 DuelAI_StepSummonSimulation
python tools/rename_symbol.py func_ov005_0230c068 DuelAI_RunSummonSimulation
python tools/rename_symbol.py func_ov005_0230c104 DuelAI_StepHandSummonPlan
python tools/rename_symbol.py func_ov005_0230c15c DuelAI_StepFieldSummonPlan
python tools/rename_symbol.py func_ov005_0230c1ec DuelAI_RunFieldSummonPlan
```

Link `duel_ai_summon_simulation.c` from 0x0230C068 to 0x0230C224.
The last 56 bytes were previously classified as one of the
[hand search call targets](#hand-summon-search-growth). The Thumb
BL bytes `FF F7 A4 FF` at 0x0230C210 call the field step at
0x0230C15C. Add the missing record in address order.

```text
from:0x0230c210 kind:thumb_call to:0x0230c15c module:overlay(5)
```

The decompressed overlay has six calls to the private simulation,
one to the hand step, two to the field step and two to the field
loop. The first three functions each call the common simulation
at 0x0230B590. Check these counts against the original Thumb bytes
when shifting overlay 5.

## Hand summon actions

```sh
python tools/rename_symbol.py func_ov005_0230c8d4 DuelAI_TryHandSummonVariant
```

Link `duel_ai_hand_action.c` from 0x0230C8D4 to 0x0230CAB0.
The evaluator calls the variant helper at 24 sites. The hand
simulation calls the action check at 0x0230E62C. The original
Thumb records cover all 25 sites.

The comparison reads effect details at `data_ov003_0229deac + 0x25508`.
On rejection the copy uses the separate symbol `data_ov003_022c33b4`
for the same address. Keep both references. The action check reads
the mask at `data_ov003_022c34ec + 0x3C`, eight bytes into the search.

## Hand summon simulation

```sh
python tools/rename_symbol.py func_ov005_0230e448 DuelAI_StepHandSimulation
python tools/rename_symbol.py func_ov005_0230e808 DuelAI_PreviewHandSummon
python tools/rename_symbol.py func_ov005_022dc62c DuelAI_EndSimulation
python tools/rename_symbol.py func_ov005_022d3d68 DuelAI_GetSummonPriority
python tools/rename_symbol.py func_ov005_0230c9a4 DuelAI_PrepareHandSummonAction
python tools/rename_symbol.py func_ov005_0230cab0 DuelAI_EvaluateHandSummonAction
```

Extend `duel_ai_hand_summon.c` back to 0x0230E448. The load at
0x0230E76C uses `gDuelState + 0xC`, the hand count already used
by the option builder. The simulation has calls at 0x0230E892
and 0x0230E97E. The preview has calls at 0x023735F8, 0x0237CB30
and 0x02385434. All five Thumb records are present.

The preview copies 0x56C bytes of work in each direction and passes
the address of a signed priority. The separate hand search passes a
null pointer. The simulation clears a 0x118-byte snapshot at search
offset 0x188. It contains a 0x1C-byte plan and 0xFC bytes of effect
details. Two preview callers clear 0x24 bytes for a candidate. The
gap before the plan in the full search remains opaque.

## Alternate summon options

```sh
python tools/rename_symbol.py func_ov005_022dcd6c DuelAI_PruneAlternateSummons
python tools/rename_symbol.py func_ov005_022dce98 DuelAI_CollectHandSummonOptions
```

Extend `duel_ai_hand_options.c` through 0x022DCED0. Replace the hand
count alias at 0x022DCE8C with `gDuelState + 0xC`, as at 0x022DCD5C.
Keep the call to `__clear` at 0x022DCD78 for the eight-byte local
mask. The priority query at 0x022DCDD4 takes the side, CID and mode 1.

The pruning function is called at 0x022DCEC4 and 0x0230C710. The
one-pass caller has two incoming calls at 0x022FF472 and 0x0232687C.
All four original Thumb records are present. The [tie edit](shift.md#break-a-tie-between-alternate-summons)
changes the branch at 0x022DCE06 without moving either function.

## Hand option builder growth

```sh
python tools/rename_symbol.py func_ov005_022dcb00 DuelAI_AdjustSummonMode
python tools/rename_symbol.py func_ov005_022dcb54 DuelAI_ResetHandSummonOptions
python tools/rename_symbol.py func_ov005_022dcb6c DuelAI_BuildHandSummonOptions
python tools/rename_symbol.py func_ov005_022d3d2c DuelAI_CanPayChainEnergy
python tools/rename_symbol.py func_ov005_022d6f80 DuelAI_EstimateSummonTributes
```

Link the three adjacent functions at 0x022DCB00 through 0x022DCD6C
in overlay 5. The reset ends at 0x022DCB6A with two bytes of padding
before the builder. At 0x022DCD5C use `gDuelState + 0xC` for the
hand count previously labeled 0x0229ACA0. Keep the alias for other
objects. The two helpers at 0x022D3D2C and 0x022D6F80 remain in
their original objects.

The [last-copy edit](shift.md#choose-the-last-copy-in-hand) extends
the builder from 0x200 to 0x238 bytes. The next function moves
from 0x022DCD6C to 0x022DCDA4. The aligned overlay grows by 64 bytes.
Decoding the original Thumb instructions finds 5,430 calls across
the old boundary. Add the 64 missing `thumb_call` records in
`overlay(5)`. All run backward to known Thumb entries and none
replace existing records.

`check_shift.py` compares the original destinations against the
relocation table. In the edited link, `check_attack_target.py`
checks calls within the resized builder by destination and count.
It checks each other crossing at its relocated site. The
[hand controls](testing.md#hand-copy-selection) distinguish the two
physical instances after the AI makes its selection.

## Summon action masks

```sh
python tools/rename_symbol.py func_ov003_021b95c4 Duel_GetExtraSummonSourceCid
python tools/rename_symbol.py func_ov003_0225d6e0 Duel_GetAvailableSummonActions
python tools/rename_symbol.py func_ov003_0225d73c Duel_GetBaseSummonActions
python tools/rename_symbol.py func_ov005_02355f60 DuelAI_GetSummonActions
```

Link the 92-byte availability check and the 20-byte AI selector.
The exception lookup and base action calculation remain in the
original objects. Decoding overlay 5 finds 30 Thumb calls to
0x02355F60. Add the three missing `thumb_call` records at 0x0238E8A0,
0x0238EFDE and 0x0238F004 with target 0x02355F60 in `overlay(5)`.

The [preview](shift.md#preview-a-second-normal-summon) inserts 56 bytes
before 0x0230EB00. Overlay 5 grows by 64 bytes with alignment. Check
the 4,883 internal calls crossing this boundary, including the deliberate
change at original site 0x02328D44 from the automatic wrapper to the
new preview. All 30 selector calls still reach the moved function.

## Extra summon callbacks

```sh
python tools/rename_symbol.py func_ov005_02328cf1_unk DuelAI_CheckDoubleSummon
python tools/rename_symbol.py func_ov005_0232a311_unk DuelAI_CheckChainSummoning
```

Mark both Thumb entries as known functions in overlay 5. The first
spans 0x68 bytes including its literals at 0x02328D50 and 0x02328D54.
The second spans 0x1C bytes including the load of `gDuelState + 0x3080`
at 0x0232A328. Preserve the Thumb bit on the existing pointers at
0x02395EC0 and 0x023936A0 for card IDs 0x1C33 and 0x1D20 respectively.

Add two missing `thumb_call` records in `overlay(5)` from the original
instruction pairs. The call at 0x02328D16 targets 0x02311188 to test
the candidate's own effect. The call at 0x0232A322 targets 0x02328CF0
after checking the active side. The [ARM controls](testing.md#extra-summon-rules)
check both destinations and both table entries.

## Immediate summon queries

```sh
python tools/rename_symbol.py func_ov005_0230ea28 DuelAI_RunSummonSearch
python tools/rename_symbol.py func_ov005_0230eae8 DuelAI_RunAutoSummonSearch
```

Extend `duel_ai_summon_search.c` back to 0x0230EA28. Decoding the
original Thumb calls in overlay 5 finds four calls to the immediate
search and eight to its automatic wrapper. Add the five missing
`thumb_call` records in `overlay(5)`.

| Target | Missing call sites |
| --- | --- |
| 0x0230EA28 | 0x02327584 |
| 0x0230EAE8 | 0x0231ED60, 0x02327968, 0x02328D44, 0x02361416 |

The [Double Summon test](testing.md#immediate-summon-search) reaches
0x02328D44 twice before battle. The shift check scans both directions
across 0x0230EAE8 and 0x0230EB00, finding 4,876 and 4,883 internal
calls respectively. The sets overlap. A uniform shift alone preserves
relative distances and would miss these omissions.

## Summon search during turn updates

```sh
python tools/rename_symbol.py func_ov005_0230eb00 DuelAI_StepSummonSearch
python tools/rename_symbol.py func_ov005_0230c28c DuelAI_InitSummonSearch
python tools/rename_symbol.py func_ov005_02355ed8 DuelAI_CheckSummonAvailability
```

The call at 0x02387878 enters the 260-byte Thumb function at
0x0230EB00. It checks availability, initializes the shared search
and advances the field and hand steps. The [hand-only edit](shift.md#limit-the-turn-search-to-the-hand)
uses the two bytes of padding before the literal pool. The calls at
0x0230EB84 and 0x0230EBA0 move forward two bytes in this build.
Their targets stay at 0x0230C764 and 0x0230E8CC. The pool still
starts at 0x0230EBE4. Keep the original relocation records for
the unmodified code.

## Gemini summon search growth

Run `python tools/rename_symbol.py func_ov005_0230c764 DuelAI_StepGeminiSummonSearch`.
The two Thumb callers at 0x0230EA6E and 0x0230EB84 also coordinate
the hand search. [The same scan](#hand-summon-search-growth) at the
earlier boundary 0x0230C8D4 finds 4,907 internal calls in both
directions. All records were already present. The counts at these
two boundaries overlap.

For the [Bronto edit](shift.md#skip-a-second-gemini-summon), the
following function moves to 0x0230C8E0 and the hand search moves to
0x0230E8D8. The call to the shared plan selector moves from 0x0230C87A
to 0x0230C880 in the Gemini search and from 0x0230E9D2 to 0x0230E9DE
in the hand search. The selector stays at 0x02308478.

## Hand summon search growth

Run `python tools/rename_symbol.py func_ov005_0230e8cc DuelAI_StepHandSummonSearch`.
The original function ends at 0x0230EA28. Calls at 0x0230EA84 and
0x0230EBA0 enter it. The second caller runs during Narumi's turn.
Its three calls at 0x0230EB62, 0x0230EB84 and 0x0230EBA0 lacked
relocations. A uniform shift preserves the relative offsets, while
[growing the hand search](shift.md#exclude-one-hand-summon) moves
all three sites away from their targets.

Five destinations needed Thumb function symbols in overlay 5. Their
entry pushes, returns and trailing literal pools give these bounds.
Use the normal `func_ov005_XXXXXXXX` names with lowercase addresses.

| Start | Size | Last return |
| --- | --- | --- |
| 0x02307A2C | 0x34 | 0x02307A54 |
| 0x0230898C | 0x48C | 0x02308E0A |
| 0x0230C1EC | 0x38 | 0x0230C21E |
| 0x02349FCC | 0xD4 | 0x0234A088 |
| 0x0235A6A8 | 0x5C | 0x0235A6FA |

To reproduce the inventory, decode Thumb BL pairs every two bytes
from 0x022C5900 to 0x02391590 in the decompressed BYYP overlay.
Keep internal calls with exactly one endpoint below 0x0230EA28.
[The scanner](../tools/check_shift.py) finds 4,875 such calls to
430 targets. Merge missing records in address order using this form.

```text
from:0x0230eba0 kind:thumb_call to:0x0230e8cc module:overlay(5)
```

This added 2,174 records. `ninja shift-ov005` checks each against
the original bytes. For the isolated hand edit, the
[attack check](../tools/check_attack_target.py) measures growth
from the linked symbols and checks every moved destination before
playing the opening. This scan does not cover every pointer or
calls whose endpoints lie on the same side of the boundary.

## AI summon plan selection

Run `python tools/rename_symbol.py func_ov005_02308478 DuelAI_TrySaveSummonPlan`.
Keep the existing Thumb calls at 0x0230C87A and 0x0230E9D2 in overlay 5.
The shift check requires both. The function ends at 0x023087D0 and
includes literal pools at 0x0230872C and 0x023087C0.

The simulation header at 0x022C33AC and the snapshot at 0x022C33B4
refer to overlapping storage. The selector loads both bases, plus
the AI workspace at 0x0229DEAC. The snapshot begins at workspace
offset 0x25508. Its last ten halfwords start at 0x022C349C.
The accepted plan goes to 0x022A2F90. Keep the references distinct
when checking the [two mask variants](testing.md#ai-summon-comparison).

## AI effect comparison

Run `python tools/rename_symbol.py func_ov005_02350cc8 DuelAI_CompareEffectDetails`.
Overlay 5 contains 62 Thumb calls to 0x02350CC8. The original relocation
list covered 22. Add the following 40 sites with
`kind:thumb_call to:0x02350cc8 module:overlay(5)` and keep the records
in address order. The shift check counts all 62.

```text
0x023143c8 0x02314712 0x02314742 0x02316c48 0x023187c6
0x0231a382 0x0231bc1c 0x0231d598 0x02322b6c 0x023238dc
0x023275be 0x023279a2 0x0232a93a 0x0232bf4a 0x0232cf4e
0x0232cff4 0x0232e002 0x0232e37c 0x0232eab4 0x02330564
0x02332102 0x02333ff4 0x0233448a 0x02337bbc 0x02341082
0x02356836 0x0235e4da 0x02360f0e 0x0236ffa8 0x02370d10
0x02376d70 0x02378392 0x02378a08 0x02378e5a 0x0237913e
0x0237a108 0x0237ac1a 0x0238812e 0x0238a48e 0x0238aa14
```

The [summon test](testing.md#ai-summon-comparison) follows the existing
call at 0x02308646. The signed field score and the value at offset
0x0C can contribute different bits to the result.

## AI candidate list names

Run `python tools/rename_symbol.py --map names.txt` with these pairs.
The existing Thumb call records cover all 18 sites in overlay 5.

```text
func_ov005_0230ac70 DuelAI_ClearCandidateCids
func_ov005_0230ac88 DuelAI_AddCandidateCid
func_ov005_0230acc8 DuelAI_GetCandidateCid
func_ov005_0230ace4 DuelAI_HasCandidateCid
```

The [Pyramid Energy variant](shift.md#try-pyramid-energy-first-in-battle-simulations)
moves the indexed reader and the membership test within the same unit.
The shift check requires all six calls to the reader and all nine calls
to the membership test, plus one clear and two insertions.

## AI Speed Counter checks

Run `python tools/rename_symbol.py func_ov005_0234719c DuelAI_HasSpeedSpellCounters`.
Add the missing 0x3C-byte Thumb function `DuelAI_GainEnablesSpeedSpell`
at 0x02316978 in overlay 5. It compares the same CID and opposing
balance before and after the proposed increase. The entry ends at
0x023169B4. Restore the following `thumb_call` records in overlay 5.

| Sites | Target |
| --- | --- |
| 0x02316994, 0x023169A4 | 0x0234719C |
| 0x02316AD4, 0x02316B3E | 0x02316978 |

The calls at 0x022DABD4 and 0x02383A0E already target 0x0234719C.
The shift check counts all four calls to that function and both
calls to the gain comparison. The [reserve edit](shift.md#keep-one-speed-counter-in-reserve-for-the-ai)
shares the opposing balance lookup to keep the 148-byte unit the same size.

## Activation cost exemptions

Extend the C unit back to 0x021D2B38 and rename
`func_ov003_021d2b38` to `Duel_SkipsActivationRequirement`.
The next 64 bytes at 0x021D2B88 appeared as raw data. Add the Thumb
function `Duel_IsSpecialEventOrMonsterTrap` with size 0x40 through
its literal at 0x021D2BC4. This adds one function and 64 code bytes
to the report denominator without growing the ROM.

Use the same BL scan below for both entries. Of the 88 calls to
0x021D2B38 only 0x0224ADC6 had a record. Restore the other 87 and
all 28 calls to 0x021D2B88 as overlay 3 `thumb_call` records.
Both accept event 0x25 or test a Trap in slots 0 through 4 with
bit 15 set in the registered card's internal ID. The first check
also requires byte 7 to be zero and the instance to be absent from
both fields on the Trap path.

Overlay 3 contains 112 Thumb calls to `Duel_SkipsActivationCost`
at 0x021D2BC8. Only 0x021E491C, 0x021E8C44, 0x021F5D9A and
0x0224ADDE had relocations. Scan halfword-aligned Thumb BL pairs
from 0x02141700 to 0x0226C210, sign-extend their displacement and
add it to the call site plus four. For each of the other 108 sites
targeting this entry, add a `thumb_call` in overlay 3. The first is
0x021D8800 and the last is 0x022042D8. The shift check requires all
112 records even when the caller and target move together.

Vision Wind with event 0x25 passes the counter checks and reaches
two more callbacks. Restore these five calls in the same overlay.

| Thumb call | Target |
| --- | --- |
| 0x021F0392 | 0x021F0114 |
| 0x021F03A2 | 0x021B9EC0 |
| 0x021F03C0 | 0x021F0384 |
| 0x021F03CE | 0x02234E78 |
| 0x021F03D8 | 0x02243FE0 |

Growing the cost check by 16 bytes moved the call at 0x021F03A2
but left its target in place. Without the record the branch landed
at 0x021B9ED0. The [waiver](shift.md#waive-the-cost-of-card-of-sanctity)
keeps the original 84-byte footprint. Other crossings in the overlay
still need separate checks before growing the function.

## Overlay 5 final Thumb function

The original Thumb BL at 0x0238F528 and the pointer at 0x02388390
(0x023914B9) both reach 0x023914B8. The push of r1–r7 and LR pairs
with a pop of r1–r7 and PC at 0x02391582. The last three words at
0x02391584–0x0239158F belong to its literal pool. Treating this
function as read-only data left the branch pointing at the first
resized unit appended to the code, even when the base ROM matched.

Move the code boundary in `ov005/delinks.txt` to 0x02391590 and
replace the odd data symbol with a 0xD8-byte Thumb function in
`symbols.txt`. Keep the pointer and the loads at 0x02391588 and
0x0239158C. Add the following Thumb calls in `relocs.txt`.

| Original site | Target | Module |
| --- | --- | --- |
| 0x0238F528 | 0x023914B8 | Overlay 5 |
| 0x023914C2 | Duel_ShouldRevealHand | Overlay 3 |
| 0x023914E8 | Card_GetRace | Main |
| 0x0239152A | Card_GetInternalIdBit15 | Main |
| 0x02391538 | Card_IsSpell | Main |
| 0x02391544, 0x02391550, 0x02391568 | Duel_RandomBelow | Overlay 3 |

Decode the original and linked BL pairs for `shift-ov003`,
`shift-ov005` and the [damage threshold edit](shift.md#set-a-minimum-damage-advantage).
Compare destinations with the link map. Only the calls at 0x022F2828,
0x022F3968 and 0x02371A94 should target the moved comparator in that edit.
The new boundary moves appended code by 216 bytes. It leaves the
original rule tables in place in the unedited build.

The [C implementation](../src/ov005/duel_ai_hand_guess.c) now owns
that last span. Use `python tools/rename_symbol.py func_ov005_023914b8 DuelAI_GuessHandCardType`
for the name. The load at 0x0239158C names `gDuelState + 0xC`, the
first player's hand count, in place of its alias at 0x0229ACA0.
Keep the alias for other original objects. The Ominous Fortunetelling
row at 0x02399F94 reaches the pointer through the callback at 0x02388380.
The Ordeal of a Traveler branch calls the same function at 0x0238F528.

## Ominous Fortunetelling callback in overlay 5

The row for 0x1519 at 0x02399F94 has a Thumb pointer at 0x02399F98
to the callback at 0x02388380. It reads the source side at +2 and the
selected hand index at +0x74 in `gDuelEffectDispatch`. The tail call
at 0x0238838C uses the first of two literals at 0x02388390 and 0x02388394.
The following callback begins at 0x02388398.

```sh
python tools/dsd_fix.py merge-function ov005 0x02388380 0x02388398
python tools/rename_symbol.py func_ov005_02388380 DuelAI_CallOminousType
```

Decoding the original Thumb BL pairs into and out of the dispatcher
at 0x02390530 exposed five missing `thumb_call` records in
`ov005/relocs.txt`. Preserve the existing four calls and add these
overlay 5 targets.

| Site | Destination |
| --- | --- |
| 0x0239018A | 0x02390530 |
| 0x02390558 | 0x0233E48C |
| 0x02390570 | 0x023804D0 |
| 0x023905A4 | 0x0238A698 |
| 0x023905AE | 0x02380540 |

The [mark edit](shift.md#use-individual-reveal-marks-for-ominous-fortunetelling)
moves the callback to 0x02391590 and grows it from 24 to 128 bytes.
With blind sampling enabled as well, the predictor follows at
0x02391610. The row pointer moves by 300 bytes to 0x0239A0C4 even
though the overlay grows by 320 bytes with alignment. Check the
linked row through the dispatcher's table literal at 0x02390600.

## Declaration and effect option callers in overlay 5

The BL at 0x0226AFD2 in overlay 3 calls 0x02390530 directly. The
wrapper at 0x02390178 tries the preliminary rule at 0x023901C0 before
its BL at 0x0239018A. The Thumb pointer at 0x023107D4 selects the
recording wrapper at 0x02390190. Its pool at 0x023901B8 holds the
request context and mask 0xFFFF00FF. The declaration pool at
0x023905FC holds the response and the 53-row table addresses.

```sh
python tools/dsd_fix.py merge-function ov005 0x02390530 0x02390604
python tools/rename_symbol.py func_ov005_02390530 DuelAI_ChooseDeclaration
python tools/dsd_fix.py merge-function ov005 0x02390190 0x023901c0
python tools/rename_symbol.py func_ov005_02390190 DuelAI_RecordEffectOption
```

Add the missing 24-byte Thumb function `DuelAI_SelectEffectOption`
at 0x02390178 by hand. Preserve the two functions after the
declaration pool at 0x02390604 and 0x02390698, ending at 0x023907B0.
The first calls into another pair starting at 0x0235AD64 and
0x0235AF78, ending at 0x0235AFC0. Their separate prologues, returns
and inbound BL pairs give the following additional `thumb_call`
records within overlay 5.

| Sites | Destination |
| --- | --- |
| 0x0232B54E, 0x0232CB8C, 0x0237422A | 0x02390190 |
| 0x0238EEB8 | 0x0235AF78 |
| 0x0239017E | 0x023901C0 |
| 0x02390192 | 0x02390178 |
| 0x0239062C | 0x0235AD64 |
| 0x02390736 | 0x0235AB04 |
| 0x02390854 | 0x02390604 |
| 0x02390864 | 0x02390698 |

[Preferring option 1](shift.md#choose-a-fallback-effect-option)
moves the dispatcher to 0x02391590 and its table to 0x0239A048.
Read the table symbol from the link map when checking a resized
dispatcher. Its literal offset also changes.

## Preliminary effect options in overlay 5

The BL pairs at 0x0226AE92 in overlay 3 and 0x0239017E in overlay 5
both target 0x023901C0. The Thumb switch branches over a literal
pool at 0x02390458–0x023904A8. The return at 0x02390528 is followed
by padding and the last literal at 0x0239052C.

```sh
python tools/dsd_fix.py merge-function ov005 0x023901c0 0x02390530
python tools/rename_symbol.py func_ov005_023901c0 DuelAI_ChoosePreliminaryOption
```

Update the old `func_ov005_023901c1_unk` reference in the wrapper.
Add the missing overlay 5 Thumb calls from 0x02390384 to 0x02352A84
and from 0x02390404 to 0x02354908. At 0x02390494, express the load
of 0x0229ACCE as `to:0x0229ac94 add:0x3a module:overlay(3)`.
The offset is the field array at +0x34 plus six bytes in a slot.
The player and slot strides are 0xB3C and 0x14.

The [Pyramid Energy edit](shift.md#prefer-the-second-pyramid-energy-option)
moves the function to 0x02391590 and grows it from 0x370 to 0x37C bytes.
Check both incoming calls, six outgoing calls and nine data references
after moving the code.

## Zone move activation and AI in overlays 3 and 5

Recover the Thumb callbacks with the following commands. Preview
each correction with `-n` before applying it.

```sh
python tools/dsd_fix.py merge-function ov003 0x021e5060 0x021e5084
python tools/dsd_fix.py merge-function ov003 0x021f01c0 0x021f01e0
python tools/dsd_fix.py merge-function ov003 0x021fb810 0x021fb850
python tools/dsd_fix.py merge-function ov005 0x02374b9c 0x02374bd2
```

Add the two missing Thumb functions at 0x02374AE8 (0x6C bytes) and
0x02374B54 (0x48). The final two bytes before 0x02374BD4 are padding.
The original calls below were missing from the relocation tables.

| Overlay | Call sites | Destination |
| --- | --- | --- |
| 3 | 0x021E5064 | Duel_CheckFieldEffectSource |
| 3 | 0x021E5E20 | Duel_CanActivateZoneMove |
| 3 | 0x021FB814 | Duel_LacksSlotEffect0FB6 |
| 5 | 0x02374B5C, 0x02374B70, 0x02374B82 | DuelAI_IsColumnOpen |
| 5 | 0x02374BA2, 0x02374C76 | DuelAI_FindOpenColumn |

The last call comes from outside the AI unit. Check it at the
actual overlay 5 load address when overlay 3 grows. Keep the shared
0x0FB6 guard in place. Its other direct callers still need a full
relocation audit before moving it.

## Field zone moves in overlay 3

Effect rows 266, 267 and 269 at 0x02279D74 share the Thumb pointers
at offsets 4 and 20. Recover the resolver at 0x022236B0 (0xA8 bytes)
and the selector at 0x0223872C (0x90). Its literal at 0x022387B0
points to the filter at 0x022386F0 (0x3A). Leave two bytes of alignment
before the selector. Add the missing command 40 helper at 0x021C75DC
(0x24). This adds one function and 36 bytes to the report denominator.

Decode the following missing Thumb calls from the original overlay.
The four objects match including all 16 relocation sites.

| Call sites | Destination |
| --- | --- |
| 0x021C75FA, 0x02223744 | Duel_QueueCommand |
| 0x0221C7E8, 0x02236E52, 0x02238774, 0x0223887C | Duel_QueueFieldZone |
| 0x022236F4 | Duel_CheckFieldEffectSource |
| 0x0223874E | Duel_RequestFieldTarget |
| 0x0223875C | Duel_HasFieldSelection |

## Labeled choices and monster stats in overlay 3

The Pyramid Energy row at 0x022808FC contains the Thumb pointers
0x022116C9 at +4 and 0x02237495 at +20. The first function ends
after eight literals at 0x02211880. The second returns at 0x02237540
and has four literals starting at 0x02237544.

```sh
python tools/dsd_fix.py merge-function ov003 0x02237494 0x02237554
python tools/dsd_fix.py merge-function ov003 0x022116c8 0x022118a0
python tools/rename_symbol.py func_ov003_02237494 Duel_SelectLabeledOption
python tools/rename_symbol.py func_ov003_022116c8 Duel_QueueMonsterStatEffects
python tools/rename_symbol.py func_ov003_021e5748 Duel_GetOptionLabel
python tools/rename_symbol.py func_ov003_0219abb4 Duel_RequestLabeledOption
python tools/rename_symbol.py func_ov003_021b44b4 Duel_GetMonsterStats
python tools/rename_symbol.py func_ov003_021b8014 Duel_GetMonsterAttack
python tools/rename_symbol.py func_ov003_021b1770 Duel_CountGraveyardRace
python tools/rename_symbol.py func_ov003_021accd4 Duel_CountFaceUpRace
```

Keep all eleven table pointers. Add these missing `thumb_call`
records from the original overlay 3 code.

| Sites | Target |
| --- | --- |
| 0x0221170A | 0x0224A924 |
| 0x02211782, 0x022117AA | 0x021B8014 |
| 0x022117BE | 0x021B1770 |
| 0x022117D0, 0x02211810 | 0x021B44B4 |
| 0x02211876 | 0x021D2584 |
| 0x0222B732, 0x0222BDE2 | 0x022116C8 |
| 0x022374CC, 0x022374D6, 0x022374E0 | 0x021E5748 |
| 0x02237536 | 0x021C3BC8 |

When the stat callback grows, verify its eight table pointers and
both incoming calls. Check the selection literals against the linked
addresses of `gDuelResponse` and `gDuelState + 0x3100`.

## Effect removal in overlay 3

The command 3 handler calls `Duel_ExpireTurnEffects` at 0x021C1358.
It walks the effect pool at `gDuelState + 0x26A8`. Removing a node
can change the field heads, the instance heads at offset 4 in the
array at `gDuelState + 0x16A8`, and the links at offset 8 of other
ten-byte nodes.

```sh
python tools/rename_symbol.py func_ov003_0219f03c Duel_RemoveEffectNode
python tools/rename_symbol.py func_ov003_0219f110 Duel_ForceRemoveEffectNode
python tools/rename_symbol.py func_ov003_0219f11c Duel_ClearLinksFromSlot
python tools/rename_symbol.py func_ov003_0219f2bc Duel_RemoveEffectList
python tools/rename_symbol.py func_ov003_0219f2e4 Duel_RemoveSlotLinks
python tools/rename_symbol.py func_ov003_0219f31c Duel_ClearLinksFromKey
python tools/rename_symbol.py func_ov003_0219f9e0 Duel_ExpireTurnEffects
```

The removal unit now starts at 0x0219F020 with the free-node scan.
Keep 0x0219F2BC–0x0219F35C in a separate unit.
Keep the Thumb pointer 0x0219F03D at 0x0219F118. The existing
relocations cover these calls. The expiration routine at 0x0219F9E0
remains in its original object. [Extending Pyramid Energy](shift.md#extend-pyramid-energy-through-the-next-turn)
moves its stat callback to 0x0226C210. It occupies 484 bytes with
one extra turn and the original single bonus.

## Effect registration in overlay 3

```sh
python tools/rename_symbol.py func_ov003_0219f020 Duel_FindFreeEffectNode
python tools/rename_symbol.py func_ov003_0219f190 Duel_RegisterSlotEffect
python tools/rename_symbol.py func_ov003_0219f230 Duel_RegisterInstanceEffect
python tools/rename_symbol.py func_ov003_021be044 Duel_ApplySlotEffect
```

The free-node scan starts at index 1. The original tests the low
nibble at 0x0229D33E with stride 10 until it finds zero. Both
[registration functions](../src/ov003/duel_effect_register.c) reject
indices at or above 256 after the scan. The instance head starts at
0x0229C340 with stride 8 and the next index at 0x0229D344 with stride
10. The order field takes the low halfword of `gDuelState + 0x30AC`.

Command 53 reaches 0x021BE044 from the Thumb call at 0x021C3E68.
Bit 15 of the source selects an instance with index twice the slot
plus the side. The [double bonus](shift.md#double-the-pyramid-energy-bonus)
grows the handler from 112 to 228 bytes at 0x0226C210. Check its
incoming call and the command and control literals. Combining it
with fifteen extra turns moves the 484-byte stat callback to
0x0226C2F4. The table pointers move by 712 bytes and BSS by 704.

## Field visibility and effect checks in the attack comparator

```sh
python tools/rename_symbol.py func_ov005_022c5bb8 DuelAI_IsFieldCardHidden
python tools/rename_symbol.py func_ov003_021a1d70 Duel_CheckFieldEffectMonster
python tools/rename_symbol.py func_ov003_021a1e0c Duel_IsFieldEffectMonster
python tools/rename_symbol.py func_ov003_021a1e18 Duel_IsFieldEffectMonsterOrGemini
```

Keep the two Thumb pointers to 0x021A1D71 at 0x021A1E14 and
0x021A1E20. The wrappers pass 0 and 1 for the Gemini option.
The literals at 0x022C5BF8 and 0x022C5BFC reference
`gDuelState + 0x44` and `data_ov003_0229deac`, respectively.

In overlay 5 the comparator has incoming calls at 0x022F2828,
0x022F3968 and 0x02371A94. Its calls at 0x022F21B4 and 0x022F21F0
target the wrapper at 0x021A1E18 in overlay 3. The existing relocations
cover these sites. The [Vampire Lord edit](shift.md#break-a-tie-between-defenders)
changes only the CID literal at 0x022F2244 in overlay 5.

### AI field estimates and simulation updates in overlay 5

The three field readers call the same visibility mask. The following
writers invalidate the cached record on a change. Preview each rename
with `-n` before applying it.

```sh
python tools/rename_symbol.py func_ov005_022c5900 DuelAI_GetHiddenMonsterLevel
python tools/rename_symbol.py func_ov005_022c5980 DuelAI_MaskFieldCid
python tools/rename_symbol.py func_ov005_022c5a60 DuelAI_GetStoredFieldCid
python tools/rename_symbol.py func_ov005_022c5a8c DuelAI_GetResolvedFieldCid
python tools/rename_symbol.py func_ov005_022c5aa4 DuelAI_GetFieldCid
python tools/rename_symbol.py func_ov005_022c5abc DuelAI_InvalidateFieldRecord
python tools/rename_symbol.py func_ov005_022c5b18 DuelAI_SetFieldCid
python tools/rename_symbol.py func_ov005_022c5b5c DuelAI_ClearFieldCid
python tools/rename_symbol.py func_ov005_022c5b8c DuelAI_SetFieldEffectValue
```

The first unit spans 0x022C5900–0x022C5ABC with two bytes of alignment
at each of 0x022C5AA2 and 0x022C5ABA. The second ends at 0x022C5BB8.
The original branch destinations still resolve on both overlay 3
and overlay 5 growth links. The check covered 621 calls to these
functions within overlay 5, three from overlay 3, 15 calls from the
new units and eight address literals. No relocation changes were needed.

### Hidden battle estimates in overlay 5

The six functions from 0x02357E88 to 0x02358008 share the level
estimate and the signed percentage adjustment. Preview with `-n`.

```sh
python tools/rename_symbol.py func_ov005_02357e88 DuelAI_GetLevelEstimate
python tools/rename_symbol.py func_ov005_02357f20 DuelAI_AdjustEstimate
python tools/rename_symbol.py func_ov005_02357fa8 DuelAI_EstimateMonsterStat
python tools/rename_symbol.py func_ov005_02357fc0 DuelAI_EstimateHiddenAttack
python tools/rename_symbol.py func_ov005_02357fcc DuelAI_EstimateHiddenDefense
python tools/rename_symbol.py func_ov005_02357ff0 DuelAI_AdjustBattleThreshold
```

The ATK wrapper tail-calls the shared estimate through the Thumb
pointer at 0x02357FC8. Check that pointer, four overlay 3 data
references, six calls to the division helper and the Thumb calls
when moving the unit. Adding 1100 DEF grows it from 0x180 to 0x188
bytes and moves it to the end of the code in the editable link.
The last function moves another eight bytes within the unit.
No relocation edits were needed.

## Password dialog graphics paths in overlay 11

Three adjacent paths starting at 0x02145620 occupy 28, 32 and 24
bytes including padding. As separate writable arrays the compiler
places the frame first. Keep the original order in
[PasswordDialogPaths](../src/ov011/password_message.c). Before renaming
the base to `gPasswordDialogPaths`, fold the two interior symbols.

```sh
python tools/dsd_fix.py fold-symbol ov011 data_ov011_0214563c data_ov011_02145620
python tools/dsd_fix.py fold-symbol ov011 data_ov011_0214565c data_ov011_02145620
```

The pointers at 0x02142388, 0x0214238C and 0x02142390 select the OK
button, Yes/No buttons and frame at offsets 0, 0x1C and 0x3C.

## Password keypad rectangles in overlay 11

Both loops at 0x02144174 and 0x021441BC index 14 keys at
`base + 12 * (i + 1)`. The first rectangle at 0x021457B0 is the
exit arrow. The page rectangle at 0x02145864 is separate. The drawing
code also points to four interior entries. Before naming the table
`gPasswordKeyRects`, fold those entries into the original base.

```sh
python tools/dsd_fix.py fold-symbol ov011 data_ov011_021457bc data_ov011_021457b0
python tools/dsd_fix.py fold-symbol ov011 data_ov011_021457c8 data_ov011_021457b0
python tools/dsd_fix.py fold-symbol ov011 data_ov011_021457d4 data_ov011_021457b0
python tools/dsd_fix.py fold-symbol ov011 data_ov011_021457e0 data_ov011_021457b0
```

The pointers at 0x02143948, 0x0214394C, 0x02143950 and 0x02143958
now use addends 12, 24, 36 and 48 respectively. The 180 bytes
in [password_touch.c](../src/ov011/password_touch.c) match the
original data. Changing only the [copy limit](formats/cards.md#lower-the-password-copy-limit)
from 9 to 3 changes only byte 0x02144078 in the linked overlay.

## Card List filter slots in overlay 8

[CardList_MatchesFilters](../src/ov008/card_list_match.c) indexes each
of six signed halfwords with a stride of 14 bytes per list. The literals
at 0x02156C84–0x02156C94 and 0x02156CA0 refer to slots 1–6 of the array
at 0x021FD1A8. Fold the interior symbols into that array with addends
2, 4, 6, 8, 10 and 12. The two intervening literals select seven-entry
Spell and Trap icon maps. The final call goes through a local tail
branch to `Card_HasGenre`.

```sh
python tools/dsd_fix.py fold-symbol ov008 data_ov008_021fd1aa gCardListFilters
python tools/dsd_fix.py fold-symbol ov008 data_ov008_021fd1ac gCardListFilters
python tools/dsd_fix.py fold-symbol ov008 data_ov008_021fd1ae gCardListFilters
python tools/dsd_fix.py fold-symbol ov008 data_ov008_021fd1b0 gCardListFilters
python tools/dsd_fix.py fold-symbol ov008 data_ov008_021fd1b2 gCardListFilters
python tools/dsd_fix.py fold-symbol ov008 data_ov008_021fd1b4 gCardListFilters
python tools/rename_symbol.py data_ov008_02172c2c gCardListSpellIcons
python tools/rename_symbol.py data_ov008_02172c48 gCardListTrapIcons
python tools/rename_symbol.py func_ov008_02155c90 CardList_HasGenre
```

## Build settings that differ from zeldaret/ph

- **Startup string reuse**. In overlay 2, the 24 pointers at 0x02152400
  refer to only six literals. Compile `src/ov002/startup.c` with
  `-str reuse`. The comparison at 0x02151D88 still references its own
  empty string. Preserve the existing relocation records and check the
  [data layout](toolchain.md#data-verified-with-dsi12p1-and-the-flags-above).

- **`mwldarm -nodead`** instead of `-dead`. With dead-stripping, the linker dropped code that
  nothing referenced in the initial configuration (overlay 16 before fix 11, parts of overlays 17, 29, 35, 47 and 49, ARM9
  main and ITCM), and the SHA-1 failed.
- **Header checksums**. For BYYP the [secure area](https://doc.kodewerx.org/documents/gbatek.html)
  covers ROM offsets 0x4000–0x7fff. Only its first 0x800 bytes have extra encryption.
  `tools/fix_header_crc.py` requires the same prefix, then XORs the original CRC
  with the zero-seeded CRCs of the old and new tails. The unknown encrypted
  prefix cancels. This accounts for changes to startup calls and the compressed
  ARM9 size without a BIOS. The script then recomputes the header CRC at 0x15e.
