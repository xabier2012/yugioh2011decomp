// The instance number distinguishes copies of a card on either side.
#pragma thumb on

#include "ov005/duel_ai_target.h"

#include "ov003/duel_target_list.h"

extern s32 func_ov005_022c5a8c(s32 side, s32 zone);

__declspec(noinline) s32 DuelAI_GetTargetCid(s32 index)
{
    return Duel_GetTargetRow(index)->cid;
}

s32 DuelAI_GetTargetCidAfterFieldCheck(s32 index)
{
    s32 zone = Duel_GetTargetZone(index);

    if (zone <= 10) {
        func_ov005_022c5a8c(Duel_GetTargetSide(index), zone);
    }
    return DuelAI_GetTargetCid(index);
}

s32 DuelAI_GetTargetOwner(s32 index)
{
    return Duel_GetTargetRow(index)->owner;
}

s32 DuelAI_GetTargetInstance(s32 index)
{
    return Duel_GetTargetRow(index)->owner + (Duel_GetTargetRow(index)->serial << 1);
}
