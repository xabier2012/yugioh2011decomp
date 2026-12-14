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

`2.0/*` differs in `func_020181f8`, `func_02018e6c`, `func_02018edc`, `func_0201d974`,
`func_02022e98` and `func_02024778` (register allocation and scheduling); `1.2/*` uses another
prologue and epilogue.

- **Optimization `-O4,s`** (size). With `-O4,p` the loop of `func_0201d974` is laid out
  differently, and `func_02018edc` and `func_020181f8` stop matching. `-O2,s`, `-O3,s` and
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
python tools/mwcc_scan.py src/main/func_0201d974.c func_0201d974            # every version
python tools/mwcc_scan.py f.c func_0201d974 --compilers dsi/1.2p1 --flags "-O4,p"
python tools/mwcc_scan.py f.c func_0201d974 --show dsi/1.2p1                  # side by side
```

## Flags

```text
mwccarm: -O4,s -enum int -char signed -str noreuse -proc arm946e -gccext,on -fp soft
         -inline noauto -Cpp_exceptions off -RTTI off -interworking -w off -sym on -gccinc
         -nolink -msgstyle gcc  (+ -lang=c or -lang=c++)
mwldarm: -proc arm946e -nodead -nostdlib -interworking -map closure,unused -msgstyle gcc
         (final link adds -m Entry)
```

Only the compiler version and `-O4,s` have been checked against the game. The other compiler
flags come from zeldaret/ph and nothing has contradicted them yet; most (`-enum int`,
`-char signed`, `-str noreuse`, `-inline`) only show up in functions that depend on them. The
linker uses `-nodead` instead of ph's `-dead`: with dead-stripping, unreferenced delinked code
disappears and the SHA-1 fails (see [dsd_fixes.md](dsd_fixes.md)).

pret/pokeplatinum (CodeWarrior 2.0/sp2p2) additionally uses `-ipa file -inline on,noauto
-enum int -lang c99` for C game code and `-thumb` for most game files.

### Inlining (verified with dsi/1.2p1 and the flags above)

- Small functions defined earlier in the same file are inlined into their callers even
  without `inline` and with `-inline noauto`. `void *Pac_AllocBlock(void) { return blocks +
  Pac_TakeBlock() * 0x200; }` disappeared into its caller; written with a local
  (`u8 index = Pac_TakeBlock(); return blocks + index * 0x200;`) it stays a call, as in the ROM,
  and still matches on its own.
- A function that contains a loop is never inlined at `-O4,s`: not with `inline` or
  `static inline`, not with any `-inline` mode (`on`, `auto`, `smart`, `all`, `deferred`,
  `level=N`), not in C++, not with the loop written with `goto`. At `-O4,p` it is. The game
  has code that looks like an inlined search loop (`Pac_GetIndex` searches the index cache
  twice, once for a hash and once for a free slot), so how that was produced is still open.
- `-inline deferred` emits a file's functions in reverse order.
- With `-inline off` (or `none`), 85 of the 86 functions matched at the time still matched;
  `func_0201d974` changed its loop shape (test at the top instead of a jump to the test). The
  project keeps `noauto`.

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
