#ifndef NNSYS_GFD_H
#define NNSYS_GFD_H

// NitroSystem VRAM managers (NNS_Gfd), declared from what the binary shows
// (docs/arm9_main.md). Only the functions that decompiled code calls.

#include "types.h"

// Frame allocators (nothing is freed one by one) for texture VRAM, over `slotCount` texture
// slots, and for texture palette VRAM, over `size` bytes. With `useAsDefault` they become the
// allocators the library uses.
void NNS_GfdInitFrmTexVramManager(u16 slotCount, BOOL useAsDefault);
void NNS_GfdInitFrmPlttVramManager(u32 size, BOOL useAsDefault);

#endif // NNSYS_GFD_H
