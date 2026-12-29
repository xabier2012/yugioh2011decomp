// Forward the complete selected row so duplicate names keep their instance IDs.
#pragma thumb on

#include "ov003/duel_target_list.h"

void Duel_RequestTargetSummon(s32 side, const DuelTargetRow *row, s32 faceUp, u32 flags)
{
    Duel_RequestTargetSummonPosition(side, row, faceUp, 2, flags);
}
