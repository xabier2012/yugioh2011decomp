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
  - `OS_VSPrintf` and `OS_SNPrintf` (0x02050918 and 0x02050930, ARM, in the SDK's OS code)
    both end in `OS_VSNPrintf` at 0x02007690 (Thumb, 0x692 bytes), and that one is game code:
    it reads the single-byte flag at 0x020B2470 through the game's
    `gTextState` pointer at 0x02007950. The [formatter check](#formatted-output)
    follows this setting from `Font_SetLanguage` through the handling of Shift-JIS
    lead bytes. Game code at 0x02022164 and 0x020222E4 and overlay 3 also
    reference the flag.
- Code just below 0x020310e4 is still called from all over the game area; 0x020310e4 is the
  first ARM function after 1675 Thumb functions in a row.

**Game and network code: 0x02000C5C–0x020310E4**. Most functions use Thumb.
The [Slot-2 serial link](#slot-2-serial-link) accounts for all 39 ARM
entries between the formatter and the task lists. The call graph locates
these entries before the SDK. It leaves their ownership and that of the
ad-hoc network module [open](code_progress.md#current-map).

## Regions

| Range | Mode | Contents | Evidence | Certainty |
| --- | --- | --- | --- | --- |
| 0x02000000-0x02000c5c | ARM, Thumb | Startup (`Entry` at 0x02000800) and the `[SDK+...]` library tags (0x02000bab-0x02000c50) | ROM header entry point; strings | verified |
| 0x02000C5C–0x02007D24 | Thumb | Game entry, [FW advances and glyph lookup](formats/fw_font.md) and [formatted output](#formatted-output) | strings, callers and matched units | verified for named functions |
| 0x02007D24–0x020080B0 | ARM | [Slot-2 serial driver](#serial-registers-and-interrupts) | cartridge lock, byte registers and IRQ 13 | verified behavior, ownership open |
| 0x020080B0–0x020096B8 | ARM | [KT_NET_SIO packets](#packet-exchange) | diagnostic strings, callbacks and linked exchange | verified behavior, ownership open |
| 0x020096B8–0x02009A78 | Thumb | [Frame task manager](#frame-task-manager) | startup, four registration callers and two overlay 6 cleanup sites | verified |
| 0x02009A78–0x02009CC4 | Thumb | [Ad-hoc wireless helpers](#ad-hoc-wireless-helpers) | 145 direct calls and four `ADHOC:` diagnostics | verified use, ownership open |
| 0x02009CC4–0x0200CA40 | Thumb | [Parent startup](#parent-startup-and-peer-events), [child discovery](#child-discovery-and-selection) and [shutdown](#connection-and-task-retirement) | 52 filename loads, request callbacks and separate context getters at the boundary | verified use, ownership open |
| 0x0200CA40–0x0200CEE0 | Thumb | [Link message queues](#link-message-queues) | Packet fragmentation, control assignment and serial reassembly | verified |
| 0x0200CEE0–0x020310E4 | Thumb | Game code: GameSpy keys and ranking queries (0x020106a0, 0x02014990), deck and enemy files (0x02018108, 0x0201ae84), 2D duel graphics and card information (0x02017bf8-0x02022d70), card data loaders for `bin2/CARD_*.bin` (0x020297c4-0x0202bb2c), cartridge saves and shared overlay state (0x0202bb90-0x020310e4) | strings, callers and matched code | verified for the functions named |
| 0x020310e4-0x0203c324 | ARM | First library; refers to the sound archive `ds_data_hed.sdat` (0x020316e4) | strings | open |
| 0x0203c324-0x0205334c | ARM, some Thumb | TwlSDK FX math (`MTX_*`, `VEC_*`, 0x0203c33c-0x0203ddc8 at least), NitroSystem G2D, G3D and its VRAM managers (`NNS_G3dInit` at 0x0204abe8, `NNS_Gfd*` at 0x0204f308-0x0204f6e8), and at the end TwlSDK OS (lock IDs and the `OS_SPrintf` family at 0x02050868-0x02050958) | the functions named below; IO register constants for the rest | verified for the functions named; the limits between the libraries are open |
| 0x0205334c-0x0206fac0 | Thumb | Nintendo Wi-Fi Connection: DWC (`nas.nintendowifi.net`, `dwc_*` match keys, `gamestats`), GameSpy SDK, HTTP client | strings | verified for the functions named |
| 0x0206fac0-0x02091b98 | Thumb, some ARM | TwlSDK and remaining libraries: NitroSystem foundation (`NNS_Fnd*` heaps, allocators and archives, about 0x0207c0bc-0x0207c8b8), card/PXI registers around 0x0207c000, FS (0x02080970-0x02082340 at least), GX, G2, G3 and G3X (0x0208272c-0x02083bfc at least), DMA and PXI around 0x02088000, MI memory functions (0x02089494-0x02089bc4, ARM), power around 0x0208c000, STD strings (0x0208c988-0x0208cd20) | the functions named below; IO register constants for the rest | verified for the functions named |
| 0x02091e68-0x02097634 | Thumb | Slot-2 checks followed by C library code (MSL), including `rand` and `srand` (0x020949c4), strings (0x02094b00-0x02094de0) and number formatting (`152587890625` at 0x02095db4) | 0x02091F6C reads 0x080000B2 and compares cartridge data with 0x02FFFC30. See the [startup ID checks](code_progress.md#overlay-2-startup-logos). | verified for the named functions, boundary open |
| 0x02097634-0x0209a080 | ARM | [64-bit integer arithmetic](#64-bit-integer-arithmetic), `_s32_div_f` at 0x020989a4 and `_u32_div_f` at 0x02098bb0 | Compiler symbols, direct calls and register traces | verified for these operations |
| 0x0209a080-0x0209b288 | Thumb | C++ runtime: exception handling (`.exception`/`.exceptix` follow at 0x0209b288), calls into the game's `operator new`/`delete` | call graph | likely |
| 0x0209b45c-0x0209b47c | Thumb | `.init`: two `__sinit` functions (the second sets up font names such as `LC_KOR14`, `fw_r1010a`) | strings | verified |

The library ranges after 0x020310e4 are rough. They come from strings and from the hardware
register addresses in each function's literal pool. Splitting them into real units
(`delinks.txt`) needs the SDK functions named first.

## Functions identified so far

### SDK

Library functions named in `symbols.txt` from what their code does. They are not decompiled.
The names are the public API names of each library (TwlSDK, NitroSystem, the C library); a
name ending in `_`, or starting with `MIi_`, `GXx_`, `G2x_` or `G3i_`, is the symbol behind a
public inline call of the SDK, as public decompilations of other SDK games have it.
**verified**: what the code does identifies the function. **likely**: the code fits, and the
name also rests on its neighbours or on how it is called. Sorted by address.

| Address | Name | Library | Evidence | Certainty |
| --- | --- | --- | --- | --- |
| 0x02007690 | `OS_VSNPrintf` | game code, in place of the SDK's | `(dest, size, format, args)` implements the [bounded formatter](#formatted-output) called by `OS_VSPrintf` and `OS_SNPrintf`. | verified code and calls |
| 0x0203c33c, 0x0203c390 | `MTX_ScaleApply22`, `MTX_Concat22` | TwlSDK FX | Scale each row of a 2×2 matrix by a separate 20.12 value. Multiply two such matrices, allowing the result to replace the right operand as at 0x0201d2a6. | verified behavior, likely API names |
| 0x0203c558, 0x0203c574, 0x0203c590 | `MTX_RotX33_`, `MTX_RotY33_`, `MTX_RotZ33_` | TwlSDK FX | `(mtx, sin, cos)`: write the 3x3 rotation matrix around X, Y or Z (1.0 on the axis, the sine, its negative and the cosine twice elsewhere) | verified |
| 0x0203c968 | `MTX_Transpose43` | TwlSDK FX | `(src, dest)`: writes the transposed 3x3 part and zeroes the fourth row of a 12-word destination | likely |
| 0x0203d0d4 | `MTX_LookAt` | TwlSDK FX | `(camPos, camUp, target, mtx)`: normalizes `camPos - target`, gets the other two axes with cross products, and stores the three as columns with minus their dot products with `camPos` in the fourth row | verified |
| 0x0203d604 | `MTX_PerspectiveW` | TwlSDK FX | `(fovySin, fovyCos, aspect, near, far, scaleW, mtx)`: fills a 4x4 projection matrix through the hardware divider, with `-scaleW` at [2][3]. Called by `G3i_PerspectiveW_` | likely |
| 0x0203d964 | `FX_Div` | TwlSDK FX | Signed division with the numerator in the high word and divider mode 1. Uses the same rounded Q12 result as `FX_Inv`. | verified behavior, likely API name |
| 0x0203d974 | `FX_Inv` | TwlSDK FX | 0x0203da3c sets up signed division of 2^44 by a 20.12 argument. 0x0203da08 waits for the divider and returns the quotient rounded down after adding 0x80000 and shifting right 20 bits. | verified behavior, likely API name |
| 0x0203ddc8 | `VEC_Fx16Normalize` | TwlSDK FX | `(src, dest)`: squares and adds three 16-bit components, and scales them by the inverse square root (hardware divider and square root) | verified |
| 0x0203e15c | `FX_Mul` | TwlSDK FX | Signed long multiply, add 0x800 and shift right by 12. The [race gauge](../src/ov029/race_gauge.c) scales a Q12 fraction by 37. | verified behavior, likely API name |
| 0x0203e1d0, 0x0203e1dc | `NNS_G2dGetUnpackedAnimBank`, `NNS_G2dGetUnpackedMCAnimBank` | NitroSystem G2D | Both jump to 0x0203e194. It finds [KNBA](formats/nanr.md#verified-byyp-layout), resolves the sequence, frame and value tables and also handles [NMAR](formats/multicell.md#nmar). | verified behavior, likely API names |
| 0x0203e328 | `NNS_G2dGetAnimSequenceByIdx` | NitroSystem G2D | Index the array at bank +4 with a 16-byte stride. An index at or beyond the sequence count returns null. | verified behavior, likely API name |
| 0x0203e36c, 0x0203e46c | `NNS_G2dGetUnpackedCellBank`, `NNS_G2dGetUnpackedMultiCellBank` | NitroSystem G2D | Search for KBEC and KBCM via 0x0203e6d8. Resolve the cell table at payload +4 and, in KBCM, the node table at +8. | verified behavior, likely API names |
| 0x0203e548, 0x0203e610 | `NNS_G2dGetUnpackedCharacterData`, `NNS_G2dGetUnpackedPaletteData` | NitroSystem G2D | Resolve the data pointer at +0x14 in [RAHC](formats/ncgr.md#layout) or +0x0c in [TTLP](formats/nclr.md#layout). All seven [game wrappers](code_progress.md#tile-copies-and-cell-animation) use the payload at block +8. | verified behavior, likely API names |
| 0x0203e8ac, 0x0203e960 | `NNS_G2dSetupSoftwareSpriteCamera`, `NNS_G2dSetSpriteDefaultAttr` | NitroSystem G2D | One call each from the panel. Set viewport 0xbfff0000, a 256 × 192 orthographic projection and a view matrix. The second routine copies 15 words to 0x021297e0. | verified behavior, likely API names |
| 0x0203ebb4 | `NNS_G2dGetAnimCtrlCurrentElement` | NitroSystem G2D | Dereference the active frame at player +4 and return its first word, the frame value pointer. | verified behavior, likely API name |
| 0x0203efdc, 0x0203eff0 | `func_0203efdc`, `func_0203eff0` | NitroSystem G2D | The [upload table](shift.md#tutorial-oam-transfers) selects the sub or main OAM base and forwards the source, destination and size to `MIi_CpuCopy16`. | verified behavior |
| 0x0203f000, 0x0203f0d4 | `func_0203f000`, `func_0203f0d4` | NitroSystem G2D | Initialize three sets of buffers and reserve object and affine ranges. Duel setup reserves 128 objects and 32 matrices on engines 0 and 1. | verified behavior |
| 0x0203f398 | `NNS_G2dEntryOamManagerOam` | NitroSystem G2D | 146 references. Checks the manager's remaining capacity, then copies three halfwords per eight-byte object into the buffer at 0x02129820 + engine × 0x540 + 0x100. Returns 0 on overflow and 1 on success. The upload routine at 0x0203f5fc uses the same base. | verified behavior, likely API name |
| 0x0203f5fc, 0x0203f924, 0x0203fa64 | `func_0203f5fc`, `NNS_G2dResetOamManagerBuffer`, `func_0203fa64` | NitroSystem G2D | Upload, reset and return remaining capacity. With manager +0x14 clear, upload separates attributes from affine coefficients and reset hides objects without clearing their other attributes. | verified for the [duel managers](shift.md#tutorial-oam-transfers) |
| 0x0203f7f8 | `NNS_G2dApplyOamManagerToHWSoftEmu` | NitroSystem G2D | Three calls. Select the objects at 0x02129820 + engine × 0x540 + 0x100 using the manager's range. Pass objects, count, image attributes and texture and palette bases to 0x0203ee88. | verified behavior, likely API name |
| 0x0203fab0, 0x0203facc, 0x0203fad4, 0x0203fadc | `NNS_G2dInitImageProxy`, `NNS_G2dSetImageLocation`, `NNS_G2dGetImageLocation`, `NNS_G2dIsImageReadyToUse` | NitroSystem G2D | Initialize three locations to −1, write or read the entry at index × 4 and test it against −1. The character loader calls the setter after the transfer. | verified behavior, likely API names |
| 0x0203faf0, 0x0203fb10, 0x0203fb1c, 0x0203fb28 | `NNS_G2dInitImagePaletteProxy`, `NNS_G2dSetImagePaletteLocation`, `NNS_G2dGetImagePaletteLocation`, `NNS_G2dIsImagePaletteReadyToUse` | NitroSystem G2D | The same operations start at +8. The game fills in the [palette format and extended flag](code_progress.md#cell-resources-and-palette-uploads) before setting the selected location. | verified behavior, likely API names |
| 0x0203fb40 | `NNS_G2dLoadImage1DMapping` | NitroSystem G2D | 12 calls. Applies the mapping at character +8 to DISPCNT, flushes the pixels and uploads to texture memory or either OBJ engine. The [item loader](shift.md#item-graphics-in-overlay-38) uses linear tiles. The separate entry at 0x0203fd58 has a similar body. | verified behavior, likely API name |
| 0x0203ff70 | `NNS_G2dLoadPalette` | NitroSystem G2D | Five calls. Flush the range and transfer the palette. Type 0 reaches `GX_LoadTexPltt`. Copy the format and extended flag and set the proxy location. | verified behavior, likely API name |
| 0x0204021c | `NNS_G2dInitSRTControl` | NitroSystem G2D | Store the control type, clear the following 24 bytes and set both scale factors to 0x1000 through 0x0204022c. | verified behavior, likely API name |
| 0x02040350, 0x0204038c | `NNS_G2dInitCellAnimation`, `NNS_G2dSetCellAnimationSequence` | NitroSystem G2D | Store the cell bank at +0x34, initialize the transform at +0x3c and bind a sequence. The second routine calls 0x02040274 to select the cell. | verified behavior, likely API names |
| 0x020403a4, 0x020403c4 | `NNS_G2dTickCellAnimation`, `NNS_G2dSetCellAnimationCurrentFrame` | NitroSystem G2D | Update the cell through 0x02040274 only when the controller at 0x0203ebc0 or 0x0203ed54 reports a change. The [player test](shift.md#tile-copies-and-cells) covers a stopped clock and an invalid index. | verified behavior, likely API names |
| 0x0204040c | `NNS_G2dMakeCellToOams` | NitroSystem G2D | Limit the count to the output capacity. Copy six bytes per object into eight-byte slots. With a matrix, transform the center, apply the double-size correction and set the affine slot before adding the position. | verified for [selected transforms](shift.md#tile-copies-and-cells), likely API name |
| 0x0204abe8 | `NNS_G3dInit` | NitroSystem G3D | Calls `G3X_Init` and an init function of its own, then sets the geometry FIFO interrupt condition (GXSTAT bits 30-31 = 2) | likely |
| 0x0204f308 | `NNS_GfdInitFrmTexVramManager` | NitroSystem GFD | `(slotCount, useAsDefault)`: resets a table of texture VRAM regions of 0x20000 and 0x10000 bytes; with the flag it installs its allocate function (0x0204f408, which returns a key: address >> 3, size >> 4 from bit 16, bit 31 for 4x4-compressed textures) and a free function that does nothing | likely |
| 0x0204f578 | `NNS_GfdInitFrmPlttVramManager` | NitroSystem GFD | `(size, useAsDefault)`: resets a head and a tail over `size` bytes of palette VRAM; with the flag it installs its allocate function (0x0204f5c4: 8- or 16-byte alignment, 4-color palettes below 0x10000) and a free function that does nothing | likely |
| 0x0205075C, 0x0205077C | `OS_LockCartridge`, `OS_UnlockCartridge` | TwlSDK OS | Use the lock at 0x02FFFFE8 and callbacks at 0x020507C8 and 0x020507E0 to clear and set EXMEMCNT bit 7. A wrong owner gets −2 on unlock and the lock stays held. See the [serial test](#serial-registers-and-interrupts). | verified behavior, likely API names |
| 0x02050868 | `OS_GetLockID` | TwlSDK OS | Takes the first free bit of the lock-ID masks at 0x02FFFFB0/0x02FFFFB4 and returns 0x40-0x7F, or -3 when none is left | verified |
| 0x020508c0 | `OS_ReleaseLockID` | TwlSDK OS | Sets the bit of an ID 0x40-0x7F back in the same masks | verified |
| 0x020508f0 | `OS_SPrintf` | TwlSDK OS | `(dest, format, ...)`: variadic wrapper of `OS_VSPrintf`. Right after `OS_ReleaseLockID`; code that keeps a list sorted by a priority field follows the three (0x02050970) | likely |
| 0x02050918 | `OS_VSPrintf` | TwlSDK OS | `(dest, format, args)`: jumps to `OS_VSNPrintf` with a size of 0x7FFFFFFF | likely |
| 0x02050930 | `OS_SNPrintf` | TwlSDK OS | `(dest, size, format, ...)`: variadic wrapper of `OS_VSNPrintf` | likely |
| 0x020512cc | `OS_Sleep` | TwlSDK OS | Sets an alarm at 0x020528BC for (milliseconds × 33,514) >> 6 ticks. The callback at 0x0205136C clears the waiting thread pointer and the thread's alarm slot at +0xB0. [Save recovery](code_progress.md#save-and-wi-fi-notices) passes 3,000. | verified behavior, likely name |
| 0x0205152c | `OS_GetConsoleType` | TwlSDK OS | Caches a word built from 0x80000001 and hardware flags from the table at 0x02051560. `Save_HasIoError` checks the high byte for 0x80 | likely |
| 0x02051afc | `DC_StoreRange` | TwlSDK OS | `(addr, size)`, ARM: cleans (`mcr p15, 0, rN, c7, c10, 1`) every 32-byte data cache line from `addr` to `addr + size`, with no drain of the write buffer. It sits among the other cache functions (0x02051a80-0x02051b54: clean and clean-invalidate by set/way, invalidate, clean-invalidate and drain by range, drain the write buffer, invalidate the instruction cache all and by range). | verified |
| 0x02051b18 | `DC_FlushRange` | TwlSDK OS | Aligns the start down to 32 bytes. For every line up to `addr + size`, drains the write buffer (`c7,c10,4`) and cleans and invalidates the line (`c7,c14,1`). Called on 0x400 bytes before OAM transfer. | verified |
| 0x020500dc, 0x02052f50 | `OS_WaitIrq`, `OS_WaitVBlankIntr` | TwlSDK OS | The second entry has 55 callers. It runs `WaitByLoop(1)` then passes 1 for both the clear flag and VBlank mask. The first entry clears the selected bits at 0x027E3FF8 with interrupts disabled and waits for a matching bit. | verified behavior, likely API names |
| 0x02050274 | `OS_SetIrqFunction` | TwlSDK OS | Walks 22 mask bits. Timer and DMA slots use callback records. Bit 0 writes the handler to 0x027E00C4. The FIFO setup at 0x0208A224 registers a receive handler for bit 18 after configuring 0x04000184. | verified |
| 0x02050414, 0x02050440, 0x02050470 | `OS_SetIrqMask`, `OS_EnableIrqMask`, `OS_DisableIrqMask` | TwlSDK OS | Save IME at 0x04000208, disable interrupts, replace, OR or clear bits of IE at 0x04000210, restore IME and return the previous IE. The callback setters call the first routine twice. | verified |
| 0x02052ea4, 0x02052eb8 | `OS_EnableInterrupts`, `OS_DisableInterrupts` | TwlSDK OS | Clear or set bit 7 of CPSR and return its previous mask. The game calls each after changing IME. | verified |
| 0x02052ecc | `OS_RestoreInterrupts` | TwlSDK OS | Replaces the CPSR interrupt mask with the saved value in r0 and returns the previous bit 7. Called after the heap operations below. | verified |
| 0x02052600 | `OS_GetTick` | TwlSDK OS | Reads timer 0 in a critical section and extends it with the overflow count, checking the pending timer interrupt (bit 3) near wraparound | verified |
| 0x02052ffc | `OS_GetOwnerInfo` | TwlSDK OS | Unpacks the firmware language from bits 0-2 at +0x64, color and birthday. Copies the nickname and comment (10 and 26 UTF-16 units), terminates them and records their lengths | verified |
| 0x02053208 | `OS_Terminate` | TwlSDK OS | Clears and calls a registered callback before entering the halt loop at 0x02053238 | likely |
| 0x0207c424, 0x0207c444 | `NNS_FndAllocFromExpHeapEx`, `NNS_FndFreeToExpHeap` | NitroSystem FND | The first rounds the size up to four bytes and selects an end by the alignment sign. The second removes the 16-byte block header from the allocated list and returns its range to the heap. | verified behavior |
| 0x02051a80 | `DC_StoreAll` | TwlSDK OS | CP15 c7,c10,2 cleans all four ways at 32-byte intervals up to 0x400. Both overlay loaders call it after the load attempts. | verified |
| 0x02051d48, 0x02051d5c | `OS_GetArenaHi`, `OS_GetArenaLo` | TwlSDK OS | Index words at 0x02FFFDC4 and 0x02FFFDA0. The heap setup uses the high address as its upper limit and the low one for the duel pair. | verified |
| 0x0207c3fc, 0x0207c41c | `NNS_FndCreateExpHeapEx`, `NNS_FndDestroyExpHeap` | NitroSystem FND | Creation aligns both bounds, requires 0x4C bytes and calls 0x0207C130. Destruction jumps to 0x0207C0AC to unlink the heap. The [linked test](shift.md#main-loop) recreates the heap at three different bases. | verified behavior |
| 0x0208136c, 0x02081610 | `FS_LoadOverlayInfo`, `FS_UnloadOverlay` | TwlSDK FS | The latter passes a 44-byte record, processor and overlay ID to the former before calling 0x02081604. The game also reads the address, image length and BSS length at +4, +8 and +12 to size its heap. | verified behavior |
| 0x020824e0, 0x02082514 | `FS_SetDefaultDMA`, `FS_LoadTable` | TwlSDK FS | The first exchanges the channel at 0x0213E1BC with interrupts masked. The second forwards the archive at 0x0213E1C4 to 0x0208220C, which sizes two tables and aligns the destination to 32 bytes. | likely names |
| 0x0207c4f4, 0x0207c52c | `NNS_FndSetGroupIDForExpHeap`, `NNS_FndGetGroupIDForMBlockExpHeap` | NitroSystem FND | Exchange the halfword at heap +0x34 and read the low byte of the halfword 14 bytes before a user pointer. [Allocation tests](code_progress.md#heap-routing-and-cleanup) compare groups on both heaps. | verified behavior |
| 0x0207c504 | `NNS_FndVisitAllocatedForExpHeap` | NitroSystem FND | Follows the list at heap +0x2C and saves the next link before calling the visitor with the block payload, heap and user data. | verified behavior |
| 0x0207c714 | `NNS_FndMountArchive` | NitroSystem FND | `(archive, name, narc)`: checks the `NARC` header (0x0207c6e0), finds the `BTAF`, `BTNF` and `GMIF` blocks, and registers and loads an FS archive under `name` (0x02080d28, 0x02080d3c, 0x02082154) | verified |
| 0x0207c7e0 | `NNS_FndUnmountArchive` | NitroSystem FND | `(archive)`: unloads the FS archive (0x0208219c) and releases its name (0x02080dd4); returns whether it worked | verified |
| 0x0207c7fc | `NNS_FndGetArchiveFileByName` | NitroSystem FND | `(path)`: `FS_InitFile`, `FS_OpenFile`, then the file image address of the file's archive (+0x64) plus the offset of the file, and `FS_CloseFile`; NULL when the file does not open | verified |
| 0x0207c8b8 | `NNS_FndInitAllocatorForExpHeap` | NitroSystem FND | `(allocator, heap, alignment)`: stores the heap, the alignment and the function table at 0x020a1d80. Its allocate function takes the alignment (negative: from the end of the heap) and its free function returns a block with a 0x10-byte header to a free list. The tables of the other heap kinds are next to it (0x020a1d70-0x020a1d90): one whose free does nothing (frame heap), one that checks the size against a fixed block size (unit heap) and one that hands its two parameters to OS functions (0x02052008, 0x02052110) | likely |
| 0x0207f42c | `CARD_LockRom` | TwlSDK CARD | `(lockId)`; waits until the card resource is free (owner -3), takes it with target 1 | likely |
| 0x0207f474 | `CARD_UnlockRom` | TwlSDK CARD | `(lockId)`; releases the same resource with target 1 | likely |
| 0x0207f488, 0x0207f494 | `CARD_LockBackup`, `CARD_UnlockBackup` | TwlSDK CARD | Acquire and release the card resource with target 2 around the backup transfers (commands 6 and 8) | verified |
| 0x02080198 | `CARDi_ReadRom` | TwlSDK CARD | `(dma, romOffset, dest, size, callback, arg, async)`; called between `CARD_LockRom` and `CARD_UnlockRom` | likely |
| 0x02081098 | `FS_InitFile` | TwlSDK FS | `(file)`: clears the links, the archive and the status of a file object. Every user of the file functions calls it first | likely |
| 0x02081154 | `FS_OpenFileEx` | TwlSDK FS | `(file, path, mode)`: finds the archive of the path (0x02080b50), calls `FS_InitFile` and runs a command on the archive; returns whether it worked | likely |
| 0x020811a0 | `FS_CloseFile` | TwlSDK FS | `(file)`: the last call on an open file in `NNS_FndGetArchiveFileByName` and in the SDK's own loaders | likely |
| 0x0208122c | `FS_ReadFile` | TwlSDK FS | `(file, dest, size)`: returns the number of bytes, or -1. The overlay loader (0x020864fe-0x02086852) calls it after each call of 0x02081214, which would be the seek | likely |
| 0x020812a8 | `FS_OpenFile` | TwlSDK FS | `(file, path)`: `FS_OpenFileEx` with mode 1 | likely |
| 0x020826f0 | `GX_DispOn` | TwlSDK GX | Sets the flag at 0x020AEA34 and restores DISPCNT bits 16–17 from 0x0213E224, selecting mode 1 when the saved mode is zero. Overlay 2 then enables the sub display separately. | verified |
| 0x02082688 | `GX_VBlankIntr` | TwlSDK GX | Enables or disables DISPSTAT bit 3 at 0x04000004 and returns its previous mask. | verified |
| 0x0208272c | `GX_SetGraphicsMode` | TwlSDK GX | `(dispMode, bgMode, bg0Is3d)`: DISPCNT bits 16-17, 0-2 and 3; the display mode is written as 0 while a flag of the library is clear, and kept in a variable | verified |
| 0x02082778 | `GXS_SetGraphicsMode` | TwlSDK GX | `(bgMode)`: bits 0-2 of the sub screen's DISPCNT | verified |
| 0x0208278c | `GXx_SetMasterBrightness_` | TwlSDK GX | `(reg, brightness)`: writes 0, `0x4000 \| n` or `0x8000 \| -n` to a `MASTER_BRIGHT` register | verified (code); likely (name) |
| 0x02082888 | `G2x_SetBlendAlpha_` | TwlSDK GX | `(reg, plane1, plane2, ev1, ev2)`: one 32-bit write of `BLDCNT` (alpha blending, 0x40) and `BLDALPHA` | verified (code); likely (name) |
| 0x020828a4 | `G2x_SetBlendBrightness_` | TwlSDK GX | 152 calls. Writes the plane mask with 0x80 for nonnegative levels or 0xC0 for negative levels to BLDCNT and the magnitude to BLDY. Leaves BLDALPHA intact. | verified behavior, likely name |
| 0x020828c0 | `G2x_SetBlendBrightnessExt_` | TwlSDK GX | `(reg, plane1, plane2, ev1, ev2, brightness)`: `BLDALPHA`, `BLDCNT` with brightness up (0x80) or down (0xC0) by the sign, and `BLDY` | verified (code); likely (name) |
| 0x02082930 | `G3i_PerspectiveW_` | TwlSDK GX | `(fovySin, fovyCos, aspect, near, far, scaleW, load, mtx)`: `MTX_PerspectiveW` into `mtx` (or a local when NULL) and, with `load`, `MTX_MODE` 0 and `G3_LoadMtx44` | verified (code); likely (name) |
| 0x02082964 | `G3i_OrthoW_` | TwlSDK GX | Four calls. Build a projection with 0x0203d750 and optionally select matrix mode 0 and call `G3_LoadMtx44`. At 0x0202036e the panel supplies bounds 0, 192, 0, 256, −1024 and 1024, W scale 1024, load enabled and a null output. | verified behavior, likely API name |
| 0x0208299c | `G3i_LookAt_` | TwlSDK GX | `(camPos, camUp, target, load, mtx)`: `MTX_LookAt` and, with `load`, `MTX_MODE` 2 and `G3_LoadMtx43` | verified (code); likely (name) |
| 0x02082a30, 0x02082a44, 0x02082a58, 0x02082a6c | `G3_LoadMtx44`, `G3_LoadMtx43`, `G3_MultMtx43`, `G3_MultMtx33` | TwlSDK GX | `(mtx)`: write geometry command 0x16, 0x17, 0x19 or 0x1A to `GXFIFO` and send the 16, 12, 12 or 9 words of the matrix | verified |
| 0x02082a80 | `G3X_Init` | TwlSDK GX | Clears the geometry FIFO and sets `DISP3DCNT`, `GXSTAT`, the matrix stacks, the clear color and depth, the fog, the priority of BG0, the edge, fog and shininess tables and the default polygon and texture attributes | verified |
| 0x02082b38 | `G3X_Reset` | TwlSDK GX | Waits for the geometry engine, acknowledges the error bits of `GXSTAT` and `DISP3DCNT`, resets the matrix stacks and the default polygon and texture attributes | verified |
| 0x02082ba4 | `G3X_InitMtxStack` | TwlSDK GX | Reads the levels of the projection and position stacks, pops them and loads the identity. `G3X_Init` calls it; `G3X_Reset` calls its twin at 0x02082c08 | likely |
| 0x02082c5c | `G3X_SetFog` | TwlSDK GX | `(enable, mode, shift, offset)`: `DISP3DCNT` bits 7, 6 and 8-11, and `FOG_OFFSET` | verified |
| 0x02082cf8 | `G3X_SetClearColor` | TwlSDK GX | `(color, alpha, depth, polygonId, fog)`: `CLEAR_COLOR` and `CLEAR_DEPTH` | verified |
| 0x02082dd0 | `G3X_SetDisp1DotDepth` | TwlSDK GX | `(w)`: `DISP_1DOT_DEPTH` = `(w >> 9) & 0x7FFF` | verified |
| 0x02082e98–0x020830f8 | `G2_GetBG0ScrPtr` through `G2_GetBG3ScrPtr` and their `G2S_` counterparts | TwlSDK G2 | Alternating main and sub helpers read BG0CNT–BG3CNT at 0x04000008–0x0400000E and 0x04001008–0x0400100E. Screen blocks use 2 KiB steps for tile maps and 16 KiB steps for bitmaps. | verified |
| 0x020830f8–0x02083250 | `G2_GetBG0CharPtr` through `G2_GetBG3CharPtr` and their `G2S_` counterparts | TwlSDK G2 | BG control bits 2–5 select 16 KiB character blocks. Main adds DISPCNT bits 24–26 in 64 KiB steps. The [address replay](shift.md#display-target-addresses) checks mode-dependent null results. | verified |
| 0x02083250–0x02083350 | `GX_LoadBGPltt`, `GXS_LoadBGPltt`, `GX_LoadOBJPltt`, `GXS_LoadOBJPltt` | TwlSDK GX | Add a byte offset to 0x05000000, 0x05000400, 0x05000200 or 0x05000600. With DMA disabled, all four use `MIi_CpuCopy16`. | verified [palette copies](shift.md#palette-and-screen-copies) |
| 0x02083350, 0x02083390 | `GX_LoadOAM`, `GXS_LoadOAM` | TwlSDK GX | Copy to 0x07000000 or 0x07000400 plus byte offset. Both choose `MIi_CpuCopy32` for sizes up to 0x30 or a disabled DMA channel at 0x020AEA38. | verified |
| 0x020833d0, 0x0208340c | `GX_LoadOBJ`, `GXS_LoadOBJ` | TwlSDK GX | Add a byte offset to 0x06400000 or 0x06600000. Both use the same DMA selector and 0x30 threshold as the OAM pair. | verified [tile copies](shift.md#palette-and-screen-copies) |
| 0x02083448–0x02083668 | `GX_LoadBG0Scr` through `GX_LoadBG3Scr` and their `GXS_` counterparts | TwlSDK GX | Each pair calls the corresponding G2 or G2S screen address helper, adds the destination offset and copies the requested bytes. | verified [screen copies](shift.md#palette-and-screen-copies) |
| 0x02083668–0x02083888 | `GX_LoadBG0Char` through `GX_LoadBG3Char` and their `GXS_` counterparts | TwlSDK GX | Each main/sub pair calls the matching G2/G2S character pointer helper. The CPU path adds the byte offset and calls `MIi_CpuCopy32`. | verified [tile copies](shift.md#palette-and-screen-copies) |
| 0x02083888, 0x020838e8, 0x02083934 | `GX_BeginLoadBGExtPltt`, `GX_LoadBGExtPltt`, `GX_EndLoadBGExtPltt` | TwlSDK GX | Reset the main BG extended palette bank, use VRAM E, F, G or F+G, then restore the saved mask at 0x0213E23C. G alone subtracts 0x4000 from the offset. | verified |
| 0x02083960, 0x02083990, 0x020839d8 | `GX_BeginLoadOBJExtPltt`, `GX_LoadOBJExtPltt`, `GX_EndLoadOBJExtPltt` | TwlSDK GX | Reset the main OBJ extended palette bank, copy to 0x06890000 (F) or 0x06894000 (G) plus offset, then restore the mask from 0x0213E230. | verified |
| 0x02083a04, 0x02083a14, 0x02083a58 | `GXS_BeginLoadBGExtPltt`, `GXS_LoadBGExtPltt`, `GXS_EndLoadBGExtPltt` | TwlSDK GX | Reset the sub BG extended palette bank, use VRAM H at 0x06898000 plus the byte offset and restore the bank from 0x0213E228. | verified |
| 0x02083a80, 0x02083a90, 0x02083ad4 | `GXS_BeginLoadOBJExtPltt`, `GXS_LoadOBJExtPltt`, `GXS_EndLoadOBJExtPltt` | TwlSDK GX | Begin clears bit 31 of sub DISPCNT and saves the bank. Load copies to 0x068A0000 + offset by DMA or with `MIi_CpuCopy32`. End restores bank I (`VRAMCNT_I` = 0x83). | verified |
| 0x02083afc, 0x02083c2c | `GX_BeginLoadTex`, `GX_BeginLoadTexPltt` | TwlSDK GX | Call `GX_ResetBankForTex` and `GX_ResetBankForTexPltt` respectively. Save the returned masks at 0x0213E258 and 0x0213E250 and look up transfer addresses in 4 KiB units. | verified |
| 0x02083b34, 0x02083bfc, 0x02083c4c, 0x02083c94 | `GX_LoadTex`, `GX_EndLoadTex`, `GX_LoadTexPltt`, `GX_EndLoadTexPltt` | TwlSDK GX | Loads use the bases at 0x0213E248 and 0x0213E24C. Textures can split at the boundary stored at 0x0213E260. Both end routines restore the saved banks and clear the transfer state. | verified |
| 0x02083d54, 0x02083ea4 | `GX_SetBankForBG`, `GX_SetBankForOBJ` | TwlSDK GX | Store the main BG and OBJ masks at 0x0213E266 and 0x0213E268. Startup selects A and B, writing 0x81 and 0x82 to VRAMCNT_A and VRAMCNT_B. | verified |
| 0x020842c8, 0x02084680 | `GX_SetBankForLCDC`, `GX_DisableBankForLCDC` | TwlSDK GX | The setter adds banks to the mask at 0x0213E264 and calls 0x02083CC0 to write 0x80 to the selected VRAMCNT registers. The disable path passes the mask address to 0x02084534, which clears the mask and selected registers and returns the previous mask. | verified |
| 0x020842e0, 0x0208433c | `GX_SetBankForSubBG`, `GX_SetBankForSubOBJ` | TwlSDK GX | Store the sub BG and OBJ masks at 0x0213E276 and 0x0213E278. Startup selects banks C and D, writing 0x84 to both VRAMCNT_C and VRAMCNT_D. | verified |
| 0x020843d0 | `GX_SetBankForSubOBJExtPltt` | TwlSDK GX | Store the mask at 0x0213E27C. With 0x100, set sub DISPCNT bit 31 and write 0x83 to VRAMCNT_I. Called by `GXS_EndLoadOBJExtPltt` and the NTBG gradient writer. | verified |
| 0x02084444–0x02084534 | `GX_ResetBankFor*` | TwlSDK GX | Eleven wrappers pass a halfword address to 0x02084424. It clears that slot, adds its previous mask to LCDC, calls 0x02083CC0 and returns the mask. Relative to 0x0213E264, main BG and OBJ are at +2 and +4, texture, texture palette and clear image at +8 through +12, main extended palettes at +14 and +16, and sub BG, OBJ and extended palettes at +18 through +24. The four extended palette wrappers also clear DISPCNT bit 30 (BG) or 31 (OBJ) on the corresponding engine. | verified |
| 0x02085128, 0x020851d8 | `MATH_InitCRC32TableRev`, `MATH_CalcCRC32` | TwlSDK MATH | Builds 256 words by eight right shifts and conditional polynomial XORs per entry. The calculator starts with all bits set, calls 0x02085180 and complements the result | verified |
| 0x02088e9c, 0x02088ef0, 0x02089060 | `func_02088e9c`, `func_02088ef0`, `func_02089060` | TwlSDK MI | The [title replay](formats/nclr.md#title-dma) exercises a word fill, a synchronous word copy and a copy that returns with DMA pending. Each calls the register writer in ITCM at 0x01FF9B54. | verified behavior, exact internal names open |
| 0x0208910c | `MI_WaitDma` | TwlSDK MI | With IRQs masked, polls bit 31 at 0x040000B8 + 12 times the channel number. The channel zero branch then writes 0, 0 and 0x81400001 to the three channel registers. Both palette waits use channel 1. | verified channel 1, channel zero by inspection |
| 0x02089494 | `MIi_CpuClear16` | TwlSDK MI | `(data, dest, size)`: stores a 16-bit value every two bytes | verified |
| 0x020894ac | `MIi_CpuCopy16` | TwlSDK MI | `(src, dest, size)`: 16-bit copy loop | verified |
| 0x020894c8 | `MIi_CpuClear32` | TwlSDK MI | `(data, dest, size)`: 32-bit fill loop | verified |
| 0x020894dc | `MIi_CpuCopy32` | TwlSDK MI | `(src, dest, size)`: 32-bit copy loop | verified |
| 0x020894f4 | `MIi_CpuSend32` | TwlSDK MI | `(src, dest, size)`: writes every source word to the same destination address | verified |
| 0x0208950c | `MIi_CpuClearFast` | TwlSDK MI | `(data, dest, size)`: fills 32 bytes per step from eight registers, then word by word | verified |
| 0x02089558 | `MIi_CpuCopyFast` | TwlSDK MI | `(src, dest, size)`: copies 32 bytes per step, then word by word | verified |
| 0x02089590, 0x020895ac, 0x020895d0 | `MI_Copy36B`, `MI_Copy48B`, `MI_Copy64B` | TwlSDK MI | `(src, dest)`: copy exactly 36, 48 or 64 bytes | verified |
| 0x020895fc | `MI_CpuFill8` | TwlSDK MI | `(dest, value, size)`, byte fill that handles odd addresses with halfword writes | verified |
| 0x02089774 | `MI_CpuCopy8` | TwlSDK MI | `(src, dest, size)`: byte copy for any alignment that merges an odd first or last byte into a 16-bit write, like `MI_CpuFill8` | verified |
| 0x02089ef0 | `MI_UncompressLZ8` | TwlSDK MI | Expands a stream by literal bytes and back references. Header bits 8-31 give the output size and the low nibble selects the extended length format. Writes one byte at a time | verified |
| 0x0208a4a0, 0x0208a584 | `RTC_GetDate`, `RTC_GetDateTime` | TwlSDK RTC | Synchronous reads of a calendar date alone or with a time. Used to date events and downloads | likely |
| 0x0208a924, 0x0208a99c, 0x0208a9e0, 0x0208aab4 | `RTC_ConvertDateToDay`, `RTC_ConvertDateTimeToSecond`, `RTC_ConvertDayToDate`, `RTC_ConvertSecondToDateTime` | TwlSDK RTC | Paired calendar conversions using days since 2000 and 64-bit seconds. `Save_WriteDownload` adds 86,400 seconds for a one-day expiry | verified |
| 0x0208b9fc | `TP_Init` | TwlSDK TP | Initializes the panel state once and registers the channel 6 callback at 0x0208B890. | likely |
| 0x0208ba40, 0x0208babc | `TP_GetUserInfo`, `TP_SetCalibrateParam` | TwlSDK TP | Reads two calibration points from 0x02FFFC80 + 0x58, then sets offsets, scales and reciprocals for both axes. | likely |
| 0x0208bb5c, 0x0208bbbc | `TP_RequestSamplingAsync`, `TP_WaitRawResult` | TwlSDK TP | Requests a sample on channel 6. The wait checks error bit 0 and copies four halfwords on success. | likely |
| 0x0208be8c | `TP_GetCalibratedPoint` | TwlSDK TP | Preserves contact and validity, transforms both axes and clamps to 0–255 and 0–191 when calibration is enabled. | verified |
| 0x0208c43c | `PM_GoSleepMode` | TwlSDK PM | Runs callbacks around the wait, saves interrupt state and passes the trigger flags and combined key logic and mask to 0x0208C168. The lid handlers and notice loops pass (12, 0, 0). | verified behavior, likely name and parameter roles |
| 0x0208c988 | `STD_CopyString` | TwlSDK STD | `(dest, src)`: copies up to the terminator and returns `dest`. The first of a block of string functions (up to 0x0208cd20) that has size-limited copies and concatenations returning the length of the source; the SDK's FS code uses them for its paths | likely |
| 0x0208cac4 | `STD_GetStringLength` | TwlSDK STD | Counts bytes up to the first NUL. Aligns the pointer and tests words using 0x7f7f7f7f. Called by four neighbors in this block and twice by the [marker search](#card-panel-statistics). | verified behavior, likely name |
| 0x0208cbbc | `STD_CompareString` | TwlSDK STD | `(a, b)`: compares a word at a time once aligned and returns the difference of the first two bytes that differ. Same block | likely |
| 0x0208e00c | `WM_GetConnectedAIDs` | TwlSDK WM | Reads the low 16 bits of SDK work +0x14C with interrupts disabled. The send path passes this mask to request 15. | verified behavior, likely name |
| 0x0208e070 | `WM_SetIndCallback` | TwlSDK WM | Installs callback 4 at SDK work +0xC8. The dispatch at 0x0208DD50 selects that pointer for indication 0x80. | verified behavior, likely name |
| 0x0208e4dc, 0x0208e528 | `WM_Enable`, `WM_Disable` | TwlSDK WM | The first wrapper passes zero as the extra argument to 0x0208E4E8. The two paths issue requests 3 and 4. Names at 0x020A91FC and 0x020A9220. | verified |
| 0x0208e550, 0x0208e578, 0x0208e5f0 | `WM_PowerOn`, `WM_PowerOff`, `WM_Reset` | TwlSDK WM | Requests 5, 6 and 1 with no extra arguments. Names at 0x020A922C, 0x020A9238 and 0x020A9248. | verified |
| 0x0208e640 | `WM_SetParentParameter` | TwlSDK WM | The call at 0x0200C306 submits the parent parameters as request 7. Its callback starts the parent on success. | verified behavior, likely name |
| 0x0208e73c, 0x0208e748 | `WM_StartParent`, `WM_EndParent` | TwlSDK WM | Requests 8 and 9. The start wrapper selects argument 1. Names at 0x020A927C and 0x020A92FC. | verified |
| 0x0208e770, 0x0208e8c8 | `WM_StartScan`, `WM_EndScan` | TwlSDK WM | Requests 10 and 11. The first accepts states 2, 3 and 5 and checks the channel against 1–14. Names at 0x020A928C and 0x020A929C. | verified |
| 0x0208e974, 0x0208ecc4 | `WM_Disconnect`, `WM_EndMP` | TwlSDK WM | Requests 13 and 16. The [child shutdown path](#connection-and-task-retirement) sends 16 first, then 13 with mask 1. Names at 0x020A92C8 and 0x020A92F0. | verified |
| 0x0208e9fc | `WM_DisconnectChildren` | TwlSDK WM | The name at 0x020A92D8 and the call at 0x0200C80C agree. Accepts states 7 and 9 and submits request 13 with a peer mask. | verified |
| 0x0208ebf4 | `WM_SetMPDataToPortEx` | TwlSDK WM | Checks states 9 and 10, validates the buffer and length, flushes the range and issues [request 15](#sending-and-peer-disconnection) with seven arguments. | verified behavior, likely name |
| 0x0208ee34 | `WM_StartDataSharing` | TwlSDK WM | Clears 0x820 bytes and sets up the port, player mask and ring of shared packets. Called from main at 0x0200C992 and overlay 6 at 0x021BDBE2. | verified behavior, likely name |
| 0x0208f840 | `WM_SetEntry` | TwlSDK WM | The `KT_NET_ADHOC_SetEntryState` diagnostic at 0x020A9058 leads to request 33 with a single argument and callback 7. | verified behavior, likely name |
| 0x02093124, 0x02093170 | `memcpy`, `memset` | MSL | Copy bytes or fill with the low byte of the value (helper at 0x020931ec). Both return the original destination | verified |
| 0x020949c4, 0x020949ec | `rand`, `srand` | MSL | `seed = seed * 1103515245 + 12345`, returning `(seed >> 16) & 0x7FFF`; and the store of the seed | verified |
| 0x02094b00 | `strlen` | MSL | Counts the bytes before the terminator | verified |
| 0x02094b14 | `strcpy` | MSL | `(dest, src)`: copies a word at a time once aligned (terminator test with 0x01010101 and 0x80808080) and returns `dest` | verified |
| 0x02094b8c | `strncpy` | MSL | `(dest, src, n)`: copies at most `n` bytes and fills the rest with zeros | verified |
| 0x02094bc0 | `strcat` | MSL | Finds the end of `dest` and copies `src` there | verified |
| 0x02094be4 | `strcmp` | MSL | Difference of the first two bytes that differ, a word at a time once aligned | verified |
| 0x02094ca0 | `strncmp` | MSL | The same over at most `n` bytes | verified |
| 0x02094cc8, 0x02094cf0 | `strchr`, `strrchr` | MSL | First and last occurrence of a byte; looking for 0 finds the terminator | verified |
| 0x02094d20 | `strcspn` | MSL | Builds a 256-bit set from the second string and counts the leading bytes of the first that are not in it | verified |
| 0x02094d9c | `strstr` | MSL | First occurrence of the second string in the first; NULL when there is none | verified |
| 0x020986ec | `_fflt` | ARM runtime | Signed integer to single precision. Counts leading zeroes to normalize the magnitude, then packs the exponent and sign. | verified |
| 0x0209877c | `_ll_mod` | ARM runtime | Signed remainder. The RTC caller at 0x0208AAE6 takes seconds within a day using divisor 86,400. | verified |
| 0x0209878c | `_ll_sdiv` | ARM runtime | Signed quotient. The same caller divides by 86,400 at 0x0208AAFA and passes the day count to `RTC_ConvertDayToDate`. | verified |
| 0x0209893c | `_ll_udiv` | ARM runtime | Unsigned quotient. The game formatter divides a magnitude by ten at 0x02007BD8. | verified |
| 0x02098948 | `_ull_mod` | ARM runtime | Unsigned remainder. The library formatter takes a digit at 0x02093820 and the quotient at 0x0209382E. | verified |
| 0x02098984 | `_ull_mul` | ARM runtime | Low 64 bits of a product. The game formatter multiplies the quotient by ten at 0x02007BE4. See [the symbol choice](#64-bit-integer-arithmetic). | verified operation |
| 0x02098d94 | `_ffix` | ARM runtime | Single precision to signed integer. Shifts the significand by the exponent and restores the sign after truncation. | verified |
| 0x020992b4, 0x020994e4 | `_fadd`, `_fsub` | ARM runtime | Single precision addition and subtraction. The signs select the operation on the aligned significands. All four float helpers match [the compiler's calls](../src/ov029/race_gauge.c). | verified |

The three `CARD_` names rest on the calling pattern in `RomFile_Read` (get a lock ID, lock,
read, unlock, release), which is how a ROM read is done with the SDK, and the `FS_` names on
calling sequences too (init, open, read, close). The game calls both the C library's string
functions and the SDK's (`strcmp` in `pac_path.c`, `STD_CompareString` in `script_obj3d.c`).
Prototypes, written by hand from the above, are in `libs/twl/include/`, `libs/nnsys/include/`
and `libs/msl/include/`.

### 64-bit integer arithmetic

The five ARM entries above share three delinked functions. The signed
pair selects a remainder or quotient with bit 0 of r4 and keeps the
result sign in bit 31. The unsigned pair sets r4 to zero for division
or one for remainder. Both pairs reach the same long division loop at
0x02098800. Each takes the dividend in r0:r1 and the divisor in r2:r3,
low word first, and returns both words in r0:r1. A zero divisor leaves
the dividend intact at all four entries.

When both operands fit in 32 bits the signed pair calls `_s32_div_f`
and sign-extends the result. For −2,147,483,648 divided by −1 this
returns **−2,147,483,648**. The adjacent inputs −2,147,483,649 and
−2,147,483,647 give positive quotients. The former goes through long
division. The unsigned pair calls `_u32_div_f` + 8 when both high words
are zero, skipping its zero check.

The multiply uses `umull` for the low words and two `mla` instructions
for the cross products. Signed and unsigned multiplication give the
same low 64 bits. [Thumb compiler probes](toolchain.md#integer-runtime-symbols)
distinguish the names. The map uses `_ull_mul` for the formatter's
unsigned quotient. Whether the original linker also exposed `_ll_mul`
at that address remains open.

The [linked check](../tools/check_format.py) runs 18 × 18 operand pairs
at each entry. It checks both result words and records the 32-bit calls
with their arguments. The five entries have 191 direct calls in the
relocation files for main and overlays 6, 14, 29, 31 and 32. The check
executes the entries directly and follows [decimal conversion](#formatted-output)
through the game formatter. Other callers above were inspected statically.

### Slot-2 serial link

The 39 ARM entries between the formatter and the Thumb task lists form
two adjacent layers. The ten `Slot2Serial_` functions occupy 908 bytes
at 0x02007D24–0x020080B0. The 29 `KtNetSio_` functions occupy 5,640 bytes
at 0x020080B0–0x020096B8. All ends are exclusive. **Verified** describes the
behavior below. The names describe the operations. The exact accessory,
original API names and ownership of both layers remain **open**.

The split follows the relocations in [main](../config/eur/arm9/relocs.txt).
Twelve loads in the driver reference `sSlot2Serial`. Eleven in the packet
layer reference `sKtNetSio`. Only the packet layer calls the driver, at
nine sites. It also loads 43 distinct diagnostic strings at 0x020A8494
through 0x020A8B38, 38 with the `KT_NET_SIO:` prefix. The variadic
`KtNetSio_Log` stub saves and discards its arguments. The strings describe
send and receive phases, ACKs and retries even though the stub prints nothing.

Ten Thumb calls and one function pointer from outside this stretch reach
seven entries. No overlay relocation targets the stretch directly.

| Target | Sites in main | Effect |
| --- | --- | --- |
| `KtNetSio_GetContext` | 0x02011B52 | Returns the pointer in `sKtNetSio` at 0x020B46EC. The caller writes error 1 when bit 0 of its own flags is set. |
| `KtNetSio_Init` | 0x02011A68 | Allocates 0x3D0 bytes, retains four callbacks and selects mode 3 through 0x0200CEE0. Duplicate initialization returns −1. A failed probe frees the new context. |
| `KtNetSio_TryClose` | 0x020118F2 | Can return zero while waiting for the close exchange. On completion it releases the driver lock ID, frees the context, selects mode 0 and returns one. |
| `KtNetSio_RequestSend` | 0x020117D2 | Accepts a ready sender's buffer up to 768 bytes and records its address. Rejects a null pointer, a busy or closed session and a larger size. |
| `KtNetSio_IsSendable` | 0x0201179C | Checks the serial flag before reading the ready word at context +0x3A8. |
| `KtNetSio_Update` | 0x02011806, 0x020118CA, 0x020118EE and pointer at 0x020118E4 | Resumes a deferred transmission and tests elapsed time. |
| `KtNetSio_GetError` | 0x020101AC, 0x02011B5C | Reads the first context word, returning zero for a null pointer. |

#### Serial registers and interrupts

The [startup gate](code_progress.md#overlay-2-startup-logos) and this
link use the same Slot-2 probes. `KtNetSio_Init` checks presence through
0x02091F14. The probe compares the module word at 0x02FFFC30 with the
halfword at 0x080000BE if byte 0x080000B2 is 0x96, or 0x0801FFFE otherwise.
A mismatch sets bit 1 of 0x02FFFC35. `Slot2Serial_Init` then passes 0x18
to 0x02091ECC. Bits 8–12 select the primary ID. Bit 15 blocks the three
alternate IDs, even when all three equal 0x18. Zero and 0xFFFF are invalid
module words.

The 16 bytes at 0x020A8484 hold the callback, queued byte count, saved
timing, 16-bit lock ID and 16-bit initialized flag. Only the ID starts
nonzero (0xFFFD). The driver acquires the cartridge bus, saves the low
two bits of `EXMEMCNT` and sets them to 2. Each access in the check holds
the lock at 0x02FFFFE8. Unlock restores the timing and returns bus ownership
to the other processor. Configuration writes the following bytes in order.

| Offset from 0x0A000000 | 3 | 0 | 1 | 3 | 2 | 4 | 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Value | 0x83 | 1 | 0 | 3 | 0xC7 | 0x22 | 7 |

The driver installs `Slot2Serial_HandleIrq` in IRQ slot 13. It reads offset
2 until the cause is outside the three values below, then calls 0x02092380.
The packet callback at 0x02008108 ignores a missing context or a nonzero
error. Release runs the configuration sequence again and returns the ID.
The initialized flag and IRQ vector survive release.

| Cause | Driver | Packet callback |
| --- | --- | --- |
| 0xC2 | Clears the queued count and passes 0 | Writes the remaining bytes at offset 0, up to 16 queued bytes. Asks for another packet when the previous one is exhausted. |
| 0xC4 | Passes 1 | Enables receive interrupts with 7 at offset 1. Reads at most 32 bytes while bit 0 at offset 5 is set. |
| 0xCC | Writes 6 at offset 1 before passing 1 | Follows the same receive path, including the write of 7. |

#### Packet exchange

`KtNetSio_BuildPacket` clears 16 bytes. The little-endian first halfword
packs the index in bits 0–9, kind in 10–11 and payload length in 12–15.
Up to 12 data bytes follow. The final halfword is the complemented CRC
of the first 14 bytes, including zero padding. Both packet construction
and validation call 0x0200ED38 with start 0 and end 14. The calculation
starts at 0xFFFF and uses polynomial 0x1021.

* Kind 0 carries a fragment at offset `12 * index` in the receive buffer.
  The two 32-bit flag words cover up to 64 fragments.
* Kind 1 carries two 16-bit range limits and those two flag words.
  With fragments 31, 32 and 63 omitted from a 768-byte message, the
  receiver reports indices 0 through 62 and words 0x7FFFFFFF and 0x7FFFFFFE.
  The retry copies just the flags, retaining the sender's range 0 through 63.
  Only those three fragments are sent again.
* Kind 2 uses a four-byte payload. Command 3 signals readiness, 1 ends
  the data phase, 2 releases the completed message to the receive callback
  and 0 starts closure. A complete ACK alone does not deliver the message.

Run the [linked check](../tools/check_slot2_serial.py) with Unicorn 2.1.4.

```sh
ninja sha1 shift
python tools/check_slot2_serial.py build/eur build/eur/shift
```

The check reaches all 39 entries. It exercises 13 module combinations,
allocation failure, five initialization guards, a wrong lock owner and
the FIFO limits. Two isolated ARM9 instances exchange 31 and 768 bytes.
Both use the IRQ vector installed by the linked OS code and the callback
pointers loaded from 0x02011AA4. The test supplies cartridge bytes, serial
register inputs, IRQ invocations, clock values and heap storage. It stops
at the game's message and event callbacks. Physical signaling, the accessory
model and an in-game session remain untested.

The sixteenth consecutive invalid packet sets error 3. A valid Ready
packet clears the preceding count. Eight incomplete ACKs for the same
missing fragment set error 4. With the default timeout of 5,000, the
linked tick conversion keeps the session open at 2,618,281 elapsed ticks
and sets error 2 one tick later in receive phase 0.

### Frame task manager

All 15 Thumb functions in [task.c](../src/main/task.c) link from C.
The 0x3C0-byte range includes 954 bytes of code and three two-byte
alignment gaps. The object also supplies the twelve masks at 0x020A8B64
and the 0x4F4 bytes of task state at 0x020B46F0. The [eight interior loads](dsd_fixes.md#frame-task-manager)
are part of the 38 matching code relocations.

`Game_Init` installs the game's heap callbacks after `Task_Init` clears
the manager and sets the serial to 1. Each of the twelve groups has
two [0x30-byte list heads](../include/task.h) and a pause mask.
A separate list collects retired tasks. The main loop and the
[save notices](code_progress.md#save-and-wi-fi-notices) call `Task_RunFrame`.

All four direct callers pass the same 64-bit options in r1 and r2
to `Task_Alloc` and `Task_Register`. Only the size reaches the heap.
The high byte selects a one-based group. Zero also selects group 7.
The two level bits start at bit 20.

| Caller | Bytes | Group | Level | Update | End |
| --- | --- | --- | --- | --- | --- |
| 0x0200EED0 | 0x5C | 5 | 2 | 0x0200EE3C | 0x0200EE78 |
| 0x0200F91C | 0x4B4 | 5 | 2 | 0x0200F814 | 0x0200F8C0 |
| 0x020119D0 | 0x87C | 5 | 2 | 0x02011750 | 0x0201191C |
| 0x02014830 | 0x4828 | 7 | 0 | 0x02014204 | 0x0201431C |

Registration normally queues the task and assigns
`(serial << 28) | (address >> 4)` as its 64-bit ID. Bit 32 inserts it
immediately and keeps its previous ID. Before dispatch, the manager
moves pending tasks into ascending order by the high byte of the flags.
New entries precede older ties. A paused group still receives pending
tasks. A task with either bit in 0x30 set skips its update.

Overlay 6 calls `Task_RetireThrough` at 0x02152080 and 0x021A3A58.
This retires tasks at or below the requested level. A child can refuse
event 0xFFFF0000 and leave its parent to retry on the next update.
The wildcard handler only sees ordinary events. Once the last child
has detached, retirement clears the ID and queues the task for release.
At the end of the frame, flag 0x8000 lets the end callback postpone
release by returning 1. Flag 0x4000 keeps the storage after removal.

Run the [linked check](../tools/check_tasks.py) with Unicorn 2.1.4.

```sh
python tools/check_tasks.py build/eur build/eur/shift
```

The check compares all 25 heads and their guards, six pause settings,
callback order, serial wrap, message propagation and deferred retirement.
It runs all four callers up to the instruction after registration with
the linked heap. With an exhausted heap all four return zero. The allocation
counter still advances while the serial stays unchanged.
The test substitutes the network end callbacks and executes the original
free callback. Network setup, live traffic and the field at task offset
0x28 remain open.

### Ad-hoc wireless helpers

The ad-hoc block starts at 0x02009A78, before the first reference to
`kt_net_adhoc.c`. In [main's relocations](../config/eur/arm9/relocs.txt)
the nine entries through 0x02009CB0 have 145 direct Thumb calls.
Seven come from the nine functions themselves. The other 138 come
from 0x02009CC4–0x0200CA40. The linked branch instructions agree with
all 145 targets. The nine functions account for 584 bytes plus four
alignment bytes. Their authorship remains open.

The literal at 0x02009A98 points to the `ADHOC:STATUS` format at
0x020A8BAC. The function writes the requested status at offset 0
and copies it to +8 for signed values below 5. The diagnostic sink
at 0x02009A9C has 96 call sites. It saves the argument
registers on the stack and returns without printing. The error path
at 0x02009AA4 loads target and API error formats at 0x02009B14 and
0x02009B18. It passes event 9 and two halfwords to 0x02009B1C,
which loads the user callback format at 0x02009B40 and calls the
function at +0xD0 when present.

The [linked check](../tools/check_adhoc.py) exercises all 110 functions
between 0x02009A78 and 0x0200CA40, 38 game functions from 0x0200ED48
through 0x0200F404 and 18 WM entries. The wireless block and WM
remain in their original objects. Of the 38 game functions, [26 link
from C](#ad-hoc-game-code-in-c). In main, 583 Thumb calls and 31
pointers target the 166 entries. Overlay 6 adds twelve Thumb calls
to WM and ARM calls at 0x02157108 and 0x0215879C to the parent data
writer and reader. These counts agree with the extracted instructions
and pointers. Callback table entries 18 and 21 have no observed
request site. Direct probes verify their error handling and the
optional handler call from entry 21.

Run with Unicorn 2.1.4 after building the requested links.

```sh
python tools/check_adhoc.py build/eur build/eur/shift
```

The check covers all nine entries, including allocation failures,
cleanup with empty and partially populated slots and the two scan
result bytes at +0xC0. Starting with an initialized but disabled
SDK and a supplied context, it follows requests 3 and 5 through
the callbacks at 0x0200B0F0 and 0x0200B1C0. The latter is entry 2 of
`sKtNetAdHocCallbacks` at 0x020A9098. Its SDK slot is 5. For target
state 3, 0x0200A398 reads the requested channel from +0x32 of the
original parent parameters.
With mask 0x044B at 0x02FFFCFA, channel 7 goes straight to setup.
Channel 0 or the unavailable channel 6 triggers measurement.

The SDK records the callback at 0x0200B374 and prepares request 30
for channels 1, 2, 4, 7 and 11 in order. With synthetic readings
89, 27, 27, 42 and 27 the minimum at +0x26 falls from 101 to 27.
The channel mask at +0x24 ends at 0x040A. The selector at 0x02009D24
starts at the low nibble of 0x02FFFC3C, scans set bits with wraparound
and returns a one-based channel. Starting at bit 4 picks channel 11.
The check compares all 64 bytes of the resulting parent parameters
and the callback installed for request 7.

Without an initialized SDK, or with a channel mask of zero or 0x8000,
0x02009CC4 returns −2. A pending operation with a usable mask returns
−1. Both paths record the error and deliver event 9. The test stops
the outgoing calls at 0x0208DC2C and 0x0208DBB8 and supplies the
measurement replies. Radio traffic and a session between consoles
remain untested.

#### Parent startup and peer events

The same check follows the installed callbacks for requests 7, 8
and 14. It runs both measured starts and the fixed-channel start.
It supplies SDK state 7 before request 14, buffers and reply records.
All sends stop inside the emulator.

| Callback | Input | Result |
| --- | --- | --- |
| 0x0200B314 | Success for 7, target 3 | Clear the pending word, then issue request 8 with one argument equal to 1. A changed target cancels this step. |
| 0x0200B498 | Success for 8, event 0 at +8 | Set current and last status to 3, then call 0x0200C5F8 to issue request 14. |
| 0x0200BBA8 | Success for 14, subtype 10 at +4 | Clear the pending word, set +0x0C to 1 and set both +0x38 and +0x3C to 1 with +0x34 clear. |

The SDK writes 64 bytes for request 14. The first five words are
14, the buffer at +0x100, half the size at +0xF8, the buffer at
+0xFC and the size at +0xF4. With sizes 0x500 and 0x180 the record
contains 0x280 and 0x180. After seven zero words come 3, two
identical halfwords and eight zero bytes. The halfwords are 1 when
parent parameters +0x16 is zero and 0 when it is one.

Reply error 3 at any of the three steps triggers user event 9
with the request and error packed into one word. It preserves
target 3 and sets current status 5. Leaving the SDK in state 2
instead of 7 rejects request 14 locally. The error word at +0x1C
distinguishes the cases (−21008 for the replies, −11008 locally).

Request 8 keeps its callback for later events. Event 7 sets the
bit selected by the halfword at reply +0x10 in the mask at context
+0x20. When +0x104 points to a table, 0x0200A038 sets the first byte
of that 32-byte slot to 1, preserves the second byte and copies six
bytes from reply +0x0A and 24 from +0x14. Event 9 clears the bit and
only the first slot byte. Both paths notify the user callback, with
event 0 or 1 respectively, then call the optional handler. The check
uses slots 1 and 15 with and without a table. Event 2 decrements
+0x110 if nonzero. On reaching zero it sends user event 8 and
reloads from +0x114.

The last helper at 0x0200C9CC calls the SDK for request 15. Its
last literal at 0x0200CA3C points to `kt_net_adhoc_wmapi.c`. The
three filenames `kt_net_adhoc.c`, `kt_net_adhoc_call.c` and
`kt_net_adhoc_wmapi.c` have 11, 21 and 20 address loads in main.
The getter at 0x0200CA40 reads 0x020B4BE8, independent of the
wireless context at 0x020B4BE4 read by 0x0200A4D4. All 16 direct
Thumb calls to the new getter come from 0x0200EE02–0x02012848.
These observations support the [boundary](code_progress.md#current-map)
at 0x0200CA40. They leave the authorship of the preceding block open.

#### Child discovery and selection

For target 4, 0x0200C42C selects entry 11 of the callback table.
The SDK installs its value, 0x0200B5F5, for request 10. The 16-byte
request contains two halfwords (10 and the channel), a descriptor
pointer, a time limit and a six-byte address. Event 4 advances the
channel. The calls at 0x0200B5DA and 0x0200B5E6 send another scan
or end it with request 11, according to the byte at context +0xC0.

With mask 0x044B and a limit of one at +0x2F14, the check observes
channels 1, 2, 4, 7, 11, 1, 2, 4 and 7. Only skipped bits increment
the halfword at +0x22. After 16 skips it resets and the remaining
count at +0x2F10 drops to zero. A zero initial count allows repeated
scans until cancellation. A zero **override mask** behaves differently.
Channel 1 survives initialization. On the first advance the code
reports error −32011 and sends one more scan. The next reply produces
no request. Channel 14 passes the SDK check and 15 and 16 fail.

Event 5 searches the 32 slots by the six address bytes at reply +0x0A.
The check supplies separate reply and descriptor buffers and emulates
DMA channel 0. For a new address, the length at +0x36 must be nonzero
and the group at +0x3C must match the local group. A local value of
0xFFFFFFFF bypasses both conditions. The low bit at +0x43 still has
to be set. A matching address can refresh its slot even after a group
change. The refresh preserves the field at context +0x264 and the
32-byte name at +0x2A4, updates the length and 128-byte payload at
+0x6A4 and +0x700 and copies the 192-byte descriptor to +0x1700
plus 192 times the slot index. A withdrawal reduces a live timer to 14.

Bit 3 at +0x2F00 enables automatic selection of a new result, subject
to the optional filter at +0x2F18. A refresh skips the filter. The
mode 1 path at 0x02010290 calls `Link_StartAdHocScan`, which clears
this bit. The task then drives the manual list through `Task_RunFrame`.

| Frames since insertion | Timer | Result of a 16-byte read via 0x0200F074 |
| --- | --- | --- |
| 1 | 299 | Payload bytes 16–31 |
| 285 | 15 | Payload bytes 16–31 |
| 286 | 14 | Zeroes |
| 300 | 0 | Zeroes. The caller at 0x02010304 rejects the selection. |

`KtNetAdHoc_UpdateScanResults` decrements before testing visibility.
User event 2 reports the XOR of the old and new **16-bit** masks.
Removing slot 0 from a full list reports 1. Removing slots 1–30
then reports 0xFFFE. The caller at 0x020101C4 still returns 32
because `Link_GetAdHocListSize` returns the highest available index
plus one. Removing slot 31 drops the result to zero without an event.

#### Connection and task retirement

For manual selection of slot 1 through 0x02010304, the test suspends
the caller at `KtNetAdHoc_WaitForIdle` and runs the installed
callbacks on a separate stack. It resumes the caller only after the
pending request clears. Automatic selection of slot 0 leads to the
same requests. Both paths use synthetic SDK replies.

| Request | Observation |
| --- | --- |
| 11 | User event 3 carries the halfword 0 for a selection or 1 for cancellation. Only a selection proceeds to request 12. |
| 12 | The 40-byte record points to the chosen descriptor. Event 6 leaves the operation pending. Event 7 with association ID 3 sets status 4, sets the peer mask to 1 and delivers user event 4. |
| 14 | SDK state 8 accepts the same 64-byte layout as the parent in state 7. State 9 rejects it locally. Subtype 10 sets the active role to 2 for the child and 1 for the parent. |

The controls also cover event 26 clearing the pending request and
event 9 before and after the child is ready. Losing the connection
clears the peer mask, delivers events 5 and 9 and records −32100.
For both roles the installed port handlers forward a packet and an
empty read on ports 13 and 4. The parent sees peer 3 and the child
sees peer 0. A disconnect notifies both handlers.

A normal close starts with request 16. The parent then sends 9.
The child sends 13 followed by 1. A separate case requests task
retirement at 0x0200F2B4 while the simulated child is active.
On the next frame, `Link_UpdateAdHocTask` retires the task and
`Link_EndAdHocTask` waits through reset, power off and disable
(requests 1, 6 and 4). The check removes the SDK callback node as
the dispatcher would on successful disable. It observes one release
for each of the six supplied allocations and the task, an empty
retirement queue and no further calls on the next frame. Actual
radio traffic and teardown between consoles remain unverified.

#### Ad-hoc game code in C

The [game interface](../include/link_adhoc.h) links from three C units.
The first two are separated by a single 68-byte function. In the
following table, counts exclude six bytes of alignment in the first
unit and include the data pointer relocation in the third.

| Range | Unit | Functions | Code bytes | Relocations |
| --- | --- | ---: | ---: | ---: |
| 0x0200EFF8–0x0200F234 | [Discovery and recovery](../src/main/link_adhoc.c) | 15 | 566 | 43 |
| 0x0200F278–0x0200F3C0 | [Task controls and shutdown](../src/main/link_adhoc_control.c) | 9 | 328 | 30 |
| 0x0200F3C0–0x0200F404 | [Parent parameters](../src/main/link_adhoc_params.c) | 2 | 68 | 7 |

The original and compiled objects agree at all 80 sites, including
type, symbol and addend. `Link_DisconnectAllAdHocPeers` still uses the
original object. At 0x0200F240, an empty mask branches straight to
the comparison of r5 at 0x0200F264. Only the nonempty path assigns
r5. With incoming values 0 and 1 the linked code returns 0 and −1
respectively and issues no request. The test deliberately sets the
register for this control. The [paired test](#link-message-queues)
reaches 0x020103AE with extra messages supplied by the test.

The parent parameters include a pointer to a 112-byte buffer.
`Link_AdvertiseAdHocParentData` accepts a nonnull pointer with length
112. Length 113 reaches `OS_Terminate` before the copy. A three-byte
update copies four bytes via `MIi_CpuCopy16`, leaves the rest intact
and advertises three. A nonnull pointer with length zero leaves the
buffer intact. A null pointer clears the entire buffer, even with
length 113. On the other side, `Link_CopyAdHocParentData` skips the
first 16 bytes of a 128-byte scan payload. The test exercises the
two interfaces separately.

#### Task registration and error recovery

`Link_CreateAdHocTask` at 0x0200EED0 registers a 0x5C-byte task.
The check uses the game allocator with a 64 KiB expandable heap.
It starts with PXI initialized, supplies bit 10 of the ARM7 readiness
mask at 0x02FFFF8C and seeds the counter at 0x020AEC70 with 0x1234.
It models the zero fill of the 0xF00-byte SDK work area on DMA 0.
The transport boundary is the outgoing SDK request. Replies are
synthetic and run on a separate stack.

| Allocation | Size in bytes | Count |
| --- | ---: | ---: |
| Task | 92 | 1 |
| Peer records | 1,932 | 4 |
| Queue headers and receive buffer | 24, 4,096, 24 | 3 |
| Context allocated by `KtNetAdHoc_Init` at 0x0200A708 | 12,100 | 1 |
| SDK work, parameters, scan buffers and transfer buffers | 3,840, 64, 32, 192, 160, 896 | 6 |

All 15 allocations use heap group 3. Without the ready bit, seven
blocks are freed immediately and eight on the next frame. On success
a second registration returns the same task ID without allocating.
The task installs `Link_FlushAdHocSend` as the second VBlank callback.
The handlers passed at 0x0200FEDA and 0x0200FEE0 run for events 0 and
4, and 1 and 5, respectively. Events 1 and 5 set task +0x34, event 2
sets +0x44 and event 9 alone sets neither.

A failed parent measurement reaches `Link_RecoverAdHocError` through
0x0200FFBC in mode 1. `KtNetAdHoc_RecoverError` at 0x0200A660 reads
the recovery type before clearing the three error words. The check
records the target on entry to `KtNetAdHoc_EndComm` because that call
can overwrite it. An independent event 5 also tests clearing +0x34.

| Error in reply 30 | Context +0x14, +0x18, +0x1C | Requests during recovery |
| --- | --- | --- |
| 3 | 4, 1, −21008 | Reset (1) with target 2 |
| 15 | 3, 2, −23009 | None |
| 1 | 5, 3, −21002 | Target 0, reset (1), power off (6), disable (4) |

The child wrapper at 0x02010290 returns zero even if power on fails.
Error 1 in reply 5 causes disable during recovery. Error 15 defers
disable until retirement. Both release 15 distinct blocks, task
last. A second frame frees nothing.

Scan cancellation depends on a further reply. After a successful
channel 1 scan, channel 2 is outstanding. Cancelling marks byte
+0xC0 as 2. The channel 2 reply issues request 11, whose reply
allows the caller to return. By contrast, errors 3, 15 and 1 on
the first scan issue no second scan. With error 1 the recovery
itself waits. With errors 3 and 15 recovery returns and retirement
waits. In all three cases the pending word at +0x10 is zero, yet
`KtNetAdHoc_IsIdle` checks the ending byte as well. The check stops
after 16 polls with no further request or release. Whether hardware
can supply another callback at this point remains open.

#### Sending and peer disconnection

`Link_PrepareAdHocSend` checks the connection mask and task +0x4C.
The paused case still sets task +0x3C. With data explicitly queued
through `KtNetAdHoc_SetSendBuffer`, the VBlank handler reaches
`KtNetAdHoc_FlushSendBuffer` at 0x0200B094. The parent tests the
halfword at its active parameters +0x34. The child uses the original
parameters +0x36. With limits set to 40 and 32, the exact limit passes
and one extra byte is rejected. An empty SDK mask suppresses transmission.

Request 15 carries seven arguments including the mask, port 13,
priority 2 and callback 19. A second flush before completion consumes
the queued pointer and length without sending. The callback restores
the send gate at +0x38 and reports event 7 on success or 9 on error 3.
The alternate branch at 0x0200BBFE uses an explicit sharing buffer.
With four child slots and 32 bytes per player it builds a 164-byte
packet for port 12. Values 1 and 2 at +0x2C cause two initial sends
and one, respectively. This is a separate configuration probe.

For a parent, `Link_SetAdHocEntryState` passes 0 and 1 to request
33 through callback 7. Both single and multiple child disconnection
use request 13 with callback 15. Starting at mask 0x18, removing
peer 3 leaves 0x10 before the reply. `Link_CountAdHocPeers` now
returns zero because it checks only bits 0–3. The full mask still
makes `Link_IsAdHocConnected` true. Disconnecting the remaining
mask clears that predicate. A child instead uses callback 14 and
mask 1, clears its active role and follows with reset.

For incoming data the test also starts a parent from the real task,
measures five channels and reaches the installed port 13 handler.
`Link_ReceiveAdHocPacket` feeds the allocated 4,096-byte queue.
A 13-byte packet from peer 3 occupies 20 bytes including its four-byte
header and alignment. A null read adds nothing. A five-byte packet, 30 packets of 128
bytes and one of 88 bytes bring both cursors to 4,084. The next 13-byte
packet leaves a wrap marker at 4,084 and starts at zero. The reader
skips the marker, checks the payload and drains the queue to offset 20.
This covers the queue boundary with simulated input. Delivery through
the [duel message parser](code_progress.md#link-duel-messages) and
traffic between consoles remain open.

#### Link message queues

The [shared declarations](../include/link_queue.h) and two Thumb units
cover the queues between the game's communication tasks and the message
readers. Addresses below refer to the unmodified European build. The
function sizes exclude 12 bytes of alignment. Each unit also owns a
four-byte pointer in BSS, referenced at three sites.

| Code range | Unit | Functions | Code bytes | Pointer | Relocations |
| --- | --- | ---: | ---: | --- | ---: |
| 0x0200CA40–0x0200CD10 | [Send](../src/main/link_send_queue.c) | 11 | 710 | 0x020B4BE8 | 15 |
| 0x0200CD10–0x0200CEE0 | [Receive](../src/main/link_receive_queue.c) | 7 | 462 | 0x020B4BEC | 23 |

**Send.** `LinkSendQueue_Push` prepends a 40-byte node. The ID counter
skips 0xFFFFFFFF, the failure result. Packing starts at the oldest node.
A fragment has an eight-byte header and a payload padded to four bytes.
The length excludes padding. Flag 1 marks the first fragment and flag 2
the last. The tag combines the low argument with the high argument
shifted left by 11. The upper bits select a reader context at 0x02011D7C.
The precise meaning of the mask byte across all modes remains open.

The [linked check](../tools/check_link_queue.py) splits 13 bytes across
two fragments. After the first eight bytes, `LinkSendQueue_DropUnsent`
discards a second, droppable message and keeps the partial one. The next
pack finishes it and includes a third message. Callback result 1 means
packed and 2 means dropped. Clearing the queue skips notification.
Borrowed payloads survive removal. The normal control path allocates
and frees both the payload and its node.

**Receive.** `LinkReceiveQueue_Push` accepts records up to half the buffer,
including the four-byte peer, flags and length header. Two initializers
request 4,096 bytes, allowing 2,044 payload bytes. The serial task at
0x020119D0 requests 2,048, allowing 1,020. The test intercepts the serial
driver, then passes two fragments from the packer to the receive queue.
The reader at 0x0201197C leaves the head untouched for tag 6 and
reassembles 29 bytes for tag 7. See also the [serial driver checks](#slot-2-serial-link).

**Control path.** Two ARM instances run the parent and child tasks
with simulated SDK responses and DMA. The parent assigns peer 1.
`Link_AssignPendingPeer` calls `Link_SendAssignment` to queue six bytes of type 0x10. The task
packs 16 bytes and VBlank submits them on port 13. The test delivers
those bytes to the other instance's installed callback. The child
consumes one 20-byte record and sets the assignment bytes at
0x020B69B0 + 0x25 to 2, 0, 1.

Two extra requests injected by the test exercise disconnect and reset.
The reader consumes 32 bytes. Target 1 is ignored after reset. Target
4 reaches 0x020103AE with no peers and r5 still holding the message
pointer. The [unmatched function](#ad-hoc-game-code-in-c) then returns
−1. Whether normal play can generate this sequence remains open.

#### Clear selected outgoing profile options

In [peer_profile.c](../src/ov006/peer_profile.c), leave
`PEER_CLEAR_SENT_OPTIONS` at 0 and change `PEER_CLEAR_SENT_MASK` from
0 to `PEER_OPTION_8`. This sends a zero for saved option 8 in both
discovery modes. The packet still contains 48 bytes and the local
profile keeps its original values.

| Saved option | Flag | Packet offset | Test value before | Sent with this edit |
| --- | --- | --- | --- | --- |
| 0 | `PEER_OPTION_0` | +0x2B | 1 | 1 |
| 7 | `PEER_OPTION_7` | +0x2C | 8 | 8 |
| 8 | `PEER_OPTION_8` | +0x2D | 9 | 0 |
| 9 | `PEER_OPTION_9` | +0x2E | 10 | 10 |

```sh
ninja mod
python tools/check_peer_profile.py build/eur/mod --clear-option 8
```

The check with `--clear-option 7` must fail on this build. To clear
three options together use
`(PEER_OPTION_0 | PEER_OPTION_7 | PEER_OPTION_9)` and pass
`--clear-option 0 --clear-option 7 --clear-option 9`. The flags refer
to saved option indices. The mask uses the four low bits in packet
order. [Clearing all options](#clear-outgoing-profile-options) takes
precedence over the mask.

The test passes the captured mode 2 message through the list builder
twice. An unknown peer shows the transmitted values. For a known peer
the original reader uses the four saved bytes instead. To keep the
sender's selection visible in that list, also enable
[`PEER_KEEP_RECEIVED_OPTIONS`](#keep-received-peer-options), rebuild
with `ninja mod` and add `--keep-options` to the sender check. The
mapped entry still takes its last byte from the saved record. Both
reads leave the message intact. The test supplies the mapping in RAM
and intercepts the transport and UI notification. It does not establish
the meaning of each option or test delivery over the radio.

Restore both edits to 0 and run `ninja sha1 mod`, then
`python tools/check_peer_profile.py build/eur/mod`.

#### Clear outgoing profile options

Set `PEER_CLEAR_SENT_OPTIONS` to 1 in
[peer_profile.c](../src/ov006/peer_profile.c) to send zeros for
player options 0, 7, 8 and 9. The original value is 0. Both modes
send these four bytes at +0x2B through +0x2E. The byte at +0x2F
comes from the saved profile at +0x3318 and stays unchanged.

```sh
python tools/check_peer_profile.py build/eur
ninja mod
python tools/check_peer_profile.py build/eur/mod --clear-options
```

`Peer_PublishProfile` first copies all 48 bytes to the first local
entry. The edit then clears the four options in the outgoing copy.
The [ARM test](../tools/check_peer_profile.py) supplies options
1, 8, 9 and 10 and checks that the saved profile, local entry and
next entry remain intact. It also checks all 21 name bytes, including
padding after the terminator.

| Mode | Destination | What the test checks |
| --- | --- | --- |
| 0 | Local table only | No advertisement update or transport call |
| 1 | Ad-hoc parent data | Length 48 and 64 untouched bytes after the payload |
| 2 | `Link_SendProfile` | State 6 caller, captured payload and received list entry |

Mode 1 passes a third argument of 1 to `Link_AdvertiseAdHocParentData`.
The current implementation ignores it. For mode 2 the test intercepts
the transport and checks the captured message with and without a
saved peer mapping, as in the [selective example](#clear-selected-outgoing-profile-options).
The test skips the UI notification and does not exercise wireless delivery.

Restore 0, run `ninja sha1 mod` and repeat the mod check without
`--clear-options`.

#### Keep received peer options

Set `PEER_KEEP_RECEIVED_OPTIONS` to 1 in
[link_profile.c](../src/main/link_profile.c) to keep the four incoming
bytes at +0x2B through +0x2E in the mode 2 list. The original value is
0. This choice affects the list entry. It leaves the options on the
cartridge intact even when an appearance change triggers a
[save on close](formats/save.md#save-peer-name-changes-on-close).

```sh
python tools/check_peer_records.py build/eur --options-only
ninja mod
python tools/check_peer_records.py build/eur/mod --options-only --keep-options
```

| Saved record | Original options | Edited options | Byte at +0x2F in both builds |
| --- | --- | --- | --- |
| Mapped | Record +0x58 through +0x5B | Received | Record +0x62 |
| Unmapped | Received | Received | Received |

The sender at 0x02156FB4 reads player options 0, 7, 8 and 9.
Mode 1 advertises the profile through the ad-hoc interface. Mode 2
passes 48 bytes to `Link_SendProfile`. The effect of each option on
the display remains unknown.

The mode 2 session at 0x020B69E4 points to a structure with a list
at +0x580, 64 four-byte statuses at +0x594 and 64 messages of
0x104 bytes at +0x694. Call `Link_ReadPeerProfile` with a nonnegative
index below the list count. A missing message or a size other than
48 clears the first word. Status zero also clears it. Status 6 sets
it to 6 when status byte 3 is less than byte 2.

`Link_GetProfileSpan` returns the last index with a nonzero first word
plus one, or zero for an empty list. The scan can update records in
RAM. Overlay 6 reads the profiles again at 0x021587AC and builds list
nodes at 0x0215EF98. The [ARM check](../tools/check_peer_records.py)
verifies the full 48-byte node payload, its index and the initial
timer of 120. It supplies messages and cartridge transfers, intercepts
the transport for the sender argument check and skips the final UI
notification. It does not test wireless delivery or screen rendering.

Restore 0, run `ninja sha1 mod` and repeat the mod check without
`--keep-options`.

#### Shorten two-choice confirmations

Set `DIALOG_CHOICE_FLASH_TICKS` in [dialog_input.c](../src/ov006/dialog_input.c)
from 32 to 16. The allowed range is 1 through 32. This changes every
overlay 6 mode 5 dialog that uses `LinkDialog_Update`. A and releasing
the stylus over either option start the shorter flash. B still selects
the second option and goes straight to the eight-step exit.

```sh
python tools/check_peer_events.py build/eur
ninja mod
python tools/check_peer_events.py build/eur/mod --choice-flash 16
```

| Input | Choice | Sound request | Timer after input, original → edited |
| --- | --- | --- | --- |
| A on the first option or release on the left | 0 | 74 | 40 → 24 |
| A on the second option or release on the right | 1 | 78 | 40 → 24 |
| B | 1 | 78 | 8 → 8 |
| Left or right | Toggle | 73 | 8 → 8 |

The timer includes the exit. A wins over B. Key input takes priority
over touch. Mode 5 follows the current stylus position while held.
The left button spans x = 43 through 84 and the right spans 171
through 212. Both include 24 rows starting at
`buttonY + (192 - height) / 2 - 6`. Moving outside clears the press
and preserves the selection. Modes 3 and 4 check the last release
position and keep their 32-step flash. Mode 4 ignores A and requests
cue 76 for B but cue 74 for a tap.

The ARM test supplies keys and touch state. It intercepts drawing,
palette transfers, touch initialization and audio. Physical input
and elapsed time in a connected session remain unverified. See the
[link check](shift.md#two-choice-dialog-in-overlay-6). Restore 32
and run `ninja mod` after testing.

#### Shorten the reward confirmation flash

In [peer_reward_dialog.c](../src/ov006/peer_reward_dialog.c), change
`PEER_REWARD_FLASH_TICKS` from 32 to 16. The allowed range is 1
through 32. The edit applies to the mode 3 acknowledgment in the
reward view. It leaves the shared dialog routine at 0x02192024 intact.

```sh
python tools/check_peer_events.py build/eur
ninja mod
python tools/check_peer_events.py build/eur/mod --reward-flash 16
```

| Dialog phase | Original | Edited |
| --- | --- | --- |
| Slide in, state 1 | 8 updates | 8 updates |
| Wait for input, state 2 | A or B confirms | A or B confirms |
| Flash after confirmation, state 2 | 32 updates | 16 updates |
| Slide out, state 3 | 8 updates | 8 updates |

The [dialog timer](../include/ov006/dialog.h) at +0x44 includes eight
ticks for the slide. On confirmation, the reward wrapper caps the
timer at 24 before drawing the buttons. The timer drops to eight,
then the dialog slides out until the state at +0x2C becomes zero.
The [scene close check](#shorten-the-peer-reward-wait) still waits for
an idle dialog and its own threshold.

The ARM replay supplies button input and advances the dialog and
reward view separately. It checks the save request immediately before
and after the final slide step. Mode 2 closes immediately after saving.
The common mode 3 path and a mode 5 confirmation keep the full flash.
B cancels mode 5 without a flash. Rendering, touch initialization,
palette transfers and sound playback are intercepted. The counts
refer to dialog updates. Live timing remains unverified.

See the [resized link check](shift.md#reward-dialog-in-overlay-6).
Restore 32 and run `ninja mod` after testing.

#### Shorten the peer reward wait

Set `PEER_REWARD_CLOSE_TICK` from 64 to 48 in
[peer_reward_close.c](../src/ov006/peer_reward_close.c). This lets the
scene request a save 16 updates earlier when the dialog is idle. The
counter belongs to the current card. It restarts when A advances to
another card. The close check uses the counter and dialog state without
checking how many IDs remain, so a shorter wait can reduce the time
available to advance. The replay advances promptly between cards.

```sh
python tools/check_peer_events.py build/eur
ninja mod
python tools/check_peer_events.py build/eur/mod --close-tick 48
```

| Condition | Result with the edit |
| --- | --- |
| Tick 32 | Add the pending copies. No close request. |
| Tick 47, idle dialog | Wait. |
| Tick 48, busy dialog | Wait. |
| Tick 48, idle dialog | Set the closing byte at reward +0x11C. |
| Next view update | Commit the profile and set +0x11D. A repeat skips the write. |
| Next scene update after saving | Report completion and leave the scene. |

The allowed range is 33 through 64. A lower threshold could precede
the award and the counter cannot advance beyond 64. The example changes
only the comparison at 0x0218E2B4. Restore 64 and run `ninja mod` to
return to the original behavior.

[PeerRewardScene_Update](../src/ov006/peer_reward_scene.c) selects the
reward path for session 17. Its [page handler](../src/ov006/peer_reward_page.c)
checks the card panel before handling a page press. The
[view update](../src/ov006/peer_reward_view.c) draws the link indicator
and calls the reward routine at 0x0218F8CC. The ARM replay runs the
[dialog transitions](#shorten-the-reward-confirmation-flash) and
verifies the saved copies on reload.
The live dialog duration and physical input timing remain unverified.

#### Use the first card quantity in a peer offer

Set `PEER_KEEP_FIRST_QUANTITY` to 1 in
[peer_confirm.c](../src/ov006/peer_confirm.c). Leave both targets at
three. The original loop overwrites the initial quantity for every
eligible ID. Only the first award uses that value. Each later ID gets
a fresh calculation when the player advances with A.

| Copies owned in list order | Original after both awards | Edited after both awards |
| --- | --- | --- |
| 2, 1 | 4, 3 | 3, 3 |
| 0, 1 | 2, 3 | 3, 3 |
| 1, 0 | 4, 3 | 3, 3 |

For example, with two copies of the first card and one of the second,
the original stores 2 for the first award. The edit stores 1. It keeps
the same list order, filtering, terminator and single card behavior.

```sh
python tools/check_peer_events.py build/eur
ninja mod
python tools/check_peer_events.py build/eur/mod --first-quantity
```

The ARM replay supplies peer messages and taps the selected row twice.
State 13 requests overlay 6, entry 1. The test supplies storage for
the constructor at 0x0218DDD8. Session 17 selects the reward child at
0x0218DEBC. Its update at 0x0218F604 calls 0x0218F8CC. Tick 32 adds
copies. A later A press advances the index and recalculates three
minus the current count for the next nonzero ID. Changing only
`PEER_LIST_CARD_TARGET` would leave that later calculation at three.

For the 0, 1 case the test runs the [close check](#shorten-the-peer-reward-wait),
checks that the profile is written once and reloads it from a simulated
cartridge. Rendering, resource loads and sound playback are intercepted.
Live radio and the physical input sequence remain unverified. See the
[link checks](shift.md#peer-confirmation-in-overlay-6). Restore the
flag to 0 and run `ninja mod` after testing.

#### Limit a single peer card offer to two copies

Set `PEER_SINGLE_CARD_TARGET` from 3 to 2 in
[peer_confirm.c](../src/ov006/peer_confirm.c). Leave
`PEER_LIST_CARD_TARGET` at 3. The target includes copies already
owned. It applies when confirming a peer in profile state 4 with
a nonzero byte at +0x16.

```sh
python tools/check_peer_events.py build/eur
ninja mod
python tools/check_peer_events.py build/eur/mod --single-target 2
```

| Owned before confirmation | Added with target 3 | Added with target 2 |
| --- | --- | --- |
| 0 | 3 | 2 |
| 1 | 2 | 1 |
| 2 | 1 | Offer rejected |
| 3 | Offer rejected | Offer rejected |

The [second tap](#change-the-peer-list-event-sound) and the call at
0x0215F66C both enter `PeerList_Confirm`. It looks up the row by
position. With a nonzero first name byte, the card ID comes from
profile +0x04. The edit changes the comparison at 0x0215F8C0 and the
subtraction at 0x0215F8D8. Rejection requests sound 76 and leaves
the pending card buffer intact. Acceptance sets session field 0 to
17 and the list state to 13.

A zero first name byte selects a separate format. Starting at +0x17,
the profile holds up to ten big-endian card IDs, terminated early by
zero. This path skips cards already at three copies, retains duplicates
and ignores the option bytes after the tenth ID. The second deck in
`gGameState.duelSetup` doubles as temporary storage. Its main array
holds eligible IDs followed by zero. Its count field holds the missing
quantity for the **last** eligible ID, even when several qualify.

The ARM check builds two rows from slots 0 and 2, taps the second row
twice and checks the session and pending data. It follows the
[reward updates](#use-the-first-card-quantity-in-a-peer-offer) through
`Card_AddCopies` and the zero terminator. Restore 3 and run `ninja mod`
to undo the edit.

#### Change the peer list event sound

In [peer_events.c](../src/ov006/peer_events.c), set
`PEER_EVENT_9_CUE` from 74 to 73 to reuse the row change sound.
Keep `PEER_ROW_CUE` and `PEER_EVENT_16_CUE` unchanged.

```sh
python tools/check_peer_events.py build/eur
ninja mod
python tools/check_peer_events.py build/eur/mod --event-9-cue 73
```

The caller at 0x021523DC uses slot +0x1C of the view table.
For the table at 0x021D0DE8 this selects
[PeerList_DispatchEvent](../src/ov006/peer_dispatch.c).
The arguments are the view, a nonzero phase from 0x02154320,
a pointer to the event and a pointer to caller scratch space.
State 1 at view +0x1850 routes the first byte of the event to
`PeerList_HandleEvent`. The table below describes phase 1.

| Event | Effect | Sound request after the edit |
| --- | --- | --- |
| 9 | Set byte +0x185C to 1 and clear word +0x1860. | 73 |
| 16 | Enter state 14. Preserve both fields above. | 75 |
| 14, different row | Select the new row and disarm the tap. | 73 |
| 14, selected row | Arm the first tap. An armed tap calls [PeerList_Confirm](#limit-a-single-peer-card-offer-to-two-copies). | None from this handler |

Event 9 also clears +0x1860 in phase 3, without requesting a sound.
The touch scan tests rows in reverse order. A row starting at 17
accepts Y from 18 through 81. A miss clears the armed flag and returns
before recording the event at +0x18F0.

The ARM check runs the armed tap action and intercepts the sound
function and other state handlers. It checks the four sound arguments and the full
view buffer. The edit changes two bytes in overlay 6 at 0x0215F200 and
0x0215F20C. The second keeps the next argument at -1. Requests from
the subsequent callback at 0x0215F46C are outside this edit.
Playback, physical button assignments and live wireless input remain
unverified. Restore 74 and rebuild with `ninja mod` after testing.

#### Shorten the peer list timeout

Set `PEER_LIST_TIMEOUT` from 120 to 60 in
[peer_list.c](../src/ov006/peer_list.c). This changes how many list
updates a missing peer survives. The unit is a call to `PeerList_Update`.
The caller can skip updates, so the count does not imply a duration
in seconds.

```sh
python tools/check_peer_records.py build/eur --list-timeout 120
ninja mod
python tools/check_peer_records.py build/eur/mod --list-timeout 60
```

[Initialization](../src/ov006/peer_list_init.c) links 32 free nodes in
order. Each [node](../include/ov006/peer_list.h) contains a 48-byte
profile, a signed source index at +0x30, a signed countdown at +0x32
and a link at +0x34. The update ages entries before it scans the
incoming profiles. A nonzero profile refreshes its existing entry by
index or takes the first free node and joins the end of the active list.

| Event | Result with timeout 60 |
| --- | --- |
| First profile or refresh | The counter is 60. A refresh before expiry keeps the node in place. |
| 60 consecutive updates without the profile | The node remains active in state 7 with counter 0. |
| 61st missing update | The node returns to the end of the free list. |
| Previous state 5 | The next update removes the entry immediately. A present profile can then join again. |

[Resetting a node](../src/main/peer_node.c) sets its index and countdown
to −1 and clears its link. The profile reset writes the name terminator
and leaves the remaining name bytes, options and trailer alone.

The ARM check supplies one mode 2 message and skips the UI notification.
It checks renewal with one update left, expiry, a gap between indices,
state 5 and two scans of a full 32-entry list. The edited overlay changes
only the immediate at 0x0215F0EC. Radio delivery and the on-screen
refresh rate remain unverified. Restore 120, run `ninja sha1 mod` and
repeat the 120 check on `build/eur/mod`.

#### Accept only addressed assignments

The [six-byte header](../include/link_assignment.h) carries type, option,
target, sender and a little-endian sequence number. Three Thumb units
link from C. The ranges exclude the intervening original objects.

| Range | Unit | Functions | Code bytes | Relocations |
| --- | --- | ---: | ---: | ---: |
| 0x02012100–0x0201217C | [Queue writer](../src/main/link_message.c) | 2 | 122 | 9 |
| 0x02012324–0x020123F0 | [Assignment and destination filter](../src/main/link_assignment.c) | 4 | 196 | 9 |
| 0x0201288C–0x02012B40 | [Peer state and scheduling](../src/main/link_peers.c) | 17 | 672 | 23 |

`Link_ScheduleNewPeers` scans newly connected bits 0 through 3.
The parent masks out bit 0 in `Link_GetConnectedPeerMask`. Zero marks
an empty entry at state offset 0x28. The first readiness
check decrements the delay and the next succeeds. The parent assigns
an option from 1 through 255, wrapping to 1. In separate runs with
peer 1 already connected, adding peer 2 or 3 schedules that peer in
the second slot. Bit 4 adds no entry. The test supplies target 4
directly to the sender to exercise the receiver's broadcast case.

1. Run `ninja sha1` and `python tools/check_link_queue.py build/eur`.
   A child with local ID 1 accepts targets 1 and 4 and ignores 2 and 3.
2. In `Link_ReceiveAssignment`, replace the first condition with
   `if (Link_IsParent() || header->target != Link_GetLocalPeer()) {`.
   Leave `Link_IsMessageForPeer` intact. Other message handlers also
   call it.
3. Run `ninja mod` and
   `python tools/check_link_queue.py build/eur/mod --direct-only`.
   Only target 1 sets option 2 and resumes sending. For 2, 3 and 4 the
   reader still consumes 16 bytes but sending stays paused. After the
   repeated request to 1 resets the child, target 4 no longer triggers
   a second disconnect. The shared filter still accepts 4 for all
   four peer IDs. The queue also copies a three-byte payload intact.
4. Restore the original condition, run `ninja sha1 mod`, then repeat
   `python tools/check_link_queue.py build/eur build/eur/mod` without
   the flag.

These are linked ARM checks with simulated SDK responses. They do
not establish that two consoles send broadcast assignments in play.
`Link_DisconnectAllPeers` at 0x02010390 dispatches by mode. Mode 1
calls the ad-hoc disconnect routine. Mode 2 reaches the return without
setting r4. The receiver ignores the result. Both disconnect routines
retain their original objects.

#### Route one duel message to a single peer

The [data sender](../src/main/link_data_send.c) handles two different
identifiers. The header type is 2 for data and 0x10 for assignments.
The outer tag tells the game what to read. A duel broadcast with tag 4
uses destination 4, meaning all peers. The receive API also uses 4 as
a wildcard for the sender. These fields are independent.

Start with `ninja sha1` and `python tools/check_link_queue.py build/eur`.
In `Link_SendData`, replace the body of the parent broadcast branch
with the following code. Keep the surrounding condition as shown.

```c
    if (Link_IsParent() && target == LINK_ALL_PEERS) {
        if (tag != 4) {
            return Link_BroadcastData(state, tag, payload, size, sender);
        }
        if (!(Link_GetConnectedPeerMask() & (1 << 2))) {
            return FALSE;
        }
        target = 2;
    }
```

```sh
ninja mod
python tools/check_link_queue.py build/eur/mod --tag4-peer2
```

This changes every parent broadcast with tag 4 on this transport.
It assumes a connected peer has already received its packet option.
Only use the example in a controlled session. An omitted recipient
may wait for a message that never arrives.

| Parent request | Original | Edited |
| --- | --- | --- |
| Broadcast tag 4 with peers 1 and 2 assigned | Both receive it | Only peer 2 receives it |
| Broadcast tag 4 without peer 2 | Normal broadcast path | Fails without queueing anything |
| Broadcast tag 5 | Both receive it | Both receive it |
| Send tag 4 directly to peer 1 | Only peer 1 | Only peer 1 |

The [queue test](../tools/check_link_queue.py) runs three ARM instances.
The parent assigns options 2 and 3. With an eight-byte body, the normal
broadcast builds two 24-byte records. The edit produces one record
addressed to peer 2. Both children receive the same packed buffer via
simulated SDK port events. The test checks the copied bytes, sender
and tag filters, session slot mapping and queue removal. Additional
test headers isolate the wrong destination and local sender cases.

For the [overlay 7 check](code_progress.md#link-duel-messages), each
client uses a separate two-player setup. Only the addressed client
applies the [duel reply](#ignore-invalid-duel-replies). The radio is simulated.
The example grows `Link_SendData` from 122 to 142 bytes. The receive
loop moves 20 bytes and the overlay 7 handler moves 32 bytes.

Restore the single `return Link_BroadcastData(state, tag, payload, size, sender);`
inside the branch. Run `ninja sha1 mod` and repeat the original check
on `build/eur/mod` without the flag.

#### Skip rematches in link mode 2

To keep the initial invitation and return to the link menu after a
completed series, edit stage 3 of [DuelSetup_Update](../src/main/duel_setup.c).
First run `ninja sha1` and `python tools/check_link_queue.py build/eur --prompts-only`.
Replace only the block that advances to stage 10 with this one.

```c
        if (gLinkRematchState == LINK_REMATCH_ARMED && data_020b988c.unk_11 == 2) {
            if (Link_GetMode() != 2) {
                gDuelSetup.duelStage = 10;
                gLinkRematchState++; // LINK_REMATCH_PENDING
                return 0;
            }
            gLinkRematchState = LINK_REMATCH_NONE;
        }
```

```sh
ninja mod
python tools/check_link_queue.py build/eur/mod --prompts-only --no-mode2-rematch
```

| Input in the two-player fixture | Original | Edited |
| --- | --- | --- |
| First invitation in link mode 2 | Request GAME 1627 | Same |
| Series result 0 | Increment round index and enter stage 4 | Same |
| Result 1 or 2, state 1, context byte 2, link mode 2 | Enter stage 10, request overlays 7 and 5, then GAME 7502 in phase 7 | Clear the marker and return through overlays 6 and 1 |
| Same inputs in link mode 1 or 3 | Enter stage 10 without either prompt in phase 7 | Same |

The edit grows the callback by 16 bytes. The unmodified prompt selector
at 0x0214F938 in overlay 7 waits until the timer exceeds 32. It requires
link mode 2, a clear `fourPlayers` field and a nonzero setup word at
+0xB0. Only marker 2 selects GAME 7502. After requesting the dialog it
writes 9, which selects GAME 1627 if the same phase runs again.
Changing the marker just to change the wording can also affect the
[profile update](code_progress.md#link-duel-messages).

The test runs the linked callback and checks the requested transition.
It skips scene loading, enters the phase dispatcher with the same marker
and checks the text ID, dialog arguments and wait flags. It supplies link
status and player count, intercepts text lookup and dialog opening, and
stops the four-player control at the first graphics load. It does not
verify live peers, rendering or the rest of the return path.

Restore the original three lines inside the condition, run `ninja sha1 mod`
and repeat `python tools/check_link_queue.py build/eur/mod --prompts-only`.

#### Shorten the rematch deadline

In a two-player link mode 2 menu, shorten the wait from 600 updates to
300 when the rematch marker is open. Leave the first invitation at 600.
This changes the time to **start** the automatic answer. Closing the
dialog and broadcasting the answer take additional updates.

Start with `ninja sha1 mod` and run the [timer check](../tools/check_rematch_timer.py)
on the original link.

```sh
python tools/check_rematch_timer.py build/eur/mod
```

In [duel_timing.c](../src/ov007/duel_timing.c), include `"functions.h"`
and `"variables.h"`. Insert the following at the start of
`DuelMenu_ResetExitMode`, keeping the assignment to `exitMode`.

```c
    enum { REMATCH_TICKS = 300 };

    if (menu->state == 1 && !menu->exiting && menu->phase == 8 &&
        menu->replyState == 1 && menu->localPrompt && menu->promptActive &&
        menu->timer == REMATCH_TICKS - 1 && gLinkRematchState == LINK_REMATCH_OPEN &&
        !gDuelSetup.fourPlayers && Link_GetMode() == 2) {
        menu->timer = 599;
    }
```

```sh
ninja mod
python tools/check_rematch_timer.py build/eur/mod --rematch-ticks 300
python tools/check_link_queue.py build/eur/mod --duel-menu
```

The phase dispatcher still lives in an original object. The menu calls
this helper before receiving replies and dispatching phase 8. The edit
advances the counter from 299 to 599 once. The original increment and
comparison then trigger the normal timeout. The edited helper grows
from 12 to 144 bytes. Marker 9 can persist if the question is reopened,
so the rule follows the marker even if the text changes.

| Input while the dialog is interactive | Expected result |
| --- | --- |
| First invitation, marker 0 | Update 600 selects yes and eventually sends command 4 with value 1. |
| Open marker 9, no input | Update 300 selects no and eventually sends command 4 with value 0. |
| A on yes one update before expiry | The choice is already closing and remains yes. |
| A on yes and remote acceptance at expiry with marker 9 | The timeout wins locally and selects no. |
| Remote decline at expiry | The departure notice takes priority. No local reply is sent on this update. |

The ARM check starts with an open dialog, supplies radio responses and
intercepts graphics, sound and touch calls. It runs the menu, dialog
input, closing animation and outgoing command up to the broadcast call.
It also checks the independent waiting pulse and both display engines'
brightness registers. Live peer timing and rendering remain unverified.

Remove the added lines, run `ninja sha1 mod` and repeat the original
timer check without `--rematch-ticks`.

#### Shorten the choice confirmation

After a player chooses yes or no, the dialog blinks for 32 updates
and slides away for eight. To send the answer sooner, open
[duel_dialog.c](../src/ov007/duel_dialog.c) and change
`DIALOG_CHOICE_BLINK_TICKS` from 32 to 16. This affects two-option
questions handled by `DuelDialog_Update`, including both the initial
invitation and rematches. Leave the notice and slide constants alone.
A zero blink duration would skip the transition to the closing phase.

```sh
ninja mod
python tools/check_rematch_timer.py build/eur/mod --choice-blink 16
python tools/check_link_queue.py build/eur/mod --duel-menu
```

With A, a touch release or a timeout, the dialog now closes in 24
updates after the choice. B still selects no and skips straight to the
eight-update slide. The menu sends command 4 on the next update unless
a remote decline takes priority. The 600-update deadline stays intact.
The edited function grows from 1,280 to 1,288 bytes.

The ARM check intercepts the radio, sound, touch input, button palette
and save calls. It checks both scroll registers and both touch targets.
A single-button notice still uses 32 blink updates. The save dialog
consumes the one-based download request even on a failed read. For
results 1, 2 and 3 it increments the corresponding byte at offsets
0x5E through 0x60 in the downloaded duelist, stopping at 255. The check
compares all 320 bytes passed to `Save_StoreDownload`. A separate
[download check](formats/save.md#limit-downloaded-duel-results) follows
the write through a new load. Timing between live peers remains unverified.

Restore 32, run `ninja sha1 mod` and repeat the timer check without
`--choice-blink`.

#### Keep the trophy value on a decline

In the two-player menu, a message can change the number beside the
opponent's trophy even if it declines a rematch. The receiver checks the
third halfword before dispatching the command. It writes the opponent's
slot in `gDuelSetup.values` and redraws only when the number changes.
The sender takes the low 16 bits of its own profile word at +0xC4.
This is the same display field used for [shop opponents](formats/opponents.md#change-the-number-beside-narumis-trophy).

Start with `ninja sha1` and `python tools/check_link_queue.py build/eur --duel-menu`.
In [DuelMenu_ReceiveMessages](../src/ov007/duel_messages.c), replace
the opening line of the rematch state check with these two lines.

```c
        if (gLinkRematchState >= LINK_REMATCH_PENDING &&
            !(data[0] == MENU_REPLY && data[1] == 0)) {
```

```sh
ninja mod
python tools/check_link_queue.py build/eur/mod --duel-menu --keep-on-decline
```

The example grows the receiver from 616 to 640 bytes. With marker 9
and an old value of 123, the sender's 0xABCD7654 normally produces
the decimal string `30292` on acceptance and refusal. The edit keeps
123 on refusal and still requests GAME 1628. Acceptance still draws
30292. A repeated value does not redraw. Markers 0 and 1 skip the
update. A choice carrying zero, an unknown command, and a reply of 2
still synchronize the number. The separate [strict reply check](#ignore-invalid-duel-replies)
runs after this decision.

The ARM test runs the queues, slot mapping, formatter, tilemap fill
and tile clear. For position 1 it checks two rows of 16 entries starting
at BG1 map offset 0x254, tiles 0x1B0–0x1CF, the 0x400-byte clear and
the decimal string passed to the draw call. It also checks the temporary
English font choice for Korean and the restored language. The local
save profile stays unchanged. BG1 addresses are supplied by the test,
glyph drawing is intercepted and the radio is simulated. This does
not verify the rendered screen or a live multiplayer session.

Restore the original condition, run `ninja sha1 mod`, then repeat
`python tools/check_link_queue.py build/eur/mod --duel-menu`.

#### Ignore invalid duel replies

The prompt in overlay 7 asks about a duel (GAME 1627) or a rematch
(GAME 7502). The caller at 0x0214EE74 sends tag 4 and four halfwords.
The first is command 4. The second is 1 minus the dialog selection,
so 1 accepts and 0 declines. The third is the low half of the profile
value at +0xC4. The sender leaves the fourth untouched.

In the original two-player menu, any nonzero answer counts as acceptance.
To leave the menu waiting for a valid reply, start with `ninja sha1` and
`python tools/check_link_queue.py build/eur --duel-menu`. Change only
the `MENU_REPLY` case in [DuelMenu_ReceiveMessages](../src/ov007/duel_messages.c).

```c
        case MENU_REPLY:
            if (data[1] > 1) {
                break;
            }
            messages->hasReply = TRUE;
            messages->accepted = data[1];
            break;
```

```sh
ninja mod
python tools/check_link_queue.py build/eur/mod --duel-menu --strict-reply
```

| Reply while waiting with the local prompt closed | Original | Edited |
| --- | --- | --- |
| 0 | Request the opponent departure notice (GAME 1628) on the next update | Same |
| 1 | Clear the waiting state and timer | Same |
| 2, 0x1234 or 0xFFFF | Clear the waiting state and timer | Consume the message and keep waiting |
| Partner missing | Leave the message queued | Same |

The test runs the sender, queues, receiver and decision in ARM. It
intercepts rendering, the separate menu phase handler, text lookup
and dialog opening. It checks the notice ID and arguments. There is
no screen capture or live wireless session. The invalid values are
synthetic. The guard does not validate packet lengths, prevent earlier
profile updates or add a retry. A missing follow-up can leave the
menu waiting indefinitely.

The receiver grows from 616 to 620 bytes. To combine this with the
[peer 2 edit](#route-one-duel-message-to-a-single-peer), apply both,
run `ninja mod` and add `--tag4-peer2` to the edited check. The receiver
moves from 0x021538D4 to 0x021538F4 and the first sender to 0x02153B60.
Remove the guard and any routing edit, run `ninja sha1 mod` and repeat
the check on `build/eur/mod` with only `--duel-menu`.

#### Preserve unread messages at exact capacity

In the original ring, equal read and write positions mean empty.
If the reader is still at zero and the last record ends exactly at
capacity, the writer also returns to zero. Two 2,044-byte payloads or
32 of 124 bytes reproduce this with the 4,096-byte buffer.

1. Run the baseline with the [project environment](../INSTALL.md).

   ```sh
   ninja sha1
   python tools/check_link_queue.py build/eur
   ```

2. In [LinkReceiveQueue_Push](../src/main/link_receive_queue.c), insert
   this check immediately after `next = offset + size;`. It rejects the
   last record when wrapping would hide unread data. An exact fit is
   still accepted if the reader has advanced.

   ```c
   if (next == queue->capacity && queue->read == 0) {
       result = -1;
       goto done;
   }
   ```

3. Build the edit and repeat the check. The final command needs Windows
   melonDS 1.1 and compares first saves in temporary directories.

   ```sh
   ninja mod
   python tools/check_link_queue.py build/eur/mod --guard
   python tools/check_melonds_boot.py C:/tools/melonDS.exe build/eur build/eur/mod
   ```

4. Remove the added check and run `ninja mod sha1 check`.

The test delays the child after the first assignment. It delivers 30
synthetic 128-byte payloads and one of 92 bytes, leaving 20 bytes free.
Replaying the assignment fills the ring exactly. In the baseline the
reader returns zero. With the edit, the writer returns −1, leaves all
4,096 bytes intact and keeps the write position at 4,076. The reader
enters through 0x020127DE, processes the original assignment and advances
to 20. The test stops before parsing the filler. Ordinary delivery and
the serial example pass with either build.

The edited function grows from 162 to 176 bytes. The next function
moves by 12 bytes because the original had two alignment bytes.
The first 64 KiB save in melonDS stayed identical. The full queue is
a controlled ARM test. Its frequency in play, the sender's response
to rejection and actual wireless delivery remain unverified.

### Game code

| Range | Unit | What it is | Certainty |
| --- | --- | --- | --- |
| 0x02002328-0x02003568 | [`src/main/text_page.c`](../src/main/text_page.c) | [Glyph preparation and font sheets](#font-sheet-loaders), [text pages](#text-page-helpers), RGB555 interpolation, language selection and tilemaps. | verified code, data and 120 relocations |
| 0x02003568-0x02006274 | [LCFont blitters, LC and FW callbacks and line breaks](../src/main/font_draw.c) | [Select and draw LCFont glyphs](formats/lcfont.md#drawing-into-tiles), shift and expand Korean glyphs, call the [ITCM blitters](formats/fw_font.md#itcm-glyph-drawing), compute the default advance and check [line starts](#text-measurements-and-line-breaks). | verified code and 64 relocations |
| 0x02006274-0x02007618 | [Text layout, drawing passes and metrics](../src/main/text_page_draw.c) | [Wrap words and process controls](#text-layout-and-wrapping), [draw](#text-drawing-passes) FW and LCFont text with optional shadows or outlines, [measure the result and resume a page](#text-measurements-and-line-breaks). | verified code and 144 relocations |
| 0x02007618-0x02007D24 | [Formatted output](../src/main/format.c) | [Parse the format string](#formatted-output), write bounded output and track the full length. | verified code and 20 relocations |
| 0x020096B8-0x02009A78 | [Frame task manager](../src/main/task.c) | [Register, dispatch and retire tasks](#frame-task-manager) with parent and sibling links. | verified code, data and 38 relocations |
| 0x0200EFF8–0x0200F234, 0x0200F278–0x0200F404 | [Ad-hoc game interface](#ad-hoc-game-code-in-c) | Search, connection, error recovery, task controls, shutdown and parent data. | verified code, data and 80 relocations |
| 0x0201060C–0x0201063A | [Peer list resets](#shorten-the-peer-list-timeout) | Reset a profile and release its node for reuse. | verified 46 Thumb bytes and one relocation |
| 0x02012100–0x0201217C, 0x02012324–0x020123F0, 0x0201288C–0x02012B40 | [Peer assignments](#accept-only-addressed-assignments) | Schedule new peers, queue messages and filter control destinations. | verified code and 41 relocations |
| 0x0201217C–0x0201220C, 0x020127A0–0x020127D8 | [Data messages](#route-one-duel-message-to-a-single-peer) | Choose direct or broadcast delivery and scan four queues. | verified 194 code bytes and six relocations |
| 0x02014480–0x020145C8 | [Mode 2 profiles](#keep-received-peer-options) | Send a profile, read a received entry and find the end of the list. | verified 328 code bytes and nine relocations |
| 0x02014ff0-0x020150d4 | [`src/main/overlay_callbacks.c`](../src/main/overlay_callbacks.c) | Install the overlay entry point, reset [stage state](code_progress.md#overlay-2-startup-logos) and update the VBlank and [scanline callbacks](code_progress.md#main-frame-helpers). | verified code and 17 relocations |
| 0x020150d4-0x02015134 | [`src/main/display_reset.c`](../src/main/display_reset.c) | Reset eleven bank assignments, graphics modes and both engines' scroll offsets. | verified code and 13 relocations |
| 0x02015134-0x0201526c | [`src/main/array.c`](../src/main/array.c) | Find the first equal record, compact adjacent duplicates using `MI_CpuCopy8` and count set bits at 0x02015210. | verified code and two relocations |
| 0x0201526c-0x020152f4 | [`src/main/texture_load.c`](../src/main/texture_load.c) | Check VCOUNT before starting a texture or texture palette transfer. ITCM calls these wrappers at 0x01FFB8E8 and 0x01FFBAF8. | verified code and ten relocations |
| 0x020152f4-0x02015674 | [`src/main/display_transfer.c`](../src/main/display_transfer.c) | Release, reset, find a slot, queue extended palettes and [process a transfer](code_progress.md#main-frame-helpers). | verified code and 59 relocations |
| 0x02015674-0x02015854 | [`src/main/display_gradient.c`](../src/main/display_gradient.c) | Build 32 shades in a raw palette or an [NTBG file](formats/ntbg.md#edit-colors). | verified code and eight relocations |
| 0x02015854-0x02015a28 | [`src/main/display_sprites.c`](../src/main/display_sprites.c) | Allocate [sprite buffers](code_progress.md#sprite-buffers), link sprites by bucket and load OAM for either display. | verified code, eight BSS bytes and 23 relocations |
| 0x02015a28-0x02015c64 | [`src/main/touch.c`](../src/main/touch.c) | Sample the [touch panel](code_progress.md#touch-input), track positions and detect presses, releases and double taps. | verified code, 60 BSS bytes and 19 relocations |
| 0x02015c64-0x02016444 | [`src/main/game_startup.c`](../src/main/game_startup.c) | [Initialize the game](code_progress.md#interrupt-setup-and-duel-records), install interrupt and heap callbacks, select the startup overlay and route post-duel requests. Run VBlank callbacks, animate the BG3 palette, handle the lid and [process frame queues](shift.md#frame-queue-processing) in the [main loop](shift.md#main-loop). | verified code, 120 data bytes, 20 BSS bytes and 163 relocations |
| 0x02016444-0x020165ac | [`src/main/heap.c`](../src/main/heap.c) | Three empty entries, [heap selection, allocation and group cleanup](code_progress.md#heap-routing-and-cleanup). | verified code and 28 relocations |
| 0x020165ac-0x020166dc | [`src/main/overlay_heap.c`](../src/main/overlay_heap.c) | [Select the primary heap boundary](code_progress.md#overlay-loading) from the request pair and manage overlay 41. | verified code, data, BSS and 17 relocations |
| 0x020166dc-0x02016848 | [`src/main/overlay_loader.c`](../src/main/overlay_loader.c) | [Initialize and load overlay pairs](code_progress.md#overlay-loading). The variadic ARM entry at 0x02036D28 reads the indicated image with 0x02036C3C. Its library name is open. | verified code, data, BSS and 37 relocations |
| 0x02016848-0x02016cf4 | [`src/main/file.c`](../src/main/file.c) | [Localized file loading](code_progress.md#localized-file-loading), partial reads, size queries, release, string length and substring search | verified code, data and 90 relocations |
| 0x02016cf4-0x02016d40 | [`src/main/overlay.c`](../src/main/overlay.c) | [Queue and apply deferred overlay changes](code_progress.md#overlay-16-transition). A second request replaces the pending pair and its callback. | verified code and seven relocations |
| 0x02016d40-0x02016d68 | [`src/main/bytes.c`](../src/main/bytes.c) | [Little-endian word and halfword reads](code_progress.md#little-endian-readers) from byte buffers, including unaligned input | verified code, no text relocations |
| 0x02016d68-0x020172e8 | [`Story_PrepareDuel`](../src/main/story_duel.c) | [Script command 0xA81](formats/rpg_ws.md#commands-0xa81-and-0xa82) fills four participant slots, selects decks and copies team names. | verified 1,408 bytes and 87 relocations, replayed modes 1 and 5–9 with controlled loaders |
| 0x020172e8-0x020174fc | [`src/main/story_duel.c`](../src/main/story_duel.c) | Copy the optional story name and select one of 13 post-duel modes. Mode 5 also tests story flags. | verified code and 44 relocations |
| 0x020174fc-0x020176ac | [`src/main/overlay_models.c`](../src/main/overlay_models.c) | Swap overlays 5 and 49, manage the secondary heap and track model state. | verified code and [32 relocations](dsd_fixes.md#14-overlay-ids-in-file-system-queries) |
| 0x020176ac-0x02017768 | [`src/main/sound.c`](../src/main/sound.c) | [Initialize sound, install a VBlank callback and count down frames](code_progress.md#sound-initialization-and-timer). The ARM entry at 0x02031D74 forwards the directory and buffer to 0x020316E4. | verified wrappers, library API names open |
| 0x02017768-0x020177f8 | [`src/main/duel_records.c`](../src/main/duel_records.c) | Map deck indices and participant IDs, find ordered pairs and select a team by one deck. | verified code, seven relocations and 49 pairs |
| 0x020177f8-0x02017860 | [`DuelProfile_GetWeights`](../src/main/duel_profile.c) | Scale the five [evaluation weights](formats/evalplayer.md) at +0x22 using the word at +0xC4 and halfword at +0x2A6. | verified code and [seven call sites](code_progress.md#duel-profile-weights-and-status-reads), labels open |
| 0x02017860-0x020178a0 | [`RomFile_ReadRange`](../src/main/duel_profile.c) | Read a range from a fixed path and return the read result. Both [opponent status readers](formats/opponents.md) request 12 bytes. | verified code, cartridge calls intercepted |
| 0x020178a0-0x02017bf8 | [`Portrait_KeepOrientation`](../src/main/portrait.c) | Test the NPC number or packed face and style. A zero return makes overlay 21 mirror a 64 by 64 portrait. | verified code and [both call sites](code_progress.md#portrait-orientation) |
| 0x02017bf8-0x02017e88 | `Portrait_LoadFace`, `Portrait_LoadHair` | Select the directory, expression and side, retry without the side if absent and copy OBJD tiles. NPCs skip the hair layer. | verified with [controlled file results](code_progress.md#portrait-tiles-and-npc-ids) |
| 0x02017e88-0x02017edc | `Portrait_GetBaseNpcId`, `Portrait_GetBustupId` | Both take a signed remainder modulo 1,000. The second handles four exact IDs first. Overlays 1 and 3 pass its result to `bu%03d` formats. | verified [ID tests and format strings](code_progress.md#portrait-tiles-and-npc-ids) |
| 0x02017edc-0x020180d0 | [`src/main/duelist.c`](../src/main/duelist.c) | Build a 100-byte player record, append the first saved deck or construct the opponent record and deck from an ID. | verified [500 bytes, 26 relocations and calls from overlays 6 and 7](code_progress.md#duelist-records) |
| 0x020180d0-0x02018230 | [`src/main/deck_list.c`](../src/main/deck_list.c) | Deck file paths, names and participant IDs. | verified code and [filename index](formats/cards.md#deck-filename-index) |
| 0x02018230-0x020185dc | `src/main/deck.c` | Decks: load a `.ydc` file (counts at +8, then main, extra and side lists), enforce the per-card limit, store and restore deck slots with their names | verified (code); side/extra naming likely |
| 0x020185dc-0x0201884c | [`src/main/duel_slot.c`](../src/main/duel_slot.c) | Copy the player profile to a slot and select a saved deck or accept one from the caller. | verified [624 bytes, 59 relocations and both deck paths](code_progress.md#player-slots) |
| 0x0201884c-0x02018bf8 | [`src/main/duel_slot.c`](../src/main/duel_slot.c) | Select a partner from a download or the deck list. Set up opponents by explicit or mapped row. | verified [940 bytes, 61 relocations and the overlay 21 call](code_progress.md#partner-and-opponent-slots) |
| 0x02019ca4-0x0201ada8 | [Deck participants](../src/main/deck_participants.c) | Map deck indices to participants, resolve NPC portraits and find the canonical row for each ID. | verified [two switches and ten portrait calls](code_progress.md#deck-participants-and-opponent-status) |
| 0x0201ada8-0x0201af1c | [Opponent status](../src/main/opponent_status.c) | Read the explicit or mapped row and optionally substitute its second halfword. | verified [lookup paths](formats/opponents.md#lookup-paths) |
| 0x0201af1c-0x0201af98 | [Link duel](../src/main/link_duel.c) | Test the local slot, route messages by session slot or all peers and check the player count. | verified [routing and predicates](code_progress.md#link-duel-messages) |
| 0x0201af98-0x0201b0d0 | [Mode 5 target](../src/main/duel_target.c) | Return one of 23 card IDs or zero for other indices. | verified [caller and name comparison](code_progress.md#mode-5-target-cards) |
| 0x0201b514-0x0201b5e0 | [NTBG block lookup](../src/main/ntbg.c) | Walk the file by block size. Return the palette byte count, colors, map or tile data. Both portrait loaders use `Ntbg_GetObjectTiles` to skip the [aligned OBJD table](formats/ntbg.md#objd-tiles). | [matching C](code_progress.md#ntbg-block-lookup) |
| 0x0201b5e0-0x0201ba04 | [NTBG transfers](../src/main/display_ntbg.c) | Load ordinary or extended palettes, adjust map entries, select screen blocks and copy whole maps or cropped rows. | [matching C](code_progress.md#palette-and-screen-transfers) |
| 0x0201ba04-0x0201c0b4 | [NTBG graphics loading](../src/main/display_graphics.c) | Split BGDT crops, clear packed 4-bit pixels, load OBJD tables and dispatch blocks by tag. | [matching C](code_progress.md#ntbg-graphics-loading) |
| 0x0201c0b4-0x0201c1bc | [Texture loading](../src/main/display_graphics.c) | Walk texture and palette blocks from either transfer queue. | [matching C](code_progress.md#nttx-texture-loading) |
| 0x0201c1bc-0x0201d094 | [Tile writers](../src/main/display_expand.c) | Expand packed pixels with or without map updates and copy single-tile rectangles across destination tiles. | [matching C](code_progress.md#ntbg-tile-expansion) |
| 0x0201d094-0x0201d9b4 | [Cell rendering and resources](../src/main/display_cell.c) | Control playback, transform and clip sprites, allocate one player per sequence, retain bank files and upload character and palette data. | [matching C](code_progress.md#cell-resources-and-palette-uploads) |
| 0x0201d9b4-0x0201dc34 | `SaveNotice_Draw` | Clear both engines, load a language-specific font and draw a three- or eight-line message. | [original object](toolchain.md#save-notice-display-helpers) |
| 0x0201dc34-0x0201e08c | [Save notices](../src/main/save_notice.c) | Set screen routing and BG1 controls, report read and write errors, recover corrupt data and handle the Wi-Fi message. | [matching C](code_progress.md#save-and-wi-fi-notices) |
| 0x0201e08c-0x0201ef98 | [Script backgrounds](code_progress.md#script-backgrounds) | Type 4 pool at 0x02111568, 14 commands, scrolling on both engines, queued loads and palette transfers. | [14 functions in C](shift.md#script-backgrounds-on-both-engines), original register configuration |
| 0x0201ef98-0x020202a4 | [Script sprites](code_progress.md#script-sprites) | Type 5 pool at 0x02111570, 22 sprite commands, queued OBJ graphics and shared animation banks. | [All 21 functions in C](shift.md#script-sprites-on-both-engines), including OBJ drawing and brightness |
| 0x020202a4-0x020208b0 | [Card panel resources](../src/main/card_info_resources.c) and [animations](../src/main/card_info_animation.c) | Release queued files, manage three animations, set texture coordinates and control both background engines. | [Nine functions in C](#card-information-panel), original quad renderer at 0x020202ac-0x020204fc |
| 0x020208b0-0x02020cdc | [Card panel setup](../src/main/card_info_panel.c) | Initialize the panel, select background or sprite graphics, load link icons and request a refresh. | Nine functions in C, 1,068 code bytes, 172 path bytes, 180 BSS bytes and 72 relocations |
| 0x02021140-0x02021e04 | [Card panel pages and icons](../src/main/card_info_pages.c) | Card, field cursor, name and description rendering, page controls, indicator, sprite attributes and [icons](#card-panel-icons). | [23 functions in C](#card-names-and-page-indicators), 3,268 code bytes, 336 data bytes, 92 calls and 60 data references in the code |
| 0x02021e04-0x02022380 | [Card panel statistics](../src/main/card_info_stats.c) | [Statistics, timers and description marker search](#card-panel-statistics). | Three functions in C, 1,402 code bytes plus two bytes of alignment, 208 data bytes, 67 calls and 17 data references |
| 0x02022380-0x02022bf4 | `CardInfo_DrawPanel` | [Monster headings, description selection and page updates](#card-description-pages). | Original Thumb object, 0x874 bytes, six callers across five overlays |
| 0x02022bf4-0x02022d70 | [Card panel helpers](../src/main/card_info.c) | Link icon, animation cleanup, description mask and access to nine shared words at 0x021115b8. | Seven functions in C, original file boundary open |
| 0x02022d70-0x02023750 | `src/main/card_lists.c` | Frames, types, artworks, names, summoning conditions, Spell Speeds, turn counts, level-up lines and Speed Spells. The 39 tables occupy 0x0209ba10-0x0209c56c. No caller for the 12 cids at 0x0209bacc has been found. The preceding function at 0x02022d08 shares globals with 0x02022cec and 0x02022cb8, and the preceding table at 0x0209b984 is used at 0x02022180 | verified code and data, original file boundary likely |
| 0x02023750-0x020240f0 | `src/main/card_archetype.c` | The archetypes: 112 tests reached by number through `Card_IsInArchetype` (table `sArchetypeChecks`) and eight more functions outside the table, nearly all a binary search of one list of cids (`.rodata` 0x0209c56c-0x0209d298). `include/card_archetype.h` labels 105 of the 112 (`ARCHETYPE_*`) | verified (code); names from the lists, see Names |
| 0x020240f0-0x020246c8 | `src/main/pac_block.c`, `pac_path.c`, `pac_init.c` | [PAC index cache](formats/pac.md#how-the-game-reads-them). Eleven functions and the [four BSS objects at 0x02112488–0x0211A79C](formats/pac.md#cache-storage-and-replacement) link from C. `Pac_TakeBlock` (0x020241e4) and `Pac_GetIndex` (0x02024354) still use original code. [`RomFile_Lookup`](../src/main/pac_init.c) at 0x02024598 matches all 304 bytes and nine relocations. | [all member offsets and sizes checked](formats/pac.md#verify-the-linked-index-cache) |
| 0x020246c8-0x02024778 | `src/main/rom_file.c` | `RomFile_*`: open, seek (set/current/end), size, and read straight from the cartridge | verified |
| 0x02024778-0x02024e34 | `src/main/script.c` | Script contexts (`sScriptSystem`): up to 8, each a script with up to 162 objects; start, stop, pause, resume, update and draw | verified (code); purpose open |
| 0x02024e34-0x020259b4 | `src/main/script_interp.c` | Script interpreter (`sScriptState`, types in `include/script.h`): 32 global and 32 per-object 16-bit variables, a 4-deep call stack, 13 arithmetic ops (including sine and cosine), conditions, 4 triggers per object, 256 data slots, a random number generator (`seed * 0x343FD + 0x269EC3`), and move commands that ease a 3-component value towards a target (linear, or a shake that dies down; table `sScriptInterpFuncs`). Ends with `ScriptLoad_Queue`, which queues a load request | verified (code); what the scripts drive is open |
| 0x020259b4 | `ScriptLoad_Cancel` (not matched) | Cancels queued requests by callback or callback argument | verified (code) |
| 0x02025ab4-0x02025dd4 | `src/main/script_load.c` | Queue of 144 load requests inside the interpreter state (+0x12B4): pictures picked by path (`/card16/`, `/card128/`, `/card64/`, `/card24/` + a 4-digit number, `/monmini/`), plain files, and uploads to the extended OBJ palettes of the sub screen (`GXS_LoadOBJExtPltt`); run, count, flush | verified (code) |
| 0x02025dd4-0x02026720 | `src/main/script_camera_pool.c`, `script_camera_run.c`, `script_camera_state.c` | Script cameras (object type 1; pool `data_02121a0c` of 0xD0-byte objects, `include/script.h`): init puts the 3D engine on BG0 of the main screen (DISP3DCNT, fog, clear color, viewport), create, delete, a command runner (0x20-0x2C: position, target, up vector, offset, their eased moves, BG0 priority and visibility, clear color), reset, stop, read the vectors. Not matched yet, so the file is split: `ScriptCamera_InitPool` (init) and `ScriptCamera_Draw` (loads the look-at and perspective matrices; draft in the notes) | verified (code) |
| 0x02026720-0x02026a0c | `src/main/script_lights.c` | Script lights (object type 2; pool at 0x02121a14): four lights per object with a direction and a BGR555 color, set by commands 0x30-0x32, loaded into `LIGHT_VECTOR`/`LIGHT_COLOR`; the default is four white lights from the corners of a cube. Owns `.rodata` 0x0209d298-0x0209d2c8 | verified (code) |
| 0x02026a0c-0x02028f0c | `src/main/script_obj3d.c` (not `complete`) | Script 3D objects (object type 3; pool `data_02121a1c` of 0x15C-byte objects, `include/script.h`): each is a polygon list (triangles or quads with an optional texture loaded by path into texture/palette VRAM) or a model. Command runner 0x40-0x76 (create, delete, position/rotation/scale/alpha/offset/frame and their eased moves, texture, colors, light mask, polygon ids, model animations); the polygon drawer writes the 3D registers itself (`MTX_*`, `DIF_AMB`/`SPE_EMI`, `TEXIMAGE_PARAM`, `POLYGON_ATTR`, `VTX_16`); polygon ids come from three ranges of the 64 ids (0x6C). A model (`ScriptObj3d_SetModel`) loads `<dir><name>.narc.LZ` (from heap 1 for `/monmodel/` and some `/effect/` files, among them `m4766eff`-`m5000eff` and `duel_win`/`lose`/`draw`; the eight `/effect/Stage_*` files are read with another loader, `func_01ffa4e4`), mounts it as `ARC:` and reads `<name>_mdl.bin` plus, by flag, `_texptn`, `_mdlanm`, `_matanm`, `_texanm` and `_visanm`; up to two more archives replace its animations (`ScriptObj3d_LoadAnims`). The render object it creates (0x01ff.... functions in ITCM, probably a 3D model library) gets the object's state every frame (`ScriptObj3d_UpdateModel`). Init (`ScriptObj3d_InitPool`) calls `ScriptObj3d_SetPolygonIdRanges` with a second argument, 0, that the function does not read. Not matched yet: the polygon drawer (`ScriptObj3d_DrawPolygon`) and `ScriptObj3d_SetPolygonIdRanges` | verified (code) |
| 0x02028f0c-0x02029744 | `src/main/script_screen_fx.c` | Script 2D screen effects (object type 6; pool at 0x02121a54 of 0xEC-byte objects, `include/script.h`): command runner 0xB0-0xBA sets, by mode, the master brightness of both screens (`MASTER_BRIGHT`, mirrored in `data_020b910c` +0x24/+0x26), one of the four windows (`WIN0H`/`WIN0V`..., `WININ`/`WINOUT`, DISPCNT bits 13-14; a window with no area, or one covering the full width, is hidden) or the color blending of one screen (`BLDCNT`, through library functions `G2x_SetBlendAlpha_` and `G2x_SetBlendBrightnessExt_`), with eased moves for the brightness, the window corners and the blend coefficients. See also [type 4](code_progress.md#script-backgrounds). See [type 5](code_progress.md#script-sprites) for OBJ buffers. | verified (code) |
| 0x02029744-0x0202bb90 | `src/main/card.c` | Card database (`include/card.h`; state `sCardDb`, 0x30 bytes): the caller hands over a 0x44-byte block that receives the loaded files (`Card_InitFiles`). Either loads `bin2/CARD_Prop.bin`, `CARD_IntID.bin` and `card/CARD_5bg24x32_idx.bin` whole and, with a language, `CARD_Indx_#`, `CARD_Name_#`, `CARD_Sort_#` and entries 500-579 of `DLG_Indx_#`/`DLG_Text_#` (`Card_LoadAll`, `Card_LoadDialogTexts`), or loads only `CARD_IntID.bin` and reads `CARD_Prop.bin` records on demand into a cache of 301 records, found through a binary search tree (`CardCache_Get`) and filled first with the cards of the four decks of `gDuelSetup` (`Card_LoadWithCache`). `Card_GetInternalId`/`Card_GetPropIndex` turn a cid into an internal id, `Card_GetCid` an internal id into a cid (`docs/formats/cards.md`, "Internal ids"). The text getters read a card's name or description through `CARD_Indx_#`, or the furigana versions in Japanese (`Card_GetRubyName`, `Card_GetRubyDesc`); three cids with no record (`CID_TERRORKING_SALMON`, `CID_D_D_TRAINER`, `CID_ABARE_USHIONI`) take their names from the game texts (`GameText_Get` 0xC58-0xC5A). The database owns `.rodata` 0x0209d2f8-0x0209d474 and `.bss` 0x02121a5c-0x02122918. It provides the `CARD_Prop.bin` record of a card, its place in name order and back (`CARD_Sort_#`, `CARD_Sort2_#`), its 64 genre bits (`CARD_Genre.bin`), the cards linked to it through `CARD_Link.bin` (`Card_FindLinkedCards`, with 13 name checks, the 112 archetype checks of `Card_IsInArchetype` and groups), and the two rarity and pack slots of `CARD_Pack.bin`, the cards of a pack (`Card_ListPackCards`; `CARD_PACK_ALL`, 60, lists every card in a pack but tokens, the Egyptian Gods, the Speed Worlds, seven alternate artworks and Shiba-Warrior Taro) and the card with a password (`CARD_Pass.bin`). Then the text functions: `Text_ReadDialog` reads one dialog text from the files; texts given as a string or as a text id below 0x20000 (`Text_Copy`, `Text_Append`, `Text_FormatString` for "%s", `Text_FormatNumber` for "%d", `Text_StripCodes` for "@" and a digit), `Text_Get`, which for id 1 composes a text from a list of tokens that overlay 3 fills in (dialog texts, card names, race and attribute names, numbers) into `sComposedText`, the names of races, attributes, types and icons from the dialog texts 500-579, and the getters of a card's `CARD_Prop.bin` fields (formats in `docs/formats/cards.md`). From 0x0202ac90 it also handles list limits, the collection, artwork, pack and duel texts, and loading or freeing individual tables | verified (code) |
| 0x0202bb90-0x02030e44 | `src/main/save.c` | [Cartridge save format](formats/save.md), including two directories, block allocation and recovery, the SYS_ profile, story and history copies, packed decks, event stamps and downloads. Owns `.rodata` 0x0209d478-0x0209d4b8, `.data` 0x020abcb8-0x020abde0 and `.bss` 0x02122920-0x02122984 | verified code and data |
| 0x02030e44-0x020310e4 | `src/main/overlay_session.c` | Overlays 6 and 17 share four slots, a timer and eight packed options in a 0x44-byte object at 0x021273a4. Overlay 6 compares the 64-bit start time at +0x24 with the RTC at 0x0219c2a8. Only the low twelve bits at +0x3C take part in the option transfers | verified accesses, individual options open |

`File_OpenLocalized` builds a path using bits 8-10 at `gSaveProfile + 0x2438`, with an English fallback
if the file is absent. Its letters at 0x020a9cd8 are `j`, `e`, `g`, `f`, `i`, `s`, `k` and
`r` in the same order as the language names at 0x0209d2f8. For Japanese (0),
`Card_GetRubyDesc` tests bit 14 of the same word for furigana. It uses two literals,
0x0212406c and 0x2438, through `SaveProfile` in `include/save.h`. The deck code reaches
the field through a smaller view at +0x2400 with +0x38 in the load
([address generation](toolchain.md#statements-arguments-and-addresses-verified-with-dsi12p1-and-the-flags-above)).

### Font sheet loaders

Four [FW readers and cache helpers](formats/fw_font.md#file-backed-glyphs)
at 0x02002328–0x02002F1C handle advance widths, single-byte and wide
glyphs and cache invalidation. The next four [glyph helpers](../src/main/text_page.c)
at 0x02002F1C–0x020030C0
prepare [FW copies](formats/fw_font.md#glyph-copy-and-palette-indices)
and compute [Korean spacing](formats/lcfont.md#korean-shifts-and-advances).
Together with the seven loaders and helpers from 0x020030C0 to
0x02003368 and the [page helpers](#text-page-helpers) they form one
link unit. The loader code precedes the page code, but the page
precedes the sheets in BSS. Splitting them creates a link order cycle.
The 31 functions account for 4,656 code bytes and 16 bytes of alignment.
Their unit owns 304 bytes of writable data, 224 bytes of read-only data
and 8,792 bytes of BSS. All 79 code and 41 data relocations match.
The 128 bytes before `gFontNames` hold the four-bit masks at 0x0209B494,
the fixed palette at 0x0209B4B4 and the eight-bit masks at 0x0209B4D4.
Check the order of the equal-size tag arrays, 4 KiB buffers and path
tables when changing declarations. The eight pointers at 0x020A27B0
select five wide FW paths followed by Korean sizes 10, 12 and 14.
The path strings themselves still come from the original object.

Each mask bit selects one [row](../include/font.h). The two columns
of `gFontNames` at 0x0209B514 select the Latin and wide stems.
The [sheet table](dsd_fixes.md#card-panel-fields-and-the-text-page)
at 0x020B258C holds the corresponding pointers. The path templates
at 0x020A278C, 0x020A2798 and 0x020A27A4 select the same three
formats in this order.

| Rows | Members | Pair loader lookup |
| --- | --- | --- |
| 0–4 | [FW](formats/fw_font.md) heights 8, 10, 12, 14 and 16 | Start with `/font/%s.bin` |
| 5–8 | [LCFont](formats/lcfont.md) heights 8, 10, 12 and 16 | Start with `/LCFont/%s.LZbin` |
| 9–11 | LC Latin and Korean | The wide member falls through to `/LCFont/%s.bin` |

The pair loaders remap bits 6 and 7 to 9 and 10 for Korean. They
try the next format on a miss without checking the end of the array.
The European PACs lack the FW16 pair and LC_KOR14. Row 11 shares
its Latin name with row 7. Avoid requesting unavailable pairs.

* `Font_LoadPairs` clears the table and allocates both sides in heap
  group 2. `Font_LoadInto` keeps existing entries and writes both sides
  into caller storage. Each destination and the deduction from the
  remaining capacity round up to a multiple of four. The requested
  slots must be empty. An occupied slot loops at 0x020031F4 before
  formatting the path. The [file reader](code_progress.md#localized-file-loading)
  receives the remaining byte count but never checks it.
* `Font_GetPairBits` returns the bitwise AND of both addresses.
  Two callers in overlay 6 test row 2 against zero. Two nonzero
  values with disjoint bits still give zero.
* `Font_LoadMask` uses literal bits, with one file per row and no
  existence probe. It chooses the wide side only for Korean in
  rows 9–11. The save notices request row 2 or 3.
* `Font_LoadLC08Prefix` allocates 4,096 bytes, loads LC08, copies
  the prefix into the retained block and frees the full sheet.
  The title and duel setup call this path.
* `Font_Reset` releases group 2 on the primary heap, clears all
  24 pointers and invalidates the cached advance size at
  `gTextState + 0x20`. The current language survives.

Run the [loader check](../tools/check_font_loads.py) with Unicorn
and the linked ROMs.

```sh
python tools/check_font_loads.py build/eur build/eur/shift
```

Per link it checks 4,096 masks in English and again in Korean, then
16 loading cases including all ten available pairs with each storage
method. The linked path formatting, PAC lookup, decompressor and
heap run against the ROM. The test supplies cartridge bytes and
intercepts cache maintenance. It compares all loaded bytes, guards,
pointer slots, file arguments and live heap blocks through reset.
The base, mod and 17 shifted layouts passed. Ten changes in emulated
memory per link were detected on the base, `shift` and `shift-handoff`,
including wrong mask shifts, group IDs, capacity updates and copy size.
This check stops before drawing.

### Text page helpers

The [sixteen helpers](../src/main/text_page.c) link from C along
with the default [page](../include/text_page.h) at 0x020B2534.
These helpers account for 496 code bytes, 16 bytes of alignment and
88 bytes of BSS. `TextPage_Init` clears the page, narrows the tile dimensions
to 16 bits, sets the color to 15 and writes 0xFF at +0x28.
The loop at 0x02006274 uses the pixel width at +4 when nonzero,
otherwise eight times the tile width. A negative space advance
disables the override at +0x36 but preserves the width at +0x20.
The end test accepts both a null pointer and a pointer to NUL.
The full test returns the halfword at +0x32 unchanged.

`Font_SetLanguage` selects two-byte text for Japanese (0) and
Korean (6). The [color setters](dsd_fixes.md#card-panel-fields-and-the-text-page)
write halfwords at page +0x40 and +0x42 and full words to the
renderer at 0x020B2468 + 0x18 and +0x28. `TextPage_BuildPalette`
copies the background to slot 0 and foreground to slot 15, including
bit 15. For slots 1 through 14, each five-bit channel is
`(background * (16 - i) + foreground * i + 8) / 16` with integer
division. The card panel loads a separate [fixed palette](#overlay-8-page-turns).

The [helper replay](../tools/check_text_page.py) checks 35 color
pairs, page fields, overlapping pen outputs, both end conditions
and five tilemaps. Filling advances the tile number across rows of
a 32-column map. Recoloring uses its own rectangle and preserves
the tile number and flip bits. Run with Unicorn 2.1.4 after linking.

```sh
python tools/check_text_page.py build/eur build/eur/shift
```

On the base, `shift-ov003` and `shift-handoff` links the checks caught
four separate changes in memory. They removed the rounding bias,
read both coordinates before either store, kept the space override
enabled or wrote both margins to the same field.

### Text layout and wrapping

The [renderer](../src/main/text_page_draw.c) at 0x02006274 links
from C. The drawing and measurement functions in this unit
supply a glyph callback at 36 call sites. The renderer advances
through the input, sets
`page->next` to the first unread byte and restores the previous
language and encoding. The [nine long jumps](dsd_fixes.md#7-long-jump-bl-relocations-inside-one-function-verified)
in this loop all stay within its 3,024 bytes.

**Latin words.** At 0x02006534 the first byte is signed. The scan
at 0x02006564 reads unsigned bytes, so 0x85 can end a word during
lookahead but never takes the initial ellipsis case. Commas, hyphens,
periods and slashes usually break after the punctuation. Exceptions
include `-Fi`, `.nin`, `.com` and punctuation before a double quote,
closing parenthesis or period. A space before `!`, `:`, `;` or `?`
stays in the run and reaches the glyph callback. An opening parenthesis
before one byte and a closing parenthesis stays in the word, too.
At a control between `@0` and `@Z` the width scan can continue past
the control even though drawing stops before it.

**Wide text.** The lookahead at 0x02006A4A uses up to four positions.
The following examples use an eight-pixel advance, x = 0 and the
Japanese setting. The two opening codes are 0x8169 and 0x8175.

| Line width | Input | First line | Second line |
| ---: | --- | --- | --- |
| 16 | `あ（あ` | `あ` | `（あ` |
| 16 | `あ@x（あ` | `あ（` | `あ` |
| 16 | `ああ@4、` | `あ` | `あ、` |
| 24 | `ああ、、` | `あ` | `あ、、` |
| 32 | `あ「あ、、` | `あ` | `「あ、、` |

`@x` toggles permission for an opening mark in the last position.
The test for a prohibited next character still runs first. Lookahead
skips two bytes for each `@` pair. In Korean, the renderer also sums
the rest of the word, including characters after the first four.
The glyph callback receives ASCII with bit 16 set. At size 12 the
period and digit in `가1.` advance three and twelve pixels respectively,
even with the eight-pixel default advance in this test.

**Page limits.** A single-line stop can leave an unread byte and a
clear full flag. For a Latin word wider than the whole line,
0x020067A4 checks that two lines fit. Once drawing begins, each
additional wrap inside that word skips the height check. With a
16-pixel wrap width, 12-pixel lines and 24 pixels of height, `ABCDE`
requests E at (0, 24) and leaves the full flag clear. With only 16
pixels of height, the same word draws nothing and sets the flag.

The [metrics check](../tools/check_text_metrics.py) intercepts the
FW glyph callback for these 38 wrap cases. It compares codes, positions,
pen and width fields, continuation and the full flag. This establishes
the request at the page boundary. Whether a screen reaches it in play
or writes beyond its tile allocation remains open.

The 19 links pass all 38 cases. On the base, `shift` and
`shift-handoff` links, the wrap and control tests traversed all nine
internal long jumps and all six punctuation calls. The wrap cases
rejected 19 separate changes in memory per link, including a changed
result at each of those six calls.

### Text drawing passes

The [13 entry points](../src/main/text_page_draw.c) at 0x02006E44–0x02007418
supply callbacks to `TextPage_Render` at 0x02006274. With the nine
[measurement, resume and wrapping helpers](#text-measurements-and-line-breaks)
and the renderer this unit covers 5,024 code bytes and four bytes
of alignment. The [glyph unit](../src/main/font_draw.c) adds 22 functions,
11,516 bytes of code and 16 bytes of alignment. The three LCFont
blitters account for 2,566 bytes and six address literals. The seven
[FW blitters in ITCM](../src/itcm/font_blit.c) add 6,340 code bytes.
The nine calls from main retain their original Thumb targets.

`TextPage_GetGlyphAdvance` at 0x02006050 checks the override at page
+0x18 first. Korean size 14 then takes 15 pixels. Otherwise wide text
takes the requested size. Single-byte text takes half the size if
+0x3E is set or returns zero for proportional spacing. The four LCFont
entry points set +0x3E before drawing.

| Entry | Passes before the foreground | Final right and bottom margins |
| --- | --- | --- |
| `TextPage_Measure` | None. The only pass uses `Font_SkipGlyph` and a null destination. | Unchanged |
| `TextPage_Draw`, `TextPage_DrawFW8bpp`, `TextPage_DrawLinear`, `TextPage_DrawSinglePass`, `TextPage_DrawLC8bpp` | None | Unchanged |
| `TextPage_DrawShadowed`, `TextPage_DrawLCShadowed` | One at (+1, +1) | (1, 1) |
| `TextPage_DrawOutlined`, `TextPage_DrawFWOutlined`, `TextPage_DrawFW8bppOutlined` | Three widened masks at x − 1 and y − 1, y, y + 1 | (1, 1) |
| `TextPage_DrawLinearOutlined` | All eight neighbors, starting at (+1, +1) | (1, 1) |
| `TextPage_DrawLCOutlined` | Three widened masks at the same offsets as FW, with margins (1, 2), (1, 1), (2, 1) | (2, 2) |

Run the [drawing check](../tools/check_lcfont_draw.py) with Unicorn 2.1.4.
It compares 64 advance decisions and intercepts the renderer to check
35 calls, including the Thumb bit, destination, coordinates, margins
and color state. A separate machine runs the linked renderer and
compares [LCFont output](formats/lcfont.md#drawing-into-tiles) on
64 pages. These are tile buffers before screen composition.

```sh
python tools/check_lcfont_draw.py build/eur build/eur/shift
```

On the base, `shift` and `shift-handoff` links, the checks caught 16
independent in-memory changes per link. These included redirecting the
first callback to the measurement stub, dropping the LC outline's
fixed spacing flag, reducing the size-14 Korean advance, shortening
the Korean cache clear and changing a lane in each mask table.

### Text measurements and line breaks

The [line start test](../src/main/font_draw.c) at 0x0200608C reads two
bytes even for a single-byte character. The page renderer calls it
at six sites between 0x02006AD4 and 0x02006D5C. Card descriptions use
the wrapper at 0x02007610. All seven languages reject 34 Shift JIS
pairs, including Japanese punctuation and small kana. Korean also
rejects eight ASCII bytes (`! ) , - . / ? ~`) regardless of the next
byte. At two eight-pixel cells per row, three ordinary wide glyphs end
at x = 8 on row two. Replacing the third with a Japanese comma moves
the second glyph to the next row with it, so they end at x = 16.

The [seven measurement helpers](../src/main/text_page_draw.c) at
0x02007418–0x020075A8 run the shared renderer with `Font_SkipGlyph`.
The four width functions return the final x on a 128 × 2 tile page.
Only `Text_MeasureWidth` and `Text_MeasureWidthWithAdvance` check for
a null string before rendering. For multi-line text the renderer
clears `gTextState[7]` at 0x0200630E and tracks the maximum glyph x
at 0x02006DFA. The other helpers use caller-supplied dimensions.

| Function | Result |
| --- | --- |
| `Text_MeasureBounds` | Maximum x in the upper half, final y in the lower half. |
| `Text_MeasurePackedPen` | Adds the final x shifted by 24 bits to the bounds. A maximum x of 264 carries one into the upper byte. Overlay 19 tests that byte at 0x02154D68. |
| `Text_MeasureLineIndex` | Low 16 bits of y divided by the caller's line advance. Overlay 19 distinguishes zero and one at 0x021541C4. |

`TextPage_Resume` at 0x020075A8 returns true only if the next pointer
is null on entry. It decrements the byte at +0x29 and reloads it
from +0x28 when the old count was zero. In that case the optional
callback at +0x4C receives the page, next text, tiles, starting x,
current y and size. The routine saves the horizontal offset at +0x2C
and clears the next pointer if it now points at NUL. The last draw
therefore still returns false. The default +0x28 value of 0xFF lets
the renderer process the whole page. Other values select the page's
language and resume from the saved offset.

Run the [metrics check](../tools/check_text_metrics.py) with Unicorn
2.1.4. The full sweep tries all 65,536 pairs in Japanese and Korean
and a smaller set in each other language. Each link also runs 53
measurements and seven ticks, including a real two-letter draw with
the 8-pixel Latin LCFont sheet. The test seeds the callback fields
directly and compares tiles, pen positions, language restoration and
the idle result. It covers the page in memory before screen composition.

A separate machine intercepts the glyph and marker callbacks for
13 control strings. The renderer recognizes the marker byte at page
+0x54 at a token boundary. With a callback at +0x50, `##A` reports
the position of A twice for both FW draws. The LCFont single pass
consumes the markers without calling back. In a Latin word, `A#B`
draws all three characters. A marker at the end of `A #` has no
following glyph to trigger it.

With x = 2, eight-pixel advances and a 32-pixel line, `AB` followed
by two spaces reaches x = 34 before wrapping. The page stores 34 at
+0x24 and the global maximum stays at 18. The check also covers tab
indentation, carriage return, the extra pixel on a size-12 Korean
line break, profile bit 20 at +0x54 for `@M` and `@F`, color controls
and language changes through `@J`, `@K` and `@O`.

```sh
python tools/check_text_metrics.py build/eur build/eur/shift --all-pairs
```

On the base, `shift` and `shift-handoff` links, the checks caught
14 independent changes in memory per link. These included redirecting
the Japanese comma case, changing the Korean language check, reducing
the width to 127 tiles, changing both shifts used for packed results
and writing the offset to +0x2E.

### Formatted output

The [formatter and its three output helpers](../src/main/format.c)
link from C. The helpers account for 118 bytes and `OS_VSNPrintf`
at 0x02007690 adds 1,682 bytes. Two alignment bytes precede
`Format_WriteString` and two follow the parser. All 20 references
match in offset, type, symbol and addend. The SDK wrappers still
link from their original objects. `OS_VSPrintf` loads
a Thumb pointer at 0x0205092C and supplies capacity 0x7FFFFFFF.
`OS_SNPrintf` passes the caller's capacity through a BLX at 0x02050948.

The formatter keeps remaining capacity at SP + 0x30, the logical
write address at +0x34 and the original destination at +0x38.
Only the [first two words](../include/format.h) reach the helper
loads and stores. Each helper advances the address by the full
requested length even after the last available byte. Only bytes
actually written reduce capacity.

| Start | Helper | Calls from the formatter | Behavior |
| --- | --- | --- | --- |
| 0x02007618 | `Format_WriteByte` | 6 | Emit one byte if space remains. |
| 0x02007630 | `Format_Pad` | 7 | Repeat a byte up to the remaining capacity. |
| 0x02007660 | `Format_WriteString` | 3 | Copy a bounded byte span, including embedded zeros. |

Both loops ignore nonpositive counts. At 0x02007CFA the parser
writes a terminator at the cursor if space remains. If the buffer
filled, it replaces the last byte. Capacity zero suppresses both
stores. The return value and the counts written by `%n`, `%hn`
and `%lln` still use the full length. `%hhn` skips the store and
leaves the argument pointer unchanged.

A few other cases distinguish this parser from a host formatter.

- The flag loop at 0x02007706 accepts a plus only after a space.
  With argument 12, `%+d` stays literal and `% +d` produces `+12`.
  `%#x` stays literal as well. `%p` emits eight lowercase hex digits
  and adds a leading `0x` only for a nonzero value.
- In Japanese and Korean, bytes 0x81–0x9F and 0xE0–0xFC consume a
  following nonzero byte literally. A final lead byte is copied
  alone. The test puts a percent sign after each candidate byte
  to expose the decision. For example, 81 25 73 stays unchanged
  in these two languages. In the other five, an argument of `ABC`
  gives 81 41 42 43. This is a parser probe using synthetic bytes.

```sh
python tools/check_format.py build/eur build/eur/mod build/eur/shift
```

The [Unicorn check](../tools/check_format.py) runs 54 helper cases
and 4,078 format calls per link. It checks every output store,
the return length, guards and the 16 call sites. It also builds
eight paths through `OS_SPrintf` and `OS_VSPrintf` using the linked
Latin font path and names. The base, mod and 17 shift links agree.
The base, `shift` and `shift-handoff` checks each detected eight
independent changes to cursor arithmetic, remaining capacity,
copying, the lead-byte test, termination and the return count.
These are controlled calls. They do not establish which unusual
format strings occur in play.

Seven additional `%llu` traces check the arguments and call sites
for every digit. Zero bypasses division. An initial high word of zero
selects `_u32_div_f` at +0x51C. Otherwise the formatter keeps using
`_ll_udiv` at +0x548 and `_ull_mul` at +0x554 even after the quotient
fits in 32 bits. Subtracting ten times that quotient gives the digit.
This accounts for all 20 relocations in the parser together with the
16 output calls and the `gTextState` pointer at +0x2C0.

The [arithmetic checks](#64-bit-integer-arithmetic) and decimal traces
passed on all 19 links. On the base, `shift` and `shift-handoff`, each
check run caught ten changes in memory to operation selection, sign,
cross products and decimal operands. Changing the high word of the
multiplier from zero to one leaves the printed digits intact. The
argument trace still catches the change.

#### Formatter arguments

The four entry points agree on a sequence of four-byte argument
slots. The [test](../tools/check_format.py) records r0–r3 on entry
to `OS_VSNPrintf` and every load from the argument list. SP in the
table is the caller's stack pointer before entering the wrapper.

| Entry | First slot | Capacity passed to the parser |
| --- | --- | --- |
| `OS_VSNPrintf` | Supplied in r3 | r1 |
| `OS_VSPrintf` | Supplied in r2 | 0x7FFFFFFF |
| `OS_SNPrintf` | Saved r3 at SP − 4 | r1 |
| `OS_SPrintf` | Saved r2 at SP − 8, then saved r3 at SP − 4 | 0x7FFFFFFF |

The load width depends on the conversion. Each of the two wide
integer paths reads consecutive words, low first. In `%i:%lld:%llu:%d`
the first wide value starts four bytes into the list. There is no
extra alignment between arguments.

| Conversion | Load addresses | Bytes per load |
| --- | --- | ---: |
| `%hhd`, `%hd` | 0x02007AB4, 0x02007AC8 | 1, 2 |
| `%hhu`, `%hu` | 0x02007A22, 0x02007A36 | 1, 2 |
| `%lld` | 0x02007ADC, 0x02007AE2 | 4, 4 |
| `%llu` | 0x02007A4A, 0x02007A50 | 4, 4 |

In `%.*c/%*q:%x` the precision and width consume one word each,
even though both conversions stay literal. With arguments 1, 2 and
1234 the result is `%.*c/%*q:4d2`. The count test observes a halfword
for `%hn`, one word each for `%n` and `%ln`, and two words for `%lln`.
These stores still occur at zero output capacity.

Five input lists give 40 traces per link. Both bounded entries run
at capacities 0, 3 and 63. The other two run once per input. All
19 links passed. The base, `shift` and `shift-handoff` each caught
11 changes to loads, count stores and wrapper arguments in Unicorn.
For instance, changing the byte load at 0x02007A22 to a halfword
load still prints `128` for `%hhu` with 0xA5A50080. The trace detects
the extra byte. See the [compiler comparison](toolchain.md#testing-a-compiler-or-a-flag)
for how to check the code and relocation sites independently.

#### Formatter dispatch

After subtracting the code for `o`, the parser compares the unsigned
index with nine. It reads a signed halfword at +0x1CC + twice the
index and adds it to +0x1CE. All offsets are from the parser entry.

| Conversion | First target | Behavior |
| --- | --- | --- |
| `o` | +0x1E0 | Select base eight. |
| `p` | +0x1F4 | Set the prefix flag and precision eight, then take the `x` path. |
| `q`, `r`, `t`, `v`, `w` | +0x336 | Keep the text literal. |
| `s` | +0x25E | Read the string pointer. |
| `u` | +0x1E8 | Keep base ten and select unsigned output. |
| `x` | +0x344 | Select base sixteen. |

The neighboring `n` and `y` skip the table. Uppercase `X` reaches
+0x344 after changing the digit offset. The [test](../tools/check_format.py)
checks the load and first destination as well as the final string.
With `% +0*.*` the starting flags are 0x13. The `h`, `hh`, `l` and
`ll` paths supply 0x40, 0x100, 0x20 and 0x80 to the same update at
+0x180. The unsigned paths merge 0x1000 at +0x34A.

All 19 links passed 23 dispatch traces each, including incomplete
and repeated modifiers. In Unicorn the base, `shift` and
`shift-handoff` each caught 20 independent edits to the entries,
bound, flags, precision and base. See the [compiler listing](toolchain.md#testing-a-compiler-or-a-flag)
to compare the slots and the code on both sides of the literal pool.

### Card information panel

The [setup unit](../src/main/card_info_panel.c) owns the 180-byte
[panel state](../include/card_info.h) at 0x02111bc8. Overlay 6 calls
`CardInfo_InitPanel(1, 2)` at 0x0218f3e4. Overlay 8 passes 2 and 3
at 0x0216bf30. Overlay 3 passes 7 and 8 at 0x0218c680 and then calls
`CardInfo_EnableSprites`. These select sub BG2 and BG3 plus OBJ.

Initialization clears both three-pointer arrays **before** disabling
the panel. If it was already off, the animation slots stay untouched.
Otherwise the three active flags are cleared without freeing the old
pointers. The description mask resets to −1. A nonzero link mode
reserves 16 pixels and reduces the width from 256 to 240.

Overlay 6 reads the enable flag at 0x0218f7d4 and the separate card
flag at 0x0218e474. Initialization sets the ID to −1 but preserves
the card flag. Enabling resets both. The update at 0x02020cdc tests
for a positive ID before mapping 1 to 0. Overlay 8 selects display
mode 0, 1 or 2 at 0x0216be6c. Each selection requests a refresh even
if the stored ID still matches.

Enabling hides the two planes and releases the three slots before
setting up the page controls. On the main engine the panel clears
24 rows in each map. In sprite mode it programs sub BG2 and BG3,
clears all 32 rows of the first map and fills the second with tile
0x40. The [six paths](dsd_fixes.md#card-panel-graphics-paths) select
the page controls and two families of link icons. Mode 0 skips the
icons. Mode 2 selects `wf` and the other tested modes select `wl`.

The panel holds three animation slots at 0x021115dc. Each 20-byte record
stores two fixed-point coordinates, a sequence index, alpha and an active
flag. The loader retains the cell and sequence banks and frees the image
and palette files after upload. Calling the release routine twice frees
each bank once. The nine words immediately before these slots belong to
a separate array in the [same BSS section](dsd_fixes.md#card-panel-paths-and-animation-slots).

`CardInfo_DrawAnimation` sets byte 11 to 16 before the SDK copies a
60-byte sprite. The remaining bytes are uninitialized here. Only active
slots advance the player. Alpha 31 uses the OAM manager and software
sprite camera. For other positive values, the game visits the objects
in reverse order and emits a textured quad for each one. An active slot
resets the manager even at alpha zero. The quad renderer at 0x020202ac
still comes from the original object. It uses two game tables at
0x0209b870 and 0x0209b8a0 for texture size codes and two SDK tables at
0x020a169c and 0x020a1684 for OBJ widths and heights in pixels.

Run the [panel check](../tools/check_card_info.py) with Unicorn installed.

```sh
python tools/check_card_info.py build/eur build/eur/shift-handoff
```

The setup check crosses all three layer pairs with link modes 0–3
and both initial enable states. It compares all 64 panel bytes,
the display registers, 64 KiB of mapped BG memory and each 40-byte
graphics request. It checks all six paths with `RomFile_Lookup` and
the linked ROM's `duel2d.pac`. File loading, palette transfers,
graphics uploads and link mode are intercepted. The test verifies
the requests up to the upload call. The final image in play remains
unverified.

Ten independent in-memory changes failed this check on each of the
base, shift and shift-handoff links. They shortened one of the two
pointer clears, changed the width, skipped a mask or plane write,
changed the sub BG3 character base, shortened the second map clear,
changed a page palette or icon offset, or skipped the refresh flag.

The animation check supplies decoded [ActivateIcon files](formats/ncgr.md) from
each ROM. It compares all 8,192 texture bytes and 512 palette bytes at the
transfer calls, then checks 30 register writes for each of the two sequences
at (144, 64) with alpha 8. It also checks opaque, hidden and inactive draws.
File access, hardware setup, transfers and OAM manager calls are intercepted.
For background IDs −1 through 10, four scroll pairs per ID check the
nine-bit wrap on each axis. IDs 0–3 and 5–8 select main and sub BG0–3.
The other tested IDs produce a zero mask and no register write.

**Card changes and the upload queue.** The [update check](../tools/check_card_info_pages.py)
runs 288 combinations per build. For the main backgrounds, cross
IDs −1, 0, 1 and 0x0d48 with link modes 0 and 2, all three display
modes, previous IDs 0 and 0x0d48, both enable states and both refresh
states. Repeat without a link on the sub backgrounds in sprite mode.
Disable animations for this matrix. Intercept the name, stats and page
indicator draws, language selection, allocation, file access and graphics
uploads. The original code clears the maps and text tiles, copies colors
and runs the script queue.

With the panel enabled, a changed nonpositive ID clears the first
three name rows for 31 tiles each, or 29 in link mode. On a positive
ID, the panel runs the draw calls if the normalized ID changed or
a refresh was requested. In background mode, mode 1 sends ID 0 to
`CardInfo_DrawStats` and restores the requested ID. Mode 2 sends
the requested ID and leaves the stored ID at 0. The sprite path passes
the normalized ID in all three modes. Modes 1 and 2 clear the stored
ID before the queue decision. A nonzero ID can therefore queue a new
image even on a refresh of the same card.

Ten cases reach `ScriptLoad_Queue` at 0x0202103a. Each uses a type 3
request with key `a`. For the back, the request carries the result of
`Card_LoadFrame128(-1)`. For the face, the panel submits the frame
immediately, copies its last 16 palette entries into the picture and
frees the frame. The queued 8 × 8 tile picture starts at (2, 4) on
a 32 × 32 map. The check compares all 40 target bytes and 60 request
bytes, advances the tail and head from slot 143 to 0 and verifies
that [the consumer](../src/main/script_load.c) releases the file and
calls `CardInfo_FreeQueuedFile` on the target exactly once. Picture and
palette buffers are synthetic. Final pixels in play remain open.

**Cursor and pages.** The [page controls](../src/main/card_info_pages.c)
link from C. `CardInfo_GetCardId` returns 1 for a stored zero and
preserves −1. `CardInfo_ResetCard` skips a stored zero. Otherwise it
selects sub graphics mode 0, clears both BG priorities, restores the
BG2 and BG3 controls and stores zero. The reader runs after each update.
Four additional cases cover reset and both name layout setters.

At 0x0216e000 and 0x0216e024, overlay 3 splits the field cursor at
+0x8b8 into side (bit 0), zone (bits 1–5) and index (bits 6–13).
It checks the old cursor before storing the new one. On an idle panel
with a page prompt and a nonzero page, a change resets the page and
invalidates the stored card ID. Committing a changed cursor clears
both the live and saved text states independently of the prompt.

The test covers 128 cursor cases and 128 page advances or skips.
An enabled panel with a card and continuation flag reports a prompt
even while the renderer is busy. Only an idle renderer advances.
The page increments or wraps to zero, `CardInfo_BeginPage` clears
0x2140 bytes in sprite mode or 0x2d20 otherwise, and the sound
driver receives cue 99. The check intercepts the driver. Another 32
cases run overlay 8 from 0x0216be2c through its return. A pending
mode change takes precedence over a simultaneous page input at bit 11.

In separate negative tests, 21 instruction changes in memory each
failed the check on the base, shift and shift-handoff builds. They
cover the card flag, row width, mode and refresh stores, palette
length, queued handle and ID, the reset, cursor and page writes,
the prompt, cue and name layout.

**Open match.** `CardInfo_UpdateCard` still uses the original object.
At 0x02020dd2 and 0x02020e18 the original stores zero to the card ID
before loading the sprite flag. The closest C version reverses those
two instructions at both sites. The [animation layout](dsd_fixes.md#card-panel-paths-and-animation-slots)
also matters for the alpha stores at the end of the function.

Six cases enter 0x02020cdc with controlled card query results. With
`drawAnimations` enabled and a positive owned count, rarity 2 requests
slots 0 and 1, rarity 3 requests slot 1 and rarity 4 requests slot 0.
A set `Card_TestFlag2` result adds slot 2 for the activation icon.
Frames 7 and 8 select sequence 0, other frames select sequence 1.
With either gate closed the test sees no requests.

Both rarity slots use `/Trunk/card_rare`. The loader requests
`card_rare.LZncbr`, which fails in the linked `RomFile_Lookup`.
The tiled `card_rare.LZncgr` resolves in the same PAC. The check stops
at the missing bitmap request. The code that enables `drawAnimations`
and any visible effect during play remain unknown.

In separate negative tests, omitting the position, texture coordinate or
released file pointer store failed the check. Changing the 64-pixel size
or the height code for a large square also failed. All five changes were
tested independently in memory on the base, shift and shift-handoff links.

The seven functions at 0x02022bf4 share state with `CardInfo_DrawPanel`
at 0x02022380. With language 0 and bit 14 set at `gSaveProfile + 0x2438`,
it calls `Card_GetRubyDesc` at 0x02022792. Otherwise it calls
`Card_GetDesc` at 0x020227A0. When the mask at 0x02112448 + 0x34
is nonnegative, the [fragment loop](#description-fragments) at 0x02022952
tests up to 30 bits. It prefixes each populated fragment with `@T0`
for a set bit or `@T1` for a clear bit. These tags select different
[palette indices](#description-palette-indices). Overlay 3 passes
the mask at 0x02173d74.

`CardInfo_SetDescriptionMask` restarts text rendering for every nonnegative
mask and when switching from a nonnegative mask to -1. In sprite mode
it also clears 0x2140 bytes at character base + 0x28a0. Other negative
transitions only store the new mask. The display fields at 0x02111c48
belong to the panel. The [description buffer and mask](dsd_fixes.md#card-panel-fields-and-the-text-page)
remain in the original BSS object.

The link icon occupies the upper right 16 × 16 pixels. In background mode
its four map entries start at column 30 with palette 14. In sprite mode
the same object is submitted twice with palette 13, first normally and
then as an OBJ window. The level selects a 128-byte image.

Isolated ARM execution in Unicorn covered the normal and mod links and
all six shift variants. Test both sprite settings with old and new masks
from {-2, -1, 0, 1, 7}. Check the cleared region and its guard words.
For link modes 0, 1 and 2 and levels 0 through 3, check the map or the
two OAM entries, including the untouched fourth halfword and a second
submission to a full manager. The test supplied link values and a screen
buffer and intercepted file releases. Actual screen output remains open.

#### Card names and page indicators

The [page unit](../src/main/card_info_pages.c) continues into the [icon loaders](#card-panel-icons) at 0x02021970.
The [text page](../include/text_page.h) occupies 0x58 bytes. The name
uses `gTextPage`, while the description uses [panel +0x40](dsd_fixes.md#card-panel-fields-and-the-text-page).
The next string pointer at page +0x44 is inside the page even though
the compiler reaches it through panel +0x80.

In background mode `CardInfo_DrawName` draws into 64 × 3 tiles and
writes only 31 columns of each map row, or 29 with a link. The other
columns retain their previous contents. The width is the pen's final
x plus 12, rounded down to eight pixels. A fitting name starts at
half the spare width in whole tiles. In sprite mode the routine sets
slot 3 to 1. Both paths reset the counter at panel +0x10. [CardInfo_UpdateTimers](#card-panel-statistics)
wraps this counter at the name width plus 96.

Japanese names come from a writable copy returned by `Card_GetRubyName`.
For a `$Rbase(reading)` tag, the two runs are counted in two-byte steps
and centered in the wider span. The name uses 12 pixels per base
character and eight per reading character. The two delimiters become
NULs. An untagged run temporarily replaces the next dollar sign and
restores it after drawing.

`CardInfo_DrawRubyDescription` also handles `@T` followed by a digit.
It restores both delimiters when deferring a whole tag. The pen restarts
at x = 2 if the span would cross x = 152. It also defers a tag when
the following character cannot start a line and both fit together on
a fresh line. At y = 132 another 20 pixels still fit. At y = 133 the
page is full. The one-line mode returns at the break. The other mode
can resume immediately from the saved pointer.

The indicator advances every four ticks and repeats after 80 ticks.
It shows frames 0 through 5, disappears for eight ticks and returns
in reverse. The background path writes or clears 5 × 3 tiles at
column 27, row 19. The sprite path submits a 32 × 16 object at
(225, 119) or skips submission.

The [text replay](../tools/check_card_info_text.py) runs as part of
`tools/check_card_info.py`. It loads internal IDs and the Japanese
LC08 sheet from the linked ROM. It supplies card text and 12-pixel
glyphs at `File_ReadPart`, resolving `#` to English for the Latin case.
The linked ARM9 and ITCM routines render the tiles. Two Japanese names
(IDs 0x0d48 and 0x0d49) and one English name run with and without a
link. Compare the first seven reading rows pixel by pixel with LC08,
above the base text outline. Check the sprite request separately.
Twenty synthetic description cases cover both layer pairs, including
a full page, a deferred tag and punctuation. Check 81 ticks for each
combination of visibility and sprite mode, plus all 16 combinations
of affine and object mode. OAM submission is intercepted. These checks
cover tile and attribute memory, leaving final screen composition open.

##### Description palette indices

**Verified in Unicorn.** In Japanese descriptions, `@T0` preserves
the main glyph's four-bit indices. With `@T1` or `@T2`, the game halves
each index, rounding down. The small reading above the glyph switches
from index 15 to 1 in the panel setup below. The visible colors still
depend on the palette loaded by the scene.

* The digit goes into `gTextState[0]`. At 0x02002F60 the game copies
  128 bytes to 0x020B25EC. The call at 0x02002F74 reaches 0x02002F1C,
  which leaves the buffer intact for zero. Otherwise each byte becomes
  `(value >> 1) & 0x77`. The mask prevents the high nibble's low bit
  from crossing into the other pixel.
* For the reading, 0x02003568 checks the word at `gTextState + 4`
  (byte offsets). If set, it uses the word at +0x28. With that override
  clear, the load at 0x0200358A selects index 1 for a nonzero tag and
  the word at +0x18 for zero. The test starts with 15 at +0x18.

The [panel replay](../tools/check_card_info_text.py) tests all 256
packed bytes with lengths −1, 0, 1, 127, 128, 129 and 256. It checks
the returned pointer and guards at both ends.
It then draws code 0x82A0 as both base and reading on the background
and sprite paths. It compares the final 72-byte [FW glyph](formats/fw_font.md)
and the first seven rows of LC08 pixels, including two adjacent spans
that switch the tag in either direction. The eighth row can overlap
the main outline. These checks pass on the base, mod and 17 shifted
layouts. The [draw loop](#card-description-pages) carries that state
across lines and pages.

##### Description fragments

**Verified in Unicorn.** The [fragment replay](../tools/check_card_fragments.py)
starts at 0x02022778 with a CID from `card_intid.bin` and stops at
0x020229A2, before the tilemap update. For a record number *n*, the
linked lookup reads 12 bytes at `8 * n + 4` in the index. The first and
third words bound the description. A loaded index skips this read
for ordinary text. Japanese with readings always uses the R files,
even with the J index loaded. The file hook checks the path, destination,
offset and size before supplying bytes from the linked ROM.

The copy at 0x020227AC takes all 2,048 bytes of `sCardTextBuffer`,
including any bytes left over after the read. The test checks each
marker search, allocation size, release order, final pointer and the
whole output up to the mask. Only expansion clears the unused tail.

| Tables | Search call | Key bytes | Descriptions with a marker |
| --- | --- | --- | ---: |
| Japanese and Japanese with readings | 0x02022834 | `81 9C` | 124 each |
| Korean | 0x0202286E | `A1 DC` | 110 |
| English | 0x020228A4 | `9D` | 131 |
| German, French and Spanish | 0x020228A4 | `9D` | 126 each |
| Italian | 0x020228A4 | `9D` | 125 |

The 992 records above use mask 0x15555555 in the test. The original
tables have at most six markers per description. A negative mask
bypasses the searches. With no hit the original copy survives. On a
hit, the prefix stays untagged and each piece starts with its marker.
The tag goes immediately before it. The next search starts two bytes
after the match, even for the one-byte key. Thus adjacent Western
markers start only one piece. None of the 34,440 original descriptions
contains adjacent markers or ends with a marker.

The [panel check](../tools/check_card_info.py) also selects one
unmarked record and one marked record with mask −1 per table. Running
all 1,008 cases with and without a loaded index gives 2,016 lookups.
Another 140 synthetic cases enter at the copy. They cross seven
languages with masks −1, 0, 1, 2 and 3 and four strings with zero,
one, two or adjacent markers. Changing
the Western advance at 0x020228B0 from two to one caused an allocation
size mismatch. Changing the set-bit tag or omitting the append at
0x0202296E failed the buffer comparison. Each change was tested in
emulated memory on the base, `shift-ov003` and `shift-handoff` links.

##### Card description pages

**Entry.** `CardInfo_DrawPanel` returns 0 when disabled or without a
card. Its six calls are at 0x0218CC4C and 0x0219520C in overlay 3,
0x02190AA0 in 6, 0x0216BEC0 in 8, 0x02151D18 in 10 and 0x0214288C in
11. The [draw replay](../tools/check_card_info_draw.py) calls this
Thumb entry once per tick with the panel already initialized. It
supplies file reads, heap storage, link mode, OAM submissions and
the page cue. The linked game code performs the lookups, formatting,
drawing and page changes.

**Headings.** Of 4,305 cards, 2,550 have internal ID bit 15 set.
They enter the monster heading at 0x020225F4. With ordinary text,
the panel formats the cached race and type labels between dialogue
labels 525 and 526, followed by a newline. With Japanese readings,
it temporarily sets the profile language to 7 to read the R labels
through `Text_Get`. It restores the language before calling
`CardInfo_DrawRubyDescription(FALSE)`. Race zero produces `?`.
Types 15 and 16 share the tuner suffix at 561. Types 17–19 use
562–564. A normal monster has no suffix.

The test selects one record for each of the 16 observed monster
types and a second token with race zero. English and Japanese with
readings in both display modes give 68 checks of the formatted
heading, restored settings, sprite pair and start of the body.
The cursor zone is 5, so the two info sprites depend on bit 15.

**Pages.** Phase 1 advances to setup. Phase 2 starts a 19-column
page at Y = 4 with 19 rows in background mode or Y = 2 with 14 rows
in sprite mode. A continuation with a nonzero next byte skips both
the heading and the lookup. The tilemap starts at screen base + 0xD8
with tile 0x145. Phase 3 draws one line per tick on the background,
or a whole page per tick with sprites. Japanese readings add eight to
the pen Y before testing the limit of 140 or 100 respectively. Plain
text also checks the page-full flag. The end of the string takes
priority over either limit.

At a page break the prompt stays active. The sprite path saves
`gTextState[0]` at 0x02112480 and clears the live word between pages.
It restores the word at 0x020229D8. The background keeps it live.
On a final page the wrap flag sends the next advance back to page
zero if a prompt is active. The terminating NUL forces a fresh lookup.

Ten cases across all eight text tables use non-monster records 1207,
2294 and 3598. The last one's Japanese text with readings occupies
four background pages or six sprite pages. These cases account
for 39 pages and 130 line draws per mode.

Twelve more cases cover 78 monster pages across the same tables.
For record 4065 with mask 5, the Japanese heading occupies 24 pixels
without readings and 40 with them. With readings the body takes
5, 7, 7, 7 and 2 lines on the background. In sprite mode it takes
3, 5, 5, 5, 5 and 5. The Korean pen can advance by 12 or 13 pixels.
Italian record 3906 and Korean record 239 have empty bodies. Both
enter the renderer once and leave the heading and pen Y intact.

The replay compares 404 pairs of line starts, ink values and
interior pixel strips over 117 pages, including the two empty draws.
It skips the first and last pixel row of each strip because the
adjacent outline can change at a page break. It also checks the
tilemap, line count per tick, page clears, busy input and wrap.

**Negative checks.** On the base, `shift-ov003` and `shift-handoff`
links, each of eleven changes in emulated memory failed a check.
They forced the ordinary lookup, halved the copy, forced a reload
on continuation, displaced the tilemap, skipped ink restoration,
raised either page limit, skipped the language switch or its
restoration, changed the tuner label or duplicated the first sprite.
The full draw entry still comes from the original object.

##### Overlay 8 page turns

The [overlay replay](../tools/check_card_info_palette.py) activates
the panel at 0x0216BED0, updates it at 0x0216BE2C and draws it at
0x0216BEB0. It uses record 4065 in English and Japanese with readings.
It supplies file data, cached labels, heap space and key state and
intercepts cache maintenance and sound. Linked code sets up the
layers, copies graphics by CPU and draws the name, statistics and
description. Run with Unicorn 2.1.4 after linking.

```sh
python tools/check_card_info_palette.py build/eur build/eur/shift-ov003
```

* BG3 uses screen base 0x06007800. All 361 entries starting at
  offset 0xD8 select bank 0, loaded from `gTextGrayPalette`.
  Each completed page uses every four-bit index.
* BG2 uses screen base 0x06007000. The animated prompt selects
  bank 13 at 0x050001A0. Its 90 tiles at 0x060055C0 come from
  `/Duel2D/page_lr.LZ5bg`. The replay compares the sheet, palette
  and [frame entries](#card-names-and-page-indicators).
* Bit 11 of the halfword at `gDuelSetup + 0x54` advances a ready
  page. The same key during drawing and bit 10 on a finished page
  both leave the page number unchanged. Across 100 ticks the eight
  accepted turns include two wraps. Each wrap repeats the first
  page byte for byte.

Corrupting either palette bank or changing the input mask from
0x800 to 0x400 failed the replay on the base, `shift-ov003` and
`shift-handoff` links. This checks video memory in a controlled
call sequence. Final screen composition and selection of the
palette in other scenes remain open.

#### Card panel icons

Seven [icon helpers](../src/main/card_info_pages.c) at 0x02021970–0x02021e04
link from C. They add 1,172 code bytes with 43 calls and 31 data
references. The [path and suffix records](dsd_fixes.md#card-panel-icon-data)
include 37 pointers to 36 strings. Race 22 and attribute 7 share `god`.

**Main icons.** In `CardInfo_DrawStats`, trace the calls at 0x02021f5a,
0x02021f0a and 0x02021e34 back to `Card_GetRace`, `Card_GetIcon` and
`Card_GetAttribute`. There is a second spell/trap icon call at 0x0202204c.
A nonzero argument indexes the suffix table by the argument minus one.
The following counts are table lengths. Callers must supply a valid index.

| Helper | Suffix table | Duel2D filename | Panel key | OBJ request | BG character offset |
| --- | --- | --- | --- | --- | --- |
| `CardInfo_LoadRaceIcon` at 0x02021970 | 0x0209b92c (22) | `type16_%s.LZ5bg` | +0x2c, race | slot 5 | 0x22a0 |
| `CardInfo_LoadSpellTrapIcon` at 0x02021a28 | 0x0209b834 (6) | `icon16_%s.LZ5bg` | +0x2c, icon + 23 | slot 5 | 0x22a0 |
| `CardInfo_LoadAttributeIcon` at 0x02021ae4 | 0x0209b84c (9) | `attr16_%s.LZ5bg` | +0x28, attribute | slot 4 | 0x2220 |

Enabling the panel resets both keys to −1. A repeated key skips the
whole operation. On a change, a nonzero selection loads tiles on the
second layer in BG mode or sets the indicated request in sprite mode.
Palette offsets are 64, 64 and 32 bytes respectively. Changing to zero
clears 128 bytes on the first layer in sprite mode or the second layer
otherwise. The spell/trap key for this empty state is 23.

**Genre icons.** The loop at 0x020220d2 tests [genre bits](formats/cards.md#edit-genres-and-links) from `Card_GetGenres`
in the order of the 35 words at 0x0209b984. It passes the number of
icons already drawn and the loop index to `CardInfo_LoadGenreIcon` at
0x02021b9c. The caller stops after six hits. Index 0 selects
`eff16_02.LZ5bg`, index 34 selects `eff16_36.LZ5bg` and an index above
34 falls back to 0. Each slot advances four tiles from 0x119 and one
palette from bank 3. The loop in `CardInfo_DrawStats` runs in BG mode.
Direct calls also check the first-layer path in sprite mode. A
[palette edit](formats/ntbg.md#card-panel-palette-replay) traces four
CSV changes into graphics memory.

**Additional icon.** At 0x02022ba4 the draw loop tests slot 6. With
a nonzero panel key at +0x30 it calls `CardInfo_LoadExtraIcon` at
0x02021d3c. The helper requires sprite mode but writes to the first
background. Keys 1–9 select attributes and 10–31 select races. The
four entries at column 27, row 17 use bank 11 and tiles 0x131–0x134.
The helper assumes a valid key. Its caller clears slot 6 afterward.

**Info sprites.** Overlay 3 calls `CardInfo_LoadInfoSprites` at
0x0214a898 and 0x02174294. The two sheets `info_icons_3.LZ5bg` and
`info_icons_31.LZ5bg` occupy 384 and 3,968 bytes at sub OBJ offsets
0x200 and 0x380. Both write palette 14. The calls at 0x02022b92 and
0x02022b9a submit entries 0 and 1 through `CardInfo_DrawInfoSprite`.
The position table also has a third entry, tested by direct call only.

**Replay.** Run the [panel test](../tools/check_card_info.py) with
Unicorn installed. The [icon cases](../tools/check_card_info_icons.py)
exercise all 74 paths in `duel2d.pac`. They supply filesystem and
cartridge reads, scratch allocations and cache operations. The linked
PAC lookup, LZ decoder and [NTBG transfers](formats/ntbg.md#bgdt-tiles-and-dfpl)
run with the CPU copy path. The test compares tiles and palettes before
release, checks the extra icon's full map and intercepts OAM submission.
It uses main BG2/BG3 and sub BG2/BG3. The [duel check](#move-the-atk-and-def-icons-in-a-duel)
confirms the two stat icons on screen. Other icon groups still need visual checks.

```sh
python tools/check_card_info.py build/eur build/eur/shift
```

Ten individual memory changes were rejected on the base, `shift` and
`shift-ov003` links. They replaced the first pointer in each suffix
table, changed a Y coordinate, the key bias, the genre limit or the
extra map tile, or skipped one of three graphics transfers.

#### Move the ATK and DEF icons in a duel

Set `CARD_INFO_STAT_ICON_Y` in
[card_info_animation.c](../src/main/card_info_animation.c) to 136 to
raise both icons by two pixels. Their X positions stay at 0 and 48.
The two 16 × 16 cells only use the upper left 8 × 8 tile. For the
original graphics the range 136–144 keeps the ink in rows 136–151,
above the LP bar. Changing the graphics may change those bounds.
This setting leaves the numbers, card name, third position (76, 40)
and [background statistics](#card-panel-statistics) alone.

```sh
ninja sha1 mod
python tools/check_card_info.py build/eur/mod --stat-icon-y 138
# Set CARD_INFO_STAT_ICON_Y to 136.
ninja mod
python tools/check_card_info.py build/eur/mod --stat-icon-y 136
python tools/check_melonds_replays.py /path/to/melonDS.exe build/eur/mod --servant --stat-icon-y 136
# Restore 138.
ninja sha1 mod
```

The focused ARM test checks the three sprite submissions directly.
It also runs the monster heading in both rendering modes, with
68 combinations of card type, race availability, text and mode.
Only the sprite path submits the pair. Asking for 138 on the edited
build fails on the first OAM entry. Both endpoints pass in ARM.

The [Windows replay](../tools/check_melonds_replays.py) uses a temporary
English save. On turn 2 it checks Reptilianne Servant's title and both
100 values in their original positions. It compares all 94 opaque pixels
of the two icons to the first sheet using the second sheet's palette.
The replay continues to the Graveyard and returns to Records. The
original and raised positions were checked in melonDS 1.1.

### Card panel statistics

[CardInfo_DrawStats](../src/main/card_info_stats.c) runs at 0x02021e04.
The three calls in `CardInfo_UpdateCard` are at 0x02020daa, 0x02020dde
and 0x02020e12. In mode 1 only the background panel receives CID zero.
The sprite panel keeps the incoming CID even while the stored ID is zero.

**Background.** The second layer gets the [genre icons](#card-panel-icons)
on rows 20 and 21 and the attribute and statistics on rows 22 and 23.
Bit 15 of the internal ID selects ATK and DEF. The two strings start
at x = 1 and 71 in a 17 × 2 tile page. Each value uses four characters,
with a question mark for the unknown value. With bit 15 clear, the same
columns hold a two-tile-wide icon and a 15 × 2 page for the icon label.

For levels, `/trunk/info_icon.LZ5bg` supplies seven tiles at 0x13e
and palette 12. Tile 0x140 goes on row 6 in column 8 for levels of
at least ten. A smaller level moves the star right one tile and fills
the three exposed positions with the cleared tile 0x13e. The 3 × 3
number starts one row above and one column right of the star.

`TextPage_SetAdvances` at 0x02003484 stores the low bytes of its
arguments in words at +0x18 and +0x1c. The text loop at 0x02006274
uses them for the glyph and line steps when nonzero. ATK and DEF
use an eight-pixel step. The numeric runs temporarily set
`gTextSingleByte` at 0x020b2470, also read as `gTextState[2]`.

**Sprites.** The first layer still receives the attribute and type
map entries. Bit 15 or a cursor zone below 5 selects the race and
sets slot 0. Otherwise the panel requests a spell/trap icon. Both
paths mark slots 4, 7 and 8 and leave the level tiles untouched.

**Timers and markers.** Overlays 6, 8, 10 and 11 call
`CardInfo_UpdateTimers` at 0x020222f0. It increments the indicator
timer only while enabled. The name timer also requires a card.
The draw loop at 0x02022380 calls `CardInfo_FindDescriptionMarker`
at 0x02022834, 0x0202286e and 0x020228a4. It searches by byte,
using one byte if the second key byte is zero and two otherwise.
It returns the first matching address or NULL. The caller's first
key is `81 9c` at 0x020ab350.

**Replay.** The [statistics cases](../tools/check_card_info_stats.py)
use the linked card lookups, formatting, tilemap writes, PAC lookup,
decompression and CPU transfers. The test supplies card tables,
English labels, genre and font reads and graphics I/O. For background
records it compares the rendered tiles against the [FW glyphs](formats/fw_font.md#itcm-glyph-drawing),
including outlines and the blank space after each page. The synthetic
masks and caller probes compare text arguments at the renderer entry.
The caller probes skip name drawing and stop when the statistics
routine returns. The [trade menu](#show-def-before-atk-in-card-selection)
shows the background panel. The source of the duel numbers remains open.

```sh
python tools/check_card_info.py build/eur build/eur/shift-ov003 --all-cards
```

This checks all 4,305 background records plus the empty record on
both links. The default sample includes levels 9 and 10 and all four
known/unknown ATK and DEF combinations. Both runs also check all
three calls in both background and sprite mode, eight sprite cases, 66 genre
masks, 16 timer states and 28 marker searches at four alignments.
In separate Unicorn runs on the base, `shift` and `shift-ov003`,
the checks rejected ten changes in memory. Eight altered the DEF
position, genre cap, level threshold, timer period, marker branch,
first genre bit, unknown ATK string and DEF field width. Returning
early from either the foreground or the outline routine in ITCM
also caused a pixel mismatch.

#### Show DEF before ATK in card selection

Set `CARD_INFO_DEF_FIRST` to 1 in
[card_info_stats.c](../src/main/card_info_stats.c). This changes the
shared background panel wherever it draws monster statistics. The
two labels move with their values, including a question mark for an
unknown stat. The original order uses 0. Only the X arguments at
0x02022008 and 0x0202201A change in the default ARM9 layout.

```sh
ninja sha1 mod
python tools/check_card_info.py build/eur/mod --stat-order atk-first
# Set CARD_INFO_DEF_FIRST to 1.
ninja mod
python tools/check_card_info.py build/eur/mod --stat-order def-first
# Restore 0.
ninja sha1 mod
```

Append `--melonds /path/to/melonDS.exe` to either check on Windows to
inspect the same build in Helio's trade menu. The driver uses a temporary
English save and stops before offering a card. The first selection is
Hydro Pressure Cannon, whose Equip label stays in place. Press Down once
for Locomotion R-Genex and again for Naturia Barkion.

| Card | Original panel | Edited panel |
| --- | --- | --- |
| Locomotion R-Genex | ATK/2500 DEF/2000 | DEF/2000 ATK/2500 |
| Naturia Barkion | ATK/2500 DEF/1800 | DEF/1800 ATK/2500 |

The name, attribute and both rows of numbers on the lower screen stay
the same. The [ARM check](../tools/check_card_info_stats.py) uses the
three selections, a blank panel and all three combinations with one
or both values unknown. It also checks all three update paths in both
rendering modes. The [duel icons](#move-the-atk-and-def-icons-in-a-duel)
have their own positions. Change [card properties](formats/cards.md#change-a-battle-result-with-one-atk-edit)
to affect battle results.

### Names

Names follow [CONTRIBUTING.md](../CONTRIBUTING.md#naming): a name says what the code does. For a
function in a `complete` unit that is read from its own decompiled code, and so are the names of
its structs, fields and constants (`include/script.h`, `include/card.h`). This table lists the
names that rest on something else: functions that are not decompiled, and names that go a step
beyond what the code proves.

| Name | Address | Evidence | Certainty |
| --- | --- | --- | --- |
| `Memory_ClearWithIrqDisabled` | 0x02011BB0 | Ten calls in main, including [task initialization](#frame-task-manager) and all four registration callers. It saves the result of `OS_DisableInterrupts`, runs `MI_CpuFill8(dest, 0, size)` and passes the saved value to `OS_RestoreInterrupts`. | verified |
| `Overlay_Install41Callbacks`, `Overlay_Clear41Callbacks` | 0x02011C9C, 0x02011CF0 | Called after requesting overlay 41 and before unloading it. The first passes three Thumb pointers to 0x0208FCDC, which stores them at offsets 4, 0 and 8. The second passes three zeros. | verified call order and stores, callback purpose open |
| [Overlay callbacks](../src/main/overlay_callbacks.c) | 0x02014ff0–0x020150d4 | The handler at 0x02015fcc, registered for bit 0 at 0x02015c64, calls non-null slots at +12, +8 and +4 in that order. A separate polling loop at 0x0201627a uses +16. | verified |
| `Display_ResetBanksAndScroll` | 0x020150d4 | Resets VRAM assignments and graphics modes, then zeros four words of BG scroll registers at 0x04000010 and again at 0x04001010. | verified |
| `Display_AllocBuffers` | 0x020158cc | Each selected bit (1 for main, 2 for sub) allocates 0xA4C bytes aligned to four in group 1 and calls `Display_InitBuffer`. [Overlay 2](code_progress.md#overlay-2-startup-logos) requests both buffers separately. | verified |
| `Display_FreeBuffer` | 0x02015910 | Passes the pointer selected by `Display_GetBuffer` to `Heap_Free`. Selectors 1 and 2 use `sDisplayBuffers` at 0x020B6A28. Initialization at 0x02015884 sets up transfers to the main and sub OAM regions at 0x07000000 and 0x07000400. | verified |
| `Heap_FreeTransitionGroups`, `Overlay_LoadRequested` | 0x0201657c, 0x02016748 | The first visits heap groups 0 through 2 using the release callback at 0x0201652c. The second processes both request indices through 0x0201671c. | verified control flow |
| `CardInfo_HasCard`, `CardInfo_IsEnabled` | 0x02020934, 0x02020940 | Overlay 6 calls the first before testing the page controls and the second after updating the panel. The [card flag](#card-information-panel) follows a positive input ID even when the panel stores zero. | verified flags, visible content open |
| `Link_GetMode`, `Link_GetLevel`, `CardInfo_LoadLinkIcons` | 0x0200ff44, 0x0201000c, 0x02020bf8 | The loader skips mode 0, chooses `wf_icons` in mode 2 and `wl_icons` otherwise. Each has a background and a sprite version. The draw routine indexes these images by level. | verified selection, likely link strength |
| `Display_InitLoadTarget` | 0x0201b400 | Clears 0x28 bytes and sets the map dimensions to 32 by 32 tiles. Used by the [startup logo loader](code_progress.md#overlay-2-startup-logos). | [matching C](code_progress.md#display-targets) |
| `Display_GetScreenBase`, `Display_GetCharBase` | 0x0201b42c, 0x0201b47c | Dispatch by layer to screen map and character memory helpers. The character lookup also returns OBJ bases for layers 4 and 9. | [matching C](code_progress.md#display-targets) |
| `Display_SetTargetValue`, `Display_GetTargetValue` | 0x0201b4d8, 0x0201b4f4 | Store and read the OBJ mapping shift for each engine. | [matching C](code_progress.md#display-targets) |
| `Display_LoadGraphics` | 0x0201c03c | The default path walks blocks from the header offset at +0x0C. PALT, BGDT and OBJD dispatch to 0x0201B5E0, 0x0201BA04 and 0x0201BF58. A palette selector of −1 skips PALT. Bit 16 at target +0x1C selects another path. | verified |
| `CardInfo_FreeAnimation`, `CardInfo_InitObj` | 0x020206fc, 0x0202189c | The first frees two files per slot and clears the active word. The second packs position, shape, mode, tile and palette into the first six bytes of an OAM entry. | verified behavior |
| `CardInfo_SetDuelMode`, `CardInfo_GetSlot`, `CardInfo_SetSlot` | 0x02022cb8-0x02022cdc | Overlay 3 forwards its mode at 0x021466b4. The draw loop tests for 4 at 0x020223b0. Overlay 3 tests slots 5 and 8 at 0x021724f4 and 0x02172504. | verified accesses, individual slot meanings open |
| `Heap_SetCurrent`, `Heap_GetCurrent` | 0x02016450, 0x0201645c | Write and read the heap selector at 0x020b99ac. | verified |
| `Heap_Alloc` | 0x02016468 | Group 5 requests the secondary heap, falls back to the primary if unavailable and clears the selector after allocation. Both paths use group zero for this request. | verified |
| `Heap_Free` | 0x020164dc | Ignores NULL and checks the address against the enabled secondary heap's range. | verified |
| `Heap_FreeIfGroupMatches`, `Heap_FreeGroup` | 0x0201652c, 0x02016554 | The visitor frees matching blocks and decrements the count. The caller at 0x02003348 requests one group on the primary heap. | verified |
| `File_Load` | 0x020168e8 | Allocates a result buffer. A path containing `.LZ` selects whole or streaming decompression according to available heap space. | verified in C |
| `File_ReadPart` | 0x02016a48 | Reads a range of stored bytes. `File_CopyPart` at 0x02016a84 copies a range after loading the entire file. | verified in C |
| `File_Free` | 0x02016aa8 | Four bytes: a tail call to `Heap_Free`. The code uses it for what `File_Load` returned (580 calls) | verified |
| [`Str_Find`](../src/main/file.c) | 0x02016c98 | Returns the first byte index of `sub` in `str` or -1. An empty substring matches at the terminator. | verified code and linked tests |
| [`Bytes_ReadLE32`, `Bytes_ReadLE16`](../include/bytes.h) | 0x02016d40, 0x02016d58 | Read four or two unsigned bytes in descending address order, shifting the accumulated value left by eight. | verified code and linked tests |
| `DeckList_GetStructureDeckStem` | 0x020180DC | Returns one of 21 names from `sStructureDeckStems`. The [shop loader](formats/save.md#change-the-price-of-dragons-roar) formats `/deck/%s.ydc` with this name. | verified (code and data) |
| `DeckList_GetCount` | 0x02018100 | Returns 301. The filename lookup switches tables at 286. The [PAC index](formats/cards.md#deck-filename-index) contains 253 names and an end offset. The 49 pairs used by overlay 7 resolve within the index. Synthetic calls reach 30 out-of-range indices. Their use in play remains open. | verified (code and data) |
| `DeckList_GetParticipantId` | 0x02018198 | Forwards the deck index to 0x02019CA4. The tail branch keeps the argument in r0. | verified through the [script dispatcher](formats/rpg_ws.md#commands-0xa81-and-0xa82) |
| `DuelSetup_SetPartner` | 0x0201884c | Overlay 21 passes the slot at 0x021579B4. The low halfword of profile +0x2440 chooses a download or list index. | verified [both paths](code_progress.md#partner-and-opponent-slots) |
| `DuelSetup_SetOpponentFromRow`, `DuelSetup_SetOpponent` | 0x020189b8, 0x02018bd8 | The wrapper maps the low 31 bits to a row and forwards the full participant ID. The row selects the deck file and status reader. | verified [slot writes](code_progress.md#partner-and-opponent-slots) |
| `Duelist_BuildLpBarGradient` | 0x02019b8c | Overlay 21 requests eight BGR555 shades per custom duelist. | verified [LP bar buffers](formats/ntbg.md#lp-bar-palette) |
| `Duelist_GetFacePartColor`, `Duelist_GetThirdPartColor` | 0x02019c64, 0x02019c84 | Overlay 13 selects the colors for profile offsets +0x58 and +0x5A. | verified [indices and preview calls](code_progress.md#duelist-colors) |
| `DeckList_ResolvePortrait` | 0x0201a404 | Overlay 21 passes a marked deck index or an unmarked appearance. The marked result uses the participant ID modulo 1,000. | verified [participant lookups](code_progress.md#deck-participants-and-opponent-status) |
| `DuelProfile_ReadMappedValue`, `DuelProfile_ReadOpponentStatusByRow` | 0x0201ada8, 0x0201addc | The helper disables the secondary lookup while reading the canonical value. The explicit reader uses its second argument for the 12-byte record offset. | verified [mapping and status reads](formats/opponents.md) |
| `Link_GetPlayerCount`, `Link_Send`, `Link_Receive`, `Link_ReceiveAny` | 0x0200ffdc, 0x0201008c, 0x020100d0, 0x02010110 | Modes 1 and 2 count occupied peer entries. The receive path checks the sender and type before copying the payload. Peer 4 accepts any sender. | verified [dispatch](code_progress.md#link-duel-messages), wireless delivery open |
| `Duel_GetMode5TargetCid` | 0x0201af98 | The caller passes the mode 5 index at game state +0xB88 and tests the result with `Card_IsSameName`. | verified [counter update](code_progress.md#mode-5-target-cards) |
| `Save_InitVariables` | 0x0201b2a8 | Returns immediately during profile initialization. | [matching C](code_progress.md#save-variables) |
| `Save_SetVariable` | 0x0201b2ac | Checks the full input before writing a signed halfword or changing one packed bit. | [matching C and access checks](shift.md#save-variable-access) |
| `Display_UploadCellPalette`, `Display_FreeCellResources`, `Display_LoadCellResources` | 0x0201d7ec, 0x0201d8ac, 0x0201d8cc | Overlay 38 keeps the two bank files and players at owner +0x24 through +0x34. It sets `gWaitForCellPalette` before an extended OBJ upload, then releases the players and both files on exit. | [verified in controlled execution](shift.md#item-graphics-in-overlay-38) |
| `Save_GetVariable` | 0x0201b36c | Reads [story variables and packed flags](code_progress.md#save-variables). Other IDs return zero. | matching C and [row 78 flag replay](formats/opponents.md#lookup-paths) |
| `DeckList_GetFilePath`, `DeckList_GetName` | 0x02018108, 0x020181a0 | Path (`Deck/<name>.ydc`) and display name of a deck by index. The other getters of `deck_list.c` return constants and table entries whose use is not known, and keep their `func_` names | verified (code) |
| `Deck_ApplyLimits`, `Deck_GetLegalPercent` | 0x020182b0, 0x0201842c | Remove copies beyond the player's collection count (`Card_GetOwnedCount`, 0x0202af48) and compute the percentage kept. Main and side share their count. The Forbidden/Limited List has a separate getter at 0x0202ad60 | verified |
| `gDuelSetup` (`DuelSetup`), `DuelSetup_*` | 0x020b878c | One struct with four decks, a deck name and a name per slot, and a `mode`; `DuelSetup_InitMode7` stores 8000 next to it. It looks like the setup of a duel (up to four duelists, 8000 life points), which is where the name comes from. `DuelSetup_InitMode<N>` stores `N` in `mode`; what each mode is, is open | likely |
| `Script_*`, `ScriptObject_*`, `ScriptTrack_*` and the rest of `script*.c` | 0x02024778-0x02029744 | "Script" is our word for what the code is: an interpreter of command lists that drive cameras, lights, 3D objects and screen effects. Which scenes are scripts (duel animations?) is open | verified (code); purpose open |
| `ScriptObject_DeleteAll`, `ScriptLoad_Queue`, `ScriptLoad_CountType3` | 0x02024e7c, 0x0202582c, 0x02025cfc | Named after what they do to the pool and to the load queue; "type 3" is a request for a file whose callback also runs when the request is cancelled | verified (code) |
| `ScriptScreenFx_SetWin0Inside`, `_SetWin1Inside`, `_SetWinOutside`, `_SetSubWinOutside` | 0x02029488-0x020294f0, 0x02029724 | Each writes one byte of `WININ`/`WINOUT`. They may be inline functions of the SDK that the compiler emitted out of line (see [toolchain.md](toolchain.md)); if so they have SDK names | verified (code); origin open |
| `ScriptObj3d_IsCursorEffect` | 0x02028150 | Whether a model path contains `/effect/d_cursor` or `/effect/s_cursor` | verified (code) |
| `Card_GetInternalIdBit14`, `Card_GetInternalIdBit15` | 0x02029e80, 0x02029e60 | Test the [field spell and monster flags](formats/cards.md#internal-ids) respectively. Both mask the input CID to 14 bits. The Gravekeeper filter at 0x02023780 also requires bit 15. | verified against all BYYP properties and ARM readers |
| `Card_GetName`, `Card_GetRubyName`, `Card_GetDesc`, `Card_GetRubyDesc` | 0x02029ec4, 0x02029f74, 0x02029fc8, 0x0202a024 | Each reads the entry of `CARD_Indx_#`/`CARD_Indx_R` (from the loaded table, or three words of the file into the buffer) and then the text between them from `CARD_Name_#`, `CARD_Name_R`, `CARD_Desc_#` or `CARD_Desc_R` | verified (code) |
| `GameText_Get` | 0x0202b64c | `(id)`: a text of `GAME_Indx_#`/`GAME_Text_#`, from the copy in `CardFiles` (+0x1C, +0x20) or read into `sCardTextBuffer`. Texts 0xC58-0xC5A are the names of the three cids without a record ("Terrorking Salmon", "D.D. Trainer", "Abare Ushioni") | verified (code) |
| `Card_GetBaseCid`, `Card_GetArtwork`, `Card_GetArtworkCid`, `Card_IsSameName`, `Card_IsInSameNameRing`, `Card_GetNextSameName` | 0x02022e78-0x02022fc8 | The alternate artworks are cids of their own: record `cid - 0xED8` of `sArtworks` (0x3C records `{s16 baseCid, s16 artwork}`) gives the card and the artwork number, and two artworks keep older cids (0x1303 Polymerization, 0x142D Dark Magician). `sSameNameRing` links the cids that count as one name in rings (Harpie Lady, Cyber Harpie Lady and Harpie Lady 1-3; the four Sheep Tokens; Umi and A Legendary Ocean; the cids without a card 0xE10-0xE56 with a card each). Tables read with the English card names | verified (code and data) |
| `ARCHETYPE_*`, `Archetype_Is*`, `s*Cids` (`card_archetype.c`) | 0x02023750-0x020240f0 | `Card_IsInArchetype(cid, archetype)` calls entry `archetype` of `sArchetypeChecks` (0x70 functions); `Card_FindLinkedCards` uses it for `CARD_Link.bin` targets 13-124. Each archetype is named after the English names of the cards of its list (`CARD_IntID.bin` -> `CARD_Indx_E`/`CARD_Name_E`): `sToonCids` is Toon Alligator, Manga Ryu-Ran, Toon World... Names that say more than a shared word: `ELEMENTAL_HERO_NEOS` (Neos and 12 of its fusions) against `NEOS` (those plus the Neos and Neo Space cards) and `NEOS_FUSION`; `CYBER_DRAGON_FUSION` (Cyber Twin, Cyber End and the two Chimeratech dragons); `BROKEN_BAMBOO_SWORD` and `NITRO_WARRIOR` (one card each); `HERO_NEOS_OR_NEO_SPACIAN` (three other archetypes joined); `LV`, `NORDIC*` and `SPEED_SPELL` (tables and a cid range instead of a list). Meklord Fortress (0x2433) links to target 122, identifying 109 as Meklord Emperor. Index 42 uses exactly the four cids of Extra Deck group 3. Indices 40, 75, 90, 91, 92, 110 and 111 remain open | names from records verified, compound interpretations likely |
| `Card_TestFlag`, `Card_WasAcquired`, `Card_IsNew` | 0x0202b154, 0x0202b058, 0x0202b094 | One byte per internal index at profile +0x116F. Adding copies sets bit 0 and, on first acquisition, bit 3. Clearing new markers affects only bit 3. Picture loaders set bit 1. Bits 2, 4 and 5 are still open | verified code |
| `LimitList_Load`, `Card_GetLimitInList` | 0x0202ac90, 0x0202ad9c | Cache a list by source and index. Search by base cid and return the high two bits of a matching entry, zero when override bit 0 is set, or three on a miss. See [card data](formats/cards.md#forbidden-and-limited-lists) | verified |
| `Card_GetOv3LookupCid` | 0x0202b190 | Overlay 3 at 0x02194ec4 searches 0x020a28d4 using this key. Seventeen cids share another card's key, including Kuriboh Token with Kuriboh and the three Ojama Tokens with Ojama Green, Yellow and Black | verified lookup, table purpose open |
| `Card_LoadPicture*`, `Card_LoadTexture*`, `Card_LoadFrame*`, `MonsterImage_Load` | 0x0202b2bc-0x0202b5e4, 0x0202b82c | Indexed compressed pictures, fixed-size textures and frame files. The 128-pixel card back has separate Japanese and Korean paths. Ten miniature image slots cache index records with successive offsets for six variants | verified code |
| `Card_GetOv3EntryArtworkCid` | 0x0202a17c | The artwork cid (`Card_GetArtworkCid`) of entry `index` of a table in overlay 3 (`data_ov003_0229c33c`, 8-byte entries: cid in bits 0-13, artwork in bits 14-16) whose purpose is open | verified (code); table open |
| `Card_IsNamed*` (13), `sNameChecks` | 0x0202a1b4-0x0202a2fc, 0x0209d318 | Each compares a cid with one card (cid constants in `include/card.h`, checked against the English names) and with the cards whose text treats them as that card; the table is the order of `CARD_Link.bin` targets 0-12 | verified (code and data) |
| `gCardCount` | 0x0209d474 | 0x10D2 = 4306, the number of `CARD_Prop.bin` records; the card loops of `Card_FindLinkedCards` run up to it | verified |
| `Text_ReadDialog` | 0x0202a7c4 | Reads entry `id` and the next of `DLG_Indx_#.bin` into `sCardTextBuffer`, then the text between them from `DLG_Text_#.bin` | verified (code) |
| `Card_GetFrame`, `CARD_FRAME_*` | 0x02022d70 | The type groups are those of the card frame colors, hence the name; `Card_ListPackCards` keeps frames 0-3, 7, 8 and 10. Frame 11 is the Dark Synchro type alone. Type 11, which no record has, gives `cid - 0x1382`: frames 4-6 for the cids of the three Egyptian Gods, which is the only hint of what those frames are. 71 calls | verified (code); frames 4-6 open |
| `Card_GetSpecialSummonKind`, `Card_GetExtraDeckSummonKind`, `Card_IsSpecialSummonOnly`, `Card_CanBeNormalSummoned`, `Card_CanBeSpecialSummoned`, `Card_IsSynchroOrExtraDeckKind4` | 0x020231c8-0x02023410 | Nine lists of monsters with a Summoning condition, in two functions that return the number of the list. `Card_IsSpecialSummonOnly` is TRUE for the Ritual, Fusion, Synchro and Dark Synchro frames and for the monsters of the first four lists (Great Moth, Armed Dragon LV10, Harpie Lady Sisters, the /Assault Mode monsters); `Card_CanBeNormalSummoned` is its opposite for monsters, and also refuses Rare Metal Dragon and Wulf, Lightsworn Beast, whose text forbids the Normal Summon. `Card_CanBeSpecialSummoned` refuses Spirit monsters, a list of monsters whose text says they cannot be Special Summoned (The Winged Dragon of Ra, Vanity's Fiend), and kinds 2 and 4 of one function and 1, 2, 3 and 5 of the other. Among cards with records, kinds 2 and 4 require exclusive conditions and 3 and 4 name the summoning card. Extra Deck kind 1 includes two Synchros (Ally of Justice Field Marshal and Trident Dragion), 2 lists six Dark Fusion monsters, 4 covers other Synchros and fusions without Polymerization, and 5 includes two NEX and two Mask Change targets | group membership verified, interpretation likely |
| `Card_GetSpellSpeed` | 0x0202345c | 1, 2 or 3 from race and icon (Quick-Play Spell 2, Trap 2, Counter Trap 3) and, for monsters, 2 for a list of 118 (Kuriboh, Honest, Sanga of the Thunder: effects used in the opponent's turn) | verified (code); the list read as Quick Effects is likely |
| `Card_GetTurnCount`, `Card_GetSpellCounterLimit` | 0x020234a8, 0x020234fc | Values per cid that agree with the card texts: Swords of Revealing Light 3, Nightmare's Steelcage 2, Final Countdown -20, Crush Card Virus -3, 0xFFF (returned as 0xFFFF) for Wave-Motion Cannon and Cocoon of Evolution; Royal Magical Library 3, Breaker the Magical Warrior 1, Arcane Barrier 4, 255 for Magical Citadel of Endymion. All four callers of the turn getter in overlay 3 (0x021a2638, 0x021a27c8, 0x021c04e8 and 0x021c7d10) require a positive result for a per-player, per-slot counter. Negative values skip this counter, e.g. Gold Sarcophagus (-2) versus Different Dimension Capsule (+2) | verified use, reason for two tables open |
| `Card_GetLevelUpCids`, `Card_GetLvSeries`, `Card_GetAssaultModeCounterpart`, `Card_GetNordicKind` | 0x0202314c, 0x020237e8, 0x02023620, 0x02023fa4 | Tables read with the card names: the other cards of an LV line (and each Chrysalis monster's Neo-Spacian), a number per LV series (1-11), each /Assault Mode monster with its base monster in both directions, and a number per kind of Nordic card (1 Beasts, 2 Alfar, 3 Ascendant, 4 Champions, 5 Relics; 6 is one cid without a card) | verified (data) |
| `SpeedSpellRecord`, `Card_GetSpeedSpell*` | 0x02023698-0x02023750 | Overlay 3 compares the player's Speed Counters with the minimum at +0 and the cost at +1 (0x0224add0 and 0x0224ade8), then subtracts the cost at 0x021d44da. Overlay 5 caps the balance at 12 and checks both at 0x023471bc. The halfword at +2 is the counterpart cid. See [card tables](formats/cards.md#card-tables-in-arm9) | verified |
| `Card_IsTrapMonster`, `Card_IsFusionSubstitute`, `Card_IsRitualDjinn` | 0x02023378, 0x02023594, 0x02023688 | Named after what every card of the list is (Embodiment of Apophis, Metal Reflect Slime; King of the Swamp, the Hex-Sealed Fusions; the five Djinn of Rituals) | verified (data) |
| `Card_GetFlipEffectKind` | 0x02023188 | Of the 113 records with genre bit 22, 96 monsters have English text starting with FLIP and return 1, the other 16 monsters trigger when flipped and return 2. Soul Reversal is a Spell and returns 0 | verified data |
| `Card_RequiresThreeSameRaceTributes`, `Card_CannotBeNegated` | 0x02023388, 0x020235d0 | In overlay 3, 0x022614cc sets the tribute count to three and 0x021adcb8 checks side and race for the tributes. The second test is combined with protection by Splendid Venus or Vehicroid Connection Zone at 0x021ab90c and bypasses Royal Decree at 0x021ef310 and 0x021ef93c | verified callers |
| `Card_GetGuardianEquipCid`, `Card_CanReplaceDestructionWithSixSamurai` | 0x02023600, 0x02023a50 | Six Guardian cids 0x164A-0x164F map to the six Equip Spells 0x165C-0x1661, compared at 0x021add6c in overlay 3. The second test is called at 0x021a3868 and matches eight effects allowing another Six Samurai to be destroyed instead | verified data |
| Other list tests | 0x0202351c-0x02023660 | English descriptions identify ten cards gaining Spell Counters on Spell activation, nine using generic counters, 28 discarding themselves, 33 more with effects in hand, 37 with summon triggers, 18 requiring exact Fusion Materials, four with fixed control, six placed by effects, nine copying effects, 14 Equip Traps and three copying Normal Traps. Counts exclude cids without records. The uses of 0x02023410, 0x02023584 and 0x020235e0 remain open | shared text verified, exact activation conditions likely |
| `Text_Get` and `gDuelState` | 0x0202aab0, 0x0202aacc | The two literal loads use the same [duel state](dsd_fixes.md#shared-duel-state) as the [Last Turn LP check](shift.md#change-the-last-turn-lp-limit). The token count and token list start at +0x3138 and +0x313C. | verified offsets, capacity open |
| `Text_*` | 0x0202a7c4-0x0202aad8 | Our name for the text functions of the card file: they work on any dialog text, not only on cards. Overlay 3 fills the tokens with small functions at 0x0219a6f4-0x0219a844 (clear the list, append a token of each kind); which texts it composes this way is not studied yet | verified (code); use of the composed texts open |
| `ScriptLoad_Cancel`, `ScriptCamera_InitPool`, `ScriptCamera_Draw`, `ScriptObj3d_DrawPolygon`, `ScriptObj3d_SetPolygonIdRanges` | (see the table above) | Not matched yet. Named from C that compiles to almost the same code, and from their callers | verified (code) |

`Save_InitAppearance` is a likely name based on packed selections at +0x54, a color at
+0x58 and masks at +0x7C and +0x80. Three save functions still lack a clear purpose.
`func_0202df98` initializes ten bytes at +0x2E and sets bit 0 of four words starting at
+0x44. `func_0202e50c` reads `data_02122980`. `func_0202f6a4` returns zero and
`Deck_ApplyLimits` ignores the result.

At 0x02024834 and 0x02024844, `Script_SetOption` and `Script_GetOption`
access three pointers at `sScriptSystem + 0x0C`. A nonzero option 0
enables sprite buffer management. Nonzero options 1 and 2 skip the
3D and 2D pools respectively. Screen effects have a separate pool.

Still `func_`, on purpose: the pair that sets and clears bits in two masks of a 3D object (0x02028e34,
0x02028e78), the two empty functions of `duel_setup.c`, the empty display
hook at 0x0201d094 and the unidentified model library functions in ITCM
(`func_01ff....`, called from `script_obj3d.c`). The SDK table above
records the library-side evidence for each identification.

## Return sequences that look unusual (resolved)

526 Thumb functions in main end in `ldr r3, =target; bx r3`, and 39 end in
`pop {r3}; add sp, #0x10; bx r3`. Both come from `dsi/1.2p1` itself (checked by compiling
both cases): the first is a tail call to an ARM function, the second the epilogue of a
variadic function. They do not mean another compiler.

`dsd sig apply --all` (the two bundled signatures, `FS_LoadOverlay` and `FS_UnloadOverlay`)
finds no match in this ROM, which uses a newer SDK than the signatures were made from.
