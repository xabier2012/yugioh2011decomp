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

BOOL DuelAI_GetBattleFlag30(const DuelAIBattleResult *result, s32 side)
{
    return result->sides[side].flag30;
}

void DuelAI_SetBattleFlag30(DuelAIBattleResult *result, s32 side, BOOL enabled)
{
    result->sides[side].flag30 = enabled;
}

BOOL DuelAI_GetBattleFlag31(const DuelAIBattleResult *result, s32 side)
{
    return result->sides[side].flag31;
}

void DuelAI_SetBattleFlag31(DuelAIBattleResult *result, s32 side, BOOL enabled)
{
    result->sides[side].flag31 = enabled;
}

__declspec(noinline) s32 DuelAI_GetAttackerRank(const DuelAIBattleResult *result)
{
    return result->sides[result->attacker].rank;
}

void DuelAI_UpdateAttackerRank(DuelAIBattleResult *result, s32 rank)
{
    if (rank <= 0 || rank >= DuelAI_GetAttackerRank(result)) {
        result->sides[result->attacker].rank = rank;
    }
}

BOOL DuelAI_GetBattleFlag29(const DuelAIBattleResult *result, s32 side)
{
    return result->sides[side].flag29;
}

void DuelAI_SetBattleFlag29(DuelAIBattleResult *result, s32 side, BOOL enabled)
{
    result->sides[side].flag29 = enabled;
}

s32 DuelAI_GetBattleCount(const DuelAIBattleResult *result, s32 side)
{
    return result->sides[side].count;
}

void DuelAI_AddBattleCount(DuelAIBattleResult *result, s32 side, s32 amount)
{
    u32 count = amount + result->sides[side].count;

    if (count > 31) {
        count = 31;
    }
    result->sides[side].count = count;
}

void DuelAI_ClearBattleCount(DuelAIBattleResult *result, s32 side)
{
    result->sides[side].count = 0;
}

void DuelAI_AddBattleEntry(DuelAIBattleResult *result, s32 side, s32 cid)
{
    if (cid && result->sides[side].entryCount < 2 && !DuelAI_HasBattleEntry(result, side, cid)) {
        result->sides[side].entries[result->sides[side].entryCount] = cid;
        result->sides[side].entryCount++;
    }
}

BOOL DuelAI_HasBattleEntry(const DuelAIBattleResult *result, s32 side, s32 cid)
{
    u32 i;

    for (i = 0; i < result->sides[side].entryCount; i++) {
        if (result->sides[side].entries[i] == cid) {
            return TRUE;
        }
    }
    return FALSE;
}
