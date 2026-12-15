#ifndef FUNCTIONS_H
#define FUNCTIONS_H

// Game functions that no decompiled file defines yet and that more than one source file calls.
// They are declared once, here, so that every caller is compiled against the same signature:
// the build uses `-w off`, and two local prototypes that disagree would go unnoticed.
// A prototype moves to its own file's header when that file is decompiled. Library functions
// are not here: once identified, they are declared in the headers under libs/.
// Sorted by address.

#include "types.h"

void Heap_FreeTransitionGroups(void);
void *Heap_Alloc(s32 size, s32 align, s32 group);
void Heap_Free(void *ptr);
s32 Link_GetMode(void);
BOOL func_02011b84(void);
// Index of an ordered pair in a 49-entry table, or -1.
s32 DuelRecords_FindPair(s32 first, s32 second);
void *File_Load(const char *path, s32 align, s32 group);
void File_ReadPart(const char *path, void *dest, s32 offset, s32 size);
void File_Free(void *ptr);
s32 Str_Find(const char *str, const char *sub);
BOOL func_0201757c(void);
void func_020176f0(void);
void func_020189b8(s32 arg0, s32 arg1, s32 arg2);
s32 func_0201a428(s32 arg0);
void func_0201b2ac(s32 id, s32 value);
BOOL func_0201b36c(s32 flag);
void func_0201c0b4(void *handle, s32 textureOffset, s32 paletteOffset);
void func_02052f50(void);
s32 Overlay31_RunThreeStages(void);

#endif // FUNCTIONS_H
