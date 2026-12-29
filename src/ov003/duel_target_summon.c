// Forward the complete selected row so duplicate names keep their instance IDs.
#pragma thumb on

#include "ov003/duel_target_list.h"

extern void func_ov003_0226925c(s32 side, const DuelTargetRow *row, s32 position, s32 kind, u32 flags);

void Duel_RequestTargetSummon(s32 side, const DuelTargetRow *row, s32 position, u32 flags)
{
    func_ov003_0226925c(side, row, position, 2, flags);
}
