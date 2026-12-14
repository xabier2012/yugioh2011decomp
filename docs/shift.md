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

```sh
ninja shift
python -m pytest -q tools/test_shift.py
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

## Runtime checks and limits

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
The addresses shared by overlays 47 and 49 still require investigation. An
unrecorded pointer outside the independently checked sites can survive the
static test. Monitor available RAM and branch ranges as code grows.
