# Toolchain

## Pinned tool versions

| Tool | Version | Released | Notes |
| --- | --- | --- | --- |
| `dsd` (ds-decomp) | v0.12.1 | 2026-09-07 | Windows asset `dsd-windows-x86_64.exe`. Analyses only ARM9 (main, ITCM/DTCM, overlays); ARM7 passes through unchanged |
| `objdiff` / `objdiff-cli` | v3.8.3 | 2026-10-19 | Supports ARMv5TE (DS). `dsd` needs at least 2.3.2 |
| `wibo` | 1.1.0 | | Linux/macOS only |
| Ghidra | 11.2.1 | | Exactly this version for dsd-ghidra v0.7.0 |
| dsd-ghidra | v0.7.0 | 2026-08-14 | `ghidra_11.2.1_PUBLIC_20260814_dsd-ghidra.zip` |
| melonDS | 1.1 | 2025-11-18 | GDB stub (ARM9 3333, ARM7 3334) |

## SDK versions in this ROM

Read from the ARM9 module parameters and `[SDK+...]` tags (see [rom.md](rom.md)):

| Library | Version |
| --- | --- |
| TwlSDK (core, NITRO mode) | 5.4.30002 (`0x05047532`) |
| NitroDWC / TwlDWC | 5.3.30003, built 2010-05-13 (`TWLDWC_5_3_PATCH3`) |
| NitroWiFi | 3.3.30001, built 2009-10-29 |
| Others | `BACKUP`, Ubiquitous `CPS` and `SSL` |

pret/pokeplatinum and the `ntrtwl/*` reconstructions are NitroSDK 4.2 / NitroWiFi 2.1 /
NitroDWC 2.2. They are a useful reference for function names and structure layouts, but the
code here is newer and will not match them byte for byte.

## Compiler

Metrowerks CodeWarrior for DSi (`mwccarm.exe`, `mwldarm.exe`). Game code is built with a
**`dsi/1.x`** compiler at **`-O4,s`**; `configure.py` uses `dsi/1.2p1` (decomp.me
`mwcc_40_1027`). Which `dsi/1.x` release it is has not been narrowed down, and so far it has
made no difference (see below).

### How it was found (verified)

`tools/mwcc_scan.py` compiles a C file with every version in `tools/mwccarm/` and compares the
function with the original bytes (words under a relocation are ignored). Eleven Thumb
functions of ARM9 main, now in `src/main/`, gave:

| Compilers | Functions identical (of 11) |
| --- | --- |
| `dsi/1.1`, `1.1p1`, `1.2`, `1.2p1`, `1.2p2`, `1.3`, `1.3p1`, `1.6sp1`, `1.6sp2` | 11 |
| `2.0/base` to `2.0/sp2p4` | 5 |
| `1.2/base` to `1.2/sp4` | 0 |

`2.0/*` differs in `func_020181f8`, `DuelSetup_InitMode0`, `DuelSetup_InitMode8`, `Display_AllocCellAnimations`,
`Card_IsInSameNameRing` and `Script_Init` (register allocation and scheduling); `1.2/*` uses another
prologue and epilogue.

- **Optimization `-O4,s`** (size). With `-O4,p` the loop of `Display_AllocCellAnimations` is laid out
  differently, and `DuelSetup_InitMode8` and `func_020181f8` stop matching. `-O2,s`, `-O3,s` and
  `-O4,s` gave the same code for every function tried, so the level itself is not proven.
- **ARM overlays:** three ARM functions of overlay 1 (`src/ov001/`) and the C++ constructor
  `func_ov003_0214d51c` match every `dsi/*` and `2.0/*` version and no `1.2/*` one. That fits
  the same compiler; ARM code has not yet told `dsi` and `2.0` apart.
- **Inside `dsi/1.x`:** 25 small C probes (division and modulo, `switch`, nested loops, 64-bit
  arithmetic, struct copies, byte loops), each built as ARM and as Thumb, produced identical
  code with all nine versions. The only difference found so far is in C++: when a derived
  constructor's base class has a constructor defined in the class body, `dsi/1.1`-`1.3p1`
  inline it and `dsi/1.6sp1`/`1.6sp2` call it with `bl`. It has not been checked against the
  game yet. `dsi/1.2p1` is the default because zeldaret/st (Dec 2009) uses it; change
  `MWCC_VERSION` if a function shows otherwise, and record it here.

Libraries (TwlSDK, NitroSystem, DWC, the MSL runtime) stay delinked, so their compilers have
not been looked at.

### ARM and Thumb

ARM9 main is mostly Thumb (4414 Thumb functions, 913 ARM). Most overlays are ARM only;
overlays 5 and 41 are Thumb only; overlays 3 and 6 mix both. A source file chooses its mode
itself: Thumb files start with `#pragma thumb on` (there is no per-file flag in
`configure.py`).

Thumb functions that end in `ldr r3, =target; bx r3` or `pop {r3}; add sp, #0x10; bx r3` are
normal `dsi/1.2p1` output too: tail calls to ARM functions and variadic functions
([arm9_main.md](arm9_main.md)).

### Getting the compilers

Compilers are proprietary and are never committed. Builds download `mwccarm.zip` from
<https://github.com/decompme/compilers/releases/download/compilers/mwccarm.zip> (the archive
decomp.me uses; it contains `mwccarm/<version>/` folders). zeldaret/ph uses
`http://decomp.aetias.com/files/mwccarm.zip`. On Windows they run natively.

The compilers need the environment variable `LM_LICENSE_FILE` to point at the `license.dat`
that comes in the zip (`tools/mwccarm/license.dat`). Without it, `2.0/*` opens a "FLEXlm
License Finder" window and waits, and `dsi/*` fails with "License check failed".
`configure.py` and `mwcc_scan.py` set the variable in every command.

### Testing a compiler or a flag

```sh
python tools/mwcc_scan.py src/main/display_cell.c Display_AllocCellAnimations --compilers dsi/1.2p1
python tools/mwcc_scan.py src/main/display_cell.c Display_AllocCellAnimations --compilers dsi/1.2p1 --flags=-O4,p
python tools/mwcc_scan.py src/main/display_cell.c Display_AllocCellAnimations --show dsi/1.2p1
python tools/mwcc_scan.py src/main/display_cell.c Display_AllocCellAnimations --asm --flags=-O1
```

Omit `--compilers dsi/1.2p1` to try every installed compiler. Older 1.2
builds reject `-ipa`. With `dsi/1.2p1`, the speed override gives 15/31 and a 0x44-byte
function. The default listing gives 31/31 and 0x3e bytes. For multiple
attempts in a scratch file, put `//--- name` before each version after
the common declarations and pass `--variants`.

The `same/total` score compares two-byte Thumb or four-byte ARM units at
the same offset, ignoring bytes covered by a relocation on either side.
Moving a Thumb call by two bytes can hide a neighboring instruction.
`MATCH` also requires the same size and the same set of relocated bytes.
`--show` identifies the first offset covered on only one side. A full
score with differing coverage also prints this diagnostic without `--show`.

In the aligned listing, each reference carries its byte offset from the
function start and the destination name. For example, the default
`Display_AllocCellAnimations` listing shows `bl +0x14 Heap_Alloc` on
both sides. A difference in offset or label marks the pair with `~`.
An absolute pointer occupies one `.word` row, even in the middle of
Thumb code. This keeps the [formatter's](arm9_main.md#formatted-output)
`gTextState` reference at +0x2C0 together and the instructions after it
aligned. The `shape` denominator can therefore differ from older scans.

The original column looks up symbols in the destination module and
recognizes Thumb function pointers with bit zero set. The compiler
column uses ELF symbols. Section names such as `.bss` can refer to
the same storage as a named variable in the original. The labels
do not affect the byte score or `MATCH`. Use objdiff to check relocation
types, destinations and addends before linking.

To inspect a Thumb switch and the following code, run

```sh
python tools/mwcc_scan.py src/main/format.c OS_VSNPrintf --show dsi/1.2p1
python tools/mwcc_scan.py src/main/format.c OS_VSNPrintf --asm
python tools/check_thumb_switches.py
```

The [conversion table](arm9_main.md#formatter-dispatch) runs from
`.short [0] +0x1cc -> +0x1e0` to `.short [9] +0x1de -> +0x344`.
The listing recognizes immediate bounds checks followed by a
PC-relative load and branch. Byte entries are unsigned and may need
a padding byte. Halfwords are signed. Both use the address of the
table plus two as their base. The compact listing resumes at the
next ELF code marker after an inline data region.

The [Unicorn check](../tools/check_thumb_switches.py) runs the six
dispatch instructions after each recognized range check in the
extracted European images. Across 383 functions, all 4,128 indices
gave the expected load address, width and branch destination in
121 byte tables and 333 halfword tables. The five destinations for
[Fiend Comedian](dsd_fixes.md#drop-off-and-fiend-comedian) are checked
separately against the stage order, as are the six destinations for
[Last Turn](dsd_fixes.md#overlay-3-last-turn-callbacks). The
[overlay 5 dispatcher](dsd_fixes.md#overlay-5-hand-growth) at 0x0234326C
also has six checked destinations. Its table at 0x02343296 contains
offsets 10, 20, 76, 120, 178 and 210 from 0x02343298. Other switch
patterns and the code at the destinations are outside this check.

For large switches, check the lowest case even when it returns the
default value. [`DeckList_GetParticipantRow`](../src/main/deck_participants.c)
tests zero directly. Omitting `case 0` makes mwcc subtract seven
before indexing the jump table and shortens the function by 16 bytes.
If the bytes agree but objdiff decodes an inline pool as instructions,
compare the ARM mapping symbols at both boundaries. See the
[participant switch analysis](dsd_fixes.md#23-participant-switches).

In [Story_PrepareDuel](../src/main/story_duel.c), treating the option bits
as a standalone global delayed the literal load into r6 until after
`Bytes_ReadLE16`. The call moved from +0x8A to +0x88 despite the correct
function size and relocation count. With a pointer to the nested
`gDuelSetup.storyOptions` field, mwcc loads r6 before adding 0x1E to
the record pointer. All 87 relocation sites and targets then match.

`shape a/b` counts aligned mnemonics when insertions are allowed.
One extra instruction can shift every offset after it, so a function
can score 4/42 with a shape of 40/42. Check the first divergence before
rewriting a whole block.
`--show` prints the listing aligned that way and marks each line as identical, same instruction
with other operands, another instruction, or present on one side only.

`--variants` reads a file with several attempts at the function, each after a line
`//--- name`, with the common includes and declarations in front of the first; it replaces
one-off scripts that generate and score spellings. `--asm` compares nothing: it prints each
function of a file on one line, with calls and literal pool loads by name. It is for small
experiments, in a file without the project's headers, that isolate one behaviour of the
compiler; the entries under "Statements, arguments and addresses" below were found that way.

### Integer runtime symbols

Save this probe as `../wide.c` outside the repository and run
`python tools/mwcc_scan.py ../wide.c --asm` with the project compiler.
Separate functions keep the six calls visible in the object.

```c
#pragma thumb on
typedef unsigned long long U64;
typedef long long S64;

U64 WideDivide(U64 a, U64 b) { return a / b; }
U64 WideRemainder(U64 a, U64 b) { return a % b; }
U64 WideMultiply(U64 a, U64 b) { return a * b; }
S64 SignedDivide(S64 a, S64 b) { return a / b; }
S64 SignedRemainder(S64 a, S64 b) { return a % b; }
S64 SignedMultiply(S64 a, S64 b) { return a * b; }
```

With `dsi/1.2p1` each function is eight bytes with a single call
at +2. In source order the targets are `_ll_udiv`, `_ull_mod`,
`_ull_mul`, `_ll_sdiv`, `_ll_mod` and `_ll_mul`. In particular the
unsigned quotient and remainder have different prefixes. See the
[linked ARM entries](arm9_main.md#64-bit-integer-arithmetic) for the
evidence behind the names in this ROM.

## Flags

```text
mwccarm: -O4,s -enum int -char signed -str noreuse -proc arm946e -gccext,on -fp soft
         -inline noauto -ipa file -Cpp_exceptions off -RTTI off -interworking -w off -sym on
         -gccinc -nolink -msgstyle gcc  (+ -lang=c or -lang=c++)
mwldarm: -proc arm946e -nodead -nostdlib -interworking -map closure,unused -msgstyle gcc
         (final link adds -m Entry)
```

The compiler version, `-O4,s` and `-ipa file` have been checked against the game (below). The
other compiler flags come from zeldaret/ph and nothing has contradicted them yet; most
(`-enum int`, `-char signed`, `-str noreuse`, `-inline`) only show up in functions that depend
on them. The linker uses `-nodead` instead of ph's `-dead`: with dead-stripping, unreferenced
delinked code disappears and the SHA-1 fails (see [dsd_fixes.md](dsd_fixes.md)).

pret/pokeplatinum (CodeWarrior 2.0/sp2p2) builds C game code with `-ipa file -inline
on,noauto -enum int -lang c99`, and most game files with `-thumb`.

### `-ipa file` (verified)

The game's `.rodata` is sorted by size inside each source file: in the block used by
`Card_GetFlipEffectKind`-`Card_GetSpeedSpellCid`, the objects grow from 2 to 0x278 bytes while the functions
that use them come in any order, and the same holds for the blocks after it. The lights file
(`src/main/script_lights.c`) has three local array initializers: by function, `ids` (0x10
bytes) then `dirs` (0x18) and `colors` (8); in the ROM, `colors`, `ids`, `dirs`.

Every `dsi/*` version emits one `.rodata` section per object, in source order, and the linker
keeps that order. With `-ipa file` (file-level interprocedural analysis) the compiler emits
them sorted by size, as in the ROM, and keeps the functions in source order. `-inline
deferred` also sorts them, but reverses the functions. (`1.2/sp3` and `1.2/sp4` sort them
without any flag.)

`-ipa file` changed one function that matched before: the `for` loop of `Display_AllocCellAnimations`
gained a `count > 0` guard in front of it (`-inline off` does the same). Written as a `while`
loop, it matches with `-ipa file`. With that change the ROM rebuilt identical and all the other
matched functions were unaffected.

### Data (verified with dsi/1.2p1 and the flags above)

- A function-local `static` gets a mangled local name, `_ZZ<len><function>vE<len><name>`
  (`_ZZ12GetLightPoolvE4pool`), and every function that uses it loads its address from two
  literal pool entries (one for the address, one for direct accesses). A file-level `static`
  or `extern` gets a single entry. The game does the former for all the script object pools,
  so they are written as a static local of a `static inline` getter. Without `inline`, the
  getter is also emitted as an 8-byte function of its own, even though every call is inlined.
- Anonymous objects (local aggregate initializers, string literals) are named `@NNN`. The
  number depends on everything the compiler has read before, headers included: an `inline`
  function and an `enum` put in front of the lights file shifted its three names by 4. After
  such a change `ninja check` reports the new name ("Possible name: @NNN") and `symbols.txt`
  has to follow.
- Scalar locals spilled to the stack got their slots in declaration order from the top down
  (the first declared at the highest address) in `ScriptObj3d_SetModel`, the one function checked so
  far; its three arrays did not follow that order. A variable assigned in two separate places
  can get two slots, so a function that reuses one variable may need one variable per use.
- String literals in [overlay 2](../src/ov002/startup.c) produce individual
  `.data` sections. The startup unit overrides the default with `-str reuse`
  because all 15 empty slots of the path table share one address. The
  comparison against the empty string uses a separate object. The stage
  table, literal sections and path table interleave by size. Equal-sized
  strings can change order when another global is defined. The linker
  aligns each section to four bytes and the end of the range to 32.

In [Duelist_BuildLpBarGradient](../src/main/duelist_color.c), the first
loop makes three signed division calls per store. With `*palette++`,
mwcc advances the pointer before the calls and spills the old address.
Moving the increment into the loop step (`i++, palette++`) keeps the
destination in r5 through the calls and matches all 216 bytes.

The [duelist table unit](dsd_fixes.md#22-duelist-table-alignment) uses
`-ipa off`. With `-ipa file`, mwcc 1.2p1 emits four separate sections of
25, 52, 52 and 60 bytes. The linker's `ALIGNALL(4)` moves both halfword
tables. With IPA disabled for this file, one 192-byte section places the
symbols at offsets 0, 26, 78 and 132 with natural alignment.

The [panel animation unit](../src/main/card_info_animation.c) also uses
`-ipa off`. With file IPA the four 12-byte bank and file arrays precede
the sprite state and the nine shared words move out of sequence. With
IPA disabled, reverse declaration order gives a single 0x650-byte BSS
section. The [original code](dsd_fixes.md#card-panel-paths-and-animation-slots)
also reaches the first animation's alpha from the sprite state base, so
the distance between the arrays matters. The 92 initialized bytes
in this unit follow the same reverse order. The three coordinate pairs
come first, followed by the texture sizes and then the path formats.

Check equal-sized tables in the link map when extending an object.
With the two new suffix pointer tables in
[card_info_resources.c](../src/main/card_info_resources.c), mwcc emits
the two 48-byte texture tables in reverse declaration order. Both
tables can match individually in objdiff even when their addresses
are swapped. The quad renderer at 0x020202ac expects widths at
0x0209b870 and heights at 0x0209b8a0. Check both symbols and the
module checksum.

The card units show how section alignment interacts with size ordering. With the project
flags, mwcc packs the small file-local constant tables below 64 bytes into one section per
unit (0x27A and 0x8FE bytes). Each larger table gets a section of its own. The linker's
`ALIGNALL(4)` aligns each *section*, even when the elements are halfwords. This accounts
for six two-byte gaps at 0x0209bc8a, 0x0209be9a, 0x0209bf0e, 0x0209c116, 0x0209ce6a
and 0x0209ceae. No explicit padding is needed in the arrays. The equal-sized tables in these units keep declaration order. The otherwise unreferenced table at 0x0209bacc is retained with a
discarded expression in `card_lists.c`. It emits no instructions or relocations.

The save unit pools initialized and uninitialized scalars separately. The five
pointers to `sSaveStrings` include two write cursors, two read cursors and an
otherwise unused genre path, retained like the unreferenced card table.
Combining these globals into a single struct changes how the compiler hoists
addresses in `Save_ReadRecords3` (0x0202ef50). Keep `sSaveGeneration` as a
separate scalar and check all the data sections when changing declaration order.

### Inlining (verified with dsi/1.2p1 and the flags above)

- Small functions defined earlier in the same file are inlined into their callers even
  without `inline` and with `-inline noauto`. `void *Pac_AllocBlock(void) { return blocks +
  Pac_TakeBlock() * 0x200; }` disappeared into its caller; written with a local
  (`u8 index = Pac_TakeBlock(); return blocks + index * 0x200;`) it stays a call, as in the ROM,
  and still matches on its own.
- At `-O4,s`, the PAC search loops stayed out of line with `static inline`
  and the tested `-inline` modes. `#pragma always_inline on` before the
  helpers and caller inlined both searches in `Pac_GetIndex` and the
  name comparison in `RomFile_Lookup`. In a two-call probe, both
  inlined loops compute the slot pointer before comparing the hash.
  The out-of-line helper adds the offset only on a hit, as both BYYP
  loops do. At `-O1,s` the probe keeps that order when inlined, but
  the complete loader still differs. Passing the result through an
  output parameter at `-O4,s` did not change the inlined loops.
- [RomFile_Lookup](../src/main/pac_init.c) matches with two nested
  inline helpers. Keeping the record cursor in `FindEntry` and the byte
  index in `HasNamePrefix` places them in r3 and r2. Inlining only the
  comparison swapped those registers. Check the zero length through the
  byte cursor before reading the typed record. Using the length field
  for both tests let the compiler reuse it and spill the block pointer.
  Keep the end of the query and a mismatched byte as separate returns.
- Operand order matters for the `u8` filename checksum. With a signed
  `char` name, `check ^= name[i]` emitted `ldrb` and `eors`.
  `check = name[i] ^ check` gives the original signed load and the two
  shifts by 24 that narrow the XOR result at 0x020245F4–0x020245FC.
- A `static inline` function that divides (`/ 31`, a call to `_s32_div_f`) is not inlined
  either: it is emitted on its own and called. The same function with `>> 5` instead is
  inlined. The polygon drawer of `script_obj3d.c` has the color product inlined four times,
  so it is written as a macro there.
- A `static inline` function with an `if`/`else` (no loop) called from two places is not
  inlined: it is emitted on its own (a local symbol) and called, with the default flags and with
  `-inline on`, `auto`, `all`, `smart`, `deferred` or `level=8`, and also as a plain `static`
  function. Called from one place, it is inlined and its constant arguments are folded into the
  body. `#pragma always_inline on` inlines every call, also folding the constants. Seen in
  `ScriptScreenFx_UpdateWindowVisibility`, whose cases load a different constant into a register and jump to one shared
  body: neither form gives that; a variable assigned on two paths that meet does (the comment
  in `src/main/script_screen_fx.c`).
- `-inline deferred` emits a file's functions in reverse order.
- With `-inline off` (or `none`), 85 of the 86 functions matched at the time still matched;
  `Display_AllocCellAnimations` (then written with `for`) changed its loop shape (test at the top instead of
  a jump to the test). The project keeps `noauto`.

#### A trailing pragma can change an earlier call

With `-ipa file`, check the complete translation unit when combining
previously separate files. In this two-call probe the final setting
of `always_inline` affects the earlier definition of `Probe`.

Save this as `probe.c` in the repository's parent directory. From
the repository run `python tools/mwcc_scan.py ../probe.c --asm`.

```c
#pragma thumb on
#pragma always_inline on

typedef struct {
    unsigned hash;
    unsigned stamp;
    void *names;
    void *table;
} Slot;

extern Slot slots[32];

static inline Slot *Find(unsigned key) {
    int i;

    for (i = 0; i < 32; i++) {
        if (slots[i].hash == key) {
            return &slots[i];
        }
    }
    return 0;
}

Slot *Probe(unsigned key) {
    Slot *slot = Find(key);

    if (slot == 0) {
        slot = Find(-1);
    }
    return slot;
}
```

| Lines appended after `Probe` | Output with the project flags |
| --- | --- |
| None | One 0x40-byte `Probe` containing two loops |
| `#pragma always_inline reset` | A 0x14-byte `Probe` with two calls and a 0x24-byte `Find` |
| The reset followed by `#pragma always_inline on` | One 0x40-byte `Probe` again |

Adding `--flags="-ipa off"` for this experiment gives the 0x40-byte
version in all three cases. With no trailing pragma and
`--flags="-O1,s"`, `Probe` grows to 0x44 bytes and computes each slot
pointer after the comparison. Neither change is part of the build.

### Statements, arguments and addresses (verified with dsi/1.2p1 and the flags above)

Found with `mwcc_scan.py --asm` probes while matching the text getters of `src/main/card.c`.

- **A local assigned once is forwarded into its use; one that is assigned again is not.**
  With `offset = id * 4; Read(path, &buf, offset, 8);` and nothing else assigned to `offset`,
  the product is computed where the argument is set up, after the other arguments have started
  to take their registers: `adds r2, r0, #0; ldr r0, =path; ...; lsls r2, r2, #2`. When the
  same variable is assigned again further down (`offset = buf.index[0];`) the first assignment
  stays a statement of its own and comes out first, straight from the incoming register:
  `lsls r2, r0, #2; ldr r0, =path`. The second value has to be a different one for the
  compiler: with `u32 offset` reading a `u32` it is a plain copy, the variable goes back to
  one definition, and the first form returns; with `s32 offset` it does not. No optimization
  level, `-opt` switch or compiler version changes this; only the source does.
- **Repeated reads of the same pointer can survive two field stores.**
  In [Link_ConnectToAdHocParent and Link_StartAdHocParent](../src/main/link_adhoc.c),
  binding the task pointer once keeps it in r1 for stores at +0x48
  and +0x34. Accessing the global for both stores reloads it between
  them. In the same file, a switch on the wait result in
  `Link_CancelAdHocScan` emits the two return paths at 0x0200F22A
  and 0x0200F22E. An if with the same returns computes a negated
  boolean and uses one epilogue.
- **The index type can change stack slots.** In [Font_GetFWGlyph](../src/main/text_page.c)
  the language and FW file index occupy `sp + 0` and `sp + 4`. Using the
  signed file index for both tables swaps them at six instructions.
  Casting just the sheet index to `u32` reproduces all 1,362 halfwords
  with the same relocation sites. In `Font_GetFWLatinGlyph`, computing
  `size * code + FW_ADVANCE_BYTES` together keeps the prefix adjustment
  before the sheet test. Adding it in a separate statement moves the
  addition into both branches.
- **An argument's operands are evaluated before the call's arguments are set up, its outermost
  operation at the argument's own place.** That is why the forwarded product above ends up
  after the load of the path.
- **Code that ends both branches of an `if`/`else` is emitted once, after the join.**
  `size = end - offset;` written in each branch of `Card_GetDesc` gives the single
  `subs r3, r0, r2` of the original; written once after the `if`, with the end in a variable of
  its own, it does not (35/46).
- **That merge comes after the registers are allocated**, so the two spellings give the same
  instructions with different registers. `CardCache_FindNode` walks a tree with
  `if (...) { *index = node->left; } else if (...) { *index = node->right; } else { break; }`
  and then steps to the next node, `node = &sCardDb.nodes[*index];`. With the step written once
  after the `if`, the parameter `id` is copied to r6 and every other value sits one register
  lower (4/42 exact, shape 40/42). With the step written at the end of each of the two
  branches, the final code is the same single tail, but `id` stays in r1 as in the ROM
  (42/42): each branch had temporaries of its own while the registers were being chosen. So
  when only registers differ around a join, look for a statement that both branches could
  have ended with. `CardCache_Get` is the same on a larger scale: the five stores that fill in
  the new node are written in both branches (left child, right child), and the ROM has them
  once.
- **Widening a byte before assigning it to a halfword can affect Thumb shifts.**
  In [`Bytes_ReadLE16`](../src/main/bytes.c), `u16 high = (u32)data[1]`
  makes `high << 8` compile to a left shift by 16 and a logical right shift
  by 8. Omitting the cast gives a single left shift by 8 and shortens the
  function by two bytes with `dsi/1.2p1`.
- **A narrow value stored twice in one block gets a register of its own.** With `s32 slot`,
  `node->left = slot; ...; child->slot = slot;` (both fields `s16`) in the same block computes
  the truncation once into a new register (`lsls r3, r0, #16; asrs r4, r3, #16`) and both
  `strh` use it, which also pushes other values out of their registers. With `s16 slot` there
  is no conversion and both store the variable's register. A function that returns `s16` is
  not extended again by its caller (assigning an `s32` result to an `s16` variable is), and it
  does not truncate at its `return` when the value comes from an `ldrsh`
  (`CardCache_ReadRecord`, `CardCache_Get`: 67/106 → 106/106).
- **`*(p + i * 2 + 1)` and `p[i * 2 + 1]` differ.** The first scales `i` once and puts the
  constant in the load (`lsls r1, r1, #3; adds r0, r0, r1; ldr r0, [r0, #4]`); the second
  computes the whole index (`lsls r1, r1, #1; adds r1, r1, #1; lsls r1, r1, #2;
  ldr r0, [r0, r1]`).
- **A field far into a big global** (offset 0x2438), tested twice in one condition. As a field
  of the struct object, the offset goes into the literal: `ldr r0, =sym+0x2438; ldr r0, [r0]`.
  Through a pointer that was cast (`(Big *)bytes`, where `bytes` is declared as an array of
  `u8`, or `(Big *)(u8 *)&object`), the address and the offset are two literals:
  `ldr r1, =sym; ldr r0, =0x2438; ldr r0, [r1, r0]`. Through a pointer to the object without a
  cast, two addresses are loaded (`=sym+0x2400` and `=sym`). A single access gives
  `ldr r0, =sym+0x2400; ldr r0, [r0, #0x38]` in every form. The game has the second form in
  `Card_GetRubyDesc` and the single-access form where dsd cut `data_0212646c` out of the same
  struct ([arm9_main.md](arm9_main.md)).
- **A load is not followed by its use when something else can go in between.** After
  `ldrh r1, [r2]` mwcc moves up the first later instruction of the same block that is free to
  move, even an argument of the next call: `REG &= ~0x3020; f(0, 0, 0, 0);` gives
  `ldrh r1, [r2]; movs r3, #0; ands r0, r1; strh r0, [r2]; movs r0, #0; ...`. A join of two
  branches between the load and the call stops it. `ScriptCamera_InitPool` (not matched) has
  the arguments in plain order after such a load, so its original has a block boundary there
  whose source form is not known. The move is made late, on instructions that already have
  their registers, and it crosses statements: the same function, in the ROM, has the three
  arguments of the next call between a `ldr r7, =0x4000540` and the `str r4, [r7]` that uses
  it. Forms that still let the gap be filled, because they are folded away before that point:
  the same code in both branches of an `if` (the test goes too), a zero argument written as an
  expression (`p - p`, `p & 0`, `(p, 0)`, `sizeof(x) == 3`...), an `inline` with a constant
  `if (enable)` under every `-inline` mode, a call to an empty `static` function,
  `goto next; next:`, an empty `asm {}`, `switch (1)`, `while (1) { ...; break; }`, a 64-bit
  third argument, and an unprototyped call with four or five arguments. No setting changes it
  either: `-O2,s`, `-O3,s`, `-O4,p`, another `-proc`, any single `-opt no...` switch
  (`noschedule` and `nopeephole` among them) and `#pragma optimize_for_size off` or
  `optimization_level 2` around the function give the same code. Only `-O0` and `-O1` leave
  the arguments in order, and there the gap holds the load of the mask instead
  (`ldrh r1, [r2]; ldr r0, =0xcfdf; ands r0, r1`).
- **Masking the priority bits of a 16-bit register.** In
  [`CardInfo_ResetCard`](../src/main/card_info_pages.c), the explicit
  assignment `reg = reg & ~3` emits `movs` and `bics` for each of the
  two sub BG controls. With `reg &= ~3`, mwcc shares a 0xfffc literal
  across both updates and keeps it in an extra register. The function
  grows from 72 to 76 bytes. The two forms also differ in a small test
  with consecutive volatile halfwords and a call between the writes.
- **A call can pass more arguments than the function takes.** With a declaration that has no
  parameter list (`BOOL f();`), or with none at all, `f(counts, 0)` loads the 0 into r1 even
  though `f` reads only r0. Because that 0 is needed until the call, the compiler creates it
  early and reuses it for a store of the same constant just before:
  `movs r1, #0; strh r0, [r4, #4]; strh r0, [r4, #6]; add r0, sp, #0; str r1, [r4, #0x1c]; bl`.
  With the one-argument call the 0 is made in r0 after the `strh` and the argument last
  (`ScriptObj3d_InitPool`, 51/56 → 56/56). A prototype in scope rejects the extra argument, so
  the declaration has to be the old-style one.
- Tests of one value against two or three neighbouring constants keep their shape only as a
  `switch`. `x == 10 || x == 11` becomes one range test (`subs r0, #10; cmp r0, #1; bls`), and
  so does `x == 0 || t == 13 || t == 14` for its last two terms; a `switch` with those cases
  gives one compare and branch per value (`cmp r0, #10; beq; cmp r0, #11; bne`), which is what
  the type and frame tests of `src/main/card_lists.c` have. The negated form of an `&&` chain,
  `if (!(x != 0 && t != 13 && t != 14))`, also keeps one compare per term
  (`Card_CanBeNormalSummoned`, where the chain comes from a macro).
- `return f(x) && g(x);` and `BOOL result = FALSE; if (f(x) && g(x)) { result = TRUE; } return
  result;` compile differently: the second sets the result register to 0 before the first call
  (`movs r4, #0`), as the three `Archetype_Is...WithIdBit15` functions of
  `src/main/card_archetype.c` do.
- `sizeof` makes a comparison unsigned: `cid < FIRST + ARRAY_COUNT(table)` ends in `bhs` where
  the same test against a plain constant ends in `bge` (`Card_GetArtwork`).

In [overlay heap setup](../src/main/overlay_heap.c), keeping a local
pointer to `gOverlayState` after the search swaps r6 and r7 in 19
Thumb instructions. Direct field access gives r7 to the first index
and later the state, leaving r6 for the heap start. Keeping a separate
pointer to the heap field also preserves the literal with addend 0x2C.

### Order of the back end (from the compiler binary)

`mwccarm.exe` of dsi/1.2p1 holds the labels of a listing of its back end, one per phase, in
this order: `AFTER INSTRUCTION SELECTION`, `AFTER REGISTER COALESCING`,
`AFTER LOAD/STORE EXPANSION`, `AFTER PCODE EXPANSION`, `AFTER REAPPLY LOCAL OPTIMIZATIONS`,
`AFTER REGISTER COLORING`, `FINAL CODE`; and the names of other passes (`BRANCH TAIL MERGE`,
`PEEPHOLE FORWARD`, `MOVE CONSTANT LOADS`, `LOCAL COMMON SUBEXPRESSION ELIMINATION`,
`MEMORY STORE-LOAD OPTIMIZATION`) and of source files (`Coloring.c`, `InterferenceGraph.c`,
`SchedulerARM9.c`). The order of the first list is the order of the strings in the file, not
something seen running; the two facts above that depend on it (tail merge and the filling of
load-use gaps both act on code that already has registers) were checked with probes.

That listing cannot be had from this build: `#pragma debuglisting`, `debug_listing`, `dumpir`
and `dump_file` are accepted and write nothing, and `#pragma debugmode on` is rejected. Only
`#pragma codegen_statistics on` and `instruction_statistics on` write a file
(`CodeGenStats.txt`, counts of instructions).

### Functions optimized for speed (verified)

In [overlay 0](../src/ov000/effects.c), `Display_WriteWindow` copies
four signed halfwords to the stack. With `-O4,s` the compiler emits
a loop. With `#pragma optimize_for_size off` it emits the original four
loads and four stores. The same setting gives the signed multiply and
shift for division by 255 in `Display_UpdateFade`.

The ARM loop in [DuelHand_Remove](../src/ov003/duel_hand.c) also
needs this setting. With the file default, `dsi/1.2p1` emits 204 bytes.
Disabling size optimization for just this function restores the
208-byte layout. Inside the matching-word branch, reading the mask
word once into a local gives the operand order at 0x02151888.

In [DuelField_UpdateHandMarkers](../src/ov003/duel_hand_markers.c)
the nested two-iteration loops take 96 bytes with the file default.
Turning off size optimization for this function restores the 100-byte
layout at 0x02171270. In the following marker setup function, increment
the tile number after both copies of each tile. This keeps the left
and right stores paired in the original order.
Re-reading the field in both expressions reverses the two inputs to
`and` even though the result is identical.

Some leaf Thumb functions save registers without `lr` and return with `bx lr`
(`push {r4-r7}` ... `pop {r4-r7}; bx lr`), where the same C at `-O4,s` gives
`push {r3-r7, lr}` ... `pop {r3-r7, pc}`. No compiler version (`1.2/*`, `2.0/*`, `dsi/*`) and
no `-proc` gives that at `-O4,s`; `-O4,p` does, and so does `#pragma optimize_for_size off` in
front of the function, with the rest of the file still at `-O4,s`:

```c
#pragma optimize_for_size off
void ScriptObj3d_SetTexImageParam(...) { ... }   // TEXIMAGE_PARAM
void ScriptObj3d_SetVertex(...) { ... }   // VTX_16
#pragma optimize_for_size reset
```

So the game has functions optimized for speed inside files optimized for size. In main's game
code there are 27 such leaf functions (a leaf that pushes registers without `lr`) against 52
that push `lr`; many write one hardware register with a mask (`0x02020bb0`: BG control,
`0x020294a8`: window, `0x02027fa8`: texture parameters), like inline register helpers. Whether
the pragma is how the original did it is open (they could come from a header); it is the only
setting found that reproduces them. One hint for the header theory, not tested: in
`src/main/script_screen_fx.c` the four window-layer setters of this kind (`ScriptScreenFx_SetWin0Inside`,
`ScriptScreenFx_SetWin1Inside`, `ScriptScreenFx_SetWinOutside`, `ScriptScreenFx_SetSubWinOutside`) each sit right after the first function
that calls them, in the order of its calls, which is where an out-of-line copy of an inline
function would go; and the same setter for the sub screen's `WININ` is inlined in
`ScriptScreenFx_UpdateWindowLayers`, written out in the ROM. Without the pragma, `-ipa file` also inlined the call
`ScriptObj3d_SetTexImageParam(0, 0, 0, 0, 0, 0, 0, 0)` into the function before it, which the ROM does not.
`-O4,p` also inlines functions with loops. `#pragma optimize_for_size off`
alone did not inline the search in `Pac_GetIndex`. See [Inlining](#inlining-verified-with-dsi12p1-and-the-flags-above).

The [formatter output loops](../src/main/format.c) show both effects.
The size setting gives 42 and 44 bytes for `Format_Pad` and
`Format_WriteString`. Each jumps to the comparison before entering
the loop and returns with a pop into `pc`. Disabling size optimization
gives 46 and 48 bytes, tests the length against zero before the first
store and restores `bx lr`. Declare the index before the clipped
length. Reversing the declarations swaps their registers in both loops.

Keep the same override through `OS_VSNPrintf`. Testing the first
byte through `const s8 *` preserves the separate load after the
language check. For a signed conversion, testing bit 31 of
`value >> 32` saves four bytes compared with masking bit 63
directly. Select the length flag before merging it with the other
flags. This places the first `%c` output call at +0x224.
The parser matches all 841 halfwords with the project flags.

The [text page unit](../src/main/text_page.c) uses
`#pragma optimize_for_size off` from `TextPage_BuildPalette` through
`TextPage_SetTilemapPalette`. With the size setting, the palette loop,
the sign test for the space advance and the two tilemap prologues
change. Reset before `TextPage_SetMargins`. In `TextPage_GetPen`,
keep the page parameter mutable. The store through the first output
can alias the page's Y coordinate. At 0x020034B2 the store precedes
the load at 0x020034B4. The [page test](../tools/check_text_page.py)
exercises that order.

The [shared text renderer](../src/main/text_page_draw.c) uses the
speed setting too. It clears the four lookahead widths with four
stores. In the first size-optimized version the initializer emitted
a call to `__clear`. Keeping the default space width unsigned, like
the page's space and glyph advances, places it at SP + 0x34.
With a signed local the conversion moves its slot to SP + 0x1C
and shifts six other locals. Inlining the step past one glyph and
its following controls keeps the separate lookahead loops at
0x02006B92 and 0x02006BBC.

The [card panel](../src/main/card_info_panel.c) has two more examples
of this pattern. The BG2 and BG3 control setters at 0x02020bb0 and
0x02020bd4 each save r3–r6 and return with `bx lr`. Reset the option
before `CardInfo_LoadLinkIcons`. In `CardInfo_SetEnabled`, keeping the
setup inside a positive enable test preserves the long branch from
the initial guard. An early return after the release loop shortens
the 612-byte function by four bytes.

The [LC and FW callbacks](../src/main/font_draw.c) and [drawing passes](../src/main/text_page_draw.c)
also compile with size optimization off. In `Font_ExpandMask`, the target
compiler emits a register shift to recover the high word of a shifted
pixel mask. ARM logical right shift by 32 yields zero on a word-aligned
row. ISO C does not define a 32-bit shift by 32. The non-Metrowerks
branch uses a 64-bit intermediate for that reason. Using it under mwcc
introduces a helper call. Run the [Korean expansion checks](formats/fw_font.md#file-backed-glyphs)
when changing the expression or compiler.

In the [LCFont blitters](formats/lcfont.md#drawing-into-tiles), an
aligned source row gives a left shift of 32 for the second word.
The eight-bit path also shifts by 32–64 bits or uses a negative
count in the first tile. The ARM register shifts give zero for all
these counts. The source checks the range on other compilers and
reads only the requested source bytes there.

To reproduce the three Thumb functions, compute the high bit of each
nonzero pixel before shifting it down. Keep the final addition and
exclusive OR separate. Combining them in the byte path changes the
registers used for the destination loads. In the wide path start the
carry with the last two pixels of the first word before merging the
other shifts. The six address literals refer to `gTextState` and
the two pixel mask tables.

In [ITCM](../src/itcm/font_blit.c) all seven FW blitters are optimized
for speed. The final row stride and the ARM source address are both
unsigned. With a pointer increment the compiler copies the stride into
two different loop temporaries. Use the same unsigned arithmetic in
both loops and declare the loop counter after the pixel shift in the
shared inline helper. For the mask, OR the biased nibbles into the
original pixels before isolating bit 3. Reversing the assignment
changes the register allocation at 0x01FF8244. The layout and mask
arguments are constants at each entry point. The resulting object
contains no calls or relocations. The [row reader and four-bit blend](../include/font_blit.h)
are also inlined into the LCFont code.

The three LCFont readers each inline the [wide lookup](../include/font_wide.h)
and call a different blitter directly. Separate the single-byte and
wide address calculations. With `glyph += bytes * code` in the first
branch, the compiler copies the byte count then multiplies before
jumping to the common pointer addition. Reversing the operands moves
the multiply past the jump and changes the offsets of the wide lookup.
Check the [internal branches](dsd_fixes.md) before comparing relocations.

### Script background control writes

In `ScriptBg_Configure` the first switch ends with a single halfword
store at 0x0201E8B2. With the size term after the masked register read,
a macro that packs size, color depth, screen base, character base and
palette selector shares more code across cases than BYYP does. Moving
`size << 14` before `reg & 0x43` produces the original 976-byte length
and keeps the descriptor in r5. The register allocation still differs.
In main BG0 the ROM spills the shifted palette selector at 0x0201E766.
The macro spills the shifted color depth instead. Check the spill and
the separate BG1 branch before merging [the two background units](code_progress.md#script-backgrounds).

### Save notice display helpers

Both BG1 setters in [save_notice.c](../src/main/save_notice.c) use the
leaf return above with `optimize_for_size off`. Reset the option before
the two error handlers. The original repeats the input loop in both
the recovery and Wi-Fi paths. With `always_inline on`, keep the write
error handler out of line explicitly. The branch at 0x0201DCFA must
still call 0x0201DCC4.

In the shorter Wi-Fi layout the compiler keeps the result of
`G2_GetBG1CharPtr` in r7 across the message lookup. The shared drawer
at 0x0201D9B4 spills this pointer. In the original it reloads r2 from
`[sp, #8]` just after the multiplication in the margin calculation
and later copies r2 to itself before shifting r3. The current two-branch
reconstruction reloads r2 at the copy instead. The drawer remains
outside the [complete unit](code_progress.md#save-and-wi-fi-notices).

### Reuse the profile base

In [duelist.c](../src/main/duelist.c), passing `gSaveProfile + 0x84`
to the identity helper emitted a separate literal and increased the
player builder from 0x100 to 0x104 bytes. With the array member
`SAVE_PROFILE->identitySource`, mwcc keeps the profile base in r4,
adds 0x84 to a copy and reuses r4 for the name and appearance. Check
the [profile addends](dsd_fixes.md#17-duelist-profile-fields) as well
as the instruction sequence.

### Preserve both deck decisions

In [duel_slot.c](../src/main/duel_slot.c) mwcc keeps the two mode tests
on opposite sides of `DuelSetup_SetDeck`. The first selects a pointer
with a conditional expression. The second uses separate calls to
`Save_SetProfileMode` in the two branches. Passing the same condition
as a ternary argument increases the function from 0x19C to 0x1AC bytes.
A shared inline function for the profile copies also emits a call.
The macro keeps both copies in place.

In the same file, assigning the 16-bit `selected` bitfield to a `u16`
in `DuelSetup_SetPartner` repeats the left and right shifts by 16 and
adds four bytes. Keeping the extracted word in a `u32` and narrowing
the masked download ID at the call reproduces the 0x16C-byte function.
The mask is 0x7FFF. Clearing bit 15 with a 32-bit complement changes
the literal. In `DuelSetup_SetOpponentFromRow`, the expression
`row >= 2 ? row + 1 : row` computes the increment first. Reversing the
conditional and swapping the operands changes three Thumb instructions.

### Cell transfer state

The [cell unit](../src/main/display_cell.c) defines a 1,024-byte OAM
buffer followed by three four-byte globals. With `dsi/1.2p1` and
`-ipa file`, the three words come first in BSS. A small test with
`int buffer[256], a, b, c` emitted `a, b, c, buffer`. Moving the buffer
to the end of the declaration produced `a, c, b, buffer`. Changing
only the order of accesses did not put the words back in source order.
Check the offsets and the section symbols when merging files.

The two NTBG units each refer directly to one size word. The cell unit
addresses both sizes and the wait flag at offsets 0, 4 and 8 from
one base. In `Display_UploadCellPalette`, using the fifth parameter
directly left the size in its incoming slot at SP +0x18. Converting
the signed count to a local unsigned size reproduced the copy to SP +0.

### Check the order of local data

In [portrait.c](../src/main/portrait.c), declaring the suffix tables
as external arrays left 181 of 196 halfwords in the face loader and
113 of 132 in the hair loader in place. The stores of arguments to
`OS_SPrintf` moved relative to the table loads. Function-local static
arrays of pointers to constant characters reproduce both functions.
Making the pointers themselves constant lets mwcc reuse the expression
load across calls. Check the [table offsets](code_progress.md#portrait-tiles-and-npc-ids)
as well as the instructions. Equal contents can hide a different order.

Compare the complete `.data` section before linking a unit. In
[`game_startup.c`](../src/main/game_startup.c), six separate static
arrays of ten colors each gave a full objdiff match, yet mwcc emitted
rows 4, 3, 2, 1, 0, 5. A single `u16[6][10]` preserves the order of
all 120 bytes and gives the [six expected relocation addends](dsd_fixes.md).

In [text_page.c](../src/main/text_page.c), adding 128 bytes of read-only
masks and palette data also changed the order of same-size writable
stems and path tables. Compare the order of the 25 `.data` symbols
against the delinked object, including the final wide path table.
Reorder equal-size declarations and recheck all 17 data relocations.

### Preserve the tile copier's temporary sizes

In [Display_CopyTileRect](../src/main/display_expand.c), keep the
8-bit path's line length in halfwords as `(width + 2) / 2u`. Multiply
by `sizeof(u16)` at the allocation and clear calls. The compiler emits
the original pair of shifts. Folding the expression into a byte count
with a low-bit mask changes the instructions. The unsigned parity
value lives across rows while the signed cursor first aligns the
destination and then counts the bytes packed into the line. In both
paths compute the last halfword pointer before choosing the offset
into the next tile. The two paths share one call to `Heap_Free`.

### Match the sprite display setup

In [SCRIPT_SPRITE_INIT_DISPLAY](../src/main/script_sprite.c), write the
main and sub display register updates in separate branches. Selecting
a register pointer first lets mwcc prepare the next load target or path
while setting the display bits. The two branches instead share the final
register access and finish it before preparing the next call. When the
two callers share a translation unit, a branching inline becomes a
separate function. Macros keep setup and release in both callers and
specialize the single OBJ bit.

The descriptor argument to the two setup functions is a pointer to a
mutable descriptor. Declaring the target `const` brings the load of the
tile offset forward across the stack stores for `Display_LoadCellResources`.
The original reads that offset immediately before the final argument moves.
The sprite still retains a read-only pointer to the source descriptor for
subsequent offset changes.

In [ScriptSprite_Run](../src/main/script_sprite.c), the explicit high
halfword mask on the playback flags retains two Thumb shifts. Keeping
the palette offset at function scope moves its spill from SP +4 to
SP +0x14 and restores the slots for the saved script pointer and the
two descriptor copies. Both details are needed to match all 1,500 bytes.

In `SetSpriteAttrs`, put the shifted color bit before the masked Y
coordinate in the non-bitmap branch. Reversing these operands lets
mwcc share the final OR with the bitmap branch. The shorter sequence
then needs an extra alignment halfword at the end of `ScriptSprite_DrawObj`.

### Match script brightness

Both [backgrounds](../src/main/script_bg_load.c) and
[sprites](../src/main/script_sprite.c) load the destination palette
pointer before calling `Ntbg_GetPalette`. Save the destination and
the returned source in separate locals before the copy. Passing
the getter directly to `MIi_CpuCopy32` delays the destination load.

In the [shared calculation](../include/script_palette.h), compute
the peak components in red, green, blue order. Interpolate red,
blue, green and narrow the shifted blue field to 16 bits before
combining it with green. Keeping the loop index ahead of the pulse
locals in each caller preserves the register allocation.

### Card panel object attributes

In [the page unit](../src/main/card_info_pages.c), `CardInfo_InitObj`
at 0x0202189c saves r4–r7 and lr, then reserves 12 bytes on the stack.
With the default size optimization the compiler saves r1–r3 too and
uses those slots for temporaries. This removes two instructions from
the function. Scope `#pragma optimize_for_size off` to this routine
and reset it before `CardInfo_SetObjTile`. The indicator immediately
before it must still call both functions. All three are in the same
unit with file IPA.

In `CardInfo_LoadRaceIcon` and its two neighbors, computing the
character address separately in both branches lets mwcc merge the
tail while keeping the result of `Display_GetCharBase` in r0. Selecting
the layer first adds a copy to r2 and four bytes including alignment.
In `CardInfo_DrawInfoSprite` the inline position setter takes both
coordinates as arguments. A single expression using the same two
array fields changes the load order and the literal pool.

[CardInfo_DrawStats](../src/main/card_info_stats.c) also computes
the complete tile address in each branch. Selecting just the layer
duplicates the addition of 0x1820. Keep the final level tile address
in a local before the text call. Inlining it changes which register
holds the stack buffer across formatting. The two race tests compare
against 4 with an inclusive bound. An exclusive bound of 5 changes
both the immediate and the branch condition.

With file IPA the 68-byte statistics strings precede the 156-byte
icon paths when both belong to the same translation unit, in either
declaration order. Objdiff matched the functions and data individually
but the linked addresses were reversed. A separate unit for the
statistics restores both addresses and the ARM9 checksum. This
constrains the build layout. The original source boundary is open.

In [Link_SendAssignment](../src/main/link_assignment.c), the empty
payload begins just past the six-byte header on the stack. With
`&header + 1`, mwcc recomputes the pointer from sp and adds two.
With `(u8 *)&header + sizeof(header)` it reuses the saved address
in r7 and adds six in one instruction, matching all 37 halfwords.

## Build flow (dsd)

`python tools/configure.py eur` writes `build.ninja`, which runs:

```text
dsd rom extract --rom orig/baserom_eur.nds --output-path extract/eur
dsd delink --config-path config/eur/arm9/config.yaml
mwccarm ... (each src/ and libs/ unit)
dsd lcf --config-path config/eur/arm9/config.yaml      -> build/eur/arm9.lcf, objects.txt
mwldarm <flags> -m Entry @build/eur/objects.txt build/eur/arm9.lcf -o build/eur/arm9.o
dsd rom config --elf build/eur/arm9.o --config config/eur/arm9/config.yaml
dsd rom build --config build/eur/build/rom_config.yaml --rom build/eur/yugioh2011_eur_raw.nds
python tools/fix_header_crc.py ... -o build/eur/yugioh2011_eur.nds
python tools/sha1.py build/eur/yugioh2011_eur.nds -c yugioh2011_eur.sha1
dsd check modules --fail ; dsd check symbols --fail ; dsd objdiff
```

`dsd init` was run once (command and the fixes it needed are in [dsd_fixes.md](dsd_fixes.md));
its output in `config/` is committed and edited from then on.

Measured on Windows 11: a clean build (extract to SHA-1) takes about 30 s; a rebuild after a
`config/` change about 12 s.
