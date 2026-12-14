# ARM9 main layout

What is where in the ARM9 static module (`arm9.bin`, 0x02000000-0x0209b288 for `.text`).
Function counts and modes come from `config/eur/arm9/symbols.txt`; calls from `relocs.txt`.
Certainty: **verified** (checked against the code), **likely** (strong evidence, not proven),
**open**.

## Game code and libraries

The linker puts the game's own objects first and the libraries after them. Library code never
calls game code directly, so the end of the game code shows up in the call graph:

- Nothing above 0x020310e4 calls a function in 0x02000c5c-0x020310e4, apart from four calls:
  - the C++ runtime (0x0209af60, 0x0209b104) calls `operator new`/`delete`, which the game
    defines (0x02011ea4, 0x02011ebc);
  - `func_02050930` (ARM, a variadic wrapper called from the game, like `snprintf`) calls
    `func_02007690` (Thumb, 0x692 bytes, a `vsnprintf`-like formatter). Open: either
    0x02007690 is library code placed among the game objects, or 0x02050930 is game code
    placed among the libraries.
- Code just below 0x020310e4 is still called from all over the game area; 0x020310e4 is the
  first ARM function after 1675 Thumb functions in a row.

**Game code: 0x02000c5c-0x020310e4** (verified as above). It is almost all Thumb, except
0x02007d24-0x020096b8 (39 ARM functions, open).

## Regions

| Range | Mode | Contents | Evidence | Certainty |
| --- | --- | --- | --- | --- |
| 0x02000000-0x02000c5c | ARM, Thumb | Startup (`Entry` at 0x02000800) and the `[SDK+...]` library tags (0x02000bab-0x02000c50) | ROM header entry point; strings | verified |
| 0x02000c5c-0x02009cc4 | Thumb, some ARM | Game code (fonts: `font/%s.bin` at 0x02002328) | strings | likely |
| about 0x02009cc4-0x0200ca40 | Thumb | `kt_net_adhoc.c`, `kt_net_adhoc_call.c`, `kt_net_adhoc_wmapi.c`: an ad-hoc wireless module that keeps its source file names for error reports | 52 of the 101 functions from 0x02009cc4 to 0x0200c9cc load one of the three names; the exact ends are open | likely |
| 0x0200ca40-0x020310e4 | Thumb | Game code: GameSpy keys and ranking queries (0x020106a0, 0x02014990), deck and enemy files (0x02018108, 0x0201ae84), 2D duel graphics (0x02017bf8-0x02021e04), card data loaders for `bin2/CARD_*.bin` (0x020297c4-0x0202bb2c) | strings | verified for the functions named |
| 0x020310e4-0x0203c324 | ARM | First library; refers to the sound archive `ds_data_hed.sdat` (0x020316e4) | strings | open |
| 0x0203cab0-0x0205334c | ARM | Mostly 3D and fixed-point math (`div/sqrt` and 3D registers), probably NitroSystem G3D and FX | IO register constants | likely |
| 0x0205334c-0x0206fac0 | Thumb | Nintendo Wi-Fi Connection: DWC (`nas.nintendowifi.net`, `dwc_*` match keys, `gamestats`), GameSpy SDK, HTTP client | strings | verified for the functions named |
| 0x0206fac0-0x02091b98 | Thumb, some ARM | TwlSDK and remaining libraries: card/PXI registers around 0x0207c000, 3D/display registers around 0x02080000, DMA and PXI around 0x02088000, power around 0x0208c000 | IO register constants | likely |
| 0x02091e68-0x02097634 | Thumb | C library (MSL): number formatting (`152587890625` at 0x02095db4, `1797693134...` at 0x020963f4) | strings | likely |
| 0x02097634-0x0209a080 | ARM | Runtime helpers: `_s32_div_f` at 0x020989a4 | called by name from compiled game code | verified for `_s32_div_f` |
| 0x0209a080-0x0209b288 | Thumb | C++ runtime: exception handling (`.exception`/`.exceptix` follow at 0x0209b288), calls into the game's `operator new`/`delete` | call graph | likely |
| 0x0209b45c-0x0209b47c | Thumb | `.init`: two `__sinit` functions (the second sets up font names such as `LC_KOR14`, `fw_r1010a`) | strings | verified |

The library ranges after 0x020310e4 are rough. They come from strings and from the hardware
register addresses in each function's literal pool. Splitting them into real units
(`delinks.txt`) needs the SDK functions named first.

## Functions identified so far

### SDK

Named in `symbols.txt` from what the code does; the names are the public TwlSDK API names.

| Address | Name | Evidence | Certainty |
| --- | --- | --- | --- |
| 0x02050868 | `OS_GetLockID` | takes the first free bit of the lock-ID masks at 0x02FFFFB0/0x02FFFFB4 and returns 0x40-0x7F, or -3 when none is left | verified |
| 0x020508c0 | `OS_ReleaseLockID` | sets the bit of an ID 0x40-0x7F back in the same masks | verified |
| 0x020895fc | `MI_CpuFill8` | `(dest, value, size)`, byte fill that handles odd addresses with halfword writes | verified |
| 0x0207f42c | `CARD_LockRom` | `(lockId)`; waits until the card resource is free (owner -3), takes it with target 1 | likely |
| 0x0207f474 | `CARD_UnlockRom` | `(lockId)`; releases the same resource with target 1 | likely |
| 0x02080198 | `CARDi_ReadRom` | `(dma, romOffset, dest, size, callback, arg, async)`; called between the two above | likely |

The three `CARD_` names rest on the calling pattern in `RomFile_Read` (get a lock ID, lock,
read, unlock, release), which is how a ROM read is done with the SDK; the library code itself
is not decompiled.

### Game code

| Range | Unit | What it is | Certainty |
| --- | --- | --- | --- |
| 0x02018230-0x020185dc | `src/main/deck.c` | Decks: load a `.ydc` file (counts at +8, then main, extra and side lists), enforce the per-card limit, store and restore deck slots with their names | verified (code); side/extra naming likely |
| 0x020240f0-0x020246c8 | `src/main/pac_block.c`, `pac_path.c`, `pac_init.c` | `Pac_*`: the cache of `.pac` indexes (see [formats/pac.md](formats/pac.md#how-the-game-reads-them)). Not matched yet: `Pac_TakeBlock` (0x020241e4), `Pac_GetIndex` (0x02024354) and `RomFile_Lookup` (0x02024598), which normalizes a path, hashes its directory, finds the name in the cached index and fills in ROM offset and size | verified (code) |
| 0x020246c8-0x02024778 | `src/main/rom_file.c` | `RomFile_*`: open, seek (set/current/end), size, and read straight from the cartridge | verified |
| 0x02016848 | `RomFile_Exists` (not decompiled) | Init, open, close; returns whether the open worked | verified |
| 0x02024778-0x02024e34 | `src/main/script.c` | Script contexts (`sScriptSystem`): up to 8, each a script with up to 162 objects; start, stop, pause, resume, update and draw | verified (code); purpose open |
| 0x02024e34-0x020259b4 | `src/main/script_interp.c` | Script interpreter (`sScriptState`, types in `include/script.h`): 32 global and 32 per-object 16-bit variables, a 4-deep call stack, 13 arithmetic ops (including sine and cosine), conditions, 4 triggers per object, 256 data slots, a random number generator (`seed * 0x343FD + 0x269EC3`), and move commands that ease a 3-component value towards a target (linear, or a shake that dies down; table `sScriptInterpFuncs`). Ends with `ScriptLoad_Queue`, which queues a load request | verified (code); what the scripts drive is open |
| 0x020259b4 | `ScriptLoad_Cancel` (not matched) | Cancels queued requests by callback or callback argument | verified (code) |
| 0x02025ab4-0x02025dd4 | `src/main/script_load.c` | Queue of 144 load requests inside the interpreter state (+0x12B4): pictures picked by path (`/card16/`, `/card128/`, `/card64/`, `/card24/` + a 4-digit number, `/monmini/`), plain files, and VRAM uploads; run, count, flush | verified (code) |
| 0x02025dd4-0x02026720 | `src/main/script_camera_pool.c`, `script_camera_run.c`, `script_camera_state.c` | Script cameras (object type 1; pool `data_02121a0c` of 0xD0-byte objects, `include/script.h`): init puts the 3D engine on BG0 of the main screen (DISP3DCNT, fog, clear color, viewport), create, delete, a command runner (0x20-0x2C: position, target, up vector, offset, their eased moves, BG0 priority and visibility, clear color), reset, stop, read the vectors. Not matched yet, so the file is split: `ScriptCamera_InitPool` (init) and `ScriptCamera_Draw` (loads the look-at and perspective matrices; draft in the notes) | verified (code) |
| 0x02026720-0x02026a0c | `src/main/script_lights.c` | Script lights (object type 2; pool at 0x02121a14): four lights per object with a direction and a BGR555 color, set by commands 0x30-0x32, loaded into `LIGHT_VECTOR`/`LIGHT_COLOR`; the default is four white lights from the corners of a cube. Owns `.rodata` 0x0209d298-0x0209d2c8 | verified (code) |
| 0x02026a0c-0x02028f0c | `src/main/script_obj3d.c` (not `complete`) | Script 3D objects (object type 3; pool `data_02121a1c` of 0x15C-byte objects, `include/script.h`): each is a polygon list (triangles or quads with an optional texture loaded by path into texture/palette VRAM) or a model. Command runner 0x40-0x76 (create, delete, position/rotation/scale/alpha/offset/frame and their eased moves, texture, colors, light mask, polygon ids, model animations); the polygon drawer writes the 3D registers itself (`MTX_*`, `DIF_AMB`/`SPE_EMI`, `TEXIMAGE_PARAM`, `POLYGON_ATTR`, `VTX_16`); polygon ids come from three ranges of the 64 ids (0x6C). A model (`ScriptObj3d_SetModel`) loads `<dir><name>.narc.LZ` (from heap 1 for `/monmodel/` and some `/effect/` files, among them `m4766eff`-`m5000eff` and `duel_win`/`lose`/`draw`; the eight `/effect/Stage_*` files are read with another loader, `func_01ffa4e4`), mounts it as `ARC:` and reads `<name>_mdl.bin` plus, by flag, `_texptn`, `_mdlanm`, `_matanm`, `_texanm` and `_visanm`; up to two more archives replace its animations (`ScriptObj3d_LoadAnims`). The render object it creates (0x01ff.... functions in ITCM, probably a 3D model library) gets the object's state every frame (`ScriptObj3d_UpdateModel`). Not matched yet: init (`ScriptObj3d_InitPool`), the polygon drawer (`ScriptObj3d_DrawPolygon`) and `ScriptObj3d_SetPolygonIdRanges` | verified (code) |
| 0x02028f0c-0x02029744 | `src/main/script_screen_fx.c` | Script 2D screen effects (object type 6; pool at 0x02121a54 of 0xEC-byte objects, `include/script.h`): command runner 0xB0-0xBA sets, by mode, the master brightness of both screens (`MASTER_BRIGHT`, mirrored in `data_020b910c` +0x24/+0x26), one of the four windows (`WIN0H`/`WIN0V`..., `WININ`/`WINOUT`, DISPCNT bits 13-14; a window with no area, or one covering the full width, is hidden) or the color blending of one screen (`BLDCNT`, through library functions `func_02082888` and `func_020828c0`), with eased moves for the brightness, the window corners and the blend coefficients. Types 4 and 5 are elsewhere (0x0201e08c, 0x0201ef98) | verified (code) |
| 0x02029744-0x02029ec4 | `src/main/card_load.c`, `card_cache.c`, `card.c` (one original file that goes on past 0x02029ec4, split around 0x02029930-0x02029984 and 0x02029b90-0x02029ce0, which are not matched yet) | Card database (`include/card.h`; state `sCardDb`, 0x30 bytes): the caller hands over a 0x44-byte block that receives the loaded files (`Card_InitFiles`). Either loads `bin2/CARD_Prop.bin`, `CARD_IntID.bin` and `card/CARD_5bg24x32_idx.bin` whole and, with a language, `CARD_Indx_#`, `CARD_Name_#`, `CARD_Sort_#` and entries 500-579 of `DLG_Indx_#`/`DLG_Text_#` (`Card_LoadAll`, `Card_LoadDialogTexts`), or loads only `CARD_IntID.bin` and reads `CARD_Prop.bin` records on demand into a cache of 301 records, found through a binary search tree (`CardCache_Get`) and filled first with the cards of the four decks of `gDuelSetup` (`Card_LoadWithCache`). `Card_GetInternalId`/`Card_GetPropIndex` turn a cid into an internal id, `Card_GetCid` an internal id into a cid (`docs/formats/cards.md`, "Internal ids") | verified (code) |

`func_0201686c` builds a path with a language letter taken from bits 8-10 of the word at
`data_0212646c + 0x38` (falling back to a default letter when that file is missing), so those
bits are probably the game language (likely).

### Names

Names follow [CONTRIBUTING.md](../CONTRIBUTING.md#naming): a name says what the code does. For a
function in a `complete` unit that is read from its own decompiled code, and so are the names of
its structs, fields and constants (`include/script.h`, `include/card.h`). This table lists the
names that rest on something else: functions that are not decompiled, and names that go a step
beyond what the code proves.

| Name | Address | Evidence | Certainty |
| --- | --- | --- | --- |
| `Heap_SetCurrent`, `Heap_GetCurrent` | 0x02016450, 0x0201645c | Write and read the word at 0x020b99ac that picks one of two heaps (Ghidra; not decompiled) | verified; what the two heaps are for is open |
| `Heap_Alloc` | 0x02016468 | `(size, align, group)`: with interrupts off, allocates from the heap that word picks and counts the allocation; group 5 uses the second heap for that one call. 264 calls in the ROM (Ghidra; not decompiled) | verified; the other values of `group` are open |
| `Heap_Free` | 0x020164dc | Does nothing for NULL; gives the block back to the heap it came from. 413 calls (Ghidra; not decompiled) | verified |
| `File_Load` | 0x020168e8 | `(path, align, group)`: builds the path (`func_0201686c`, below), allocates the size of the file with `Heap_Alloc` and reads it whole; a path that contains `.LZ` (the string at 0x020a9e88) is decompressed. 649 calls (Ghidra; not decompiled) | verified |
| `File_ReadPart` | 0x02016a48 | `(path, dest, offset, size)`: reads part of a file into a buffer of the caller (Ghidra; not decompiled) | verified |
| `File_Free` | 0x02016aa8 | Four bytes: a tail call to `Heap_Free`. The code uses it for what `File_Load` returned (580 calls) | verified |
| `Str_Find` | 0x02016c98 | `(str, sub)`: the index of `sub` in `str`, or -1 (Ghidra; not decompiled) | verified |
| `DeckList_GetCount` | 0x02018100 | Returns 301: the 286 decks listed in `/Bin/DECK_FileIdx.bin` plus the 15 of the table that `DeckList_GetFilePath` uses from index 286 on. Its two callers compare a deck index with it | likely |
| `DeckList_GetFilePath`, `DeckList_GetName` | 0x02018108, 0x020181a0 | Path (`Deck/<name>.ydc`) and display name of a deck by index. The other getters of `deck_list.c` return constants and table entries whose use is not known, and keep their `func_` names | verified (code) |
| `Deck_ApplyLimits`, `Deck_GetLegalPercent` | 0x020182b0, 0x0201842c | Remove from a deck every copy of a card beyond the number `func_0202af48` returns for it, and return the percentage kept. That the number is the card limit of a banlist is not proven: `func_0202af48` is not decompiled | likely |
| `gDuelSetup` (`DuelSetup`), `DuelSetup_*` | 0x020b878c | One struct with four decks, a deck name and a name per slot, and a `mode`; `DuelSetup_InitMode7` stores 8000 next to it. It looks like the setup of a duel (up to four duelists, 8000 life points), which is where the name comes from. `DuelSetup_InitMode<N>` stores `N` in `mode`; what each mode is, is open | likely |
| `Script_*`, `ScriptObject_*`, `ScriptTrack_*` and the rest of `script*.c` | 0x02024778-0x02029744 | "Script" is our word for what the code is: an interpreter of command lists that drive cameras, lights, 3D objects and screen effects. Which scenes are scripts (duel animations?) is open | verified (code); purpose open |
| `ScriptObject_DeleteAll`, `ScriptLoad_Queue`, `ScriptLoad_CountType3` | 0x02024e7c, 0x0202582c, 0x02025cfc | Named after what they do to the pool and to the load queue; "type 3" is a request for a file whose callback also runs when the request is cancelled | verified (code) |
| `ScriptScreenFx_SetWin0Inside`, `_SetWin1Inside`, `_SetWinOutside`, `_SetSubWinOutside` | 0x02029488-0x020294f0, 0x02029724 | Each writes one byte of `WININ`/`WINOUT`. They may be inline functions of the SDK that the compiler emitted out of line (see [toolchain.md](toolchain.md)); if so they have SDK names | verified (code); origin open |
| `ScriptObj3d_IsCursorEffect` | 0x02028150 | Whether a model path contains `/effect/d_cursor` or `/effect/s_cursor` | verified (code) |
| `Card_GetInternalIdBit14`, `Card_GetInternalIdBit15` | 0x02029e80, 0x02029e60 | Test bits 14 and 15 of a card's `CARD_IntID.bin` entry; named after the bit until the flags are understood ([formats/cards.md](formats/cards.md)) | verified (code); meaning open |
| `CardCache_FindNode`, `CardCache_ReadRecord`, `CardCache_Get`, `ScriptLoad_Cancel`, `ScriptCamera_InitPool`, `ScriptCamera_Draw`, `ScriptObj3d_InitPool`, `ScriptObj3d_DrawPolygon`, `ScriptObj3d_SetPolygonIdRanges` | (see the table above) | Not matched yet. Named from C that compiles to almost the same code, and from their callers | verified (code) |

Still `func_`, on purpose: the pair that sets and reads `sScriptSystem.unk_0C` (0x02024834,
0x02024844), the pair that sets and clears bits in two masks of a 3D object (0x02028e34,
0x02028e78), the two empty functions of `duel_setup.c`, and every library function the game
code calls (`func_020894c8`, `func_02089774`, `func_02094b8c`, ...), which get their SDK names
when they are identified from the library side, not from how the game uses them.

## Return sequences that look unusual (resolved)

526 Thumb functions in main end in `ldr r3, =target; bx r3`, and 39 end in
`pop {r3}; add sp, #0x10; bx r3`. Both come from `dsi/1.2p1` itself (checked by compiling
both cases): the first is a tail call to an ARM function, the second the epilogue of a
variadic function. They do not mean another compiler.

`dsd sig apply --all` (the two bundled signatures, `FS_LoadOverlay` and `FS_UnloadOverlay`)
finds no match in this ROM, which uses a newer SDK than the signatures were made from.
