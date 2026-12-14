# References

Checked 2026-12-13.

## Toolchain

| Project | Use |
| --- | --- |
| [AetiasHax/ds-decomp](https://github.com/AetiasHax/ds-decomp) | `dsd`: ROM extract/build, delinking, LCF generation, objdiff config. Docs in `docs/delinks.md`, `docs/symbols.md`, `docs/relocs.md` |
| [AetiasHax/ds-rom](https://github.com/AetiasHax/ds-rom) | ROM library used by `dsd` |
| [AetiasHax/dsd-ghidra](https://github.com/AetiasHax/dsd-ghidra) | Ghidra 11.2.1 loader + *Sync DSD* script |
| [encounter/objdiff](https://github.com/encounter/objdiff) | Per-function diffing |
| [decompme/decomp.me](https://github.com/decompme/decomp.me) | Online scratches, platform `nds_arm9` |
| [decompme/compilers](https://github.com/decompme/compilers) | `mwccarm.zip` |
| [decompals/wibo](https://github.com/decompals/wibo) | Runs the Win32 compilers on Linux |
| [mid-kid/metroskrew](https://github.com/mid-kid/metroskrew) | Relinked native mwcc (used by pret) |
| [pedro-javierf/NTRGhidra](https://github.com/pedro-javierf/NTRGhidra) | Alternative Ghidra loader (Ghidra 12.0.4) with an overlay manager |
| [melonDS](https://github.com/melonDS-emu/melonDS) | Emulator with a GDB stub |

## Decompilations to learn from

| Project | Why it matters |
| --- | --- |
| [cntrl-alt-lenny/gx-spirit-caller](https://github.com/cntrl-alt-lenny/gx-spirit-caller) | Yu-Gi-Oh! GX Spirit Caller (Konami, DS). dsd-based, three regions round-trip. Fake-match lint, reference check, compiler-quirks notes. MIT |
| [zeldaret/st](https://github.com/zeldaret/st) | dsd-based, uses CodeWarrior `dsi/1.2p1`; layout we follow |
| [zeldaret/ph](https://github.com/zeldaret/ph) | dsd reference project by the dsd author; `tools/configure.py`, `tools/download_tool.py` |
| [pret/pokeplatinum](https://github.com/pret/pokeplatinum) | Complete DS decomp (meson); naming and style reference |
| [fuddlesworth/pokebw2](https://github.com/fuddlesworth/pokebw2) | dsd-based, TWL-era, rebuilds the SDK from source with per-library compilers |
| [angelof-exe/ygo-tf-5-decomp](https://github.com/angelof-exe/ygo-tf-5-decomp) | Tag Force 5 (PSP), early-stage matching decomp |

Projects that **do not accept AI-generated contributions**: pret (all repositories), and
[nitro-decomp/nitro](https://github.com/nitro-decomp/nitro) (clean-room NitroSDK decomp, CC0).
Read them, never submit to them from this project's AI-assisted work.

## Yu-Gi-Oh! World Championship research

| Source | Contents | Caveat |
| --- | --- | --- |
| [VoloOTN/over-the-nexus-enhanced](https://github.com/VoloOTN/over-the-nexus-enhanced) | `BYYP` engine notes: overlay 3 effect engine, cid-keyed effect tables, card count at `[0x0209D474]`, cid lookup at `0x02029E1C`, formats | AI-assisted; verify every address |
| [raulgniubo/wc2009-hd](https://github.com/raulgniubo/wc2009-hd) | WC2009 `.pac` and card format notes | Different game in the series |
| [Haxerus/InfernityRandomizer](https://github.com/Haxerus/InfernityRandomizer) | `card_pack.bin`, ban list format | |
| [BlueKitkallos/CardWorkshop](https://github.com/BlueKitkallos/CardWorkshop) | Pack, deck, CPU and ban list editor (EU) | |
| [kathanaddaeus/YgoNdsRandomizer](https://github.com/kathanaddaeus/YgoNdsRandomizer) | Randomizer for WC2009–2011 | |
| [johnson-cooper/YGO-NEXUS-REVIVAL](https://github.com/johnson-cooper/YGO-NEXUS-REVIVAL) | Pack name tables | |
| [pixeltris/Lotd](https://github.com/pixeltris/Lotd) | Legacy of the Duelist formats (same family, different bit layout) | |
| [xan1242/TFCardEdit](https://github.com/xan1242/TFCardEdit), [eireetm/ygotfToolkit](https://github.com/eireetm/ygotfToolkit) | Tag Force card tools; effect handler binding | PSP games |

## No-Intro (via the libretro mirror of the dat, version 2026.11.14)

| Region | Serial | CRC32 | SHA-1 |
| --- | --- | --- | --- |
| Europe | BYYP | `F65389CF` | `7617788D197FFD45D2AB2BB6DEADBF0F9874E2FA` |
| USA | BYYE | `96DCB322` | `82393654B262B279386499AF2906E733B0150553` |
| Japan | BYYJ | `E2FEBCB7` | `16D077E4A2D48BFAC748530555B7EAD06C85D221` |
| Korea | BYYK | `C7E3117B` | `3CAC56B2156031CC9AAA6CFDBE62AF2F05B4D215` |
