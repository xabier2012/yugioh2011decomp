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

Run [`ninja check-progress`](docs/code_progress.md#reading-the-counts) to
compare the code and archive totals below with the local build.

| Metric | Now |
| --- | --- |
| **Rebuilt ROM** | `ninja sha1` passes. The linker uses objects from the original ROM for unfinished units. |
| **Matching C functions** | 1,084 of 21,859 functions (4.96 %) cover 140,392 of 4,516,736 code bytes (3.11 %) |
| **Linked from C** | 1,056 functions in 84 complete units cover 132,194 code bytes (2.93 %). ITCM includes [all seven FW blitters](docs/formats/fw_font.md#itcm-glyph-drawing). Main includes [the game formatter and its output helpers](docs/arm9_main.md#formatted-output), [the multilingual text renderer](docs/arm9_main.md#text-layout-and-wrapping), [measurement and timed drawing](docs/arm9_main.md#text-measurements-and-line-breaks), [text drawing passes and FW glyph callbacks](docs/arm9_main.md#text-drawing-passes), [LCFont readers and tile drawing](docs/formats/lcfont.md#drawing-into-tiles), [FW glyph lookup and caches](docs/formats/fw_font.md#file-backed-glyphs), [FW glyph copies](docs/formats/fw_font.md#glyph-copy-and-palette-indices), [Korean punctuation and spacing](docs/formats/lcfont.md#korean-shifts-and-advances), [font sheet loaders](docs/arm9_main.md#font-sheet-loaders), [text pages and palette generation](docs/arm9_main.md#text-page-helpers), the [sorted array search](docs/code_progress.md#sorted-array-search), [sprite buffers](docs/code_progress.md#sprite-buffers), [touch input](docs/code_progress.md#touch-input), [main loop](docs/shift.md#main-loop), [frame queues](docs/shift.md#frame-queue-processing), [startup and interrupts](docs/code_progress.md#interrupt-setup-and-duel-records), [heap management](docs/code_progress.md#heap-routing-and-cleanup), [overlay heap setup and loading](docs/code_progress.md#overlay-loading), [duel model overlays](docs/code_progress.md#duel-model-overlays), [sound timer](docs/code_progress.md#sound-initialization-and-timer), [deferred requests](docs/code_progress.md#overlay-16-transition), [localized file loading](docs/code_progress.md#localized-file-loading), [little-endian readers](docs/code_progress.md#little-endian-readers), [story duel setup](docs/code_progress.md#story-duel-setup), [post-duel modes and deck pairs](docs/code_progress.md#post-duel-modes-and-deck-pairs), [profile weights and opponent status reads](docs/code_progress.md#duel-profile-weights-and-status-reads), [portrait orientation](docs/code_progress.md#portrait-orientation), [face, hair and NPC portrait selection](docs/code_progress.md#portrait-tiles-and-npc-ids), [player and opponent records](docs/code_progress.md#duelist-records), [player deck selection](docs/code_progress.md#player-slots), [partner and opponent slots](docs/code_progress.md#partner-and-opponent-slots), [duelist transfers](docs/code_progress.md#duelist-transfers), [story modes 8 and 9](docs/code_progress.md#story-modes-8-and-9), [link duel setup](docs/code_progress.md#link-duel-setup), [duel round progression](docs/code_progress.md#duel-round-progression), [starter decks and display names](docs/code_progress.md#starter-decks-and-display-names), [duelist colors](docs/code_progress.md#duelist-colors), [deck participants and opponent status](docs/code_progress.md#deck-participants-and-opponent-status), [link duel messages](docs/code_progress.md#link-duel-messages), [mode 5 target cards](docs/code_progress.md#mode-5-target-cards), [deck limits](docs/code_progress.md#deck-limits), [save variables](docs/code_progress.md#save-variables), [display targets](docs/code_progress.md#display-targets), [NTBG block lookup](docs/code_progress.md#ntbg-block-lookup), [palette and screen transfers](docs/code_progress.md#palette-and-screen-transfers), [background and object loading](docs/code_progress.md#ntbg-graphics-loading), [texture loading](docs/code_progress.md#nttx-texture-loading), [tile expansion](docs/code_progress.md#ntbg-tile-expansion), [tile copies and cell rendering](docs/code_progress.md#tile-copies-and-cell-animation), [cell resources and palette uploads](docs/code_progress.md#cell-resources-and-palette-uploads), [save and Wi-Fi notices](docs/code_progress.md#save-and-wi-fi-notices), [script backgrounds and brightness](docs/code_progress.md#script-backgrounds), and [script sprites, animated cells and OBJ drawing](docs/code_progress.md#script-sprites). [Card panel setup, animations, background controls and link icons](docs/arm9_main.md#card-information-panel) also link from C, along with [name rendering, furigana and page indicators](docs/arm9_main.md#card-names-and-page-indicators), [icon loaders](docs/arm9_main.md#card-panel-icons) and [statistics, timers and marker searches](docs/arm9_main.md#card-panel-statistics). Overlay 0 includes ten [display functions](docs/code_progress.md#overlay-0-display-effects) and two [Flash file callbacks](docs/code_progress.md#overlay-0-flash-file-callbacks). All six functions in [overlay 2](docs/code_progress.md#overlay-2-startup-logos) link from C. Overlay 3 includes [hand scrolling, edits and arrows](docs/code_progress.md#overlay-3-hand-records) and the [EvalPlayer reader](docs/code_progress.md#overlay-3-profile-adjustments). |
| **Code ownership** | [`ninja code-progress`](docs/code_progress.md) separates 514,192 bytes of mapped game code from libraries, metadata and 3,570,096 unclassified bytes. The [64-bit arithmetic checks](docs/arm9_main.md#64-bit-integer-arithmetic) cover five runtime entries and trace decimal formatting. The [formatter checks](docs/arm9_main.md#formatter-arguments) follow argument reads through all three wrappers and [all ten conversion table entries](docs/arm9_main.md#formatter-dispatch). Replay [clock expiry](docs/shift.md#overall-duel-clock-expiry), the [opening draw](docs/shift.md#opening-draw-and-clock-request) and the [timeout and extra duel screens](docs/shift.md#duel-timeout-notices) in overlay 3. Two isolated instances [exchange notices, handle early replies and resume the turn](docs/shift.md#linked-duel-notices). The [duel exit check](docs/shift.md#duel-exit-after-a-player-count-change) follows a change in player count through [cleanup, replay saves, space management and card, GAME and font loading on return](docs/shift.md#duel-cleanup-and-return-to-setup). The [replay list checks](docs/shift.md#replay-list-in-overlay-46) cover scrolling, [deletion in melonDS](docs/shift.md#deleting-a-replay-in-melonds) and both ways to resolve a pending save after freeing space. |
| **Shift tests** | 17 layouts pass static checks. Main and overlay 1 grow together and reach country selection in melonDS. Four combined layouts [match the first save](docs/shift.md#runtime-checks-and-limits). Unicorn covers [overlays 3 and 5](docs/shift.md#grow-each-duel-overlay-separately), [47 and 49](docs/shift.md#separate-overlays-47-and-49), [region and language selection at startup, and title input](docs/shift.md#follow-the-transition-from-overlay-2-to-16), [New Game confirmation and fade in melonDS](docs/formats/multicell.md#new-game-confirmation), [existing profile warnings](docs/shift.md#existing-profile-warning), [New Game EX buttons, cursor and story reset](docs/shift.md#new-game-ex), [42 countries and eight home region lists](docs/shift.md#home-region), [gender selection and name entry](docs/shift.md#gender-selection-and-name-entry), [appearance confirmation and cleanup](docs/shift.md#appearance-and-confirmation) in New Game, [main menu dialogs](docs/shift.md#main-menu-input-and-exits), [34 submenu actions](docs/shift.md#main-menu-submenus), [25 tutorial fields, graphics loads, command queues and cleanup](docs/shift.md#tutorial-duel-dispatch), [69 duel start draws and BG3 reset](docs/shift.md#tutorial-duel-start), [two-page dialogues with button graphics, key presses and touch input in seven languages, dialogue dismissal in 18 scripts and A-button input, fades and BG3 restoration in 15](docs/shift.md#tutorial-frames-and-first-dialogue), [dialogue cursors and the card state icon in seven languages](docs/shift.md#tutorial-dialogue-sprites), [sprite transfers and capacity limits on both screens](docs/shift.md#tutorial-oam-transfers), [duel timer sprites on the sub engine](docs/shift.md#duel-timer-sprites), [BG0 controls after dialogue](docs/shift.md#tutorial-bg0-controls), [main OAM rotations and BG0 side markers](docs/shift.md#duel-rotations-and-side-markers), [six phase buttons](docs/shift.md#duel-phase-buttons), [phase selection and action playback](docs/shift.md#phase-selection-and-playback), [phase changes for both players](docs/shift.md#phase-command-dispatch), [duel file table setup](docs/shift.md#duel-file-tables), [phase banners and completion timing](docs/shift.md#phase-display-notifications), [battle queries](docs/shift.md#phase-response-scans), [field check prompts in seven languages](docs/shift.md#field-check-prompt), [field inspection and playback](docs/shift.md#leaving-field-inspection), [both responses after the banner](docs/shift.md#response-order-after-the-banner), [turn banners in seven languages](docs/shift.md#turn-change-banner), [draw banners and requests](docs/shift.md#draw-phase-after-a-turn-change), [localized draw icons and deck selection](docs/shift.md#draw-icon-and-deck-selection), [deck taps, card transfers and empty decks](docs/shift.md#deck-taps-and-card-transfer), [draw responses](docs/shift.md#responses-after-a-draw), [draw and effect prompts in seven languages](docs/shift.md#draw-and-effect-prompts), [field effect animation](docs/shift.md#field-effect-animation), [effect chain selection and number tiles](docs/shift.md#effect-chain-selection), [field position lists and animation timing](docs/shift.md#field-position-lists), [field movement, command waits and sprite transfers](docs/shift.md#field-movement-and-command-waits), [field transfers and scroll markers](docs/shift.md#hand-edits-and-input), [automatic selection, hand input and playback](docs/shift.md#hand-selection-and-playback), [Fengsheng Mirror and eight hand costs](docs/shift.md#choosing-a-spirit-monster), [Machina Cannon payments, placement, playback, command waits and ATK](docs/shift.md#paying-for-machina-cannon), [summon draws and both OAM transfers](docs/shift.md#field-and-effect-in-one-frame), [touch and SELECT input, BG0 writes and the duel clock](docs/shift.md#summon-controls-and-countdown), [hand previews for 4,305 cards, queued pictures and palette fades](docs/shift.md#hand-card-previews), [field effect resolution and the return to Main Phase 1](docs/shift.md#resolving-the-field-effect), [phase cursors and Main Phase 2](docs/shift.md#phase-cursors-and-main-phase-2), [Battle and End commands](docs/shift.md#battle-and-end-commands), [both menu destinations](docs/shift.md#main-menu-destinations) and the return from overlay 6. |
| **Archive rebuild** | [Repacking all 73 PACs](docs/formats/pac.md) from 15,491 extracted members produces a byte-identical ROM. [RomFile_Lookup](src/main/pac_init.c) and the [33,556-byte index cache](docs/formats/pac.md#cache-storage-and-replacement) link from C. The [index check](docs/formats/pac.md#verify-the-linked-index-cache) verifies every member's offset and size, eviction order and replacement of all 64 blocks. |
| **Title screen** | [melonDS pixel checks](docs/formats/multicell.md#title-pixels-in-melonds) cover five static sprite groups, [three moving bikes](docs/formats/multicell.md#moving-bikes-in-melonds) and [shadows over the scrolling background](docs/formats/multicell.md#bike-shadows-and-background-scroll) in six languages. Unicorn checks the 2,436-tick bike cycle. |
| **Archive editors** | [`ninja pac-inventory`](docs/formats/pac.md#inventory-editor-coverage) finds editor support for at least part of 15,481 members. 10 have no dedicated converter. [EvalPlayer](docs/formats/evalplayer.md) exposes 160 rows of profile adjustments. One [opponents CSV](docs/formats/opponents.md) covers 301 character offsets and status records. Edit [battle effects by CID](docs/formats/battle_effect.md) for 5,648 slots and [deck diagnosis counter indices and scores](docs/formats/deck_diagnosis.md) for 4,305 cards. The [battle monster index](docs/formats/monbattle_index.md) covers 2,560 slots. Edit [31 visibility tracks](docs/formats/narc.md#edit-visibility-keys) in m6639, [36 texture animations](docs/formats/narc.md#edit-texture-animation-keys), [25 texture patterns](docs/formats/narc.md#edit-texture-patterns), [90 material animations](docs/formats/narc.md#edit-material-colors-and-alpha), [197 model animations](docs/formats/narc.md#edit-model-transforms) and [211 model hierarchies](docs/formats/narc.md#edit-model-hierarchies) with [static transforms](docs/formats/narc.md#edit-static-model-transforms), [initial visibility for 6,112 nodes](docs/formats/narc.md#edit-initial-node-visibility), [580 static materials](docs/formats/narc.md#edit-model-materials) and [1,237,914 palette colors](docs/formats/narc.md#edit-model-palettes) in model and effect archives. The [upload check](docs/formats/narc.md#model-texture-uploads) follows 407 textures and 397 palettes to the graphics API. |
| **RPG minimaps** | Edit the origins and scale of [60 minimaps](docs/formats/rader_map.md) in one CSV. Overlay 31 projects a test position in all 17 shifted layouts. The [dae05 replay](docs/formats/rpg_ws.md#minimap-and-dialogue-in-dae05) checks [page breaks and clears](docs/formats/rpg_ws.md#page-breaks-in-dae05), [profile alternatives and font reloads](docs/formats/rpg_ws.md#profile-alternatives-in-dae05), [player names and page breaks](docs/formats/rpg_ws.md#player-names-in-dae05), [timed pauses and team names](docs/formats/rpg_ws.md#timed-pauses-and-team-names), caption pixels, button input and return to the minimap in seven languages. [Reward checks](docs/formats/rpg_ws.md#card-and-dp-rewards) cover three scripts, [both card display slots](docs/formats/rpg_ws.md#reward-graphics-in-command-0x556), [sprite movement and release](docs/formats/rpg_ws.md#reward-sprite-movement-and-release), [card offers from sorted collections, exchange prompts in seven languages, field rewards and edited dialogue](docs/formats/rpg_ws.md#card-exchange-and-scene-cleanup), [walking to the save prompt](docs/formats/save.md#card-exchange-and-directory-publication), [restoring the field after a trade](docs/formats/save.md#restarting-car02-after-a-trade), [resuming and saving again in melonDS](docs/formats/save.md#continue-in-melonds) and [previews of all eight frames](docs/formats/ntbg.md#preview-an-rpg-reward-frame). [DP checks](docs/formats/rpg_ws.md#dp-prices-and-deductions) cover nine payment sites, [localized prices and menu input](docs/formats/rpg_ws.md#prices-in-dialogue), [editable purchase labels](docs/formats/rpg_text.md#purchase-menu-labels), [cursor animation and OAM uploads](docs/formats/rpg_ws.md#purchase-menu-cursor), [portrait slides, four map layers and cursor cleanup](docs/formats/rpg_ws.md#purchase-menu-exit), the repeat bonus, [save retries](docs/formats/save.md#duel-points-across-saves-and-retries) and [save prompts in seven languages and actor restoration](docs/formats/rpg_ws.md#purchases-and-the-save-prompt). The RPG text editor checks the [confirmation limit for system message 451](docs/formats/rpg_text.md#confirmation-of-system-message-451) for both profiles. |
| **Race courses** | Edit 9,691 records in [42 road tables](docs/formats/race.md) as CSV and 96 points in [seven gimmick tables](docs/formats/race.md#edit-gimmick-tables) as JSON. Check both with the ARM loaders. |
| **Fonts** | Edit all 14 [LCFont sheets](docs/formats/lcfont.md) and the [3,563 RPG glyphs](docs/formats/rpg_font.md) as monochrome PNGs. Locate [3,067 codes](docs/formats/lcfont.md#korean-lookup) on both Korean LCFont sheets. The eight [FW sheets](docs/formats/fw_font.md) expose 22,517 grayscale glyph slots and 1,024 Latin advances. Look up pixel coordinates by code. |
| **Cards and scripts** | Edit [card data, pictures and decks](docs/formats/cards.md), [internal IDs and flags](docs/formats/cards.md#edit-internal-ids-and-flags), [search keys](docs/formats/cards.md#edit-card-name-search-keys), [name order](docs/formats/cards.md#edit-card-name-order), [password costs](docs/formats/cards.md#edit-password-costs), [253 deck references](docs/formats/cards.md#deck-filename-index), [puzzles](docs/formats/ydq.md), [tutorials](docs/formats/tutorial.md), [name filters](docs/formats/pac.md#name-filter-tables), [RPG scripts](docs/formats/rpg_ws.md), [96 script labels](docs/formats/rpg_ws.md#edit-script-labels), [197 background references](docs/formats/rpg_ws.md#edit-background-names) and [Japanese script messages](docs/formats/rpg_mes.md). The [card panel replay](docs/arm9_main.md#card-description-pages) compares 404 line draws across 117 pages in background and sprite modes. The [overlay 8 replay](docs/arm9_main.md#overlay-8-page-turns) checks both palette banks during page turns. Locate [4,537 save variable reads and 2,650 writes](docs/formats/rpg_ws.md#find-save-variable-reads-and-writes) in the scripts. Check [all 97 pairs](docs/formats/rpg_mes.md#loading-both-members), [980 startup registrations](docs/formats/rpg_ws.md#startup-registrations) and [388 dispatches to the first script command](docs/formats/rpg_ws.md#dispatching-registered-entries). [Map loading](docs/formats/rpg_ws.md#map-loading-for-command-0x80) checks 322 model loads and six animations across 95 script entries. Of these entries, 87 release all layers and eight reach a missing path. [Map replacement tests](docs/formats/rpg_ws.md#releasing-and-replacing-map-slots) follow ten replacements across five scripts. [Multi-slot tests](docs/formats/rpg_ws.md#loading-several-map-slots) check that releasing each of 73 slots across 25 scripts preserves the other maps. Follow [gate selection by language](docs/formats/rpg_ws.md#gate-models-in-crs01) and [conditional map release](docs/formats/rpg_ws.md#a-conditional-release-in-dae05) through [actor positioning and background selection](docs/formats/rpg_ws.md#background-selection-in-dae05). [Replay RPG file requests](docs/formats/rpg_ws.md#replay-file-requests) to distinguish actor and camera animation paths, check [2D sprite sets](docs/formats/rpg_ws.md#sprite-requests-for-command-0x550) and [multicell positions and timing](docs/formats/rpg_ws.md#multicells-for-command-0x380), and trace [event backgrounds](docs/formats/rpg_ws.md#backgrounds-for-command-0x400) to the sub screen. |
| **Graphics** | Edit [tile sheets](docs/formats/ncgr.md), [uncompressed backgrounds and palettes](docs/formats/ntbg.md#uncompressed-members), the [activation icon](docs/formats/ncgr.md#edit-the-activation-icon), [sprite animations](docs/formats/nanr.md) and [3D models](docs/formats/nsb.md). Trace [copyright edits](docs/formats/multicell.md#edit-both-copyright-variants) to the [sub screen palette in bank I](docs/formats/nclr.md#title-palette-memory) and [both OAM uploads](docs/formats/multicell.md#title-oam-uploads) using CPU copies or [DMA1](docs/formats/nclr.md#title-dma), [title bike edits](docs/formats/multicell.md#title-bike) to both sprite draws, a [Spanish menu label edit](docs/formats/multicell.md#localized-title-labels) to its selected and unselected states and [wing and wireless icon edits](docs/formats/multicell.md#selection-wing-and-wireless-icon) to their separate animation clocks and positions. Export [assembled scenes](docs/formats/nsb.md#preview-the-static-scene) to OBJ with materials and textures. |
| **3D animations** | Edit [visibility](docs/formats/nsb.md#edit-visibility-animations), [texture patterns](docs/formats/nsb.md#edit-texture-patterns), [material colors and alpha](docs/formats/nsb.md#edit-material-animations) and [animated texture transforms](docs/formats/nsb.md#edit-animated-texture-transforms). [Preview a frame](docs/formats/nsb.md#preview-a-texture-transform-frame) with multiple animations applied together. |
| **Joint animations** | Edit [translations](docs/formats/nsb.md#edit-joint-translations) in 986 animations, [scales and inverses](docs/formats/nsb.md#edit-joint-scales) in 58 and [rotation matrices](docs/formats/nsb.md#edit-joint-rotation-matrices) in 847. In 819 of these you can also [reassign rotation keys](docs/formats/nsb.md#edit-joint-rotation-keys). |

The percentages above use objdiff totals including libraries and one
metadata entry. The game-only map is partial. Run `ninja code-progress`
then [check the published figures](docs/code_progress.md#reading-the-counts)
with `python tools/code_progress.py --check-readme`. Overlay 16 is the first
overlay whose entire code section [links from C](docs/code_progress.md#overlay-16-transition).
For editable data, the [roadmap](docs/roadmap.md#phase-5--editable-data-in-progress)
tracks which fields can be changed and rebuilt. Some archive members still require
binary editing.

The match count includes individual functions in partially reconstructed files. The linker
switches to the compiled object once the whole unit matches. Identified libraries
stay delinked. The totals are estimates. In
particular, objdiff infers sizes for newly identified Thumb entry points in overlays 3 and 5.

The [ARM9 code map](docs/arm9_main.md) covers cartridge and archive reads, decks, the
script interpreter, [card data and archetypes](docs/formats/cards.md) and
[cartridge saves](docs/formats/save.md). The long-term goal is a fully editable project in
the style of pokeemerald: all game code in readable C, a *shiftable* build, and the game data
as editable files that the build packs back into the ROM. The phases are in
[docs/roadmap.md](docs/roadmap.md).

## Build

```sh
python tools/configure.py eur     # verifies orig/baserom_eur.nds, writes build.ninja
ninja sha1                        # round-trip build, then compares the SHA-1 of the ROM
ninja shift                       # test relocation on an unchanged checkout
ninja shift-duel                  # test independent growth of overlays 3 and 5
ninja shift-aliases               # separate code in overlay 47 from data in 49
ninja shift-transitions           # test startup, title and New Game layouts
ninja shift-setup                 # grow overlays 13 and 18 by different amounts
ninja shift-menu                  # grow the menu and its two destinations together
ninja mod                         # build local edits in build/eur/mod/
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
| [docs/shift.md](docs/shift.md) | Editing linked units, testing relocation and current limits |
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
