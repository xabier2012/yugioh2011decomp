#ifndef HEAP_H
#define HEAP_H

#include "types.h"

#define HEAP_GROUP_SECONDARY 5
#define HEAP_TRANSITION_GROUP_COUNT 3

void func_02016444(void);
void func_02016448(void);
void func_0201644c(void);
void Heap_SetCurrent(s32 heap);
s32 Heap_GetCurrent(void);
void *Heap_Alloc(s32 size, s32 align, s32 group);
void Heap_Free(void *ptr);
void Heap_FreeIfGroupMatches(void *block, void *heap, u32 group);
void Heap_FreeGroup(u32 group);
void Heap_FreeTransitionGroups(void);

#endif // HEAP_H
