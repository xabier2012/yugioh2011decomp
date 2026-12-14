# Roadmap

## Phase 0 — Groundwork (done)

- Base ROM identified (`BYYP`) and verified against No-Intro.
- SDK fingerprints read (TwlSDK 5.4.30002, DWC 5.3, WiFi 3.3).
- Overlay load tree mapped ([rom.md](rom.md)).
- `.pac` format decoded and `tools/pac.py` written.

## Phase 1 — Round-trip build (done)

Goal: `ninja sha1` passes with every module still delinked from the original (no C yet).

1. Install Ninja and the Python requirements.
2. `tools/download_tool.py` and `tools/configure.py` (modelled on zeldaret/ph and
   gx-spirit-caller): pinned `dsd`, `objdiff-cli`, `mwccarm.zip`, `wibo`.
3. `dsd rom extract` and `dsd init`; commit `config/eur/`.
4. Fix whatever `dsd init` gets wrong until `dsd check modules` and the SHA-1 pass.
5. Generate `objdiff.json` and a progress report.

Result: `ninja` passes (dsd checks and SHA-1). Fixes are listed in [dsd_fixes.md](dsd_fixes.md).

## Phase 2 — Identify compilers and libraries (in progress)

1. Find which compiler version builds the game code, and which builds each SDK library.
   Game code: done, `dsi/1.x` at `-O4,s` ([toolchain.md](toolchain.md)); 105 functions (ARM9
   main and overlay 1) are built from C. Still open: which `dsi/1.x` release, and the
   libraries.
2. Set up Ghidra 11.2.1 + dsd-ghidra and sync it with `config/`. Done (the workspace drives
   it without the GUI).
3. Label SDK functions: `dsd sig` signatures, the two bundled FS signatures, and manual work
   guided by NitroSDK names. Started: six `OS_`/`MI_`/`CARD` functions
   ([arm9_main.md](arm9_main.md)).
4. Split ARM9 main into translation units (`delinks.txt`): SDK, MSL runtime, game. The game
   code ends at 0x020310e4 ([arm9_main.md](arm9_main.md)); the library ranges are still rough.

## Phase 3 — Decompile the core

1. `include/global.h` and SDK headers written by hand (`include/types.h` exists).
2. Card data access (`card_prop`, cid lookup) and the `.pac` loader in ARM9 main.
3. Overlay 3 (reported to be the card effect engine, cid-keyed handler tables): dispatch,
   effect context, chain.
4. Name and document as we go; every claim in `docs/` cites how it was checked.

## Phase 4 — Shiftable build and modding

1. Make the build link-time relocatable: no hard-coded addresses left in the matched parts, so
   code and data can grow.
2. A `.pac` writer and card table editors in `tools/`.
3. First mods: new card data with existing effects, then new effects in C.
