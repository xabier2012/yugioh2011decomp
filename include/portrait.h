#ifndef PORTRAIT_H
#define PORTRAIT_H

#include "types.h"

#define PORTRAIT_MARK_FLAG 0x08000000
#define PORTRAIT_NPC_FLAG 0x80000000
#define PORTRAIT_NPC_PERIOD 1000

BOOL Portrait_KeepOrientation(u32 appearance);
// Expression indices 0, 1 and 2 select n, s and a. Bit 16 selects the right side.
// The original face path buffer is too short for marked tag portraits other than face 9.
s32 Portrait_LoadFace(u32 appearance, s32 expression, void *dest, BOOL tag);
s32 Portrait_LoadHair(u32 appearance, s32 expression, void *dest, BOOL tag);
s32 Portrait_GetBaseNpcId(s32 npc);
s16 Portrait_GetBustupId(s32 npc);

#endif // PORTRAIT_H
