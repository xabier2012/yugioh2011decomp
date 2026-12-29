#pragma thumb on

#include "ov005/duel_ai_battle.h"

__declspec(noinline) s32 DuelAI_GetBattleZone(const DuelAIBattleResult *result, s32 side)
{
    return result->sides[side].zone;
}

void DuelAI_SetBattleZone(DuelAIBattleResult *result, s32 side, s32 zone)
{
    result->sides[side].zone = zone;
}

BOOL DuelAI_IsDirectAttack(const DuelAIBattleResult *result)
{
    return DuelAI_GetBattleZone(result, 1 - result->attacker) >= 5;
}

s32 DuelAI_GetBattleStatus(const DuelAIBattleResult *result, s32 side)
{
    return result->sides[side].status;
}

void DuelAI_SetBattleStatus(DuelAIBattleResult *result, s32 side, s32 status)
{
    result->sides[side].status = status;
}
