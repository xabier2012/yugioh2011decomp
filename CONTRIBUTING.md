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

The goal is code that reads like the game's source and not like a disassembly: someone who opens
a file should be able to follow it without the ROM at hand.

**Name by default.** When a file is decompiled, everything in it that is understood gets a real
name before the work is closed. An address-based name (`func_`, `data_`, `UnkStruct_`, `unk_`)
means "nobody knows yet what this is"; it never means "nobody got round to naming it".

| Thing | Name | While it is not understood |
| --- | --- | --- |
| Function | `Subsystem_VerbNoun` (`Card_GetCid`, `ScriptCamera_Reset`); `Class::Method` in C++ | `func_02012345`, `func_ov003_02234567` |
| Data of one source file | `sSubsystemThing` (`sCardDb`, `sScriptState`) | `data_02012345`, `data_ov003_02234567` |
| Data shared by several files | `gSubsystemThing` (`gDuelSetup`) | the same |
| Struct, union, function type | `PascalCase` (`CardProp`, `ScriptCamera`) | `UnkStruct_02012345` |
| Field, parameter, local variable | `camelCase` (`mainCount`, `idleFrames`) | `unk_2C` (the offset), `arg0` |
| Constant, enum value, macro | `UPPER_SNAKE_CASE`, subsystem first (`SCRIPT_CMD_JUMP`, `CID_FIRST`) | the number |
| File | `snake_case.c`, after what it holds (`deck_list.c`, `script_camera_run.c`) | `func_02012345.c`, after its first function |

- **One prefix per subsystem**, shared by its functions, types, constants and files: `Pac_`,
  `Card_` / `CardCache_`, `Script_` / `ScriptCamera_` / `SCRIPT_CAMERA_CMD_`. A file that was
  split in several units because of a function that does not match yet still counts as one
  source file, so its data keeps the `s` prefix.
- **Usual verbs:** `Init` / `Exit`, `Create` / `Delete`, `Load` / `Free`, `Get` / `Set`,
  `Is` / `Has` for a function that returns a `BOOL`, `Update` and `Draw` for what runs once a
  frame.
- **A name says what the code does, and the code shows that.** What it is *for* is often still a
  guess: that goes in a comment, not in the name. When only part is understood, name that part
  and leave the rest visible (`DuelSetup_InitMode7`, `INTERNAL_ID_FLAG_14`,
  `SCRIPT_OBJECT_TYPE5`). A name that is likely but not proven is listed as such in the
  document of its module (`docs/arm9_main.md`).
- **No magic numbers that are understood.** Opcodes, modes, states, flag bits and table sizes get
  an `enum` or a `#define` next to the struct or the function that gives them their meaning
  (`include/script.h`). A number stays when nobody knows what it stands for (a text id, an
  event flag).
- **Comments** say what a function does when its name does not, and anything surprising about
  how. They never point to files outside the repository.
- **Renaming** goes through `tools/rename_symbol.py`, which changes `symbols.txt` (the record of
  every name), the sources, the headers and the docs at once, and moves files together with
  their `delinks.txt` entry:

  ```sh
  python tools/rename_symbol.py -n func_02029e9c Card_GetCid       # -n: only show what would change
  python tools/rename_symbol.py src/main/func_020180d0.c src/main/deck_list.c
  python tools/rename_symbol.py --map renames.txt                  # many at once, one "OLD NEW" per line
  ```

  A wrong name is cheap to fix this way, so do not hold a good name back; what must not happen
  is two names for the same thing.
- Renames, constants and comments do not change the compiled code. Changing the *type* of a
  variable or a field to an `enum`, turning a macro into an inline function or reordering
  declarations can: rebuild after each of those.

Library code keeps the original SDK function names (`FS_LoadOverlay`, `OS_Alloc`, ...) once it is
identified. Card IDs are written in hex with their name in a comment: `0x0D48 /* ... */`.

## Code style

- C for `.c` (built with `-lang=c`), C++ (no exceptions, no RTTI) for `.cpp`. The overlays contain `.sinit` static
  initializer tables, so at least part of the game is C++.
- Format with `clang-format` (`.clang-format` at the root). 4 spaces, LF line endings.
- Fixed-size types from `include/types.h` (`u8`, `s16`, `u32`, `BOOL`, ...).
- Thumb code: start the file with `#pragma thumb on` (the mode is in the function's
  `symbols.txt` line). ARM files need nothing.
- Struct fields carry their offset in a comment (`/* 0x2C */ s32 idleFrames;`), whether they have
  a name or not (`/* 0x30 */ s32 unk_30;`).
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
  example `data_0211a7a8`, which was `sScriptSystem + 0xC`). Fold it back into the struct with
  `python tools/dsd_fix.py fold-symbol main data_0211a7a8 sScriptSystem` (it deletes the
  symbol and rewrites its relocations as `to:<struct> add:<offset>`), write the field access in
  C (`sScriptSystem.unk_0C[i]`), and record the fold in `docs/dsd_fixes.md` (fix 6). `fold-symbol`
  is given the struct's current name, so rename the struct first.

## Data owned by a unit

A unit that defines data must also claim its range in `delinks.txt` (`.data`, `.rodata`,
`.bss`), with exactly the size the compiled object has. A function-local `static` is the
common case. Two pool entries for the same address, one used for loads and stores and one for
the address itself, are the sign of one: CodeWarrior refers to the variable once by name and
once through its section. Its name in the object is mangled (`_ZZ20DeckList_GetFilePathiE4path` for
`path` in `DeckList_GetFilePath`); rename the symbol in `symbols.txt` to that name and mark it
`local`, or `dsd check symbols` fails. See `src/main/deck_list.c`. When several functions
share the variable, it is the static local of a `static inline` getter (`src/main/script_lights.c`).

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
   `--show` prints the two listings aligned, `--variants` scores several attempts kept in one
   file, and `--asm` prints what a small test file compiles to (see `docs/toolchain.md`).
   Then give it its own unit in that module's `delinks.txt`:

   ```text
   src/ov003/func_ov003_02234567.c:
       .text start:0x02234567 end:0x022345a0
   ```

3. `python tools/configure.py eur`, then `ninja` and `ninja objdiff`. Iterate until objdiff
   shows 100% for the unit, then add `complete` to its `delinks.txt` entry.
4. Name what the file made clear: its functions, data, types, fields and constants, and the
   file itself (see [Naming](#naming); `python tools/rename_symbol.py`). Functions it calls
   that are still `func_` and that its code explains get their name now too.
5. `ninja sha1` and `ninja check` must pass before the change is considered done.
