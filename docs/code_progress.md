# ARM9 code progress by ownership

Run the following from the repository root after configuring BYYP.

```sh
ninja code-progress
python tools/code_progress.py --modules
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

All other function ranges default to unclassified. DTCM and overlays
9, 12, 22, 24, 26, 27, 48 and 49 have no reported functions.
See the [overlay table](rom.md#arm9-overlays) for the distinction between
empty overlays and data-only overlay 49.

## Overlay 16 transition

The entire text section is one ARM function, `Overlay16_RequestOverlay31`.
Its call relocation at +0x10 targets `Overlay_RequestTransition`
(Thumb, 0x02016CF4). The absolute word at +0x1C points to
`Overlay31_RunThreeStages` (ARM, 0x0217D094). Both relocation types,
offsets and targets agree in the original and compiled objects.

Main stores IDs 31 and 28 at 0x020B9970 and +4, sets the pending flag at
+0x20, saves the previous first ID at 0x020B9928 and stores the callback
at +0x24. The consumer at 0x02016D14 checks the flag and calls
0x02016748, which processes both IDs. The callback dispatches stages
0, 1 and 2, advances on a return value of one and queues another
transition after stage 2. The screen that triggers this path is open.

In Unicorn, the linked entry point returned zero and produced the
expected state for three previous IDs in the matching, mod, shift,
shift-ov003 and shift-ov005 links. In the combined shift fixture the
entry moved to 0x02151B80 and the callback to 0x0217D154. This test
stopped on return to the caller. It did not load the requested overlays,
run the callback or exercise the transition in melonDS.
