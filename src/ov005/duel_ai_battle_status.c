// Filter the predicted status of a battle participant against its live AI record.
#pragma thumb on

#include "ov005/duel_ai_battle.h"

void *func_ov005_022cc958(s32 side, s32 zone);
s32 func_ov005_022cc6ec(void *entry);

s32 DuelAI_GetFilteredBattleStatus(const DuelAIBattleResult *result, s32 side)
{
    s32 status = DuelAI_GetBattleStatus(result, side);

    if (status) {
        s32 zone = DuelAI_GetBattleZone(result, side);

        if (func_ov005_022cc6ec(func_ov005_022cc958(side, zone)) > 0) {
            status = 0;
        }
        return status;
    }
    return 0;
}
