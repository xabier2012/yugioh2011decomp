// A filtered simulation may be considering a summon that is not available yet.
#pragma thumb on

#include "ov005/duel_ai_summon.h"

#include "ov003/duel_summon_actions.h"

u32 DuelAI_GetSummonActions(s32 side, s32 instance, s32 mode, s32 argument, BOOL filtered)
{
    if (filtered) {
        return Duel_GetBaseSummonActions(side, instance, mode, argument);
    }
    return Duel_GetAvailableSummonActions(side, instance, mode, argument);
}
