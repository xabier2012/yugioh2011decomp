# ARM9 code progress by ownership

Run the following from the repository root after configuring BYYP.

```sh
ninja code-progress
python tools/code_progress.py --modules
python tools/code_progress.py --transitions
```

The Ninja target refreshes the objdiff report. The second command reads
that report and lists main, ITCM, DTCM and all 50 overlays, including
modules with no reported code. The [tool](../tools/code_progress.py)
joins each entry to its symbol **by module and name**. Different
overlays can occupy the same address. An object's function offsets
alone cannot identify the original module or its owner.

## Reading the counts

* **Entries** and **Bytes** reproduce objdiff's totals, including inferred
  sizes. **Unknown sizes** counts symbols still marked `unknown` in dsd.
* **Matched** counts individual functions at 100% in objdiff, including
  functions in unfinished units. **Linked** counts functions and bytes
  in units marked `complete`. Verify the resulting link with `ninja sha1 check`.
* **Metadata** isolates `BuildInfo` at 0x02000B88. The main symbol list
  marks it as data. Objdiff counts one 212-byte entry in the code totals.
* **Unclassified** keeps unresolved ownership visible. Its three matches
  are in overlay 1. Compiling a function alone does not establish who
  wrote the surrounding code.

The summary checks per-unit and overall function and byte counts
against the report. Missing, duplicate or ambiguous functions and
entries crossing a classification boundary stop the calculation.
The classified game percentage measures **only the mapped subset**.
It can decrease as new game regions enter the denominator. The remaining
overlays account for most of the unclassified bytes. There is no
whole-game percentage yet.

## Current map

Addresses below use an exclusive end. The main ranges follow the
[call graph and region map](arm9_main.md#game-code-and-libraries).
These are working boundaries, subject to revision as units are identified.

| Module | Range | Group | Evidence |
| --- | --- | --- | --- |
| Main | 0x02000C5C–0x02007D24, 0x020096B8–0x02009CC4, 0x0200CA40–0x020310E4 | Game | Game entry point, file paths, callers and matched units. Excludes the ARM cartridge block and the approximate ad-hoc wireless range. |
| Main | 0x020310E4–0x0209B288 | Library | Change of instruction mode and calling pattern, SDK and runtime functions. Internal library boundaries remain open. |
| Overlay 16 | 0x02151B00–0x02151B20 | Game | The [transition entry point](../src/ov016/transition.c) passes game-specific overlay IDs and an overlay 31 callback to main. |

Outside the ranges and direct callers below, functions default to unclassified. DTCM and overlays
9, 12, 22, 24, 26, 27, 48 and 49 have no reported functions.
See the [overlay table](rom.md#arm9-overlays) for the distinction between
empty overlays and data-only overlay 49.

## Transition callers

`--transitions` lists each caller's module, address, byte count, symbol
and call sites. The tool scans word-aligned ARM BLX instructions in all
50 extracted overlays for calls to the game-specific transition entry.
It requires the same sites in the relocation tables and a unique ARM
function of known size at each site. A function with several calls counts
once. The 95 sites cover 43 functions in 23 overlays and 20,284 bytes,
including the 32 bytes already identified in overlay 16. This evidence
does not classify adjacent functions or indirect calls.

The loader at 0x0201671C indexes 50 eight-byte records at 0x020A9CF8.
The first word gives the ROM overlay ID. Request indices 0, 1, 2, 3,
4, 5, 7, 21 and 22 map to 2, 0, 3, 4, 5, 7, 1, 22 and 21 respectively.
The others map to themselves. A second index of -1 skips the second load.
For example, the request at 0x02015E0A passes 7 and 42, selecting
overlays 1 and 42. The callback at 0x02015E3C points into overlay 42.

## Overlay 16 transition

The entire text section is one ARM function, `Overlay16_RequestOverlay31`.
Its call relocation at +0x10 targets `Overlay_RequestTransition`
(Thumb, 0x02016CF4). The absolute word at +0x1C points to
`Overlay31_RunThreeStages` (ARM, 0x0217D094). Both relocation types,
offsets and targets agree in the original and compiled objects.

Main stores indices 31 and 28 at 0x020B9970 and +4, sets the pending flag at
+0x20, saves the previous first index at 0x020B9928 and stores the callback
at +0x24. [Overlay_ApplyTransition](../src/main/overlay.c) at 0x02016D14
checks the flag, frees heap groups 0 through 2, clears the VBlank callback,
calls the loader at 0x02016748 and installs a non-null callback before
clearing the request. The callback dispatches stages
0, 1 and 2, advances on a return value of one and queues another
transition after stage 2. The screen that triggers this path is open.

Unicorn checks on the matching, mod and eleven shifted links covered three
previous indices, consumption of the request, an idle second call and
all 50 index lookups. The [transition test](shift.md#follow-the-transition-from-overlay-2-to-16)
replays the path from the terminal stage in overlay 2 through the
installation of `Overlay31_RunThreeStages` on all thirteen links.
The tests intercepted heap, interrupt, cache and physical overlay
operations. Actual loading and screen output remain open.
