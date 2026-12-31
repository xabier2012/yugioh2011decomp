// Restrict the action mask when the player has spent their Normal Summon.
#pragma thumb on

#include "ov003/duel_summon_actions.h"

#include "functions.h"
#include "ov003/duel_card_registry.h"

#define CID_LIGHT_OF_INTERVENTION 0x135D

u32 Duel_GetAvailableSummonActions(s32 side, s32 instance, s32 mode, s32 argument)
{
    if (!Duel_CountRemainingNormalSummons(side)) {
        if (!Duel_GetExtraSummonSourceCid(side, data_ov003_0229c33c[instance].cid)) {
            return 0;
        }
        if (!Duel_CountActiveCopiesOnBothFields(CID_LIGHT_OF_INTERVENTION)) {
            return Duel_GetBaseSummonActions(side, instance, mode, argument) & DUEL_SUMMON_ACTION_NORMAL;
        }
    }
    return Duel_GetBaseSummonActions(side, instance, mode, argument);
}
