#ifndef FUNCTIONS_H
#define FUNCTIONS_H

// Game functions that no decompiled file defines yet and that more than one source file calls.
// They are declared once, here, so that every caller is compiled against the same signature:
// the build uses `-w off`, and two local prototypes that disagree would go unnoticed.
// A prototype moves to its own file's header when that file is decompiled. Library functions
// are not here: once identified, they are declared in the headers under libs/.
// Sorted by address.

#include "file.h"
#include "heap.h"
#include "types.h"

s32 Link_GetMode(void);
BOOL func_02011b84(void);
void func_020189b8(s32 arg0, s32 arg1, s32 arg2);
s32 func_02019ca4(s32 deckIndex);
s32 DeckList_GetParticipantRow(s32 participantId);
void func_0201b2ac(s32 id, s32 value);
BOOL func_0201b36c(s32 flag);
void func_0201c0b4(void *handle, s32 textureOffset, s32 paletteOffset);
void func_02052f50(void);
// The library writes a twelve-byte identity from the profile block at +0x84.
void func_0205ad48(const void *source, u32 *identity);
// Loads an ARM9 overlay through the file reader at 0x02036C3C.
BOOL func_02036d28(s32 id);
s32 Overlay31_RunThreeStages(void);

#endif // FUNCTIONS_H
