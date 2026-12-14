# Contributing

## Repository layout

| Path | Contents | Committed |
| --- | --- | --- |
| `config/eur/arm9/` | `dsd` configuration: `config.yaml`, and per module `delinks.txt`, `symbols.txt`, `relocs.txt` (`itcm/`, `dtcm/`, `overlays/ovNNN/`) | yes |
| `src/` | Game code, one folder per module: `src/main/`, `src/itcm/`, `src/dtcm/`, `src/ov003/`, ... (renamed to `src/ov003_<name>/` once a module's purpose is known) | yes |
| `include/` | Game headers, mirroring `src/` | yes |
| `libs/` | Library code and headers: `libs/twl/` (TwlSDK), `libs/nnsys/` (NitroSystem), `libs/dwc/`, `libs/wifi/`, `libs/msl/` (C/C++ runtime) | yes |
| `tools/` | Build and analysis scripts | yes |
| `docs/` | Documentation | yes |
| `orig/` | Your base ROM (`baserom_eur.nds`) | **no** |
| `extract/` | Output of `dsd rom extract` and `tools/pac.py` | **no** |
| `build/` | Build output | **no** |

## The rules that keep the project correct

1. **The rebuilt ROM is byte-identical.** `ninja sha1` is the proof; nothing replaces it.
2. **Every matched function stays matched.**
3. **`symbols.txt` is the record of every name.** Rename there; never hand-edit
   `config/*/arm9/config.yaml`.
4. **No fake matches.** A unit counts as matched only when honest C/C++ produces the same code
   *and* the same relocations as the original. Not allowed: data directives inside `asm`
   blocks, `__declspec(section)` / `#pragma section` tricks to place data, hard-coded
   addresses where the original has a relocation, `volatile` or `do {} while (0)` used only to
   bend code generation, register pinning. If a function cannot be matched yet, leave it
   delinked (not `complete`) and write down what was tried.
5. **No leaked or proprietary material.** Do not use leaked Nintendo SDK source. SDK code stays
   as delinked objects unless it is decompiled clean-room; SDK headers are written by hand
   from what the binary shows. ROMs, extracted assets and compilers are never committed.
6. **Community findings are leads, not facts.** Several existing write-ups about this game were
   produced with AI assistance. Confirm every address or format against the ROM before relying
   on it, and record how it was confirmed.

## Naming

| Thing | Before it is understood | After |
| --- | --- | --- |
| Function in ARM9 main | `func_02012345` | `Subsystem_VerbNoun` (C) or `Class::Method` (C++) |
| Function in an overlay | `func_ov003_02234567` | same as above |
| Data | `data_02012345`, `data_ov003_02234567` | `sSubsystemThing` (static), `gSubsystemThing` (global) |
| Struct | `UnkStruct_02012345` | `CardProp`, `DuelState`, ... |
| File | `func_ov003_02234567.c` | `card_effect.c`, `duel/chain.cpp`, ... |

Use the original SDK function names (`FS_LoadOverlay`, `OS_Alloc`, ...) for library code once
identified. Card IDs are written in hex with their name in a comment: `0x0D48 /* ... */`.

## Code style

- C for `.c` (built with `-lang=c`), C++ (no exceptions, no RTTI) for `.cpp`. The overlays contain `.sinit` static
  initializer tables, so at least part of the game is C++.
- Format with `clang-format` (`.clang-format` at the root). 4 spaces, LF line endings.
- Fixed-size types from `include/types.h` (`u8`, `s16`, `u32`, `BOOL`, ...).
- Thumb code: start the file with `#pragma thumb on` (the mode is in the function's
  `symbols.txt` line). ARM files need nothing.
- Struct fields carry their offset in a comment (`/* 0x2C */ s32 unk_2C;`); unknown structs are
  `UnkStruct_<address>`, unknown fields `unk_<offset>`.
- English for code, comments, names, commit messages and docs.
- Declare every function, global and struct once. The build runs with `-w off`, so two
  prototypes that disagree compile without a word. What a decompiled file defines is declared
  in that file's header (`pac.h`, `rom_file.h`, `script.h`). A function or global that no
  decompiled file defines yet may be declared in the one source file that uses it; as soon as a
  second file needs it, it moves to `include/functions.h` or `include/variables.h` (data, with
  its struct type).
- Data that is not decompiled yet is declared `extern` with its `symbols.txt` name; string
  literals that live in another unit's data are `extern const char data_XXXXXXXX[];` with the
  text in a comment. dsd sometimes gives a field of a struct its own `data_` symbol (for
  example `data_0211a7a8`, which was `data_0211a79c + 0xC`). Fold it back into the struct with
  `python tools/dsd_fix.py fold-symbol main data_0211a7a8 data_0211a79c` (it deletes the
  symbol and rewrites its relocations as `to:<struct> add:<offset>`), write the field access in
  C (`data_0211a79c.unk_0C[i]`), and record the fold in `docs/dsd_fixes.md` (fix 6).

## Data owned by a unit

A unit that defines data must also claim its range in `delinks.txt` (`.data`, `.rodata`,
`.bss`), with exactly the size the compiled object has. A function-local `static` is the
common case. Two pool entries for the same address, one used for loads and stores and one for
the address itself, are the sign of one: CodeWarrior refers to the variable once by name and
once through its section. Its name in the object is mangled (`_ZZ13func_02018108iE4path` for
`path` in `func_02018108`); rename the symbol in `symbols.txt` to that name and mark it
`local`, or `dsd check symbols` fails. See `src/main/func_020180d0.c`. When several functions
share the variable, it is the static local of a `static inline` getter (`src/main/func_02026720.c`).

The initializers of local arrays (`u16 colors[4] = {...};`) are anonymous `.rodata` objects
named `@NNN`. They keep that name in `symbols.txt`, marked `local`. The number shifts when a
header the file includes gains declarations; `ninja check` then prints the new one ("Possible
name: @NNN"). The compiler sorts a file's `.rodata` by size (`-ipa file`, see
[docs/toolchain.md](docs/toolchain.md)).

## Matching workflow

1. Pick an unmatched function from `config/eur/arm9/**/symbols.txt` and read its assembly
   (`dsd dis`, the objdiff GUI, or Ghidra synced with dsd-ghidra).
2. Write the C/C++ in `src/<module>/`. `python tools/mwcc_scan.py <file> <function>` compiles
   it and compares it with the ROM without touching the build, which is the quickest loop.
   Then give it its own unit in that module's `delinks.txt`:

   ```text
   src/ov003/func_ov003_02234567.c:
       .text start:0x02234567 end:0x022345a0
   ```

3. `python tools/configure.py eur`, then `ninja` and `ninja objdiff`. Iterate until objdiff
   shows 100% for the unit, then add `complete` to its `delinks.txt` entry.
4. Rename the symbol in `symbols.txt` and in the source.
5. `ninja sha1` and `ninja check` must pass before the change is considered done.
