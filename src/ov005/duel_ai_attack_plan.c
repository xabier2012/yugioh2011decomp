#pragma thumb on

#include "ov005/duel_ai_battle.h"

s32 DuelAI_StepAttackPlan(s32 side, u32 excluded, s32 mode, s32 option, BOOL yieldAfterInit,
                          DuelAIAttackPlan *plan);

s32 DuelAI_UpdateAttackPlan(s32 side, u32 excluded, s32 mode, s32 option, BOOL yieldAfterInit,
                            DuelAIAttackPlan *plan)
{
    s32 result = DuelAI_StepAttackPlan(side, excluded, mode, option, yieldAfterInit, plan);

    if (result >= 0) {
        plan->cursor = 0;
    }
    return result;
}
