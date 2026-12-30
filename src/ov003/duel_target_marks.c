// Blocking a row changes its availability without removing the card from the list.
#pragma thumb on

#include "ov003/duel_target_list.h"

s32 Duel_GetTargetZone(s32 index)
{
    return gDuelTargetMarks[index].zone;
}

s32 Duel_GetTargetSide(s32 index)
{
    return gDuelTargetMarks[index].side;
}

BOOL Duel_IsTargetBlocked(s32 index)
{
    return gDuelTargetMarks[index].blocked;
}

void Duel_SetTargetBlocked(s32 index, BOOL blocked)
{
    gDuelTargetMarks[index].blocked = blocked;
}
