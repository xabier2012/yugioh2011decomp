// Rank zero denotes a row that has not been selected.
#pragma thumb on

#include "ov003/duel_target_list.h"

void Duel_SetTargetRank(s32 index, s32 rank)
{
    if (index < DUEL_TARGET_CAPACITY) {
        gDuelTargetMarks[index].rank = rank;
    }
}

s32 Duel_GetTargetRank(s32 index)
{
    return gDuelTargetMarks[index].rank;
}
