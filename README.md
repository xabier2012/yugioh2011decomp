<h1 align="center">Yu-Gi-Oh! 5D's World Championship 2011: Over the Nexus Decomp</h1>

<p align="center">
  <img src="https://img.shields.io/badge/ninja%20sha1-PASS-brightgreen" alt="ninja sha1 passes for the European ROM">
  <img src="https://img.shields.io/badge/region-EUR%20%C2%B7%20BYYP-blue" alt="Region: Europe, game code BYYP">
  <img src="https://img.shields.io/badge/platform-Nintendo%20DS-lightgrey" alt="Platform: Nintendo DS">
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License">
</p>

<p align="center">
  A work-in-progress matching decompilation of <em>Yu-Gi-Oh! 5D's World Championship 2011:
  Over the Nexus</em> for the Nintendo DS (Europe, <code>BYYP</code>): C/C++ source that
  rebuilds a byte-identical ROM. Built with
  <a href="https://github.com/AetiasHax/ds-decomp"><code>dsd</code></a>, the
  <code>mwccarm</code>/<code>mwldarm</code> toolchain and
  <a href="https://github.com/encounter/objdiff"><code>objdiff</code></a>.
</p>

## Progress

Two metrics, because they differ a lot:

| Metric | Now |
| --- | --- |
| **Byte-matched.** The ROM rebuilt from this tree; code that is not decompiled yet is linked from objects that `dsd` cuts out of your own ROM | The whole ROM: `ninja sha1` passes |
| **Decompiled to C.** Code compiled from `src/` and linked into that ROM | 163 of 16,867 functions; 20,464 of 3,752,312 bytes of code (0.55 %) |

The second row is the work ahead. It counts every function in the ROM, and many of them
belong to libraries (the Nintendo SDK and the middleware linked with it), which this project
names but leaves as delinked objects.

In C so far: reading files from the cartridge, part of the `.pac` archive cache, deck files and
deck slots, and the game's small script interpreter with its load queue, cameras, lights and
3D objects ([docs/arm9_main.md](docs/arm9_main.md)). The long-term goal is a *shiftable* build
that can be modified freely (new cards, new systems); the phases are in
[docs/roadmap.md](docs/roadmap.md).

## Build

```sh
python tools/configure.py eur     # verifies orig/baserom_eur.nds, writes build.ninja
ninja sha1                        # round-trip build, then compares the SHA-1 of the ROM
```

You supply your own clean dump. This repository never ships ROMs, assets extracted from the
game, or the proprietary compilers. Setup for Windows and Linux is in
**[INSTALL.md](INSTALL.md)**; the layout, the naming and the rules for matching are in
**[CONTRIBUTING.md](CONTRIBUTING.md)**.

## How matching works

1. Pick an unmatched function of the game's own code (the ranges are in
   [docs/arm9_main.md](docs/arm9_main.md)) and read its assembly with `ninja dis` or Ghidra.
2. Write C in `src/`. `python tools/mwcc_scan.py <file> <function>` compiles it and compares it
   with the ROM; iterate until it matches, then give it a unit in `delinks.txt`.
3. Rename the symbol in `symbols.txt` once you know what it does.

`ninja sha1` is the test that matters: if the rebuilt ROM hashes equal to the base ROM, every
byte is accounted for. Shortcuts that only make the bytes come out right (data in `asm` blocks,
hard-coded addresses, forced sections) are not accepted; a function that does not match yet
stays delinked.

## Documentation

| Document | Contents |
| --- | --- |
| [INSTALL.md](INSTALL.md) | Prerequisites and setup on Windows / Linux |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Layout, naming, code style, matching rules |
| [docs/rom.md](docs/rom.md) | Facts about the target ROM: modules, overlays, file system |
| [docs/toolchain.md](docs/toolchain.md) | Compilers, SDK versions, flags, tool versions |
| [docs/arm9_main.md](docs/arm9_main.md) | What is where in ARM9 main: game code and libraries |
| [docs/dsd_fixes.md](docs/dsd_fixes.md) | Manual corrections to the `dsd` analysis in `config/` |
| [docs/formats/](docs/formats/) | Data file formats |
| [docs/roadmap.md](docs/roadmap.md) | Phases of the project |
| [docs/references.md](docs/references.md) | Related projects and community research |

## Contributing

Small, careful pull requests are welcome: one matched function, a better symbol name with the
evidence for it, a format note checked against the ROM, or a tooling fix. Open an issue first
for structural changes. Start with [CONTRIBUTING.md](CONTRIBUTING.md).

This project is developed with AI assistance (Claude Code); a function only counts when the
build proves it. Code from here must not be submitted to projects that do not accept
AI-assisted contributions (see [docs/references.md](docs/references.md)).

## Credits

- [ds-decomp](https://github.com/AetiasHax/ds-decomp), the `dsd` toolchain ·
  [objdiff](https://github.com/encounter/objdiff), per-function diffing ·
  [wibo](https://github.com/decompals/wibo), runs the compilers on Linux
- [zeldaret/ph](https://github.com/zeldaret/ph) and [zeldaret/st](https://github.com/zeldaret/st),
  build scripts and layout ·
  [gx-spirit-caller](https://github.com/cntrl-alt-lenny/gx-spirit-caller), the closest sibling
  project · [pret/pokeplatinum](https://github.com/pret/pokeplatinum), naming and style
- The Yu-Gi-Oh! modding community for earlier research on the data formats
  ([docs/references.md](docs/references.md))
- Konami for the game. Yu-Gi-Oh! is a trademark of Konami; this project is not affiliated with
  or endorsed by Konami or Nintendo. For educational and research purposes.

Licensed under [MIT](LICENSE). The license covers what this project wrote; the game itself
belongs to its owners. `tools/ninja_syntax.py` keeps its own Apache 2.0 notice.
