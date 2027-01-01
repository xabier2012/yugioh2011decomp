// Filter the predicted status of a battle participant against its live AI record.
#pragma thumb on

#include "functions.h"
#include "ov005/duel_ai_field_score.h"

// Preserve predictions through this cached value. Seven requests a recalculation.
#define DUEL_AI_STATUS_FILTER_TOLERANCE 0
#if DUEL_AI_STATUS_FILTER_TOLERANCE < 0 || DUEL_AI_STATUS_FILTER_TOLERANCE > 6
#error DUEL_AI_STATUS_FILTER_TOLERANCE must be between 0 and 6
#endif

s32 DuelAI_GetFilteredBattleStatus(const DuelAIBattleResult *result, s32 side)
{
    s32 status = DuelAI_GetBattleStatus(result, side);

    if (status) {
        s32 zone = DuelAI_GetBattleZone(result, side);

        if (DuelAI_GetBattleStatusFilter(func_ov005_022cc958(side, zone)) > DUEL_AI_STATUS_FILTER_TOLERANCE) {
            status = 0;
        }
        return status;
    }
    return 0;
}
